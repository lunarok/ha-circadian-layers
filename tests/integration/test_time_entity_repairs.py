"""Bedtime and wake entities of an integration that loads after this one."""

from datetime import timedelta

import pytest
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, STATE_UNAVAILABLE
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import issue_registry as ir

from custom_components.circadian_layers.const import (
    CONF_BEDTIME_ENTITY,
    CONF_WAKE_ENTITY,
    DOMAIN,
)
from custom_components.circadian_layers.repairs import async_check_issues
from tests.integration.common import ROOM_ID
from tests.integration.test_period_settings import move

BED = "sensor.household_bedtime"
WAKE = "sensor.room_wake"
MISSING = {"bedtime_entity_missing", f"wake_entity_missing_{WAKE}"}
ROOM_PHASE = "sensor.living_room_circadian_layers_circadian_phase"


def issues(hass: HomeAssistant) -> set[str]:
    return {
        issue
        for (domain, issue) in ir.async_get(hass).issues
        if domain == DOMAIN and ("entity_missing" in issue or "time_entity" in issue)
    }


async def give_times(hass: HomeAssistant) -> None:
    hass.states.async_set(BED, "22:30:00")
    hass.states.async_set(WAKE, "09:00:00")
    await hass.async_block_till_done()


async def restart(hass: HomeAssistant, entry) -> None:
    """Load the entry again, before the integration that gives the times."""
    assert await hass.config_entries.async_unload(entry.entry_id)
    hass.states.async_remove(BED)
    hass.states.async_remove(WAKE)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


@pytest.fixture
async def followed(hass, setup):
    """The household's bedtime and the room's wake time come from entities."""
    await give_times(hass)
    hass.config_entries.async_update_entry(
        setup, options={**setup.options, CONF_BEDTIME_ENTITY: BED}
    )
    subentry = setup.subentries[ROOM_ID]
    hass.config_entries.async_update_subentry(
        setup, subentry, data={**subentry.data, CONF_WAKE_ENTITY: WAKE}
    )
    await hass.async_block_till_done()
    return setup


async def test_created_a_little_later(hass, followed, freezer):
    await restart(hass, followed)
    async_check_issues(hass, followed.runtime_data)
    assert issues(hass) == set()
    await move(hass, freezer, timedelta(seconds=30))
    await give_times(hass)
    await move(hass, freezer, timedelta(minutes=6))
    assert issues(hass) == set()


async def test_still_missing_after_the_delay(hass, followed, freezer):
    await restart(hass, followed)
    await move(hass, freezer, timedelta(minutes=4, seconds=50))
    assert issues(hass) == set()
    # Without waiting for the check made every 10 minutes.
    await move(hass, freezer, timedelta(seconds=12))
    assert issues(hass) == MISSING


async def test_cleared_as_soon_as_it_is_back(hass, followed, freezer):
    await move(hass, freezer, timedelta(hours=1))
    hass.states.async_remove(BED)
    hass.states.async_remove(WAKE)
    await hass.async_block_till_done()
    assert issues(hass) == set()
    await move(hass, freezer, timedelta(minutes=10))
    assert issues(hass) == MISSING
    hass.states.async_set(BED, "22:30:00")
    await hass.async_block_till_done()
    assert issues(hass) == {f"wake_entity_missing_{WAKE}"}


async def test_unavailable_then_back(hass, followed, freezer):
    hass.states.async_set(WAKE, STATE_UNAVAILABLE)
    await hass.async_block_till_done()
    await move(hass, freezer, timedelta(minutes=61))
    assert issues(hass) == {f"time_entity_unavailable_{WAKE}"}
    await give_times(hass)
    assert issues(hass) == set()


async def test_reload_keeps_the_repair(hass, followed, freezer):
    """Known missing before a reload: neither removed nor created during the delay."""
    await move(hass, freezer, timedelta(hours=1))
    hass.states.async_remove(WAKE)
    await move(hass, freezer, timedelta(minutes=10))
    ir.async_get(hass).async_ignore(DOMAIN, f"wake_entity_missing_{WAKE}", True)
    await restart(hass, followed)
    assert issues(hass) == {f"wake_entity_missing_{WAKE}"}
    await move(hass, freezer, timedelta(minutes=6))
    assert issues(hass) == MISSING
    issue = ir.async_get(hass).async_get_issue(DOMAIN, f"wake_entity_missing_{WAKE}")
    assert issue.dismissed_version is not None


async def test_first_check_once_home_assistant_has_started(hass, followed, freezer):
    # A lamp without its output: flagged by the first check whatever its age.
    subentry = followed.subentries[ROOM_ID]
    lamps = {key: {**lamp, "lumens": 0} for key, lamp in subentry.data["lamps"].items()}
    for domain, issue in list(ir.async_get(hass).issues):
        ir.async_delete_issue(hass, domain, issue)
    hass.set_state(CoreState.starting)
    hass.config_entries.async_update_subentry(
        followed, subentry, data={**subentry.data, "lamps": lamps}
    )
    await hass.async_block_till_done()
    await restart(hass, followed)
    # A long start: nothing is checked and the known wake time holds.
    await move(hass, freezer, timedelta(minutes=12))
    assert not [key for key in ir.async_get(hass).issues if key[0] == DOMAIN]
    assert hass.states.get(ROOM_PHASE).attributes["wake_time"] == "09:00:00"

    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()
    found = {key[1] for key in ir.async_get(hass).issues if key[0] == DOMAIN}
    assert any(issue.startswith("lamp_without_output") for issue in found)
    assert issues(hass) == set()
    await move(hass, freezer, timedelta(minutes=5, seconds=2))
    assert issues(hass) == MISSING
