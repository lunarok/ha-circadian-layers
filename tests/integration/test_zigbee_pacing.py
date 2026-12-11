"""Pacing the commands for Zigbee networks: queue, transitions, groups, room offsets."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.circadian_layers import controller as controller_module
from custom_components.circadian_layers.const import (
    CONF_ADAPT_TRANSITION,
    CONF_COMMAND_INTERVAL,
    DOMAIN,
)
from custom_components.circadian_layers.diagnostics import async_get_config_entry_diagnostics
from custom_components.circadian_layers.lamps import detect_group
from tests.integration.common import CEILING, FLOOR, MOTION, ROOM_ID, SCENE, set_state
from tests.integration.test_controller import echo

GROUP_ATTRS = {
    "supported_color_modes": ["color_temp"],
    "min_color_temp_kelvin": 2200,
    "max_color_temp_kelvin": 6500,
    "supported_features": 32,
    "group_entities": ["light.spot_1", "light.spot_2"],
}


async def advance(hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: float) -> None:
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


def sent_to(calls, lamp: str) -> list[dict]:
    return [c.data for c in calls if c.data["entity_id"] == lamp]


async def drift(hass: HomeAssistant, lamp: str, brightness: int) -> None:
    """Make a lit lamp drift away from its target, then plan again."""
    state = hass.states.get(lamp)
    hass.states.async_set(lamp, STATE_ON, {**state.attributes, "brightness": brightness})
    await hass.async_block_till_done()


async def test_commands_are_spaced_across_rooms(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    hass.config_entries.async_update_entry(
        setup, options={**setup.options, CONF_COMMAND_INTERVAL: 300}
    )
    await hass.async_block_till_done()
    light_calls["turn_on"].clear()
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    assert len(light_calls["turn_on"]) == 1
    await advance(hass, freezer, 0.3)
    assert len(light_calls["turn_on"]) == 2


async def test_no_new_adaptation_while_the_transition_runs(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    await echo(hass, light_calls["turn_on"])
    await advance(hass, freezer, 2)
    coordinator = setup.runtime_data

    await drift(hass, CEILING, 20)
    coordinator.async_recompute()
    await hass.async_block_till_done()
    first = sent_to(light_calls["turn_on"], CEILING)
    assert len(first) == 1
    assert first[0]["transition"] == 30  # household default

    await advance(hass, freezer, 10)
    await drift(hass, CEILING, 21)
    coordinator.async_recompute()
    await hass.async_block_till_done()
    assert len(sent_to(light_calls["turn_on"], CEILING)) == 1  # still in its transition

    await advance(hass, freezer, 25)
    await drift(hass, CEILING, 22)
    coordinator.async_recompute()
    await hass.async_block_till_done()
    assert len(sent_to(light_calls["turn_on"], CEILING)) == 2


async def test_a_scene_does_not_wait_for_the_transition(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    await echo(hass, light_calls["turn_on"])
    await advance(hass, freezer, 2)
    await drift(hass, CEILING, 20)
    setup.runtime_data.async_recompute()
    await hass.async_block_till_done()
    light_calls["turn_on"].clear()
    await hass.services.async_call(
        "select", "select_option", {"entity_id": SCENE, "option": "cleaning"}, blocking=True
    )
    await hass.async_block_till_done()
    calls = sent_to(light_calls["turn_on"], CEILING)
    assert calls
    assert calls[0]["transition"] == 1.0


async def test_adaptation_setting_changes_the_transition(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    hass.config_entries.async_update_entry(
        setup, options={**setup.options, CONF_ADAPT_TRANSITION: 45}
    )
    await hass.async_block_till_done()
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    await echo(hass, light_calls["turn_on"])
    await advance(hass, freezer, 2)
    await drift(hass, CEILING, 20)
    setup.runtime_data.async_recompute()
    await hass.async_block_till_done()
    assert sent_to(light_calls["turn_on"], CEILING)[0]["transition"] == 45


async def test_group_gets_only_what_changed(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    hass.states.async_set(CEILING, STATE_OFF, GROUP_ATTRS)
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    await advance(hass, freezer, 1)
    await echo(hass, light_calls["turn_on"])
    await advance(hass, freezer, 2)
    await drift(hass, CEILING, 20)
    setup.runtime_data.async_recompute()
    await hass.async_block_till_done()
    await advance(hass, freezer, 60)
    calls = sent_to(light_calls["turn_on"], CEILING)
    assert calls
    assert all("color_temp_kelvin" not in c for c in calls)


async def test_group_split_colour_is_cancelled_by_switching_off(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls, freezer: FrozenDateTimeFactory
):
    hass.states.async_set(CEILING, STATE_OFF, GROUP_ATTRS)
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    assert len(sent_to(light_calls["turn_on"], CEILING)) == 1
    hass.states.async_set(CEILING, STATE_ON, GROUP_ATTRS)
    await hass.services.async_call(DOMAIN, "reset_manual", {}, blocking=True)
    setup.runtime_data.lit.discard(ROOM_ID)
    controller = setup.runtime_data.controller
    controller._switch_off([lamp for lamp in setup.runtime_data.rooms[ROOM_ID].room.lamps])
    await hass.async_block_till_done()
    await advance(hass, freezer, 5)
    assert len(sent_to(light_calls["turn_on"], CEILING)) == 1  # the colour never went out
    assert sent_to(light_calls["turn_off"], CEILING)


async def test_group_device_model_is_recognised(hass: HomeAssistant, setup: MockConfigEntry):
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=setup.entry_id, identifiers={("mqtt", "group_1")}, model="Group"
    )
    er.async_get(hass).async_get_or_create(
        "light", "mqtt", "group_1", device_id=device.id, suggested_object_id="kitchen_spots"
    )
    assert detect_group(hass, "light.kitchen_spots")
    assert not detect_group(hass, FLOOR)


async def test_rooms_get_stable_offsets(hass: HomeAssistant, setup: MockConfigEntry, monkeypatch):
    monkeypatch.setattr(controller_module, "STAGGER_SPREAD", 45.0)
    stagger = setup.runtime_data.controller._stagger
    assert stagger("room_a") == stagger("room_a")
    offsets = {stagger(f"room_{i}") for i in range(10)}
    assert len(offsets) > 5
    assert all(0 <= offset < 45 for offset in offsets)


async def test_adaptation_waits_for_the_room_offset(
    hass: HomeAssistant,
    setup: MockConfigEntry,
    light_calls,
    freezer: FrozenDateTimeFactory,
    monkeypatch,
):
    monkeypatch.setattr(controller_module, "STAGGER_SPREAD", 45.0)
    offset = setup.runtime_data.controller._stagger(ROOM_ID)
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    assert sent_to(light_calls["turn_on"], CEILING)  # switching on is never delayed
    await echo(hass, light_calls["turn_on"])
    await advance(hass, freezer, 2)
    await drift(hass, CEILING, 20)
    setup.runtime_data.async_recompute()
    await hass.async_block_till_done()
    assert not sent_to(light_calls["turn_on"], CEILING)
    await advance(hass, freezer, offset + 0.1)
    assert sent_to(light_calls["turn_on"], CEILING)


async def test_diagnostics_show_the_queue(hass: HomeAssistant, setup: MockConfigEntry, light_calls):
    hass.states.async_set(CEILING, STATE_OFF, GROUP_ATTRS)
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    diagnostics = await async_get_config_entry_diagnostics(hass, setup)
    commands = diagnostics["commands"]
    assert commands["groups"] == [CEILING]
    assert commands["sent"] >= 2
    assert commands["peak_burst_10s"] >= 2
    assert commands["refused"] == 0
    assert ROOM_ID in commands["room_offsets_s"]
