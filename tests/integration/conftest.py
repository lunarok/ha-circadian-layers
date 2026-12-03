"""Fixtures for tests that run inside Home Assistant."""

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.circadian_layers.const import (
    CONF_AREA,
    CONF_BEDTIME,
    CONF_PROFILE,
    CONF_USAGE,
    CONF_WAKE_TIME,
    DOMAIN,
    SUBENTRY_ROOM,
)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load the integration from custom_components."""
    return


@pytest.fixture
def living_area(hass: HomeAssistant) -> ar.AreaEntry:
    """A living room area."""
    return ar.async_get(hass).async_create("Living room")


@pytest.fixture
def entry(hass: HomeAssistant) -> MockConfigEntry:
    """The global entry without rooms."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Circadian Layers",
        options={CONF_BEDTIME: "22:30:00", CONF_WAKE_TIME: "07:00:00", CONF_PROFILE: "moderate"},
    )
    config_entry.add_to_hass(hass)
    return config_entry


@pytest.fixture
def entry_with_room(hass: HomeAssistant, living_area: ar.AreaEntry) -> MockConfigEntry:
    """The global entry with one room."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Circadian Layers",
        options={CONF_BEDTIME: "22:30:00", CONF_WAKE_TIME: "07:00:00", CONF_PROFILE: "moderate"},
        subentries_data=[
            {
                "data": {CONF_AREA: living_area.id, CONF_USAGE: "living"},
                "subentry_type": SUBENTRY_ROOM,
                "title": "Living room",
                "unique_id": living_area.id,
            }
        ],
    )
    config_entry.add_to_hass(hass)
    return config_entry
