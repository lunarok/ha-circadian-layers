"""Household fallback chain, room fallback sensor and sensors shared between rooms."""

from types import MappingProxyType

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigSubentry
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import area_registry as ar
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.circadian_layers.const import (
    CONF_AREA,
    CONF_FALLBACKS,
    CONF_ILLUMINANCE_FALLBACK,
    CONF_ILLUMINANCE_SENSOR,
    CONF_LAMPS,
    CONF_LAYER,
    CONF_LUMENS,
    CONF_USAGE,
    SUBENTRY_ROOM,
)
from tests.integration.common import DECISION, LUX, set_state
from tests.integration.test_controller import tick
from tests.integration.test_v1_finish import update_room

STATION = "sensor.station"
CLOUDS = "sensor.cloud_cover"
KITCHEN = "sensor.kitchen_lux"
KITCHEN_LAMP = "light.kitchen"


async def set_chain(hass: HomeAssistant, entry: MockConfigEntry, chain: list[dict]) -> None:
    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_FALLBACKS: chain})
    await hass.async_block_till_done()


def source(hass: HomeAssistant) -> dict:
    return hass.states.get(DECISION).attributes["measured_lux_source"]


async def test_chain_takes_over_when_the_room_sensor_fails(
    hass: HomeAssistant, setup: MockConfigEntry
):
    hass.states.async_set(STATION, "10000")
    await set_chain(hass, setup, [{"entity": STATION, "mode": "lux"}])
    assert source(hass)["entity"] == LUX
    assert hass.states.get(DECISION).attributes["fallback_since"] is None
    await set_state(hass, LUX, STATE_UNAVAILABLE)
    attrs = hass.states.get(DECISION).attributes
    assert attrs["measured_lux_source"] == {"entity": STATION, "rank": 2, "held": False}
    assert attrs["measured_lux_raw"] == 10000
    assert attrs["measured_lux"] == 200  # 2 % of the outdoor light
    assert attrs["fallback_since"] is not None
    await set_state(hass, LUX, "30", device_class="illuminance")
    assert source(hass)["entity"] == LUX
    assert hass.states.get(DECISION).attributes["fallback_since"] is None


async def test_frozen_sensor_counts_as_broken(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
):
    await set_chain(hass, setup, [{"entity": "sun.sun", "mode": "sun_only"}])
    await tick(hass, freezer, 31)
    assert source(hass)["entity"] == "sun.sun"


async def test_cloud_cover_and_room_without_sensor(hass: HomeAssistant, setup: MockConfigEntry):
    hass.states.async_set(CLOUDS, "100", {"unit_of_measurement": "%"})
    await set_chain(hass, setup, [{"entity": CLOUDS, "mode": "cloud_cover"}])
    await update_room(hass, setup, **{CONF_ILLUMINANCE_SENSOR: None})
    attrs = hass.states.get(DECISION).attributes
    assert attrs["measured_lux_source"]["rank"] == 2
    assert attrs["fallback_since"] is None  # the chain is the room's first source
    assert 0 < attrs["measured_lux"] < 1000


async def add_kitchen(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """A kitchen that owns the kitchen light sensor and one lamp."""
    area = ar.async_get(hass).async_create("Kitchen")
    hass.states.async_set(KITCHEN_LAMP, STATE_OFF, {"supported_color_modes": ["brightness"]})
    hass.config_entries.async_add_subentry(
        entry,
        ConfigSubentry(
            data=MappingProxyType(
                {
                    CONF_AREA: area.id,
                    CONF_USAGE: "kitchen",
                    CONF_ILLUMINANCE_SENSOR: KITCHEN,
                    CONF_LAMPS: {KITCHEN_LAMP: {CONF_LAYER: "ceiling", CONF_LUMENS: 800}},
                }
            ),
            subentry_type=SUBENTRY_ROOM,
            title="Kitchen",
            unique_id=area.id,
        ),
    )
    await hass.async_block_till_done()


async def test_borrowed_sensor_ignores_the_lamps_of_its_room(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
):
    hass.states.async_set(KITCHEN, "5")
    await add_kitchen(hass, setup)
    await update_room(
        hass, setup, **{CONF_ILLUMINANCE_SENSOR: None, CONF_ILLUMINANCE_FALLBACK: KITCHEN}
    )
    assert source(hass) == {"entity": KITCHEN, "rank": 1, "held": False}
    # The kitchen lamp comes on: the sensor jumps, the hallway keeps the dark reading.
    await set_state(hass, KITCHEN_LAMP, STATE_ON, supported_color_modes=["brightness"])
    await set_state(hass, KITCHEN, "400")
    attrs = hass.states.get(DECISION).attributes
    assert attrs["measured_lux_source"]["held"] is True
    assert attrs["measured_lux"] == 5
    # Held for the frozen delay at most, then the next source (none here).
    await tick(hass, freezer, 31)
    await set_state(hass, KITCHEN, "401")
    assert hass.states.get(DECISION).attributes["measured_lux_source"] is None
    # Lamp off: the sensor is read again.
    await set_state(hass, KITCHEN_LAMP, STATE_OFF, supported_color_modes=["brightness"])
    await set_state(hass, KITCHEN, "6")
    assert source(hass) == {"entity": KITCHEN, "rank": 1, "held": False}


async def test_fallback_flow_stores_conversions(hass: HomeAssistant, setup: MockConfigEntry):
    hass.states.async_set(CLOUDS, "50", {"unit_of_measurement": "%"})
    result = await hass.config_entries.options.async_init(setup.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "fallbacks"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_FALLBACKS: [CLOUDS, "sun.sun"], "fallback_stale_minutes": 30}
    )
    assert result["step_id"] == "fallback_sensor"
    schema = {str(key): key for key in result["data_schema"].schema}
    assert schema["mode"].default() == "cloud_cover"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"mode": "cloud_cover"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"mode": "sun_only"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    chain = setup.options[CONF_FALLBACKS]
    assert [item["entity"] for item in chain] == [CLOUDS, "sun.sun"]
    assert chain[0]["mode"] == "cloud_cover"
    assert setup.options["bedtime"] == "22:30:00"  # other settings kept


async def test_shared_main_sensor_keeps_its_calibration(
    hass: HomeAssistant, setup: MockConfigEntry
):
    # The kitchen calibrated its sensor; the hallway uses it as its own main sensor.
    hass.states.async_set(KITCHEN, "180")
    await add_kitchen(hass, setup)
    kitchen = next(s for s in setup.subentries.values() if s.title == "Kitchen")
    hass.config_entries.async_update_subentry(
        setup, kitchen, data={**kitchen.data, "lux_offset": 80, "lux_factor": 0.5}
    )
    await hass.async_block_till_done()
    await update_room(hass, setup, **{CONF_ILLUMINANCE_SENSOR: KITCHEN})
    await setup.runtime_data.async_refresh()
    await hass.async_block_till_done()
    attrs = hass.states.get(DECISION).attributes
    assert attrs["measured_lux_source"]["rank"] == 0
    assert attrs["measured_lux"] == 50
