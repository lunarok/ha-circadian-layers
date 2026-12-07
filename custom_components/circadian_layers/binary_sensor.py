"""Presence of each room, from its sensors and switch-off delay."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory

from .entity import RoomEntity

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import CircadianCoordinator
    from .entity import CircadianConfigEntry


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CircadianConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add one presence sensor per room."""
    coordinator = entry.runtime_data
    for room_id in coordinator.rooms:
        async_add_entities([PresenceSensor(coordinator, room_id)], config_subentry_id=room_id)


class PresenceSensor(RoomEntity, BinarySensorEntity):
    """On while a sensor of the room detects someone, and for the switch-off delay after."""

    _attr_device_class = BinarySensorDeviceClass.OCCUPANCY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: CircadianCoordinator, room_id: str) -> None:
        """Room presence."""
        super().__init__(coordinator, room_id, "presence")

    @property
    def is_on(self) -> bool | None:
        """Return the aggregated presence."""
        state = self.state_data
        return state.presence if state else None
