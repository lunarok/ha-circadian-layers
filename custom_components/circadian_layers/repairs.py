"""Repairs: conflicts, new devices and settings the automations need.

All are informational issues (the user acts from the integration page, the
device or Adaptive Lighting), refreshed at start-up, every few minutes and as
soon as an Adaptive Lighting entry changes (so a lamp removed from it clears its
issue at once). Hidden entities (status LEDs and the like) are never suggested.
An ignored suggestion comes back only when the list of new entities changes.

The configuration checks flag what silently makes a room misbehave: a lamp
without its output, a room with no lamp or no presence sensor, a light sensor
that needs calibrating (it does not report lux, or never gets near 0 in a whole
day), a sensor or lamp that stays unavailable, a bedtime or wake entity that is
missing or gives no time. The
gap between the measured light and the lamps (a lamp on without effect, light
with every lamp off) is reported as soon as the room sees it.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import (
    SIGNAL_CONFIG_ENTRY_CHANGED,
    ConfigEntry,
    ConfigEntryChange,
)
from homeassistant.const import LIGHT_LUX, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, State, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util

from .config_flow import area_entities, entity_device_class, group_conflict
from .const import (
    ANOMALY_LAMP_WITHOUT_EFFECT,
    ANOMALY_LIGHT_WITHOUT_LAMP,
    CONF_AREA,
    CONF_ENABLED,
    CONF_LAMPS,
    CONF_LUMENS,
    CONF_ZONE_MOVED,
    DOMAIN,
    PRESENCE_DEVICE_CLASSES,
    SUBENTRY_ROOM,
)
from .coordinator import TIME_ENTITY_GRACE, entity_time
from .engine.illuminance import Conversion
from .lamps import enabled, entity_area, lamp_owners, room_lamps, room_zone

if TYPE_CHECKING:
    from .coordinator import CircadianCoordinator

ADAPTIVE_LIGHTING = "adaptive_lighting"
AL_ISSUE = "adaptive_lighting_conflict"
NEW_ISSUE = "new_entities"
CHECK_INTERVAL = timedelta(minutes=10)

LAMP_WITHOUT_OUTPUT = "lamp_without_output"
ROOM_WITHOUT_LAMPS = "room_without_lamps"
ROOM_WITHOUT_PRESENCE = "room_without_presence"
SENSOR_NOT_LUX = "sensor_not_lux"
SENSOR_NEVER_DARK = "sensor_never_dark"
SENSOR_UNAVAILABLE = "sensor_unavailable"
LAMP_UNAVAILABLE = "lamp_unavailable"
ZONE_LIGHT_MOVED = "zone_light_moved"
ZONE_LIGHT_MISSING = "zone_light_missing"
BEDTIME_ENTITY_MISSING = "bedtime_entity_missing"
WAKE_ENTITY_MISSING = "wake_entity_missing"
TIME_ENTITY_UNAVAILABLE = "time_entity_unavailable"
TIME_ENTITY_PREFIXES = (BEDTIME_ENTITY_MISSING, WAKE_ENTITY_MISSING, TIME_ENTITY_UNAVAILABLE)
PREFIXES = (
    AL_ISSUE,
    NEW_ISSUE,
    LAMP_WITHOUT_OUTPUT,
    ROOM_WITHOUT_LAMPS,
    ROOM_WITHOUT_PRESENCE,
    SENSOR_NOT_LUX,
    SENSOR_NEVER_DARK,
    SENSOR_UNAVAILABLE,
    LAMP_UNAVAILABLE,
    ZONE_LIGHT_MOVED,
    ZONE_LIGHT_MISSING,
    *TIME_ENTITY_PREFIXES,
    ANOMALY_LAMP_WITHOUT_EFFECT,
    ANOMALY_LIGHT_WITHOUT_LAMP,
)

ANOMALY_VALUES = {
    ANOMALY_LAMP_WITHOUT_EFFECT: {
        "rise": "rise_lux",
        "expected": "expected_rise_lux",
        "before": "before_lux",
        "after": "after_lux",
    },
    ANOMALY_LIGHT_WITHOUT_LAMP: {"measured": "measured_lux", "expected": "expected_lux"},
}
"""Figures shown in the text of each anomaly, by placeholder."""

NEAR_DARK_LUX = 5.0
"""A true lux sensor reads about 0 in a dark room at night; an offset shows above this."""
DARK_WINDOW = timedelta(hours=24)
SENSOR_DOWN = timedelta(hours=1)
LAMP_DOWN = timedelta(hours=24)
BAD_STATES = (STATE_UNAVAILABLE, STATE_UNKNOWN)


@dataclass
class Watch:
    """What the checks have seen since the entry started (not kept across restarts)."""

    started: datetime = field(default_factory=dt_util.utcnow)
    lowest: dict[str, float] = field(default_factory=dict)
    """Lowest reading of each uncalibrated light sensor."""
    down_since: dict[str, datetime] = field(default_factory=dict)
    """When each sensor or lamp was first seen unavailable or missing."""


_WATCHES: dict[str, Watch] = {}


def _name(hass: HomeAssistant, entity_id: str) -> str:
    state = hass.states.get(entity_id)
    return state.name if state else entity_id


def adaptive_lighting_conflicts(hass: HomeAssistant, lamps: set[str]) -> dict[str, str]:
    """Return configured lamps also listed in an Adaptive Lighting entry, with its title."""
    conflicts: dict[str, str] = {}
    for entry in hass.config_entries.async_entries(ADAPTIVE_LIGHTING):
        listed = set(entry.options.get("lights") or entry.data.get("lights") or ())
        for lamp in sorted(lamps):
            if lamp in listed or group_conflict(hass, lamp, listed):
                conflicts.setdefault(lamp, entry.title)
    return conflicts


def new_entities(hass: HomeAssistant, coordinator: CircadianCoordinator) -> dict[str, list[str]]:
    """Return, per room, lights and sensors of its area that are not configured yet.

    In an area with zones, they are suggested to its main zone only, without the
    sensors the other zones use.
    """
    # Lights attached to a room, used by the automations or not, are settled.
    configured = {
        light
        for subentry in coordinator.config_entry.subentries.values()
        if subentry.subentry_type == SUBENTRY_ROOM
        for light in room_lamps(subentry.data)
    }
    result: dict[str, list[str]] = {}
    for room_id, room in coordinator.rooms.items():
        if not room.area_id or room.zone:
            continue
        zones = [coordinator.rooms[other] for other in coordinator.siblings(room)]
        elsewhere = {sensor for zone in zones for sensor in zone.presence_sensors}
        elsewhere |= {zone.illuminance_sensor for zone in zones if zone.illuminance_sensor}
        found: list[str] = []
        for entry in area_entities(hass, room.area_id):
            if (
                entry.platform == DOMAIN
                or entry.entity_id in configured
                or entry.entity_id in elsewhere
                or entry.hidden_by is not None
            ):
                continue
            device_class = entity_device_class(hass, entry)
            if entry.domain == "light":
                if not group_conflict(hass, entry.entity_id, configured):
                    found.append(entry.entity_id)
            elif entry.domain == "binary_sensor" and device_class in PRESENCE_DEVICE_CLASSES:
                if entry.entity_id not in room.presence_sensors:
                    found.append(entry.entity_id)
            elif (
                entry.domain == "sensor"
                and device_class == "illuminance"
                and not room.illuminance_sensor
            ):
                found.append(entry.entity_id)
        if found:
            result[room_id] = sorted(found)
    return result


def _own_issues(hass: HomeAssistant, prefix: str) -> set[str]:
    return {
        issue_id
        for (domain, issue_id) in ir.async_get(hass).issues
        if domain == DOMAIN and issue_id.startswith(prefix)
    }


@callback
def async_check_issues(hass: HomeAssistant, coordinator: CircadianCoordinator) -> None:
    """Create the issues that apply now and delete the ones that no longer do."""
    if coordinator.ready_since is None:
        return  # Home Assistant is starting: checked as soon as it is done
    wanted = _kept_time_issues(hass, coordinator)
    _release_moved_lamps(hass, coordinator.config_entry)

    for lamp, title in adaptive_lighting_conflicts(hass, set(coordinator.room_of_lamp)).items():
        issue_id = f"{AL_ISSUE}_{lamp}"
        wanted.add(issue_id)
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=AL_ISSUE,
            translation_placeholders={"light": _name(hass, lamp), "adaptive_lighting": title},
        )

    for room_id, entities in new_entities(hass, coordinator).items():
        digest = hashlib.sha1(",".join(entities).encode(), usedforsecurity=False).hexdigest()[:8]
        issue_id = f"{NEW_ISSUE}_{room_id}_{digest}"
        wanted.add(issue_id)
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=NEW_ISSUE,
            translation_placeholders={
                "room": coordinator.rooms[room_id].title,
                "entities": ", ".join(_name(hass, e) for e in entities),
            },
        )

    wanted |= _create_issues(hass, config_issues(hass, coordinator))

    for issue_id in _all_own_issues(hass) - wanted:
        ir.async_delete_issue(hass, DOMAIN, issue_id)


@callback
def _check_time_entities(hass: HomeAssistant, coordinator: CircadianCoordinator) -> None:
    """Do the same for the bedtime and wake entities alone."""
    wanted = _kept_time_issues(hass, coordinator)
    wanted |= _create_issues(hass, _time_entity_issues(hass, coordinator, dt_util.utcnow()))
    for prefix in TIME_ENTITY_PREFIXES:
        for issue_id in _own_issues(hass, prefix) - wanted:
            ir.async_delete_issue(hass, DOMAIN, issue_id)


def _create_issues(hass: HomeAssistant, issues: list[tuple[str, str, dict[str, str]]]) -> set[str]:
    """Create configuration issues; return their ids."""
    for issue_id, key, placeholders in issues:
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=key,
            translation_placeholders=placeholders,
        )
    return {issue_id for issue_id, _key, _placeholders in issues}


def _all_own_issues(hass: HomeAssistant) -> set[str]:
    found: set[str] = set()
    for prefix in PREFIXES:
        found |= _own_issues(hass, prefix)
    return found


def _down_for(watch: Watch, entity_id: str, state: Any, now: datetime) -> timedelta | None:
    """Return how long an entity has been unavailable or missing (None: it is fine)."""
    if state is not None and state.state not in BAD_STATES:
        watch.down_since.pop(entity_id, None)
        return None
    since = watch.down_since.setdefault(entity_id, now)
    if state is not None:
        since = min(since, state.last_changed)
    return now - since


def _reading(state: Any) -> float | None:
    try:
        return float(state.state)
    except (TypeError, ValueError):
        return None


@callback
def _release_moved_lamps(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Take the lamps whose device left the area out of their zone, and note them.

    A lamp gone from the registry stays (``zone_light_missing``), and nothing moves
    when the area itself was deleted.
    """
    registry, areas = er.async_get(hass), ar.async_get(hass)
    for subentry in list(entry.subentries.values()):
        area_id = subentry.data.get(CONF_AREA)
        if (
            subentry.subentry_type != SUBENTRY_ROOM
            or not room_zone(subentry.data)
            or areas.async_get_area(area_id) is None
        ):
            continue
        lamps = room_lamps(subentry.data)
        moved = {
            light
            for light in lamps
            if (found := registry.async_get(light)) is not None
            and found.disabled_by is None
            and entity_area(hass, light) != area_id
        }
        if not moved:
            continue
        data = {
            **subentry.data,
            CONF_LAMPS: {light: values for light, values in lamps.items() if light not in moved},
            CONF_ZONE_MOVED: sorted(moved | set(subentry.data.get(CONF_ZONE_MOVED) or ())),
        }
        hass.config_entries.async_update_subentry(entry, subentry, data=data)


def _zone_issues(
    hass: HomeAssistant, entry: ConfigEntry
) -> tuple[list[tuple[str, str, dict[str, str]]], set[str]]:
    """Return the issues about lamps that left their zone, and the missing lamps."""
    registry = er.async_get(hass)
    owners = lamp_owners(entry)
    issues: list[tuple[str, str, dict[str, str]]] = []
    missing: set[str] = set()
    for room_id, subentry in entry.subentries.items():
        if subentry.subentry_type != SUBENTRY_ROOM or not room_zone(subentry.data):
            continue
        for light in room_lamps(subentry.data):
            found = registry.async_get(light)
            if found is not None and found.disabled_by is None:
                continue
            missing.add(light)
            issues.append(
                (
                    f"{ZONE_LIGHT_MISSING}_{light}",
                    ZONE_LIGHT_MISSING,
                    {"light": _name(hass, light), "room": subentry.title},
                )
            )
        # Settled once back in the area, attached to another room, or deleted.
        issues.extend(
            (
                f"{ZONE_LIGHT_MOVED}_{room_id}_{light}",
                ZONE_LIGHT_MOVED,
                {"light": _name(hass, light), "room": subentry.title},
            )
            for light in subentry.data.get(CONF_ZONE_MOVED) or ()
            if light not in owners
            and registry.async_get(light) is not None
            and entity_area(hass, light) != subentry.data.get(CONF_AREA)
        )
    return issues, missing


def config_issues(
    hass: HomeAssistant, coordinator: CircadianCoordinator
) -> list[tuple[str, str, dict[str, str]]]:
    """Return the configuration issues that apply now: (issue id, key, placeholders)."""
    watch = _WATCHES.setdefault(coordinator.config_entry.entry_id, Watch())
    now = dt_util.utcnow()
    issues, missing_lamps = _zone_issues(hass, coordinator.config_entry)

    for room_id, subentry in coordinator.config_entry.subentries.items():
        if subentry.subentry_type != SUBENTRY_ROOM:
            continue
        lamps = room_lamps(subentry.data)
        for light, values in lamps.items():
            if values.get(CONF_ENABLED, True) and not values.get(CONF_LUMENS):
                issues.append(
                    (
                        f"{LAMP_WITHOUT_OUTPUT}_{light}",
                        LAMP_WITHOUT_OUTPUT,
                        {"light": _name(hass, light), "room": subentry.title},
                    )
                )
        config = coordinator.rooms.get(room_id)
        if config is None:
            continue
        if not any(enabled(values) for values in lamps.values()):
            issues.append(
                (f"{ROOM_WITHOUT_LAMPS}_{room_id}", ROOM_WITHOUT_LAMPS, {"room": config.title})
            )
        if config.outdoor is None and not config.presence_sensors:
            issues.append(
                (
                    f"{ROOM_WITHOUT_PRESENCE}_{room_id}",
                    ROOM_WITHOUT_PRESENCE,
                    {"room": config.title},
                )
            )

    issues.extend(_sensor_issues(hass, coordinator, watch, now))

    for lamp in sorted(coordinator.room_of_lamp):
        down = _down_for(watch, lamp, hass.states.get(lamp), now)
        if down is not None and down >= LAMP_DOWN and lamp not in missing_lamps:
            room = coordinator.rooms.get(coordinator.room_of_lamp[lamp])
            issues.append(
                (
                    f"{LAMP_UNAVAILABLE}_{lamp}",
                    LAMP_UNAVAILABLE,
                    {"light": _name(hass, lamp), "room": room.title if room else ""},
                )
            )

    for room_id, watch in sorted(coordinator.anomalies.items()):
        config = coordinator.rooms.get(room_id)
        if watch.anomaly is None or config is None:
            continue
        issues.append(
            (
                f"{watch.anomaly}_{room_id}",
                watch.anomaly,
                {
                    "room": config.title,
                    "lamps": ", ".join(_name(hass, lamp) for lamp in watch.lamps),
                    **{
                        name: f"{watch.details.get(key, 0):g}"
                        for name, key in ANOMALY_VALUES[watch.anomaly].items()
                    },
                },
            )
        )

    issues.extend(_time_entity_issues(hass, coordinator, now))
    return issues


def _missing_id(coordinator: CircadianCoordinator, key: str, entity: str) -> str:
    household = entity in (coordinator.bedtime_entity, coordinator.wake_entity)
    return key if household else f"{key}_{entity}"


def _kept_time_issues(hass: HomeAssistant, coordinator: CircadianCoordinator) -> set[str]:
    """Return the issues of the entities not there yet after a start: left as they are.

    Nothing is known of them until then, and deleting an issue would forget that
    the user chose to ignore it.
    """
    if not coordinator.time_entities_settling(dt_util.utcnow()):
        return set()
    return {
        issue_id
        for entity in coordinator.time_entities
        if hass.states.get(entity) is None
        for issue_id in (
            _missing_id(coordinator, BEDTIME_ENTITY_MISSING, entity),
            _missing_id(coordinator, WAKE_ENTITY_MISSING, entity),
            f"{TIME_ENTITY_UNAVAILABLE}_{entity}",
        )
    }


def _gives_time(state: State | None) -> bool:
    return state is not None and entity_time(state.state) is not None


def _time_entity_issues(
    hass: HomeAssistant, coordinator: CircadianCoordinator, now: datetime
) -> list[tuple[str, str, dict[str, str]]]:
    """Flag the bedtime and wake entities, of the household or a room, that give no time."""
    watch = _WATCHES.setdefault(coordinator.config_entry.entry_id, Watch())
    settling = coordinator.time_entities_settling(now)
    missing: dict[str, str] = {}
    for key, entities in (
        (
            BEDTIME_ENTITY_MISSING,
            [coordinator.bedtime_entity, *(c.bedtime_entity for c in coordinator.rooms.values())],
        ),
        (
            WAKE_ENTITY_MISSING,
            [coordinator.wake_entity, *(c.wake_entity for c in coordinator.rooms.values())],
        ),
    ):
        for entity in entities:
            if entity:
                missing.setdefault(entity, key)
    issues: list[tuple[str, str, dict[str, str]]] = []
    for entity, key in sorted(missing.items()):
        state = hass.states.get(entity)
        if state is None:
            if not settling:
                issues.append((_missing_id(coordinator, key, entity), key, {"entity": entity}))
            continue
        # "Unknown" is how a schedule says that it has no time to give: no issue.
        if state.state == STATE_UNKNOWN or _gives_time(state):
            watch.down_since.pop(entity, None)
            continue
        since = min(watch.down_since.setdefault(entity, now), state.last_changed)
        if now - since >= SENSOR_DOWN:
            issues.append(
                (
                    f"{TIME_ENTITY_UNAVAILABLE}_{entity}",
                    TIME_ENTITY_UNAVAILABLE,
                    {"entity": _name(hass, entity)},
                )
            )
    return issues


def _room_sensors(coordinator: CircadianCoordinator) -> tuple[dict[str, list[str]], set[str]]:
    """Return the rooms' light sensors with the rooms using them, and the uncalibrated ones."""
    rooms_of: dict[str, list[str]] = {}
    uncalibrated: set[str] = set()
    for config in coordinator.rooms.values():
        for entity, rank, conversion, _scale in coordinator.sources(config):
            if rank > 1:
                continue  # The household chain has its own conversion settings.
            rooms = rooms_of.setdefault(entity, [])
            if config.title not in rooms:
                rooms.append(config.title)
            if conversion == Conversion():
                uncalibrated.add(entity)
            else:
                uncalibrated.discard(entity)
    return rooms_of, uncalibrated


def _sensor_issues(
    hass: HomeAssistant, coordinator: CircadianCoordinator, watch: Watch, now: datetime
) -> list[tuple[str, str, dict[str, str]]]:
    """Flag the rooms' light sensors that are down or need calibrating."""
    rooms_of, uncalibrated = _room_sensors(coordinator)
    issues: list[tuple[str, str, dict[str, str]]] = []
    for entity, rooms in sorted(rooms_of.items()):
        state = hass.states.get(entity)
        placeholders = {"sensor": _name(hass, entity), "rooms": ", ".join(rooms)}
        down = _down_for(watch, entity, state, now)
        if down is not None:
            if down >= SENSOR_DOWN:
                issues.append((f"{SENSOR_UNAVAILABLE}_{entity}", SENSOR_UNAVAILABLE, placeholders))
            continue
        if entity not in uncalibrated:
            watch.lowest.pop(entity, None)
            continue
        attributes = state.attributes if state else {}
        if (
            attributes.get("device_class") != "illuminance"
            and attributes.get("unit_of_measurement") != LIGHT_LUX
        ):
            issues.append((f"{SENSOR_NOT_LUX}_{entity}", SENSOR_NOT_LUX, placeholders))
            continue
        if (value := _reading(state)) is not None:
            watch.lowest[entity] = min(value, watch.lowest.get(entity, value))
        lowest = watch.lowest.get(entity)
        if lowest is not None and lowest > NEAR_DARK_LUX and now - watch.started >= DARK_WINDOW:
            issues.append(
                (
                    f"{SENSOR_NEVER_DARK}_{entity}",
                    SENSOR_NEVER_DARK,
                    {**placeholders, "lowest": f"{lowest:g}"},
                )
            )
    return issues


@callback
def async_setup_repairs(hass: HomeAssistant, coordinator: CircadianCoordinator) -> None:
    """Check once Home Assistant has started, then every few minutes while the entry is loaded.

    The bedtime and wake entities come from integrations that may load after this
    one: they have their own check at the end of the time left to them, and as soon
    as one of them appears or gives a time again.
    """
    on_unload = coordinator.config_entry.async_on_unload

    @callback
    def _check_times(_now: datetime) -> None:
        _check_time_entities(hass, coordinator)

    @callback
    def _started(_hass: HomeAssistant) -> None:
        async_check_issues(hass, coordinator)
        # One second more: the delay must be over when the check runs.
        delay = TIME_ENTITY_GRACE + timedelta(seconds=1)
        on_unload(async_call_later(hass, delay, _check_times))

    @callback
    def _time_entity_changed(event: Event[EventStateChangedData]) -> None:
        old, new = event.data["old_state"], event.data["new_state"]
        if new is not None and (old is None or (_gives_time(new) and not _gives_time(old))):
            _check_time_entities(hass, coordinator)

    if coordinator.time_entities:
        on_unload(
            async_track_state_change_event(
                hass, sorted(coordinator.time_entities), _time_entity_changed
            )
        )
    on_unload(async_at_started(hass, _started))

    @callback
    def _check(_now: datetime) -> None:
        async_check_issues(hass, coordinator)

    @callback
    def _entry_changed(_change: ConfigEntryChange, entry: ConfigEntry) -> None:
        if entry.domain == ADAPTIVE_LIGHTING:
            async_check_issues(hass, coordinator)

    on_unload(async_track_time_interval(hass, _check, CHECK_INTERVAL))
    on_unload(async_dispatcher_connect(hass, SIGNAL_CONFIG_ENTRY_CHANGED, _entry_changed))


@callback
def async_delete_all_issues(hass: HomeAssistant) -> None:
    """Delete every issue of the integration (the entry is removed)."""
    for issue_id in _all_own_issues(hass):
        ir.async_delete_issue(hass, DOMAIN, issue_id)
