"""Outdoor rooms: fixed level and colour, only in the dark, presence and/or schedule."""

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import area_registry as ar
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.circadian_layers.const import (
    CONF_AREA,
    CONF_OUTDOOR_LEVEL,
    CONF_OUTDOOR_MODE,
    CONF_SCHEDULE_UNTIL,
    CONF_USAGE,
    SUBENTRY_ROOM,
)
from tests.integration.common import CEILING, DECISION, LUX, MOTION, ROOM_ID, TARGET, set_state
from tests.integration.test_config_flow import ROOM_INPUT, start_subentry
from tests.integration.test_controller import targets, tick
from tests.integration.test_v1_finish import update_room

OUTDOOR = {CONF_USAGE: "outdoor"}


async def test_outdoor_room_lights_in_the_dark_at_a_fixed_level(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    await update_room(hass, setup, **OUTDOOR, **{CONF_OUTDOOR_LEVEL: 50})
    await set_state(hass, LUX, "5", device_class="illuminance")
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    attrs = hass.states.get(DECISION).attributes
    assert hass.states.get(DECISION).state == "light_needed"
    assert attrs["lamps"][CEILING]["level_pct"] == 50
    call = next(c for c in light_calls["turn_on"] if c.data["entity_id"] == CEILING)
    assert call.data["color_temp_kelvin"] == 2700
    assert float(hass.states.get(TARGET).state) > 0


async def test_outdoor_room_stays_off_in_daylight(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    await update_room(hass, setup, **OUTDOOR)
    await set_state(hass, LUX, "200", device_class="illuminance")
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    assert hass.states.get(DECISION).state == "daylight"
    assert light_calls["turn_on"] == []


async def test_schedule_lights_without_presence_then_switches_off(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    # Noon in Paris; the schedule runs until 12:30.
    await update_room(
        hass, setup, **OUTDOOR, **{CONF_OUTDOOR_MODE: "schedule", CONF_SCHEDULE_UNTIL: "12:30:00"}
    )
    await set_state(hass, LUX, "5", device_class="illuminance")
    await tick(hass, freezer, 1)
    assert hass.states.get(DECISION).state == "light_needed"
    assert CEILING in targets(light_calls["turn_on"])
    hass.states.async_set(CEILING, STATE_ON, hass.states.get(CEILING).attributes)
    await tick(hass, freezer, 40)
    await set_state(hass, LUX, "6", device_class="illuminance")  # still reporting
    assert hass.states.get(DECISION).state == "outside_schedule"
    assert CEILING in targets(light_calls["turn_off"])


async def test_flow_asks_outdoor_settings(hass: HomeAssistant, entry, living_area: ar.AreaEntry):
    result = await start_subentry(hass, entry, SUBENTRY_ROOM)
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_AREA: living_area.id}
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {**ROOM_INPUT, **OUTDOOR}
    )
    assert result["step_id"] == "outdoor"
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_OUTDOOR_MODE: "schedule", CONF_SCHEDULE_UNTIL: "23:00:00"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    data = next(iter(entry.subentries.values())).data
    assert data[CONF_OUTDOOR_MODE] == "schedule"
    assert data[CONF_SCHEDULE_UNTIL] == "23:00:00"
    assert data[CONF_OUTDOOR_LEVEL] == 60


async def test_reconfigure_to_indoor_drops_outdoor_settings(
    hass: HomeAssistant, setup: MockConfigEntry
):
    await update_room(hass, setup, **OUTDOOR, **{CONF_OUTDOOR_MODE: "schedule"})
    result = await start_subentry(hass, setup, SUBENTRY_ROOM, "reconfigure", ROOM_ID)
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"next_step_id": "settings"}
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {**ROOM_INPUT, CONF_USAGE: "living"}
    )
    assert result["reason"] == "reconfigure_successful"
    assert CONF_OUTDOOR_MODE not in setup.subentries[ROOM_ID].data
