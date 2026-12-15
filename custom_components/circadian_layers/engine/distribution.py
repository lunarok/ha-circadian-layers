"""Splitting lumens between layers and between the lamps of each layer.

Rule "B" of the specification:

1. a layer with a share but no lamp gives its share to a fallback layer; in
   the evening the fallback moves progressively to a lower layer (Task before
   Ceiling for a room without Ambient lamps);
2. each layer gets its lumen budget; a layer that cannot produce its budget
   (all lamps at 100 %) passes the excess to the other active layers;
3. inside a layer, lamps get lumens **in proportion to their maximum lumens**
   (same output level for all, so the light stays even), or, when a lamp of the
   layer is marked primary, the primary lamp first and the others as top-up;
4. a lamp asked for less than its minimum level is either raised to its minimum
   (if the request is at least half of it) or switched off, and its lumens go to
   the other lamps of the layer;
5. a lamp that can only be switched on or off (no dimming) comes last in its
   layer: it goes on, at full output, only when the dimmable lamps of the layer
   cannot produce the budget and what is left is at least its threshold of its
   own output; the dimmable lamps then share what it does not cover.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from ._math import clamp
from .defaults import (
    DEFAULT_MIN_LEVEL,
    DEFAULT_ONOFF_THRESHOLD,
    LAYER_EVENING_FALLBACK,
    LAYER_FALLBACK,
    Layer,
)

_EPSILON = 1e-9


@dataclass(frozen=True)
class Lamp:
    """A lamp as the engine sees it."""

    lamp_id: str
    layer: Layer
    max_lumens: float
    min_level: float = DEFAULT_MIN_LEVEL
    """Lowest stable output level (0-1); below it the lamp flickers or goes out."""
    primary: bool = False
    switch_only: bool = False
    """The lamp can only be switched on or off (no brightness)."""
    onoff_threshold: float = DEFAULT_ONOFF_THRESHOLD
    """On/off lamps: share of their own output that must still be needed for them to go on."""

    def __post_init__(self) -> None:
        """Validate values."""
        if self.max_lumens <= 0:
            raise ValueError(f"{self.lamp_id}: max_lumens must be positive")
        if not 0 <= self.min_level < 1:
            raise ValueError(f"{self.lamp_id}: min_level must be in [0, 1)")


@dataclass(frozen=True)
class LampSetting:
    """Output requested from one lamp."""

    lamp_id: str
    layer: Layer
    lumens: float
    level: float
    """Output level, 0-1 of the lamp's maximum lumens. 0 means off."""

    @property
    def is_on(self) -> bool:
        """Return True when the lamp should be on."""
        return self.level > 0


@dataclass(frozen=True)
class Distribution:
    """Result of a distribution."""

    settings: dict[str, LampSetting]
    requested_lumens: float
    delivered_lumens: float
    layer_lumens: dict[Layer, float]
    """Lumens actually delivered by each layer."""

    @property
    def unmet_lumens(self) -> float:
        """Lumens the room could not produce (lamps saturated or below minimum)."""
        return max(0.0, self.requested_lumens - self.delivered_lumens)


@dataclass(frozen=True)
class ResolvedShares:
    """Layer shares after fallback, with where each share comes from."""

    weights: dict[Layer, float]
    """Share of each layer present in the room; sums to 1 (or empty)."""
    origins: dict[Layer, dict[Layer, float]]
    """For each present layer, its share split by the layer it was meant for."""

    def own_share(self, layer: Layer) -> float:
        """Return the part of ``layer``'s share that was meant for ``layer`` itself."""
        return self.origins.get(layer, {}).get(layer, 0.0)


def _fallback_target(layer: Layer, order: Iterable[Layer], present: set[Layer]) -> Layer | None:
    if layer in present:
        return layer
    return next((fb for fb in order if fb in present), None)


def resolve_shares(
    weights: Mapping[Layer, float],
    present_layers: Iterable[Layer],
    *,
    no_fallback: Iterable[Layer] = (),
    evening: float = 0.0,
    stand_in: Iterable[Layer] = (),
) -> ResolvedShares:
    """Move the share of absent layers to their fallback and renormalise.

    Layers listed in ``no_fallback`` lose their share when they have no lamp
    instead of passing it on. ``evening`` (0-1, the circadian evening ramp)
    moves that part of every share to the evening fallback order
    (``LAYER_EVENING_FALLBACK``): without Ambient lamps, the Ambient share goes
    to the Task layer rather than to the Ceiling as bedtime nears.

    Layers in ``stand_in`` have lamps that only stand in for lower layers in the
    evening: they take part in the evening part of the shares only, their own
    share included, and count as absent for the rest.
    """
    stand_in = set(stand_in)
    full = set(present_layers) - stand_in
    evening_present = full | stand_in
    no_fallback = set(no_fallback)
    evening = clamp(evening)
    origins: dict[Layer, dict[Layer, float]] = {}

    def give(layer: Layer, weight: float, order: Iterable[Layer], present: set[Layer]) -> None:
        if weight <= _EPSILON:
            return
        if layer not in present and layer in no_fallback:
            return
        target = _fallback_target(layer, order, present)
        if target is not None:
            bucket = origins.setdefault(target, {})
            bucket[layer] = bucket.get(layer, 0.0) + weight

    for layer, weight in weights.items():
        if weight <= 0:
            continue
        give(layer, weight * (1 - evening), LAYER_FALLBACK[layer], full)
        give(layer, weight * evening, LAYER_EVENING_FALLBACK[layer], evening_present)
    total = sum(sum(parts.values()) for parts in origins.values())
    if total <= _EPSILON:
        return ResolvedShares({}, {})
    origins = {
        target: {layer: w / total for layer, w in parts.items()}
        for target, parts in origins.items()
    }
    return ResolvedShares(
        weights={target: sum(parts.values()) for target, parts in origins.items()},
        origins=origins,
    )


def resolve_weights(
    weights: Mapping[Layer, float],
    present_layers: Iterable[Layer],
    *,
    no_fallback: Iterable[Layer] = (),
    evening: float = 0.0,
    stand_in: Iterable[Layer] = (),
) -> dict[Layer, float]:
    """Return only the layer shares of :func:`resolve_shares`."""
    return resolve_shares(
        weights, present_layers, no_fallback=no_fallback, evening=evening, stand_in=stand_in
    ).weights


def _spill_saturated(
    budgets: Mapping[Layer, float], capacities: Mapping[Layer, float]
) -> dict[Layer, float]:
    """Clamp layer budgets to their capacity and pass the excess to other layers.

    Excess goes to layers that already have a budget, in proportion to it. What
    no layer can absorb is dropped (reported later as unmet lumens).
    """
    result = {layer: max(0.0, b) for layer, b in budgets.items()}
    while True:
        excess = 0.0
        for layer, budget in result.items():
            cap = capacities.get(layer, 0.0)
            if budget > cap:
                excess += budget - cap
                result[layer] = cap
        if excess <= _EPSILON:
            return result
        open_layers = {
            layer: budget
            for layer, budget in result.items()
            if budget > 0 and budget < capacities.get(layer, 0.0) - _EPSILON
        }
        total = sum(open_layers.values())
        if total <= _EPSILON:
            return result
        for layer, budget in open_layers.items():
            result[layer] = budget + excess * budget / total


def _settle_minimum(lamp: Lamp, level: float) -> float:
    """Apply the minimum level rule to a single requested level."""
    if level <= _EPSILON:
        return 0.0
    if level >= lamp.min_level:
        return min(level, 1.0)
    return lamp.min_level if level >= lamp.min_level / 2 else 0.0


def _proportional(budget: float, lamps: Sequence[Lamp]) -> dict[str, float]:
    """Give every lamp the same output level, dropping lamps that would go under their minimum."""
    active = list(lamps)
    levels = {lamp.lamp_id: 0.0 for lamp in lamps}
    while active:
        capacity = sum(lamp.max_lumens for lamp in active)
        level = min(1.0, budget / capacity)
        below = [lamp for lamp in active if lamp.min_level > level]
        if not below or len(active) == 1:
            for lamp in active:
                levels[lamp.lamp_id] = _settle_minimum(lamp, level)
            return levels
        # Switch off the most demanding lamp (highest minimum, then the weakest)
        # and give its share to the others.
        drop = max(below, key=lambda lamp: (lamp.min_level, -lamp.max_lumens))
        active.remove(drop)
    return levels


def _primary_first(budget: float, lamps: Sequence[Lamp]) -> dict[str, float]:
    """Fill the primary lamp first, then the others from the strongest to the weakest."""
    ordered = sorted(lamps, key=lambda lamp: (not lamp.primary, -lamp.max_lumens))
    levels: dict[str, float] = {}
    remaining = budget
    for lamp in ordered:
        level = _settle_minimum(lamp, min(1.0, max(0.0, remaining) / lamp.max_lumens))
        levels[lamp.lamp_id] = level
        remaining -= level * lamp.max_lumens
    return levels


def _switched_on(budget: float, lamps: Sequence[Lamp]) -> set[str]:
    """Return the on/off lamps of a layer that go on for ``budget`` lumens.

    Dimmable lamps come first. An on/off lamp goes on, at full output, only when
    what they cannot give is at least its threshold of its own output.
    """
    capacity = sum(lamp.max_lumens for lamp in lamps if not lamp.switch_only)
    switched = sorted(
        (lamp for lamp in lamps if lamp.switch_only), key=lambda lamp: -lamp.max_lumens
    )
    on: set[str] = set()
    covered = 0.0
    for lamp in switched:
        short = budget - capacity - covered
        if short > _EPSILON and short / lamp.max_lumens >= lamp.onoff_threshold - 1e-9:
            on.add(lamp.lamp_id)
            covered += lamp.max_lumens
    return on


def _with_switch_only(budget: float, lamps: Sequence[Lamp], on: set[str]) -> dict[str, float]:
    """Put the on/off lamps of ``on`` at full output; dimmable lamps give the rest."""
    dimmable = [lamp for lamp in lamps if not lamp.switch_only]
    levels: dict[str, float] = {}
    covered = 0.0
    for lamp in lamps:
        if lamp.switch_only:
            levels[lamp.lamp_id] = 1.0 if lamp.lamp_id in on else 0.0
            covered += lamp.max_lumens if lamp.lamp_id in on else 0.0
    rest = max(0.0, budget - covered)
    if dimmable:
        if any(lamp.primary for lamp in dimmable):
            levels.update(_primary_first(rest, dimmable))
        else:
            levels.update(_proportional(rest, dimmable))
    return levels


def distribute(
    layer_budgets: Mapping[Layer, float],
    lamps: Sequence[Lamp],
    *,
    spill_into_ceiling: float = 1.0,
) -> Distribution:
    """Split lumen budgets per layer between the lamps of the room.

    ``layer_budgets`` should already be resolved with :func:`resolve_weights`
    (budgets for layers without lamps are dropped). Returns a setting for every
    lamp, including lamps that stay off. ``spill_into_ceiling`` (0-1) is how much
    of its spare output the Ceiling layer may lend to saturated layers: in the
    evening the light should come from lower down, not from the ceiling.
    """
    by_layer: dict[Layer, list[Lamp]] = {}
    for lamp in lamps:
        by_layer.setdefault(lamp.layer, []).append(lamp)
    # On/off lamps are decided on their layer's own budget; those that stay off
    # do not count as capacity, so the layer's share flows to the other layers.
    switched_on = {
        layer: _switched_on(max(0.0, layer_budgets.get(layer, 0.0)), members)
        for layer, members in by_layer.items()
        if any(lamp.switch_only for lamp in members)
    }
    capacities = {
        layer: sum(
            lamp.max_lumens
            for lamp in members
            if not lamp.switch_only or lamp.lamp_id in switched_on.get(layer, ())
        )
        for layer, members in by_layer.items()
    }
    requested = sum(max(0.0, b) for b in layer_budgets.values())
    if Layer.CEILING in capacities and spill_into_ceiling < 1.0:
        own = min(max(0.0, layer_budgets.get(Layer.CEILING, 0.0)), capacities[Layer.CEILING])
        spare = capacities[Layer.CEILING] - own
        capacities[Layer.CEILING] = own + spare * max(0.0, spill_into_ceiling)
    budgets = _spill_saturated(
        {layer: b for layer, b in layer_budgets.items() if layer in by_layer}, capacities
    )

    settings: dict[str, LampSetting] = {}
    layer_lumens: dict[Layer, float] = {}
    for layer, members in by_layer.items():
        budget = budgets.get(layer, 0.0)
        if any(lamp.switch_only for lamp in members):
            levels = _with_switch_only(budget, members, switched_on[layer])
        elif any(lamp.primary for lamp in members):
            levels = _primary_first(budget, members)
        else:
            levels = _proportional(budget, members)
        delivered = 0.0
        for lamp in members:
            level = levels[lamp.lamp_id]
            lumens = level * lamp.max_lumens
            delivered += lumens
            settings[lamp.lamp_id] = LampSetting(lamp.lamp_id, layer, lumens, level)
        layer_lumens[layer] = delivered

    return Distribution(
        settings=settings,
        requested_lumens=requested,
        delivered_lumens=sum(layer_lumens.values()),
        layer_lumens=layer_lumens,
    )


def distribute_level(level: float, lamps: Sequence[Lamp]) -> Distribution:
    """Put every lamp at the same ``level`` of its own output (outdoor rooms).

    On/off lamps go on for any level above zero; dimmable lamps follow the
    minimum level rule.
    """
    settings: dict[str, LampSetting] = {}
    layer_lumens: dict[Layer, float] = {}
    requested = 0.0
    for lamp in lamps:
        if lamp.switch_only:
            # Outdoors the level is the user's own choice: any level lights them.
            lamp_level = 1.0 if level > _EPSILON else 0.0
        else:
            lamp_level = _settle_minimum(lamp, min(1.0, level))
        lumens = lamp_level * lamp.max_lumens
        requested += max(0.0, min(1.0, level)) * lamp.max_lumens
        settings[lamp.lamp_id] = LampSetting(lamp.lamp_id, lamp.layer, lumens, lamp_level)
        layer_lumens[lamp.layer] = layer_lumens.get(lamp.layer, 0.0) + lumens
    return Distribution(
        settings=settings,
        requested_lumens=requested,
        delivered_lumens=sum(layer_lumens.values()),
        layer_lumens=layer_lumens,
    )
