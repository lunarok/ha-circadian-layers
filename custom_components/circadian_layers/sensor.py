"""Sensors: what each room should get now, why, and the circadian phase."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import LIGHT_LUX, EntityCategory, UnitOfTemperature
from homeassistant.core import callback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import (
    ALL_PARTS,
    PUBLISH_ATTRIBUTES_INTERVAL,
    PUBLISH_FINE_BELOW_LUX,
    PUBLISH_FINE_STEP_LUX,
    PUBLISH_MAX_AGE,
    PUBLISH_MIN_CHANGE,
    PUBLISH_STEP_KELVIN,
    PUBLISH_STEP_LUMENS,
    PUBLISH_STEP_LUX,
)
from .controller import capabilities
from .engine.decision import Reason
from .engine.defaults import Phase
from .engine.layers import layer_weights
from .entity import CircadianEntity, RoomEntity

if TYPE_CHECKING:
    from datetime import datetime

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import CircadianCoordinator, RoomState, RoomTiming
    from .entity import CircadianConfigEntry

LUMEN = "lm"
KELVIN = UnitOfTemperature.KELVIN


@dataclass(frozen=True, kw_only=True)
class RoomSensorDescription(SensorEntityDescription):
    """A room sensor and how to read it from the room state."""

    value: Callable[[RoomState], float]
    step: int
    """The value is published rounded to a multiple of this."""
    fine_step: float | None = None
    fine_below: float = 0
    """Finer step used for values under ``fine_below``."""

    def step_at(self, value: float) -> float:
        """Return the rounding step that applies to ``value``."""
        if self.fine_step is not None and value < self.fine_below:
            return self.fine_step
        return self.step

    def rounded(self, value: float) -> float:
        """Return ``value`` rounded to its step."""
        step = self.step_at(value)
        return round(round(value / step) * step, 3)


ROOM_SENSORS: tuple[RoomSensorDescription, ...] = (
    RoomSensorDescription(
        key="target_illuminance",
        entity_category=EntityCategory.DIAGNOSTIC,
        device_class=SensorDeviceClass.ILLUMINANCE,
        native_unit_of_measurement=LIGHT_LUX,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value=lambda s: s.plan.total_lux,
        step=PUBLISH_STEP_LUX,
    ),
    RoomSensorDescription(
        key="target_color_temperature",
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=KELVIN,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        icon="mdi:thermometer-lines",
        value=lambda s: s.plan.target.cct_kelvin,
        step=PUBLISH_STEP_KELVIN,
    ),
    RoomSensorDescription(
        key="melanopic_edi",
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=LIGHT_LUX,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        icon="mdi:eye-outline",
        value=lambda s: s.plan.edi,
        step=PUBLISH_STEP_LUX,
        fine_step=PUBLISH_FINE_STEP_LUX,
        fine_below=PUBLISH_FINE_BELOW_LUX,
    ),
    RoomSensorDescription(
        key="requested_lumens",
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=LUMEN,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        icon="mdi:lightbulb-on-outline",
        value=lambda s: s.plan.distribution.requested_lumens,
        step=PUBLISH_STEP_LUMENS,
    ),
    RoomSensorDescription(
        key="missing_lumens",
        native_unit_of_measurement=LUMEN,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:lightbulb-alert-outline",
        value=lambda s: s.plan.unmet_lumens,
        step=PUBLISH_STEP_LUMENS,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CircadianConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the phase sensor, then each room's sensors."""
    coordinator = entry.runtime_data
    async_add_entities([PhaseSensor(coordinator)])
    for room_id in coordinator.rooms:
        async_add_entities(
            [
                *(RoomValueSensor(coordinator, room_id, desc) for desc in ROOM_SENSORS),
                DecisionSensor(coordinator, room_id),
                # An outdoor room follows the darkness, not the phases.
                *(
                    [RoomPhaseSensor(coordinator, room_id)]
                    if coordinator.rooms[room_id].outdoor is None
                    else []
                ),
            ],
            config_subentry_id=room_id,
        )


class ThrottledAttributes(CoordinatorEntity["CircadianCoordinator"], SensorEntity):
    """A sensor that writes at once what the history keeps, and the rest once a minute.

    Home Assistant adds a history row for every write that changes an attribute,
    even an unrecorded one, and those change at almost every computation.
    """

    _written: tuple[Any, ...] | None = None
    _written_at: datetime | None = None

    def _recorded(self) -> tuple[Any, ...]:
        """Return what the history keeps: availability, state and recorded attributes."""
        attributes = {
            key: value
            for key, value in (self.extra_state_attributes or {}).items()
            if key not in self._unrecorded_attributes
        }
        return self.available, self.native_value, attributes

    @callback
    def _handle_coordinator_update(self) -> None:
        """Write the state unless only unrecorded attributes changed, too recently."""
        now, recorded = dt_util.utcnow(), self._recorded()
        if (
            self._written_at is not None
            and recorded == self._written
            and now - self._written_at < PUBLISH_ATTRIBUTES_INTERVAL
        ):
            return
        self._written, self._written_at = recorded, now
        super()._handle_coordinator_update()


class PhaseSensor(ThrottledAttributes, CircadianEntity):
    """Circadian phase of the household, with the layer shares of the moment."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [phase.value for phase in Phase]  # noqa: RUF012 - read only
    _attr_icon = "mdi:sun-clock-outline"
    # They change at almost every computation: current state only, not the history.
    _unrecorded_attributes = frozenset({"hours_to_bedtime", "sun_elevation", "layer_weights"})

    def __init__(self, coordinator: CircadianCoordinator) -> None:
        """Household sensor."""
        super().__init__(coordinator, "phase")

    @property
    def native_value(self) -> str | None:
        """Return the phase."""
        data = self.coordinator.data
        return data.clock.phase.value if data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Hours to bedtime, sun and layer shares (before each room's Task share)."""
        data = self.coordinator.data
        if not data:
            return None
        weights = layer_weights(
            phase=data.clock.phase,
            sun_elevation=data.sun_elevation,
            hours_to_bedtime=data.clock.hours_to_bedtime,
        )
        return {
            "bedtime": self.coordinator.bedtime.isoformat(),
            "wake_time": self.coordinator.wake_time.isoformat(),
            "profile": self.coordinator.profile.name,
            "hours_to_bedtime": round(data.clock.hours_to_bedtime, 2),
            "sun_elevation": round(data.sun_elevation, 1),
            "sun_rising": data.sun_rising,
            "layer_weights": {layer.value: round(share, 3) for layer, share in weights.items()},
        }


class RoomPhaseSensor(RoomEntity, SensorEntity):
    """Circadian phase of a room, which may have its own bedtime and wake time."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [phase.value for phase in Phase]  # noqa: RUF012 - read only

    def __init__(self, coordinator: CircadianCoordinator, room_id: str) -> None:
        """Room sensor (the dashboard card finds the household by the key ``phase``)."""
        super().__init__(coordinator, room_id, "room_phase")

    @property
    def _timing(self) -> RoomTiming | None:
        return self.state_data.timing if self.state_data else None

    @property
    def native_value(self) -> str | None:
        """Return the phase."""
        return self._timing.clock.phase.value if self._timing else None

    @property
    def icon(self) -> str:
        """Show the wait for a first motion."""
        pending = self._timing is not None and self._timing.wake_pending
        return "mdi:motion-sensor" if pending else "mdi:bed-clock"

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Times the room follows, and whether it waits for a first motion."""
        if not (timing := self._timing):
            return None
        return {
            "bedtime": timing.bedtime.isoformat(),
            "wake_time": timing.wake_time.isoformat(),
            "wake_pending": timing.wake_pending,
        }


class RoomValueSensor(RoomEntity, SensorEntity):
    """A number computed for the room, published only when it visibly changes.

    The room is computed every few seconds; writing each result would fill the
    history. Only the published state is filtered: the lamps follow the plan.
    """

    entity_description: RoomSensorDescription

    def __init__(
        self, coordinator: CircadianCoordinator, room_id: str, description: RoomSensorDescription
    ) -> None:
        """Room sensor."""
        super().__init__(coordinator, room_id, description.key)
        self.entity_description = description
        self._publish()

    def _rounded(self) -> float | None:
        """Return the value from the last computation, rounded to its step."""
        state = self.state_data
        if state is None:
            return None
        return self.entity_description.rounded(self.entity_description.value(state))

    def _publish(self) -> None:
        """Take the last computation as the published value."""
        self._attr_native_value = self._rounded()
        self._published_available = self.available
        self._published_at = dt_util.utcnow()

    def _worth_publishing(self) -> bool:
        """Return whether the last computation differs enough from the published value."""
        if self.available != self._published_available:
            return True
        new, old = self._rounded(), self._attr_native_value
        if new is None or old is None:
            return new is not old
        if dt_util.utcnow() - self._published_at >= PUBLISH_MAX_AGE:
            return True
        # Reaching or leaving 0 always passes: it is at least one step, and 100 %.
        step = self.entity_description.step_at(min(new, old))
        # Rounded: 0.4 and 0.5 are one step apart in spite of binary fractions.
        return round(abs(new - old), 3) >= max(step, PUBLISH_MIN_CHANGE * old)

    @callback
    def _handle_coordinator_update(self) -> None:
        """Write the state only when it is worth it."""
        if self._worth_publishing():
            self._publish()
            super()._handle_coordinator_update()


class DecisionSensor(ThrottledAttributes, RoomEntity):
    """Why the room is lit or not, with the planned lamp settings."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [reason.value for reason in Reason]  # noqa: RUF012 - read only
    _attr_icon = "mdi:head-question-outline"
    # They change at almost every computation: current state only, not the history.
    _unrecorded_attributes = frozenset(
        {
            "daylight_compensation",
            "daylight_lux",
            "lamps",
            "manual_parts",
            "measured_lux",
            "measured_lux_raw",
            "measured_lux_source",
            "sensor_value",
            "threshold_lux",
        }
    )

    def __init__(self, coordinator: CircadianCoordinator, room_id: str) -> None:
        """Room sensor."""
        super().__init__(coordinator, room_id, "decision")

    def _sensor_value(self) -> float | str | None:
        """Raw reading of the light sensor, before any calibration."""
        sensor = self.room.illuminance_sensor
        state = self.hass.states.get(sensor) if sensor else None
        if state is None:
            return None
        try:
            return float(state.state)
        except ValueError:
            return state.state

    @property
    def native_value(self) -> str | None:
        """Return the reason of the last decision."""
        state = self.state_data
        return state.decision.reason.value if state else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Measured level, threshold, scene and the plan for each lamp."""
        state = self.state_data
        if not state:
            return None
        decision = state.decision
        reading = state.reading
        settings = state.plan.distribution.settings
        shares = self.coordinator.lamp_shares(self.room_id)
        watch = self.coordinator.anomalies.get(self.room_id)
        lamps = {
            lamp.lamp_id: {
                "layer": lamp.layer.value,
                "kind": capabilities(self.hass.states.get(lamp.lamp_id)).kind,
                "lumens": round(settings[lamp.lamp_id].lumens) if lamp.lamp_id in settings else 0,
                "level_pct": round(settings[lamp.lamp_id].level * 100, 1)
                if lamp.lamp_id in settings
                else 0,
                # Lux the lamp adds at the room's sensor, per 1000 lm (learned or estimated).
                "sensor_lux_per_1000_lm": round(shares.get(lamp.lamp_id, 0.0) * 1000, 2),
                # Shares of the room's light the lamp's layer carries for absent layers.
                "share_from": {
                    origin.value: round(share, 3)
                    for origin, share in state.plan.share_from(lamp.layer).items()
                },
            }
            for lamp in self.room.room.lamps
        }
        return {
            "light_needed": decision.light_needed,
            "measured_lux": None if state.measured_lux is None else round(state.measured_lux, 1),
            "sensor_value": self._sensor_value(),
            "measured_lux_raw": reading.raw if reading else None,
            "measured_lux_source": {
                "entity": reading.entity,
                "rank": reading.rank,
                "held": reading.held,
            }
            if reading
            else None,
            "fallback_since": state.fallback_since.isoformat() if state.fallback_since else None,
            "threshold_lux": round(decision.threshold_lux, 1)
            if decision.threshold_lux is not None
            else None,
            "scene": self.coordinator.controls[self.room_id].scene.value,
            "profile": self.coordinator.profile_for(self.room).name,
            "daylight_compensation": self.coordinator.daylight_status.get(self.room_id),
            "daylight_lux": round(state.plan.daylight_lux, 1),
            "edi_capped": state.plan.capped,
            "not_allowed_by": state.not_allowed_by,
            "manual_lamps": list(state.manual_lamps),
            # Lamps where only the brightness or only the colour was changed by hand.
            "manual_parts": {
                lamp: sorted(parts)
                for lamp, parts in state.manual_parts.items()
                if parts != ALL_PARTS
            },
            "intensity_pct": self.coordinator.controls[self.room_id].intensity,
            "adaptation": self.coordinator.controls[self.room_id].adapt,
            "unavailable_lamps": list(state.unavailable_lamps),
            "adopted_lamps": list(state.adopted_lamps),
            # Gap between the measured light and the lamps (lamp_without_effect,
            # light_without_lamp), the lamps concerned and the switch-offs sent again.
            "anomaly": watch.anomaly if watch else None,
            "anomaly_lamps": list(watch.lamps) if watch else [],
            "anomaly_details": dict(watch.details) if watch and watch.anomaly else {},
            "switch_off_retries": watch.retries if watch else 0,
            # Sensor settings by period: current period and last switch (time, result).
            "sensor_settings": {
                "period": self.coordinator.period_settings.period_of(self.room_id),
                "last_switch": self.coordinator.period_settings.last_switch.get(self.room_id),
            }
            if self.room.period_settings
            else None,
            "lamps": lamps,
        }
