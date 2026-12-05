"""Repairs: warn about lamps also driven by Adaptive Lighting, suggest new devices.

Both are informational issues (the user acts from the integration page or from
Adaptive Lighting), refreshed at start-up, every few minutes and as soon as an
Adaptive Lighting entry changes (so a lamp removed from it clears its issue at
once). Hidden entities (status LEDs and the like) are never suggested. An
ignored suggestion comes back only when the list of new entities changes.
"""

from __future__ import annotations

import hashlib
from datetime import timedelta
from typing import TYPE_CHECKING

from homeassistant.config_entries import (
    SIGNAL_CONFIG_ENTRY_CHANGED,
    ConfigEntry,
    ConfigEntryChange,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_time_interval

from .config_flow import area_entities, entity_device_class, group_conflict
from .const import DOMAIN, PRESENCE_DEVICE_CLASSES, SUBENTRY_ROOM
from .lamps import room_lamps

if TYPE_CHECKING:
    from datetime import datetime

    from .coordinator import CircadianCoordinator

ADAPTIVE_LIGHTING = "adaptive_lighting"
AL_ISSUE = "adaptive_lighting_conflict"
NEW_ISSUE = "new_entities"
CHECK_INTERVAL = timedelta(minutes=10)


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
    """Return, per room, lights and sensors of its area that are not configured yet."""
    # Lights attached to a room, used by the automations or not, are settled.
    configured = {
        light
        for subentry in coordinator.config_entry.subentries.values()
        if subentry.subentry_type == SUBENTRY_ROOM
        for light in room_lamps(subentry.data)
    }
    result: dict[str, list[str]] = {}
    for room_id, room in coordinator.rooms.items():
        if not room.area_id:
            continue
        found: list[str] = []
        for entry in area_entities(hass, room.area_id):
            if (
                entry.platform == DOMAIN
                or entry.entity_id in configured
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
    wanted: set[str] = set()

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

    for issue_id in (_own_issues(hass, AL_ISSUE) | _own_issues(hass, NEW_ISSUE)) - wanted:
        ir.async_delete_issue(hass, DOMAIN, issue_id)


@callback
def async_setup_repairs(hass: HomeAssistant, coordinator: CircadianCoordinator) -> None:
    """Check now and every few minutes while the entry is loaded."""
    async_check_issues(hass, coordinator)

    @callback
    def _check(_now: datetime) -> None:
        async_check_issues(hass, coordinator)

    @callback
    def _entry_changed(_change: ConfigEntryChange, entry: ConfigEntry) -> None:
        if entry.domain == ADAPTIVE_LIGHTING:
            async_check_issues(hass, coordinator)

    coordinator.config_entry.async_on_unload(
        async_track_time_interval(hass, _check, CHECK_INTERVAL)
    )
    coordinator.config_entry.async_on_unload(
        async_dispatcher_connect(hass, SIGNAL_CONFIG_ENTRY_CHANGED, _entry_changed)
    )


@callback
def async_delete_all_issues(hass: HomeAssistant) -> None:
    """Delete every issue of the integration (the entry is removed)."""
    for issue_id in _own_issues(hass, AL_ISSUE) | _own_issues(hass, NEW_ISSUE):
        ir.async_delete_issue(hass, DOMAIN, issue_id)
