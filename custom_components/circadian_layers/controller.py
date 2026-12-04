"""Apply the coordinator's plan to the lamps and notice when someone takes over.

* A room is lit when its decision says light is needed. Once lit, it stays lit
  while someone is there, even if the light sensor now sees enough light: the
  sensor sees our own lamps (closed loop is V2).
* While lit, lamps follow the plan every minute, with a slow transition, and a
  command is only sent when the change is visible.
* The room is switched off when it empties, when paused or when no light is
  planned. Turning the room's Automation switch off leaves the lamps as they are.
* Manual control: a light command that does not come from the integration
  (dashboard, voice, automation, remote) leaves that lamp alone. So does a lamp
  switched on or off outside Home Assistant (wall switch). The lamp returns to
  automatic after the configured delay or when the room empties.
"""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_COLOR_MODE,
    ATTR_COLOR_TEMP_KELVIN,
    ATTR_MAX_COLOR_TEMP_KELVIN,
    ATTR_MIN_COLOR_TEMP_KELVIN,
    ATTR_SUPPORTED_COLOR_MODES,
    ATTR_TRANSITION,
    ATTR_XY_COLOR,
    LightEntityFeature,
)
from homeassistant.components.light import DOMAIN as LIGHT_DOMAIN
from homeassistant.const import (
    ATTR_ENTITY_ID,
    ATTR_SUPPORTED_FEATURES,
    EVENT_CALL_SERVICE,
    SERVICE_TOGGLE,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import Context, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.target import TargetSelection, async_extract_referenced_entity_ids
from homeassistant.util import dt as dt_util

from .engine.apply import OFF, LampCapabilities, LampCommand, lamp_command, visible_change
from .engine.decision import Reason

if TYPE_CHECKING:
    from homeassistant.core import State

    from .coordinator import CircadianCoordinator, CircadianData, RoomConfig, RoomState

_LOGGER = logging.getLogger(__name__)

# PROVISIONAL transitions, in seconds.
ON_TRANSITION = 1.0
ADAPT_TRANSITION = 5.0
OFF_TRANSITION = 2.0
# State changes this soon after one of our commands are its echo, not a user.
ECHO_WINDOW = timedelta(seconds=10)
# Reasons that keep a lit room lit (the sensor sees our own lamps).
KEEP_LIT = (Reason.BRIGHT_ENOUGH, Reason.SUN_HIGH)
UNREACHABLE = (STATE_UNAVAILABLE, STATE_UNKNOWN)
LIGHT_SERVICES = (SERVICE_TURN_ON, SERVICE_TURN_OFF, SERVICE_TOGGLE)


def capabilities(state: State | None, gamma: float = 1.0) -> LampCapabilities:
    """Read what a lamp can do from its state."""
    if state is None:
        return LampCapabilities.from_modes(None, gamma=gamma)
    attrs = state.attributes
    return LampCapabilities.from_modes(
        attrs.get(ATTR_SUPPORTED_COLOR_MODES),
        attrs.get(ATTR_MIN_COLOR_TEMP_KELVIN),
        attrs.get(ATTR_MAX_COLOR_TEMP_KELVIN),
        gamma,
    )


def current_command(state: State | None) -> LampCommand:
    """Describe a lamp's current state as a command, to compare with the target."""
    if state is None or state.state != STATE_ON:
        return OFF
    attrs = state.attributes
    mode = attrs.get(ATTR_COLOR_MODE)
    xy = attrs.get(ATTR_XY_COLOR)
    return LampCommand(
        on=True,
        brightness=attrs.get(ATTR_BRIGHTNESS),
        kelvin=attrs.get(ATTR_COLOR_TEMP_KELVIN) if mode == "color_temp" else None,
        xy=tuple(xy) if xy and mode != "color_temp" else None,
    )


def _supports_transition(state: State | None) -> bool:
    features = state.attributes.get(ATTR_SUPPORTED_FEATURES, 0) if state else 0
    return bool(features & LightEntityFeature.TRANSITION)


class LightController:
    """Drives the lamps of every room from the coordinator's results."""

    def __init__(self, hass: HomeAssistant, coordinator: CircadianCoordinator) -> None:
        """Start with every room unlit and no command sent."""
        self.hass = hass
        self.coordinator = coordinator
        self.lit: set[str] = set()
        """Rooms the integration has lit."""
        self._contexts: deque[str] = deque(maxlen=200)
        self._last_command: dict[str, datetime] = {}
        self._lock = asyncio.Lock()

    @callback
    def async_start(self) -> None:
        """Follow the coordinator and the lamps."""
        entry = self.coordinator.config_entry
        entry.async_on_unload(self.coordinator.async_add_listener(self._on_update))
        lamps = sorted(self.coordinator.room_of_lamp)
        if lamps:
            entry.async_on_unload(
                async_track_state_change_event(self.hass, lamps, self._on_lamp_state)
            )
        entry.async_on_unload(self.hass.bus.async_listen(EVENT_CALL_SERVICE, self._on_service))

    # --- manual control ----------------------------------------------------

    def _ours(self, context: Context) -> bool:
        return context.id in self._contexts or (
            context.parent_id is not None and context.parent_id in self._contexts
        )

    @callback
    def _on_service(self, event: Event) -> None:
        """Leave alone the lamps targeted by a light command from someone else."""
        data = event.data
        if data.get("domain") != LIGHT_DOMAIN or data.get("service") not in LIGHT_SERVICES:
            return
        if self._ours(event.context):
            return
        selected = async_extract_referenced_entity_ids(
            self.hass, TargetSelection(data.get("service_data") or {})
        )
        lamps = (selected.referenced | selected.indirectly_referenced) & set(
            self.coordinator.room_of_lamp
        )
        self._take_over(lamps)

    @callback
    def _on_lamp_state(self, event: Event[EventStateChangedData]) -> None:
        """Leave alone a lamp switched on or off outside Home Assistant (wall switch)."""
        old, new = event.data["old_state"], event.data["new_state"]
        if old is None or new is None or self._ours(new.context):
            return
        if (old.state == STATE_ON) == (new.state == STATE_ON):
            return
        if old.state in UNREACHABLE or new.state in UNREACHABLE:
            return
        lamp = event.data["entity_id"]
        sent = self._last_command.get(lamp)
        if sent is not None and dt_util.utcnow() - sent < ECHO_WINDOW:
            return
        self._take_over({lamp})

    @callback
    def _take_over(self, lamps: set[str]) -> None:
        if not lamps:
            return
        for lamp in lamps:
            room_id = self.coordinator.room_of_lamp[lamp]
            if not self.coordinator.controls[room_id].automation:
                continue
            _LOGGER.debug("%s changed by hand, left alone", lamp)
            self.coordinator.set_manual(lamp)
        self.coordinator.async_recompute()

    # --- applying the plan ---------------------------------------------------

    @callback
    def _on_update(self) -> None:
        data = self.coordinator.data
        if data is not None:
            self.coordinator.config_entry.async_create_task(
                self.hass, self.async_apply(data), "circadian_layers_apply"
            )

    async def async_apply(self, data: CircadianData) -> None:
        """Bring every room in line with the latest plan."""
        async with self._lock:
            for room_id, state in data.rooms.items():
                config = self.coordinator.rooms[room_id]
                if not self.coordinator.controls[room_id].automation:
                    self.lit.discard(room_id)
                    continue
                await self._apply_room(config, state)

    async def _apply_room(self, config: RoomConfig, state: RoomState) -> None:
        room_id = config.subentry_id
        reason = state.decision.reason
        was_lit = room_id in self.lit
        if state.decision.light_needed or (was_lit and reason in KEEP_LIT):
            self.lit.add(room_id)
            transition = ADAPT_TRANSITION if was_lit else ON_TRANSITION
            settings = state.plan.distribution.settings
            for lamp in config.room.lamps:
                if lamp.lamp_id in state.manual_lamps:
                    continue
                lamp_state = self.hass.states.get(lamp.lamp_id)
                if lamp_state is None or lamp_state.state in UNREACHABLE:
                    continue
                level = settings[lamp.lamp_id].level if lamp.lamp_id in settings else 0.0
                target = lamp_command(
                    level,
                    state.plan.target.cct_kelvin,
                    capabilities(lamp_state, config.gammas.get(lamp.lamp_id, 1.0)),
                )
                if visible_change(current_command(lamp_state), target):
                    await self._send(lamp.lamp_id, target, lamp_state, transition)
        elif was_lit:
            self.lit.discard(room_id)
            for lamp in config.room.lamps:
                if lamp.lamp_id in state.manual_lamps:
                    continue
                lamp_state = self.hass.states.get(lamp.lamp_id)
                if current_command(lamp_state).on:
                    await self._send(lamp.lamp_id, OFF, lamp_state, OFF_TRANSITION)

    async def _send(
        self, lamp: str, command: LampCommand, state: State | None, transition: float
    ) -> None:
        context = Context()
        self._contexts.append(context.id)
        self._last_command[lamp] = dt_util.utcnow()
        data: dict[str, Any] = {ATTR_ENTITY_ID: lamp}
        if _supports_transition(state):
            data[ATTR_TRANSITION] = transition
        service = SERVICE_TURN_ON if command.on else SERVICE_TURN_OFF
        if command.brightness is not None:
            data[ATTR_BRIGHTNESS] = command.brightness
        if command.kelvin is not None:
            data[ATTR_COLOR_TEMP_KELVIN] = command.kelvin
        elif command.xy is not None:
            data[ATTR_XY_COLOR] = command.xy
        try:
            await self.hass.services.async_call(
                LIGHT_DOMAIN, service, data, blocking=False, context=context
            )
        except HomeAssistantError as err:
            _LOGGER.warning("Could not command %s: %s", lamp, err)
