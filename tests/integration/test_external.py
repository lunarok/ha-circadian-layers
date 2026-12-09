"""Switching from outside, motion lighting and circadian tracking switches."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import Context, HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from tests.integration.common import (
    ADOPT,
    AUTOMATION,
    CEILING,
    CIRCADIAN,
    DECISION,
    FLOOR,
    MOTION,
    MOTION_LIGHTING,
    call,
    set_state,
)
from tests.integration.test_controller import echo, targets, tick


def attrs(hass: HomeAssistant) -> dict:
    return hass.states.get(DECISION).attributes


async def light(hass: HomeAssistant, service: str, entity_id: str, **data) -> None:
    await hass.services.async_call(
        "light", service, {"entity_id": entity_id, **data}, blocking=True
    )
    await hass.async_block_till_done()


async def test_plain_turn_on_is_adopted_with_circadian_light(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    await light(hass, "turn_on", CEILING)
    assert attrs(hass)["adopted_lamps"] == [CEILING]
    assert attrs(hass)["manual_lamps"] == []
    ours = [c for c in light_calls["turn_on"] if "color_temp_kelvin" in c.data]
    assert targets(ours) == [CEILING]
    assert ours[0].data["brightness"] > 0
    assert FLOOR not in targets(light_calls["turn_on"])


async def test_toggle_of_an_off_lamp_is_adopted(hass: HomeAssistant, setup: MockConfigEntry):
    await light(hass, "toggle", CEILING)
    assert attrs(hass)["adopted_lamps"] == [CEILING]


async def test_brightness_from_outside_is_manual(hass: HomeAssistant, setup: MockConfigEntry):
    await light(hass, "turn_on", CEILING, brightness=30)
    assert attrs(hass)["manual_lamps"] == [CEILING]
    assert attrs(hass)["adopted_lamps"] == []


async def test_without_adoption_plain_turn_on_is_manual(
    hass: HomeAssistant, setup: MockConfigEntry
):
    await call(hass, "switch", "turn_off", ADOPT)
    await light(hass, "turn_on", CEILING)
    assert attrs(hass)["manual_lamps"] == [CEILING]


async def test_wall_switch_on_is_adopted(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    freezer.tick(timedelta(seconds=30))
    hass.states.async_set(CEILING, STATE_ON, hass.states.get(CEILING).attributes)
    await hass.async_block_till_done()
    assert attrs(hass)["adopted_lamps"] == [CEILING]
    assert CEILING in targets(light_calls["turn_on"])


async def test_adopted_lamp_goes_off_when_the_room_empties(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    await call(hass, "switch", "turn_off", MOTION_LIGHTING)
    await light(hass, "turn_on", CEILING)
    await echo(hass, light_calls["turn_on"])
    await tick(hass, freezer, 10)  # nobody seen yet: the lamp stays on
    assert light_calls["turn_off"] == []
    await call(hass, "switch", "turn_on", MOTION_LIGHTING)
    freezer.tick(timedelta(seconds=10))
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    await set_state(hass, MOTION, STATE_OFF, device_class="motion")
    await tick(hass, freezer, 6)
    assert CEILING in targets(light_calls["turn_off"])
    assert attrs(hass)["adopted_lamps"] == []


async def test_motion_lighting_off_does_not_light_the_room(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    await call(hass, "switch", "turn_off", MOTION_LIGHTING)
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    assert hass.states.get(DECISION).state == "motion_off"
    assert light_calls["turn_on"] == []


async def test_motion_lighting_off_while_lit_keeps_the_lamps(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    freezer.tick(timedelta(seconds=10))
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    await echo(hass, light_calls["turn_on"])
    await call(hass, "switch", "turn_off", MOTION_LIGHTING)
    assert light_calls["turn_off"] == []
    assert sorted(attrs(hass)["adopted_lamps"]) == [CEILING, FLOOR]


async def test_circadian_off_is_plain_on_off(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    await call(hass, "switch", "turn_off", CIRCADIAN)
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    assert sorted(targets(light_calls["turn_on"])) == [CEILING, FLOOR]
    for c in light_calls["turn_on"]:
        assert "brightness" not in c.data
        assert "color_temp_kelvin" not in c.data


async def test_manual_turn_on_stays_manual_when_the_lamp_reports_on(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
):
    """The state change that follows a brightness command is not a wall switch."""
    context = Context()
    freezer.tick(timedelta(seconds=30))
    await hass.services.async_call(
        "light",
        "turn_on",
        {"entity_id": CEILING, "brightness_pct": 100},
        blocking=True,
        context=context,
    )
    hass.states.async_set(CEILING, STATE_ON, hass.states.get(CEILING).attributes, context=context)
    await hass.async_block_till_done()
    assert attrs(hass)["manual_lamps"] == [CEILING]
    assert attrs(hass)["adopted_lamps"] == []


async def test_switching_the_area_off_keeps_the_room_switches(
    hass: HomeAssistant, setup: MockConfigEntry, living_area
):
    """'Turn off the bedroom' (voice, app) must not turn the room's automation off."""
    await async_setup_component(hass, "homeassistant", {})
    await hass.services.async_call(
        "homeassistant", "turn_off", {"area_id": living_area.id}, blocking=True
    )
    await hass.async_block_till_done()
    for switch in (AUTOMATION, ADOPT, MOTION_LIGHTING, CIRCADIAN):
        assert hass.states.get(switch).state == STATE_ON, switch


async def test_lamp_switched_on_while_unmanaged_is_adopted_when_automation_returns(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    await call(hass, "switch", "turn_off", AUTOMATION)
    await light(hass, "turn_on", CEILING)
    await set_state(hass, CEILING, STATE_ON, **hass.states.get(CEILING).attributes)
    assert attrs(hass)["adopted_lamps"] == []
    light_calls["turn_on"].clear()
    await call(hass, "switch", "turn_on", AUTOMATION)
    assert attrs(hass)["adopted_lamps"] == [CEILING]
    ours = [c for c in light_calls["turn_on"] if "color_temp_kelvin" in c.data]
    assert targets(ours) == [CEILING]


async def test_no_adoption_on_automation_return_without_adopt_external(
    hass: HomeAssistant, setup: MockConfigEntry
):
    await call(hass, "switch", "turn_off", AUTOMATION)
    await call(hass, "switch", "turn_off", ADOPT)
    await light(hass, "turn_on", CEILING)
    await set_state(hass, CEILING, STATE_ON, **hass.states.get(CEILING).attributes)
    await call(hass, "switch", "turn_on", AUTOMATION)
    assert attrs(hass)["adopted_lamps"] == []
