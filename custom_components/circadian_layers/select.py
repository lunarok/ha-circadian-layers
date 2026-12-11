"""Selectors of each room: its scene, and what it adapts (brightness, colour or both)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.helpers.restore_state import RestoreEntity

from .const import ADAPT_MODES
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
    """Add the scene and adaptation selectors of each room."""
    coordinator = entry.runtime_data
    for room_id in coordinator.rooms:
        async_add_entities(
            [SceneSelect(coordinator, room_id), AdaptationSelect(coordinator, room_id)],
            config_subentry_id=room_id,
        )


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


class AdaptationSelect(RoomEntity, SelectEntity, RestoreEntity):
    """What the room adapts: brightness and colour, brightness only or colour only.

    The part left out is never sent, and a change by hand to it is not manual
    control (as Adaptive Lighting's Adapt brightness and Adapt colour switches).
    """

    _attr_icon = "mdi:tune-variant"
    _attr_entity_category = EntityCategory.CONFIG  # see AutomationSwitch
    _attr_options = list(ADAPT_MODES)  # noqa: RUF012 - read only

    def __init__(self, coordinator: CircadianCoordinator, room_id: str) -> None:
        """Room adaptation."""
        super().__init__(coordinator, room_id, "adaptation")

    @property
    def current_option(self) -> str:
        """Return what the room adapts."""
        return self.coordinator.controls[self.room_id].adapt

    async def async_added_to_hass(self) -> None:
        """Restore the last choice."""
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last is not None and last.state in self.options:
            self.coordinator.controls[self.room_id].adapt = last.state
            self.coordinator.async_recompute()

    async def async_select_option(self, option: str) -> None:
        """Change what the room adapts."""
        self.coordinator.controls[self.room_id].adapt = option
        self.coordinator.async_recompute()
