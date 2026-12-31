from homeassistant import config_entries
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.circadian_layers.config_flow import CONF_OTHER_LIGHT
from custom_components.circadian_layers.const import (
    CONF_AREA,
    CONF_BEDTIME,
    CONF_ENABLED,
    CONF_GAMMA,
    CONF_HIGHER_NEEDS,
    CONF_ILLUMINANCE_SENSOR,
    CONF_LAMP_KIND,
    CONF_LAMPS,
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
    "day_level": 120,
    "evening_level": 80,
    "evening_kelvin_shift": -200,
    "morning_level": 90,
    CONF_OFF_DELAY: 3,
    "manual_scope": "changed",
}
ROOM_INPUT = {
    CONF_USAGE: "living",
    CONF_SURFACE: 25,
    CONF_OFF_DELAY: 5,
    CONF_PRESENCE_SENSORS: [],
    CONF_HIGHER_NEEDS: False,
    CONF_NIGHT_WITHOUT_NIGHT_LAMP: "dim_ambient",
}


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
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "settings"}
    )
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


async def test_one_main_zone_per_area(hass: HomeAssistant, entry, living_area):
    """Two forms open at once cannot both create the area's main zone."""
    flows = [await start_subentry(hass, entry, SUBENTRY_ROOM) for _ in range(2)]
    for flow in flows:
        result = await hass.config_entries.subentries.async_configure(
            flow["flow_id"], {CONF_AREA: living_area.id}
        )
        assert result["step_id"] == "room"
    for flow in flows:
        result = await hass.config_entries.subentries.async_configure(flow["flow_id"], ROOM_INPUT)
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


def lamp_input(**overrides):
    values = {
        CONF_ENABLED: True,
        CONF_LAYER: "ambient",
        CONF_LAMP_KIND: "led_bulb",
        CONF_PRIMARY: False,
        CONF_MIN_LEVEL: 2,
        CONF_GAMMA: 1.0,
    }
    values.update(overrides)
    return values


def room_lamps(entry) -> dict:
    return dict(entry.subentries[room_id(entry)].data.get(CONF_LAMPS) or {})


async def open_lamp(hass, entry, entity_id, *, other=False):
    """Open the form of one lamp from Change the room > Lamps."""
    result = await start_subentry(hass, entry, SUBENTRY_ROOM, "reconfigure", room_id(entry))
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"next_step_id": "lamps"}
    )
    assert result["step_id"] == "lamps"
    key = CONF_OTHER_LIGHT if other else CONF_LIGHT
    return await hass.config_entries.subentries.async_configure(result["flow_id"], {key: entity_id})


async def add_lamp(hass, entry, entity_id, lumens=500):
    result = await open_lamp(hass, entry, entity_id, other=True)
    return await hass.config_entries.subentries.async_configure(
        result["flow_id"], lamp_input(**{CONF_LUMENS: lumens})
    )


def _area_light(hass, living_area, unique_id, name, model, *, hidden=False):
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=hass.config_entries.async_entries(DOMAIN)[0].entry_id,
        identifiers={("test", unique_id)},
        name=name,
        model=model,
    )
    dr.async_get(hass).async_update_device(device.id, area_id=living_area.id)
    light = er.async_get(hass).async_get_or_create("light", "test", unique_id, device_id=device.id)
    if hidden:
        er.async_get(hass).async_update_entity(
            light.entity_id, hidden_by=er.RegistryEntryHider.USER
        )
    hass.states.async_set(light.entity_id, "off", {"friendly_name": name})
    return light.entity_id


async def test_room_attaches_the_area_lights(hass: HomeAssistant, entry, living_area):
    bulb = _area_light(hass, living_area, "bulb", "Ceiling bulb", "Hue White E27 806 lumen")
    unknown = _area_light(hass, living_area, "spot", "Wardrobe", "TRADFRI driver")
    led = _area_light(hass, living_area, "led", "Tag reader LED", "tag 100 lumen", hidden=True)
    result = await start_subentry(hass, entry, SUBENTRY_ROOM)
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_AREA: living_area.id}
    )
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], ROOM_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    lamps = room_lamps(entry)
    assert lamps[bulb][CONF_ENABLED] is True
    assert lamps[bulb][CONF_LUMENS] == 806
    assert lamps[bulb][CONF_LAYER] == "ceiling"
    assert lamps[unknown][CONF_ENABLED] is False  # lumens unknown
    assert lamps[led][CONF_ENABLED] is False  # hidden


async def test_lamp_form_is_prefilled_from_the_device(
    hass: HomeAssistant, entry_with_room, living_area
):
    bulb = _area_light(hass, living_area, "bulb", "Ceiling bulb", "Hue White E27 806 lumen")
    result = await open_lamp(hass, entry_with_room, bulb)
    assert result["step_id"] == "lamp"
    schema = {str(key): key for key in result["data_schema"].schema}
    assert schema[CONF_LUMENS].description == {"suggested_value": 806.0}
    assert schema[CONF_LAYER].default() == "ceiling"
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], lamp_input(**{CONF_LAYER: "ceiling", CONF_LUMENS: 806})
    )
    assert result["type"] is FlowResultType.ABORT
    assert room_lamps(entry_with_room)[bulb][CONF_LUMENS] == 806


async def test_lamp_lumens_from_watts(hass: HomeAssistant, entry_with_room):
    hass.states.async_set("light.strip", "off", {"friendly_name": "Strip"})
    result = await open_lamp(hass, entry_with_room, "light.strip", other=True)
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], lamp_input(**{CONF_WATTS: 10, CONF_LAMP_KIND: "led_strip"})
    )
    assert result["type"] is FlowResultType.ABORT
    assert room_lamps(entry_with_room)["light.strip"][CONF_LUMENS] == 750


async def test_lamp_requires_lumens_or_watts_only_when_enabled(
    hass: HomeAssistant, entry_with_room
):
    hass.states.async_set("light.lamp", "off")
    result = await open_lamp(hass, entry_with_room, "light.lamp", other=True)
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], lamp_input())
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "lumens_or_watts"}
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], lamp_input(**{CONF_ENABLED: False})
    )
    assert result["type"] is FlowResultType.ABORT
    assert room_lamps(entry_with_room)["light.lamp"][CONF_ENABLED] is False


async def test_group_and_member_never_both(hass: HomeAssistant, entry_with_room):
    hass.states.async_set("light.table_1", "off")
    hass.states.async_set("light.table_2", "off")
    hass.states.async_set("light.table", "off", {"entity_id": ["light.table_1", "light.table_2"]})
    assert (await add_lamp(hass, entry_with_room, "light.table_1"))["type"] is FlowResultType.ABORT
    result = await add_lamp(hass, entry_with_room, "light.table")
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "group_conflict"}
    assert result["description_placeholders"]["other"] == "light.table_1"


async def test_member_of_configured_group_refused(hass: HomeAssistant, entry_with_room):
    hass.states.async_set("light.table_1", "off")
    hass.states.async_set("light.table", "off", {"entity_id": ["light.table_1"]})
    await add_lamp(hass, entry_with_room, "light.table")
    result = await add_lamp(hass, entry_with_room, "light.table_1")
    assert result["errors"] == {"base": "group_conflict"}


async def test_lamp_reconfigure(hass: HomeAssistant, entry_with_room):
    hass.states.async_set("light.lamp", "off")
    await add_lamp(hass, entry_with_room, "light.lamp")
    result = await open_lamp(hass, entry_with_room, "light.lamp")
    schema = {str(key): key for key in result["data_schema"].schema}
    assert schema[CONF_LUMENS].description == {"suggested_value": 500}
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], lamp_input(**{CONF_LUMENS: 1055, CONF_PRIMARY: True})
    )
    assert result["type"] is FlowResultType.ABORT
    data = room_lamps(entry_with_room)["light.lamp"]
    assert data[CONF_LUMENS] == 1055
    assert data[CONF_PRIMARY] is True


async def test_lamps_needs_a_choice(hass: HomeAssistant, entry_with_room):
    result = await start_subentry(
        hass, entry_with_room, SUBENTRY_ROOM, "reconfigure", room_id(entry_with_room)
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"next_step_id": "lamps"}
    )
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {})
    assert result["errors"] == {"base": "no_light"}


async def test_lamp_subentries_are_migrated(hass: HomeAssistant, living_area):
    """Before 0.8 every lamp was a subentry: it moves into its room, area lights join off."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Circadian Layers",
        options=SETTINGS,
        minor_version=1,
        subentries_data=[
            ConfigSubentryData(
                data={CONF_AREA: living_area.id, CONF_USAGE: "living"},
                subentry_id="room",
                subentry_type=SUBENTRY_ROOM,
                title="Living room",
                unique_id=living_area.id,
            ),
            ConfigSubentryData(
                data={CONF_LIGHT: "light.lamp", CONF_ROOM: "room", CONF_LUMENS: 400},
                subentry_type=SUBENTRY_LAMP,
                title="Lamp",
                unique_id="light.lamp",
            ),
        ],
    )
    entry.add_to_hass(hass)
    extra = _area_light(hass, living_area, "bulb", "Ceiling bulb", "Hue White E27 806 lumen")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.minor_version == 3
    assert [s.subentry_type for s in entry.subentries.values()] == [SUBENTRY_ROOM]
    lamps = entry.subentries["room"].data[CONF_LAMPS]
    assert lamps["light.lamp"] == {CONF_LUMENS: 400, CONF_ENABLED: True}
    assert lamps[extra][CONF_ENABLED] is False  # not chosen before: left off


async def test_setup_and_unload(hass: HomeAssistant, entry):
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is config_entries.ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_room_overrides_are_migrated(hass: HomeAssistant, living_area):
    """1.2 -> 1.3: a room evening multiplied the household one; delays were per room."""
    room = {CONF_AREA: living_area.id, CONF_USAGE: "living"}
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Circadian Layers",
        options={CONF_BEDTIME: "22:00:00", "day_level": 120, "evening_level": 80},
        minor_version=2,
        subentries_data=[
            ConfigSubentryData(
                data={**room, "evening_level": 50, CONF_OFF_DELAY: 5},
                subentry_id="a",
                subentry_type=SUBENTRY_ROOM,
                title="A",
                unique_id="a",
            ),
            ConfigSubentryData(
                data={**room, "evening_level": 100, CONF_OFF_DELAY: 2},
                subentry_id="b",
                subentry_type=SUBENTRY_ROOM,
                title="B",
                unique_id="b",
            ),
        ],
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.minor_version == 3
    assert entry.options["morning_level"] == 120  # the morning starts at the day level
    assert entry.options[CONF_OFF_DELAY] == 2
    assert entry.subentries["a"].data["evening_level"] == 40  # 80 % x 50 %
    assert entry.subentries["a"].data[CONF_OFF_DELAY] == 5
    assert "evening_level" not in entry.subentries["b"].data
    assert CONF_OFF_DELAY not in entry.subentries["b"].data
