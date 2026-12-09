"""Switches: automation per room, presence sensors in use, sleep mode, pause while away."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import STATE_OFF, STATE_ON, EntityCategory
from homeassistant.helpers.restore_state import RestoreEntity

from .entity import CircadianEntity, RoomEntity

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant, State
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import CircadianCoordinator
    from .entity import CircadianConfigEntry


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CircadianConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the household switches, then each room's switches."""
    coordinator = entry.runtime_data
    async_add_entities([SleepModeSwitch(coordinator), AbsencePauseSwitch(coordinator)])
    for room_id, room in coordinator.rooms.items():
        async_add_entities(
            [
                AutomationSwitch(coordinator, room_id),
                *(RoomOptionSwitch(coordinator, room_id, key, icon) for key, icon in ROOM_OPTIONS),
                *(DetectorSwitch(coordinator, room_id, sensor) for sensor in room.presence_sensors),
            ],
            config_subentry_id=room_id,
        )


class _RestoredSwitch(SwitchEntity, RestoreEntity):
    """A switch whose value lives in the coordinator and survives restarts."""

    coordinator: CircadianCoordinator
    _default = True

    def _get(self) -> bool:
        raise NotImplementedError

    def _set(self, value: bool) -> None:
        raise NotImplementedError

    @property
    def is_on(self) -> bool:
        """Return the value held by the coordinator."""
        return self._get()

    async def async_added_to_hass(self) -> None:
        """Restore the last value."""
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last is not None and last.state in (STATE_ON, STATE_OFF):
            self._set(last.state == STATE_ON)
            self._restored(last)
            self.coordinator.async_recompute()

    def _restored(self, last: State) -> None:
        """Restore more than the on/off value (hook)."""

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on."""
        self._set(True)
        self.coordinator.async_recompute()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off."""
        self._set(False)
        self.coordinator.async_recompute()


class SleepModeSwitch(CircadianEntity, _RestoredSwitch):
    """Night everywhere, whatever the time."""

    _attr_icon = "mdi:sleep"

    def __init__(self, coordinator: CircadianCoordinator) -> None:
        """Household switch."""
        super().__init__(coordinator, "sleep_mode")

    def _get(self) -> bool:
        return self.coordinator.sleep_mode

    def _set(self, value: bool) -> None:
        self.coordinator.sleep_mode = value

    def _restored(self, last: State) -> None:
        # Sleep mode ends at the first wake-up after it started, not after the restart.
        self.coordinator.sleep_started(last.last_changed)


class AbsencePauseSwitch(CircadianEntity, _RestoredSwitch):
    """Nothing is lit while the household is away."""

    _attr_icon = "mdi:home-export-outline"

    def __init__(self, coordinator: CircadianCoordinator) -> None:
        """Household switch."""
        super().__init__(coordinator, "absence_pause")

    def _get(self) -> bool:
        return self.coordinator.absence_pause

    def _set(self, value: bool) -> None:
        self.coordinator.absence_pause = value


class AutomationSwitch(RoomEntity, _RestoredSwitch):
    """Whether Circadian Layers manages the room."""

    _attr_icon = "mdi:home-lightbulb-outline"
    # Configuration switches are left out when a whole area or device is
    # switched off ("turn off the bedroom" from a voice assistant or a button):
    # otherwise that would also switch the room's automation off.
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: CircadianCoordinator, room_id: str) -> None:
        """Room switch."""
        super().__init__(coordinator, room_id, "automation")

    def _get(self) -> bool:
        return self.coordinator.controls[self.room_id].automation

    def _set(self, value: bool) -> None:
        self.coordinator.controls[self.room_id].automation = value

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Manage the room again, adopting the lamps switched on in the meantime."""
        if not self._get():
            self.coordinator.adopt_lit(self.room_id)
        await super().async_turn_on(**kwargs)


ROOM_OPTIONS = (
    ("adopt_external", "mdi:gesture-tap-button"),
    ("motion", "mdi:motion-sensor"),
    ("circadian", "mdi:theme-light-dark"),
)
"""Room switches backed by the ``RoomControls`` field of the same name."""


class RoomOptionSwitch(RoomEntity, _RestoredSwitch):
    """A room behaviour that scenarios can turn on and off (all on by default)."""

    _attr_entity_category = EntityCategory.CONFIG  # see AutomationSwitch

    def __init__(
        self, coordinator: CircadianCoordinator, room_id: str, key: str, icon: str
    ) -> None:
        """Room switch."""
        super().__init__(coordinator, room_id, key)
        self.key = key
        self._attr_icon = icon

    def _get(self) -> bool:
        return getattr(self.coordinator.controls[self.room_id], self.key)

    def _set(self, value: bool) -> None:
        setattr(self.coordinator.controls[self.room_id], self.key, value)


class DetectorSwitch(RoomEntity, _RestoredSwitch):
    """Whether a presence sensor counts for the room (off: ignored)."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:motion-sensor"

    def __init__(self, coordinator: CircadianCoordinator, room_id: str, sensor: str) -> None:
        """One switch per presence sensor of the room."""
        super().__init__(coordinator, room_id, "detector")
        self.sensor = sensor
        self._attr_unique_id = f"{room_id}_detector_{sensor}"
        state = coordinator.hass.states.get(sensor)
        self._attr_translation_placeholders = {"sensor": state.name if state else sensor}
        self._attr_extra_state_attributes = {"entity_id": sensor}

    def _get(self) -> bool:
        return self.sensor not in self.coordinator.controls[self.room_id].ignored_sensors

    def _set(self, value: bool) -> None:
        ignored = self.coordinator.controls[self.room_id].ignored_sensors
        if value:
            ignored.discard(self.sensor)
        else:
            ignored.add(self.sensor)
