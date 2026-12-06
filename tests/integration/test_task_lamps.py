"""Task lamps are not switched on by presence."""

from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from tests.integration.common import (
    CEILING,
    DECISION,
    FLOOR,
    MOTION,
    SCENE,
    call,
    set_state,
    update_lamp,
)
from tests.integration.test_controller import echo, targets


async def test_presence_leaves_task_lamps_off(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    await update_lamp(hass, setup, FLOOR, layer="task")
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    assert targets(light_calls["turn_on"]) == [CEILING]
    planned = hass.states.get(DECISION).attributes["lamps"]
    assert planned[CEILING]["level_pct"] > 0
    assert planned[FLOOR]["level_pct"] == 0


async def test_task_lamp_switched_on_follows_the_room(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    await update_lamp(hass, setup, FLOOR, layer="task")
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    await echo(hass, light_calls["turn_on"])
    await hass.services.async_call("light", "turn_on", {"entity_id": FLOOR}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(DECISION).attributes["adopted_lamps"] == [FLOOR]
    ours = [
        c for c in light_calls["turn_on"] if c.data["entity_id"] == FLOOR and "brightness" in c.data
    ]
    assert ours[-1].data["brightness"] > 0
    assert hass.states.get(DECISION).attributes["lamps"][FLOOR]["level_pct"] > 0


async def test_work_scene_switches_task_lamps_on(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    await update_lamp(hass, setup, FLOOR, layer="task")
    await call(hass, "select", "select_option", SCENE, option="work")
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    assert set(targets(light_calls["turn_on"])) == {CEILING, FLOOR}
