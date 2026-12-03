"""Small numeric helpers shared by the engine modules."""

from __future__ import annotations

from collections.abc import Sequence
from itertools import pairwise


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    """Clamp ``value`` to ``[low, high]``."""
    return max(low, min(high, value))


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    """Return a smooth 0 to 1 transition of ``x`` between two edges.

    The result is 0 at ``edge0``, 1 at ``edge1``, with zero slope at both ends,
    which avoids visible kinks when a weight starts or stops changing. Edges may
    be given in decreasing order.
    """
    if edge0 == edge1:
        return 1.0 if x >= edge1 else 0.0
    t = clamp((x - edge0) / (edge1 - edge0))
    return t * t * (3.0 - 2.0 * t)


def interpolate(points: Sequence[tuple[float, float]], x: float) -> float:
    """Linearly interpolate ``x`` on ``points`` sorted by increasing x, clamped at the ends."""
    if not points:
        raise ValueError("points must not be empty")
    if x <= points[0][0]:
        return points[0][1]
    if x >= points[-1][0]:
        return points[-1][1]
    for (x0, y0), (x1, y1) in pairwise(points):
        if x0 <= x <= x1:
            if x1 == x0:
                return y1
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return points[-1][1]  # pragma: no cover - unreachable with sorted points


def countdown_curve(points: Sequence[tuple[float, float]], hours_left: float) -> float | None:
    """Evaluate a curve keyed by "hours before an event", in decreasing hours.

    Returns ``None`` when ``hours_left`` is above the first point (the curve does
    not apply yet), otherwise the linear interpolation, clamped at the last point.
    """
    if not points:
        return None
    if hours_left > points[0][0]:
        return None
    return interpolate(sorted(points), hours_left)
