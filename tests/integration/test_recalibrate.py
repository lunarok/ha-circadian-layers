"""The recalibrate service: each lamp measured alone at the room's own sensor."""

import pytest
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.circadian_layers import calibration, recalibrate
from custom_components.circadian_layers.const import DOMAIN
from tests.integration.common import CEILING, FLOOR, ROOM_ID, set_state


@pytest.fixture
def readings(monkeypatch):
    """Sensor values, in order: background, each lamp alone, background again."""
    values: list[float] = []

    async def stable_reading(_hass, _sensor, _since):
        return values.pop(0)

    monkeypatch.setattr(calibration, "async_stable_reading", stable_reading)
    monkeypatch.setattr(recalibrate, "RELEASE_DELAY", 0)
    return values


async def call(hass: HomeAssistant, **data):
    return await hass.services.async_call(
        DOMAIN, "recalibrate", data, blocking=True, return_response=True
    )


async def test_each_lamp_is_measured_alone(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, readings
):
    await set_state(hass, CEILING, STATE_ON, brightness=120, color_temp_kelvin=2700)
    area = setup.runtime_data.rooms[ROOM_ID].area_id
    # Background 5 then 7 lx (daylight rising slowly): 6 lx under the first lamp, ...
    readings.extend([5, 5 + 1 * 2 / 3 + 40, 5 + 2 * 2 / 3 + 10, 7])
    response = await call(hass, area=area)
    shares = response["lux_per_1000_lm"]["Living room"]
    assert shares[CEILING] == pytest.approx(40 / 806 * 1000, rel=0.01)
    assert shares[FLOOR] == pytest.approx(10 / 1055 * 1000, rel=0.01)

    coordinator = setup.runtime_data
    assert coordinator.learned(ROOM_ID)
    assert coordinator.lamp_shares(ROOM_ID)[CEILING] == pytest.approx(40 / 806, rel=0.01)
    assert ROOM_ID not in coordinator.calibrating
    # Each lamp alone at full output, then the ceiling put back as it was.
    full = [c.data["entity_id"] for c in light_calls["turn_on"] if c.data.get("brightness_pct")]
    assert full == [CEILING, FLOOR]
    restored = light_calls["turn_on"][-1].data
    assert restored["entity_id"] == CEILING
    assert restored["brightness"] == 120


async def test_forget(hass: HomeAssistant, setup: MockConfigEntry, readings):
    area = setup.runtime_data.rooms[ROOM_ID].area_id
    readings.extend([0, 40, 10, 0])
    await call(hass, area=area)
    assert setup.runtime_data.learned(ROOM_ID)
    await call(hass, area=area, forget=True)
    assert not setup.runtime_data.learned(ROOM_ID)


async def test_a_room_without_its_own_sensor_is_refused(
    hass: HomeAssistant, setup: MockConfigEntry, readings
):
    subentry = setup.subentries[ROOM_ID]
    data = {k: v for k, v in subentry.data.items() if k != "illuminance_sensor"}
    hass.config_entries.async_update_subentry(setup, subentry, data=data)
    await hass.async_block_till_done()
    area = setup.runtime_data.rooms[ROOM_ID].area_id
    with pytest.raises(ServiceValidationError):
        await call(hass, area=area)


async def test_unknown_area_is_refused(hass: HomeAssistant, setup: MockConfigEntry):
    with pytest.raises(ServiceValidationError):
        await call(hass, area="nowhere")
