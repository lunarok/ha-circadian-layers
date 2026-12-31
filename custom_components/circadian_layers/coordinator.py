"""Coordinator: gathers presence, light level, sun and time, then runs the engine.

It recomputes every minute and whenever a presence or light sensor changes.
The light controller (``controller.py``) applies the result to the lamps.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime, time, timedelta
from typing import TYPE_CHECKING, Any

from astral.sun import elevation as solar_elevation
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import (
    async_track_point_in_time,
    async_track_point_in_utc_time,
    async_track_state_change_event,
)
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.helpers.sun import get_astral_observer
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import (
    ADAPT_BOTH,
    ALL_PARTS,
    CHECK_ON,
    CONF_ALLOW_ENTITY,
    CONF_ALLOWED_FROM,
    CONF_ALLOWED_UNTIL,
    CONF_AREA,
    CONF_BEDTIME,
    CONF_BEDTIME_ENTITY,
    CONF_CHECK_LAMP_EFFECT,
    CONF_CLOUD_ATTENUATION,
    CONF_CLOUD_DELAY,
    CONF_CLOUD_EXPONENT,
    CONF_CUSTOM_EVENING_EDI,
    CONF_CUSTOM_EVENING_KELVIN,
    CONF_CUSTOM_LATE_EDI,
    CONF_CUSTOM_LATE_KELVIN,
    CONF_CUSTOM_NIGHT_EDI_BEDROOM,
    CONF_CUSTOM_NIGHT_EDI_OTHER,
    CONF_CUSTOM_NIGHT_KELVIN,
    CONF_CUSTOM_TASK_EXEMPT,
    CONF_DAY_LEVEL,
    CONF_DAYLIGHT,
    CONF_ENTITY,
    CONF_EVENING_KELVIN_SHIFT,
    CONF_EVENING_LEVEL,
    CONF_FALLBACKS,
    CONF_GAMMA,
    CONF_HIGHER_NEEDS,
    CONF_ILLUMINANCE_FALLBACK,
    CONF_ILLUMINANCE_SENSOR,
    CONF_LAMP_COUNT,
    CONF_LAYER,
    CONF_LINKED_AMBIENT,
    CONF_LINKED_ROOMS,
    CONF_LUMENS,
    CONF_LUX_FACTOR,
    CONF_LUX_OFFSET,
    CONF_MANUAL_SCOPE,
    CONF_MANUAL_TIMEOUT,
    CONF_MAX_KELVIN,
    CONF_MIN_LEVEL,
    CONF_MODE,
    CONF_MORNING_LEVEL,
    CONF_NIGHT_WITHOUT_NIGHT_LAMP,
    CONF_OFF_DELAY,
    CONF_ONOFF_THRESHOLD,
    CONF_OUTDOOR_DARK_LUX,
    CONF_OUTDOOR_KELVIN,
    CONF_OUTDOOR_LATE_FROM,
    CONF_OUTDOOR_LATE_LEVEL,
    CONF_OUTDOOR_LEVEL,
    CONF_OUTDOOR_MODE,
    CONF_PERIOD_SETTINGS,
    CONF_PREFER_RED,
    CONF_PRESENCE_SENSORS,
    CONF_PRIMARY,
    CONF_PROFILE,
    CONF_SCHEDULE_FROM,
    CONF_SCHEDULE_UNTIL,
    CONF_STALE_MIN,
    CONF_SURFACE,
    CONF_TRANSMISSION,
    CONF_USAGE,
    CONF_USE_GLOBAL_FALLBACK,
    CONF_WAKE_ENTITY,
    CONF_WAKE_MAX_DELAY,
    CONF_WAKE_ON_MOTION,
    CONF_WAKE_TIME,
    CUSTOM_PROFILE_DEFAULTS,
    DAYLIGHT_ON,
    DAYLIGHT_STATUS_ACTIVE,
    DAYLIGHT_STATUS_LEARNING,
    DAYLIGHT_STATUS_NO_SENSOR,
    DAYLIGHT_STATUS_OFF,
    DEFAULT_BEDTIME,
    DEFAULT_DAYLIGHT,
    DEFAULT_GAMMA,
    DEFAULT_LAYER,
    DEFAULT_LEVEL_PCT,
    DEFAULT_LINKED_AMBIENT_PCT,
    DEFAULT_MANUAL_SCOPE,
    DEFAULT_MANUAL_TIMEOUT_MIN,
    DEFAULT_MIN_LEVEL_PCT,
    DEFAULT_OFF_DELAY_MIN,
    DEFAULT_ONOFF_THRESHOLD_PCT,
    DEFAULT_PROFILE,
    DEFAULT_STALE_MIN,
    DEFAULT_SURFACE,
    DEFAULT_TRANSMISSION_PCT,
    DEFAULT_USAGE,
    DEFAULT_WAKE_MAX_DELAY_H,
    DEFAULT_WAKE_TIME,
    DOMAIN,
    EVENT_MANUAL_CONTROL,
    EVENT_ROOM_AWAKE,
    MANUAL_SCOPE_ALL,
    NIGHT_OFF,
    NOT_ALLOWED_ENTITY,
    NOT_ALLOWED_SCHEDULE,
    PART_BRIGHTNESS,
    PROFILE_CUSTOM,
    PROFILE_MODERATE,
    PROFILE_STRICT,
    SUBENTRY_ROOM,
)
from .engine import anomaly as an
from .engine import curves, outdoor
from .engine import daylight as dl
from .engine.apply import LampCapabilities
from .engine.decision import Decision, Reason, decide, decide_outdoor
from .engine.defaults import (
    HIGHER_NEEDS_FACTOR,
    ROOM_USAGE_TARGETS_LUX,
    TASK_LAYER_SHARE,
    WAKE_LATEST_DELAY_HOURS,
    Layer,
    Phase,
    RoomUsage,
)
from .engine.distribution import Lamp
from .engine.illuminance import Conversion, ConversionMode, to_lux
from .engine.photometry import brightness_to_level, lux_for_lumens
from .engine.plan import NIGHT_CLOCK, Room, RoomPlan, plan_fixed_level, plan_room, task_stands_in
from .engine.scenes import TASK_SCENES, Scene
from .engine.schedule import CircadianClock, between_bed_and_wake, circadian_clock
from .engine.wake import for_a_later_night, last_occurrence, wake_step
from .lamps import (
    GROUP_MEMBER_ATTRIBUTES,
    area_lights,
    entity_area,
    is_hidden,
    room_lamps,
    room_zone,
    zones_snapshot,
)
from .lamps import enabled as lamp_enabled
from .period_settings import PeriodSetting, PeriodSettings, parse_settings

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry, ConfigSubentry

_LOGGER = logging.getLogger(__package__)

UPDATE_INTERVAL = timedelta(minutes=1)
STORAGE_VERSION = 1
SAVE_DELAY = 5  # seconds
RISING_PROBE = timedelta(minutes=5)
TIME_ENTITY_GRACE = timedelta(minutes=5)
"""Time left to a bedtime or wake entity to appear, once Home Assistant has started."""
IGNORED_STATES = (STATE_UNAVAILABLE, STATE_UNKNOWN)
DAYLIGHT_MAX_AGE = 3600.0
UNMANAGED_REFRESH = 600.0
"""Seconds between two readings of the lights of a room's area it does not drive."""
"""Seconds a daylight estimate is used while the lamps keep changing."""
UNAVAILABLE_LAMP_STATES = (STATE_UNAVAILABLE, STATE_UNKNOWN)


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
    lux_offset: float = 0.0
    lux_factor: float = 1.0
    """Correction of a sensor that does not report lux: (value - offset) * factor."""
    gammas: dict[str, float] = field(default_factory=dict)
    """Dimming curve of each lamp, by light entity id."""
    red_lamps: frozenset[str] = frozenset()
    """Lamps that use red instead of warm white at night, when they can."""
    allowed_from: time | None = None
    allowed_until: time | None = None
    """Daily window in which presence may switch the room on (both or neither)."""
    allow_entity: str | None = None
    """Entity that must be on for presence to switch the room on."""
    outdoor: outdoor.OutdoorSettings | None = None
    """Settings of an outdoor room (None: indoor)."""
    illuminance_fallback: str | None = None
    """Sensor read when the room's own is missing (often another room's), before the chain."""
    use_global_fallback: bool = True
    transmission: float = DEFAULT_TRANSMISSION_PCT / 100
    """Share of the outdoor light (household chain) that reaches the room."""
    linked_rooms: frozenset[str] = frozenset()
    """Rooms of the same open space (subentry ids), as configured in this room."""
    linked_ambient: float = DEFAULT_LINKED_AMBIENT_PCT / 100
    bedtime: time | None = None
    """The room's own bedtime (None: the household's)."""
    bedtime_entity: str | None = None
    """Entity that gives the room's bedtime; it comes before the fixed one."""
    wake_time: time | None = None
    """The room's own wake time (None: the household's)."""
    wake_entity: str | None = None
    wake_on_motion: bool = False
    """Past the wake time, wait for a new detection before the day sensor settings and
    before presence switches the room on."""
    wake_max_delay: timedelta = timedelta(hours=DEFAULT_WAKE_MAX_DELAY_H)
    profile: str | None = None
    """The room's own circadian profile (None: the household's)."""
    daylight: bool = DEFAULT_DAYLIGHT
    stale_after: timedelta | None = timedelta(minutes=DEFAULT_STALE_MIN)
    """Silence of the room's own sensors (and their devices) before they count as
    frozen; None: never (only unavailability sends the room to its fallbacks)."""
    """Daylight compensation with the room's own sensor (closed loop)."""
    period_settings: tuple[PeriodSetting, ...] = ()
    """Sensor settings with a day and a night value (see ``period_settings``)."""
    check_lamp_effect: bool | None = None
    """Look for lamps without effect (None: unless the light sensor is in another area)."""
    zone: str | None = None
    """Name of the zone of the area (None: its main zone)."""


@dataclass
class RoomControls:
    """What the user changes at runtime for a room (restored by the entities)."""

    automation: bool = True
    adopt_external: bool = True
    """Lamps switched on or off from outside (app, voice, button) follow the room."""
    motion: bool = True
    """Presence switches the room on and off."""
    circadian: bool = True
    """False: plain on/off, without computed brightness or colour."""
    scene: Scene = Scene.NORMAL
    ignored_sensors: set[str] = field(default_factory=set)
    intensity: float = 100.0
    """Room intensity entity, in % of the room's targets (changed without reloading)."""
    adapt: str = ADAPT_BOTH
    """What the room adapts: both, brightness only or colour only (Adaptation select)."""


@dataclass(frozen=True)
class RoomTiming:
    """The room's night: its times of the day and where it stands."""

    clock: CircadianClock
    bedtime: time
    wake_time: time
    wake_pending: bool = False
    """The wake time has passed and the room waits for a first motion."""


@dataclass(frozen=True)
class RoomState:
    """Result of one computation for a room."""

    presence: bool
    measured_lux: float | None
    plan: RoomPlan
    decision: Decision
    manual_lamps: tuple[str, ...] = ()
    """Lamps changed by hand (brightness, colour or both)."""
    manual_parts: Mapping[str, frozenset[str]] = field(default_factory=dict)
    """What was changed by hand on each of them. A lamp whose brightness was is left
    out of the plan; one whose colour only was keeps its brightness from the plan."""
    adopted_lamps: tuple[str, ...] = ()
    """Lamps switched on from outside and adopted by the room."""
    adopted_plan: RoomPlan | None = None
    """The room target shared by the adopted lamps alone (lamps the full plan leaves off)."""
    presence_ended: bool = False
    """True on the computation where the room just emptied."""
    not_allowed_by: str | None = None
    """What keeps presence from switching the room on: allow_entity or schedule."""
    unavailable_lamps: tuple[str, ...] = ()
    """Lamps that do not answer: left out of the plan and of the available lumens."""
    schedule_active: bool | None = None
    """Outdoor rooms with a schedule: whether the window is open (None: no schedule)."""
    reading: Reading | None = None
    """Where the measured level comes from."""
    fallback_since: datetime | None = None
    """When the room left its first light source (None: it uses it)."""
    task_on_presence: bool = False
    """Presence also drives the Task lamps (they stand in for missing Ambient lamps)."""
    timing: RoomTiming | None = None
    """The room's circadian clock and the times it follows."""

    def _with_manual(self, lamps: tuple[str, ...]) -> RoomState:
        """Return the state listing every manual lamp, partly manual ones included."""
        return replace(self, manual_lamps=lamps)

    @property
    def planned_out(self) -> frozenset[str]:
        """Lamps whose brightness was changed by hand: not switched or dimmed."""
        return frozenset(
            lamp for lamp, parts in self.manual_parts.items() if PART_BRIGHTNESS in parts
        )


@dataclass(frozen=True)
class CircadianData:
    """Result of one computation for the household."""

    clock: CircadianClock
    sun_elevation: float
    sun_rising: bool
    rooms: dict[str, RoomState]


def runtime_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    """Return the store that keeps the runtime state of an entry across restarts."""
    return Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}")


def _parse_time(value: str) -> time:
    return time.fromisoformat(value)


def build_rooms(entry: ConfigEntry) -> dict[str, RoomConfig]:
    """Turn the room subentries and their enabled lamps into engine rooms."""
    lamps: dict[str, list[Lamp]] = {}
    gammas: dict[str, dict[str, float]] = {}
    red: dict[str, set[str]] = {}
    for room_id, subentry in entry.subentries.items():
        if subentry.subentry_type != SUBENTRY_ROOM:
            continue
        for light, data in room_lamps(subentry.data).items():
            if not lamp_enabled(data):
                continue
            lamps.setdefault(room_id, []).append(
                Lamp(
                    lamp_id=light,
                    layer=Layer(data.get(CONF_LAYER, DEFAULT_LAYER)),
                    # A group of identical lamps: lumens of one lamp x number of lamps.
                    max_lumens=float(data[CONF_LUMENS]) * max(1, int(data.get(CONF_LAMP_COUNT, 1))),
                    min_level=float(data.get(CONF_MIN_LEVEL, DEFAULT_MIN_LEVEL_PCT)) / 100,
                    primary=bool(data.get(CONF_PRIMARY, False)),
                    onoff_threshold=float(
                        data.get(CONF_ONOFF_THRESHOLD, DEFAULT_ONOFF_THRESHOLD_PCT)
                    )
                    / 100,
                )
            )
            gammas.setdefault(room_id, {})[light] = float(data.get(CONF_GAMMA, DEFAULT_GAMMA))
            if data.get(CONF_PREFER_RED):
                red.setdefault(room_id, set()).add(light)
    return {
        subentry_id: _room_config(
            subentry,
            tuple(lamps.get(subentry_id, ())),
            gammas.get(subentry_id, {}),
            frozenset(red.get(subentry_id, ())),
            entry.options,
        )
        for subentry_id, subentry in entry.subentries.items()
        if subentry.subentry_type == SUBENTRY_ROOM
    }


def _lamp_available(state: Any) -> bool:
    return state is not None and state.state not in UNAVAILABLE_LAMP_STATES


def _lamp_modes(state: Any) -> Any:
    return state.attributes.get("supported_color_modes") if state is not None else None


def entity_moment(value: str) -> time | datetime | None:
    """Read a time of day, or a local date and time, from an entity's state (None if none)."""
    if value in IGNORED_STATES:
        return None
    try:
        return time.fromisoformat(value)
    except ValueError:
        pass
    if dt_util.parse_date(value) is not None:
        return None  # a date without time
    moment = dt_util.parse_datetime(value)
    if moment is None:
        return None
    return dt_util.as_local(moment) if moment.tzinfo is not None else moment


def entity_time(value: str) -> time | None:
    """Read a time of day from an input_datetime or a timestamp sensor (None if none)."""
    moment = entity_moment(value)
    if isinstance(moment, datetime):
        return moment.time().replace(microsecond=0)
    return moment


def _calibrated(config: RoomConfig) -> bool:
    """Return whether the room's own light sensor has a calibration."""
    return config.lux_offset != 0.0 or config.lux_factor != 1.0


def room_setting(
    data: Mapping[str, Any], household: Mapping[str, Any], key: str, default: float
) -> float:
    """Return the room's own value when it sets one, else the household's, else ``default``."""
    for source in (data, household):
        value = source.get(key)
        if value is not None and value != "":
            return float(value)
    return default


def _optional_time(value: str | None) -> time | None:
    return _parse_time(value) if value else None


def _room_config(
    subentry: ConfigSubentry,
    lamps: tuple[Lamp, ...],
    gammas: dict[str, float],
    red_lamps: frozenset[str] = frozenset(),
    household: Mapping[str, Any] | None = None,
) -> RoomConfig:
    data = subentry.data
    household = household or {}
    usage = RoomUsage(data.get(CONF_USAGE, DEFAULT_USAGE))
    day, evening, night = ROOM_USAGE_TARGETS_LUX.get(usage, (0.0, 0.0, None))

    def level(key: str) -> float:
        # Intensity in % of the default targets: the room's own, else the household's.
        return room_setting(data, household, key, DEFAULT_LEVEL_PCT) / 100

    room = Room(
        area_m2=float(data.get(CONF_SURFACE, DEFAULT_SURFACE)),
        targets=curves.VisualTargets(
            day=day * level(CONF_DAY_LEVEL),
            evening=evening * level(CONF_EVENING_LEVEL),
            night=night,
            morning=day * level(CONF_MORNING_LEVEL),
        ),
        lamps=lamps,
        task_share=TASK_LAYER_SHARE.get(usage, 0.0),
        sleeping_room=usage is RoomUsage.BEDROOM,
        need_factor=HIGHER_NEEDS_FACTOR if data.get(CONF_HIGHER_NEEDS) else 1.0,
        night_fallback_to_ambient=data.get(CONF_NIGHT_WITHOUT_NIGHT_LAMP) != NIGHT_OFF,
        # Coldest white: the room's own, else the household's, else none.
        max_cct=room_setting(data, household, CONF_MAX_KELVIN, 0.0) or None,
    )
    return RoomConfig(
        subentry_id=subentry.subentry_id,
        title=subentry.title,
        area_id=data.get(CONF_AREA),
        room=room,
        presence_sensors=tuple(data.get(CONF_PRESENCE_SENSORS, ())),
        illuminance_sensor=data.get(CONF_ILLUMINANCE_SENSOR),
        lux_offset=float(data.get(CONF_LUX_OFFSET, 0.0)),
        lux_factor=float(data.get(CONF_LUX_FACTOR, 1.0)),
        off_delay=timedelta(
            minutes=room_setting(data, household, CONF_OFF_DELAY, DEFAULT_OFF_DELAY_MIN)
        ),
        gammas=gammas,
        red_lamps=red_lamps,
        allowed_from=_optional_time(data.get(CONF_ALLOWED_FROM)),
        allowed_until=_optional_time(data.get(CONF_ALLOWED_UNTIL)),
        allow_entity=data.get(CONF_ALLOW_ENTITY),
        outdoor=outdoor_settings(data) if usage is RoomUsage.OUTDOOR else None,
        illuminance_fallback=data.get(CONF_ILLUMINANCE_FALLBACK) or None,
        use_global_fallback=bool(data.get(CONF_USE_GLOBAL_FALLBACK, True)),
        transmission=float(data.get(CONF_TRANSMISSION, DEFAULT_TRANSMISSION_PCT)) / 100,
        linked_rooms=frozenset(data.get(CONF_LINKED_ROOMS) or ()),
        linked_ambient=float(data.get(CONF_LINKED_AMBIENT, DEFAULT_LINKED_AMBIENT_PCT)) / 100,
        bedtime=_optional_time(data.get(CONF_BEDTIME)),
        bedtime_entity=data.get(CONF_BEDTIME_ENTITY) or None,
        wake_time=_optional_time(data.get(CONF_WAKE_TIME)),
        wake_entity=data.get(CONF_WAKE_ENTITY) or None,
        # An outdoor room has no night of its own to wake up from.
        wake_on_motion=bool(data.get(CONF_WAKE_ON_MOTION)) and usage is not RoomUsage.OUTDOOR,
        wake_max_delay=timedelta(
            hours=float(data.get(CONF_WAKE_MAX_DELAY) or DEFAULT_WAKE_MAX_DELAY_H)
        ),
        profile=data.get(CONF_PROFILE) or None,
        daylight=data.get(CONF_DAYLIGHT) == DAYLIGHT_ON
        if data.get(CONF_DAYLIGHT)
        else bool(household.get(CONF_DAYLIGHT, DEFAULT_DAYLIGHT)),
        stale_after=_stale_after(room_setting(data, household, CONF_STALE_MIN, DEFAULT_STALE_MIN)),
        period_settings=parse_settings(data.get(CONF_PERIOD_SETTINGS)),
        check_lamp_effect=data[CONF_CHECK_LAMP_EFFECT] == CHECK_ON
        if data.get(CONF_CHECK_LAMP_EFFECT)
        else None,
        zone=room_zone(data),
    )


def _stale_after(minutes: float) -> timedelta | None:
    return timedelta(minutes=minutes) if minutes > 0 else None


def build_profiles(options: Mapping[str, Any]) -> dict[str, curves.CircadianProfile]:
    """Return the circadian profiles by name, the custom one built from the options."""

    def value(key: str) -> Any:
        found = options.get(key)
        return CUSTOM_PROFILE_DEFAULTS[key] if found is None or found == "" else found

    return {
        PROFILE_MODERATE: curves.PROFILE_MODERATE,
        PROFILE_STRICT: curves.PROFILE_STRICT,
        PROFILE_CUSTOM: curves.custom_profile(
            evening_edi=float(value(CONF_CUSTOM_EVENING_EDI)),
            late_edi=float(value(CONF_CUSTOM_LATE_EDI)),
            evening_cct=float(value(CONF_CUSTOM_EVENING_KELVIN)),
            late_cct=float(value(CONF_CUSTOM_LATE_KELVIN)),
            night_edi_sleeping_room=float(value(CONF_CUSTOM_NIGHT_EDI_BEDROOM)),
            night_edi_other_room=float(value(CONF_CUSTOM_NIGHT_EDI_OTHER)),
            night_cct=float(value(CONF_CUSTOM_NIGHT_KELVIN)),
            task_exempt=bool(value(CONF_CUSTOM_TASK_EXEMPT)),
        ),
    }


def chain_conversion(item: dict[str, Any]) -> Conversion:
    """Read the conversion of one sensor of the household chain."""
    return Conversion(
        mode=ConversionMode(item.get(CONF_MODE, ConversionMode.LUX)),
        offset=float(item.get(CONF_LUX_OFFSET, 0.0)),
        factor=float(item.get(CONF_LUX_FACTOR, 1.0)),
        cloud_attenuation=float(item.get(CONF_CLOUD_ATTENUATION, Conversion.cloud_attenuation)),
        cloud_exponent=float(item.get(CONF_CLOUD_EXPONENT, Conversion.cloud_exponent)),
    )


@dataclass(frozen=True)
class Reading:
    """The light level a room decides on, and where it comes from."""

    lux: float
    raw: float | None
    entity: str
    rank: int
    """0: the room's sensor, 1: its own fallback, 2 and more: the household chain."""
    held: bool = False
    """True when lamps of another room light the sensor: the value read before is kept."""


def outdoor_settings(data: Any) -> outdoor.OutdoorSettings:
    """Read the settings of an outdoor room."""
    return outdoor.OutdoorSettings(
        mode=outdoor.OutdoorMode(data.get(CONF_OUTDOOR_MODE, outdoor.OutdoorMode.PRESENCE)),
        level=float(data.get(CONF_OUTDOOR_LEVEL, outdoor.DEFAULT_LEVEL * 100)) / 100,
        reduced_level=float(data.get(CONF_OUTDOOR_LATE_LEVEL, outdoor.DEFAULT_REDUCED_LEVEL * 100))
        / 100,
        reduced_from=_optional_time(data.get(CONF_OUTDOOR_LATE_FROM)),
        kelvin=float(data.get(CONF_OUTDOOR_KELVIN, outdoor.DEFAULT_KELVIN)),
        dark_lux=float(data.get(CONF_OUTDOOR_DARK_LUX, outdoor.DEFAULT_DARK_LUX)),
        schedule_from=_optional_time(data.get(CONF_SCHEDULE_FROM)),
        schedule_until=_optional_time(data.get(CONF_SCHEDULE_UNTIL)),
    )


class CircadianCoordinator(DataUpdateCoordinator[CircadianData]):
    """Runs the engine for every room of the entry."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:  # noqa: PLR0915 - one field per setting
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
        self.fixed_bedtime = _parse_time(options.get(CONF_BEDTIME, DEFAULT_BEDTIME))
        self.bedtime_entity: str | None = options.get(CONF_BEDTIME_ENTITY) or None
        self.fixed_wake_time = _parse_time(options.get(CONF_WAKE_TIME, DEFAULT_WAKE_TIME))
        self.wake_entity: str | None = options.get(CONF_WAKE_ENTITY) or None
        self.bedtime = self.fixed_bedtime
        self.wake_time = self.fixed_wake_time
        """Household times of the day (see ``_update_times``)."""
        self._room_times: dict[str, tuple[time, time]] = {}
        """Bedtime and wake time of each room at the last computation."""
        self._held_times: dict[str, time] = {}
        """Last time taken from each entity, by user and entity (saved)."""
        self._answered: set[str] = set()
        """Time entities that gave a time since the start."""
        self._armed: set[str] = set()
        """Rooms with "wake on first motion" that have not woken up since their night (saved)."""
        self._went_on: dict[str, datetime] = {}
        """When each presence sensor last went from off to on (seen while running)."""
        shift = float(options.get(CONF_EVENING_KELVIN_SHIFT, 0))
        self.profiles = {
            name: curves.shifted(profile, shift)
            for name, profile in build_profiles(options).items()
        }
        self.profile_name = options.get(CONF_PROFILE) or DEFAULT_PROFILE
        if self.profile_name not in self.profiles:
            self.profile_name = DEFAULT_PROFILE
        self.profile = self.profiles[self.profile_name]
        timeout = float(options.get(CONF_MANUAL_TIMEOUT, DEFAULT_MANUAL_TIMEOUT_MIN))
        self.manual_timeout = timedelta(minutes=timeout) if timeout > 0 else None
        self.manual_scope_all = (
            options.get(CONF_MANUAL_SCOPE, DEFAULT_MANUAL_SCOPE) == MANUAL_SCOPE_ALL
        )
        self.rooms = build_rooms(entry)
        self.fallbacks: tuple[tuple[str, Conversion], ...] = tuple(
            (item[CONF_ENTITY], chain_conversion(item))
            for item in options.get(CONF_FALLBACKS, ())
            if item.get(CONF_ENTITY)
        )
        self.stale_after = _stale_after(float(options.get(CONF_STALE_MIN, DEFAULT_STALE_MIN)))
        self._siblings: dict[str, tuple[str, ...]] = {}
        """Other sensors of the device of each light sensor (they show it is alive)."""
        self.anomalies: dict[str, an.AnomalyWatch] = {}
        """Watch of the gap between the measured light and the lamps, by room."""
        self._unmanaged: dict[str, tuple[float, tuple[str, ...]]] = {}
        """Lights of each room's area the room does not drive, with when they were listed."""
        self.room_of_lamp = {
            lamp.lamp_id: room_id for room_id, c in self.rooms.items() for lamp in c.room.lamps
        }
        self.zones = zones_snapshot(entry)
        """Lamps of each zone, to give them back when the zone is removed."""
        self.controls = {room_id: RoomControls() for room_id in self.rooms}
        self.lit: set[str] = set()
        self.calibrating: set[str] = set()
        """Rooms whose lamps the calibration assistant drives: the controller keeps off."""
        """Rooms lit by presence (the light controller keeps this up to date)."""
        self.adopted: set[str] = set()
        """Lamps switched on from outside and adopted (see ``RoomControls.adopt_external``)."""
        self._was_present: dict[str, bool] = {}
        self.manual: dict[str, datetime | None] = {}
        """Lamps changed by hand, with the time they return to automatic (None: when the
        room empties)."""
        self.manual_parts: dict[str, frozenset[str]] = {}
        """What was changed by hand on a manual lamp, when not everything."""
        self._sleep_mode = False
        self._sleep_since: datetime | None = None
        self._sleep_timer: Any = None
        self._sleep_at: datetime | None = None
        self._store: Store[dict[str, Any]] = runtime_store(hass, entry.entry_id)
        self._saved: dict[str, Any] | None = None
        self.absence_pause = False
        self._last_presence: datetime | None = None
        # States older than this were not seen changing (Home Assistant just
        # started or the entry reloaded): an "off" then says nothing about when
        # someone was last there.
        self._started = dt_util.utcnow()
        self.ready_since: datetime | None = None
        """When Home Assistant finished starting, or the entry loaded if later (None: not yet)."""
        self._went_off: dict[str, datetime] = {}
        """When each presence sensor last went from on to off (seen while running)."""
        self._was_bright: dict[str, bool] = {}
        self._dark: dict[str, bool] = {}
        self._sun_rising = True
        self._readings: dict[str, Reading | None] = {}
        self._clean: dict[tuple[str, str], tuple[float | None, datetime]] = {}
        """Last value of a sensor read while no other room's lamp lit it, by (room, sensor)."""
        self._fallback_since: dict[str, datetime] = {}
        """Outdoor rooms: whether it was dark at the last computation (hysteresis)."""
        self._presence_timers: dict[str, Any] = {}
        cloud = float(options.get(CONF_CLOUD_DELAY, dl.DEFAULT_CLOUD_DELAY_MIN))
        self.cloud_delay = max(0.0, cloud) * 60
        self.daylight_samples: dict[str, list[dl.Sample]] = {}
        """Stable readings of each room's own sensor with its lamps' output (learning)."""
        self._shares: dict[str, dict[str, float]] = {}
        self._daylight_filters: dict[str, dl.DaylightFilter] = {}
        self.daylight_status: dict[str, str] = {}
        self._observer = get_astral_observer(hass)
        self.controller: Any = None
        """The light controller, once started (for the diagnostics)."""
        self.period_settings = PeriodSettings(
            hass, {room_id: c.period_settings for room_id, c in self.rooms.items()}
        )
        """Sensor settings sent when each room enters or leaves the night."""

    # --- lifecycle ---------------------------------------------------------

    @callback
    def async_start(self) -> None:
        """Follow the sensors; call once the first refresh is done."""

        @callback
        def _ready(_hass: HomeAssistant) -> None:
            self.ready_since = dt_util.utcnow()

        self.config_entry.async_on_unload(async_at_started(self.hass, _ready))
        watched = {
            entity_id
            for config in self.rooms.values()
            for entity_id in (
                self.bedtime_entity,
                self.wake_entity,
                config.bedtime_entity,
                config.wake_entity,
                config.illuminance_fallback,
                *(entity for entity, _conversion in self.fallbacks),
                *config.presence_sensors,
                config.illuminance_sensor,
                config.allow_entity,
            )
            if entity_id
        }
        if watched:
            self.config_entry.async_on_unload(
                async_track_state_change_event(self.hass, sorted(watched), self._on_sensor)
            )
        lamps = sorted(self.room_of_lamp)
        if lamps:
            self.config_entry.async_on_unload(
                async_track_state_change_event(self.hass, lamps, self._on_lamp)
            )
        self.config_entry.async_on_unload(self._cancel_timers)
        self.period_settings.async_start()
        self.config_entry.async_on_unload(self.period_settings.async_stop)

    @callback
    def _on_lamp(self, event: Event[EventStateChangedData]) -> None:
        """Plan again when a lamp stops or starts answering, or changes capabilities."""
        old, new = event.data["old_state"], event.data["new_state"]
        if _lamp_available(old) != _lamp_available(new) or _lamp_modes(old) != _lamp_modes(new):
            self.async_recompute()

    @callback
    def _cancel_timers(self) -> None:
        for cancel in self._presence_timers.values():
            cancel()
        self._presence_timers.clear()
        if self._sleep_timer:
            self._sleep_timer()
            self._sleep_timer = None  # keep _sleep_at: it is saved and re-armed on load

    @callback
    def _on_sensor(self, event: Event[EventStateChangedData]) -> None:
        old, new = event.data["old_state"], event.data["new_state"]
        # Only a real departure starts the switch-off delay: a sensor coming back
        # as off after a restart or a dropout (unknown -> off) is not a presence.
        if old is not None and new is not None and old.state == STATE_ON and new.state != STATE_ON:
            self._went_off[event.data["entity_id"]] = new.last_changed
        # Likewise, a sensor coming back as on is not a new motion.
        if old is not None and new is not None and old.state == STATE_OFF and new.state == STATE_ON:
            self._went_on[event.data["entity_id"]] = new.last_changed
        self.async_recompute()

    @callback
    def async_recompute(self, *_: Any) -> None:
        """Recompute now and notify the entities."""
        self.async_set_updated_data(self.compute())

    async def _async_update_data(self) -> CircadianData:
        return self.compute()

    # --- sleep mode and manual control ------------------------------------

    @property
    def sleep_mode(self) -> bool:
        """Night everywhere until the first presence after the wake time."""
        return self._sleep_mode

    @sleep_mode.setter
    def sleep_mode(self, value: bool) -> None:
        if value and not self._sleep_mode:
            self._sleep_since = dt_util.utcnow()
            # Going to bed: lamps changed by hand during the evening follow the night.
            self.clear_manual()
        self._sleep_mode = value

    @callback
    def schedule_sleep(self, at: time | None = None) -> datetime:
        """Turn sleep mode on now, or at the next occurrence of ``at``; return when."""
        now = dt_util.now()
        if at is None:
            self._cancel_sleep_timer()
            self.sleep_mode = True
            self.async_recompute()
            return now
        when = now.replace(hour=at.hour, minute=at.minute, second=at.second, microsecond=0)
        if when <= now:
            when += timedelta(days=1)
        self._arm_sleep(when)
        self.async_recompute()  # saves the scheduled time
        return when

    def _cancel_sleep_timer(self) -> None:
        if self._sleep_timer:
            self._sleep_timer()
        self._sleep_timer = None
        self._sleep_at = None

    def _arm_sleep(self, when: datetime) -> None:
        self._cancel_sleep_timer()
        self._sleep_at = when

        @callback
        def _start(_now: datetime) -> None:
            self._sleep_timer = None
            self._sleep_at = None
            self.sleep_mode = True
            self._sleep_since = when
            self.async_recompute()

        self._sleep_timer = async_track_point_in_time(self.hass, _start, when)

    def sleep_started(self, since: datetime) -> None:
        """Set when the current sleep mode started (restored after a restart)."""
        if self._sleep_mode:
            self._sleep_since = since

    def _end_sleep_at_wake(self, now: datetime) -> None:
        """Turn sleep mode off once the night it started is over."""
        wake = self._last_wake(now, self.wake_time)
        if self._sleep_mode and self._sleep_over(now, wake, awake=self._awake(wake)):
            self._sleep_mode = False

    def _sleep_over(self, now: datetime, wake: datetime, *, awake: bool) -> bool:
        """Return True when the sleep mode in progress ended with this wake-up."""
        if self._sleep_since is None or wake <= self._sleep_since:
            return False
        return awake or now >= wake + timedelta(hours=WAKE_LATEST_DELAY_HOURS)

    def parts_of(self, lamp_id: str) -> frozenset[str]:
        """Return what was changed by hand on a lamp (empty: nothing, automatic)."""
        if lamp_id not in self.manual:
            return frozenset()
        return self.manual_parts.get(lamp_id, ALL_PARTS)

    @callback
    def set_manual(
        self,
        lamp_id: str,
        now: datetime | None = None,
        parts: frozenset[str] = ALL_PARTS,
    ) -> None:
        """Leave a lamp (or only its brightness or colour) to the user.

        Until the timeout or until its room empties. With the household option
        "everything", any change takes the whole lamp. Fires an event when the
        lamp, or a new part of it, comes under manual control.
        """
        now = now or dt_util.utcnow()
        if self.manual_scope_all:
            parts = ALL_PARTS
        before = self.parts_of(lamp_id)
        merged = before | parts
        self.manual[lamp_id] = now + self.manual_timeout if self.manual_timeout else None
        if merged == ALL_PARTS:
            self.manual_parts.pop(lamp_id, None)
        else:
            self.manual_parts[lamp_id] = merged
        if merged != before:
            room_id = self.room_of_lamp.get(lamp_id)
            config = self.rooms.get(room_id) if room_id else None
            self.hass.bus.async_fire(
                EVENT_MANUAL_CONTROL,
                {
                    "entity_id": lamp_id,
                    "room": config.title if config else None,
                    "area_id": config.area_id if config else None,
                    "zone": config.zone if config else None,
                    "parts": sorted(merged),
                },
            )

    def _forget_manual(self, lamp_id: str) -> None:
        self.manual.pop(lamp_id, None)
        self.manual_parts.pop(lamp_id, None)

    @callback
    def clear_manual(self, room_ids: set[str] | None = None) -> None:
        """Give the lamps of these rooms (all rooms when None) back to automatic."""
        for lamp_id in list(self.manual):
            if room_ids is None or self.room_of_lamp.get(lamp_id) in room_ids:
                self._forget_manual(lamp_id)

    @callback
    def clear_manual_lamps(self, lamp_ids: set[str]) -> None:
        """Give these lamps back to automatic."""
        for lamp_id in lamp_ids:
            self._forget_manual(lamp_id)

    @callback
    def adopt(self, lamp_id: str) -> None:
        """Take a lamp switched on from outside under the room's control."""
        self._forget_manual(lamp_id)
        self.adopted.add(lamp_id)

    @callback
    def adopt_lit(self, room_id: str) -> None:
        """Adopt the room's lamps that are on, when its Automation switch comes back on.

        Lamps switched on while the room was not managed would otherwise stay as
        they are until switched again. Manual lamps keep their delay; nothing is
        adopted when the room does not adopt external switching.
        """
        if not self.controls[room_id].adopt_external:
            return
        for lamp in self.rooms[room_id].room.lamps:
            state = self.hass.states.get(lamp.lamp_id)
            if state is not None and state.state == STATE_ON and lamp.lamp_id not in self.manual:
                self.adopted.add(lamp.lamp_id)

    def _expire_manual(self, now: datetime, ended: set[str]) -> None:
        """Drop lamps whose delay is over, and every lamp of rooms that just emptied."""
        for lamp_id, until in list(self.manual.items()):
            if (until is not None and until <= now) or self.room_of_lamp.get(lamp_id) in ended:
                self._forget_manual(lamp_id)

    def _presence_ended(self, presences: dict[str, bool]) -> set[str]:
        """Return the rooms that were occupied at the previous computation and are not now.

        Only this transition empties a room: a room whose sensors never saw anyone
        (or that has none) keeps the lamps someone switched on.
        """
        ended = {
            room_id
            for room_id, present in presences.items()
            if self._was_present.get(room_id, False) and not present
        }
        self._was_present = dict(presences)
        return ended

    # --- persistence ------------------------------------------------------

    def _snapshot(self) -> dict[str, Any]:
        """Return the runtime state that must survive a restart."""

        def iso(moment: datetime | None) -> str | None:
            return moment.isoformat() if moment else None

        return {
            "manual": {lamp: iso(until) for lamp, until in sorted(self.manual.items())},
            "manual_parts": {
                lamp: sorted(parts) for lamp, parts in sorted(self.manual_parts.items())
            },
            "adopted": sorted(self.adopted),
            "lit": sorted(self.lit),
            "was_present": sorted(r for r, present in self._was_present.items() if present),
            "last_presence": iso(self._last_presence),
            "sleep_since": iso(self._sleep_since) if self._sleep_mode else None,
            "sleep_at": iso(self._sleep_at),
            "dark": sorted(r for r, dark in self._dark.items() if dark),
            "fallback_since": {r: iso(t) for r, t in sorted(self._fallback_since.items())},
            "daylight_samples": {
                room: [sample.as_dict() for sample in samples]
                for room, samples in sorted(self.daylight_samples.items())
                if samples
            },
            "anomalies": {room: watch.as_dict() for room, watch in sorted(self.anomalies.items())},
            "period_settings": self.period_settings.snapshot(),
            "wake_armed": sorted(self._armed),
            "held_times": {
                key: value.isoformat() for key, value in sorted(self._held_times.items())
            },
        }

    async def async_load(self) -> None:
        """Restore the runtime state saved before the restart (call before the first refresh)."""
        data = await self._store.async_load() or {}

        def moment(value: str | None) -> datetime | None:
            return dt_util.parse_datetime(value) if value else None

        lamps = set(self.room_of_lamp)
        self.manual = {
            lamp: moment(until) for lamp, until in data.get("manual", {}).items() if lamp in lamps
        }
        self.manual_parts = {
            lamp: frozenset(parts) & ALL_PARTS
            for lamp, parts in (data.get("manual_parts") or {}).items()
            if lamp in self.manual and frozenset(parts) & ALL_PARTS
        }
        self.adopted = {lamp for lamp in data.get("adopted", ()) if lamp in lamps}
        self.lit = {room for room in data.get("lit", ()) if room in self.rooms}
        self._was_present = {
            room: True for room in data.get("was_present", ()) if room in self.rooms
        }
        self._last_presence = moment(data.get("last_presence"))
        self._dark = {room: True for room in data.get("dark", ()) if room in self.rooms}
        self._fallback_since = {
            room: since
            for room, value in (data.get("fallback_since") or {}).items()
            if room in self.rooms and (since := moment(value)) is not None
        }
        self.daylight_samples = {}
        for room, samples in (data.get("daylight_samples") or {}).items():
            if room not in self.rooms:
                continue
            try:
                read = [dl.Sample.from_dict(item) for item in samples]
            except (KeyError, TypeError, ValueError):
                _LOGGER.warning("Learned lamp shares of %s could not be read", room)
                continue
            # Light of a lamp the room no longer drives (now in another zone, say)
            # would be put down to the lamps it kept.
            own = {lamp.lamp_id for lamp in self.rooms[room].room.lamps}
            self.daylight_samples[room] = [s for s in read if set(s.lumens) <= own]
        for room, stored in (data.get("anomalies") or {}).items():
            if room not in self.rooms:
                continue
            try:
                watch = an.AnomalyWatch.from_dict(stored)
            except (KeyError, TypeError, ValueError, IndexError):
                _LOGGER.warning("Light anomaly watch of %s could not be read", room)
                continue
            # Same for an anomaly, or a suspicion, about a lamp that left the room.
            own = {lamp.lamp_id for lamp in self.rooms[room].room.lamps}
            if {*watch.lamps, *watch.suspect_lamps} <= own:
                self.anomalies[room] = watch
        self.period_settings.restore(data.get("period_settings"))
        self._armed = {
            room
            for room in data.get("wake_armed") or ()
            if room in self.rooms and self.rooms[room].wake_on_motion
        }
        self._held_times = {
            key: value
            for key, raw in (data.get("held_times") or {}).items()
            if (value := entity_time(str(raw))) is not None
        }
        if since := moment(data.get("sleep_since")):
            self._sleep_mode = True
            self._sleep_since = since
        if (at := moment(data.get("sleep_at"))) is not None:
            if at > dt_util.utcnow():
                self._arm_sleep(at)
            elif not self._sleep_mode:
                # Bedtime passed while Home Assistant was stopped.
                self._sleep_mode = True
                self._sleep_since = at
        self._saved = self._snapshot()

    async def async_flush(self) -> None:
        """Write the runtime state now (the entry is unloading or reloading)."""
        self._saved = self._snapshot()
        await self._store.async_save(self._saved)

    @callback
    def async_save(self) -> None:
        """Save the runtime state if it changed (debounced)."""
        self._save_if_changed()

    def _save_if_changed(self) -> None:
        snapshot = self._snapshot()
        if snapshot != self._saved:
            self._saved = snapshot
            self._store.async_delay_save(lambda: snapshot, SAVE_DELAY)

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
            went_off = self._went_off.get(entity_id)
            if went_off is None or went_off <= self._started:
                continue
            if last_off is None or went_off > last_off:
                last_off = went_off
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

    def _last_wake(self, now: datetime, wake_time: time) -> datetime:
        """Return the last occurrence of a wake time, at or before ``now``."""
        return last_occurrence(dt_util.as_local(now), wake_time)

    def _awake(self, wake: datetime) -> bool:
        """Return True once someone was detected, anywhere, after this wake-up."""
        return self._last_presence is not None and self._last_presence >= wake

    # --- bedtime and wake time ----------------------------------------------

    @property
    def time_entities(self) -> set[str]:
        """Entities that give a bedtime or a wake time, of the household or a room."""
        rooms = self.rooms.values()
        return {
            entity
            for entity in (
                self.bedtime_entity,
                self.wake_entity,
                *(config.bedtime_entity for config in rooms),
                *(config.wake_entity for config in rooms),
            )
            if entity
        }

    def time_entities_settling(self, now: datetime) -> bool:
        """Return True while the integrations that give these times may still be loading."""
        return self.ready_since is None or now - self.ready_since < TIME_ENTITY_GRACE

    def _entity_time(self, user: str, entity: str, other: time, now: datetime) -> time | None:
        """Return the time an entity gives (None: it gives none).

        ``user`` is what follows the entity (the household or a room, and which
        time), ``other`` the opposite time: a dated value for a later night
        leaves the last one in place until then.
        """
        key = f"{user}:{entity}"
        state = self.hass.states.get(entity)
        value = entity_moment(state.state) if state is not None else None
        if value is None:
            # Its integration may load after this one: keep the time known before
            # the restart rather than waking a room up at the household's time.
            if entity not in self._answered and self.time_entities_settling(now):
                return self._held_times.get(key)
            return None
        self._answered.add(entity)
        if isinstance(value, datetime):
            local = dt_util.as_local(now)
            dated = value if value.tzinfo is not None else value.replace(tzinfo=local.tzinfo)
            if key in self._held_times and for_a_later_night(dated, other, local):
                return self._held_times[key]
            value = value.time()
        self._held_times[key] = value.replace(microsecond=0)
        return self._held_times[key]

    def _update_times(self, now: datetime) -> None:
        """Read the bedtime and the wake time of the household, then of each room.

        Each comes from its entity when it gives a time, else from the fixed
        value; a room without either follows the household.
        """

        def read(user: str, entity: str | None, fixed: time | None, other: time) -> time | None:
            found = self._entity_time(user, entity, other, now) if entity else None
            return found if found is not None else fixed

        self.bedtime = (
            read("household:bedtime", self.bedtime_entity, self.fixed_bedtime, self.wake_time)
            or self.fixed_bedtime
        )
        self.wake_time = (
            read("household:wake", self.wake_entity, self.fixed_wake_time, self.bedtime)
            or self.fixed_wake_time
        )
        for room_id, config in self.rooms.items():
            before = self._room_times.get(room_id)
            wake = before[1] if before else config.wake_time or self.wake_time
            own = read(f"{room_id}:bedtime", config.bedtime_entity, config.bedtime, wake)
            bedtime = self.bedtime if own is None else own
            own = read(f"{room_id}:wake", config.wake_entity, config.wake_time, bedtime)
            self._room_times[room_id] = (bedtime, self.wake_time if own is None else own)

    def _last_motion(self, config: RoomConfig) -> datetime | None:
        """Return the start of the latest detection by the room's sensors in use."""
        ignored = self.controls[config.subentry_id].ignored_sensors
        starts = [
            self._went_on[sensor]
            for sensor in config.presence_sensors
            if sensor not in ignored and sensor in self._went_on
        ]
        return max(starts, default=None)

    def _room_timing(
        self, config: RoomConfig, now: datetime, elevation: float, rising: bool
    ) -> RoomTiming:
        """Return the room's clock, waking it up when its first motion or delay comes."""
        room_id = config.subentry_id
        bedtime, wake_time = self._room_times[room_id]
        local = dt_util.as_local(now)
        wake = self._last_wake(now, wake_time)
        awake = self._awake(wake)
        pending = False
        if config.wake_on_motion:
            step = wake_step(
                armed=room_id in self._armed,
                in_night=between_bed_and_wake(local, bedtime, wake_time),
                last_wake=wake,
                last_motion=self._last_motion(config),
                now=now,
                max_delay=config.wake_max_delay,
            )
            pending = step.pending
            if step.armed:
                self._armed.add(room_id)
            else:
                self._armed.discard(room_id)
                awake = True  # by motion or by delay, whatever the rest of the household does
            if step.cause is not None:
                self.hass.bus.async_fire(
                    EVENT_ROOM_AWAKE,
                    {
                        "room": config.title,
                        "area_id": config.area_id,
                        "zone": config.zone,
                        "at": local.isoformat(),
                        "cause": step.cause.value,
                    },
                )
        clock = circadian_clock(
            local,
            bedtime=bedtime,
            wake_time=wake_time,
            sun_elevation=elevation,
            sun_rising=rising,
            # Sleep mode is the household's, but a room that wakes up earlier leaves it.
            sleep_mode=self._sleep_mode and not self._sleep_over(now, wake, awake=awake),
            awake=awake,
        )
        return RoomTiming(clock, bedtime, wake_time, pending)

    def _not_allowed_by(self, config: RoomConfig, now: datetime) -> str | None:
        """Return what keeps presence from switching the room on, or None when allowed."""
        if config.allow_entity:
            state = self.hass.states.get(config.allow_entity)
            if state is None or state.state != STATE_ON:
                return NOT_ALLOWED_ENTITY
        start, end = config.allowed_from, config.allowed_until
        if start is None or end is None or start == end:
            return None
        current = dt_util.as_local(now).time()
        # A window may cross midnight.
        inside = start <= current < end if start < end else current >= start or current < end
        return None if inside else NOT_ALLOWED_SCHEDULE

    def _manual(
        self, live: tuple[Lamp, ...]
    ) -> tuple[tuple[str, ...], tuple[str, ...], dict[str, frozenset[str]]]:
        """Return the manual lamps, those left out of the plan, and what each lost.

        A lamp whose brightness was changed by hand is left out of the plan; one
        whose colour only was changed keeps its share of the room's target.
        """
        manual = tuple(lamp.lamp_id for lamp in live if lamp.lamp_id in self.manual)
        parts = {lamp: self.parts_of(lamp) for lamp in manual}
        out = tuple(lamp for lamp in manual if PART_BRIGHTNESS in parts[lamp])
        return manual, out, parts

    def _intensity_room(self, config: RoomConfig) -> Room:
        """Return the room with its intensity entity applied to its targets."""
        intensity = self.controls[config.subentry_id].intensity / 100
        if intensity == 1.0:
            return config.room
        return replace(config.room, need_factor=config.room.need_factor * intensity)

    def _live_lamps(self, config: RoomConfig) -> tuple[tuple[Lamp, ...], tuple[str, ...]]:
        """Return the lamps that answer, as on/off lamps when they cannot dim, and the others."""
        lamps: list[Lamp] = []
        unavailable: list[str] = []
        for lamp in config.room.lamps:
            state = self.hass.states.get(lamp.lamp_id)
            if not _lamp_available(state):
                unavailable.append(lamp.lamp_id)
                continue
            switch_only = not LampCapabilities.from_modes(_lamp_modes(state)).dimmable
            lamps.append(replace(lamp, switch_only=switch_only))
        return tuple(lamps), tuple(unavailable)

    # --- daylight compensation (closed loop) -------------------------------

    def _lamp_output(self, config: RoomConfig) -> tuple[dict[str, float], datetime | None]:
        """Return the lumens each lamp of the room gives now, and its latest change."""
        lumens: dict[str, float] = {}
        latest: datetime | None = None
        for lamp in config.room.lamps:
            state = self.hass.states.get(lamp.lamp_id)
            if state is None:
                continue
            if latest is None or state.last_updated > latest:
                latest = state.last_updated
            if state.state != STATE_ON:
                lumens[lamp.lamp_id] = 0.0
                continue
            brightness = state.attributes.get("brightness")
            gamma = config.gammas.get(lamp.lamp_id, 1.0)
            level = 1.0 if brightness is None else brightness_to_level(int(brightness), gamma)
            lumens[lamp.lamp_id] = lamp.max_lumens * level
        return lumens, latest

    def lamp_prior(self, config: RoomConfig) -> dict[str, float]:
        """Return the photometric estimate of each lamp's lux at the sensor per lumen."""
        room = config.room
        if room.area_m2 <= 0:
            return {}
        per_lumen = lux_for_lumens(1.0, room.area_m2, room.utilisation)
        return {lamp.lamp_id: per_lumen for lamp in room.lamps}

    def lamp_shares(self, room_id: str) -> dict[str, float]:
        """Return each lamp's lux at the room's sensor per lumen (learned or estimated)."""
        if room_id not in self._shares:
            self._shares[room_id] = dl.learn_shares(
                self.daylight_samples.get(room_id, ()), self.lamp_prior(self.rooms[room_id])
            )
        return self._shares[room_id]

    def set_samples(self, room_id: str, samples: list[dl.Sample]) -> None:
        """Replace the learning samples of a room."""
        self.daylight_samples[room_id] = samples
        self._shares.pop(room_id, None)

    def learned(self, room_id: str) -> bool:
        """Return True once the room knows its lamps well enough to compensate."""
        samples = self.daylight_samples.get(room_id, ())
        lamps = {lamp.lamp_id for lamp in self.rooms[room_id].room.lamps}
        measured = {next(iter(s.lumens)) for s in samples if s.measured and len(s.lumens) == 1}
        if lamps and lamps <= measured:
            return True
        return dl.distinct_samples(s for s in samples if not s.measured) >= dl.MIN_SAMPLES

    def _update_daylight(self, config: RoomConfig, now: datetime, elevation: float) -> None:
        """Learn from the room's own sensor and estimate the daylight it sees."""
        room_id = config.subentry_id
        reading = self._readings.get(room_id)
        own = (
            config.outdoor is None
            and config.illuminance_sensor is not None
            and reading is not None
            and reading.rank == 0
            and not reading.held
        )
        if not own or reading is None:
            self.daylight_status[room_id] = DAYLIGHT_STATUS_NO_SENSOR
            self._daylight_filters.pop(room_id, None)
            return
        if self.daylight_status.get(room_id) == DAYLIGHT_STATUS_NO_SENSOR:
            del self.daylight_status[room_id]
        if room_id in self.calibrating:
            return
        lumens, latest = self._lamp_output(config)
        if latest is not None and (now - latest).total_seconds() < dl.SETTLE_SECONDS:
            return  # the lamps are changing: the sensor may not have caught up
        at = now.timestamp()
        watch = self.anomalies.get(room_id)
        if (
            elevation < dl.LEARN_MAX_ELEVATION
            and sum(lumens.values()) > 0
            # A lamp lit without effect, even only suspected, would teach a share of zero.
            and (watch is None or (watch.anomaly is None and not watch.suspect_lamps))
        ):
            self.set_samples(
                room_id,
                dl.add_sample(
                    self.daylight_samples.get(room_id, ()),
                    dl.Sample(
                        lumens={k: v for k, v in lumens.items() if v > 0}, lux=reading.lux, at=at
                    ),
                ),
            )
        estimate = dl.daylight_lux(reading.lux, self.lamp_shares(room_id), lumens)
        self._daylight_filters.setdefault(room_id, dl.DaylightFilter()).add(
            at, estimate, self.cloud_delay
        )

    def daylight(self, config: RoomConfig, now: datetime) -> float | None:
        """Return the daylight the room's lamps may leave out (None: no compensation)."""
        room_id = config.subentry_id
        if self.daylight_status.get(room_id) == DAYLIGHT_STATUS_NO_SENSOR:
            return None
        if not config.daylight:
            self.daylight_status[room_id] = DAYLIGHT_STATUS_OFF
            return None
        if not self.learned(room_id):
            self.daylight_status[room_id] = DAYLIGHT_STATUS_LEARNING
            return None
        self.daylight_status[room_id] = DAYLIGHT_STATUS_ACTIVE
        found = self._daylight_filters.get(room_id)
        if found is None:
            return None
        return found.value(now.timestamp(), self.cloud_delay, DAYLIGHT_MAX_AGE)

    # --- measured light vs lamps (anomalies) --------------------------------

    def _unmanaged_lights(self, config: RoomConfig, now: datetime) -> tuple[str, ...]:
        """Return the visible lights of the room's area that the room does not drive.

        Members of a group the room drives are not counted: they light with it.
        The list is read again every ``UNMANAGED_REFRESH``.
        """
        room_id = config.subentry_id
        cached = self._unmanaged.get(room_id)
        if cached is not None and now.timestamp() - cached[0] < UNMANAGED_REFRESH:
            return cached[1]
        driven = {lamp.lamp_id for lamp in config.room.lamps}
        for lamp in list(driven):
            state = self.hass.states.get(lamp)
            for attribute in GROUP_MEMBER_ATTRIBUTES:
                members = state.attributes.get(attribute) if state else None
                if isinstance(members, list | tuple):
                    driven |= set(members)
        lights = tuple(
            light
            for light in area_lights(self.hass, config.area_id)
            if light not in driven and not is_hidden(self.hass, light)
        )
        self._unmanaged[room_id] = (now.timestamp(), lights)
        return lights

    def _anomaly_eligible(self, config: RoomConfig, now: datetime, elevation: float) -> bool:
        """Return True when the room's own sensor can tell its lamps' light from the rest."""
        room_id = config.subentry_id
        reading = self._readings.get(room_id)
        if (
            config.outdoor is not None
            or not config.illuminance_sensor
            or reading is None
            or reading.rank != 0
            or reading.held
            or elevation >= an.DARK_ELEVATION
            or room_id in self.calibrating
            or not self.controls[room_id].automation
            or not config.room.lamps
            or not self.learned(room_id)
        ):
            return False
        if self._lit_by_others(config, config.illuminance_sensor, linked=True):
            return False
        return not any(
            (state := self.hass.states.get(light)) is not None and state.state == STATE_ON
            for light in self._unmanaged_lights(config, now)
        )

    def checks_lamp_effect(self, config: RoomConfig) -> bool:
        """Return True when the room looks for lamps without effect.

        Unless the room says so, not with a light sensor of another area: its
        lamps add too little to it, and too irregularly, for a gap to mean something.
        """
        if config.check_lamp_effect is not None:
            return config.check_lamp_effect
        area = entity_area(self.hass, config.illuminance_sensor)
        return area is None or config.area_id is None or area == config.area_id

    def _update_anomaly(
        self, config: RoomConfig, now: datetime, elevation: float, presence: bool
    ) -> None:
        """Compare the room's sensor with its lamps; send the switch-off again if needed."""
        room_id = config.subentry_id
        if config.outdoor is not None or not config.illuminance_sensor:
            self.anomalies.pop(room_id, None)
            return
        lumens, latest = self._lamp_output(config)
        on = tuple(
            lamp.lamp_id
            for lamp in config.room.lamps
            if (state := self.hass.states.get(lamp.lamp_id)) is not None and state.state == STATE_ON
        )
        eligible = self._anomaly_eligible(config, now, elevation)
        reading = self._readings.get(room_id)
        sensor = self.hass.states.get(config.illuminance_sensor)
        watch = self.anomalies.setdefault(room_id, an.AnomalyWatch())
        before = (watch.anomaly, watch.lamps)
        suspected = watch.suspect_lamps
        resend = watch.update(
            an.Inputs(
                now=now.timestamp(),
                eligible=eligible,
                lamps_on=on,
                lamps_lux=dl.lamps_lux(self.lamp_shares(room_id), lumens) if eligible else 0.0,
                measured=reading.lux if reading is not None else None,
                reported_at=sensor.last_reported.timestamp() if sensor is not None else None,
                lamps_changed_at=latest.timestamp() if latest is not None else None,
                empty=not presence,
                check_effect=self.checks_lamp_effect(config),
            )
        )
        if watch.suspect_lamps and watch.suspect_lamps != suspected:
            _LOGGER.info(
                "%s: %s on without measurable effect %s, to be confirmed at the next switch-on",
                config.title,
                ", ".join(watch.suspect_lamps),
                watch.suspect_details,
            )
        if resend and self.controller is not None:
            _LOGGER.info(
                "%s: light measured with every lamp off, switch-off sent again (%s/%s)",
                config.title,
                watch.retries,
                an.MAX_RETRIES,
            )
            self.controller.resend_off(room_id)
        if (watch.anomaly, watch.lamps) != before:
            if watch.anomaly:
                _LOGGER.warning("%s: %s %s", config.title, watch.anomaly, watch.details)
            self.hass.loop.call_soon(self._check_issues)

    @callback
    def _check_issues(self) -> None:
        from .repairs import async_check_issues  # noqa: PLC0415 - avoid an import cycle

        async_check_issues(self.hass, self)

    def profile_for(self, config: RoomConfig) -> curves.CircadianProfile:
        """Return the room's circadian profile: its own, else the household's."""
        return self.profiles.get(config.profile or "", self.profile)

    def _illuminance(self, config: RoomConfig) -> float | None:
        """Return the lux of the room's reading from the current computation."""
        reading = self._readings.get(config.subentry_id)
        return reading.lux if reading else None

    def _conversion(self, entity: str) -> Conversion:
        """Return how to read a sensor: its room's calibration, its chain settings, or lux."""
        for config in self.rooms.values():
            if config.illuminance_sensor == entity and _calibrated(config):
                return Conversion(offset=config.lux_offset, factor=config.lux_factor)
        for chained, conversion in self.fallbacks:
            if chained == entity:
                return conversion
        return Conversion()

    def sources(self, config: RoomConfig) -> list[tuple[str, int, Conversion, float]]:
        """Return the room's light sources in order: (entity, rank, conversion, scale)."""
        sources: list[tuple[str, int, Conversion, float]] = []
        if config.illuminance_sensor:
            # A sensor shared with other rooms keeps the calibration made in any of
            # them, unless this room calibrated it itself.
            own = (
                Conversion(offset=config.lux_offset, factor=config.lux_factor)
                if _calibrated(config)
                else self._conversion(config.illuminance_sensor)
            )
            sources.append((config.illuminance_sensor, 0, own, 1.0))
        if config.illuminance_fallback:
            fallback = config.illuminance_fallback
            sources.append((fallback, 1, self._conversion(fallback), 1.0))
        if config.use_global_fallback:
            scale = 1.0 if config.outdoor is not None else config.transmission
            sources.extend(
                (entity, 2 + index, conversion, scale)
                for index, (entity, conversion) in enumerate(self.fallbacks)
            )
        return sources

    def linked(self, room_id: str) -> set[str]:
        """Return the rooms of the same open space (a link set on either side counts)."""
        config = self.rooms[room_id]
        return {
            other_id
            for other_id, other in self.rooms.items()
            if other_id != room_id
            and (other_id in config.linked_rooms or room_id in other.linked_rooms)
        }

    def siblings(self, config: RoomConfig) -> set[str]:
        """Return the other zones of the room's area."""
        return {
            other_id
            for other_id, other in self.rooms.items()
            if config.area_id and other_id != config.subentry_id and other.area_id == config.area_id
        }

    def _lit_by_others(self, config: RoomConfig, entity: str, *, linked: bool = False) -> bool:
        """Return True when a lamp of another room that lights this sensor is on.

        Those are the rooms whose own sensor it is and, with ``linked``, the
        rooms of the same open space and the other zones of the same area.
        """
        neighbours = self.linked(config.subentry_id) | self.siblings(config) if linked else set()
        for room_id, other in self.rooms.items():
            if room_id == config.subentry_id or (
                other.illuminance_sensor != entity and room_id not in neighbours
            ):
                continue
            for lamp in other.room.lamps:
                state = self.hass.states.get(lamp.lamp_id)
                if state is not None and state.state == STATE_ON:
                    return True
        return False

    def _raw(
        self,
        entity: str,
        conversion: Conversion,
        now: datetime,
        stale_after: timedelta | None,
    ) -> tuple[bool, float | None]:
        """Return (usable, raw value) for a source."""
        if not conversion.needs_value:
            return True, None
        state = self.hass.states.get(entity)
        if state is None or state.state in IGNORED_STATES:
            return False, None
        try:
            value = float(state.state)
        except ValueError:
            return False, None
        if not self._alive(entity, state.last_reported, now, stale_after):
            return False, None  # frozen sensor: neither it nor its device reports
        return True, value

    def _alive(
        self, entity: str, reported: datetime, now: datetime, stale_after: timedelta | None
    ) -> bool:
        """Return True while a sensor, or another sensor of its device, reported recently.

        Many presence sensors only send their light level when it changes: in a
        dark empty room it may stay silent for hours while the device keeps
        reporting its occupancy, link quality or last seen time.
        """
        if stale_after is None or now - reported <= stale_after:
            return True
        for sibling in self._device_siblings(entity):
            state = self.hass.states.get(sibling)
            if (
                state is not None
                and state.state not in IGNORED_STATES
                and now - state.last_reported <= stale_after
            ):
                return True
        return False

    def _device_siblings(self, entity: str) -> tuple[str, ...]:
        """Return the other sensors of the entity's device (read once per load)."""
        if entity not in self._siblings:
            registry = er.async_get(self.hass)
            found: tuple[str, ...] = ()
            entry = registry.async_get(entity)
            if entry is not None and entry.device_id:
                found = tuple(
                    sorted(
                        other.entity_id
                        for other in er.async_entries_for_device(registry, entry.device_id)
                        if other.entity_id != entity and other.domain in ("sensor", "binary_sensor")
                    )
                )
            self._siblings[entity] = found
        return self._siblings[entity]

    def _measure(self, config: RoomConfig, now: datetime, elevation: float) -> Reading | None:
        """Read the first source that answers, converted to lux.

        A sensor that also sees the lamps of other rooms (a shared or borrowed
        sensor) only tells whether to switch on: while those lamps are on, the
        value read before they came on is kept, for at most the staleness
        delay; after that, the next source is used.
        """
        room_id = config.subentry_id
        hold = self.stale_after or timedelta(minutes=DEFAULT_STALE_MIN)
        sources = self.sources(config)
        reading: Reading | None = None
        for entity, rank, conversion, scale in sources:
            # The room's own sensors follow the room's staleness, the chain the household's.
            stale = config.stale_after if rank < 2 else self.stale_after
            usable, raw = self._raw(entity, conversion, now, stale)
            if not usable:
                continue
            held = False
            if conversion.needs_value and self._lit_by_others(config, entity, linked=rank < 2):
                clean = self._clean.get((room_id, entity))
                if clean is None or now - clean[1] > hold:
                    continue
                raw, held = clean[0], True
            elif conversion.needs_value:
                self._clean[(room_id, entity)] = (raw, now)
            lux = to_lux(raw, conversion, elevation)
            if lux is None:
                continue
            reading = Reading(lux * scale, raw, entity, rank, held)
            break
        first = sources[0][1] if sources else None
        if reading is None or reading.rank == first:
            self._fallback_since.pop(room_id, None)
        elif room_id not in self._fallback_since:
            self._fallback_since[room_id] = now
        return reading

    # --- computation -------------------------------------------------------

    def compute(self, now: datetime | None = None) -> CircadianData:
        """Run the engine for every room."""
        now = now or dt_util.utcnow()
        elevation, rising = self._sun(now)
        self._sun_rising = rising
        presences = {room_id: self._presence(c, now) for room_id, c in self.rooms.items()}
        self._readings = {
            room_id: self._measure(config, now, elevation) for room_id, config in self.rooms.items()
        }
        for config in self.rooms.values():
            self._update_daylight(config, now, elevation)
            self._update_anomaly(config, now, elevation, presences[config.subentry_id])
        local = dt_util.as_local(now).time()
        outdoors = {
            room_id: self._outdoor_inputs(config, local, elevation, presences[room_id])
            for room_id, config in self.rooms.items()
            if config.outdoor is not None
        }
        glow = {
            room_id: self._linked_glow(room_id, presences)
            for room_id, config in self.rooms.items()
            if config.outdoor is None
        }
        # Outdoor rooms "empty" when neither detection nor the schedule asks for light,
        # linked rooms when no linked room is occupied and lit any more.
        demand = {
            room_id: outdoors[room_id][2]
            if room_id in outdoors
            else present or glow.get(room_id, False)
            for room_id, present in presences.items()
        }
        ended = self._presence_ended(demand)
        self._expire_manual(now, ended)
        self._update_times(now)
        self._end_sleep_at_wake(now)
        clock = circadian_clock(
            dt_util.as_local(now),
            bedtime=self.bedtime,
            wake_time=self.wake_time,
            sun_elevation=elevation,
            sun_rising=rising,
            sleep_mode=self.sleep_mode,
            awake=self._awake(self._last_wake(now, self.wake_time)),
        )
        timings = {
            room_id: self._room_timing(config, now, elevation, rising)
            for room_id, config in self.rooms.items()
        }
        for room_id, timing in timings.items():
            night = timing.clock.phase is Phase.NIGHT or timing.wake_pending
            self.period_settings.update(room_id, night, now)
        rooms = {
            room_id: self._room_state(
                config,
                timings[room_id],
                elevation,
                presences[room_id],
                ended=room_id in ended,
                not_allowed_by=self._not_allowed_by(config, now),
                outdoor_inputs=outdoors.get(room_id),
                local_time=local,
                glow=glow.get(room_id, False),
                now=now,
            )
            for room_id, config in self.rooms.items()
        }
        self._save_if_changed()
        return CircadianData(clock=clock, sun_elevation=elevation, sun_rising=rising, rooms=rooms)

    def _outdoor_inputs(
        self, config: RoomConfig, now: time, elevation: float, presence: bool
    ) -> tuple[bool, bool, bool]:
        """Return (dark, schedule active, light wanted) for an outdoor room."""
        settings = config.outdoor
        assert settings is not None
        room_id = config.subentry_id
        dark = outdoor.is_dark(
            measured_lux=self._illuminance(config),
            sun_elevation=elevation,
            was_dark=self._dark.get(room_id, False),
            dark_lux=settings.dark_lux,
        )
        self._dark[room_id] = dark
        scheduled = outdoor.schedule_active(settings, now)
        controls = self.controls[room_id]
        wanted = dark and (scheduled or (settings.uses_presence and presence and controls.motion))
        return dark, scheduled, wanted

    def _outdoor_state(
        self,
        config: RoomConfig,
        clock: CircadianClock,
        presence: bool,
        inputs: tuple[bool, bool, bool],
        now: time,
        *,
        ended: bool,
        not_allowed_by: str | None,
    ) -> RoomState:
        """Plan a fixed level and colour, lit only in the dark (see ``engine.outdoor``)."""
        settings = config.outdoor
        assert settings is not None
        dark, scheduled, _wanted = inputs
        controls = self.controls[config.subentry_id]
        live, unavailable = self._live_lamps(config)
        manual_any, manual, parts = self._manual(live)
        adopted = tuple(
            lamp.lamp_id
            for lamp in live
            if lamp.lamp_id in self.adopted and lamp.lamp_id not in manual
        )
        detected = presence and settings.uses_presence and controls.motion
        level = min(
            1.0, outdoor.outdoor_level(settings, now, presence=detected) * controls.intensity / 100
        )

        def plan_for(lamps: list[Lamp]) -> RoomPlan:
            return plan_fixed_level(
                config.room,
                clock,
                level=level,
                kelvin=settings.kelvin,
                lamps=lamps,
                scene=controls.scene,
            )

        plan = plan_for([lamp for lamp in live if lamp.lamp_id not in manual])
        adopted_plan = (
            plan_for([lamp for lamp in live if lamp.lamp_id in adopted]) if adopted else None
        )
        measured = self._illuminance(config)
        decision = decide_outdoor(
            automation_enabled=controls.automation,
            motion_enabled=controls.motion,
            allowed=not_allowed_by is None,
            absence_pause=self.absence_pause,
            presence=presence,
            uses_presence=settings.uses_presence,
            schedule_active=scheduled,
            uses_schedule=settings.uses_schedule,
            dark=dark or controls.scene is Scene.CLEANING,
            measured_lux=measured,
        )
        return RoomState(
            presence=presence,
            measured_lux=measured,
            plan=plan,
            decision=decision,
            manual_lamps=manual,
            adopted_lamps=adopted,
            adopted_plan=adopted_plan,
            presence_ended=ended,
            not_allowed_by=not_allowed_by if decision.reason is Reason.NOT_ALLOWED else None,
            unavailable_lamps=unavailable,
            schedule_active=scheduled if settings.uses_schedule else None,
            reading=self._readings.get(config.subentry_id),
            fallback_since=self._fallback_since.get(config.subentry_id),
            manual_parts=parts,
        )._with_manual(manual_any)

    def _linked_glow(self, room_id: str, presences: dict[str, bool]) -> bool:
        """Return True when nobody is here but a linked room is occupied and lit."""
        if self.rooms[room_id].linked_ambient <= 0 or presences.get(room_id):
            return False
        return any(presences.get(other) and other in self.lit for other in self.linked(room_id))

    def _glow_plan(
        self,
        config: RoomConfig,
        clock: CircadianClock,
        elevation: float,
        live: tuple[Lamp, ...],
        manual: tuple[str, ...],
    ) -> tuple[RoomPlan, Decision] | None:
        """Plan dim ambient light next to an occupied room of the same open space."""
        free = [lamp for lamp in live if lamp.lamp_id not in manual]
        # Without Ambient lamps, the Task lamps come before the ceiling in the evening.
        glow_layers = (
            (Layer.CEILING, Layer.TASK) if task_stands_in(config.room.lamps) else (Layer.CEILING,)
        )
        lamps = [lamp for lamp in free if lamp.layer is Layer.AMBIENT] or [
            lamp for lamp in free if lamp.layer in glow_layers
        ]
        room = self._intensity_room(config)
        room = replace(room, need_factor=room.need_factor * config.linked_ambient)
        plan = plan_room(
            room,
            clock,
            sun_elevation=elevation,
            sun_rising=self._sun_rising,
            profile=self.profile_for(config),
            lamps=lamps,
            task_stand_in=True,
        )
        measured = self._illuminance(config)
        dark = decide(
            automation_enabled=True,
            motion_enabled=True,
            allowed=True,
            absence_pause=False,
            presence=True,
            target_lux=plan.target.visual_lux,
            measured_lux=measured,
            was_bright_enough=self._was_bright.get(config.subentry_id, False),
        )
        if not dark.light_needed or not plan.distribution.settings:
            return None
        return plan, Decision(True, Reason.LINKED_ROOM, dark.measured_lux, dark.threshold_lux)

    def _room_state(
        self,
        config: RoomConfig,
        timing: RoomTiming,
        elevation: float,
        presence: bool,
        *,
        ended: bool = False,
        not_allowed_by: str | None = None,
        outdoor_inputs: tuple[bool, bool, bool] | None = None,
        local_time: time | None = None,
        glow: bool = False,
        now: datetime | None = None,
    ) -> RoomState:
        controls = self.controls[config.subentry_id]
        clock = timing.clock
        if timing.wake_pending and config.subentry_id in self.lit:
            # Lit since the night (the sleeper turned over just before the wake
            # time): the night light stays, the ceiling waits for the motion too.
            clock = NIGHT_CLOCK
        if config.outdoor is not None and outdoor_inputs is not None:
            return self._outdoor_state(
                config,
                clock,
                presence,
                outdoor_inputs,
                local_time or time(),
                ended=ended,
                not_allowed_by=not_allowed_by,
            )
        live, unavailable = self._live_lamps(config)
        manual_any, manual, parts = self._manual(live)
        adopted = tuple(
            lamp.lamp_id
            for lamp in live
            if lamp.lamp_id in self.adopted and lamp.lamp_id not in manual
        )
        room = self._intensity_room(config)
        daylight = self.daylight(config, now or dt_util.utcnow())

        def plan_for(lamps: list, *, stand_in: bool = False) -> RoomPlan:
            return plan_room(
                room,
                clock,
                sun_elevation=elevation,
                sun_rising=self._sun_rising,
                profile=self.profile_for(config),
                lamps=lamps,
                scene=controls.scene,
                daylight_lux=daylight,
                task_stand_in=stand_in,
            )

        # Presence never switches task lamps on: they join the plan once someone
        # switches them on (adopted), or in the scenes that need them. In a room
        # without Ambient lamps they stand in for them along the evening.
        task_scene = controls.scene in TASK_SCENES
        task_on_presence = task_stands_in(config.room.lamps)
        task_adopted = any(lamp.layer is Layer.TASK for lamp in live if lamp.lamp_id in adopted)
        plan = plan_for(
            [
                lamp
                for lamp in live
                if lamp.lamp_id not in manual
                and (
                    lamp.layer is not Layer.TASK
                    or task_scene
                    or task_on_presence
                    or lamp.lamp_id in adopted
                )
            ],
            stand_in=task_on_presence and not task_scene and not task_adopted,
        )
        adopted_plan = (
            plan_for([lamp for lamp in live if lamp.lamp_id in adopted]) if adopted else None
        )
        measured = self._illuminance(config)
        decision = decide(
            automation_enabled=controls.automation,
            motion_enabled=controls.motion,
            allowed=not_allowed_by is None,
            absence_pause=self.absence_pause,
            presence=presence,
            wake_pending=timing.wake_pending,
            target_lux=plan.target.visual_lux,
            # Cleaning lights the room whatever the daylight.
            measured_lux=None if controls.scene is Scene.CLEANING else measured,
            was_bright_enough=self._was_bright.get(config.subentry_id, False),
        )
        if glow and decision.reason is Reason.NO_PRESENCE:
            plan, decision = self._glow_plan(config, clock, elevation, live, manual) or (
                plan,
                decision,
            )
        self._was_bright[config.subentry_id] = decision.reason is Reason.BRIGHT_ENOUGH
        return RoomState(
            presence=presence,
            measured_lux=measured,
            plan=plan,
            decision=decision,
            manual_lamps=manual,
            adopted_lamps=adopted,
            adopted_plan=adopted_plan,
            presence_ended=ended,
            not_allowed_by=not_allowed_by,
            unavailable_lamps=unavailable,
            reading=self._readings.get(config.subentry_id),
            fallback_since=self._fallback_since.get(config.subentry_id),
            manual_parts=parts,
            task_on_presence=task_on_presence,
            timing=timing,
        )._with_manual(manual_any)
