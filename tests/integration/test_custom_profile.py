"""Custom circadian profile (household values) and per-room profile."""

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.circadian_layers.const import CUSTOM_PROFILE_DEFAULTS, DOMAIN
from custom_components.circadian_layers.engine import curves
from tests.integration.common import ROOM_ID
from tests.integration.test_config_flow import SETTINGS
from tests.integration.test_household_levels import update_options
from tests.integration.test_v1_finish import update_room

CUSTOM = {
    "custom_evening_edi": 50,
    "custom_late_edi": 20,
    "custom_evening_kelvin": 2700,
    "custom_late_kelvin": 2300,
    "custom_night_edi_bedroom": 2,
    "custom_night_edi_other": 5,
    "custom_night_kelvin": 2000,
    "custom_task_exempt": False,
}


async def test_user_flow_asks_for_the_custom_values(hass: HomeAssistant):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**SETTINGS, "profile": "custom"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "custom_profile"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], CUSTOM)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"] == {**SETTINGS, "profile": "custom", **CUSTOM}


async def test_options_flow_keeps_custom_values_with_another_profile(
    hass: HomeAssistant, entry: MockConfigEntry
):
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "settings"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**SETTINGS, "profile": "custom"}
    )
    assert result["step_id"] == "custom_profile"
    result = await hass.config_entries.options.async_configure(result["flow_id"], CUSTOM)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["custom_night_kelvin"] == 2000

    # Back to moderate: the custom values stay for later (and for rooms using it).
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "settings"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**SETTINGS, "profile": "moderate"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["profile"] == "moderate"
    assert entry.options["custom_night_kelvin"] == 2000


async def test_custom_profile_values(hass: HomeAssistant, setup: MockConfigEntry):
    await update_options(hass, setup, profile="custom", **CUSTOM)
    profile = setup.runtime_data.profile
    assert profile.name == "custom"
    assert curves.countdown_curve(profile.evening_edi_cap, 3.0) == 50
    assert curves.countdown_curve(profile.evening_edi_cap, 2.0) == 35
    assert curves.countdown_curve(profile.evening_edi_cap, 0.5) == 20
    assert curves.countdown_curve(profile.evening_cct_cap, 0.0) == 2300
    assert profile.night_edi_cap_sleeping_room == 2
    assert profile.night_edi_cap_other_room == 5
    assert profile.night_cct == 2000
    assert not profile.task_exempt


async def test_custom_profile_without_values_is_moderate(
    hass: HomeAssistant, setup: MockConfigEntry
):
    await update_options(hass, setup, profile="custom")
    custom = setup.runtime_data.profile
    moderate = curves.PROFILE_MODERATE
    assert custom.evening_edi_cap == moderate.evening_edi_cap
    assert custom.evening_cct_cap == moderate.evening_cct_cap
    assert custom.night_cct == moderate.night_cct
    assert custom.task_exempt == CUSTOM_PROFILE_DEFAULTS["custom_task_exempt"]


async def test_room_profile_overrides_the_household_one(
    hass: HomeAssistant, setup: MockConfigEntry
):
    await update_options(hass, setup, evening_kelvin_shift=-100, **CUSTOM)
    coordinator = setup.runtime_data
    config = coordinator.rooms[ROOM_ID]
    assert coordinator.profile_for(config).name == "moderate"
    await update_room(hass, setup, profile="strict")
    coordinator = setup.runtime_data
    assert coordinator.profile_for(coordinator.rooms[ROOM_ID]).name == "strict"
    await update_room(hass, setup, profile="custom")
    coordinator = setup.runtime_data
    room_profile = coordinator.profile_for(coordinator.rooms[ROOM_ID])
    assert room_profile.name == "custom"
    assert room_profile.night_cct == 1900  # the household colour shift still applies
    await coordinator.async_refresh()
    assert coordinator.data.rooms[ROOM_ID].plan is not None
