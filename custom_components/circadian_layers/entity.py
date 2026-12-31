"""Base classes for Circadian Layers entities."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import CircadianCoordinator, RoomConfig, RoomState

DEVICE_NAME = "Circadian Layers"

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

type CircadianConfigEntry = ConfigEntry[CircadianCoordinator]


def household_device_fields(entry: ConfigEntry) -> dict[str, Any]:
    """Return the fields of the household device, as plain keyword arguments.

    The device registry takes them as keywords; unpacking a ``DeviceInfo`` is
    deprecated now that it is a dataclass, so both build from these fields.
    """
    return {
        "identifiers": {(DOMAIN, entry.entry_id)},
        "name": entry.title,
        "entry_type": DeviceEntryType.SERVICE,
    }


def room_device_fields(config: RoomConfig) -> dict[str, Any]:
    """Return the device that holds a room's entities.

    The device sits in the room's area, and Home Assistant puts the area name in
    front of entity names, so the device is named after the integration rather
    than the room (``switch.living_room_circadian_layers_automation``). The device
    of a zone has the zone's name (``switch.living_room_dining_corner_automation``).
    """
    return {
        "identifiers": {(DOMAIN, config.subentry_id)},
        "name": (config.zone or DEVICE_NAME) if config.area_id else config.title,
        "entry_type": DeviceEntryType.SERVICE,
    }


def household_device(entry: ConfigEntry) -> DeviceInfo:
    """Return the device that holds the household entities."""
    return DeviceInfo(**household_device_fields(entry))


def room_device(config: RoomConfig) -> DeviceInfo:
    """Return the device that holds a room's entities."""
    return DeviceInfo(**room_device_fields(config))


class CircadianEntity(CoordinatorEntity[CircadianCoordinator]):
    """An entity of the household."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: CircadianCoordinator, key: str) -> None:
        """Name the entity after its translation key."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = household_device(entry)


class RoomEntity(CoordinatorEntity[CircadianCoordinator]):
    """An entity of one room."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: CircadianCoordinator, room_id: str, key: str) -> None:
        """Name the entity after its translation key."""
        super().__init__(coordinator)
        self.room_id = room_id
        self.room = coordinator.rooms[room_id]
        self._attr_translation_key = key
        self._attr_unique_id = f"{room_id}_{key}"
        self._attr_device_info = room_device(self.room)

    @property
    def state_data(self) -> RoomState | None:
        """Return the last computation for the room."""
        data = self.coordinator.data
        return data.rooms.get(self.room_id) if data else None
