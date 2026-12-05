"""Light sensors that do not report lux: correction and assisted calibration."""

import json
from pathlib import Path

import pytest
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.circadian_layers import calibration, config_flow
from custom_components.circadian_layers.calibration import CalibrationError, corrected_lux, fit
from custom_components.circadian_layers.const import (
    CONF_LUX_FACTOR,
    CONF_LUX_OFFSET,
    SUBENTRY_ROOM,
)
from tests.integration.common import CEILING, DECISION, FLOOR, LUX, ROOM_ID
from tests.integration.test_config_flow import start_subentry

EN = json.loads(
    (
        Path(__file__).parents[2]
        / "custom_components"
        / "circadian_layers"
        / "translations"
        / "en.json"
    ).read_text(encoding="utf-8")
)["config_subentries"][SUBENTRY_ROOM]


# --- fit ---------------------------------------------------------------------------


def test_fit_with_a_light_meter():
    # value = 2 * lux + 80 (Tuya-like background in the dark)
    result = fit([(80, 0), (180, 50), (480, 200)])
    assert result.offset == pytest.approx(80)
    assert result.factor == pytest.approx(0.5)
    assert result.r2 == pytest.approx(1)


def test_fit_without_a_light_meter_removes_the_background_only():
    result = fit([(90, 0), (250, None), (520, None)])
    assert (result.offset, result.factor, result.r2) == (90, 1.0, None)


def test_fit_flags_a_non_linear_sensor():
    result = fit([(0, 0), (100, 10), (110, 400)])
    assert result.r2 is not None
    assert result.r2 < calibration.LINEARITY_WARNING_R2


def test_fit_refuses_a_sensor_that_does_not_rise():
    with pytest.raises(CalibrationError):
        fit([(100, 0), (100, 50), (100, 200)])
    with pytest.raises(CalibrationError):
        fit([(300, 0), (200, 50), (100, 200)])


def test_corrected_lux_never_negative():
    assert corrected_lux(60, 80, 0.5) == 0
    assert corrected_lux(180, 80, 0.5) == 50


# --- the room uses the correction ------------------------------------------------------


async def test_room_uses_the_correction(hass: HomeAssistant, setup: MockConfigEntry):
    subentry = setup.subentries[ROOM_ID]
    hass.config_entries.async_update_subentry(
        setup, subentry, data={**subentry.data, CONF_LUX_OFFSET: 80, CONF_LUX_FACTOR: 0.5}
    )
    await hass.async_block_till_done()
    hass.states.async_set(LUX, "180")
    await hass.async_block_till_done()
    await setup.runtime_data.async_refresh()
    await hass.async_block_till_done()
    attributes = hass.states.get(DECISION).attributes
    assert attributes["measured_lux"] == 50
    assert attributes["sensor_value"] == 180


# --- the assistant -------------------------------------------------------------------


@pytest.fixture
def instant(monkeypatch):
    monkeypatch.setattr(calibration, "FIRST_CHANGE_TIMEOUT", 0)
    monkeypatch.setattr(calibration, "SETTLE_TIME", 0)
    monkeypatch.setattr(calibration, "POLL_INTERVAL", 0)
    monkeypatch.setattr(config_flow, "RELEASE_DELAY", 0)


async def _step(hass: HomeAssistant, flow_id: str, data: dict | None = None):
    result = await hass.config_entries.subentries.async_configure(flow_id, data)
    await hass.async_block_till_done()
    if result["type"] is FlowResultType.SHOW_PROGRESS:
        result = await hass.config_entries.subentries.async_configure(flow_id)
    if result["type"] is FlowResultType.SHOW_PROGRESS_DONE:
        result = await hass.config_entries.subentries.async_configure(flow_id)
    return result


async def _start(hass: HomeAssistant, entry: MockConfigEntry):
    result = await start_subentry(hass, entry, SUBENTRY_ROOM, "reconfigure", ROOM_ID)
    result = await _step(hass, result["flow_id"], {"next_step_id": "calibrate"})
    assert result["step_id"] == "calibrate"
    assert EN["step"]["calibrate"]["title"]
    return result["flow_id"]


async def test_assisted_calibration_saves_offset_and_factor(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, instant
):
    hass.states.async_set(
        CEILING,
        STATE_ON,
        {
            **hass.states.get(CEILING).attributes,
            "brightness": 51,
            "color_mode": "color_temp",
            "color_temp_kelvin": 2700,
        },
    )
    flow_id = await _start(hass, setup)
    assert ROOM_ID not in setup.runtime_data.calibrating

    hass.states.async_set(LUX, "80")
    result = await _step(hass, flow_id, {})
    assert ROOM_ID in setup.runtime_data.calibrating
    assert result["step_id"] == "point"
    assert result["description_placeholders"]["value"] == "80"
    assert {c.data["entity_id"] for c in light_calls["turn_off"]} >= {CEILING, FLOOR}

    hass.states.async_set(LUX, "180")
    result = await _step(hass, flow_id, {"meter_lux": 0})
    assert result["step_id"] == "point"
    lit = [c for c in light_calls["turn_on"] if c.data.get("brightness_pct") == 40]
    assert {c.data["entity_id"] for c in lit} == {CEILING, FLOOR}
    assert "color_temp_kelvin" not in next(c for c in lit if c.data["entity_id"] == FLOOR).data

    hass.states.async_set(LUX, "480")
    result = await _step(hass, flow_id, {"meter_lux": 50})
    hass.states.async_set(LUX, "20")
    result = await _step(hass, flow_id, {"meter_lux": 200})
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "calibration_result"
    assert result["description_placeholders"]["offset"] == "80"

    light_calls["turn_on"].clear()
    result = await _step(hass, flow_id, {"next_step_id": "calibration_save"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "calibrated"
    data = setup.subentries[ROOM_ID].data
    assert data[CONF_LUX_OFFSET] == pytest.approx(80)
    assert data[CONF_LUX_FACTOR] == pytest.approx(0.5)
    restored = [c.data for c in light_calls["turn_on"] if c.data["entity_id"] == CEILING]
    assert restored == [{"entity_id": CEILING, "brightness": 51, "color_temp_kelvin": 2700}]
    assert ROOM_ID not in setup.runtime_data.calibrating


async def test_cancel_gives_the_lamps_back(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, instant
):
    flow_id = await _start(hass, setup)
    hass.states.async_set(LUX, "80")
    await _step(hass, flow_id, {})
    hass.states.async_set(LUX, "80")
    await _step(hass, flow_id, {"meter_lux": 0})
    hass.config_entries.subentries.async_abort(flow_id)
    await hass.async_block_till_done()
    assert ROOM_ID not in setup.runtime_data.calibrating
    assert CONF_LUX_OFFSET not in setup.subentries[ROOM_ID].data


async def test_sensor_that_does_not_move_fails(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, instant
):
    flow_id = await _start(hass, setup)
    hass.states.async_set(LUX, "80")
    await _step(hass, flow_id, {})
    await _step(hass, flow_id, {"meter_lux": 0})
    await _step(hass, flow_id, {"meter_lux": 50})
    result = await _step(hass, flow_id, {"meter_lux": 200})
    assert result["step_id"] == "calibration_failed"
    result = await _step(hass, flow_id, {"next_step_id": "calibration_cancel"})
    assert result["reason"] == "calibration_cancelled"
    assert ROOM_ID not in setup.runtime_data.calibrating


async def test_settings_keep_the_calibration_of_the_same_sensor(
    hass: HomeAssistant, setup: MockConfigEntry
):
    subentry = setup.subentries[ROOM_ID]
    hass.config_entries.async_update_subentry(
        setup, subentry, data={**subentry.data, CONF_LUX_OFFSET: 80, CONF_LUX_FACTOR: 0.5}
    )
    await hass.async_block_till_done()
    result = await start_subentry(hass, setup, SUBENTRY_ROOM, "reconfigure", ROOM_ID)
    result = await _step(hass, result["flow_id"], {"next_step_id": "settings"})
    user_input = {
        k: v
        for k, v in setup.subentries[ROOM_ID].data.items()
        if k not in ("area", "lamps", CONF_LUX_OFFSET, CONF_LUX_FACTOR)
    }
    result = await _step(hass, result["flow_id"], user_input)
    assert result["reason"] == "reconfigure_successful"
    assert setup.subentries[ROOM_ID].data[CONF_LUX_OFFSET] == 80
