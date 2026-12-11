"""Features brought in line with Adaptive Lighting (1.2): see the user guide."""

from datetime import timedelta

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import Context, HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_capture_events

from custom_components.circadian_layers.const import (
    CONF_DETECT_OUTSIDE,
    CONF_INTERCEPT,
    CONF_MANUAL_SCOPE,
    CONF_MAX_KELVIN,
    DOMAIN,
    EVENT_MANUAL_CONTROL,
)
from custom_components.circadian_layers.diagnostics import async_get_config_entry_diagnostics
from custom_components.circadian_layers.engine.apply import kelvin_to_xy
from tests.integration.common import (
    CEILING,
    DECISION,
    FLOOR,
    MOTION,
    REQUESTED,
    ROOM_ID,
    SLEEP,
    call,
    set_state,
)
from tests.integration.test_controller import echo, targets, tick

TARGET_CCT = "sensor.living_room_circadian_layers_target_colour_temperature"
INTENSITY = "number.living_room_circadian_layers_intensity"
ADAPTATION = "select.living_room_circadian_layers_adaptation"


def attrs(hass: HomeAssistant) -> dict:
    return hass.states.get(DECISION).attributes


async def options(hass: HomeAssistant, entry: MockConfigEntry, **changes) -> None:
    hass.config_entries.async_update_entry(entry, options={**entry.options, **changes})
    await hass.async_block_till_done()


async def lit_room(hass: HomeAssistant, light_calls, freezer: FrozenDateTimeFactory) -> None:
    """Light the room by presence and let the lamps report what they were asked."""
    freezer.tick(timedelta(seconds=10))
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    await echo(hass, light_calls["turn_on"])
    light_calls["turn_off"].clear()


async def report(hass: HomeAssistant, lamp: str, state: str = STATE_ON, **changes) -> None:
    """Make a lamp report a new state by itself (no Home Assistant command behind it)."""
    old = hass.states.get(lamp)
    hass.states.async_set(lamp, state, {**old.attributes, **changes})
    await hass.async_block_till_done()


# --- coldest white -------------------------------------------------------------


async def test_household_coldest_white_caps_the_day(hass: HomeAssistant, setup: MockConfigEntry):
    assert float(hass.states.get(TARGET_CCT).state) > 4000  # noon in June
    await options(hass, setup, **{CONF_MAX_KELVIN: 4000})
    assert float(hass.states.get(TARGET_CCT).state) == 4000


async def test_room_coldest_white_replaces_the_household_one(
    hass: HomeAssistant, setup: MockConfigEntry
):
    await options(hass, setup, **{CONF_MAX_KELVIN: 4000})
    subentry = setup.subentries[ROOM_ID]
    hass.config_entries.async_update_subentry(
        setup, subentry, data={**subentry.data, CONF_MAX_KELVIN: 3500}
    )
    await hass.async_block_till_done()
    assert float(hass.states.get(TARGET_CCT).state) == 3500


# --- manual control by part, event, sleep mode, service --------------------------


async def test_brightness_by_hand_keeps_the_colour_following(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    events = async_capture_events(hass, EVENT_MANUAL_CONTROL)
    await lit_room(hass, light_calls, freezer)
    await hass.services.async_call(
        "light", "turn_on", {"entity_id": CEILING, "brightness": 40}, blocking=True
    )
    await hass.async_block_till_done()
    assert attrs(hass)["manual_lamps"] == [CEILING]
    assert attrs(hass)["manual_parts"] == {CEILING: ["brightness"]}
    assert events[-1].data["entity_id"] == CEILING
    assert events[-1].data["parts"] == ["brightness"]
    # Later the lamp is far from the room's colour: only the colour is sent.
    await report(hass, CEILING, color_temp_kelvin=2700, brightness=40)
    light_calls["turn_on"].clear()
    await tick(hass, freezer, 2)
    sent = [c.data for c in light_calls["turn_on"] if targets([c]) == [CEILING]]
    assert sent
    assert "brightness" not in sent[-1]
    assert sent[-1]["color_temp_kelvin"] > 4000


async def test_colour_by_hand_keeps_the_brightness(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    await lit_room(hass, light_calls, freezer)
    await hass.services.async_call(
        "light", "turn_on", {"entity_id": CEILING, "color_temp_kelvin": 2700}, blocking=True
    )
    await hass.async_block_till_done()
    assert attrs(hass)["manual_parts"] == {CEILING: ["color"]}
    # The lamp still counts in the plan and goes off with the room.
    assert attrs(hass)["lamps"][CEILING]["level_pct"] > 0
    await set_state(hass, MOTION, STATE_OFF, device_class="motion")
    await tick(hass, freezer, 6)
    assert CEILING in targets(light_calls["turn_off"])


async def test_whole_lamp_option(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    await options(hass, setup, **{CONF_MANUAL_SCOPE: "all"})
    await lit_room(hass, light_calls, freezer)
    await hass.services.async_call(
        "light", "turn_on", {"entity_id": CEILING, "brightness": 40}, blocking=True
    )
    await hass.async_block_till_done()
    assert attrs(hass)["manual_lamps"] == [CEILING]
    assert attrs(hass)["manual_parts"] == {}


async def test_sleep_mode_gives_manual_lamps_back(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    await lit_room(hass, light_calls, freezer)
    await hass.services.async_call(
        "light", "turn_on", {"entity_id": CEILING, "brightness": 40}, blocking=True
    )
    await hass.async_block_till_done()
    assert attrs(hass)["manual_lamps"] == [CEILING]
    await call(hass, "switch", "turn_on", SLEEP)
    assert attrs(hass)["manual_lamps"] == []


async def test_set_manual_service(hass: HomeAssistant, setup: MockConfigEntry):
    await hass.services.async_call(
        DOMAIN, "set_manual", {"entity_id": [CEILING], "parts": ["color"]}, blocking=True
    )
    await hass.async_block_till_done()
    assert attrs(hass)["manual_parts"] == {CEILING: ["color"]}
    await hass.services.async_call(
        DOMAIN, "set_manual", {"entity_id": CEILING, "manual": False}, blocking=True
    )
    await hass.async_block_till_done()
    assert attrs(hass)["manual_lamps"] == []


# --- changes outside Home Assistant ----------------------------------------------


async def test_dimmer_outside_home_assistant_is_manual(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    await lit_room(hass, light_calls, freezer)
    freezer.tick(timedelta(seconds=20))
    before = hass.states.get(CEILING).attributes["brightness"]
    await report(hass, CEILING, brightness=max(1, before - 60))
    assert attrs(hass)["manual_parts"] == {CEILING: ["brightness"]}


async def test_report_during_our_transition_is_not_manual(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    await lit_room(hass, light_calls, freezer)
    before = hass.states.get(CEILING).attributes["brightness"]
    await report(hass, CEILING, brightness=max(1, before - 60))
    assert attrs(hass)["manual_lamps"] == []


async def test_same_colour_in_another_mode_is_not_manual(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    await lit_room(hass, light_calls, freezer)
    freezer.tick(timedelta(seconds=20))
    kelvin = hass.states.get(CEILING).attributes["color_temp_kelvin"]
    await report(hass, CEILING, color_mode="xy", xy_color=kelvin_to_xy(kelvin))
    assert attrs(hass)["manual_lamps"] == []


async def test_detection_can_be_turned_off(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    await options(hass, setup, **{CONF_DETECT_OUTSIDE: False})
    await lit_room(hass, light_calls, freezer)
    freezer.tick(timedelta(seconds=20))
    before = hass.states.get(CEILING).attributes["brightness"]
    await report(hass, CEILING, brightness=max(1, before - 60))
    assert attrs(hass)["manual_lamps"] == []


# --- a lamp coming back on (power cut) --------------------------------------------


async def test_lamp_back_on_in_an_empty_room_goes_off(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    await report(hass, CEILING, STATE_UNAVAILABLE)
    freezer.tick(timedelta(minutes=5))
    await report(hass, CEILING, brightness=255)
    assert targets(light_calls["turn_off"]) == [CEILING]
    assert attrs(hass)["adopted_lamps"] == []


async def test_adopted_lamp_back_on_stays_adopted(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    await hass.services.async_call("light", "turn_on", {"entity_id": CEILING}, blocking=True)
    await hass.async_block_till_done()
    await echo(hass, light_calls["turn_on"])
    assert attrs(hass)["adopted_lamps"] == [CEILING]
    await report(hass, CEILING, STATE_UNAVAILABLE)
    await report(hass, CEILING, brightness=255)
    assert light_calls["turn_off"] == []
    assert attrs(hass)["adopted_lamps"] == [CEILING]


# --- switch-on commands completed -------------------------------------------------


async def test_switch_on_is_completed_in_one_command(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    await hass.services.async_call(
        "light", "turn_on", {"entity_id": CEILING}, blocking=True, context=Context()
    )
    await hass.async_block_till_done()
    sent = [c for c in light_calls["turn_on"] if CEILING in targets([c])]
    assert len(sent) == 1
    assert sent[0].data["brightness"] > 0
    assert sent[0].data["color_temp_kelvin"] > 4000
    assert attrs(hass)["adopted_lamps"] == [CEILING]


async def test_switch_on_of_two_lamps_is_split(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    await hass.services.async_call(
        "light", "turn_on", {"entity_id": [CEILING, FLOOR]}, blocking=True
    )
    await hass.async_block_till_done()
    assert sorted(targets(light_calls["turn_on"])) == [CEILING, FLOOR]
    assert all("brightness" in c.data for c in light_calls["turn_on"])
    assert len(light_calls["turn_on"]) == 2


async def test_switch_on_with_other_lights_keeps_them(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    hass.states.async_set("light.elsewhere", STATE_OFF, {"supported_color_modes": ["brightness"]})
    await hass.services.async_call(
        "light", "turn_on", {"entity_id": [CEILING, "light.elsewhere"]}, blocking=True
    )
    await hass.async_block_till_done()
    by_lamp = {tuple(targets([c])): c.data for c in light_calls["turn_on"]}
    assert "brightness" not in by_lamp[("light.elsewhere",)]
    assert by_lamp[(CEILING,)]["brightness"] > 0


async def test_completion_can_be_turned_off(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    await options(hass, setup, **{CONF_INTERCEPT: False})
    await hass.services.async_call("light", "turn_on", {"entity_id": CEILING}, blocking=True)
    await hass.async_block_till_done()
    plain = [c for c in light_calls["turn_on"] if "brightness" not in c.data]
    ours = [c for c in light_calls["turn_on"] if "brightness" in c.data]
    assert plain
    assert ours  # the controller still lights it right, in a second command


# --- intensity and adaptation -------------------------------------------------------


async def test_intensity_scales_the_room_at_once(hass: HomeAssistant, setup: MockConfigEntry):
    requested = float(hass.states.get(REQUESTED).state)
    await call(hass, "number", "set_value", INTENSITY, value=50)
    assert float(hass.states.get(REQUESTED).state) == pytest.approx(requested / 2, rel=0.05)
    assert attrs(hass)["intensity_pct"] == 50


async def test_colour_only_adaptation(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    await call(hass, "select", "select_option", ADAPTATION, option="color")
    await lit_room(hass, light_calls, freezer)
    assert hass.states.get(CEILING).attributes.get("brightness") is None
    await hass.services.async_call(
        "light", "turn_on", {"entity_id": CEILING, "brightness": 40}, blocking=True
    )
    await hass.async_block_till_done()
    assert attrs(hass)["manual_lamps"] == []


async def test_brightness_only_adaptation(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    await call(hass, "select", "select_option", ADAPTATION, option="brightness")
    freezer.tick(timedelta(seconds=10))
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    sent = [c.data for c in light_calls["turn_on"] if targets([c]) == [CEILING]]
    assert sent
    assert "color_temp_kelvin" not in sent[-1]


async def test_diagnostics_show_each_lamp(hass: HomeAssistant, setup: MockConfigEntry, light_calls):
    await hass.services.async_call(
        DOMAIN, "set_manual", {"entity_id": [CEILING], "parts": ["brightness"]}, blocking=True
    )
    diagnostics = await async_get_config_entry_diagnostics(hass, setup)
    assert diagnostics["lamps"][CEILING]["manual"] == ["brightness"]
    assert diagnostics["controls"][ROOM_ID]["adaptation"] == "both"
    assert diagnostics["commands"]["interceptor_ready"] is True
