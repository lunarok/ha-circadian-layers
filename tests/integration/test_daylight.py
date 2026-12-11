"""Closed loop: learning the lamps' share at the room's own sensor, daylight compensation."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.circadian_layers.engine.daylight import SETTLE_SECONDS
from tests.integration.common import CEILING, FLOOR, LUX, ROOM_ID, set_state
from tests.integration.test_household_levels import update_options
from tests.integration.test_v1_finish import update_room

CEILING_ATTRS = {
    "supported_color_modes": ["color_temp"],
    "min_color_temp_kelvin": 2200,
    "max_color_temp_kelvin": 6500,
    "color_mode": "color_temp",
}
FLOOR_ATTRS = {"supported_color_modes": ["brightness"], "color_mode": "brightness"}


async def stable_reading(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    *,
    ceiling: int | None,
    floor: int | None,
    lux: float,
) -> None:
    """Put the lamps at a brightness (None: off), let them settle, then read the sensor."""
    for lamp, brightness, attrs in ((CEILING, ceiling, CEILING_ATTRS), (FLOOR, floor, FLOOR_ATTRS)):
        if brightness is None:
            await set_state(hass, lamp, STATE_OFF, **attrs)
        else:
            await set_state(hass, lamp, STATE_ON, brightness=brightness, **attrs)
    freezer.tick(timedelta(seconds=SETTLE_SECONDS + 10))
    await set_state(hass, LUX, str(lux), device_class="illuminance")
    await entry.runtime_data.async_refresh()


async def learn_at_night(hass, entry, freezer) -> None:
    freezer.move_to("2026-12-15 21:00:00+00:00")  # 22:00 in Paris, dark sky
    # True shares: ceiling 806 lm -> 40 lx, floor 1055 lm -> 10 lx.
    await stable_reading(hass, entry, freezer, ceiling=255, floor=None, lux=40)
    await stable_reading(hass, entry, freezer, ceiling=None, floor=255, lux=10)
    await stable_reading(hass, entry, freezer, ceiling=255, floor=255, lux=50)


async def test_night_readings_teach_each_lamp_share(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
):
    coordinator = setup.runtime_data
    assert not coordinator.learned(ROOM_ID)
    await learn_at_night(hass, setup, freezer)
    assert coordinator.learned(ROOM_ID)
    shares = coordinator.lamp_shares(ROOM_ID)
    assert abs(shares[CEILING] * 806 - 40) < 6
    assert abs(shares[FLOOR] * 1055 - 10) < 6

    # The learning survives a restart.
    await coordinator.async_flush()
    assert await hass.config_entries.async_reload(setup.entry_id)
    await hass.async_block_till_done()
    assert setup.runtime_data.learned(ROOM_ID)


async def test_no_learning_while_lamps_change(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
):
    freezer.move_to("2026-12-15 21:00:00+00:00")
    await set_state(hass, CEILING, STATE_ON, brightness=255, **CEILING_ATTRS)
    await set_state(hass, LUX, "40", device_class="illuminance")
    await setup.runtime_data.async_refresh()
    assert not setup.runtime_data.daylight_samples.get(ROOM_ID)


async def test_compensation_is_off_by_default(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
):
    await learn_at_night(hass, setup, freezer)
    freezer.move_to("2026-12-16 11:00:00+00:00")  # noon in Paris
    await stable_reading(hass, setup, freezer, ceiling=None, floor=None, lux=60)
    state = setup.runtime_data.data.rooms[ROOM_ID]
    assert state.plan.daylight_lux == 0
    assert setup.runtime_data.daylight_status[ROOM_ID] == "off"


async def test_lamps_make_up_only_what_daylight_does_not_bring(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
):
    await update_options(hass, setup, daylight_compensation=True)
    coordinator = setup.runtime_data
    freezer.move_to("2026-12-14 11:00:00+00:00")
    await stable_reading(hass, setup, freezer, ceiling=None, floor=None, lux=60)
    assert coordinator.daylight_status[ROOM_ID] == "learning"
    assert coordinator.data.rooms[ROOM_ID].plan.daylight_lux == 0

    await learn_at_night(hass, setup, freezer)
    freezer.move_to("2026-12-16 11:00:00+00:00")
    # Ceiling on full (40 lx at the sensor) and 100 lx read: 60 lx of daylight.
    await stable_reading(hass, setup, freezer, ceiling=255, floor=None, lux=100)
    coordinator = setup.runtime_data
    state = coordinator.data.rooms[ROOM_ID]
    assert coordinator.daylight_status[ROOM_ID] == "active"
    target = state.plan.target.visual_lux
    assert 50 < state.plan.daylight_lux <= min(70, target)
    assert state.plan.total_lux < target


async def test_room_setting_overrides_the_household_one(
    hass: HomeAssistant, setup: MockConfigEntry
):
    await update_options(hass, setup, daylight_compensation=True)
    assert setup.runtime_data.rooms[ROOM_ID].daylight
    await update_room(hass, setup, daylight_compensation="off")
    assert not setup.runtime_data.rooms[ROOM_ID].daylight
    await update_options(hass, setup, daylight_compensation=False)
    await update_room(hass, setup, daylight_compensation="on")
    assert setup.runtime_data.rooms[ROOM_ID].daylight


async def test_borrowed_sensor_never_compensates(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
):
    await update_options(hass, setup, daylight_compensation=True)
    subentry = setup.subentries[ROOM_ID]
    data = {k: v for k, v in subentry.data.items() if k != "illuminance_sensor"}
    data["illuminance_fallback"] = LUX
    hass.config_entries.async_update_subentry(setup, subentry, data=data)
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=1))
    await setup.runtime_data.async_refresh()
    assert setup.runtime_data.daylight_status[ROOM_ID] == "no_own_sensor"
    assert setup.runtime_data.data.rooms[ROOM_ID].plan.daylight_lux == 0
