"""Several zones in one Home Assistant area: lamps, sensors, actions, events, repairs."""

import json
import shutil
import subprocess

import pytest
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_capture_events

from custom_components.circadian_layers.const import (
    CONF_AREA,
    CONF_ENABLED,
    CONF_ILLUMINANCE_SENSOR,
    CONF_LAMPS,
    CONF_LAYER,
    CONF_LUMENS,
    CONF_MOVE_LIGHTS,
    CONF_PERIOD_SETTINGS,
    CONF_PRESENCE_SENSORS,
    CONF_USAGE,
    CONF_ZONE,
    CONF_ZONE_LIGHTS,
    CONF_ZONE_MOVED,
    DOMAIN,
    EVENT_MANUAL_CONTROL,
    SUBENTRY_ROOM,
)
from custom_components.circadian_layers.repairs import async_check_issues, new_entities
from tests.integration.test_config_flow import ROOM_INPUT, start_subentry
from tests.integration.test_flow_labels import EN, check_form, check_menu
from tests.test_card import CARD

LAMP = {CONF_ENABLED: True, CONF_LAYER: "ambient", CONF_LUMENS: 800}
MAIN, DINING, READING = "room_main", "room_dining", "room_reading"


def add(hass: HomeAssistant, domain: str, name: str, area_id: str, **kwargs) -> str:
    entities = er.async_get(hass)
    entity = entities.async_get_or_create(domain, "test", name, suggested_object_id=name, **kwargs)
    entities.async_update_entity(entity.entity_id, area_id=area_id, name=name)
    return entity.entity_id


@pytest.fixture
def home(hass: HomeAssistant, living_area: ar.AreaEntry, light_calls) -> ar.AreaEntry:
    """Four lamps and a motion sensor per corner, in one area."""
    for name in ("sofa", "table", "sideboard", "book"):
        light = add(hass, "light", name, living_area.id)
        hass.states.async_set(light, "off", {"supported_color_modes": ["brightness"]})
    for name in ("motion_sofa", "motion_table", "motion_book"):
        sensor = add(hass, "binary_sensor", name, living_area.id, original_device_class="motion")
        hass.states.async_set(sensor, "off", {"device_class": "motion"})
    return living_area


def room(area, subentry_id, zone, lamps, sensor) -> ConfigSubentryData:
    data = {
        CONF_AREA: area.id,
        CONF_USAGE: "living",
        CONF_PRESENCE_SENSORS: [sensor],
        CONF_LAMPS: {light: dict(LAMP) for light in lamps},
    }
    if zone:
        data[CONF_ZONE] = zone
    slug = zone.lower().replace(" ", "_") if zone else None
    return ConfigSubentryData(
        data=data,
        subentry_id=subentry_id,
        subentry_type=SUBENTRY_ROOM,
        title=f"Living room · {zone}" if zone else "Living room",
        unique_id=f"{area.id}:{slug}" if zone else area.id,
    )


@pytest.fixture
async def zones(hass: HomeAssistant, home) -> MockConfigEntry:
    """A main zone and two zones, set up."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Circadian Layers",
        minor_version=3,
        subentries_data=[
            room(home, MAIN, None, ["light.sofa"], "binary_sensor.motion_sofa"),
            room(
                home,
                DINING,
                "Dining corner",
                ["light.table", "light.sideboard"],
                "binary_sensor.motion_table",
            ),
            room(home, READING, "Reading corner", ["light.book"], "binary_sensor.motion_book"),
        ],
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def lamps(entry, room_id) -> set[str]:
    return set(entry.subentries[room_id].data[CONF_LAMPS])


async def configure(hass, result, data):
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], data)
    await hass.async_block_till_done()
    return result


async def open_zone_lights(hass, entry, room_id):
    result = await start_subentry(hass, entry, SUBENTRY_ROOM, "reconfigure", room_id)
    check_menu(result, EN["config_subentries"]["room"])
    result = await configure(hass, result, {"next_step_id": "zone_lights"})
    check_form(result, EN["config_subentries"]["room"])
    return result


# --- forms ------------------------------------------------------------------------


async def test_area_alone_is_unchanged(hass: HomeAssistant, entry, home):
    result = await start_subentry(hass, entry, SUBENTRY_ROOM)
    result = await configure(hass, result, {CONF_AREA: home.id})
    assert result["step_id"] == "room"
    result = await configure(hass, result, ROOM_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    subentry = next(iter(entry.subentries.values()))
    assert (subentry.title, subentry.unique_id) == ("Living room", home.id)
    assert CONF_ZONE not in subentry.data
    assert len(subentry.data[CONF_LAMPS]) == 4


async def test_add_zone_to_a_room(hass: HomeAssistant, home):
    """The zone takes its lamps, with their settings, from the main zone."""
    section = EN["config_subentries"]["room"]
    entry = MockConfigEntry(
        domain=DOMAIN,
        minor_version=3,
        subentries_data=[
            room(
                home,
                MAIN,
                None,
                ["light.sofa", "light.table"],
                "binary_sensor.motion_sofa",
            )
        ],
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    result = await start_subentry(hass, entry, SUBENTRY_ROOM)
    result = await configure(hass, result, {CONF_AREA: home.id})
    check_form(result, section)
    assert result["step_id"] == "zone_lights"

    result = await configure(hass, result, {CONF_ZONE_LIGHTS: ["light.table"]})
    check_form(result, section)
    assert result["errors"] == {CONF_ZONE: "zone_no_name"}
    result = await configure(hass, result, {CONF_ZONE: "Dining", CONF_ZONE_LIGHTS: []})
    check_form(result, section)
    assert result["errors"] == {CONF_ZONE_LIGHTS: "zone_no_lights"}
    result = await configure(
        hass, result, {CONF_ZONE: "Dining", CONF_ZONE_LIGHTS: ["light.table", "light.book"]}
    )
    assert result["step_id"] == "room"
    defaults = {str(key): key for key in result["data_schema"].schema}
    assert defaults[CONF_PRESENCE_SENSORS].default() == [
        "binary_sensor.motion_book",
        "binary_sensor.motion_table",
    ]
    assert lamps(entry, MAIN) == {"light.sofa", "light.table"}  # nothing moves until saved
    result = await configure(hass, result, ROOM_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY

    zone = next(s for s in entry.subentries.values() if s.data.get(CONF_ZONE))
    assert (zone.title, zone.unique_id) == ("Living room · Dining", f"{home.id}:dining")
    assert zone.data[CONF_LAMPS]["light.table"] == LAMP
    assert zone.data[CONF_LAMPS]["light.book"][CONF_ENABLED] is True
    assert lamps(entry, MAIN) == {"light.sofa"}


async def test_name_taken(hass: HomeAssistant, zones, home):
    for name in ("dining CORNER ", "main"):
        result = await start_subentry(hass, zones, SUBENTRY_ROOM)
        result = await configure(hass, result, {CONF_AREA: home.id, CONF_ZONE: name})
        assert result["step_id"] == "user"
        check_form(result, EN["config_subentries"]["room"])
        assert result["errors"] == {CONF_ZONE: "zone_name_taken"}


async def test_lamp_of_another_zone_needs_a_yes(hass: HomeAssistant, zones):
    result = await open_zone_lights(hass, zones, READING)
    pick = {CONF_ZONE: "Reading corner", CONF_ZONE_LIGHTS: ["light.book", "light.sideboard"]}
    result = await configure(hass, result, pick)
    check_form(result, EN["config_subentries"]["room"])
    assert result["errors"] == {"base": "light_in_other_zone"}
    assert result["description_placeholders"]["zone"] == "Dining corner"
    assert lamps(zones, DINING) == {"light.table", "light.sideboard"}
    result = await configure(hass, result, {**pick, CONF_MOVE_LIGHTS: True})
    assert result["reason"] == "reconfigure_successful"
    assert lamps(zones, DINING) == {"light.table"}
    assert lamps(zones, READING) == {"light.book", "light.sideboard"}
    assert zones.runtime_data.room_of_lamp["light.sideboard"] == READING


async def test_rename_and_give_up_a_lamp(hass: HomeAssistant, zones, home):
    """The lamp goes back to the main zone; the ids stay; the first name is free again."""
    before = er.async_get(hass).async_get_entity_id("switch", DOMAIN, f"{DINING}_automation")
    result = await open_zone_lights(hass, zones, DINING)
    await configure(hass, result, {CONF_ZONE: "Meals", CONF_ZONE_LIGHTS: ["light.table"]})
    zone = zones.subentries[DINING]
    assert (zone.title, zone.unique_id) == ("Living room · Meals", f"{home.id}:dining_corner")
    assert zones.subentries[MAIN].data[CONF_LAMPS]["light.sideboard"] == LAMP
    assert (
        er.async_get(hass).async_get_entity_id("switch", DOMAIN, f"{DINING}_automation") == before
    )

    result = await start_subentry(hass, zones, SUBENTRY_ROOM)
    result = await configure(hass, result, {CONF_AREA: home.id, CONF_ZONE: "Dining corner"})
    result = await configure(
        hass, result, {CONF_ZONE: "Dining corner", CONF_ZONE_LIGHTS: ["light.sideboard"]}
    )
    result = await configure(hass, result, ROOM_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert f"{home.id}:dining_corner_2" in {s.unique_id for s in zones.subentries.values()}


async def test_group_and_member_refused(hass: HomeAssistant, zones):
    hass.states.async_set("light.book", "off", {"entity_id": ["light.sofa", "light.x"]})
    result = await open_zone_lights(hass, zones, DINING)
    result = await configure(
        hass,
        result,
        {CONF_ZONE: "Dining corner", CONF_ZONE_LIGHTS: ["light.table", "light.sofa"]},
    )
    assert result["errors"] == {"base": "group_conflict"}


async def test_settings_keep_the_zone(hass: HomeAssistant, zones):
    zone = zones.subentries[DINING]
    line = {"select.mode": {"day": "a", "night": "b"}}
    hass.config_entries.async_update_subentry(
        zones, zone, data={**zone.data, CONF_PERIOD_SETTINGS: line}
    )
    await hass.async_block_till_done()
    result = await start_subentry(hass, zones, SUBENTRY_ROOM, "reconfigure", DINING)
    result = await configure(hass, result, {"next_step_id": "settings"})
    await configure(hass, result, ROOM_INPUT)
    data = zones.subentries[DINING].data
    assert data[CONF_ZONE] == "Dining corner"
    assert data[CONF_PERIOD_SETTINGS] == line
    assert set(data[CONF_LAMPS]) == {"light.table", "light.sideboard"}


async def test_lamp_settings_list_only_the_zone(hass: HomeAssistant, zones):
    result = await start_subentry(hass, zones, SUBENTRY_ROOM, "reconfigure", READING)
    result = await configure(hass, result, {"next_step_id": "lamps"})
    check_form(result, EN["config_subentries"]["room"])
    (selector,) = result["data_schema"].schema.values()
    assert [option["value"] for option in selector.config["options"]] == ["light.book"]
    result = await configure(hass, result, {"light": "light.book"})
    assert result["step_id"] == "lamp"


async def test_removed_zone_gives_its_lamps_back(hass: HomeAssistant, zones):
    hass.config_entries.async_remove_subentry(zones, DINING)
    await hass.async_block_till_done()
    assert lamps(zones, MAIN) == {"light.sofa", "light.table", "light.sideboard"}
    assert zones.subentries[MAIN].data[CONF_LAMPS]["light.table"] == LAMP
    assert zones.runtime_data.room_of_lamp["light.table"] == MAIN


# --- devices and control ------------------------------------------------------------


async def test_devices_and_entity_ids(hass: HomeAssistant, zones, home):
    device = next(
        device
        for device in dr.async_entries_for_config_entry(dr.async_get(hass), zones.entry_id)
        if (DOMAIN, DINING) in device.identifiers
    )
    assert (device.name, device.area_id) == ("Dining corner", home.id)
    assert hass.states.get("switch.living_room_dining_corner_automation") is not None
    assert hass.states.get("switch.living_room_circadian_layers_automation") is not None


async def test_presence_lights_one_zone(hass: HomeAssistant, zones, light_calls):
    hass.states.async_set("binary_sensor.motion_table", "on", {"device_class": "motion"})
    await hass.async_block_till_done()
    data = zones.runtime_data.data.rooms
    assert [room_id for room_id, state in data.items() if state.presence] == [DINING]
    asked = {
        light
        for call in light_calls["turn_on"]
        for light in (
            [call.data["entity_id"]]
            if isinstance(call.data["entity_id"], str)
            else call.data["entity_id"]
        )
    }
    assert asked
    assert asked <= {"light.table", "light.sideboard"}


async def test_neighbour_lamps_are_not_daylight(hass: HomeAssistant, zones):
    hass.states.async_set("sensor.lux", "5", {"device_class": "illuminance"})
    zone = zones.subentries[READING]
    hass.config_entries.async_update_subentry(
        zones, zone, data={**zone.data, CONF_ILLUMINANCE_SENSOR: "sensor.lux"}
    )
    await hass.async_block_till_done()
    hass.states.async_set("light.table", "on", {"supported_color_modes": ["brightness"]})
    hass.states.async_set("sensor.lux", "90", {"device_class": "illuminance"})
    await hass.async_block_till_done()
    reading = zones.runtime_data.data.rooms[READING].reading
    assert (reading.lux, reading.held) == (5, True)


# --- actions and events ---------------------------------------------------------------


def scenes(entry) -> dict[str, str]:
    return {room_id: c.scene.value for room_id, c in entry.runtime_data.controls.items()}


@pytest.mark.parametrize(
    ("target", "changed"),
    [
        ({}, {MAIN, DINING, READING}),
        ({CONF_ZONE: "dining corner"}, {DINING}),
        ({CONF_ZONE: ["Dining corner", "main"]}, {DINING, MAIN}),
    ],
)
async def test_set_scene(hass: HomeAssistant, zones, home, target, changed):
    await hass.services.async_call(
        DOMAIN, "set_scene", {"area": home.id, "scene": "cinema", **target}, blocking=True
    )
    assert {room_id for room_id, scene in scenes(zones).items() if scene == "cinema"} == changed


async def test_unknown_zone_is_an_error(hass: HomeAssistant, zones, home):
    for service, data in (
        ("set_scene", {"area": home.id, "scene": "cinema"}),
        ("reset_manual", {}),
        ("recalibrate", {"area": home.id}),
    ):
        with pytest.raises(ServiceValidationError) as error:
            await hass.services.async_call(
                DOMAIN, service, {**data, CONF_ZONE: ["main", "Dinning"]}, blocking=True
            )
        assert error.value.translation_key == "no_zone"
        assert error.value.translation_placeholders == {"zone": "Dinning"}


async def test_reset_manual_and_event(hass: HomeAssistant, zones, home):
    events = async_capture_events(hass, EVENT_MANUAL_CONTROL)
    coordinator = zones.runtime_data
    coordinator.set_manual("light.table")
    coordinator.set_manual("light.sofa")
    await hass.async_block_till_done()
    assert [event.data["zone"] for event in events] == ["Dining corner", None]
    assert {event.data["area_id"] for event in events} == {home.id}
    await hass.services.async_call(
        DOMAIN, "reset_manual", {CONF_ZONE: "Dining corner"}, blocking=True
    )
    assert set(coordinator.manual) == {"light.sofa"}


# --- repairs --------------------------------------------------------------------------


def issues(hass) -> set[str]:
    return {issue_id for domain, issue_id in ir.async_get(hass).issues if domain == DOMAIN}


async def test_new_lamp_goes_to_the_main_zone(hass: HomeAssistant, zones, home):
    add(hass, "light", "new", home.id)
    assert new_entities(hass, zones.runtime_data) == {MAIN: ["light.new"]}


async def test_moved_lamp_leaves_its_zone(hass: HomeAssistant, zones, home):
    kitchen = ar.async_get(hass).async_create("Kitchen")
    er.async_get(hass).async_update_entity("light.table", area_id=kitchen.id)
    async_check_issues(hass, zones.runtime_data)
    await hass.async_block_till_done()
    issue = f"zone_light_moved_{DINING}_light.table"
    assert issue in issues(hass)
    assert lamps(zones, DINING) == {"light.sideboard"}
    assert "light.table" not in zones.runtime_data.room_of_lamp
    async_check_issues(hass, zones.runtime_data)
    assert issue in issues(hass)  # still there at the next check

    result = await open_zone_lights(hass, zones, DINING)
    await configure(
        hass, result, {CONF_ZONE: "Dining corner", CONF_ZONE_LIGHTS: ["light.sideboard"]}
    )
    assert CONF_ZONE_MOVED not in zones.subentries[DINING].data
    async_check_issues(hass, zones.runtime_data)
    assert issue not in issues(hass)


async def test_deleted_area_keeps_the_lamps(hass: HomeAssistant, zones, home):
    ar.async_get(hass).async_delete(home.id)
    await hass.async_block_till_done()
    async_check_issues(hass, zones.runtime_data)
    await hass.async_block_till_done()
    assert lamps(zones, DINING) == {"light.table", "light.sideboard"}


async def test_missing_lamp(hass: HomeAssistant, zones):
    er.async_get(hass).async_update_entity("light.table", disabled_by=er.RegistryEntryDisabler.USER)
    async_check_issues(hass, zones.runtime_data)
    assert "zone_light_missing_light.table" in issues(hass)
    assert "light.table" in lamps(zones, DINING)
    er.async_get(hass).async_update_entity("light.table", disabled_by=None)
    async_check_issues(hass, zones.runtime_data)
    assert "zone_light_missing_light.table" not in issues(hass)


async def test_no_lamp_without_effect_after_a_move(hass: HomeAssistant, zones):
    """What the old zone suspected or learned about a lamp does not outlive the move."""
    coordinator = zones.runtime_data
    stored = {
        "daylight_samples": {
            DINING: [
                {"lumens": {"light.sideboard": 800}, "lux": 40, "at": 1},
                {"lumens": {"light.table": 800}, "lux": 30, "at": 2},
            ]
        },
        "anomalies": {DINING: {"suspect_lamps": ["light.sideboard"]}},
    }
    await coordinator._store.async_save(stored)
    coordinator.room_of_lamp.pop("light.sideboard")
    config = coordinator.rooms[DINING]
    kept = tuple(lamp for lamp in config.room.lamps if lamp.lamp_id != "light.sideboard")
    object.__setattr__(config.room, "lamps", kept)
    coordinator.anomalies.clear()
    await coordinator.async_load()
    assert [s.lumens for s in coordinator.daylight_samples[DINING]] == [{"light.table": 800}]
    assert DINING not in coordinator.anomalies


# --- card -----------------------------------------------------------------------------


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_card_names_and_picks_zones():
    source = CARD.read_text(encoding="utf-8")
    start, end = source.index("function discover("), source.index("class CircadianLayersCard")
    script = f"""
const DOMAIN = "circadian_layers", DEVICE_NAME = "Circadian Layers";
{source[start:end]}
const entity = (id, device_id) =>
  ({{ entity_id: id, platform: DOMAIN, device_id, translation_key: "automation" }});
const hass = {{
  entities: {{ a: entity("switch.a", "m"), b: entity("switch.b", "d") }},
  devices: {{
    m: {{ name: "Circadian Layers", area_id: "living" }},
    d: {{ name: "Dining corner", area_id: "living" }},
  }},
  areas: {{ living: {{ name: "Living room" }} }},
}};
const {{ rooms }} = discover(hass);
const names = (wanted) => selectRooms(rooms, wanted).map((r) => r.name);
console.log(JSON.stringify([
  names(), names(["living"]), names(["living room"]), names(["Living room · Dining corner"]),
]));
"""
    out = subprocess.run(["node", "-e", script], check=True, capture_output=True, text=True).stdout
    both = ["Living room", "Living room · Dining corner"]
    assert json.loads(out) == [both, both, both[:1], both[1:]]
