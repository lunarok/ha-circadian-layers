"""One call that turns a room description and a moment into lamp settings."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field, replace

from ._math import smoothstep
from .curves import CircadianProfile, RoomTarget, VisualTargets, apply_edi_cap, room_target
from .daylight import lamp_lux_needed
from .defaults import (
    CEILING_SPILL_END_HOURS,
    DEFAULT_UTILISATION_FACTOR,
    EVENING_WINDOW_HOURS,
    Layer,
    Phase,
)
from .distribution import (
    Distribution,
    Lamp,
    distribute,
    distribute_level,
    resolve_shares,
)
from .layers import evening_factor, layer_weights
from .melanopic import melanopic_edi
from .photometry import lumens_for_lux, lux_for_lumens
from .scenes import CINEMA_LUX, CLEANING_CCT, WORK_TASK_SHARE, Scene
from .schedule import CircadianClock


def ceiling_spill(hours_to_bedtime: float) -> float:
    """Share of its spare output the Ceiling layer lends to saturated layers.

    All of it during the day, fading through the circadian evening to none from
    ``CEILING_SPILL_END_HOURS`` before bedtime.
    """
    return 1.0 - smoothstep(EVENING_WINDOW_HOURS, CEILING_SPILL_END_HOURS, hours_to_bedtime)


def task_stands_in(lamps: Sequence[Lamp]) -> bool:
    """Return True when the room's Task lamps stand in for missing Ambient lamps.

    A room with Ceiling and Task lamps but no Ambient lamp would otherwise keep
    lighting from the ceiling until bedtime. Presence then lights its Task lamps
    too, but they only get the evening part of the shares (``plan_room``'s
    ``task_stand_in``): nothing during the day, more and more along the evening.
    """
    layers = {lamp.layer for lamp in lamps}
    return Layer.CEILING in layers and Layer.TASK in layers and Layer.AMBIENT not in layers


NIGHT_CLOCK = CircadianClock(phase=Phase.NIGHT, hours_to_bedtime=0.0, hours_since_bedtime=0.0)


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
    max_cct: float | None = None
    """Coldest white the room may get, in kelvin (None: no ceiling)."""

    def capped_cct(self, kelvin: float) -> float:
        """Return ``kelvin`` held under the room's coldest white."""
        return min(kelvin, self.max_cct) if self.max_cct else kelvin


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
    daylight_lux: float = 0.0
    """Daylight the lamps did not have to make up (closed loop; 0 when off)."""
    share_origins: dict[Layer, dict[Layer, float]] = field(default_factory=dict)
    """For each layer, its share split by the layer it was meant for (fallbacks)."""

    def share_from(self, layer: Layer) -> dict[Layer, float]:
        """Return the shares ``layer`` received on behalf of other, absent layers."""
        return {
            origin: share
            for origin, share in self.share_origins.get(layer, {}).items()
            if origin is not layer and share > 0
        }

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
    scene: Scene = Scene.NORMAL,
    sun_rising: bool = True,
    daylight_lux: float | None = None,
    task_stand_in: bool = False,
) -> RoomPlan:
    """Compute target, layer shares, circadian cap and lamp settings.

    ``lamps`` overrides ``room.lamps`` (for example to leave out lamps under
    manual control). ``scene`` changes the plan as described in ``scenes``.
    ``daylight_lux`` (closed loop) is the daylight measured in the room: the
    lamps only make up the rest of the target, in the normal and work scenes
    and outside the night. The target itself is unchanged.
    ``task_stand_in`` marks the Task lamps of ``lamps`` as lit by presence only
    to stand in for lower layers in the evening (a room without Ambient lamps):
    they get the evening part of the shares, along the evening ramp.
    """
    lamps = tuple(room.lamps if lamps is None else lamps)
    if scene is Scene.CLEANING:
        return _full_output(room, lamps, clock)
    if scene is Scene.SLEEP:
        clock = NIGHT_CLOCK
    elif scene is Scene.WORK:
        room = replace(
            room,
            task_share=max(room.task_share, WORK_TASK_SHARE),
            targets=replace(room.targets, evening=room.targets.day, morning=None),
        )
    elif scene is Scene.CINEMA:
        room = replace(
            room,
            targets=replace(
                room.targets,
                day=min(CINEMA_LUX, room.targets.day),
                evening=min(CINEMA_LUX, room.targets.evening),
                morning=None
                if room.targets.morning is None
                else min(CINEMA_LUX, room.targets.morning),
            ),
        )
    target = room_target(
        phase=clock.phase,
        hours_to_bedtime=clock.hours_to_bedtime,
        sun_elevation=sun_elevation,
        targets=room.targets,
        profile=profile,
        sleeping_room=room.sleeping_room,
        need_factor=room.need_factor,
        sun_rising=sun_rising,
    )
    if room.max_cct and target.cct_kelvin > room.max_cct:
        target = replace(target, cct_kelvin=room.max_cct)
    raw = layer_weights(
        phase=clock.phase,
        sun_elevation=sun_elevation,
        hours_to_bedtime=clock.hours_to_bedtime,
        task_share=room.task_share,
    )
    if scene is Scene.CINEMA and clock.phase is not Phase.NIGHT:
        raw = {Layer.AMBIENT: 1.0}
    present = {lamp.layer for lamp in lamps}
    shares = resolve_shares(
        raw,
        present - {Layer.TASK} if task_stand_in else present,
        no_fallback=() if room.night_fallback_to_ambient else (Layer.NIGHT,),
        evening=evening_factor(clock.phase, clock.hours_to_bedtime),
        stand_in=(Layer.TASK,) if task_stand_in and Layer.TASK in present else (),
    )
    weights = shares.weights
    lamp_lux = target.visual_lux
    daylight = 0.0
    if daylight_lux and clock.phase is not Phase.NIGHT and scene in (Scene.NORMAL, Scene.WORK):
        lamp_lux = lamp_lux_needed(target.visual_lux, daylight_lux)
        daylight = target.visual_lux - lamp_lux
    capped = apply_edi_cap(
        {layer: lamp_lux * share for layer, share in weights.items()},
        target.cct_kelvin,
        target.edi_cap,
        task_exempt=profile.task_exempt,
        task_own_share=shares.own_share(Layer.TASK) / weights[Layer.TASK]
        if weights.get(Layer.TASK)
        else 1.0,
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
        distribution=distribute(
            budgets, lamps, spill_into_ceiling=ceiling_spill(clock.hours_to_bedtime)
        ),
        area_m2=room.area_m2,
        utilisation=room.utilisation,
        daylight_lux=daylight,
        share_origins=shares.origins,
    )


def plan_fixed_level(
    room: Room,
    clock: CircadianClock,
    *,
    level: float,
    kelvin: float,
    lamps: Sequence[Lamp] | None = None,
    scene: Scene = Scene.NORMAL,
) -> RoomPlan:
    """Every lamp at ``level`` of its output and one colour temperature (outdoor rooms).

    No circadian target or cap: the melanopic EDI is meaningless outside. The
    cleaning scene still puts every lamp at full output.
    """
    lamps = tuple(room.lamps if lamps is None else lamps)
    if scene is Scene.CLEANING:
        level = 1.0
    distribution = distribute_level(level, lamps)
    layer_lux = {
        layer: lux_for_lumens(lumens, room.area_m2, room.utilisation)
        for layer, lumens in distribution.layer_lumens.items()
    }
    total = distribution.delivered_lumens
    return RoomPlan(
        target=RoomTarget(
            phase=clock.phase, visual_lux=sum(layer_lux.values()), cct_kelvin=kelvin, edi_cap=None
        ),
        weights={layer: lumens / total for layer, lumens in distribution.layer_lumens.items()}
        if total
        else {},
        layer_lux=layer_lux,
        edi=0.0,
        capped=False,
        distribution=distribution,
        area_m2=room.area_m2,
        utilisation=room.utilisation,
    )


def _full_output(room: Room, lamps: Sequence[Lamp], clock: CircadianClock) -> RoomPlan:
    """Every lamp at full output (cleaning scene), without circadian cap."""
    capacity: dict[Layer, float] = {}
    for lamp in lamps:
        capacity[lamp.layer] = capacity.get(lamp.layer, 0.0) + lamp.max_lumens
    total = sum(capacity.values())
    layer_lux = {
        layer: lux_for_lumens(lumens, room.area_m2, room.utilisation)
        for layer, lumens in capacity.items()
    }
    visual = sum(layer_lux.values())
    cct = room.capped_cct(CLEANING_CCT)
    return RoomPlan(
        target=RoomTarget(phase=clock.phase, visual_lux=visual, cct_kelvin=cct, edi_cap=None),
        weights={layer: lumens / total for layer, lumens in capacity.items()} if total else {},
        layer_lux=layer_lux,
        edi=melanopic_edi(layer_lux, cct, conservative=True),
        capped=False,
        distribution=distribute(capacity, lamps),
        area_m2=room.area_m2,
        utilisation=room.utilisation,
    )
