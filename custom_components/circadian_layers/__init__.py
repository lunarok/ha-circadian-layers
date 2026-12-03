"""Circadian Layers: circadian, lumen-aware lighting per room for Home Assistant.

This version sets up the configuration (household settings, rooms, lamps).
Entities and light control come next. The lighting logic lives in the
``engine`` package, which is pure Python and does not import Home Assistant.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

DOMAIN = "circadian_layers"


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Circadian Layers from a config entry."""
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    return True
