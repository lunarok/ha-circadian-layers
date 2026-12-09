"""Lamps whose colour lights a separate accent source get colour temperature only."""

from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.circadian_layers.const import CONF_PREFER_RED, CONF_WHITE_ONLY
from custom_components.circadian_layers.engine.apply import LampCapabilities, lamp_command
from custom_components.circadian_layers.lamps import has_separate_colour_light
from tests.integration.common import CEILING, LUX, MOTION, SLEEP, call, set_state, update_lamp

RING = {"supported_color_modes": ["color_temp", "xy"], "min_color_temp_kelvin": 2700}


def test_white_only_capabilities_clamp_to_the_warmest_white():
    caps = LampCapabilities.from_modes(["color_temp", "xy"], 2700, 6500)
    assert lamp_command(0.5, 2200, caps).xy is not None  # a colour below its range
    white = caps.white_only()
    command = lamp_command(0.5, 2200, white)
    assert command.xy is None
    assert command.kelvin == 2700
    assert lamp_command(0.5, 2200, white, red=True).xy is None
    # Without colour temperature there is nothing else to use: left as it is.
    colour = LampCapabilities.from_modes(["xy"])
    assert colour.white_only() is colour


async def test_white_only_lamp_gets_no_colour(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    hass.states.async_set(CEILING, STATE_OFF, RING)
    await update_lamp(
        hass, setup, CEILING, **{CONF_PREFER_RED: True, CONF_WHITE_ONLY: True, "layer": "night"}
    )
    await call(hass, "switch", "turn_on", SLEEP)
    await set_state(hass, LUX, "0", device_class="illuminance")  # dark night
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    calls = {c.data["entity_id"]: c.data for c in light_calls["turn_on"]}
    assert "xy_color" not in calls[CEILING]
    assert calls[CEILING]["color_temp_kelvin"] == 2700


async def test_known_accent_makers_are_detected(hass: HomeAssistant):
    config_entry = MockConfigEntry(domain="mqtt")
    config_entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=config_entry.entry_id,
        identifiers={("mqtt", "awox_ceiling")},
        manufacturer="AwoX",
        model="LED RGB & brightness",
    )
    entry = er.async_get(hass).async_get_or_create(
        "light", "mqtt", "awox_ceiling", device_id=device.id
    )
    hass.states.async_set(entry.entity_id, STATE_OFF, RING)
    assert has_separate_colour_light(hass, entry.entity_id)
    # The same maker without colour temperature: nothing to fall back on.
    hass.states.async_set(entry.entity_id, STATE_OFF, {"supported_color_modes": ["xy"]})
    assert not has_separate_colour_light(hass, entry.entity_id)
    hass.states.async_set(CEILING, STATE_OFF, RING)
    assert not has_separate_colour_light(hass, CEILING)
