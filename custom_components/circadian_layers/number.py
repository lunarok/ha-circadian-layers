"""Intensity of each room, changed at runtime (scenarios, a dial) without reloading."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.number import NumberMode, RestoreNumber
from homeassistant.const import PERCENTAGE

from .const import MAX_INTENSITY_PCT, MIN_INTENSITY_PCT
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
    """Add one intensity per room."""
    coordinator = entry.runtime_data
    for room_id in coordinator.rooms:
        async_add_entities([IntensityNumber(coordinator, room_id)], config_subentry_id=room_id)


class IntensityNumber(RoomEntity, RestoreNumber):
    """Scales the room's targets, on top of the morning, day and evening intensities.

    100 % leaves the room as configured. The circadian ceiling still applies in
    the evening, so more light then may be trimmed.
    """

    _attr_icon = "mdi:brightness-percent"
    _attr_native_min_value = MIN_INTENSITY_PCT
    _attr_native_max_value = MAX_INTENSITY_PCT
    _attr_native_step = 5.0
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator: CircadianCoordinator, room_id: str) -> None:
        """Room intensity."""
        super().__init__(coordinator, room_id, "intensity")

    @property
    def native_value(self) -> float:
        """Return the intensity held by the coordinator."""
        return self.coordinator.controls[self.room_id].intensity

    async def async_added_to_hass(self) -> None:
        """Restore the last intensity."""
        await super().async_added_to_hass()
        last = await self.async_get_last_number_data()
        if last is not None and last.native_value is not None:
            value = min(max(float(last.native_value), MIN_INTENSITY_PCT), MAX_INTENSITY_PCT)
            self.coordinator.controls[self.room_id].intensity = value
            self.coordinator.async_recompute()

    async def async_set_native_value(self, value: float) -> None:
        """Change the intensity; the room follows at once."""
        self.coordinator.controls[self.room_id].intensity = value
        self.coordinator.async_recompute()
