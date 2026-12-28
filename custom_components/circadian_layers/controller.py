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
* Only what was changed is taken over (household option): a lamp dimmed by hand
  keeps following the room's colour, a lamp given another colour keeps its share
  of the room's brightness. Changes made outside Home Assistant (a dimmer, the
  maker's app) on a lamp already on count too, once its transition is over.
* The Adaptation select of a room limits what it adapts: brightness only or
  colour only; a change by hand to the other part is then not manual control.
* A lamp that comes back on after being unavailable (a power cut) is switched
  off in a room lit by presence only when nothing asks for it; otherwise it is
  adopted and gets the room's light.
* Circadian tracking off: lamps are only switched on and off, without computed
  brightness or colour.
* Switching on through Home Assistant (see ``interceptor``): the command gets the
  room's brightness and colour before it leaves, so the lamp lights up right.
* Lamps set to switch on without transition (LED strip controllers that stay dark
  when they ramp up from off) get none in the command that switches them on;
  the adaptation and the switch-off keep theirs. A lamp with a start level
  switched on to a lower brightness lights at its start level first, then goes
  down to its target once it is on.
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
    ENTITY_MATCH_ALL,
    EVENT_CALL_SERVICE,
    SERVICE_TOGGLE,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import (
    Context,
    Event,
    EventStateChangedData,
    HomeAssistant,
    ServiceCall,
    callback,
)
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.helpers.target import TargetSelection, async_extract_referenced_entity_ids
from homeassistant.util import dt as dt_util

from .const import (
    ADAPT_BRIGHTNESS,
    ADAPT_COLOR,
    ALL_PARTS,
    CONF_ADAPT_TRANSITION,
    CONF_COMMAND_INTERVAL,
    CONF_DETECT_OUTSIDE,
    CONF_GROUP_BUDGET,
    CONF_INTERCEPT,
    CONF_SPLIT_DELAY,
    DEFAULT_ADAPT_TRANSITION_S,
    DEFAULT_COMMAND_INTERVAL_MS,
    DEFAULT_DETECT_OUTSIDE,
    DEFAULT_GROUP_BUDGET,
    DEFAULT_INTERCEPT,
    DEFAULT_SPLIT_DELAY_MS,
    PART_BRIGHTNESS,
    PART_COLOR,
)
from .engine.apply import (
    GROUP_STEPS,
    OFF,
    STEPS,
    LampCapabilities,
    LampCommand,
    changed_parts,
    lamp_command,
    outside_change,
    visible_change,
    without,
)
from .engine.decision import Reason
from .engine.defaults import Layer, Phase
from .engine.dispatch import Dispatcher, Job
from .engine.scenes import TASK_SCENES
from .interceptor import async_setup_interceptor
from .lamps import instant_on_lamps, separate_commands, start_levels, white_only_lamps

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
START_WAIT = 1.5
"""Seconds a lamp stays at its start level before going down to its target."""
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
# Likewise, waiting for a first motion leaves alone a room lit since the night.
KEEP_LIT = (
    Reason.BRIGHT_ENOUGH,
    Reason.SUN_HIGH,
    Reason.NOT_ALLOWED,
    Reason.WAITING_MOTION,
)
UNREACHABLE = (STATE_UNAVAILABLE, STATE_UNKNOWN)
LIGHT_SERVICES = (SERVICE_TURN_ON, SERVICE_TURN_OFF, SERVICE_TOGGLE)
# Keys of a plain on/off command: anything else (brightness, colour, effect) is manual.
PLAIN_KEYS = frozenset(
    {ATTR_ENTITY_ID, ATTR_DEVICE_ID, ATTR_AREA_ID, ATTR_FLOOR_ID, ATTR_LABEL_ID, ATTR_TRANSITION}
)
# Keys of a command that only take over a lamp's brightness, or only its colour;
# anything else (effect, flash, profile) takes the whole lamp.
BRIGHTNESS_KEYS = frozenset(
    {"brightness", "brightness_pct", "brightness_step", "brightness_step_pct"}
)
COLOUR_KEYS = frozenset(
    {
        "color_temp_kelvin",
        "color_temp",
        "kelvin",
        "xy_color",
        "hs_color",
        "rgb_color",
        "rgbw_color",
        "rgbww_color",
        "color_name",
        "white",
    }
)
OUTSIDE_GRACE = timedelta(seconds=5)
"""After a transition ends, reports may still come late: wait this long before
taking a change reported by the lamp itself as someone's doing."""
PARAMS = "params"
INSTANT = "_instant"
"""Marks the fields of a completed switch-on that must leave without transition."""
INTERCEPT_GRACE = timedelta(seconds=5)
"""A lamp switched on by an intercepted command is not switched on again meanwhile."""


def parts_of_command(keys: set[str]) -> frozenset[str]:
    """Return what a light command with these keys takes over (empty: plain on/off)."""
    extra = keys - PLAIN_KEYS
    if not extra:
        return frozenset()
    parts: set[str] = set()
    for key in extra:
        if key in BRIGHTNESS_KEYS:
            parts.add(PART_BRIGHTNESS)
        elif key in COLOUR_KEYS:
            parts.add(PART_COLOR)
        else:
            return ALL_PARTS
    return frozenset(parts)


def adapted_parts(adapt: str) -> frozenset[str]:
    """Return the parts a room adapts for its Adaptation select."""
    if adapt == ADAPT_BRIGHTNESS:
        return frozenset({PART_BRIGHTNESS})
    if adapt == ADAPT_COLOR:
        return frozenset({PART_COLOR})
    return ALL_PARTS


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
        self.instant_on = instant_on_lamps(entry)
        """Lamps switched on without transition."""
        self.start_levels = start_levels(entry)
        """Level (share) each lamp that has one is switched on at, before going lower."""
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
        self.intercept = bool(options.get(CONF_INTERCEPT, DEFAULT_INTERCEPT))
        self.detect_outside = bool(options.get(CONF_DETECT_OUTSIDE, DEFAULT_DETECT_OUTSIDE))
        self.expected: dict[str, LampCommand] = {}
        """What each lit lamp was last asked for (brightness and colour), to tell a
        change made outside Home Assistant from our own transitions."""
        self.intercepting: dict[str, str] = {}
        """Lamps of a switch-on command about to be completed, by context id."""
        self.intercepted: dict[str, datetime] = {}
        """When each lamp was last switched on by a completed command."""
        self.interceptor_ready = False
        """True once the switch-on commands go through the interceptor."""
        self._descend: dict[str, LampCommand] = {}
        """Lamps of a completed switch-on lit at their start level, with their target."""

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
        entry.async_on_unload(async_setup_interceptor(self.hass, self))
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
        parts = parts_of_command(set(service_data))
        if lamps:
            self._sorted.append(event.context.id)
        for lamp in sorted(lamps):
            room_id = self.coordinator.room_of_lamp[lamp]
            # A change to a part the room does not adapt is not manual control.
            taken = parts & adapted_parts(self.coordinator.controls[room_id].adapt)
            state = self.hass.states.get(lamp)
            was_on = state is not None and state.state == STATE_ON
            turns_on = service == SERVICE_TURN_ON or (service == SERVICE_TOGGLE and not was_on)
            if taken and turns_on:
                if not was_on:
                    # Switched on with its own brightness or colour: adopted for the rest.
                    self._switched(lamp, on=True)
                self._take_over(lamp, taken)
                continue
            if parts and not taken and service == SERVICE_TURN_ON and was_on:
                continue  # only a part the room leaves alone changed
            if turns_on and not was_on and not parts:
                self._flag_intercept(lamp, event.context.id)
            self._switched(lamp, on=turns_on)
        if lamps:
            self.coordinator.async_recompute()

    def _flag_intercept(self, lamp: str, context_id: str) -> None:
        """Mark a lamp the interceptor will switch on with the room's light."""
        if self.interceptor_ready and self.intercept:
            self.intercepting[lamp] = context_id

    @callback
    def _on_lamp_state(self, event: Event[EventStateChangedData]) -> None:
        """Notice a lamp switched on or off outside Home Assistant (wall switch)."""
        old, new = event.data["old_state"], event.data["new_state"]
        lamp = event.data["entity_id"]
        if new is not None and new.state != STATE_ON and new.state not in UNREACHABLE:
            # A lamp that stops answering keeps its adoption until it comes back.
            self.coordinator.adopted.discard(lamp)
            self.expected.pop(lamp, None)
        if old is None or new is None:
            return
        if old.state in UNREACHABLE and new.state == STATE_ON:
            self._came_back_on(lamp)
            return
        if old.state == STATE_ON and new.state == STATE_ON:
            self._changed_outside(lamp, old, new)
            return
        if not self._outside_switch(lamp, old, new):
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

    def _managed(self, lamp: str) -> bool:
        room_id = self.coordinator.room_of_lamp.get(lamp)
        return (
            room_id is not None
            and room_id not in self.coordinator.calibrating
            and self.coordinator.controls[room_id].automation
        )

    @callback
    def _came_back_on(self, lamp: str) -> None:
        """Handle a lamp that answers again and reports itself on (power back, network).

        Nothing to do for a lamp the room drives (lit room, adopted) or someone
        changed by hand: the next run gives it the room's light. Any other lamp
        lit itself: in a room that motion lights it goes off, since presence will
        light the room when needed; elsewhere it is adopted, as if switched on.
        """
        if not self._managed(lamp) or lamp in self.coordinator.manual:
            return
        room_id = self.coordinator.room_of_lamp[lamp]
        controls = self.coordinator.controls[room_id]
        if room_id in self.coordinator.lit or lamp in self.coordinator.adopted:
            self.coordinator.async_recompute()
            return
        config = self.coordinator.rooms[room_id]
        if controls.motion and config.presence_sensors:
            _LOGGER.debug("%s came back on by itself, switched off", lamp)
            self._send(lamp, OFF, self.hass.states.get(lamp), OFF_TRANSITION, priority=True)
            return
        if controls.adopt_external:
            _LOGGER.debug("%s came back on by itself, adopted", lamp)
            self.coordinator.adopt(lamp)
            self.coordinator.async_recompute()

    @callback
    def _changed_outside(self, lamp: str, old: State, new: State) -> None:
        """Take over the brightness or colour of a lit lamp changed outside Home Assistant."""
        if not self.detect_outside or not self._managed(lamp):
            return
        if self._ours(new.context) or new.context.id in self._sorted:
            return
        expected = self.expected.get(lamp)
        if expected is None:
            return  # never driven by us: nothing to protect
        room_id = self.coordinator.room_of_lamp[lamp]
        if not self.coordinator.controls[room_id].circadian:
            return
        now = dt_util.utcnow()
        until = self.busy_until.get(lamp)
        if (until is not None and now < until + OUTSIDE_GRACE) or lamp in self.dispatcher.pending:
            return  # our own transition, or its late reports
        sent = self._last_command.get(lamp)
        if sent is not None and now - sent < ECHO_WINDOW:
            return
        brightness, colour = outside_change(current_command(old), current_command(new), expected)
        parts = frozenset(
            part
            for part, changed in ((PART_BRIGHTNESS, brightness), (PART_COLOR, colour))
            if changed
        ) & adapted_parts(self.coordinator.controls[room_id].adapt)
        parts -= self.coordinator.parts_of(lamp)
        if parts:
            _LOGGER.debug("%s changed outside Home Assistant (%s)", lamp, sorted(parts))
            self._take_over(lamp, parts)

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
    def _take_over(self, lamp: str, parts: frozenset[str] = ALL_PARTS) -> None:
        room_id = self.coordinator.room_of_lamp[lamp]
        if not self.coordinator.controls[room_id].automation:
            return
        _LOGGER.debug("%s changed by hand (%s), left alone", lamp, sorted(parts))
        self.dispatcher.cancel(lamp)
        self.intercepting.pop(lamp, None)
        self.coordinator.set_manual(lamp, parts=parts)
        if PART_BRIGHTNESS in self.coordinator.parts_of(lamp):
            self.coordinator.adopted.discard(lamp)
        self.coordinator.async_recompute()

    # --- completing switch-on commands (see ``interceptor``) -----------------

    def complete_switch_on(self, call: ServiceCall) -> list[dict[str, Any]] | None:
        """Return the calls that replace a plain switch-on command, or None to send it as is.

        The lamps were marked when the command was sorted (``_on_service``). Lamps
        that need the same light share one call; the other lights of the command
        get it unchanged. A toggle is only completed when it switches every lamp
        it names on.
        """
        flagged = sorted(lamp for lamp, ctx in self.intercepting.items() if ctx == call.context.id)
        if not flagged:
            return None
        for lamp in flagged:
            del self.intercepting[lamp]
        data = dict(call.data)
        if not self.intercept or data.get(ATTR_ENTITY_ID) == ENTITY_MATCH_ALL:
            self.coordinator.async_recompute()
            return None
        selected = async_extract_referenced_entity_ids(self.hass, TargetSelection(data))
        lights = sorted(
            entity
            for entity in selected.referenced | selected.indirectly_referenced
            if entity.startswith(f"{LIGHT_DOMAIN}.")
        )
        # Home Assistant hands the light handler its options under "params".
        nested = isinstance(data.get(PARAMS), dict)
        given = data[PARAMS] if nested else data
        commands: dict[str, dict[str, Any]] = {}
        for lamp in flagged:
            fields = self._switch_on_fields(lamp, given)
            if fields:
                commands[lamp] = fields
        others = [light for light in lights if light not in commands]
        if not commands or (call.service == SERVICE_TOGGLE and others):
            for lamp in commands:
                self._descend.pop(lamp, None)
            self.coordinator.async_recompute()  # the controller lights them as before
            return None
        params = {
            key: value
            for key, value in data.items()
            if key
            not in (ATTR_ENTITY_ID, ATTR_DEVICE_ID, ATTR_AREA_ID, ATTR_FLOOR_ID, ATTR_LABEL_ID)
        }
        shared: dict[tuple[Any, ...], list[str]] = {}
        for lamp, fields in commands.items():
            shared.setdefault(tuple(sorted(fields.items())), []).append(lamp)

        def completed(fields: dict[str, Any]) -> dict[str, Any]:
            if fields.pop(INSTANT, False):
                # Switched on without transition, whatever the caller asked.
                base = {key: value for key, value in params.items() if key != ATTR_TRANSITION}
                if nested:
                    inner = {
                        key: value
                        for key, value in params[PARAMS].items()
                        if key != ATTR_TRANSITION
                    }
                    return {**base, PARAMS: {**inner, **fields}}
                return {**base, **fields}
            if nested:
                return {**params, PARAMS: {**params[PARAMS], **fields}}
            return {**params, **fields}

        calls = [
            {**completed(dict(fields)), ATTR_ENTITY_ID: lamps} for fields, lamps in shared.items()
        ]
        if others:
            calls.append({**params, ATTR_ENTITY_ID: others})
        now = dt_util.utcnow()
        for lamp in commands:
            self.intercepted[lamp] = now
            self._last_command[lamp] = now
            self.busy_until[lamp] = now + timedelta(seconds=self._on_transition(lamp))
            if (target := self._descend.pop(lamp, None)) is not None:
                self.busy_until[lamp] = now + timedelta(seconds=START_WAIT + ON_TRANSITION)
                self.hass.loop.call_later(START_WAIT, self._finish_start, lamp, target)
        _LOGGER.debug("Switch-on completed with the room's light: %s", calls)
        return calls

    def _on_transition(self, lamp: str) -> float:
        """Return the transition of the command that switches a lamp on."""
        return 0.0 if lamp in self.instant_on else ON_TRANSITION

    def _start_brightness(self, lamp: str, command: LampCommand) -> int | None:
        """Return the brightness a lamp lights at first when its target is under its start level."""
        level = self.start_levels.get(lamp)
        if level is None or not command.on or command.brightness is None:
            return None
        start = max(1, round(255 * level))
        return start if command.brightness < start else None

    @callback
    def _finish_start(self, lamp: str, target: LampCommand) -> None:
        """Bring a lamp lit at its start level down to its target."""
        state = self.hass.states.get(lamp)
        if state is None or state.state != STATE_ON or lamp not in self.expected:
            return
        self._send(lamp, target, state, ON_TRANSITION, priority=True)

    @callback
    def resend_off(self, room_id: str) -> None:
        """Send the switch-off again to every lamp of a room that reports itself off.

        Used when the room's sensor still sees light with every lamp off: a lamp of
        a group may have missed the broadcast, and nobody knows which one.
        """
        config = self.coordinator.rooms.get(room_id)
        if config is None or not self.coordinator.controls[room_id].automation:
            return
        for lamp in config.room.lamps:
            state = self.hass.states.get(lamp.lamp_id)
            if state is None or state.state in UNREACHABLE or state.state == STATE_ON:
                continue
            self._send(lamp.lamp_id, OFF, state, OFF_TRANSITION, priority=True)

    def _switch_on_fields(self, lamp: str, data: dict[str, Any]) -> dict[str, Any] | None:  # noqa: PLR0912
        """Return the brightness and colour to add to a lamp's switch-on, or None."""
        room_id = self.coordinator.room_of_lamp.get(lamp)
        result = self.coordinator.data
        if room_id is None or result is None or room_id not in result.rooms:
            return None
        if not self._managed(lamp) or not self.coordinator.controls[room_id].circadian:
            return None
        lamp_state = self.hass.states.get(lamp)
        if lamp_state is None or lamp_state.state in UNREACHABLE:
            return None
        config = self.coordinator.rooms[room_id]
        lamp_obj = next((item for item in config.room.lamps if item.lamp_id == lamp), None)
        if lamp_obj is None:
            return None
        target = self._target(
            config,
            result.rooms[room_id],
            lamp_obj,
            lamp_state,
            by_presence=room_id in self.coordinator.lit,
        )
        if not target.on:
            return None
        if lamp in self.groups:
            # Groups flash when brightness and colour come together: the colour
            # follows with the adaptation.
            target = without(target, colour=True)
        self.remember(lamp, target)
        fields: dict[str, Any] = {}
        if target.brightness is not None:
            fields[ATTR_BRIGHTNESS] = target.brightness
        if target.kelvin is not None:
            fields[ATTR_COLOR_TEMP_KELVIN] = target.kelvin
        elif target.xy is not None:
            fields[ATTR_XY_COLOR] = target.xy
        if (start := self._start_brightness(lamp, target)) is not None:
            # Lit at its start level first; the target follows (``_finish_start``).
            fields[ATTR_BRIGHTNESS] = start
            self._descend[lamp] = target
        else:
            self._descend.pop(lamp, None)
        if lamp in self.instant_on or lamp in self._descend:
            # No transition at all: the caller's own is dropped too (see below).
            if fields:
                fields[INSTANT] = True
        elif fields and ATTR_TRANSITION not in data and _supports_transition(lamp_state):
            fields[ATTR_TRANSITION] = ON_TRANSITION
        return fields or None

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

    def _apply_room(self, config: RoomConfig, state: RoomState) -> None:  # noqa: PLR0912, PLR0915
        room_id = config.subentry_id
        controls = self.coordinator.controls[room_id]
        lit = self.coordinator.lit
        adopted = set(state.adopted_lamps)
        reason = state.decision.reason
        out = state.planned_out
        free = [lamp for lamp in config.room.lamps if lamp.lamp_id not in out]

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
            # Presence never switches task lamps on (see the coordinator's plan),
            # unless they stand in for missing Ambient lamps in the evening.
            task_scene = controls.scene in TASK_SCENES or state.task_on_presence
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
            if (
                lamp.lamp_id not in driven_ids
                and lamp.lamp_id not in out  # their colour may still follow the room
                and pending is not None
                and not pending.priority
            ):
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
            if target.on and not current.on and self._just_intercepted(lamp.lamp_id):
                continue  # being switched on with the room's light already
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
        self._follow_colour(config, state, out, urgent=urgent)

    def _follow_colour(
        self, config: RoomConfig, state: RoomState, out: frozenset[str], *, urgent: bool
    ) -> None:
        """Keep the colour of lit lamps dimmed by hand in line with the room."""
        controls = self.coordinator.controls[config.subentry_id]
        if not out or not controls.circadian or controls.adapt == ADAPT_BRIGHTNESS:
            return
        for lamp_id in sorted(out):
            if PART_COLOR in state.manual_parts.get(lamp_id, ALL_PARTS):
                continue
            lamp_state = self.hass.states.get(lamp_id)
            current = current_command(lamp_state)
            if not current.on or lamp_state is None:
                continue
            target = without(self._colour(config, state, lamp_id, lamp_state), brightness=True)
            group = lamp_id in self.groups
            if not visible_change(current, target, GROUP_STEPS if group else STEPS):
                continue
            if urgent:
                self._send(lamp_id, target, lamp_state, ON_TRANSITION, current=current)
            elif not self._in_transition(lamp_id):
                self._send(
                    lamp_id,
                    target,
                    lamp_state,
                    self.adapt_transition,
                    current=current,
                    delay=self._stagger(config.subentry_id),
                )

    def _colour(
        self, config: RoomConfig, state: RoomState, lamp_id: str, lamp_state: State
    ) -> LampCommand:
        """Return the room's colour for a lamp, as a command at full level."""
        caps = capabilities(lamp_state, config.gammas.get(lamp_id, 1.0))
        if lamp_id in self._white_only:
            caps = caps.white_only()
        return lamp_command(
            1.0,
            state.plan.target.cct_kelvin,
            caps,
            red=lamp_id in config.red_lamps and state.plan.target.phase is Phase.NIGHT,
        )

    def _just_intercepted(self, lamp: str) -> bool:
        """Return True while a lamp is being switched on by a completed command."""
        if lamp in self.intercepting:
            return True
        at = self.intercepted.get(lamp)
        return at is not None and dt_util.utcnow() - at < INTERCEPT_GRACE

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
        command = lamp_command(
            level,
            state.plan.target.cct_kelvin,
            caps,
            red=lamp.lamp_id in config.red_lamps and state.plan.target.phase is Phase.NIGHT,
        )
        # Parts the room does not adapt, or that someone changed by hand, are left alone.
        adapt = self.coordinator.controls[config.subentry_id].adapt
        return without(
            command,
            brightness=adapt == ADAPT_COLOR,
            colour=adapt == ADAPT_BRIGHTNESS
            or PART_COLOR in state.manual_parts.get(lamp.lamp_id, frozenset()),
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

    def _send(  # noqa: PLR0912 - start level and split commands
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
        self.remember(lamp, command)
        if command.on:
            self._last_off.pop(lamp, None)
            self._rebounded.discard(lamp)
        else:
            self._last_off[lamp] = now
        group = lamp in self.groups
        switching_on = command.on and not current_command(state).on
        if not _supports_transition(state) or (switching_on and lamp in self.instant_on):
            transition = 0.0
        service = SERVICE_TURN_ON if command.on else SERVICE_TURN_OFF
        start = self._start_brightness(lamp, command) if switching_on else None
        if start is not None:
            # Lit at its start level without transition, then down to the target.
            first: dict[str, Any] = {ATTR_ENTITY_ID: lamp, ATTR_BRIGHTNESS: start}
            if not group:
                if command.kelvin is not None:
                    first[ATTR_COLOR_TEMP_KELVIN] = command.kelvin
                elif command.xy is not None:
                    first[ATTR_XY_COLOR] = command.xy
            rest, rest_transition, split = self._calls(
                lamp, command, ON_TRANSITION if _supports_transition(state) else 0.0, group, None
            )
            if rest_transition:
                for call in rest:
                    call[ATTR_TRANSITION] = rest_transition
            job_calls = [(service, first, context, 0.0)] + [
                (service, call, context, rest_transition) for call in rest
            ]
            split_delay = max(START_WAIT, split)
        else:
            calls, transition, split_delay = self._calls(lamp, command, transition, group, current)
            if transition:
                for call in calls:
                    call[ATTR_TRANSITION] = transition
            job_calls = [(service, call, context, transition) for call in calls]
        job = Job(
            lamp=lamp,
            calls=job_calls,
            priority=priority,
            exempt=priority and command.on,
            group=group,
            not_before=now.timestamp() + delay,
            split_delay=split_delay,
            key=(command, priority),
        )
        if self.dispatcher.submit(job):
            self._pump()

    def remember(self, lamp: str, command: LampCommand) -> None:
        """Keep what a lamp was asked for; a part left out keeps its previous value."""
        if not command.on:
            self.expected.pop(lamp, None)
            return
        before = self.expected.get(lamp, OFF)
        colour = command.kelvin is not None or command.xy is not None
        self.expected[lamp] = LampCommand(
            on=True,
            brightness=command.brightness if command.brightness is not None else before.brightness,
            kelvin=command.kelvin if colour else before.kelvin,
            xy=command.xy if colour else before.xy,
        )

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
            "instant_on": sorted(self.instant_on),
            "start_levels_pct": {
                lamp: round(level * 100) for lamp, level in sorted(self.start_levels.items())
            },
            "intercept": self.intercept,
            "interceptor_ready": self.interceptor_ready,
            "detect_outside_changes": self.detect_outside,
            "expected": {
                lamp: {
                    "brightness": command.brightness,
                    "kelvin": command.kelvin,
                    "xy": command.xy,
                }
                for lamp, command in sorted(self.expected.items())
            },
            "in_transition": sorted(lamp for lamp, until in self.busy_until.items() if until > now),
            "room_offsets_s": {
                room_id: round(self._stagger(room_id), 1) for room_id in self.coordinator.rooms
            },
        }
