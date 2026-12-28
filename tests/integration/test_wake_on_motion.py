"""Wake on first motion, and bedtime and wake time per room."""

import copy
from datetime import timedelta

import pytest
from homeassistant.config_entries import ConfigSubentry
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_capture_events, async_mock_service

from custom_components.circadian_layers.const import (
    CONF_BEDTIME_ENTITY,
    CONF_PERIOD_SETTINGS,
    CONF_WAKE_ENTITY,
    CONF_WAKE_MAX_DELAY,
    CONF_WAKE_ON_MOTION,
    CONF_WAKE_TIME,
    DOMAIN,
    EVENT_ROOM_AWAKE,
)
from custom_components.circadian_layers.coordinator import runtime_store
from custom_components.circadian_layers.repairs import async_check_issues
from tests.integration.common import DECISION, LUX, MOTION, ROOM_ID, set_state
from tests.integration.test_period_settings import MODE, MODE_LINE, OPTIONS, move, options

ROOM_PHASE = "sensor.living_room_circadian_layers_circadian_phase"
WAKE = "input_datetime.wake"
BED = "input_datetime.bed"
# Paris is at UTC+2; household bedtime 22:30, wake time 07:00.
NIGHT = "2026-06-15 21:00:00+00:00"
BEFORE_WAKE = "2026-06-16 04:59:00+00:00"
AFTER_WAKE = "2026-06-16 05:01:00+00:00"


@pytest.fixture
def select_calls(hass: HomeAssistant) -> list:
    hass.states.async_set(MODE, "general_model", {"options": OPTIONS})
    return async_mock_service(hass, "select", "select_option")


async def change_room(hass: HomeAssistant, entry, **changes) -> None:
    subentry = entry.subentries[ROOM_ID]
    hass.config_entries.async_update_subentry(entry, subentry, data={**subentry.data, **changes})
    await hass.async_block_till_done()


async def change_household(hass: HomeAssistant, entry, **changes) -> None:
    hass.config_entries.async_update_entry(entry, options={**entry.options, **changes})
    await hass.async_block_till_done()


async def motion(hass: HomeAssistant, state: str) -> None:
    await set_state(hass, MOTION, state, device_class="motion")


def attribute(hass: HomeAssistant, name: str):
    return hass.states.get(ROOM_PHASE).attributes[name]


@pytest.fixture
async def bedroom(hass, setup, select_calls, light_calls, freezer):
    """The room with the option and a radar mode, at night, someone still in it."""
    await change_room(hass, setup, **{CONF_WAKE_ON_MOTION: True, CONF_PERIOD_SETTINGS: MODE_LINE})
    await move(hass, freezer, NIGHT)
    await move(hass, freezer, timedelta(seconds=31))
    select_calls.clear()
    return setup


async def elsewhere(entry) -> None:
    """Someone is up in another room: the household's night is over."""
    coordinator = entry.runtime_data
    coordinator._seen(dt_util.utcnow())
    coordinator.async_recompute()


async def test_without_the_option_nothing_changes(hass, setup, select_calls, light_calls, freezer):
    await change_room(hass, setup, **{CONF_PERIOD_SETTINGS: MODE_LINE})
    await move(hass, freezer, NIGHT)
    await move(hass, freezer, timedelta(seconds=31))
    await motion(hass, STATE_ON)  # stays on: nobody "moves" after the wake time
    light_calls["turn_on"].clear()
    select_calls.clear()
    await move(hass, freezer, AFTER_WAKE)
    assert options(select_calls) == [(MODE, "general_model")]
    assert hass.states.get(DECISION).state == "light_needed"
    assert attribute(hass, "wake_pending") is False


async def test_presence_alone_does_not_light(hass, bedroom, select_calls, light_calls, freezer):
    events = async_capture_events(hass, EVENT_ROOM_AWAKE)
    # A detection that started before the wake time, in a room not lit yet.
    await move(hass, freezer, BEFORE_WAKE)
    await set_state(hass, LUX, "500", device_class="illuminance")
    await motion(hass, STATE_ON)
    light_calls["turn_on"].clear()
    await move(hass, freezer, AFTER_WAKE)
    await set_state(hass, LUX, "0", device_class="illuminance")
    await elsewhere(bedroom)
    await hass.async_block_till_done()
    assert hass.states.get(ROOM_PHASE).state == "morning"  # out of the night for the light
    assert attribute(hass, "wake_pending") is True
    assert hass.states.get(DECISION).state == "waiting_motion"
    assert select_calls == []
    assert light_calls["turn_on"] == []

    # The first new detection wakes the room.
    await motion(hass, STATE_OFF)
    assert hass.states.get(DECISION).state == "waiting_motion"
    await motion(hass, STATE_ON)
    assert attribute(hass, "wake_pending") is False
    assert hass.states.get(DECISION).state == "light_needed"
    assert options(select_calls) == [(MODE, "general_model")]
    assert light_calls["turn_on"]
    assert len(events) == 1
    assert events[0].data["room"] == "Living room"
    assert events[0].data["cause"] == "motion"
    assert events[0].data["at"].startswith("2026-06-16T07:01")
    # Sent once more, as at every switch.
    await move(hass, freezer, timedelta(seconds=31))
    assert options(select_calls) == [(MODE, "general_model")] * 2


async def test_max_delay(hass, bedroom, select_calls, freezer):
    await change_room(hass, bedroom, **{CONF_WAKE_MAX_DELAY: 1})
    events = async_capture_events(hass, EVENT_ROOM_AWAKE)
    await move(hass, freezer, AFTER_WAKE)
    await move(hass, freezer, timedelta(minutes=50))
    assert select_calls == []
    await move(hass, freezer, timedelta(minutes=10))
    assert options(select_calls) == [(MODE, "general_model")]
    assert [event.data["cause"] for event in events] == ["max_delay"]
    assert hass.states.get(ROOM_PHASE).state != "night"
    await move(hass, freezer, timedelta(minutes=10))
    assert len(events) == 1


async def test_restart_while_waiting(hass, bedroom, select_calls, light_calls, freezer):
    await move(hass, freezer, AFTER_WAKE)
    assert attribute(hass, "wake_pending") is True
    assert await hass.config_entries.async_unload(bedroom.entry_id)
    await hass.async_block_till_done()
    hass.states.async_set(MOTION, STATE_UNAVAILABLE)
    light_calls["turn_on"].clear()
    assert await hass.config_entries.async_setup(bedroom.entry_id)
    await hass.async_block_till_done()
    # The radar comes back already on: not a new motion.
    await motion(hass, STATE_ON)
    await move(hass, freezer, timedelta(minutes=1))
    assert attribute(hass, "wake_pending") is True
    assert select_calls == []
    assert light_calls["turn_on"] == []


async def test_room_lit_in_the_night_keeps_its_night_light(hass, bedroom, freezer):
    await move(hass, freezer, BEFORE_WAKE)
    await motion(hass, STATE_ON)
    assert ROOM_ID in bedroom.runtime_data.lit
    before = bedroom.runtime_data.data.rooms[ROOM_ID].plan.target
    await move(hass, freezer, AFTER_WAKE)
    state = bedroom.runtime_data.data.rooms[ROOM_ID]
    assert state.timing.wake_pending
    assert ROOM_ID in bedroom.runtime_data.lit
    assert state.plan.target == before


async def test_enabled_during_the_day(hass, setup, select_calls):
    await change_room(hass, setup, **{CONF_WAKE_ON_MOTION: True, CONF_PERIOD_SETTINGS: MODE_LINE})
    assert attribute(hass, "wake_pending") is False
    assert options(select_calls) == [(MODE, "general_model")]


async def test_option_without_period_settings(hass, setup, freezer):
    await change_room(hass, setup, **{CONF_WAKE_ON_MOTION: True})
    await move(hass, freezer, NIGHT)
    await move(hass, freezer, AFTER_WAKE)
    assert attribute(hass, "wake_pending") is True
    await motion(hass, STATE_ON)
    assert attribute(hass, "wake_pending") is False


async def test_room_wake_time(hass, setup, select_calls, freezer):
    """The room wakes up at its own time, another one at the household's."""
    data = copy.deepcopy(dict(setup.subentries[ROOM_ID].data))
    data |= {"area": "other", CONF_PERIOD_SETTINGS: {}, "lamps": {}}
    hass.config_entries.async_add_subentry(
        setup,
        ConfigSubentry(
            data=data,
            subentry_id="other",
            subentry_type="room",
            title="Other",
            unique_id="other",
        ),
    )
    await change_room(hass, setup, **{CONF_WAKE_TIME: "09:00:00", CONF_PERIOD_SETTINGS: MODE_LINE})
    await move(hass, freezer, NIGHT)
    await move(hass, freezer, timedelta(seconds=31))
    select_calls.clear()

    def phases() -> list[str]:
        rooms = setup.runtime_data.data.rooms
        return [rooms[room].timing.clock.phase.value for room in (ROOM_ID, "other")]

    await move(hass, freezer, AFTER_WAKE)
    await motion(hass, STATE_ON)
    assert phases() == ["night", "morning"]
    assert select_calls == []
    await move(hass, freezer, "2026-06-16 07:01:00+00:00")
    assert phases()[0] != "night"
    assert options(select_calls)[0] == (MODE, "general_model")


async def test_an_earlier_room_leaves_sleep_mode(hass, setup, freezer):
    await change_room(hass, setup, **{CONF_WAKE_TIME: "06:00:00"})
    await move(hass, freezer, NIGHT)
    setup.runtime_data.sleep_mode = True
    await move(hass, freezer, "2026-06-16 04:01:00+00:00")
    assert hass.states.get(ROOM_PHASE).state == "night"
    await motion(hass, STATE_ON)
    assert hass.states.get(ROOM_PHASE).state == "morning"
    assert setup.runtime_data.sleep_mode  # the household still sleeps


async def test_entities_are_followed(hass, setup):
    hass.states.async_set(WAKE, "06:30:00")
    hass.states.async_set(BED, "21:15:00")
    await change_household(hass, setup, **{CONF_WAKE_ENTITY: WAKE})
    await change_room(hass, setup, **{CONF_BEDTIME_ENTITY: BED})
    assert (attribute(hass, "bedtime"), attribute(hass, "wake_time")) == ("21:15:00", "06:30:00")
    await set_state(hass, WAKE, "08:00:00")
    await set_state(hass, BED, "23:45:00")
    assert (attribute(hass, "bedtime"), attribute(hass, "wake_time")) == ("23:45:00", "08:00:00")


async def test_unavailable_entity(hass, setup, freezer):
    hass.states.async_set(WAKE, "09:00:00")
    await change_room(hass, setup, **{CONF_WAKE_ENTITY: WAKE})
    assert attribute(hass, "wake_time") == "09:00:00"
    await set_state(hass, WAKE, STATE_UNAVAILABLE)
    assert attribute(hass, "wake_time") == "07:00:00"

    issue = (DOMAIN, f"time_entity_unavailable_{WAKE}")
    async_check_issues(hass, setup.runtime_data)
    assert issue not in ir.async_get(hass).issues
    await move(hass, freezer, timedelta(minutes=61))
    async_check_issues(hass, setup.runtime_data)
    assert issue in ir.async_get(hass).issues
    await set_state(hass, WAKE, "09:00:00")
    async_check_issues(hass, setup.runtime_data)
    assert issue not in ir.async_get(hass).issues

    hass.states.async_remove(WAKE)
    async_check_issues(hass, setup.runtime_data)
    assert (DOMAIN, f"wake_entity_missing_{WAKE}") in ir.async_get(hass).issues


async def test_entity_late_at_start_up(hass, setup, freezer):
    """The time known before the restart holds while the entity's integration loads."""
    hass.states.async_set(WAKE, "09:00:00")
    await change_room(hass, setup, **{CONF_WAKE_ENTITY: WAKE})
    assert await hass.config_entries.async_unload(setup.entry_id)
    hass.states.async_remove(WAKE)
    assert await hass.config_entries.async_setup(setup.entry_id)
    await hass.async_block_till_done()
    assert attribute(hass, "wake_time") == "09:00:00"
    await move(hass, freezer, timedelta(minutes=6))
    assert attribute(hass, "wake_time") == "07:00:00"


async def test_next_alarm_moving_to_the_next_day(hass, setup, freezer):
    hass.states.async_set(WAKE, "2026-06-16T05:00:00+00:00")
    await change_room(hass, setup, **{CONF_WAKE_ENTITY: WAKE})
    await move(hass, freezer, AFTER_WAKE)
    await set_state(hass, WAKE, "2026-06-17T07:00:00+00:00")  # tomorrow 09:00
    await motion(hass, STATE_ON)
    assert hass.states.get(ROOM_PHASE).state == "morning"
    assert attribute(hass, "wake_time") == "07:00:00"
    await move(hass, freezer, "2026-06-16 20:31:00+00:00")
    assert attribute(hass, "wake_time") == "09:00:00"


async def test_state_saved_by_an_older_version(hass, setup):
    assert await hass.config_entries.async_unload(setup.entry_id)
    store = runtime_store(hass, setup.entry_id)
    data = await store.async_load()
    data.pop("wake_armed")
    data.pop("held_times")
    await store.async_save(data)
    assert await hass.config_entries.async_setup(setup.entry_id)
    await hass.async_block_till_done()
    assert attribute(hass, "wake_pending") is False


async def test_room_settings_keep_the_sensor_settings(hass, setup, select_calls):
    await change_room(hass, setup, **{CONF_PERIOD_SETTINGS: MODE_LINE})
    flow = await setup.start_subentry_reconfigure_flow(hass, ROOM_ID)
    result = await hass.config_entries.subentries.async_configure(
        flow["flow_id"], {"next_step_id": "settings"}
    )
    values = result["data_schema"]({CONF_WAKE_ON_MOTION: True})
    await hass.config_entries.subentries.async_configure(flow["flow_id"], values)
    await hass.async_block_till_done()
    data = setup.subentries[ROOM_ID].data
    assert data[CONF_WAKE_ON_MOTION] is True
    assert data[CONF_PERIOD_SETTINGS] == MODE_LINE
