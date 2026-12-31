"""Every field, error and abort reason shown by the flows has an English label.

Combined with tests/test_translations.py (same keys in every language), this
guarantees that every form is fully translated in all supported languages.
"""

import json
from pathlib import Path

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.circadian_layers import const
from custom_components.circadian_layers.config_flow import CONF_OTHER_LIGHT
from custom_components.circadian_layers.const import (
    CONF_AREA,
    DOMAIN,
    SUBENTRY_LAMP,
    SUBENTRY_ROOM,
)
from tests.integration.test_config_flow import lamp_input, room_id, start_subentry

EN = json.loads(
    (
        Path(__file__).parents[2]
        / "custom_components"
        / "circadian_layers"
        / "translations"
        / "en.json"
    ).read_text(encoding="utf-8")
)


def check_form(result, section: dict) -> None:
    assert result["type"] is FlowResultType.FORM
    step = section["step"][result["step_id"]]
    assert step.get("title"), f"no title for step {result['step_id']}"
    for key in result["data_schema"].schema:
        assert str(key) in step["data"], f"no label for field {key} in {result['step_id']}"
    for error in (result.get("errors") or {}).values():
        assert error in section["error"], f"no label for error {error}"


def check_menu(result, section: dict) -> None:
    assert result["type"] is FlowResultType.MENU
    step = section["step"][result["step_id"]]
    assert step.get("title"), f"no title for step {result['step_id']}"
    for option in result["menu_options"]:
        assert option in step["menu_options"], f"no label for {option} in {result['step_id']}"


def check_abort(result, section: dict) -> None:
    assert result["type"] is FlowResultType.ABORT
    if result["reason"] != "reconfigure_successful":  # translated by Home Assistant
        assert result["reason"] in section["abort"], f"no label for abort {result['reason']}"


async def test_global_and_options_labels(hass: HomeAssistant, entry):
    await hass.config_entries.async_remove(entry.entry_id)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    check_form(result, EN["config"])


async def test_options_labels(hass: HomeAssistant, entry):
    result = await hass.config_entries.options.async_init(entry.entry_id)
    check_menu(result, EN["options"])
    flow_id = result["flow_id"]
    result = await hass.config_entries.options.async_configure(
        flow_id, {"next_step_id": "settings"}
    )
    check_form(result, EN["options"])
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "fallbacks"}
    )
    check_form(result, EN["options"])
    hass.states.async_set("sensor.station", "1000")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"illuminance_fallbacks": ["sensor.station"], "fallback_stale_minutes": 30},
    )
    check_form(result, EN["options"])


async def test_room_labels(hass: HomeAssistant, entry_with_room, living_area):
    section = EN["config_subentries"][SUBENTRY_ROOM]
    assert section["entry_type"]
    result = await start_subentry(hass, entry_with_room, SUBENTRY_ROOM)
    check_form(result, section)
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_AREA: living_area.id}
    )
    check_form(result, section)  # the area has its main zone: a zone is asked for
    result = await start_subentry(
        hass, entry_with_room, SUBENTRY_ROOM, "reconfigure", room_id(entry_with_room)
    )
    check_menu(result, section)
    flow_id = result["flow_id"]
    check_form(
        await hass.config_entries.subentries.async_configure(flow_id, {"next_step_id": "settings"}),
        section,
    )
    result = await start_subentry(
        hass, entry_with_room, SUBENTRY_ROOM, "reconfigure", room_id(entry_with_room)
    )
    check_abort(
        await hass.config_entries.subentries.async_configure(
            result["flow_id"], {"next_step_id": "calibrate"}
        ),
        section,
    )  # no light sensor yet


async def test_lamp_labels(hass: HomeAssistant, entry_with_room):
    section = EN["config_subentries"][SUBENTRY_ROOM]
    assert SUBENTRY_LAMP not in EN["config_subentries"]
    hass.states.async_set("light.lamp", "off")
    result = await start_subentry(
        hass, entry_with_room, SUBENTRY_ROOM, "reconfigure", room_id(entry_with_room)
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"next_step_id": "lamps"}
    )
    check_form(result, section)
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {})
    check_form(result, section)  # no_light error
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_OTHER_LIGHT: "light.lamp"}
    )
    check_form(result, section)
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], lamp_input())
    check_form(result, section)  # lumens_or_watts error


async def test_selector_options_have_labels():
    for key, options in (
        ("profile", const.PROFILES),
        ("room_usage", const.ROOM_USAGES),
        ("layer", const.LAYERS),
        ("lamp_kind", const.LAMP_KINDS),
        ("night_without_night_lamp", const.NIGHT_OPTIONS),
    ):
        labels = EN["selector"][key]["options"]
        assert set(options) <= set(labels), f"{key}: missing {set(options) - set(labels)}"
