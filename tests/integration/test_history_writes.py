"""Room values are published rounded, and only when they visibly change."""

from dataclasses import replace
from datetime import timedelta

import pytest
from homeassistant.const import EVENT_STATE_CHANGED, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, callback

from custom_components.circadian_layers import sensor
from custom_components.circadian_layers.const import PUBLISH_ATTRIBUTES_INTERVAL
from custom_components.circadian_layers.engine.defaults import Layer
from custom_components.circadian_layers.sensor import ROOM_SENSORS, DecisionSensor, PhaseSensor
from tests.integration.common import (
    DECISION,
    LUX,
    MOTION,
    PHASE,
    REQUESTED,
    ROOM_ID,
    SLEEP,
    TARGET,
    call,
    set_state,
)

PREFIX = "sensor.living_room_circadian_layers_"
INTENSITY = "number.living_room_circadian_layers_intensity"
EDI = f"{PREFIX}melanopic_edi"
SENSORS = {
    "target_illuminance": (TARGET, 1),
    "target_color_temperature": (f"{PREFIX}target_colour_temperature", 10),
    "melanopic_edi": (EDI, 1),
    "requested_lumens": (REQUESTED, 10),
    "missing_lumens": (f"{PREFIX}missing_lumens", 10),
}


@pytest.fixture
def push(hass: HomeAssistant, setup):
    """Give the entities a computation with another target illuminance (None: no room)."""
    coordinator = setup.runtime_data

    room = coordinator.data.rooms[ROOM_ID]

    async def _push(lux: float | None) -> str:
        rooms = {}
        if lux is not None:
            plan = replace(room.plan, layer_lux={Layer.CEILING: lux})
            rooms = {ROOM_ID: replace(room, plan=plan)}
        coordinator.async_set_updated_data(replace(coordinator.data, rooms=rooms))
        await hass.async_block_till_done()
        return hass.states.get(TARGET).state

    return _push


@pytest.mark.parametrize("description", ROOM_SENSORS, ids=lambda d: d.key)
async def test_values_are_rounded_to_their_step(hass: HomeAssistant, setup, description):
    entity_id, step = SENSORS[description.key]
    exact = description.value(setup.runtime_data.data.rooms[ROOM_ID])
    published = float(hass.states.get(entity_id).state)
    assert published % step == 0
    assert abs(published - exact) <= step / 2


async def test_small_changes_are_not_published(push):
    assert await push(200.4) == "200"
    assert await push(203.4) == "200"  # one step or more, but under 2 %
    assert await push(204.0) == "204"
    assert await push(20.0) == "20"
    assert await push(20.4) == "20"  # over 2 %, but under one step
    assert await push(21.0) == "21"


async def test_low_edi_keeps_a_decimal(hass: HomeAssistant, setup):
    """A night light under the 1 lx ceiling must not read as 0."""
    coordinator = setup.runtime_data
    room = coordinator.data.rooms[ROOM_ID]
    published = []
    for edi in (0.0, 0.42, 0.44, 0.5, 9.0, 9.1, 9.2, 9.96, 10.4, 11.2, 9.8, 250.4, 0.0):
        rooms = {ROOM_ID: replace(room, plan=replace(room.plan, edi=edi))}
        coordinator.async_set_updated_data(replace(coordinator.data, rooms=rooms))
        await hass.async_block_till_done()
        published.append(float(hass.states.get(EDI).state))
    assert published == [0, 0.4, 0.4, 0.5, 9, 9, 9.2, 10, 10, 11, 9.8, 250, 0]


async def test_slow_drift_is_measured_from_the_published_value(push):
    await push(200)
    assert [await push(lux) for lux in (201, 202, 203, 204)] == ["200", "200", "200", "204"]


async def test_zero_is_published_both_ways(push):
    await push(1)
    assert await push(0) == "0"
    assert await push(1) == "1"
    await push(200)
    assert await push(0) == "0"
    assert await push(200) == "200"


async def test_small_change_is_published_after_15_minutes(push, freezer):
    await push(200)
    freezer.tick(timedelta(minutes=14, seconds=59))
    assert await push(202) == "200"
    freezer.tick(timedelta(seconds=1))
    assert await push(202) == "202"
    # The delay starts again from there.
    assert await push(203) == "202"


async def test_no_state_change_while_the_rounded_value_is_the_same(
    hass: HomeAssistant, push, freezer
):
    """The 15 min reminder must not add rows to the history by itself."""
    await push(200)
    changes = []

    @callback
    def _record(event):
        if event.data["entity_id"] == TARGET:
            changes.append(event)

    hass.bus.async_listen(EVENT_STATE_CHANGED, _record)
    for _ in range(4):
        freezer.tick(timedelta(minutes=10))
        await push(200.3)
    assert changes == []


async def test_unknown_and_unavailable_are_published_at_once(hass: HomeAssistant, setup, push):
    await push(200)
    assert await push(None) == STATE_UNKNOWN
    assert await push(200) == "200"
    setup.runtime_data.async_set_update_error(RuntimeError("test"))
    await hass.async_block_till_done()
    assert hass.states.get(TARGET).state == STATE_UNAVAILABLE
    assert await push(200) == "200"


async def test_other_writes_keep_the_published_value(hass: HomeAssistant, push):
    """A write for another reason must not leak an unfiltered value."""
    await push(200)
    await push(202)
    hass.data["entity_components"]["sensor"].get_entity(TARGET).async_write_ha_state()
    assert hass.states.get(TARGET).state == "200"


async def test_plan_stays_exact_below_the_threshold(setup, push):
    await push(200)
    await push(201.23)
    assert setup.runtime_data.data.rooms[ROOM_ID].plan.total_lux == 201.23


async def test_volatile_attributes_are_not_recorded(hass: HomeAssistant, setup):
    await set_state(hass, MOTION, "on")
    for entity, entity_id, keys in (
        (
            DecisionSensor,
            DECISION,
            {
                "measured_lux",
                "sensor_value",
                "measured_lux_raw",
                "measured_lux_source",
                "daylight_lux",
                "lamps",
                "manual_parts",
                "daylight_compensation",
                "threshold_lux",
            },
        ),
        (PhaseSensor, PHASE, {"hours_to_bedtime", "sun_elevation", "layer_weights"}),
    ):
        assert entity._unrecorded_attributes == keys
        state = hass.states.get(entity_id)
        assert keys <= set(state.attributes)  # still in the current state
        assert keys <= state.state_info["unrecorded_attributes"]


@pytest.fixture
def throttled(monkeypatch):
    monkeypatch.setattr(sensor, "PUBLISH_ATTRIBUTES_INTERVAL", PUBLISH_ATTRIBUTES_INTERVAL)


async def test_volatile_attributes_are_written_once_a_minute(
    hass: HomeAssistant, throttled, setup, freezer
):
    async def measure(lux: int) -> float:
        await set_state(hass, LUX, str(lux), device_class="illuminance")
        return hass.states.get(DECISION).attributes["measured_lux"]

    freezer.tick(60)
    assert await measure(30) == 30
    phase = hass.states.get(PHASE)
    freezer.tick(20)
    assert await measure(31) == 30
    assert hass.states.get(PHASE) is phase
    freezer.tick(40)
    assert await measure(32) == 32
    assert (
        hass.states.get(PHASE).attributes["hours_to_bedtime"]
        < (phase.attributes["hours_to_bedtime"])
    )


async def test_decision_and_recorded_attributes_are_written_at_once(
    hass: HomeAssistant, throttled, setup, freezer
):
    freezer.tick(60)
    await set_state(hass, LUX, "30", device_class="illuminance")
    await set_state(hass, MOTION, "on", device_class="motion")
    assert hass.states.get(DECISION).state == "light_needed"
    await set_state(hass, LUX, "400", device_class="illuminance")
    decision = hass.states.get(DECISION)
    assert decision.state == "bright_enough"
    assert decision.attributes["measured_lux"] == 400  # written along with the state
    await call(hass, "number", "set_value", INTENSITY, value=80)
    assert hass.states.get(DECISION).attributes["intensity_pct"] == 80


async def test_phase_is_written_at_once(hass: HomeAssistant, throttled, setup, freezer):
    freezer.tick(60)
    await set_state(hass, LUX, "30", device_class="illuminance")
    await call(hass, "switch", "turn_on", SLEEP)
    assert hass.states.get(PHASE).state == "night"
