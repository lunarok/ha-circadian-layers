"""Apply the coordinator's plan to the lamps and notice when someone takes over.

* Presence (Motion lighting switch): a room is lit when its decision says light
  is needed. Once lit, it stays lit while someone is there, even if the light
  sensor now sees enough light: the sensor sees our own lamps (closed loop is V2).
  Task lamps are not switched on by presence: they follow the room once someone
  switches them on, and in the work and cleaning scenes.
* While lit, lamps follow the plan every minute, with a slow transition (30 s by
  default), and a command is only sent when the change is visible. A lamp still
  in its transition is left alone, unless the decision changed (switching on or
  off, scene, sleep mode).
* Every command goes through one queue for the whole household (see
  ``engine.dispatch``): commands are spaced, groups (one command is a network
  broadcast) have a budget per 10 s, switching on and off goes first, and the
  gradual adaptation of each room is shifted by a stable offset so that rooms do
  not all send in the same second.
* The room is switched off when it empties (the moment its presence ends), when
  paused or when no light is planned. Turning the room's Automation switch off
  leaves the lamps as they are; turning it back on adopts the lamps that are on.
* Switching from outside (Adopt external switching): a plain on, off or toggle
  from an app, a voice assistant, a button or a wall switch is followed. A lamp
  switched on is adopted: it gets the room's brightness and colour and goes off
  with the room. A lamp switched off in a lit room stays off.
* Manual control: a command with brightness, colour or effect (or any command
  when adoption is off) leaves that lamp alone. The lamp returns to automatic
  after the configured delay or when the room empties.
* Circadian tracking off: lamps are only switched on and off, without computed
  brightness or colour.
"""

from __future__ import annotations

import asyncio
import logging
import zlib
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
    ATTR_AREA_ID,
    ATTR_DEVICE_ID,
    ATTR_ENTITY_ID,
    ATTR_FLOOR_ID,
    ATTR_LABEL_ID,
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
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.helpers.target import TargetSelection, async_extract_referenced_entity_ids
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ADAPT_TRANSITION,
    CONF_COMMAND_INTERVAL,
    CONF_GROUP_BUDGET,
    CONF_SPLIT_DELAY,
    DEFAULT_ADAPT_TRANSITION_S,
    DEFAULT_COMMAND_INTERVAL_MS,
    DEFAULT_GROUP_BUDGET,
    DEFAULT_SPLIT_DELAY_MS,
)
from .engine.apply import (
    GROUP_STEPS,
    OFF,
    STEPS,
    LampCapabilities,
    LampCommand,
    changed_parts,
    lamp_command,
    visible_change,
)
from .engine.decision import Reason
from .engine.defaults import Layer, Phase
from .engine.dispatch import Dispatcher, Job
from .engine.scenes import TASK_SCENES
from .lamps import separate_commands, white_only_lamps

if TYPE_CHECKING:
    from homeassistant.core import State

    from .coordinator import CircadianCoordinator, CircadianData, RoomConfig, RoomState
    from .engine.distribution import Lamp

_LOGGER = logging.getLogger(__name__)

# PROVISIONAL transitions, in seconds (adaptation: household option).
ON_TRANSITION = 1.0
OFF_TRANSITION = 2.0
STAGGER_SPREAD = 45.0
"""Seconds over which the gradual adaptation of the rooms is spread."""
MIN_SPLIT_WAIT = 0.5
"""Seconds between the brightness and the colour of a group, even without transition."""
CALL_TIMEOUT = 10.0
"""Seconds a light call may take before the queue moves on."""
# State changes this soon after one of our commands are its echo, not a user.
ECHO_WINDOW = timedelta(seconds=10)
# A lamp that reports itself on this soon after we switched it off, with no
# command behind it, is rebounding (seen on a Zigbee ceiling lamp that sent
# "off" then "on" 14 s after our off): it is switched off again, not adopted.
REBOUND_WINDOW = timedelta(seconds=30)
# Reasons that keep a lit room lit (the sensor sees our own lamps).
# Not allowed only prevents switching on: a room lit before the window ends stays lit.
KEEP_LIT = (Reason.BRIGHT_ENOUGH, Reason.SUN_HIGH, Reason.NOT_ALLOWED)
UNREACHABLE = (STATE_UNAVAILABLE, STATE_UNKNOWN)
LIGHT_SERVICES = (SERVICE_TURN_ON, SERVICE_TURN_OFF, SERVICE_TOGGLE)
# Keys of a plain on/off command: anything else (brightness, colour, effect) is manual.
PLAIN_KEYS = frozenset(
    {ATTR_ENTITY_ID, ATTR_DEVICE_ID, ATTR_AREA_ID, ATTR_FLOOR_ID, ATTR_LABEL_ID, ATTR_TRANSITION}
)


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
        self._contexts: deque[str] = deque(maxlen=200)
        # Contexts of outside commands already sorted from the service call: the
        # lamp's state change that follows is not a wall switch.
        self._sorted: deque[str] = deque(maxlen=200)
        self._last_command: dict[str, datetime] = {}
        self._last_off: dict[str, datetime] = {}
        self._rebounded: set[str] = set()
        entry = coordinator.config_entry
        self._white_only = white_only_lamps(hass, entry)
        options = entry.options
        self.adapt_transition = float(
            options.get(CONF_ADAPT_TRANSITION, DEFAULT_ADAPT_TRANSITION_S)
        )
        self.split_delay = float(options.get(CONF_SPLIT_DELAY, DEFAULT_SPLIT_DELAY_MS)) / 1000
        self.dispatcher = Dispatcher(
            min_interval=float(options.get(CONF_COMMAND_INTERVAL, DEFAULT_COMMAND_INTERVAL_MS))
            / 1000,
            group_budget=int(options.get(CONF_GROUP_BUDGET, DEFAULT_GROUP_BUDGET)),
        )
        self.groups: frozenset[str] = frozenset()
        """Lamps handled as groups (split commands, budget, larger steps), read at each run."""
        self.busy_until: dict[str, datetime] = {}
        """When the last transition sent to each lamp ends."""
        self._signature: dict[str, tuple[Any, ...]] = {}
        """What the user chose for each room at the last run (scene, sleep...)."""
        self._timer: Any = None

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
        entry.async_on_unload(self._stop)
        self.coordinator.controller = self

    @callback
    def _stop(self) -> None:
        if self._timer is not None:
            self._timer()
            self._timer = None
        self.dispatcher.pending.clear()

    # --- switching from outside and manual control -------------------------

    def _ours(self, context: Context) -> bool:
        return context.id in self._contexts or (
            context.parent_id is not None and context.parent_id in self._contexts
        )

    @callback
    def _on_service(self, event: Event) -> None:
        """Sort a light command from someone else: plain on/off, or manual control."""
        data = event.data
        service = data.get("service")
        if data.get("domain") != LIGHT_DOMAIN or service not in LIGHT_SERVICES:
            return
        if self._ours(event.context):
            return
        service_data = data.get("service_data") or {}
        selected = async_extract_referenced_entity_ids(self.hass, TargetSelection(service_data))
        lamps = {
            lamp
            for lamp in (selected.referenced | selected.indirectly_referenced)
            & set(self.coordinator.room_of_lamp)
            if self.coordinator.room_of_lamp[lamp] not in self.coordinator.calibrating
        }
        plain = not (set(service_data) - PLAIN_KEYS)
        if lamps:
            self._sorted.append(event.context.id)
        for lamp in sorted(lamps):
            if not plain:
                self._take_over(lamp)
                continue
            state = self.hass.states.get(lamp)
            was_on = state is not None and state.state == STATE_ON
            turns_on = service == SERVICE_TURN_ON or (service == SERVICE_TOGGLE and not was_on)
            self._switched(lamp, on=turns_on)
        if lamps:
            self.coordinator.async_recompute()

    @callback
    def _on_lamp_state(self, event: Event[EventStateChangedData]) -> None:
        """Notice a lamp switched on or off outside Home Assistant (wall switch)."""
        old, new = event.data["old_state"], event.data["new_state"]
        lamp = event.data["entity_id"]
        if new is not None and new.state != STATE_ON:
            self.coordinator.adopted.discard(lamp)
        if old is None or new is None or not self._outside_switch(lamp, old, new):
            return
        if new.state == STATE_ON and self._rebounding(lamp):
            _LOGGER.debug("%s came back on by itself after being switched off", lamp)
            self._send(lamp, OFF, new, OFF_TRANSITION, priority=True)
            return
        sent = self._last_command.get(lamp)
        if sent is not None and dt_util.utcnow() - sent < ECHO_WINDOW:
            return
        self._switched(lamp, on=new.state == STATE_ON)
        self.coordinator.async_recompute()

    def _outside_switch(self, lamp: str, old: State, new: State) -> bool:
        """Return True when the change is an on/off nobody commanded through HA."""
        if self._ours(new.context) or new.context.id in self._sorted:
            return False
        if self.coordinator.room_of_lamp.get(lamp) in self.coordinator.calibrating:
            return False
        if old.state in UNREACHABLE or new.state in UNREACHABLE:
            return False
        return (old.state == STATE_ON) != (new.state == STATE_ON)

    def _rebounding(self, lamp: str) -> bool:
        """Return True when we switched the lamp off a moment ago."""
        off = self._last_off.pop(lamp, None)
        if off is None or dt_util.utcnow() - off >= REBOUND_WINDOW or lamp in self._rebounded:
            # Once only: a lamp that comes back again is somebody's doing.
            self._rebounded.discard(lamp)
            return False
        self._rebounded.add(lamp)
        return True

    @callback
    def _switched(self, lamp: str, *, on: bool) -> None:
        """Handle a lamp switched on or off from outside, without brightness or colour."""
        room_id = self.coordinator.room_of_lamp[lamp]
        controls = self.coordinator.controls[room_id]
        if not controls.automation:
            return
        if not controls.adopt_external:
            self._take_over(lamp)
            return
        if on:
            _LOGGER.debug("%s switched on from outside, adopted", lamp)
            self.coordinator.adopt(lamp)
            return
        self.coordinator.adopted.discard(lamp)
        self.dispatcher.cancel(lamp)
        if room_id in self.coordinator.lit:
            # Lit by presence: without this the lamp would be switched back on.
            self._take_over(lamp)

    @callback
    def _take_over(self, lamp: str) -> None:
        room_id = self.coordinator.room_of_lamp[lamp]
        if not self.coordinator.controls[room_id].automation:
            return
        _LOGGER.debug("%s changed by hand, left alone", lamp)
        self.dispatcher.cancel(lamp)
        self.coordinator.adopted.discard(lamp)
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
        groups = separate_commands(self.hass, self.coordinator.config_entry)
        if groups != self.groups:
            _LOGGER.debug("Lamps handled as groups: %s", sorted(groups))
            self.groups = groups
        for room_id, state in data.rooms.items():
            config = self.coordinator.rooms[room_id]
            if room_id in self.coordinator.calibrating:
                continue
            if not self.coordinator.controls[room_id].automation:
                self.coordinator.lit.discard(room_id)
                continue
            self._apply_room(config, state)
        self.coordinator.async_save()

    def _changed_by_user(self, room_id: str) -> bool:
        """Return True when the room's scene, tracking or sleep mode changed since last run."""
        controls = self.coordinator.controls[room_id]
        signature = (controls.scene, controls.circadian, self.coordinator.sleep_mode)
        previous = self._signature.get(room_id)
        self._signature[room_id] = signature
        return previous is not None and previous != signature

    def _apply_room(self, config: RoomConfig, state: RoomState) -> None:  # noqa: PLR0912
        room_id = config.subentry_id
        controls = self.coordinator.controls[room_id]
        lit = self.coordinator.lit
        adopted = set(state.adopted_lamps)
        reason = state.decision.reason
        free = [lamp for lamp in config.room.lamps if lamp.lamp_id not in state.manual_lamps]

        if state.presence_ended and controls.motion and (room_id in lit or adopted):
            lit.discard(room_id)
            self.coordinator.adopted -= {lamp.lamp_id for lamp in config.room.lamps}
            self._switch_off(free)
            self.coordinator.async_recompute()  # show the room as released
            return
        if reason is Reason.MOTION_OFF and room_id in lit:
            # Motion lighting turned off while lit: the lamps stay on, adopted.
            lit.discard(room_id)
            for lamp in free:
                if current_command(self.hass.states.get(lamp.lamp_id)).on:
                    self.coordinator.adopt(lamp.lamp_id)
            # Plan again with the adopted lamps before touching them.
            self.coordinator.async_recompute()
            return

        urgent = self._changed_by_user(room_id)
        by_presence = state.decision.light_needed or (room_id in lit and reason in KEEP_LIT)
        if by_presence:
            if room_id not in lit and self.coordinator.linked(room_id):
                # Rooms of the same open space may now get dim light.
                self.hass.loop.call_soon(self.coordinator.async_recompute)
            lit.add(room_id)
        elif room_id in lit:
            lit.discard(room_id)
            self._switch_off([lamp for lamp in free if lamp.lamp_id not in adopted])

        if by_presence:
            # Presence never switches task lamps on (see the coordinator's plan).
            task_scene = controls.scene in TASK_SCENES
            driven = [
                lamp
                for lamp in free
                if lamp.layer is not Layer.TASK or task_scene or lamp.lamp_id in adopted
            ]
        else:
            driven = [lamp for lamp in free if lamp.lamp_id in adopted]
        driven_ids = {lamp.lamp_id for lamp in driven}
        for lamp in config.room.lamps:
            pending = self.dispatcher.pending.get(lamp.lamp_id)
            if lamp.lamp_id not in driven_ids and pending is not None and not pending.priority:
                # No longer ours to adapt (manual, switched off, room released).
                self.dispatcher.cancel(lamp.lamp_id)
        for lamp in driven:
            lamp_state = self.hass.states.get(lamp.lamp_id)
            if lamp_state is None or lamp_state.state in UNREACHABLE:
                continue
            target = self._target(config, state, lamp, lamp_state, by_presence=by_presence)
            current = current_command(lamp_state)
            group = lamp.lamp_id in self.groups
            if not visible_change(current, target, GROUP_STEPS if group else STEPS):
                continue
            if current.on != target.on:
                self._send(lamp.lamp_id, target, lamp_state, ON_TRANSITION, priority=True)
            elif urgent:
                # Scene, tracking or sleep changed: at once, without waiting for
                # the transition, but within the group budget.
                self._send(lamp.lamp_id, target, lamp_state, ON_TRANSITION)
            elif not self._in_transition(lamp.lamp_id):
                self._send(
                    lamp.lamp_id,
                    target,
                    lamp_state,
                    self.adapt_transition,
                    current=current,
                    delay=self._stagger(room_id),
                )

    def _target(
        self,
        config: RoomConfig,
        state: RoomState,
        lamp: Lamp,
        lamp_state: State,
        *,
        by_presence: bool,
    ) -> LampCommand:
        """Return what a driven lamp should do now."""
        if not self.coordinator.controls[config.subentry_id].circadian:
            return LampCommand(on=True)
        level = 0.0
        if by_presence and (setting := state.plan.distribution.settings.get(lamp.lamp_id)):
            level = setting.level
        if level <= 0 and lamp.lamp_id in state.adopted_lamps:
            # Switched on by someone: it stays on, sharing the target with other adopted lamps.
            adopted = state.adopted_plan
            setting = adopted.distribution.settings.get(lamp.lamp_id) if adopted else None
            level = max(setting.level if setting else 0.0, lamp.min_level)
        caps = capabilities(lamp_state, config.gammas.get(lamp.lamp_id, 1.0))
        if lamp.lamp_id in self._white_only:
            caps = caps.white_only()
        return lamp_command(
            level,
            state.plan.target.cct_kelvin,
            caps,
            red=lamp.lamp_id in config.red_lamps and state.plan.target.phase is Phase.NIGHT,
        )

    def _switch_off(self, lamps: list[Lamp]) -> None:
        for lamp in lamps:
            lamp_state = self.hass.states.get(lamp.lamp_id)
            if current_command(lamp_state).on:
                self._send(lamp.lamp_id, OFF, lamp_state, OFF_TRANSITION, priority=True)
            else:
                # An adaptation still queued must not switch it back on.
                self.dispatcher.cancel(lamp.lamp_id)

    def _in_transition(self, lamp: str) -> bool:
        """Return True while the last transition sent to the lamp runs (or is queued)."""
        pending = self.dispatcher.pending.get(lamp)
        if pending is not None and pending.priority:
            return True
        until = self.busy_until.get(lamp)
        return until is not None and dt_util.utcnow() < until

    @staticmethod
    def _stagger(room_id: str) -> float:
        """Return the stable offset of a room's gradual adaptation, in seconds."""
        return (zlib.crc32(room_id.encode()) % 1000) / 1000 * STAGGER_SPREAD

    def _send(
        self,
        lamp: str,
        command: LampCommand,
        state: State | None,
        transition: float,
        *,
        priority: bool = False,
        current: LampCommand | None = None,
        delay: float = 0.0,
    ) -> None:
        """Queue a command for a lamp.

        ``current``, for a lamp already lit, lets a group get only the property
        that changed. ``delay`` holds a gradual adaptation back (room offset).
        """
        context = Context()
        self._contexts.append(context.id)
        now = dt_util.utcnow()
        self._last_command[lamp] = now
        if command.on:
            self._last_off.pop(lamp, None)
            self._rebounded.discard(lamp)
        else:
            self._last_off[lamp] = now
        group = lamp in self.groups
        if not _supports_transition(state):
            transition = 0.0
        service = SERVICE_TURN_ON if command.on else SERVICE_TURN_OFF
        calls, transition, split_delay = self._calls(lamp, command, transition, group, current)
        if transition:
            for call in calls:
                call[ATTR_TRANSITION] = transition
        job = Job(
            lamp=lamp,
            calls=[(service, call, context, transition) for call in calls],
            priority=priority,
            exempt=priority and command.on,
            group=group,
            not_before=now.timestamp() + delay,
            split_delay=split_delay,
            key=(command, priority),
        )
        if self.dispatcher.submit(job):
            self._pump()

    def _calls(
        self,
        lamp: str,
        command: LampCommand,
        transition: float,
        group: bool,
        current: LampCommand | None,
    ) -> tuple[list[dict[str, Any]], float, float]:
        """Return the service data to send in order, their transition and the wait between."""
        data: dict[str, Any] = {ATTR_ENTITY_ID: lamp}
        colour: dict[str, Any] = {}
        if command.kelvin is not None:
            colour[ATTR_COLOR_TEMP_KELVIN] = command.kelvin
        elif command.xy is not None:
            colour[ATTR_XY_COLOR] = command.xy
        if command.brightness is not None:
            data[ATTR_BRIGHTNESS] = command.brightness
        if not group or not command.on:
            return [{**data, **colour}], transition, 0.0
        send_brightness, send_colour = True, bool(colour)
        if current is not None and current.on:
            # One property per cycle when only one changed: one broadcast, not two.
            send_brightness, send_colour = changed_parts(current, command, GROUP_STEPS)
            send_colour = send_colour and bool(colour)
        if send_colour and send_brightness and command.brightness is not None:
            # Brightness first, then colour once it is done (as Adaptive Lighting's
            # "separate turn on commands"): groups flash otherwise, and two
            # broadcasts at once overload the Zigbee coordinator.
            half = transition / 2
            wait = max(half, MIN_SPLIT_WAIT) + self.split_delay
            return [data, {ATTR_ENTITY_ID: lamp, **colour}], half, wait
        if send_colour:
            return [{ATTR_ENTITY_ID: lamp, **colour}], transition, 0.0
        return [data], transition, 0.0

    @callback
    def _pump(self, *_: Any) -> None:
        """Send what the queue lets out now, and come back when it lets out more."""
        if self._timer is not None:
            self._timer()
            self._timer = None
        while True:
            now = dt_util.utcnow()
            job, call, wait = self.dispatcher.take(now.timestamp())
            if job is None:
                break
            service, data, context, transition = call
            busy = transition
            if job.calls:
                # The rest of the job goes out after the split delay.
                busy = max(busy, job.split_delay + sum(c[3] for c in job.calls))
            self.busy_until[job.lamp] = now + timedelta(seconds=busy)
            self.coordinator.config_entry.async_create_task(
                self.hass, self._call(job.lamp, service, data, context), eager_start=True
            )
        if wait is not None:
            self._timer = async_call_later(self.hass, max(wait, 0.01), self._pump)

    async def _call(self, lamp: str, service: str, data: dict[str, Any], context: Context) -> None:
        try:
            async with asyncio.timeout(CALL_TIMEOUT):
                await self.hass.services.async_call(
                    LIGHT_DOMAIN, service, data, blocking=True, context=context
                )
        except (HomeAssistantError, TimeoutError) as err:
            self.dispatcher.stats.refused += 1
            _LOGGER.warning("Could not command %s: %s", lamp, err)

    def diagnostics(self) -> dict[str, Any]:
        """Return the queue counters and the lamps handled as groups."""
        stats = self.dispatcher.stats
        now = dt_util.utcnow()
        peak_at = stats.peak_burst_at
        return {
            "groups": sorted(self.groups),
            "adapt_transition_s": self.adapt_transition,
            "split_delay_ms": round(self.split_delay * 1000),
            "command_interval_ms": round(self.dispatcher.min_interval * 1000),
            "group_budget_per_10s": self.dispatcher.group_budget,
            "sent": stats.sent,
            "group_sent": stats.group_sent,
            "deferred": stats.deferred,
            "replaced": stats.replaced,
            "refused": stats.refused,
            "burst_last_10s": self.dispatcher.burst(now.timestamp()),
            "peak_burst_10s": stats.peak_burst,
            "peak_burst_at": (
                dt_util.utc_from_timestamp(peak_at).isoformat() if peak_at is not None else None
            ),
            "pending": sorted(self.dispatcher.pending),
            "in_transition": sorted(lamp for lamp, until in self.busy_until.items() if until > now),
            "room_offsets_s": {
                room_id: round(self._stagger(room_id), 1) for room_id in self.coordinator.rooms
            },
        }
