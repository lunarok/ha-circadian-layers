"""The lamps of a room: every light of its area, each one used by the automations or not.

Home Assistant shows config subentries side by side, so lamps live inside their
room's subentry (``data["lamps"][entity_id]``) rather than as subentries of
their own. A light that is attached but not enabled is left completely alone:
not driven, not checked against Adaptive Lighting, not suggested again.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import (
    CONF_AREA,
    CONF_ENABLED,
    CONF_LAMP_COUNT,
    CONF_LAMP_KIND,
    CONF_LAMPS,
    CONF_LAYER,
    CONF_LIGHT,
    CONF_LUMENS,
    CONF_ROOM,
    DEFAULT_LAMP_KIND,
    DEFAULT_LAYER,
    SUBENTRY_LAMP,
    SUBENTRY_ROOM,
)
from .detection import guess_lamp

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant


def room_lamps(data: Any) -> dict[str, dict[str, Any]]:
    """Return the lamps stored in a room's data, by light entity id."""
    return {light: dict(values) for light, values in (data.get(CONF_LAMPS) or {}).items()}


def enabled(values: dict[str, Any]) -> bool:
    """Return whether a lamp takes part in the automations."""
    return bool(values.get(CONF_ENABLED, True)) and bool(values.get(CONF_LUMENS))


def guess_values(hass: HomeAssistant, entity_id: str) -> dict[str, Any]:
    """Suggest lumens, kind and layer for a light from its names and device."""
    entity = er.async_get(hass).async_get(entity_id)
    device = dr.async_get(hass).async_get(entity.device_id) if entity and entity.device_id else None
    state = hass.states.get(entity_id)
    guess = guess_lamp(
        state.name if state else None,
        entity.original_name if entity else None,
        device.name if device else None,
        device.model if device else None,
        device.model_id if device else None,
    )
    values: dict[str, Any] = {
        CONF_LAYER: guess.layer.value if guess.layer else DEFAULT_LAYER,
        CONF_LAMP_KIND: guess.lamp_kind or DEFAULT_LAMP_KIND,
    }
    if guess.lumens:
        values[CONF_LUMENS] = guess.lumens
    # A Home Assistant light group lists its members: its output is theirs added up.
    members = state.attributes.get(ATTR_ENTITY_ID) if state else None
    if isinstance(members, list | tuple) and len(members) > 1:
        values[CONF_LAMP_COUNT] = len(members)
    return values


def area_lights(hass: HomeAssistant, area_id: str | None) -> list[str]:
    """Return the enabled light entities of an area, directly or through their device."""
    if not area_id:
        return []
    from .config_flow import area_entities  # noqa: PLC0415 - avoid an import cycle

    return sorted(e.entity_id for e in area_entities(hass, area_id) if e.domain == "light")


def is_hidden(hass: HomeAssistant, entity_id: str) -> bool:
    """Return whether the user hid the entity (status LEDs and the like)."""
    entry = er.async_get(hass).async_get(entity_id)
    return entry is not None and entry.hidden_by is not None


def attach_area_lights(
    hass: HomeAssistant,
    area_id: str | None,
    lamps: dict[str, dict[str, Any]],
    taken: set[str],
    *,
    enable: bool = True,
) -> dict[str, dict[str, Any]]:
    """Add the area's lights not attached anywhere yet.

    With ``enable``, a light is enabled when it is visible and its lumens could
    be guessed; otherwise it is attached disabled, for the user to complete or
    leave off.
    """
    result = dict(lamps)
    for light in area_lights(hass, area_id):
        if light in result or light in taken:
            continue
        values = guess_values(hass, light)
        values[CONF_ENABLED] = enable and CONF_LUMENS in values and not is_hidden(hass, light)
        result[light] = values
    return result


def attached_elsewhere(entry: ConfigEntry, room_id: str | None) -> set[str]:
    """Return the lights attached to the other rooms of the entry."""
    return {
        light
        for subentry_id, subentry in entry.subentries.items()
        if subentry.subentry_type == SUBENTRY_ROOM and subentry_id != room_id
        for light in room_lamps(subentry.data)
    }


def migrate_lamp_subentries(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Move lamp subentries (before 0.8) into their rooms and attach the other area lights."""
    hass_entries = hass.config_entries
    moved: dict[str, dict[str, dict[str, Any]]] = {}
    for subentry_id, subentry in list(entry.subentries.items()):
        if subentry.subentry_type != SUBENTRY_LAMP:
            continue
        data = dict(subentry.data)
        light = data.pop(CONF_LIGHT)
        room = data.pop(CONF_ROOM, None)
        data[CONF_ENABLED] = True
        if room in entry.subentries:
            moved.setdefault(room, {})[light] = data
        hass_entries.async_remove_subentry(entry, subentry_id)
    taken: set[str] = set()
    for lamps in moved.values():
        taken |= set(lamps)
    for room_id, subentry in list(entry.subentries.items()):
        if subentry.subentry_type != SUBENTRY_ROOM:
            continue
        lamps = {**room_lamps(subentry.data), **moved.get(room_id, {})}
        # Lights the user had not added stay off the automations.
        lamps = attach_area_lights(hass, subentry.data.get(CONF_AREA), lamps, taken, enable=False)
        taken |= set(lamps)
        hass_entries.async_update_subentry(
            entry, subentry, data={**subentry.data, CONF_LAMPS: lamps}
        )
