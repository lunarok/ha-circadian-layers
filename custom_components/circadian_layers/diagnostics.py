"""Diagnostics: what the integration knows, to attach to an issue.

Includes the command queue counters (sent, held back by the group budget,
replaced, refused, bursts within 10 s) and the lamps handled as groups.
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
        "commands": controller.diagnostics() if controller is not None else None,
    }
