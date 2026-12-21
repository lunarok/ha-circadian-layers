"""Lamps switched on without transition, or at a start level first (LED strips)."""

from datetime import timedelta

import pytest
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.circadian_layers import calibration, controller, recalibrate
from custom_components.circadian_layers.const import DOMAIN
from tests.integration.common import (
    CEILING,
    DECISION,
    MOTION,
    ROOM_ID,
    set_state,
    update_lamp,
)
from tests.integration.test_controller import echo

EVENING = "2026-12-15 20:00:00+00:00"  # 21:00 in Paris: dimmed lamps


def calls_for(calls, lamp: str) -> list[dict]:
    found = []
    for c in calls:
        entity_id = c.data["entity_id"]
        if lamp == entity_id or (isinstance(entity_id, list) and lamp in entity_id):
            found.append(dict(c.data))
    return found


async def test_presence_switches_on_without_transition(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer
):
    await update_lamp(hass, setup, CEILING, instant_on=True)
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    (on,) = calls_for(light_calls["turn_on"], CEILING)
    assert "transition" not in on
    assert on["brightness"] > 0
    await echo(hass, light_calls["turn_on"])
    # Once on, the adaptation keeps its transition.
    freezer.move_to("2026-06-15 18:30:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    adapted = calls_for(light_calls["turn_on"], CEILING)
    assert adapted
    assert all(c["transition"] == 30.0 for c in adapted)


async def test_default_keeps_the_switch_on_transition(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    (on,) = calls_for(light_calls["turn_on"], CEILING)
    assert on["transition"] == controller.ON_TRANSITION


async def test_intercepted_switch_on_leaves_without_transition(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    await update_lamp(hass, setup, CEILING, instant_on=True)
    await hass.services.async_call(
        "light", "turn_on", {"entity_id": CEILING, "transition": 4}, blocking=True
    )
    await hass.async_block_till_done()
    completed = [c for c in calls_for(light_calls["turn_on"], CEILING) if "brightness" in c]
    assert completed
    assert all("transition" not in c for c in completed)


async def test_quick_state_after_switch_on_is_not_manual(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer
):
    await update_lamp(hass, setup, CEILING, instant_on=True)
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    sent = calls_for(light_calls["turn_on"], CEILING)[0]
    await echo(hass, light_calls["turn_on"])
    # The lamp reports a slightly different brightness a moment later.
    freezer.tick(timedelta(seconds=2))
    state = hass.states.get(CEILING)
    hass.states.async_set(
        CEILING, STATE_ON, {**state.attributes, "brightness": sent["brightness"] + 3}
    )
    await hass.async_block_till_done()
    assert hass.states.get(DECISION).attributes["manual_lamps"] == []


async def test_start_level_lights_higher_first(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer
):
    await update_lamp(hass, setup, CEILING, start_level=100)
    freezer.move_to(EVENING)
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    first = calls_for(light_calls["turn_on"], CEILING)
    assert len(first) == 1
    assert first[0]["brightness"] == 255
    assert "transition" not in first[0]
    freezer.tick(timedelta(seconds=controller.START_WAIT + 0.1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    both = calls_for(light_calls["turn_on"], CEILING)
    assert len(both) == 2
    assert both[1]["brightness"] < 255
    assert both[1]["transition"] == controller.ON_TRANSITION


async def test_start_level_on_an_intercepted_switch_on(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer
):
    await update_lamp(hass, setup, CEILING, start_level=100)
    freezer.move_to("2026-12-15 22:30:00+00:00")  # 23:30 in Paris: night
    await hass.services.async_call("light", "turn_on", {"entity_id": CEILING}, blocking=True)
    await hass.async_block_till_done()
    (first,) = calls_for(light_calls["turn_on"], CEILING)
    assert first["brightness"] == 255
    assert "transition" not in first
    await echo(hass, light_calls["turn_on"])
    freezer.tick(timedelta(seconds=controller.START_WAIT + 0.1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    (down,) = calls_for(light_calls["turn_on"], CEILING)
    assert down["brightness"] < 255


async def test_recalibration_switches_on_without_transition(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, monkeypatch
):
    values = [5, 45, 15, 5]

    async def stable_reading(_hass, _sensor, _since):
        return values.pop(0)

    monkeypatch.setattr(calibration, "async_stable_reading", stable_reading)
    monkeypatch.setattr(recalibrate, "RELEASE_DELAY", 0)
    await update_lamp(hass, setup, CEILING, instant_on=True)
    area = setup.runtime_data.rooms[ROOM_ID].area_id
    await hass.services.async_call(
        DOMAIN, "recalibrate", {"area": area}, blocking=True, return_response=True
    )
    measured = [c for c in calls_for(light_calls["turn_on"], CEILING) if c.get("brightness_pct")]
    assert measured
    assert all("transition" not in c for c in measured)


@pytest.mark.parametrize("value", [None, 0])
async def test_start_level_empty_or_zero_does_nothing(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer, value
):
    await update_lamp(hass, setup, CEILING, start_level=value)
    freezer.move_to(EVENING)
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    (on,) = calls_for(light_calls["turn_on"], CEILING)
    assert on["brightness"] < 255
    assert on["transition"] == controller.ON_TRANSITION
