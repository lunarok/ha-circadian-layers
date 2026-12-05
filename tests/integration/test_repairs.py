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
