"""set_scene service and a bedtime that follows an entity."""

from datetime import time

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import area_registry as ar
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.circadian_layers.const import CONF_BEDTIME_ENTITY, DOMAIN
from custom_components.circadian_layers.coordinator import entity_time
from tests.integration.common import PHASE, SCENE

BEDTIME = "input_datetime.bedtime"


async def test_set_scene_changes_the_rooms_of_the_areas(
    hass: HomeAssistant, setup: MockConfigEntry, living_area: ar.AreaEntry
):
    await hass.services.async_call(
        DOMAIN, "set_scene", {"area": [living_area.id], "scene": "cinema"}, blocking=True
    )
    await hass.async_block_till_done()
    assert hass.states.get(SCENE).state == "cinema"
    await hass.services.async_call(
        DOMAIN, "set_scene", {"area": living_area.id, "scene": "normal"}, blocking=True
    )
    await hass.async_block_till_done()
    assert hass.states.get(SCENE).state == "normal"


async def test_set_scene_refuses_unknown_areas(hass: HomeAssistant, setup: MockConfigEntry):
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "set_scene", {"area": ["garage"], "scene": "cinema"}, blocking=True
        )


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("21:45:00", time(21, 45)),
        ("2026-12-07 22:10:00", time(22, 10)),
        ("2026-12-07T21:00:00+00:00", time(22, 0)),  # Paris
        ("2026-12-07", None),
        ("unknown", None),
        ("garbage", None),
    ],
)
async def test_entity_time(hass: HomeAssistant, value, expected):
    await hass.config.async_set_time_zone("Europe/Paris")
    assert entity_time(value) == expected


async def test_bedtime_follows_the_entity(hass: HomeAssistant, setup: MockConfigEntry):
    hass.states.async_set(BEDTIME, "23:15:00")
    hass.config_entries.async_update_entry(
        setup, options={**setup.options, CONF_BEDTIME_ENTITY: BEDTIME}
    )
    await hass.async_block_till_done()
    assert hass.states.get(PHASE).attributes["bedtime"] == "23:15:00"
    hass.states.async_set(BEDTIME, "21:00:00")
    await hass.async_block_till_done()
    assert hass.states.get(PHASE).attributes["bedtime"] == "21:00:00"
    # Unusable value: the fixed bedtime applies.
    hass.states.async_set(BEDTIME, "unavailable")
    await hass.async_block_till_done()
    assert hass.states.get(PHASE).attributes["bedtime"] == "22:30:00"
