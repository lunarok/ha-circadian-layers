"""Repairs: Adaptive Lighting conflicts and new entities in a room's area."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.circadian_layers.const import DOMAIN
from custom_components.circadian_layers.repairs import async_check_issues
from tests.integration.common import CEILING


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
