"""Feedback of December 2026: on/off lamps, unavailable lamps, not-allowed cause, categories."""

from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.circadian_layers.const import (
    CONF_ALLOW_ENTITY,
    CONF_ALLOWED_FROM,
    CONF_ALLOWED_UNTIL,
)
from tests.integration.common import (
    AUTOMATION,
    CEILING,
    DECISION,
    FLOOR,
    MOTION,
    PRESENCE,
    REQUESTED,
    SCENE,
    TARGET,
    set_state,
    update_lamp,
)
from tests.integration.test_controller import targets
from tests.integration.test_v1_finish import update_room

ALLOW = "input_boolean.morning_done"


async def test_entity_categories(hass: HomeAssistant, setup: MockConfigEntry):
    registry = er.async_get(hass)

    def category(entity_id: str) -> EntityCategory | None:
        entry = registry.async_get(entity_id)
        assert entry is not None, entity_id
        return entry.entity_category

    for entity_id in (DECISION, TARGET, REQUESTED, PRESENCE):
        assert category(entity_id) is EntityCategory.DIAGNOSTIC
    assert category(AUTOMATION) is EntityCategory.CONFIG
    assert category(SCENE) is None


async def test_unavailable_lamp_is_left_out(hass: HomeAssistant, setup: MockConfigEntry):
    before = hass.states.get(DECISION).attributes["lamps"]
    assert before[FLOOR]["lumens"] > 0
    await set_state(hass, FLOOR, STATE_UNAVAILABLE, supported_color_modes=["brightness"])
    attrs = hass.states.get(DECISION).attributes
    assert attrs["unavailable_lamps"] == [FLOOR]
    assert attrs["lamps"][FLOOR]["lumens"] == 0
    # It comes back: planned again.
    await set_state(hass, FLOOR, STATE_OFF, supported_color_modes=["brightness"])
    attrs = hass.states.get(DECISION).attributes
    assert attrs["unavailable_lamps"] == []
    assert attrs["lamps"][FLOOR]["lumens"] > 0


async def test_on_off_lamp_gets_no_brightness(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    await set_state(hass, FLOOR, STATE_OFF, supported_color_modes=["onoff"])
    # Ceiling alone cannot reach the target: the on/off lamp makes up the difference.
    await update_lamp(hass, setup, CEILING, lumens=50)
    await update_lamp(hass, setup, FLOOR, onoff_threshold=1)
    attrs = hass.states.get(DECISION).attributes
    assert attrs["lamps"][FLOOR]["kind"] == "onoff"
    assert attrs["lamps"][FLOOR]["level_pct"] == 100
    assert attrs["lamps"][CEILING]["kind"] == "color_temp"
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    calls = [call for call in light_calls["turn_on"] if call.data["entity_id"] == FLOOR]
    assert calls
    for call in calls:
        assert set(call.data) == {"entity_id"}


async def test_brightness_only_lamp_gets_no_colour(
    hass: HomeAssistant, setup: MockConfigEntry, light_calls
):
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    assert FLOOR in targets(light_calls["turn_on"])
    for call in light_calls["turn_on"]:
        if call.data["entity_id"] == FLOOR:
            assert "brightness" in call.data
            assert "color_temp_kelvin" not in call.data
            assert "xy_color" not in call.data


async def test_lamp_count_multiplies_lumens(hass: HomeAssistant, setup: MockConfigEntry):
    coordinator = setup.runtime_data
    single = next(lamp for lamp in coordinator.rooms[next(iter(coordinator.rooms))].room.lamps)
    await update_lamp(hass, setup, single.lamp_id, lamp_count=3)
    coordinator = setup.runtime_data
    room = coordinator.rooms[next(iter(coordinator.rooms))].room
    lamp = next(lamp for lamp in room.lamps if lamp.lamp_id == single.lamp_id)
    assert lamp.max_lumens == single.max_lumens * 3


async def test_not_allowed_by_schedule(hass: HomeAssistant, setup: MockConfigEntry):
    await update_room(
        hass, setup, **{CONF_ALLOWED_FROM: "18:00:00", CONF_ALLOWED_UNTIL: "08:00:00"}
    )
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    state = hass.states.get(DECISION)
    assert state.state == "not_allowed"
    assert state.attributes["not_allowed_by"] == "schedule"


async def test_not_allowed_by_entity(hass: HomeAssistant, setup: MockConfigEntry):
    hass.states.async_set(ALLOW, STATE_OFF)
    await update_room(hass, setup, **{CONF_ALLOW_ENTITY: ALLOW})
    await set_state(hass, MOTION, STATE_ON, device_class="motion")
    assert hass.states.get(DECISION).attributes["not_allowed_by"] == "allow_entity"
    await set_state(hass, ALLOW, STATE_ON)
    assert hass.states.get(DECISION).attributes["not_allowed_by"] is None
