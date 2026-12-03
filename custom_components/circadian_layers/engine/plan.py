"""One call that turns a room description and a moment into lamp settings."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from .curves import CircadianProfile, RoomTarget, VisualTargets, apply_edi_cap, room_target
from .defaults import DEFAULT_UTILISATION_FACTOR, Layer
from .distribution import Distribution, Lamp, distribute, resolve_weights
from .layers import layer_weights
from .photometry import lumens_for_lux, lux_for_lumens
from .schedule import CircadianClock


@dataclass(frozen=True)
class Room:
    """Static description of a room."""

    area_m2: float
    targets: VisualTargets
    lamps: tuple[Lamp, ...]
    task_share: float = 0.0
    utilisation: float = DEFAULT_UTILISATION_FACTOR
    sleeping_room: bool = False
    need_factor: float = 1.0
    night_fallback_to_ambient: bool = True
    """At night, without a Night lamp: dim ambient light (True) or nothing (False)."""


@dataclass(frozen=True)
class RoomPlan:
    """Everything the engine decided for a room at one moment."""

    target: RoomTarget
    weights: dict[Layer, float]
    """Layer shares after fallback to the layers present in the room."""
    layer_lux: dict[Layer, float]
    """Horizontal lux per layer after the circadian cap."""
    edi: float
    """Estimated melanopic EDI at the eye (conservative)."""
    capped: bool
    distribution: Distribution
    area_m2: float
    utilisation: float

    @property
    def unmet_lumens(self) -> float:
        """Lumens the lamps could not produce (for the diagnostic sensor)."""
        return self.distribution.unmet_lumens

    @property
    def unmet_lux(self) -> float:
        """Horizontal lux missing because the lamps could not produce enough."""
        return lux_for_lumens(self.unmet_lumens, self.area_m2, self.utilisation)

    @property
    def total_lux(self) -> float:
        """Horizontal lux requested from all layers."""
        return sum(self.layer_lux.values())


def plan_room(
    room: Room,
    clock: CircadianClock,
    *,
    sun_elevation: float,
    profile: CircadianProfile,
    lamps: Sequence[Lamp] | None = None,
) -> RoomPlan:
    """Compute target, layer shares, circadian cap and lamp settings.

    ``lamps`` overrides ``room.lamps`` (for example to leave out lamps under
    manual control).
    """
    lamps = tuple(room.lamps if lamps is None else lamps)
    target = room_target(
        phase=clock.phase,
        hours_to_bedtime=clock.hours_to_bedtime,
        sun_elevation=sun_elevation,
        targets=room.targets,
        profile=profile,
        sleeping_room=room.sleeping_room,
        need_factor=room.need_factor,
    )
    raw = layer_weights(
        phase=clock.phase,
        sun_elevation=sun_elevation,
        hours_to_bedtime=clock.hours_to_bedtime,
        task_share=room.task_share,
    )
    weights = resolve_weights(
        raw,
        {lamp.layer for lamp in lamps},
        no_fallback=() if room.night_fallback_to_ambient else (Layer.NIGHT,),
    )
    capped = apply_edi_cap(
        {layer: target.visual_lux * share for layer, share in weights.items()},
        target.cct_kelvin,
        target.edi_cap,
        task_exempt=profile.task_exempt,
    )
    budgets = {
        layer: lumens_for_lux(lux, room.area_m2, room.utilisation)
        for layer, lux in capped.layer_lux.items()
    }
    return RoomPlan(
        target=target,
        weights=weights,
        layer_lux=capped.layer_lux,
        edi=capped.edi,
        capped=capped.capped,
        distribution=distribute(budgets, lamps),
        area_m2=room.area_m2,
        utilisation=room.utilisation,
    )
