"""Household day/evening intensity, evening colour shift and per-room bedtime."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.circadian_layers.engine.defaults import Phase
from tests.integration.common import ROOM_ID
from tests.integration.test_v1_finish import update_room


async def update_options(hass: HomeAssistant, entry: MockConfigEntry, **changes) -> None:
    hass.config_entries.async_update_entry(entry, options={**entry.options, **changes})
    await hass.async_block_till_done()


async def test_household_levels_scale_every_room(hass: HomeAssistant, setup: MockConfigEntry):
    before = setup.runtime_data.rooms[ROOM_ID].room.targets
    await update_options(hass, setup, day_level=150, evening_level=50)
    after = setup.runtime_data.rooms[ROOM_ID].room.targets
    assert after.day == before.day * 1.5
    assert after.evening == before.evening / 2
    assert after.night == before.night


async def test_room_levels_override_the_household_ones(hass: HomeAssistant, setup: MockConfigEntry):
    before = setup.runtime_data.rooms[ROOM_ID].room.targets
    await update_options(hass, setup, morning_level=60, day_level=150, evening_level=50)
    await update_room(hass, setup, day_level=80, evening_level=200)
    targets = setup.runtime_data.rooms[ROOM_ID].room.targets
    assert targets.day == before.day * 0.8
    assert targets.evening == before.evening * 2  # above 100 %: allowed
    assert targets.morning == before.day * 0.6  # no room value: the household's


async def test_empty_room_values_use_the_household_ones(
    hass: HomeAssistant, setup: MockConfigEntry
):
    await update_options(hass, setup, off_delay=7, evening_level=50)
    subentry = setup.subentries[ROOM_ID]
    data = {k: v for k, v in subentry.data.items() if k not in ("off_delay", "evening_level")}
    hass.config_entries.async_update_subentry(setup, subentry, data=data)
    await hass.async_block_till_done()
    config = setup.runtime_data.rooms[ROOM_ID]
    assert config.off_delay == timedelta(minutes=7)
    await update_room(hass, setup, off_delay=1)
    assert setup.runtime_data.rooms[ROOM_ID].off_delay == timedelta(minutes=1)


async def test_evening_colour_shift(hass: HomeAssistant, setup: MockConfigEntry):
    await update_options(hass, setup, evening_kelvin_shift=-300)
    profile = setup.runtime_data.profile
    assert profile.night_cct == 1900
    assert profile.evening_cct_cap[0][1] == 6500  # before the evening: no ceiling


async def test_room_bedtime_overrides_the_household_one(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
):
    # Household bedtime 22:30; at 21:00 in Paris the household is in its evening.
    freezer.move_to("2026-06-15 19:00:00+00:00")
    await update_room(hass, setup, bedtime="20:00:00")
    await setup.runtime_data.async_refresh()
    data = setup.runtime_data.data
    assert data.clock.phase is Phase.EVENING
    assert data.rooms[ROOM_ID].plan.target.phase is Phase.NIGHT

    # Cleared: the room follows the household again.
    subentry = setup.subentries[ROOM_ID]
    data_without = {k: v for k, v in subentry.data.items() if k != "bedtime"}
    hass.config_entries.async_update_subentry(setup, subentry, data=data_without)
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=1))
    await setup.runtime_data.async_refresh()
    assert setup.runtime_data.data.rooms[ROOM_ID].plan.target.phase is Phase.EVENING
