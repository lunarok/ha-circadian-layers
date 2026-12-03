"""Scene of each room: normal, cleaning, cinema, sleep or work."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.select import SelectEntity
from homeassistant.helpers.restore_state import RestoreEntity

from .engine.scenes import Scene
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
    """Add one scene selector per room."""
    coordinator = entry.runtime_data
    for room_id in coordinator.rooms:
        async_add_entities([SceneSelect(coordinator, room_id)], config_subentry_id=room_id)


class SceneSelect(RoomEntity, SelectEntity, RestoreEntity):
    """Temporary mode of the room."""

    _attr_icon = "mdi:palette-outline"
    _attr_options = [scene.value for scene in Scene]  # noqa: RUF012 - read only

    def __init__(self, coordinator: CircadianCoordinator, room_id: str) -> None:
        """Room scene."""
        super().__init__(coordinator, room_id, "scene")

    @property
    def current_option(self) -> str:
        """Return the scene held by the coordinator."""
        return self.coordinator.controls[self.room_id].scene.value

    async def async_added_to_hass(self) -> None:
        """Restore the last scene."""
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last is not None and last.state in self.options:
            self.coordinator.controls[self.room_id].scene = Scene(last.state)
            self.coordinator.async_recompute()

    async def async_select_option(self, option: str) -> None:
        """Change the scene."""
        self.coordinator.controls[self.room_id].scene = Scene(option)
        self.coordinator.async_recompute()
