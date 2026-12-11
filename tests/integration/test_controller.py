"""The light controller: lighting, adapting, switching off, manual control, services."""

from datetime import timedelta

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant, ServiceCall
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.circadian_layers.const import DOMAIN
from tests.integration.common import (
    AUTOMATION,
    CEILING,
    DECISION,
    FLOOR,
    LUX,
    MOTION,
    PRESENCE,
    SLEEP,
    call,
    set_state,
)


def targets(calls: list[ServiceCall]) -> list[str]:
    """Return the lamp of each call (a completed switch-on names its lamps in a list)."""
    found: list[str] = []
    for c in calls:
        entity_id = c.data["entity_id"]
        found.extend(entity_id if isinstance(entity_id, list) else [entity_id])
    return found


async def echo(hass: HomeAssistant, calls: list[ServiceCall]) -> None:
    """Make the fake lamps take the state they were asked for, as real ones would."""
    for c in calls:
        entity_id = c.data["entity_id"]
        if isinstance(entity_id, list):
            (entity_id,) = entity_id
        old = hass.states.get(entity_id)
        attrs = dict(old.attributes) if old else {}
        if c.service == "turn_on":
            attrs.update(
                brightness=c.data.get("brightness"),
                color_mode="color_temp" if "color_temp_kelvin" in c.data else "brightness",
                color_temp_kelvin=c.data.get("color_temp_kelvin"),
            )
        state = STATE_ON if c.service == "turn_on" else STATE_OFF
        hass.states.async_set(entity_id, state, attrs, context=c.context)
    calls.clear()
    await hass.async_block_till_done()


async def tick(hass: HomeAssistant, freezer: FrozenDateTimeFactory, minutes: float) -> None:
    freezer.tick(timedelta(minutes=minutes))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


@pytest.fixture
async def lit(hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer) -> dict:
    """The living room lit by the integration, lamps showing the commanded state."""
    freezer.tick(timedelta(seconds=10))
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    await echo(hass, light_calls["turn_on"])
    return light_calls


async def test_presence_in_the_dark_lights_the_room(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    calls = {c.data["entity_id"]: c.data for c in light_calls["turn_on"]}
    assert set(calls) == {CEILING, FLOOR}
    assert calls[CEILING]["transition"] == 1.0
    assert 2200 <= calls[CEILING]["color_temp_kelvin"] <= 6500
    assert "transition" not in calls[FLOOR]  # the lamp does not support it
    assert "color_temp_kelvin" not in calls[FLOOR]
    assert calls[FLOOR]["brightness"] > 0


async def test_nothing_is_sent_when_nothing_visible_changes(
    hass: HomeAssistant, lit, freezer: FrozenDateTimeFactory
):
    await tick(hass, freezer, 1)
    assert lit["turn_on"] == []


async def test_lit_room_stays_lit_when_the_sensor_sees_our_light(
    hass: HomeAssistant, lit, freezer: FrozenDateTimeFactory
):
    await set_state(hass, LUX, "400", device_class="illuminance")
    assert hass.states.get(DECISION).state == "bright_enough"
    assert lit["turn_off"] == []


async def test_room_switches_off_when_it_empties(
    hass: HomeAssistant, lit, freezer: FrozenDateTimeFactory
):
    await set_state(hass, MOTION, STATE_OFF, device_class="motion")
    await tick(hass, freezer, 6)
    assert hass.states.get(PRESENCE).state == STATE_OFF
    assert sorted(targets(lit["turn_off"])) == [CEILING, FLOOR]


async def test_lamp_rebounding_after_off_is_switched_off_again(
    hass: HomeAssistant, lit, freezer: FrozenDateTimeFactory
):
    await set_state(hass, MOTION, STATE_OFF, device_class="motion")
    await tick(hass, freezer, 6)
    attrs = dict(hass.states.get(CEILING).attributes)
    lit["turn_off"].clear()
    # 14 s later the lamp reports "off" then "on" by itself, with no command.
    freezer.tick(timedelta(seconds=14))
    hass.states.async_set(CEILING, STATE_OFF, attrs)
    hass.states.async_set(CEILING, STATE_ON, attrs)
    await hass.async_block_till_done()
    assert targets(lit["turn_off"]) == [CEILING]
    assert hass.states.get(DECISION).attributes["adopted_lamps"] == []
    # It comes back again: this time it is somebody's doing, adopted.
    hass.states.async_set(CEILING, STATE_OFF, attrs)
    freezer.tick(timedelta(seconds=15))
    hass.states.async_set(CEILING, STATE_ON, attrs)
    await hass.async_block_till_done()
    assert hass.states.get(DECISION).attributes["adopted_lamps"] == [CEILING]


async def test_wall_switch_long_after_off_is_adopted(
    hass: HomeAssistant, lit, freezer: FrozenDateTimeFactory
):
    await set_state(hass, MOTION, STATE_OFF, device_class="motion")
    await tick(hass, freezer, 6)
    attrs = dict(hass.states.get(CEILING).attributes)
    hass.states.async_set(CEILING, STATE_OFF, attrs)
    await tick(hass, freezer, 1)
    lit["turn_off"].clear()
    hass.states.async_set(CEILING, STATE_ON, attrs)
    await hass.async_block_till_done()
    assert lit["turn_off"] == []
    assert hass.states.get(DECISION).attributes["adopted_lamps"] == [CEILING]


async def test_automation_off_leaves_the_lamps_alone(
    hass: HomeAssistant, lit, freezer: FrozenDateTimeFactory
):
    await call(hass, "switch", "turn_off", AUTOMATION)
    await set_state(hass, MOTION, STATE_OFF, device_class="motion")
    await tick(hass, freezer, 6)
    assert lit["turn_off"] == []


async def test_command_from_someone_else_takes_the_lamp(
    hass: HomeAssistant, lit, freezer: FrozenDateTimeFactory
):
    await hass.services.async_call(
        "light", "turn_on", {"entity_id": FLOOR, "brightness": 20}, blocking=True
    )
    await hass.async_block_till_done()
    assert hass.states.get(DECISION).attributes["manual_lamps"] == [FLOOR]
    lit["turn_on"].clear()
    await tick(hass, freezer, 1)
    assert FLOOR not in targets(lit["turn_on"])  # left alone
    assert hass.states.get(DECISION).attributes["lamps"][FLOOR]["lumens"] == 0


async def test_wall_switch_takes_the_lamp(hass: HomeAssistant, lit, freezer: FrozenDateTimeFactory):
    freezer.tick(timedelta(seconds=30))
    hass.states.async_set(FLOOR, STATE_OFF, hass.states.get(FLOOR).attributes)
    await hass.async_block_till_done()
    assert hass.states.get(DECISION).attributes["manual_lamps"] == [FLOOR]


async def test_manual_lamp_returns_after_the_timeout(
    hass: HomeAssistant, lit, freezer: FrozenDateTimeFactory
):
    await hass.services.async_call("light", "turn_off", {"entity_id": FLOOR}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(DECISION).attributes["manual_lamps"] == [FLOOR]
    await tick(hass, freezer, 61)
    assert hass.states.get(DECISION).attributes["manual_lamps"] == []


async def test_reset_manual_service(hass: HomeAssistant, lit):
    await hass.services.async_call("light", "turn_off", {"entity_id": FLOOR}, blocking=True)
    await hass.async_block_till_done()
    await hass.services.async_call(DOMAIN, "reset_manual", {}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(DECISION).attributes["manual_lamps"] == []


async def test_bedtime_now_and_at_a_given_time(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
):
    await hass.services.async_call(DOMAIN, "bedtime", {"at": "12:30:00"}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(SLEEP).state == STATE_OFF
    await tick(hass, freezer, 31)  # it is noon in Paris
    assert hass.states.get(SLEEP).state == STATE_ON

    await call(hass, "switch", "turn_off", SLEEP)
    await hass.services.async_call(DOMAIN, "bedtime", {}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(SLEEP).state == STATE_ON


async def test_sleep_mode_ends_at_the_first_presence_after_wake_time(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
):
    freezer.move_to("2026-06-15 21:00:00+00:00")  # 23:00 in Paris
    await call(hass, "switch", "turn_on", SLEEP)
    freezer.move_to("2026-06-16 04:30:00+00:00")  # 06:30, before wake time
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    assert hass.states.get(SLEEP).state == STATE_ON
    await set_state(hass, MOTION, STATE_OFF, device_class="motion")
    freezer.move_to("2026-06-16 05:30:00+00:00")  # 07:30
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    assert hass.states.get(SLEEP).state == STATE_OFF
