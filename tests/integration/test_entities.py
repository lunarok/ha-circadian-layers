"""Entities exposed by the coordinator, driven by fake sensors."""

from datetime import timedelta
from types import MappingProxyType

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigSubentry, ConfigSubentryData
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    mock_restore_cache,
)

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

MOTION = "binary_sensor.motion"
LUX = "sensor.lux"
ROOM_ID = "room_living"

AUTOMATION = "switch.living_room_circadian_layers_automation"
DETECTOR = "switch.living_room_circadian_layers_detector_motion"
PRESENCE = "binary_sensor.living_room_circadian_layers_presence"
DECISION = "sensor.living_room_circadian_layers_decision"
SCENE = "select.living_room_circadian_layers_scene"
REQUESTED = "sensor.living_room_circadian_layers_requested_lumens"
MISSING = "sensor.living_room_circadian_layers_missing_lumens"
TARGET = "sensor.living_room_circadian_layers_target_illuminance"
PHASE = "sensor.circadian_layers_circadian_phase"
SLEEP = "switch.circadian_layers_sleep_mode"
AWAY = "switch.circadian_layers_pause_while_away"


@pytest.fixture
async def setup(
    hass: HomeAssistant, living_area: ar.AreaEntry, freezer: FrozenDateTimeFactory
) -> MockConfigEntry:
    """A living room with one motion sensor, one light sensor and two lamps, at noon."""
    await hass.config.async_set_time_zone("Europe/Paris")
    hass.config.latitude, hass.config.longitude = 48.85, 2.35
    freezer.move_to("2026-06-15 10:00:00+00:00")  # noon in Paris
    hass.states.async_set(MOTION, STATE_OFF, {"device_class": "motion", "friendly_name": "Motion"})
    hass.states.async_set(LUX, "20", {"device_class": "illuminance"})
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
                    CONF_LIGHT: "light.ceiling",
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
                    CONF_LIGHT: "light.floor",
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


async def set_state(hass: HomeAssistant, entity_id: str, state: str, **attributes) -> None:
    hass.states.async_set(entity_id, state, attributes)
    await hass.async_block_till_done()


async def call(hass: HomeAssistant, domain: str, service: str, entity_id: str, **data) -> None:
    await hass.services.async_call(domain, service, {"entity_id": entity_id, **data}, blocking=True)
    await hass.async_block_till_done()


async def test_entities_are_created(hass: HomeAssistant, setup: MockConfigEntry):
    for entity_id in (AUTOMATION, DETECTOR, PRESENCE, DECISION, SCENE, REQUESTED, MISSING):
        assert hass.states.get(entity_id), entity_id
    assert hass.states.get(PHASE).state == "day"
    assert hass.states.get(SLEEP).state == STATE_OFF
    assert hass.states.get(AWAY).state == STATE_OFF
    assert hass.states.get(AUTOMATION).state == STATE_ON
    assert float(hass.states.get(TARGET).state) == pytest.approx(150)
    # 150 lx on 10 m2 needs 3000 lm; the two lamps give 1861 lm.
    assert float(hass.states.get(MISSING).state) == pytest.approx(3000 - 1861)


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
    assert float(hass.states.get(REQUESTED).state) == pytest.approx(806 + 1055)


async def test_new_lamp_reloads_the_entry(hass: HomeAssistant, setup: MockConfigEntry):
    before = float(hass.states.get(MISSING).state)
    hass.config_entries.async_add_subentry(
        setup,
        ConfigSubentry(
            data=MappingProxyType(
                {CONF_LIGHT: "light.desk", CONF_ROOM: ROOM_ID, CONF_LAYER: "task", CONF_LUMENS: 100}
            ),
            subentry_type=SUBENTRY_LAMP,
            title="Desk",
            unique_id="light.desk",
        ),
    )
    await hass.async_block_till_done()
    lamps = hass.states.get(DECISION).attributes["lamps"]
    assert "light.desk" in lamps
    assert float(hass.states.get(MISSING).state) == pytest.approx(before - 100)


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
