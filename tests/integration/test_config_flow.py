import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.circadian_layers.const import (
    CONF_AREA,
    CONF_BEDTIME,
    CONF_GAMMA,
    CONF_HIGHER_NEEDS,
    CONF_ILLUMINANCE_SENSOR,
    CONF_LAMP_KIND,
    CONF_LAYER,
    CONF_LIGHT,
    CONF_LUMENS,
    CONF_MANUAL_TIMEOUT,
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
    CONF_WATTS,
    DOMAIN,
    SUBENTRY_LAMP,
    SUBENTRY_ROOM,
)

SETTINGS = {
    CONF_BEDTIME: "23:00:00",
    CONF_WAKE_TIME: "06:30:00",
    CONF_PROFILE: "strict",
    CONF_MANUAL_TIMEOUT: 30,
}
ROOM_INPUT = {
    CONF_USAGE: "living",
    CONF_SURFACE: 25,
    CONF_OFF_DELAY: 5,
    CONF_PRESENCE_SENSORS: [],
    CONF_HIGHER_NEEDS: False,
    CONF_NIGHT_WITHOUT_NIGHT_LAMP: "dim_ambient",
}


def lamp_input(room_id: str, **overrides):
    values = {
        CONF_ROOM: room_id,
        CONF_LAYER: "ambient",
        CONF_LAMP_KIND: "led_bulb",
        CONF_PRIMARY: False,
        CONF_MIN_LEVEL: 2,
        CONF_GAMMA: 1.0,
    }
    values.update(overrides)
    return values


def room_id(entry: MockConfigEntry) -> str:
    return next(sid for sid, sub in entry.subentries.items() if sub.subentry_type == SUBENTRY_ROOM)


async def start_subentry(hass, entry, subentry_type, source="user", subentry_id=None):
    context = {"source": source}
    if subentry_id:
        context["subentry_id"] = subentry_id
    return await hass.config_entries.subentries.async_init(
        (entry.entry_id, subentry_type), context=context
    )


# --- Global entry ---------------------------------------------------------------


async def test_user_flow_creates_global_entry(hass: HomeAssistant):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], SETTINGS)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Circadian Layers"
    assert result["options"] == SETTINGS


async def test_single_instance(hass: HomeAssistant, entry):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_options_flow(hass: HomeAssistant, entry):
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(result["flow_id"], SETTINGS)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == SETTINGS


# --- Rooms ----------------------------------------------------------------------


async def test_room_prefills_sensors_of_the_area(hass: HomeAssistant, entry, living_area):
    entities = er.async_get(hass)
    motion = entities.async_get_or_create(
        "binary_sensor", "test", "motion", original_device_class="motion"
    )
    entities.async_update_entity(motion.entity_id, area_id=living_area.id)
    lux = entities.async_get_or_create("sensor", "test", "lux", original_device_class="illuminance")
    entities.async_update_entity(lux.entity_id, area_id=living_area.id)
    elsewhere = entities.async_get_or_create(
        "binary_sensor", "test", "door", original_device_class="door"
    )
    entities.async_update_entity(elsewhere.entity_id, area_id=living_area.id)

    result = await start_subentry(hass, entry, SUBENTRY_ROOM)
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_AREA: living_area.id}
    )
    assert result["step_id"] == "room"
    schema = {str(key): key for key in result["data_schema"].schema}
    assert schema[CONF_PRESENCE_SENSORS].default() == [motion.entity_id]
    assert schema[CONF_ILLUMINANCE_SENSOR].description == {"suggested_value": lux.entity_id}

    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"],
        {**ROOM_INPUT, CONF_PRESENCE_SENSORS: [motion.entity_id]},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    subentry = next(iter(entry.subentries.values()))
    assert subentry.title == "Living room"
    assert subentry.unique_id == living_area.id
    assert subentry.data[CONF_AREA] == living_area.id
    assert subentry.data[CONF_PRESENCE_SENSORS] == [motion.entity_id]


async def test_room_area_only_once(hass: HomeAssistant, entry_with_room, living_area):
    result = await start_subentry(hass, entry_with_room, SUBENTRY_ROOM)
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_AREA: living_area.id}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_room_reconfigure(hass: HomeAssistant, entry_with_room, living_area):
    sid = room_id(entry_with_room)
    result = await start_subentry(hass, entry_with_room, SUBENTRY_ROOM, "reconfigure", sid)
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"next_step_id": "settings"}
    )
    assert result["step_id"] == "settings"
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {**ROOM_INPUT, CONF_SURFACE: 30, CONF_HIGHER_NEEDS: True}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    data = entry_with_room.subentries[sid].data
    assert data[CONF_SURFACE] == 30
    assert data[CONF_HIGHER_NEEDS] is True
    assert data[CONF_AREA] == living_area.id


# --- Lamps ----------------------------------------------------------------------


async def test_lamp_needs_a_room(hass: HomeAssistant, entry):
    result = await start_subentry(hass, entry, SUBENTRY_LAMP)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_rooms"


async def test_lamp_guess_from_device(hass: HomeAssistant, entry_with_room, living_area):
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry_with_room.entry_id,
        identifiers={("test", "bulb")},
        name="Ceiling bulb",
        model="Hue White E27 806 lumen",
    )
    dr.async_get(hass).async_update_device(device.id, area_id=living_area.id)
    light = er.async_get(hass).async_get_or_create("light", "test", "bulb", device_id=device.id)
    hass.states.async_set(light.entity_id, "off", {"friendly_name": "Ceiling bulb"})

    result = await start_subentry(hass, entry_with_room, SUBENTRY_LAMP)
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_LIGHT: light.entity_id}
    )
    assert result["step_id"] == "lamp"
    schema = {str(key): key for key in result["data_schema"].schema}
    assert schema[CONF_LUMENS].description == {"suggested_value": 806.0}
    assert schema[CONF_LAYER].default() == "ceiling"
    assert schema[CONF_ROOM].default() == room_id(entry_with_room)

    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"],
        lamp_input(room_id(entry_with_room), **{CONF_LAYER: "ceiling", CONF_LUMENS: 806}),
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    lamp = next(s for s in entry_with_room.subentries.values() if s.subentry_type == SUBENTRY_LAMP)
    assert lamp.title == "Ceiling bulb"
    assert lamp.unique_id == light.entity_id
    assert lamp.data[CONF_LUMENS] == 806


async def test_lamp_lumens_from_watts(hass: HomeAssistant, entry_with_room):
    hass.states.async_set("light.strip", "off", {"friendly_name": "Strip"})
    result = await start_subentry(hass, entry_with_room, SUBENTRY_LAMP)
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_LIGHT: "light.strip"}
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"],
        lamp_input(room_id(entry_with_room), **{CONF_WATTS: 10, CONF_LAMP_KIND: "led_strip"}),
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    lamp = next(s for s in entry_with_room.subentries.values() if s.subentry_type == SUBENTRY_LAMP)
    assert lamp.data[CONF_LUMENS] == 750


async def test_lamp_requires_lumens_or_watts(hass: HomeAssistant, entry_with_room):
    hass.states.async_set("light.lamp", "off")
    result = await start_subentry(hass, entry_with_room, SUBENTRY_LAMP)
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_LIGHT: "light.lamp"}
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], lamp_input(room_id(entry_with_room))
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "lumens_or_watts"}


async def add_lamp(hass, entry, entity_id, lumens=500):
    result = await start_subentry(hass, entry, SUBENTRY_LAMP)
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_LIGHT: entity_id}
    )
    return await hass.config_entries.subentries.async_configure(
        result["flow_id"], lamp_input(room_id(entry), **{CONF_LUMENS: lumens})
    )


async def test_group_and_member_never_both(hass: HomeAssistant, entry_with_room):
    hass.states.async_set("light.table_1", "off")
    hass.states.async_set("light.table_2", "off")
    hass.states.async_set("light.table", "off", {"entity_id": ["light.table_1", "light.table_2"]})
    created = await add_lamp(hass, entry_with_room, "light.table_1")
    assert created["type"] is FlowResultType.CREATE_ENTRY

    result = await start_subentry(hass, entry_with_room, SUBENTRY_LAMP)
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_LIGHT: "light.table"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "group_conflict"}
    assert result["description_placeholders"]["other"] == "light.table_1"


async def test_member_of_configured_group_refused(hass: HomeAssistant, entry_with_room):
    hass.states.async_set("light.table_1", "off")
    hass.states.async_set("light.table", "off", {"entity_id": ["light.table_1"]})
    await add_lamp(hass, entry_with_room, "light.table")
    result = await start_subentry(hass, entry_with_room, SUBENTRY_LAMP)
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_LIGHT: "light.table_1"}
    )
    assert result["errors"] == {"base": "group_conflict"}


async def test_lamp_only_once(hass: HomeAssistant, entry_with_room):
    hass.states.async_set("light.lamp", "off")
    await add_lamp(hass, entry_with_room, "light.lamp")
    result = await start_subentry(hass, entry_with_room, SUBENTRY_LAMP)
    # Configured lights are excluded from the picker.
    with pytest.raises(InvalidData):
        await hass.config_entries.subentries.async_configure(
            result["flow_id"], {CONF_LIGHT: "light.lamp"}
        )


async def test_lamp_reconfigure(hass: HomeAssistant, entry_with_room):
    hass.states.async_set("light.lamp", "off")
    await add_lamp(hass, entry_with_room, "light.lamp")
    sid = next(
        s for s, sub in entry_with_room.subentries.items() if sub.subentry_type == SUBENTRY_LAMP
    )
    result = await start_subentry(hass, entry_with_room, SUBENTRY_LAMP, "reconfigure", sid)
    assert result["step_id"] == "reconfigure"
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"],
        lamp_input(room_id(entry_with_room), **{CONF_LUMENS: 1055, CONF_PRIMARY: True}),
    )
    assert result["type"] is FlowResultType.ABORT
    data = entry_with_room.subentries[sid].data
    assert data[CONF_LUMENS] == 1055
    assert data[CONF_PRIMARY] is True
    assert data[CONF_LIGHT] == "light.lamp"


async def test_setup_and_unload(hass: HomeAssistant, entry):
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is config_entries.ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(entry.entry_id)
