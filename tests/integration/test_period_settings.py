"""Sensor settings by period: a day value and a night value sent at each switch."""

from datetime import timedelta

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.circadian_layers.const import (
    CONF_DAY_VALUE,
    CONF_ENTITY,
    CONF_NIGHT_VALUE,
    CONF_PERIOD_SETTINGS,
    CONF_REMOVE,
    CONF_SETTING_ENTITY,
    SUBENTRY_ROOM,
)
from tests.integration.common import DECISION, MOTION, ROOM_ID, set_state

MODE = "select.radar_mode"
SENSITIVITY = "number.radar_sensitivity"
OPTIONS = ["general_model", "basic_detection", "sleep"]
NIGHT_AT = "2026-06-15 20:31:00+00:00"  # 22:31 in Paris, bedtime 22:30
WAKE_AT = "2026-06-16 05:05:00+00:00"  # 07:05 in Paris, wake time 07:00


@pytest.fixture
def select_calls(hass: HomeAssistant) -> list:
    return async_mock_service(hass, "select", "select_option")


@pytest.fixture
def number_calls(hass: HomeAssistant) -> list:
    return async_mock_service(hass, "number", "set_value")


@pytest.fixture
def radar(hass: HomeAssistant) -> None:
    hass.states.async_set(MODE, "general_model", {"options": OPTIONS})
    hass.states.async_set(SENSITIVITY, "7", {"min": 0, "max": 10, "step": 1})


async def configure(hass: HomeAssistant, entry: MockConfigEntry, settings: dict) -> None:
    """Save the room's settings (the entry reloads)."""
    subentry = entry.subentries[ROOM_ID]
    hass.config_entries.async_update_subentry(
        entry, subentry, data={**subentry.data, CONF_PERIOD_SETTINGS: settings}
    )
    await hass.async_block_till_done()


async def move(hass: HomeAssistant, freezer: FrozenDateTimeFactory, to) -> None:
    if isinstance(to, timedelta):
        freezer.tick(to)
    else:
        freezer.move_to(to)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


def options(calls: list) -> list:
    return [(call.data["entity_id"], call.data["option"]) for call in calls]


MODE_LINE = {MODE: {CONF_DAY_VALUE: "general_model", CONF_NIGHT_VALUE: "basic_detection"}}


async def test_new_line_gets_the_current_period(
    hass: HomeAssistant, setup, radar, select_calls, freezer
):
    await configure(hass, setup, MODE_LINE)
    assert options(select_calls) == [(MODE, "general_model")]
    await move(hass, freezer, timedelta(seconds=31))
    assert options(select_calls) == [(MODE, "general_model")] * 2
    # Nothing more while the period lasts.
    await move(hass, freezer, timedelta(minutes=30))
    assert len(select_calls) == 2


async def test_night_then_wake(hass: HomeAssistant, setup, radar, select_calls, freezer):
    await configure(hass, setup, MODE_LINE)
    await move(hass, freezer, timedelta(seconds=31))
    select_calls.clear()

    await move(hass, freezer, NIGHT_AT)
    assert options(select_calls) == [(MODE, "basic_detection")]
    await move(hass, freezer, timedelta(seconds=31))
    assert options(select_calls) == [(MODE, "basic_detection")] * 2
    switch = hass.states.get(DECISION).attributes["sensor_settings"]
    assert switch["period"] == "night"
    assert switch["last_switch"]["period"] == "night"
    assert switch["last_switch"]["entities"] == {MODE: "ok"}
    select_calls.clear()

    # The night ends at the first presence after the wake time.
    await move(hass, freezer, WAKE_AT)
    assert select_calls == []
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    assert options(select_calls) == [(MODE, "general_model")]
    await move(hass, freezer, timedelta(seconds=31))
    assert options(select_calls) == [(MODE, "general_model")] * 2


async def test_start_during_the_night(hass: HomeAssistant, setup, radar, select_calls, freezer):
    await move(hass, freezer, NIGHT_AT)
    await configure(hass, setup, MODE_LINE)
    assert options(select_calls) == [(MODE, "basic_detection")]


async def test_reload_does_not_resend_what_was_sent(
    hass: HomeAssistant, setup, radar, select_calls, freezer
):
    await configure(hass, setup, MODE_LINE)
    await move(hass, freezer, NIGHT_AT)
    await move(hass, freezer, timedelta(seconds=31))
    # Changed by hand during the night, then the entry reloads (another setting changed).
    hass.states.async_set(MODE, "general_model", {"options": OPTIONS})
    select_calls.clear()
    assert await hass.config_entries.async_reload(setup.entry_id)
    await hass.async_block_till_done()
    await move(hass, freezer, timedelta(hours=2))
    assert select_calls == []


async def test_changed_by_hand_is_kept_until_the_next_switch(
    hass: HomeAssistant, setup, radar, select_calls, freezer
):
    await configure(hass, setup, MODE_LINE)
    await move(hass, freezer, timedelta(seconds=31))
    hass.states.async_set(MODE, "general_model", {"options": OPTIONS})
    select_calls.clear()
    await move(hass, freezer, NIGHT_AT)
    assert options(select_calls) == [(MODE, "basic_detection")]
    # The user puts it back within the 30 s: the second sending is skipped.
    await move(hass, freezer, timedelta(seconds=5))
    hass.states.async_set(MODE, "sleep", {"options": OPTIONS})
    await move(hass, freezer, timedelta(seconds=30))
    assert len(select_calls) == 1
    await move(hass, freezer, timedelta(hours=1))
    assert len(select_calls) == 1


async def test_number_setting(hass: HomeAssistant, setup, radar, number_calls, freezer):
    await configure(hass, setup, {SENSITIVITY: {CONF_DAY_VALUE: 7, CONF_NIGHT_VALUE: 3}})
    # 7 was never sent by the integration: sent at start-up.
    assert [call.data["value"] for call in number_calls] == [7.0]
    await move(hass, freezer, NIGHT_AT)
    assert number_calls[-1].data == {"entity_id": SENSITIVITY, "value": 3.0}


async def test_unavailable_entity_gets_its_value_when_back(
    hass: HomeAssistant, setup, radar, select_calls, freezer
):
    await configure(hass, setup, MODE_LINE)
    await move(hass, freezer, timedelta(seconds=31))
    select_calls.clear()
    hass.states.async_set(MODE, STATE_UNAVAILABLE, {"options": OPTIONS})
    await move(hass, freezer, NIGHT_AT)
    await move(hass, freezer, timedelta(seconds=31))
    assert select_calls == []
    attributes = hass.states.get(DECISION).attributes["sensor_settings"]
    assert attributes["last_switch"]["entities"] == {MODE: "waiting"}
    await set_state(hass, MODE, "general_model", options=OPTIONS)
    assert options(select_calls) == [(MODE, "basic_detection")]
    assert hass.states.get(DECISION).attributes["sensor_settings"]["last_switch"]["entities"] == {
        MODE: "ok"
    }


async def test_room_without_settings_sends_nothing(
    hass: HomeAssistant, setup, radar, select_calls, number_calls, *, freezer
):
    await move(hass, freezer, NIGHT_AT)
    await move(hass, freezer, timedelta(seconds=31))
    await set_state(hass, MOTION, STATE_OFF, device_class="motion")
    assert select_calls == []
    assert number_calls == []
    assert hass.states.get(DECISION).attributes["sensor_settings"] is None


# --- form ---------------------------------------------------------------------


async def open_setting(hass: HomeAssistant, entry: MockConfigEntry, **pick):
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_ROOM), context={"source": "reconfigure", "subentry_id": ROOM_ID}
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"next_step_id": "sensor_settings"}
    )
    assert result["step_id"] == "sensor_settings"
    return await hass.config_entries.subentries.async_configure(result["flow_id"], pick)


async def test_form_adds_changes_and_removes_a_line(
    hass: HomeAssistant, setup, radar, select_calls
):
    result = await open_setting(hass, setup, **{CONF_SETTING_ENTITY: MODE})
    assert result["step_id"] == "sensor_setting"
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_DAY_VALUE: "general_model", CONF_NIGHT_VALUE: "basic_detection"}
    )
    assert result["type"] is FlowResultType.ABORT
    await hass.async_block_till_done()
    assert setup.subentries[ROOM_ID].data[CONF_PERIOD_SETTINGS] == MODE_LINE

    result = await open_setting(hass, setup, **{CONF_ENTITY: MODE})
    schema = {str(key): key for key in result["data_schema"].schema}
    assert schema[CONF_NIGHT_VALUE].description == {"suggested_value": "basic_detection"}
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"],
        {CONF_DAY_VALUE: "general_model", CONF_NIGHT_VALUE: "basic_detection", CONF_REMOVE: True},
    )
    assert result["type"] is FlowResultType.ABORT
    await hass.async_block_till_done()
    assert setup.subentries[ROOM_ID].data[CONF_PERIOD_SETTINGS] == {}


async def test_form_refuses_an_option_the_select_does_not_have(hass: HomeAssistant, setup, radar):
    result = await open_setting(hass, setup, **{CONF_SETTING_ENTITY: MODE})
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_DAY_VALUE: "general_model", CONF_NIGHT_VALUE: "nap"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "setting_not_an_option"}


async def test_form_refuses_a_number_out_of_range(hass: HomeAssistant, setup, radar):
    result = await open_setting(hass, setup, **{CONF_SETTING_ENTITY: SENSITIVITY})
    assert result["description_placeholders"]["max"] == "10"
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_DAY_VALUE: 7, CONF_NIGHT_VALUE: 12}
    )
    assert result["errors"] == {"base": "setting_out_of_range"}
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_DAY_VALUE: 7, CONF_NIGHT_VALUE: 2.5}
    )
    assert result["type"] is FlowResultType.ABORT
    await hass.async_block_till_done()
    assert setup.subentries[ROOM_ID].data[CONF_PERIOD_SETTINGS] == {
        SENSITIVITY: {CONF_DAY_VALUE: 7.0, CONF_NIGHT_VALUE: 2.5}
    }


async def test_form_needs_an_entity(hass: HomeAssistant, setup):
    result = await open_setting(hass, setup)
    assert result["errors"] == {"base": "no_setting"}
