"""Fixtures for tests that run inside Home Assistant."""

from datetime import timedelta

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.const import STATE_OFF
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components import circadian_layers
from custom_components.circadian_layers import controller, sensor
from custom_components.circadian_layers.const import (
    CONF_AREA,
    CONF_BEDTIME,
    CONF_ILLUMINANCE_SENSOR,
    CONF_LAYER,
    CONF_LIGHT,
    CONF_LUMENS,
    CONF_OFF_DELAY,
    CONF_PRESENCE_SENSORS,
    CONF_PROFILE,
    CONF_ROOM,
    CONF_SURFACE,
    CONF_USAGE,
    CONF_WAKE_TIME,
    DOMAIN,
    SUBENTRY_LAMP,
    SUBENTRY_ROOM,
)
from tests.integration.common import CEILING, FLOOR, LUX, MOTION, ROOM_ID


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load the integration from custom_components."""
    return


@pytest.fixture(autouse=True)
def reload_at_once(monkeypatch):
    """Reload straight after a change, so tests need not wait for the grouping delay."""
    monkeypatch.setattr(circadian_layers, "RELOAD_DELAY", 0)


@pytest.fixture(autouse=True)
def send_at_once(monkeypatch):
    """Send commands without spacing or room offset, unless a test sets them."""
    monkeypatch.setattr(controller, "DEFAULT_COMMAND_INTERVAL_MS", 0)
    monkeypatch.setattr(controller, "STAGGER_SPREAD", 0)


@pytest.fixture(autouse=True)
def write_attributes_at_once(monkeypatch):
    """Show attribute changes without waiting a minute, unless a test sets the interval."""
    monkeypatch.setattr(sensor, "PUBLISH_ATTRIBUTES_INTERVAL", timedelta(0))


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


@pytest.fixture
def light_calls(hass: HomeAssistant) -> dict[str, list]:
    """Record light commands instead of running them."""
    return {
        "turn_on": async_mock_service(hass, "light", "turn_on"),
        "turn_off": async_mock_service(hass, "light", "turn_off"),
        "toggle": async_mock_service(hass, "light", "toggle"),
    }


@pytest.fixture
async def setup(
    hass: HomeAssistant,
    living_area: ar.AreaEntry,
    freezer: FrozenDateTimeFactory,
    light_calls: dict[str, list],
) -> MockConfigEntry:
    """A living room with one motion sensor, one light sensor and two lamps, at noon."""
    await hass.config.async_set_time_zone("Europe/Paris")
    hass.config.latitude, hass.config.longitude = 48.85, 2.35
    freezer.move_to("2026-06-15 10:00:00+00:00")  # noon in Paris
    hass.states.async_set(MOTION, STATE_OFF, {"device_class": "motion", "friendly_name": "Motion"})
    hass.states.async_set(LUX, "20", {"device_class": "illuminance"})
    hass.states.async_set(
        CEILING,
        STATE_OFF,
        {
            "supported_color_modes": ["color_temp"],
            "min_color_temp_kelvin": 2200,
            "max_color_temp_kelvin": 6500,
            "supported_features": 32,
        },
    )
    hass.states.async_set(FLOOR, STATE_OFF, {"supported_color_modes": ["brightness"]})
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Circadian Layers",
        options={CONF_BEDTIME: "22:30:00", CONF_WAKE_TIME: "07:00:00", CONF_PROFILE: "moderate"},
        subentries_data=[
            ConfigSubentryData(
                data={
                    CONF_AREA: living_area.id,
                    CONF_USAGE: "living",
                    CONF_SURFACE: 10,
                    CONF_PRESENCE_SENSORS: [MOTION],
                    CONF_ILLUMINANCE_SENSOR: LUX,
                    CONF_OFF_DELAY: 5,
                },
                subentry_id=ROOM_ID,
                subentry_type=SUBENTRY_ROOM,
                title="Living room",
                unique_id=living_area.id,
            ),
            ConfigSubentryData(
                data={
                    CONF_LIGHT: CEILING,
                    CONF_ROOM: ROOM_ID,
                    CONF_LAYER: "ceiling",
                    CONF_LUMENS: 806,
                },
                subentry_type=SUBENTRY_LAMP,
                title="Ceiling",
                unique_id="light.ceiling",
            ),
            ConfigSubentryData(
                data={
                    CONF_LIGHT: FLOOR,
                    CONF_ROOM: ROOM_ID,
                    CONF_LAYER: "ambient",
                    CONF_LUMENS: 1055,
                },
                subentry_type=SUBENTRY_LAMP,
                title="Floor lamp",
                unique_id="light.floor",
            ),
        ],
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
