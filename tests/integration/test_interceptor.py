"""Switch-on commands completed through Home Assistant's real light handler."""

from homeassistant.components.light import ColorMode, LightEntity
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    MockPlatform,
    mock_platform,
)

from custom_components.circadian_layers.const import (
    CONF_AREA,
    CONF_BEDTIME,
    CONF_LAMPS,
    CONF_LAYER,
    CONF_LUMENS,
    CONF_PROFILE,
    CONF_SURFACE,
    CONF_USAGE,
    CONF_WAKE_TIME,
    DOMAIN,
    SUBENTRY_ROOM,
)

CEILING = "light.ceiling"
LAMP = "light.lamp"
OTHER = "light.other"


class FakeLight(LightEntity):
    """A colour temperature lamp that records the options it was switched on with."""

    _attr_supported_color_modes = {ColorMode.COLOR_TEMP}  # noqa: RUF012
    _attr_color_mode = ColorMode.COLOR_TEMP
    _attr_min_color_temp_kelvin = 2200
    _attr_max_color_temp_kelvin = 6500
    _attr_should_poll = False

    def __init__(self, name: str) -> None:
        self._attr_name = name
        self._attr_unique_id = name
        self._attr_is_on = False
        self._attr_brightness = 255
        self._attr_color_temp_kelvin = 6500
        self.turn_ons: list[dict] = []

    async def async_turn_on(self, **kwargs) -> None:
        self.turn_ons.append(kwargs)
        self._attr_is_on = True
        self._attr_brightness = kwargs.get("brightness", self._attr_brightness)
        self._attr_color_temp_kelvin = kwargs.get("color_temp_kelvin", self._attr_color_temp_kelvin)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs) -> None:
        self._attr_is_on = False
        self.async_write_ha_state()


async def test_real_switch_on_is_completed(hass: HomeAssistant, freezer):
    await hass.config.async_set_time_zone("Europe/Paris")
    hass.config.latitude, hass.config.longitude = 48.85, 2.35
    freezer.move_to("2026-06-15 10:00:00+00:00")  # noon in Paris
    lights = {name: FakeLight(name) for name in ("Ceiling", "Lamp", "Other")}

    async def setup_platform(hass, config, add_entities, discovery_info=None):
        add_entities(list(lights.values()))

    mock_platform(hass, "test.light", MockPlatform(async_setup_platform=setup_platform))
    assert await async_setup_component(hass, "light", {"light": [{"platform": "test"}]})
    await hass.async_block_till_done()
    area = ar.async_get(hass).async_create("Living room")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Circadian Layers",
        options={CONF_BEDTIME: "22:30:00", CONF_WAKE_TIME: "07:00:00", CONF_PROFILE: "moderate"},
        subentries_data=[
            ConfigSubentryData(
                data={
                    CONF_AREA: area.id,
                    CONF_USAGE: "living",
                    CONF_SURFACE: 10,
                    CONF_LAMPS: {
                        CEILING: {CONF_LAYER: "ceiling", CONF_LUMENS: 806},
                        LAMP: {CONF_LAYER: "ambient", CONF_LUMENS: 806},
                    },
                },
                subentry_id="room",
                subentry_type=SUBENTRY_ROOM,
                title="Living room",
                unique_id=area.id,
            )
        ],
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    await hass.services.async_call(
        "light", "turn_on", {"entity_id": [CEILING, LAMP, OTHER]}, blocking=True
    )
    await hass.async_block_till_done()

    for name in ("Ceiling", "Lamp"):
        # One command, with the room's light: no flash, no second command.
        assert len(lights[name].turn_ons) == 1
        assert lights[name].turn_ons[0]["color_temp_kelvin"] == 5000
        assert lights[name].turn_ons[0]["brightness"] > 0
    assert lights["Other"].turn_ons == [{}]  # not a lamp of a room: left as it was
    assert hass.states.get(CEILING).attributes["color_temp_kelvin"] == 5000
