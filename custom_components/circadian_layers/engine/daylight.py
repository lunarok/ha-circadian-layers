"""Daylight compensation (closed loop) and what each lamp adds to the room's sensor.

The room's own light sensor sees daylight and the room's lamps together. To know
how much daylight there is while the lamps are on, the engine learns, for each
lamp, the lux it adds at the sensor per lumen it emits:

* at night (no daylight), every stable reading is a sample
  ``measured = sum(share_i * lumens_i)``;
* the ``recalibrate`` service measures each lamp alone and stores its share
  directly.

Daylight is then ``measured - sum(share_i * lumens_i)``. The lamps only make up
what daylight does not bring: they go up as soon as daylight drops, and down
only once daylight has stayed higher for the cloud delay (the smallest estimate
over that window is used), so a passing cloud does not make them pump.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

LEARN_MAX_ELEVATION = -6.0
"""Samples are taken only once the sky is dark (end of civil twilight)."""
SETTLE_SECONDS = 90.0
"""A reading counts once the room's lamps have not changed for this long."""
MIN_SAMPLES = 3
"""Samples with different lamp outputs needed before the compensation starts."""
MAX_SAMPLES = 30
SAMPLE_EVERY_SECONDS = 15 * 60
"""A new sample with the same lamp outputs replaces the last one at most this often."""
SAME_OUTPUT = 0.05
"""Relative difference under which two samples have the same lamp outputs."""
PRIOR_WEIGHT = 0.3
"""Weight of the photometric estimate, in samples (keeps unseen lamps sensible)."""
MIN_FACTOR = 0.05
MAX_FACTOR = 20.0
"""Bounds of a learned share, as a multiple of the photometric estimate."""
MIN_LAMP_SHARE = 0.1
"""The lamps never go below this share of the target while the room is lit, so a
sunny moment dims the room rather than switching lamps off and on with the clouds."""
DEFAULT_CLOUD_DELAY_MIN = 5.0


@dataclass(frozen=True)
class Sample:
    """One stable reading with the lamps' output (lumens by lamp)."""

    lumens: Mapping[str, float]
    lux: float
    at: float
    """Timestamp (seconds)."""
    measured: bool = False
    """True for a lamp measured alone by the recalibration (kept over learned samples)."""

    def as_dict(self) -> dict:
        """Return the sample as stored."""
        return {
            "lumens": {k: round(v, 1) for k, v in self.lumens.items()},
            "lux": round(self.lux, 2),
            "at": round(self.at),
            "measured": self.measured,
        }

    @classmethod
    def from_dict(cls, data: Mapping) -> Sample:
        """Read a stored sample."""
        return cls(
            lumens={str(k): float(v) for k, v in (data.get("lumens") or {}).items()},
            lux=float(data["lux"]),
            at=float(data.get("at", 0.0)),
            measured=bool(data.get("measured", False)),
        )


def _same_output(a: Mapping[str, float], b: Mapping[str, float]) -> bool:
    keys = set(a) | set(b)
    total = sum(a.values()) + sum(b.values())
    if total <= 0:
        return True
    diff = sum(abs(a.get(k, 0.0) - b.get(k, 0.0)) for k in keys)
    return diff / total * 2 <= SAME_OUTPUT


def add_sample(samples: Sequence[Sample], sample: Sample) -> list[Sample]:
    """Return the samples with ``sample`` added (or replacing one with the same outputs).

    A sample whose outputs match a recent one replaces it only after
    ``SAMPLE_EVERY_SECONDS``, so a long evening at one level does not fill the list.
    """
    kept = list(samples)
    for index, old in enumerate(kept):
        if old.measured or not _same_output(old.lumens, sample.lumens):
            continue
        if sample.at - old.at < SAMPLE_EVERY_SECONDS:
            return kept
        kept.pop(index)
        break
    kept.append(sample)
    learned = [s for s in kept if not s.measured]
    if len(learned) > MAX_SAMPLES:
        oldest = learned[0]
        kept.remove(oldest)
    return kept


def distinct_samples(samples: Iterable[Sample]) -> int:
    """Return how many samples have different lamp outputs."""
    distinct: list[Mapping[str, float]] = []
    for sample in samples:
        if not any(_same_output(sample.lumens, other) for other in distinct):
            distinct.append(sample.lumens)
    return len(distinct)


def _solve(matrix: list[list[float]], vector: list[float]) -> list[float]:
    """Solve a small linear system (Gauss-Jordan with partial pivoting)."""
    n = len(vector)
    rows = [[*matrix[i], vector[i]] for i in range(n)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(rows[r][col]))
        rows[col], rows[pivot] = rows[pivot], rows[col]
        if abs(rows[col][col]) < 1e-12:
            continue
        for r in range(n):
            if r != col:
                ratio = rows[r][col] / rows[col][col]
                rows[r] = [a - ratio * b for a, b in zip(rows[r], rows[col], strict=True)]
    return [rows[i][n] / rows[i][i] if abs(rows[i][i]) > 1e-12 else 0.0 for i in range(n)]


def learn_shares(samples: Sequence[Sample], prior: Mapping[str, float]) -> dict[str, float]:
    """Return each lamp's lux at the sensor per lumen, from the samples.

    ``prior`` is the photometric estimate (utilisation / area) for every lamp.
    A lamp measured alone by the recalibration keeps its measured share. The
    others come from a least-squares fit of the samples, pulled towards the
    prior so that lamps that always change together, or never appear, stay
    sensible.
    """
    shares = dict(prior)
    measured: dict[str, float] = {}
    for sample in samples:
        if sample.measured and len(sample.lumens) == 1:
            ((lamp, lumens),) = sample.lumens.items()
            if lamp in prior and lumens > 0:
                measured[lamp] = sample.lux / lumens
    shares.update(measured)
    free = [lamp for lamp in prior if lamp not in measured and prior[lamp] > 0]
    learned = [s for s in samples if not s.measured]
    if not free or not learned:
        return shares
    # In units of the prior: x_i = lumens_i * prior_i, coefficient c_i (prior: 1).
    rows: list[list[float]] = []
    targets: list[float] = []
    for sample in learned:
        known = sum(measured.get(lamp, 0.0) * v for lamp, v in sample.lumens.items())
        rows.append([sample.lumens.get(lamp, 0.0) * prior[lamp] for lamp in free])
        targets.append(sample.lux - known)
    n = len(free)
    scale = sum(sum(x * x for x in row) for row in rows) / len(rows) / n
    weight = PRIOR_WEIGHT * scale if scale > 0 else PRIOR_WEIGHT
    matrix = [
        [sum(row[i] * row[j] for row in rows) + (weight if i == j else 0.0) for j in range(n)]
        for i in range(n)
    ]
    vector = [
        sum(row[i] * target for row, target in zip(rows, targets, strict=True)) + weight
        for i in range(n)
    ]
    for lamp, factor in zip(free, _solve(matrix, vector), strict=True):
        shares[lamp] = prior[lamp] * min(max(factor, MIN_FACTOR), MAX_FACTOR)
    return shares


def lamps_lux(shares: Mapping[str, float], lumens: Mapping[str, float]) -> float:
    """Return the lux the lamps add at the sensor."""
    return sum(shares.get(lamp, 0.0) * value for lamp, value in lumens.items())


def daylight_lux(
    measured: float, shares: Mapping[str, float], lumens: Mapping[str, float]
) -> float:
    """Return the daylight at the sensor: what the lamps do not explain."""
    return max(0.0, measured - lamps_lux(shares, lumens))


class DaylightFilter:
    """Daylight estimates over the cloud delay; the smallest one is used."""

    def __init__(self) -> None:
        """Start empty."""
        self._values: deque[tuple[float, float]] = deque()

    def add(self, at: float, value: float, window: float) -> None:
        """Add an estimate taken at ``at`` (seconds) and forget those older than ``window``."""
        self._values.append((at, value))
        while self._values and self._values[0][0] < at - max(window, 0.0):
            self._values.popleft()

    def value(self, now: float, window: float, max_age: float) -> float | None:
        """Return the smallest estimate of the window, or None without a recent one."""
        if not self._values or now - self._values[-1][0] > max_age:
            return None
        recent = [value for at, value in self._values if at >= now - max(window, 0.0)]
        return min(recent) if recent else self._values[-1][1]


def lamp_lux_needed(target_lux: float, daylight: float | None) -> float:
    """Return what the lamps must bring for ``target_lux`` given the daylight."""
    if daylight is None or daylight <= 0:
        return target_lux
    return max(target_lux - daylight, target_lux * MIN_LAMP_SHARE)
