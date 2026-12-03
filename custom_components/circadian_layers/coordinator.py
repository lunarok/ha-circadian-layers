"""Coordinator: gathers presence, light level, sun and time, then runs the engine.

It recomputes every minute and whenever a presence or light sensor changes.
Lights are not driven yet: the plan is only exposed through entities.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from typing import TYPE_CHECKING, Any

from astral.sun import elevation as solar_elevation
from homeassistant.const import STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.event import (
    async_track_point_in_utc_time,
    async_track_state_change_event,
)
from homeassistant.helpers.sun import get_astral_observer
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import (
    CONF_AREA,
    CONF_BEDTIME,
    CONF_HIGHER_NEEDS,
    CONF_ILLUMINANCE_SENSOR,
    CONF_LAYER,
    CONF_LIGHT,
    CONF_LUMENS,
    CONF_MIN_LEVEL,
    CONF_NIGHT_WITHOUT_NIGHT_LAMP,
    CONF_OFF_DELAY,
    CONF_PRESENCE_SENSORS,
    CONF_PRIMARY,
    CONF_PROFILE,
    CONF_ROOM,
    CONF_SURFACE,
    CONF_USAGE,
    CONF_WAKE_TIME,
    DEFAULT_BEDTIME,
    DEFAULT_MIN_LEVEL_PCT,
    DEFAULT_OFF_DELAY_MIN,
    DEFAULT_PROFILE,
    DEFAULT_SURFACE,
    DEFAULT_USAGE,
    DEFAULT_WAKE_TIME,
    DOMAIN,
    NIGHT_OFF,
    PROFILE_STRICT,
    SUBENTRY_LAMP,
    SUBENTRY_ROOM,
)
from .engine import curves
from .engine.decision import Decision, Reason, decide
from .engine.defaults import (
    HIGHER_NEEDS_FACTOR,
    ROOM_USAGE_TARGETS_LUX,
    TASK_LAYER_SHARE,
    Layer,
    RoomUsage,
)
from .engine.distribution import Lamp
from .engine.plan import Room, RoomPlan, plan_room
from .engine.scenes import Scene
from .engine.schedule import CircadianClock, circadian_clock

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry, ConfigSubentry

_LOGGER = logging.getLogger(__package__)

UPDATE_INTERVAL = timedelta(minutes=1)
RISING_PROBE = timedelta(minutes=5)
IGNORED_STATES = (STATE_UNAVAILABLE, STATE_UNKNOWN)


@dataclass(frozen=True)
class RoomConfig:
    """A room as configured in its subentry, with its lamps."""

    subentry_id: str
    title: str
    area_id: str | None
    room: Room
    presence_sensors: tuple[str, ...]
    illuminance_sensor: str | None
    off_delay: timedelta


@dataclass
class RoomControls:
    """What the user changes at runtime for a room (restored by the entities)."""

    automation: bool = True
    scene: Scene = Scene.NORMAL
    ignored_sensors: set[str] = field(default_factory=set)


@dataclass(frozen=True)
class RoomState:
    """Result of one computation for a room."""

    presence: bool
    measured_lux: float | None
    plan: RoomPlan
    decision: Decision


@dataclass(frozen=True)
class CircadianData:
    """Result of one computation for the household."""

    clock: CircadianClock
    sun_elevation: float
    sun_rising: bool
    rooms: dict[str, RoomState]


def _parse_time(value: str) -> time:
    return time.fromisoformat(value)


def build_rooms(entry: ConfigEntry) -> dict[str, RoomConfig]:
    """Turn the room and lamp subentries into engine rooms."""
    lamps: dict[str, list[Lamp]] = {}
    for subentry in entry.subentries.values():
        if subentry.subentry_type != SUBENTRY_LAMP:
            continue
        data = subentry.data
        lamps.setdefault(data[CONF_ROOM], []).append(
            Lamp(
                lamp_id=data[CONF_LIGHT],
                layer=Layer(data[CONF_LAYER]),
                max_lumens=float(data[CONF_LUMENS]),
                min_level=float(data.get(CONF_MIN_LEVEL, DEFAULT_MIN_LEVEL_PCT)) / 100,
                primary=bool(data.get(CONF_PRIMARY, False)),
            )
        )
    return {
        subentry_id: _room_config(subentry, tuple(lamps.get(subentry_id, ())))
        for subentry_id, subentry in entry.subentries.items()
        if subentry.subentry_type == SUBENTRY_ROOM
    }


def _room_config(subentry: ConfigSubentry, lamps: tuple[Lamp, ...]) -> RoomConfig:
    data = subentry.data
    usage = RoomUsage(data.get(CONF_USAGE, DEFAULT_USAGE))
    day, evening, night = ROOM_USAGE_TARGETS_LUX[usage]
    room = Room(
        area_m2=float(data.get(CONF_SURFACE, DEFAULT_SURFACE)),
        targets=curves.VisualTargets(day=day, evening=evening, night=night),
        lamps=lamps,
        task_share=TASK_LAYER_SHARE[usage],
        sleeping_room=usage is RoomUsage.BEDROOM,
        need_factor=HIGHER_NEEDS_FACTOR if data.get(CONF_HIGHER_NEEDS) else 1.0,
        night_fallback_to_ambient=data.get(CONF_NIGHT_WITHOUT_NIGHT_LAMP) != NIGHT_OFF,
    )
    return RoomConfig(
        subentry_id=subentry.subentry_id,
        title=subentry.title,
        area_id=data.get(CONF_AREA),
        room=room,
        presence_sensors=tuple(data.get(CONF_PRESENCE_SENSORS, ())),
        illuminance_sensor=data.get(CONF_ILLUMINANCE_SENSOR),
        off_delay=timedelta(minutes=float(data.get(CONF_OFF_DELAY, DEFAULT_OFF_DELAY_MIN))),
    )


class CircadianCoordinator(DataUpdateCoordinator[CircadianData]):
    """Runs the engine for every room of the entry."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Read the configuration; runtime controls start at their defaults."""
        super().__init__(
            hass,
            logger=_LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
            always_update=True,
        )
        options = entry.options
        self.bedtime = _parse_time(options.get(CONF_BEDTIME, DEFAULT_BEDTIME))
        self.wake_time = _parse_time(options.get(CONF_WAKE_TIME, DEFAULT_WAKE_TIME))
        profile = options.get(CONF_PROFILE, DEFAULT_PROFILE)
        self.profile = (
            curves.PROFILE_STRICT if profile == PROFILE_STRICT else curves.PROFILE_MODERATE
        )
        self.rooms = build_rooms(entry)
        self.controls = {room_id: RoomControls() for room_id in self.rooms}
        self.sleep_mode = False
        self.absence_pause = False
        self._last_presence: datetime | None = None
        # States older than this were not seen changing (Home Assistant just
        # started or the entry reloaded): an "off" then says nothing about when
        # someone was last there.
        self._started = dt_util.utcnow()
        self._was_bright: dict[str, bool] = {}
        self._presence_timers: dict[str, Any] = {}
        self._observer = get_astral_observer(hass)

    # --- lifecycle ---------------------------------------------------------

    @callback
    def async_start(self) -> None:
        """Follow the sensors; call once the first refresh is done."""
        watched = {
            entity_id
            for config in self.rooms.values()
            for entity_id in (*config.presence_sensors, config.illuminance_sensor)
            if entity_id
        }
        if watched:
            self.config_entry.async_on_unload(
                async_track_state_change_event(self.hass, sorted(watched), self._on_sensor)
            )
        self.config_entry.async_on_unload(self._cancel_timers)

    @callback
    def _cancel_timers(self) -> None:
        for cancel in self._presence_timers.values():
            cancel()
        self._presence_timers.clear()

    @callback
    def _on_sensor(self, _event: Event[EventStateChangedData]) -> None:
        self.async_recompute()

    @callback
    def async_recompute(self, *_: Any) -> None:
        """Recompute now and notify the entities."""
        self.async_set_updated_data(self.compute())

    async def _async_update_data(self) -> CircadianData:
        return self.compute()

    # --- inputs ------------------------------------------------------------

    def _sun(self, now: datetime) -> tuple[float, bool]:
        current = solar_elevation(self._observer, now)
        later = solar_elevation(self._observer, now + RISING_PROBE)
        return current, later > current

    def _presence(self, config: RoomConfig, now: datetime) -> bool:
        """Any enabled sensor on, or the last one went off less than ``off_delay`` ago."""
        ignored = self.controls[config.subentry_id].ignored_sensors
        last_off: datetime | None = None
        for entity_id in config.presence_sensors:
            if entity_id in ignored:
                continue
            state = self.hass.states.get(entity_id)
            if state is None or state.state in IGNORED_STATES:
                continue
            if state.state == STATE_ON:
                self._seen(now)
                return True
            if state.last_changed <= self._started:
                continue
            if last_off is None or state.last_changed > last_off:
                last_off = state.last_changed
        if last_off is None:
            return False
        self._seen(last_off)
        until = last_off + config.off_delay
        if until <= now:
            return False
        self._schedule_presence_end(config.subentry_id, until)
        return True

    def _seen(self, moment: datetime) -> None:
        if self._last_presence is None or moment > self._last_presence:
            self._last_presence = moment

    def _schedule_presence_end(self, room_id: str, when: datetime) -> None:
        if cancel := self._presence_timers.pop(room_id, None):
            cancel()

        @callback
        def _expired(_now: datetime) -> None:
            self._presence_timers.pop(room_id, None)
            self.async_recompute()

        self._presence_timers[room_id] = async_track_point_in_utc_time(
            self.hass, _expired, when + timedelta(seconds=1)
        )

    def _awake(self, now: datetime) -> bool:
        """Return True once someone was detected after the last wake time."""
        local = dt_util.as_local(now)
        wake = local.replace(
            hour=self.wake_time.hour,
            minute=self.wake_time.minute,
            second=self.wake_time.second,
            microsecond=0,
        )
        if wake > local:
            wake -= timedelta(days=1)
        return self._last_presence is not None and self._last_presence >= wake

    def _illuminance(self, config: RoomConfig) -> float | None:
        if not config.illuminance_sensor:
            return None
        state = self.hass.states.get(config.illuminance_sensor)
        try:
            return float(state.state) if state else None
        except ValueError:
            return None

    # --- computation -------------------------------------------------------

    def compute(self, now: datetime | None = None) -> CircadianData:
        """Run the engine for every room."""
        now = now or dt_util.utcnow()
        elevation, rising = self._sun(now)
        presences = {room_id: self._presence(c, now) for room_id, c in self.rooms.items()}
        clock = circadian_clock(
            dt_util.as_local(now),
            bedtime=self.bedtime,
            wake_time=self.wake_time,
            sun_elevation=elevation,
            sun_rising=rising,
            sleep_mode=self.sleep_mode,
            awake=self._awake(now),
        )
        rooms = {
            room_id: self._room_state(config, clock, elevation, presences[room_id])
            for room_id, config in self.rooms.items()
        }
        return CircadianData(clock=clock, sun_elevation=elevation, sun_rising=rising, rooms=rooms)

    def _room_state(
        self, config: RoomConfig, clock: CircadianClock, elevation: float, presence: bool
    ) -> RoomState:
        controls = self.controls[config.subentry_id]
        plan = plan_room(
            config.room,
            clock,
            sun_elevation=elevation,
            profile=self.profile,
            scene=controls.scene,
        )
        measured = self._illuminance(config)
        decision = decide(
            automation_enabled=controls.automation,
            allowed=True,
            absence_pause=self.absence_pause,
            presence=presence,
            target_lux=plan.target.visual_lux,
            # Cleaning lights the room whatever the daylight.
            measured_lux=None if controls.scene is Scene.CLEANING else measured,
            was_bright_enough=self._was_bright.get(config.subentry_id, False),
        )
        self._was_bright[config.subentry_id] = decision.reason is Reason.BRIGHT_ENOUGH
        return RoomState(presence=presence, measured_lux=measured, plan=plan, decision=decision)
