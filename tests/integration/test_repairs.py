"""Repairs: Adaptive Lighting conflicts, new entities, settings the automations need."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.circadian_layers.const import DOMAIN
from custom_components.circadian_layers.repairs import async_check_issues
from tests.integration.common import CEILING, LUX, ROOM_ID, set_state


def our_issues(hass: HomeAssistant) -> dict[str, ir.IssueEntry]:
    return {
        issue_id: issue
        for (domain, issue_id), issue in ir.async_get(hass).issues.items()
        if domain == DOMAIN
    }


async def test_adaptive_lighting_conflict(hass: HomeAssistant, setup: MockConfigEntry):
    al = MockConfigEntry(
        domain="adaptive_lighting", title="Living", options={"lights": [CEILING, "light.x"]}
    )
    al.add_to_hass(hass)
    async_check_issues(hass, setup.runtime_data)
    issue = our_issues(hass)[f"adaptive_lighting_conflict_{CEILING}"]
    assert issue.translation_placeholders["adaptive_lighting"] == "Living"

    hass.config_entries.async_update_entry(al, options={"lights": ["light.x"]})
    async_check_issues(hass, setup.runtime_data)
    assert not [i for i in our_issues(hass) if i.startswith("adaptive_lighting")]


async def test_new_entities_in_the_area(
    hass: HomeAssistant, setup: MockConfigEntry, living_area: ar.AreaEntry
):
    entities = er.async_get(hass)
    lamp = entities.async_get_or_create("light", "test", "new_lamp")
    entities.async_update_entity(lamp.entity_id, area_id=living_area.id)
    async_check_issues(hass, setup.runtime_data)
    issues = [i for i in our_issues(hass).values() if i.translation_key == "new_entities"]
    assert len(issues) == 1
    assert lamp.entity_id in issues[0].translation_placeholders["entities"]
    assert issues[0].translation_placeholders["room"] == "Living room"

    entities.async_update_entity(lamp.entity_id, area_id=None)
    async_check_issues(hass, setup.runtime_data)
    assert not [i for i in our_issues(hass).values() if i.translation_key == "new_entities"]


async def test_no_issue_for_a_complete_room(hass: HomeAssistant, setup: MockConfigEntry):
    assert our_issues(hass) == {}


async def test_conflict_clears_as_soon_as_adaptive_lighting_changes(
    hass: HomeAssistant, setup: MockConfigEntry
):
    """No need to wait for the periodic check once the lamp leaves Adaptive Lighting."""
    al = MockConfigEntry(domain="adaptive_lighting", title="Living", options={"lights": []})
    al.add_to_hass(hass)

    hass.config_entries.async_update_entry(al, options={"lights": [CEILING]})
    await hass.async_block_till_done()
    assert f"adaptive_lighting_conflict_{CEILING}" in our_issues(hass)

    hass.config_entries.async_update_entry(al, options={"lights": []})
    await hass.async_block_till_done()
    assert not [i for i in our_issues(hass) if i.startswith("adaptive_lighting")]


async def test_hidden_entities_are_not_suggested(
    hass: HomeAssistant, setup: MockConfigEntry, living_area: ar.AreaEntry
):
    """A status LED the user hid is not a lamp to add."""
    entities = er.async_get(hass)
    led = entities.async_get_or_create("light", "test", "status_led")
    entities.async_update_entity(
        led.entity_id, area_id=living_area.id, hidden_by=er.RegistryEntryHider.USER
    )
    async_check_issues(hass, setup.runtime_data)
    assert not [i for i in our_issues(hass).values() if i.translation_key == "new_entities"]


async def test_disabled_lamps_raise_nothing(
    hass: HomeAssistant, setup: MockConfigEntry, living_area: ar.AreaEntry
):
    """A light attached to the room but left off the automations is settled."""
    entities = er.async_get(hass)
    led = entities.async_get_or_create("light", "test", "rfid_led")
    entities.async_update_entity(led.entity_id, area_id=living_area.id)
    room = setup.subentries["room_living"]
    lamps = {**room.data["lamps"], led.entity_id: {"enabled": False}}
    hass.config_entries.async_update_subentry(setup, room, data={**room.data, "lamps": lamps})
    await hass.async_block_till_done()
    MockConfigEntry(
        domain="adaptive_lighting", title="Living", options={"lights": [led.entity_id]}
    ).add_to_hass(hass)
    async_check_issues(hass, setup.runtime_data)
    assert our_issues(hass) == {}


# --- settings the automations need ------------------------------------------------


def keys(hass: HomeAssistant) -> set[str]:
    return {issue.translation_key for issue in our_issues(hass).values()}


async def test_lamp_enabled_without_output(hass: HomeAssistant, setup: MockConfigEntry):
    room = setup.subentries[ROOM_ID]
    lamps = {**room.data["lamps"], "light.no_output": {"enabled": True}}
    hass.config_entries.async_update_subentry(setup, room, data={**room.data, "lamps": lamps})
    await hass.async_block_till_done()
    async_check_issues(hass, setup.runtime_data)
    assert "lamp_without_output_light.no_output" in our_issues(hass)


async def test_room_without_presence_sensor(hass: HomeAssistant, setup: MockConfigEntry):
    room = setup.subentries[ROOM_ID]
    hass.config_entries.async_update_subentry(
        setup, room, data={**room.data, "presence_sensors": []}
    )
    await hass.async_block_till_done()
    async_check_issues(hass, setup.runtime_data)
    assert "room_without_presence" in keys(hass)


async def test_room_without_active_lamp(hass: HomeAssistant, setup: MockConfigEntry):
    room = setup.subentries[ROOM_ID]
    lamps = {light: {**values, "enabled": False} for light, values in room.data["lamps"].items()}
    hass.config_entries.async_update_subentry(setup, room, data={**room.data, "lamps": lamps})
    await hass.async_block_till_done()
    async_check_issues(hass, setup.runtime_data)
    assert f"room_without_lamps_{ROOM_ID}" in our_issues(hass)


async def test_sensor_that_does_not_report_lux(hass: HomeAssistant, setup: MockConfigEntry):
    await set_state(hass, LUX, "66")  # no device class, no unit
    async_check_issues(hass, setup.runtime_data)
    assert f"sensor_not_lux_{LUX}" in our_issues(hass)

    # Calibrated: the reading is converted, nothing to say.
    room = setup.subentries[ROOM_ID]
    hass.config_entries.async_update_subentry(
        setup, room, data={**room.data, "lux_offset": 60, "lux_factor": 0.5}
    )
    await hass.async_block_till_done()
    async_check_issues(hass, setup.runtime_data)
    assert "sensor_not_lux" not in keys(hass)


async def test_sensor_that_never_reads_darkness(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
):
    await set_state(hass, LUX, "66", device_class="illuminance")
    async_check_issues(hass, setup.runtime_data)
    assert "sensor_never_dark" not in keys(hass)  # not a whole day yet

    freezer.tick(timedelta(hours=25))
    async_check_issues(hass, setup.runtime_data)
    issue = our_issues(hass)[f"sensor_never_dark_{LUX}"]
    assert issue.translation_placeholders["lowest"] == "20"  # read at start-up


async def test_sensor_that_reads_darkness_is_fine(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
):
    await set_state(hass, LUX, "1", device_class="illuminance")
    async_check_issues(hass, setup.runtime_data)
    await set_state(hass, LUX, "300", device_class="illuminance")
    freezer.tick(timedelta(hours=25))
    async_check_issues(hass, setup.runtime_data)
    assert our_issues(hass) == {}


async def test_unavailable_sensor_and_lamp(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
):
    await set_state(hass, LUX, STATE_UNAVAILABLE)
    await set_state(hass, CEILING, STATE_UNAVAILABLE)
    async_check_issues(hass, setup.runtime_data)
    assert our_issues(hass) == {}  # a short outage says nothing

    freezer.tick(timedelta(hours=2))
    async_check_issues(hass, setup.runtime_data)
    assert set(our_issues(hass)) == {f"sensor_unavailable_{LUX}"}

    freezer.tick(timedelta(hours=23))
    async_check_issues(hass, setup.runtime_data)
    assert f"lamp_unavailable_{CEILING}" in our_issues(hass)

    await set_state(hass, LUX, "1", device_class="illuminance")
    await set_state(hass, CEILING, "off")
    async_check_issues(hass, setup.runtime_data)
    assert our_issues(hass) == {}


async def test_missing_bedtime_entity(hass: HomeAssistant, setup: MockConfigEntry):
    # Past the time left to the entities after a start.
    setup.runtime_data.ready_since -= timedelta(minutes=5)
    setup.runtime_data.bedtime_entity = "input_datetime.gone"
    async_check_issues(hass, setup.runtime_data)
    assert "bedtime_entity_missing" in our_issues(hass)
