"""Diagnostics: what the integration knows, to attach to an issue.

Includes the command queue counters (sent, held back by the group budget,
replaced, refused, bursts within 10 s), the lamps handled as groups, and the
state of every lamp: manual (and what), adopted, last command asked for.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .entity import CircadianConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: CircadianConfigEntry
) -> dict[str, Any]:
    """Return the settings, the rooms and the command queue."""
    coordinator = entry.runtime_data
    controller = coordinator.controller
    return {
        "options": dict(entry.options),
        "rooms": {
            subentry.subentry_id: {"title": subentry.title, "data": dict(subentry.data)}
            for subentry in entry.subentries.values()
        },
        "lit": sorted(coordinator.lit),
        "adopted": sorted(coordinator.adopted),
        "manual": sorted(coordinator.manual),
        "manual_parts": {
            lamp: sorted(parts) for lamp, parts in sorted(coordinator.manual_parts.items())
        },
        "sleep_mode": coordinator.sleep_mode,
        "absence_pause": coordinator.absence_pause,
        "controls": {
            room_id: {
                "automation": controls.automation,
                "adopt_external": controls.adopt_external,
                "motion": controls.motion,
                "circadian": controls.circadian,
                "scene": controls.scene.value,
                "intensity_pct": controls.intensity,
                "adaptation": controls.adapt,
                "ignored_sensors": sorted(controls.ignored_sensors),
            }
            for room_id, controls in coordinator.controls.items()
        },
        "daylight": {
            room_id: {
                "status": coordinator.daylight_status.get(room_id),
                "enabled": config.daylight,
                "samples": len(coordinator.daylight_samples.get(room_id, ())),
                "learned": coordinator.learned(room_id),
                "lux_per_1000_lm": {
                    lamp: round(share * 1000, 2)
                    for lamp, share in coordinator.lamp_shares(room_id).items()
                },
            }
            for room_id, config in coordinator.rooms.items()
            if config.outdoor is None
        },
        "anomalies": {room_id: watch.as_dict() for room_id, watch in coordinator.anomalies.items()},
        "lamp_effect_check": {
            room_id: coordinator.checks_lamp_effect(config)
            for room_id, config in coordinator.rooms.items()
            if config.outdoor is None and config.illuminance_sensor
        },
        "sensor_stale_minutes": {
            room_id: config.stale_after.total_seconds() / 60 if config.stale_after else 0
            for room_id, config in coordinator.rooms.items()
        },
        "lamps": {
            lamp: _lamp(hass, coordinator, lamp) for lamp in sorted(coordinator.room_of_lamp)
        },
        "commands": controller.diagnostics() if controller is not None else None,
    }


def _lamp(hass: HomeAssistant, coordinator: Any, lamp: str) -> dict[str, Any]:
    """Return what the integration knows of a lamp and what it reports."""
    state = hass.states.get(lamp)
    until = coordinator.manual.get(lamp)
    return {
        "room": coordinator.room_of_lamp[lamp],
        "state": state.state if state else None,
        "attributes": {
            key: state.attributes.get(key)
            for key in (
                "color_mode",
                "brightness",
                "color_temp_kelvin",
                "xy_color",
                "supported_color_modes",
                "min_color_temp_kelvin",
                "max_color_temp_kelvin",
                "supported_features",
            )
        }
        if state
        else None,
        "manual": sorted(coordinator.parts_of(lamp)),
        "manual_until": until.isoformat() if until else None,
        "adopted": lamp in coordinator.adopted,
    }
