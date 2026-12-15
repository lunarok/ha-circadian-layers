"""Rooms of one open space: dim light next to an occupied room, shared sensor held."""

from datetime import timedelta
from types import MappingProxyType

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigSubentry
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.circadian_layers.const import (
    CONF_AREA,
    CONF_ILLUMINANCE_SENSOR,
    CONF_LAMPS,
    CONF_LAYER,
    CONF_LINKED_ROOMS,
    CONF_LUMENS,
    CONF_USAGE,
    SUBENTRY_ROOM,
)
from tests.integration.common import CEILING, DECISION, LUX, MOTION, ROOM_ID, set_state
from tests.integration.test_controller import echo, targets, tick

TABLE_LAMP = "light.table"
TABLE_DECISION = "sensor.table_circadian_layers_decision"


async def add_table(hass: HomeAssistant, entry: MockConfigEntry, **extra) -> None:
    area = ar.async_get(hass).async_create("Table")
    hass.states.async_set(TABLE_LAMP, STATE_OFF, {"supported_color_modes": ["brightness"]})
    hass.config_entries.async_add_subentry(
        entry,
        ConfigSubentry(
            data=MappingProxyType(
                {
                    CONF_AREA: area.id,
                    CONF_USAGE: "living",
                    CONF_LINKED_ROOMS: [ROOM_ID],
                    CONF_LAMPS: {TABLE_LAMP: {CONF_LAYER: "ambient", CONF_LUMENS: 400}},
                    **extra,
                }
            ),
            subentry_type=SUBENTRY_ROOM,
            title="Table",
            unique_id=area.id,
        ),
    )
    await hass.async_block_till_done()


async def test_dim_light_next_to_an_occupied_linked_room(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    await add_table(hass, setup)
    assert hass.states.get(TABLE_DECISION).state == "no_presence"
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    await hass.async_block_till_done()
    assert hass.states.get(TABLE_DECISION).state == "linked_room"
    assert TABLE_LAMP in targets(light_calls["turn_on"])
    assert hass.states.get(TABLE_DECISION).attributes["lamps"][TABLE_LAMP]["level_pct"] > 0
    await echo(hass, light_calls["turn_on"])
    # The living room empties: the table goes off with it.
    freezer.tick(timedelta(seconds=30))
    await set_state(hass, MOTION, STATE_OFF, device_class="motion")
    await tick(hass, freezer, 6)
    assert hass.states.get(TABLE_DECISION).state == "no_presence"
    assert TABLE_LAMP in targets(light_calls["turn_off"])


async def test_linked_room_lamps_do_not_count_as_daylight(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    # Table reads the living room's sensor (its own sensor here, shared).
    await add_table(hass, setup, **{CONF_ILLUMINANCE_SENSOR: LUX})
    await set_state(hass, LUX, "10", device_class="illuminance")
    await set_state(hass, CEILING, STATE_ON, supported_color_modes=["color_temp"])
    await set_state(hass, LUX, "300", device_class="illuminance")
    attrs = hass.states.get(TABLE_DECISION).attributes
    assert attrs["measured_lux"] == 10
    assert attrs["measured_lux_source"]["held"] is True
    # The living room's own decision reads the sensor as it is.
    assert hass.states.get(DECISION).attributes["measured_lux"] == 300


async def test_glow_uses_task_before_ceiling_in_the_evening(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    # A linked room without Ambient lamps: in the evening its Task lamps glow first.
    spot, strip = "light.table_spot", "light.table_strip"
    for lamp in (spot, strip):
        hass.states.async_set(lamp, STATE_OFF, {"supported_color_modes": ["brightness"]})
    await add_table(
        hass,
        setup,
        **{
            CONF_LAMPS: {
                spot: {CONF_LAYER: "ceiling", CONF_LUMENS: 400},
                strip: {CONF_LAYER: "task", CONF_LUMENS: 400},
            }
        },
    )
    freezer.move_to("2026-06-15 20:15:00+00:00")  # 22:15 in Paris, bedtime 22:30
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    await hass.async_block_till_done()
    assert hass.states.get(TABLE_DECISION).state == "linked_room"
    lamps = hass.states.get(TABLE_DECISION).attributes["lamps"]
    assert lamps[strip]["level_pct"] > 0
    assert lamps[strip]["lumens"] > lamps[spot]["lumens"]
    assert strip in targets(light_calls["turn_on"])
