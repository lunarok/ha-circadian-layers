"""Entities exposed by the coordinator, driven by fake sensors."""

from datetime import timedelta

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    mock_restore_cache,
)

from custom_components import circadian_layers
from custom_components.circadian_layers.const import (
    CONF_LAYER,
    CONF_LUMENS,
    DOMAIN,
)
from tests.integration.common import (
    AUTOMATION,
    AWAY,
    DECISION,
    DETECTOR,
    FLOOR,
    LUX,
    MISSING,
    MOTION,
    PHASE,
    PRESENCE,
    REQUESTED,
    ROOM_ID,
    SCENE,
    SLEEP,
    TARGET,
    call,
    set_state,
    update_lamp,
)


async def test_entities_are_created(hass: HomeAssistant, setup: MockConfigEntry):
    for entity_id in (AUTOMATION, DETECTOR, PRESENCE, DECISION, SCENE, REQUESTED, MISSING):
        assert hass.states.get(entity_id), entity_id
    assert hass.states.get(PHASE).state == "day"
    assert hass.states.get(SLEEP).state == STATE_OFF
    assert hass.states.get(AWAY).state == STATE_OFF
    assert hass.states.get(AUTOMATION).state == STATE_ON
    assert float(hass.states.get(TARGET).state) == pytest.approx(150)
    # 150 lx on 10 m2 needs 3000 lm; the two lamps give 1861 lm.
    assert float(hass.states.get(MISSING).state) == 1140  # 1139, rounded to 10 lm


async def test_room_device_is_in_its_area(
    hass: HomeAssistant, setup: MockConfigEntry, living_area: ar.AreaEntry
):
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, ROOM_ID), setup.entry_id)
    assert device.area_id == living_area.id


async def test_presence_in_a_dark_room_needs_light(hass: HomeAssistant, setup: MockConfigEntry):
    assert hass.states.get(DECISION).state == "no_presence"
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    assert hass.states.get(PRESENCE).state == STATE_ON
    decision = hass.states.get(DECISION)
    assert decision.state == "light_needed"
    assert decision.attributes["measured_lux"] == 20
    assert set(decision.attributes["lamps"]) == {"light.ceiling", "light.floor"}


async def test_bright_room_needs_no_light(hass: HomeAssistant, setup: MockConfigEntry):
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    await set_state(hass, LUX, "400", device_class="illuminance")
    assert hass.states.get(DECISION).state == "bright_enough"


async def test_presence_lasts_for_the_off_delay(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
):
    freezer.tick(timedelta(seconds=10))
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    await set_state(hass, MOTION, STATE_OFF, device_class="motion")
    assert hass.states.get(PRESENCE).state == STATE_ON
    freezer.tick(timedelta(minutes=4))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(PRESENCE).state == STATE_ON
    freezer.tick(timedelta(minutes=2))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(PRESENCE).state == STATE_OFF


async def test_sensor_off_at_startup_is_not_presence(hass: HomeAssistant, setup: MockConfigEntry):
    assert hass.states.get(PRESENCE).state == STATE_OFF


async def test_ignored_detector_does_not_count(hass: HomeAssistant, setup: MockConfigEntry):
    await call(hass, "switch", "turn_off", DETECTOR)
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    assert hass.states.get(PRESENCE).state == STATE_OFF
    assert hass.states.get(DECISION).state == "no_presence"


async def test_automation_switch_and_pause(hass: HomeAssistant, setup: MockConfigEntry):
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    await call(hass, "switch", "turn_on", AWAY)
    assert hass.states.get(DECISION).state == "absence_pause"
    await call(hass, "switch", "turn_off", AUTOMATION)
    assert hass.states.get(DECISION).state == "automation_off"


async def test_sleep_mode_switches_to_night(hass: HomeAssistant, setup: MockConfigEntry):
    await call(hass, "switch", "turn_on", SLEEP)
    assert hass.states.get(PHASE).state == "night"
    assert float(hass.states.get(TARGET).state) == pytest.approx(3)


async def test_cleaning_scene_asks_for_every_lumen(hass: HomeAssistant, setup: MockConfigEntry):
    await call(hass, "select", "select_option", SCENE, option="cleaning")
    assert hass.states.get(SCENE).state == "cleaning"
    assert float(hass.states.get(REQUESTED).state) == 1860  # 806 + 1055, rounded to 10 lm


async def test_new_lamp_reloads_the_entry(hass: HomeAssistant, setup: MockConfigEntry):
    before = float(hass.states.get(MISSING).state)
    hass.states.async_set("light.desk", "off", {"supported_color_modes": ["brightness"]})
    room = setup.subentries[ROOM_ID]
    lamps = {
        **room.data["lamps"],
        "light.desk": {CONF_LAYER: "ambient", CONF_LUMENS: 100, "enabled": True},
    }
    hass.config_entries.async_update_subentry(setup, room, data={**room.data, "lamps": lamps})
    await hass.async_block_till_done()
    lamps = hass.states.get(DECISION).attributes["lamps"]
    assert "light.desk" in lamps
    assert float(hass.states.get(MISSING).state) == pytest.approx(before - 100)


async def test_changes_in_a_row_reload_once(
    hass: HomeAssistant,
    setup: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(circadian_layers, "RELOAD_DELAY", 2.0)
    coordinator = setup.runtime_data
    room = setup.subentries[ROOM_ID]
    for off_delay in (60, 120, 180):
        room = setup.subentries[ROOM_ID]
        hass.config_entries.async_update_subentry(
            setup, room, data={**room.data, "off_delay": off_delay}
        )
        await hass.async_block_till_done()
        freezer.tick(timedelta(seconds=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    # Still the first set-up: nothing reloaded while the changes kept coming.
    assert setup.runtime_data is coordinator
    freezer.tick(timedelta(seconds=3))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert setup.runtime_data is not coordinator
    assert hass.states.get(DECISION) is not None


async def test_disabled_lamp_is_left_alone(hass: HomeAssistant, setup: MockConfigEntry):
    await update_lamp(hass, setup, FLOOR, enabled=False)
    assert FLOOR not in hass.states.get(DECISION).attributes["lamps"]
    assert FLOOR not in setup.runtime_data.room_of_lamp


@pytest.fixture
def restored(hass: HomeAssistant) -> None:
    """Values saved before a restart."""
    mock_restore_cache(
        hass,
        [
            State(AUTOMATION, STATE_OFF),
            State(SCENE, "cinema"),
            State(SLEEP, STATE_ON),
        ],
    )


async def test_values_survive_a_restart(hass: HomeAssistant, restored, setup: MockConfigEntry):
    assert hass.states.get(AUTOMATION).state == STATE_OFF
    assert hass.states.get(SCENE).state == "cinema"
    assert hass.states.get(SLEEP).state == STATE_ON
    assert hass.states.get(PHASE).state == "night"
    assert hass.states.get(DECISION).state == "automation_off"


async def test_sensor_back_as_off_is_not_a_presence(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
):
    """After a restart or a dropout, unknown -> off must not light the room for the delay."""
    freezer.tick(timedelta(seconds=30))
    await set_state(hass, MOTION, "unavailable", device_class="motion")
    await set_state(hass, MOTION, STATE_OFF, device_class="motion")
    assert hass.states.get(PRESENCE).state == STATE_OFF

    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    await set_state(hass, MOTION, STATE_OFF, device_class="motion")
    assert hass.states.get(PRESENCE).state == STATE_ON  # real departure: off delay
