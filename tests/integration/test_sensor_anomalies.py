"""Light sensors judged on their device, and the gap between measured light and lamps."""

from datetime import timedelta

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.circadian_layers.const import DOMAIN
from custom_components.circadian_layers.diagnostics import async_get_config_entry_diagnostics
from custom_components.circadian_layers.engine import anomaly as an
from tests.integration.common import CEILING, DECISION, FLOOR, LUX, ROOM_ID, set_state
from tests.integration.test_controller import tick
from tests.integration.test_daylight import CEILING_ATTRS, FLOOR_ATTRS, learn_at_night
from tests.integration.test_fallbacks import set_chain, source
from tests.integration.test_v1_finish import update_room

DEVICE_LUX = "sensor.presence_illuminance"
DEVICE_OCCUPANCY = "binary_sensor.presence_occupancy"


async def presence_device(hass: HomeAssistant) -> None:
    """A presence sensor whose light level is only sent when it changes."""
    other = MockConfigEntry(domain="mqtt")
    other.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=other.entry_id, identifiers={("mqtt", "presence")}
    )
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "sensor",
        "mqtt",
        "presence_lux",
        device_id=device.id,
        suggested_object_id="presence_illuminance",
    )
    registry.async_get_or_create(
        "binary_sensor",
        "mqtt",
        "presence_occupancy",
        device_id=device.id,
        suggested_object_id="presence_occupancy",
    )
    hass.states.async_set(DEVICE_LUX, "3", {"device_class": "illuminance"})
    hass.states.async_set(DEVICE_OCCUPANCY, STATE_OFF, {"device_class": "occupancy"})


async def test_silent_sensor_of_a_living_device_is_not_frozen(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
):
    await presence_device(hass)
    await update_room(hass, setup, illuminance_sensor=DEVICE_LUX)
    await set_chain(hass, setup, [{"entity": "sun.sun", "mode": "sun_only"}])
    assert source(hass)["entity"] == DEVICE_LUX
    # Two hours without a light value, but the occupancy of the same device reported 5 min ago.
    for _ in range(4):
        await tick(hass, freezer, 25)
        hass.states.async_set(DEVICE_OCCUPANCY, STATE_OFF, {"device_class": "occupancy"})
    await tick(hass, freezer, 5)
    assert source(hass)["entity"] == DEVICE_LUX
    # The whole device silent for longer than the delay: the fallback takes over.
    await tick(hass, freezer, 31)
    assert source(hass)["entity"] == "sun.sun"


async def test_room_delay_zero_never_freezes(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
):
    await update_room(hass, setup, fallback_stale_minutes=0)
    await set_chain(hass, setup, [{"entity": "sun.sun", "mode": "sun_only"}])
    await tick(hass, freezer, 240)
    assert source(hass)["entity"] == LUX
    # Unavailable: the fallback at once.
    await set_state(hass, LUX, STATE_UNAVAILABLE)
    assert source(hass)["entity"] == "sun.sun"


async def test_room_delay_overrides_the_household_one(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
):
    await update_room(hass, setup, fallback_stale_minutes=120)
    await set_chain(hass, setup, [{"entity": "sun.sun", "mode": "sun_only"}])
    await tick(hass, freezer, 60)
    assert source(hass)["entity"] == LUX
    await tick(hass, freezer, 61)
    assert source(hass)["entity"] == "sun.sun"


async def refresh_after(hass, entry, freezer, seconds: float, lux: str | None = None) -> None:
    freezer.tick(timedelta(seconds=seconds))
    if lux is not None:
        await set_state(hass, LUX, lux, device_class="illuminance")
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


async def test_light_without_lamp_is_switched_off_again_then_reported(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory, light_calls
):
    await learn_at_night(hass, setup, freezer)  # both lamps on, 50 lx: no other light
    # Both lamps off for Home Assistant, but the sensor still reads 45 lx.
    await set_state(hass, CEILING, STATE_OFF, **CEILING_ATTRS)
    await set_state(hass, FLOOR, STATE_OFF, **FLOOR_ATTRS)
    light_calls["turn_off"].clear()
    await refresh_after(hass, setup, freezer, 90, lux="45")
    assert light_calls["turn_off"] == []
    await refresh_after(hass, setup, freezer, 130)
    sent = sorted(c.data["entity_id"] for c in light_calls["turn_off"])
    assert sent == [CEILING, FLOOR]
    assert hass.states.get(DECISION).attributes["switch_off_retries"] == 1
    for _ in range(8):
        await refresh_after(hass, setup, freezer, 190)
    assert len(light_calls["turn_off"]) == 2 * an.MAX_RETRIES
    attrs = hass.states.get(DECISION).attributes
    assert attrs["anomaly"] == "light_without_lamp"
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"light_without_lamp_{ROOM_ID}")
    # The anomaly survives a restart.
    await setup.runtime_data.async_flush()
    assert await hass.config_entries.async_reload(setup.entry_id)
    await hass.async_block_till_done()
    assert setup.runtime_data.anomalies[ROOM_ID].anomaly == "light_without_lamp"
    # The stray light goes out: the notice goes away.
    await refresh_after(hass, setup, freezer, 60, lux="1")
    assert hass.states.get(DECISION).attributes["anomaly"] is None
    await hass.async_block_till_done()
    assert not ir.async_get(hass).async_get_issue(DOMAIN, f"light_without_lamp_{ROOM_ID}")


async def ceiling_stays_dark(hass, entry, freezer) -> None:
    """Every lamp off in a dark room, then the ceiling reports itself on at full but stays dark."""
    await set_state(hass, CEILING, STATE_OFF, **CEILING_ATTRS)
    await set_state(hass, FLOOR, STATE_OFF, **FLOOR_ATTRS)
    await refresh_after(hass, entry, freezer, 100, lux="0")
    await set_state(hass, CEILING, STATE_ON, brightness=255, **CEILING_ATTRS)
    await refresh_after(hass, entry, freezer, 160, lux="1")


def effect_issue(hass: HomeAssistant):
    return ir.async_get(hass).async_get_issue(DOMAIN, f"lamp_without_effect_{ROOM_ID}")


async def test_lamp_on_without_effect_is_reported_the_second_time(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory, caplog
):
    caplog.set_level("INFO", logger="custom_components.circadian_layers")
    await learn_at_night(hass, setup, freezer)
    await ceiling_stays_dark(hass, setup, freezer)
    assert hass.states.get(DECISION).attributes["anomaly"] is None
    assert effect_issue(hass) is None
    assert "to be confirmed at the next switch-on" in caplog.text
    diagnostics = await async_get_config_entry_diagnostics(hass, setup)
    assert diagnostics["anomalies"][ROOM_ID]["suspect_lamps"] == [CEILING]
    assert diagnostics["lamp_effect_check"] == {ROOM_ID: True}

    await ceiling_stays_dark(hass, setup, freezer)
    attrs = hass.states.get(DECISION).attributes
    assert attrs["anomaly"] == "lamp_without_effect"
    assert attrs["anomaly_lamps"] == [CEILING]
    await hass.async_block_till_done()
    values = effect_issue(hass).translation_placeholders
    assert values["before"] == "0"
    assert values["after"] == "1"
    assert values["rise"] == "1"
    assert 30 < float(values["expected"]) < 50


async def lux_in_area(hass: HomeAssistant, entry: MockConfigEntry, area: str, **changes) -> None:
    """Use a light sensor placed in an area, through its device."""
    await presence_device(hass)
    device_id = er.async_get(hass).async_get(DEVICE_LUX).device_id
    dr.async_get(hass).async_update_device(device_id, area_id=area)
    await update_room(hass, entry, illuminance_sensor=DEVICE_LUX, **changes)


@pytest.mark.parametrize(
    ("other_area", "choice", "checked"),
    [
        (False, None, True),
        (True, None, False),
        (True, "on", True),
        (False, "off", False),
    ],
)
async def test_sensor_of_another_area(
    hass: HomeAssistant, setup: MockConfigEntry, other_area, choice, checked
):
    room_area = setup.subentries[ROOM_ID].data["area"]
    area = ar.async_get(hass).async_create("Hallway").id if other_area else room_area
    await lux_in_area(hass, setup, area, **({"check_lamp_effect": choice} if choice else {}))
    coordinator = setup.runtime_data
    assert coordinator.checks_lamp_effect(coordinator.rooms[ROOM_ID]) is checked


async def test_no_report_when_the_check_is_off(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
):
    await update_room(hass, setup, check_lamp_effect="off")
    await learn_at_night(hass, setup, freezer)
    for _ in range(3):
        await ceiling_stays_dark(hass, setup, freezer)
    watch = setup.runtime_data.anomalies[ROOM_ID]
    assert watch.anomaly is None
    assert not watch.suspect_lamps


async def test_no_check_in_daytime(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory, light_calls
):
    await learn_at_night(hass, setup, freezer)
    freezer.move_to("2026-12-16 11:00:00+00:00")  # noon
    await set_state(hass, CEILING, STATE_OFF, **CEILING_ATTRS)
    await set_state(hass, FLOOR, STATE_OFF, **FLOOR_ATTRS)
    light_calls["turn_off"].clear()
    for _ in range(10):
        await refresh_after(hass, setup, freezer, 120, lux="300")
    assert light_calls["turn_off"] == []
    assert hass.states.get(DECISION).attributes["anomaly"] is None
