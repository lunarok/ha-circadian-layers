"""Authorisation window and entity, red at night, state kept across restarts."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.circadian_layers.const import (
    CONF_ALLOW_ENTITY,
    CONF_ALLOWED_FROM,
    CONF_ALLOWED_UNTIL,
    CONF_PREFER_RED,
    DOMAIN,
)
from custom_components.circadian_layers.engine.apply import NIGHT_RED_XY
from tests.integration.common import (
    CEILING,
    DECISION,
    FLOOR,
    LUX,
    MOTION,
    ROOM_ID,
    SLEEP,
    call,
    set_state,
    update_lamp,
)
from tests.integration.test_controller import echo, targets, tick

ALLOW = "input_boolean.morning_done"


async def update_room(hass: HomeAssistant, entry: MockConfigEntry, **changes) -> None:
    subentry = entry.subentries[ROOM_ID]
    hass.config_entries.async_update_subentry(entry, subentry, data={**subentry.data, **changes})
    await hass.async_block_till_done()


async def test_outside_the_window_presence_does_not_light(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    # It is noon in Paris.
    await update_room(
        hass, setup, **{CONF_ALLOWED_FROM: "18:00:00", CONF_ALLOWED_UNTIL: "08:00:00"}
    )
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    assert hass.states.get(DECISION).state == "not_allowed"
    assert light_calls["turn_on"] == []


async def test_inside_the_window_presence_lights(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    await update_room(
        hass, setup, **{CONF_ALLOWED_FROM: "11:00:00", CONF_ALLOWED_UNTIL: "13:00:00"}
    )
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    assert hass.states.get(DECISION).state == "light_needed"


async def test_entity_must_be_on(hass: HomeAssistant, setup: MockConfigEntry, light_calls):
    hass.states.async_set(ALLOW, STATE_OFF)
    await update_room(hass, setup, **{CONF_ALLOW_ENTITY: ALLOW})
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    assert hass.states.get(DECISION).state == "not_allowed"
    await set_state(hass, ALLOW, STATE_ON)
    assert hass.states.get(DECISION).state == "light_needed"
    assert sorted(targets(light_calls["turn_on"])) == [CEILING, FLOOR]


async def test_lit_room_stays_lit_when_the_window_ends(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    await update_room(
        hass, setup, **{CONF_ALLOWED_FROM: "11:00:00", CONF_ALLOWED_UNTIL: "12:05:00"}
    )
    freezer.tick(timedelta(seconds=10))
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    await echo(hass, light_calls["turn_on"])
    await tick(hass, freezer, 10)
    assert hass.states.get(DECISION).state == "not_allowed"
    assert light_calls["turn_off"] == []


async def test_red_at_night_on_colour_lamps(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    hass.states.async_set(
        CEILING,
        STATE_OFF,
        {"supported_color_modes": ["color_temp", "xy"], "min_color_temp_kelvin": 2700},
    )
    await update_lamp(hass, setup, CEILING, **{CONF_PREFER_RED: True, "layer": "night"})
    await call(hass, "switch", "turn_on", SLEEP)
    await set_state(hass, LUX, "0", device_class="illuminance")  # dark night
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    calls = {c.data["entity_id"]: c.data for c in light_calls["turn_on"]}
    assert calls[CEILING]["xy_color"] == NIGHT_RED_XY


async def test_state_survives_a_restart(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    freezer.tick(timedelta(seconds=10))
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    await echo(hass, light_calls["turn_on"])
    await hass.services.async_call(
        "light", "turn_on", {"entity_id": FLOOR, "brightness": 10}, blocking=True
    )
    await hass.services.async_call(DOMAIN, "bedtime", {"at": "23:00:00"}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(DECISION).attributes["manual_lamps"] == [FLOOR]

    assert await hass.config_entries.async_reload(setup.entry_id)
    await hass.async_block_till_done()
    coordinator = setup.runtime_data
    assert hass.states.get(DECISION).attributes["manual_lamps"] == [FLOOR]
    assert ROOM_ID in coordinator.lit
    assert coordinator._sleep_at is not None
    assert hass.states.get(SLEEP).state == STATE_OFF


async def test_groups_get_brightness_then_colour(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    # A Zigbee2MQTT group: its lamps flash when both come in one command, and
    # two broadcasts at once overload the coordinator.
    hass.states.async_set(
        CEILING,
        STATE_OFF,
        {
            "supported_color_modes": ["color_temp"],
            "min_color_temp_kelvin": 2200,
            "max_color_temp_kelvin": 6500,
            "supported_features": 32,
            "group_entities": ["light.spot_1", "light.spot_2"],
        },
    )
    # No reload: the group is recognised from its current state.
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    ceiling = [c.data for c in light_calls["turn_on"] if c.data["entity_id"] == CEILING]
    assert len(ceiling) == 1
    assert "brightness" in ceiling[0]
    assert "color_temp_kelvin" not in ceiling[0]
    await tick(hass, freezer, 1 / 60)  # the colour waits for the brightness
    ceiling = [c.data for c in light_calls["turn_on"] if c.data["entity_id"] == CEILING]
    assert len(ceiling) == 2
    assert "color_temp_kelvin" in ceiling[1]
    assert "brightness" not in ceiling[1]
    assert ceiling[0]["transition"] == ceiling[1]["transition"] == 0.5


async def test_group_option_can_be_turned_off(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    hass.states.async_set(
        CEILING,
        STATE_OFF,
        {"supported_color_modes": ["color_temp"], "group_entities": ["light.a", "light.b"]},
    )
    await update_lamp(hass, setup, CEILING, separate_commands=False)
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    ceiling = [c.data for c in light_calls["turn_on"] if c.data["entity_id"] == CEILING]
    assert len(ceiling) == 1
    assert {"brightness", "color_temp_kelvin"} <= set(ceiling[0])


async def test_evening_level_scales_the_evening_target(hass: HomeAssistant, setup: MockConfigEntry):
    before = setup.runtime_data.rooms[ROOM_ID].room.targets
    await update_room(hass, setup, evening_level=50)
    after = setup.runtime_data.rooms[ROOM_ID].room.targets
    assert after.evening == before.evening / 2
    assert after.day == before.day
