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
    CONF_INSTANT_ON,
    CONF_LAMP_COUNT,
    CONF_LAMP_KIND,
    CONF_LAMPS,
    CONF_LAYER,
    CONF_LIGHT,
    CONF_LUMENS,
    CONF_ROOM,
    CONF_SEPARATE_COMMANDS,
    CONF_START_LEVEL,
    CONF_WHITE_ONLY,
    CONF_ZONE,
    DEFAULT_LAMP_KIND,
    DEFAULT_LAYER,
    SUBENTRY_LAMP,
    SUBENTRY_ROOM,
)
from .detection import guess_lamp

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry, ConfigSubentry
    from homeassistant.core import HomeAssistant, State

# Attributes listing the members of a group: Home Assistant light groups use
# ``entity_id``; Zigbee2MQTT and deCONZ groups expose ``group_entities``.
GROUP_MEMBER_ATTRIBUTES = (ATTR_ENTITY_ID, "group_entities")


def room_lamps(data: Any) -> dict[str, dict[str, Any]]:
    """Return the lamps stored in a room's data, by light entity id."""
    return {light: dict(values) for light, values in (data.get(CONF_LAMPS) or {}).items()}


def enabled(values: dict[str, Any]) -> bool:
    """Return whether a lamp takes part in the automations."""
    return bool(values.get(CONF_ENABLED, True)) and bool(values.get(CONF_LUMENS))


def is_light_group(state: State | None) -> bool:
    """Return whether a light drives several lamps at once (a group)."""
    if state is None:
        return False
    return any(
        isinstance(state.attributes.get(attr), list | tuple) for attr in GROUP_MEMBER_ATTRIBUTES
    )


# Makers whose colour lamps light a separate accent source (an RGB ring around a
# white panel) when they receive a colour: AwoX ceiling lights, for example.
SEPARATE_COLOUR_LIGHT_MAKERS = ("awox",)


def has_separate_colour_light(hass: HomeAssistant, light: str) -> bool:
    """Guess whether a light's colour channel drives a separate accent source."""
    state = hass.states.get(light)
    modes = set(state.attributes.get("supported_color_modes") or ()) if state else set()
    if "color_temp" not in modes or not modes & {"hs", "xy", "rgb", "rgbw", "rgbww"}:
        return False
    entry = er.async_get(hass).async_get(light)
    device = dr.async_get(hass).async_get(entry.device_id) if entry and entry.device_id else None
    maker = (device.manufacturer or "").lower() if device else ""
    return any(name in maker for name in SEPARATE_COLOUR_LIGHT_MAKERS)


def white_only_lamps(hass: HomeAssistant, entry: ConfigEntry) -> frozenset[str]:
    """Return the lamps driven by colour temperature only, never by a colour.

    The lamp settings decide; by default, lamps of makers known to light a
    separate accent source with colours.
    """
    lamps: set[str] = set()
    for subentry in entry.subentries.values():
        if subentry.subentry_type != SUBENTRY_ROOM:
            continue
        for light, values in room_lamps(subentry.data).items():
            choice = values.get(CONF_WHITE_ONLY)
            if choice is None:
                choice = has_separate_colour_light(hass, light)
            if choice:
                lamps.add(light)
    return frozenset(lamps)


GROUP_MODELS = ("group",)
"""Device models of groups: Zigbee2MQTT creates a device of model "Group" for each group."""


def is_group_device(hass: HomeAssistant, light: str) -> bool:
    """Return whether a light's device is a group (Zigbee2MQTT)."""
    entry = er.async_get(hass).async_get(light)
    device = dr.async_get(hass).async_get(entry.device_id) if entry and entry.device_id else None
    model = (device.model or "").strip().lower() if device else ""
    return model in GROUP_MODELS


def lamp_choices(entry: ConfigEntry, key: str) -> dict[str, bool | None]:
    """Return a lamp setting by light, None where the lamp leaves it to detection."""
    choices: dict[str, bool | None] = {}
    for subentry in entry.subentries.values():
        if subentry.subentry_type != SUBENTRY_ROOM:
            continue
        for light, values in room_lamps(subentry.data).items():
            choice = values.get(key)
            choices[light] = None if choice is None else bool(choice)
    return choices


def instant_on_lamps(entry: ConfigEntry) -> frozenset[str]:
    """Return the lamps switched on without transition (lamp setting, off by default)."""
    return frozenset(
        light for light, choice in lamp_choices(entry, CONF_INSTANT_ON).items() if choice
    )


def start_levels(entry: ConfigEntry) -> dict[str, float]:
    """Return the start level of the lamps that have one, as a share (0-1)."""
    levels: dict[str, float] = {}
    for subentry in entry.subentries.values():
        if subentry.subentry_type != SUBENTRY_ROOM:
            continue
        for light, values in room_lamps(subentry.data).items():
            value = values.get(CONF_START_LEVEL)
            if value not in (None, "") and float(value) > 0:
                levels[light] = min(float(value), 100.0) / 100
    return levels


def detect_group(hass: HomeAssistant, light: str) -> bool:
    """Return whether a light drives several lamps with one command (a group)."""
    return is_light_group(hass.states.get(light)) or is_group_device(hass, light)


def separate_commands(hass: HomeAssistant, entry: ConfigEntry) -> frozenset[str]:
    """Return the lamps handled as groups now: brightness and colour in two commands.

    The lamp settings decide; by default groups do (their lamps tend to flash when
    both come at once, as with the same option of Adaptive Lighting). Detection
    runs on the current states: a group whose state is not there yet (Home
    Assistant starting, MQTT not connected) is recognised at the next call.
    """
    return frozenset(
        light
        for light, choice in lamp_choices(entry, CONF_SEPARATE_COMMANDS).items()
        if (detect_group(hass, light) if choice is None else choice)
    )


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
    # A light group lists its members: its output is theirs added up.
    for attribute in GROUP_MEMBER_ATTRIBUTES:
        members = state.attributes.get(attribute) if state else None
        if isinstance(members, list | tuple) and len(members) > 1:
            values[CONF_LAMP_COUNT] = len(members)
            break
    return values


def entity_area(hass: HomeAssistant, entity_id: str | None) -> str | None:
    """Return the area of an entity: its own, else the one of its device."""
    entry = er.async_get(hass).async_get(entity_id) if entity_id else None
    if entry is None:
        return None
    if entry.area_id is None and entry.device_id:
        device = dr.async_get(hass).async_get(entry.device_id)
        return device.area_id if device else None
    return entry.area_id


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


def room_zone(data: Any) -> str | None:
    """Return the zone name in a room's data (None: the main zone of its area)."""
    return str(data.get(CONF_ZONE) or "").strip() or None


def area_rooms(entry: ConfigEntry, area_id: str | None) -> dict[str, ConfigSubentry]:
    """Return the rooms (main zone and zones) of a Home Assistant area."""
    return {
        subentry_id: subentry
        for subentry_id, subentry in entry.subentries.items()
        if subentry.subentry_type == SUBENTRY_ROOM and subentry.data.get(CONF_AREA) == area_id
    }


def main_room(entry: ConfigEntry, area_id: str | None) -> ConfigSubentry | None:
    """Return the main zone of an area."""
    rooms = area_rooms(entry, area_id).values()
    return next((room for room in rooms if room_zone(room.data) is None), None)


def lamp_owners(entry: ConfigEntry) -> dict[str, ConfigSubentry]:
    """Return the room each attached light belongs to."""
    return {
        light: subentry
        for subentry in entry.subentries.values()
        if subentry.subentry_type == SUBENTRY_ROOM
        for light in room_lamps(subentry.data)
    }


def plan_zone_lamps(
    hass: HomeAssistant,
    entry: ConfigEntry,
    area_id: str,
    room_id: str | None,
    chosen: list[str],
) -> dict[str | None, dict[str, dict[str, Any]]]:
    """Return the lamps of each room that changes when a zone gets ``chosen``.

    The zone itself is under ``room_id`` (None: not created yet). A light belongs to
    one room only and keeps its settings when it moves. Lights the zone gives up go
    back to the main zone. A light picked for the zone is meant to be used: it is
    enabled, even without a known output (Repairs then asks for it).
    """
    owners = lamp_owners(entry)
    rooms: dict[str | None, dict[str, dict[str, Any]]] = {
        room_id: room_lamps(entry.subentries[room_id].data) if room_id else {}
    }
    own = rooms[room_id]
    for light in chosen:
        if light in own:
            continue
        owner = owners.get(light)
        if owner is None:
            values = guess_values(hass, light)
        else:
            lamps = rooms.setdefault(owner.subentry_id, room_lamps(owner.data))
            values = lamps.pop(light)
        own[light] = {**values, CONF_ENABLED: True}
    given_up = {light: own.pop(light) for light in set(own) - set(chosen)}
    main = main_room(entry, area_id)
    if main is not None and (back := _in_area(hass, area_id, given_up)):
        rooms.setdefault(main.subentry_id, room_lamps(main.data)).update(back)
    return rooms


def _in_area(
    hass: HomeAssistant, area_id: str | None, lamps: dict[str, dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    present = set(area_lights(hass, area_id))
    return {light: values for light, values in sorted(lamps.items()) if light in present}


def store_lamps(
    hass: HomeAssistant, entry: ConfigEntry, rooms: dict[str, dict[str, dict[str, Any]]]
) -> None:
    """Save the lamps of several rooms."""
    for room_id, lamps in rooms.items():
        subentry = entry.subentries[room_id]
        hass.config_entries.async_update_subentry(
            entry, subentry, data={**subentry.data, CONF_LAMPS: lamps}
        )


type ZonesSnapshot = dict[str, tuple[str | None, dict[str, dict[str, Any]]]]


def zones_snapshot(entry: ConfigEntry) -> ZonesSnapshot:
    """Return the area and the lamps of every zone other than the main ones."""
    return {
        subentry_id: (subentry.data.get(CONF_AREA), room_lamps(subentry.data))
        for subentry_id, subentry in entry.subentries.items()
        if subentry.subentry_type == SUBENTRY_ROOM and room_zone(subentry.data)
    }


def give_back_lamps(hass: HomeAssistant, entry: ConfigEntry, before: ZonesSnapshot) -> None:
    """Attach the lamps of the zones removed since ``before`` to the main zone of their area."""
    for room_id, (area_id, lamps) in before.items():
        if room_id in entry.subentries or (main := main_room(entry, area_id)) is None:
            continue
        owners = lamp_owners(entry)
        free = {light: values for light, values in lamps.items() if light not in owners}
        if back := _in_area(hass, area_id, free):
            store_lamps(hass, entry, {main.subentry_id: {**room_lamps(main.data), **back}})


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
