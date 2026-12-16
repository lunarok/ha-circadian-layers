"""Compare the light the room's own sensor measures with the state of its lamps.

The expected illuminance at the sensor is the daylight estimate plus what each
lamp that is on adds (its learned share, see ``daylight``). Two mismatches are
watched, only when they can be told apart from daylight (the sky is dark):

* **Lamp without effect**: after the room's lamps are switched on from dark,
  the measured rise is far below what they should add (a LED strip controller
  that reports itself on but stays dark).
* **Light without lamp**: the room's lamps are all off and the room is empty,
  but the sensor still reads well above the daylight estimated while the lamps
  were last on (lamps of a Zigbee group that missed the broadcast "off").
  The switch-off is sent again to every lamp, at most ``MAX_RETRIES`` times,
  then the anomaly is reported and nothing more is sent until the lamps are
  switched on again.

A sensor that only reports changes keeps its last value while nothing moves:
after the lamps change, a new value is waited for, or ``SILENT_SECONDS`` of
silence, which says that the value did not change.

Pure Python, driven by explicit times (seconds), tested without Home Assistant.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

LAMP_WITHOUT_EFFECT = "lamp_without_effect"
LIGHT_WITHOUT_LAMP = "light_without_lamp"

DARK_ELEVATION = -6.0
"""Checked only below this sun elevation (end of civil twilight): daylight is then
small and steady enough for a gap to mean something."""
SETTLE_SECONDS = 90.0
"""The lamps must not have changed for this long before a reading counts."""
CHECK_AFTER_OFF = 60.0
"""Seconds after a switch-off before the sensor is compared (it must catch up)."""
SILENT_SECONDS = 180.0
"""Without a new value for this long after the lamps changed, the value stands."""
PERSIST_SECONDS = 120.0
"""A gap must last this long (brief light: a fridge door, car headlights)."""
MIN_EXCESS_LUX = 20.0
EXCESS_RATIO = 3.0
"""Light without lamp: the sensor reads more than this many times the expected
level, and at least ``MIN_EXCESS_LUX`` above it."""
MIN_EXPECTED_RISE_LUX = 10.0
"""Lamp without effect: checked only when the lamps should add at least this."""
RISE_RATIO = 0.25
"""Lamp without effect: the rise is below this share of the expected one."""
MAX_RETRIES = 2
RETRY_SPACING = 180.0
"""Seconds between two switch-offs sent again."""
BASELINE_MAX_AGE = 12 * 3600.0
"""The daylight estimated while the lamps were on stays valid this long (one night)."""
DARK_READING_MAX_AGE = 1800.0
"""The reading taken with every lamp off is the reference of the next switch-on
for this long."""
REFRESH_SECONDS = 900.0
REFRESH_LUX = 1.0
"""A reference is replaced when it moved by more than this, or is older than
``REFRESH_SECONDS`` (fewer writes of the saved state)."""


def _refreshed(old: tuple[float, float] | None, value: float, now: float) -> tuple[float, float]:
    if old is None or abs(old[0] - value) > REFRESH_LUX or now - old[1] >= REFRESH_SECONDS:
        return (value, now)
    return old


def light_without_lamp(measured: float, expected: float) -> bool:
    """Return True when the sensor reads far more than expected with the lamps off."""
    expected = max(expected, 0.0)
    return measured - expected > MIN_EXCESS_LUX and measured > EXCESS_RATIO * expected


def lamp_without_effect(rise: float, expected_rise: float) -> bool:
    """Return True when lamps just switched on raised the reading far less than expected."""
    return expected_rise >= MIN_EXPECTED_RISE_LUX and rise < RISE_RATIO * expected_rise


@dataclass
class Inputs:
    """What the room shows at one computation."""

    now: float
    eligible: bool
    """The room's own sensor is fresh and learned, the sky is dark and no other
    source (unmanaged lamp, linked or neighbouring room) lights the sensor."""
    lamps_on: tuple[str, ...]
    """The room's lamps that report themselves on."""
    lamps_lux: float
    """What those lamps should add at the sensor, from their learned shares."""
    measured: float | None
    reported_at: float | None
    """When the sensor last reported (a value or the same value again)."""
    lamps_changed_at: float | None
    empty: bool


@dataclass
class AnomalyWatch:
    """The watch of one room (kept across restarts)."""

    was_on: bool = False
    off_at: float | None = None
    on_at: float | None = None
    before: float | None = None
    """Reading with every lamp off just before the last switch-on."""
    on_checked: bool = True
    dark_reading: tuple[float, float] | None = None
    """Last reading with every lamp off and settled: (lux, at)."""
    baseline: tuple[float, float] | None = None
    """Daylight estimated while the lamps were on, the sky dark: (lux, at)."""
    excess_since: float | None = None
    retries: int = 0
    last_retry: float | None = None
    anomaly: str | None = None
    lamps: tuple[str, ...] = ()
    """Lamp without effect: the lamps switched on when the rise was missing."""
    details: dict[str, float] = field(default_factory=dict)

    def update(self, inputs: Inputs) -> bool:
        """Follow the room; return True when the switch-off must be sent again."""
        now = inputs.now
        lamps_on = bool(inputs.lamps_on)
        # When the lamps changed, if known (the room may be computed a little later).
        changed = now
        if inputs.lamps_changed_at is not None and inputs.lamps_changed_at <= now:
            changed = inputs.lamps_changed_at
        if lamps_on and not self.was_on:
            self._switched_on(changed)
        elif not lamps_on and self.was_on:
            self.off_at = changed
            self.excess_since = None
            self.retries = 0
            self.last_retry = None
        self.was_on = lamps_on
        if not inputs.eligible or inputs.measured is None:
            self.excess_since = None
            return False
        settled = inputs.lamps_changed_at is None or now - inputs.lamps_changed_at >= SETTLE_SECONDS
        if lamps_on:
            if settled:
                self.baseline = _refreshed(
                    self.baseline, max(0.0, inputs.measured - inputs.lamps_lux), now
                )
            self._check_switch_on(inputs, settled=settled)
            return False
        if settled and self._caught_up(inputs, self.off_at):
            self.dark_reading = _refreshed(self.dark_reading, inputs.measured, now)
        return self._check_off(inputs)

    def _switched_on(self, now: float) -> None:
        self.on_at = now
        self.on_checked = False
        reading = self.dark_reading
        self.before = (
            reading[0] if reading is not None and now - reading[1] <= DARK_READING_MAX_AGE else None
        )
        self.excess_since = None
        self.retries = 0
        self.last_retry = None
        if self.anomaly == LIGHT_WITHOUT_LAMP:
            self._clear()

    @staticmethod
    def _caught_up(inputs: Inputs, since: float | None) -> bool:
        """Return True once the sensor reported after ``since``, or stayed silent long enough."""
        if since is None:
            return True
        if inputs.reported_at is not None and inputs.reported_at > since:
            return True
        return inputs.now - since >= SILENT_SECONDS

    def _check_switch_on(self, inputs: Inputs, *, settled: bool) -> None:
        if self.on_checked or self.on_at is None or not settled:
            return
        if inputs.now - self.on_at < SETTLE_SECONDS or not self._caught_up(inputs, self.on_at):
            return
        self.on_checked = True
        if self.before is None or inputs.measured is None:
            return
        rise = inputs.measured - self.before
        if lamp_without_effect(rise, inputs.lamps_lux):
            self.anomaly = LAMP_WITHOUT_EFFECT
            self.lamps = tuple(sorted(inputs.lamps_on))
            self.details = {
                "rise_lux": round(rise, 1),
                "expected_rise_lux": round(inputs.lamps_lux, 1),
            }
        elif self.anomaly == LAMP_WITHOUT_EFFECT and inputs.lamps_lux >= MIN_EXPECTED_RISE_LUX:
            self._clear()

    def _check_off(self, inputs: Inputs) -> bool:  # noqa: PLR0911 - one exit per guard
        now = inputs.now
        measured = inputs.measured
        if measured is None or not inputs.empty:
            self.excess_since = None
            return False
        baseline = self.baseline
        if baseline is None or now - baseline[1] > BASELINE_MAX_AGE:
            return False
        since = self.last_retry if self.last_retry is not None else self.off_at
        if since is not None and (
            now - since < CHECK_AFTER_OFF or not self._caught_up(inputs, since)
        ):
            return False
        if not light_without_lamp(measured, baseline[0]):
            self.excess_since = None
            self.retries = 0
            self.last_retry = None
            if self.anomaly == LIGHT_WITHOUT_LAMP:
                self._clear()
            return False
        if self.anomaly == LIGHT_WITHOUT_LAMP:
            return False  # reported: nothing more until the lamps go on again
        if self.excess_since is None:
            self.excess_since = now
        if now - self.excess_since < PERSIST_SECONDS:
            return False
        if self.retries < MAX_RETRIES:
            if self.last_retry is not None and now - self.last_retry < RETRY_SPACING:
                return False
            self.retries += 1
            self.last_retry = now
            self.excess_since = None
            return True
        self.anomaly = LIGHT_WITHOUT_LAMP
        self.lamps = ()
        self.details = {"measured_lux": round(measured, 1), "expected_lux": round(baseline[0], 1)}
        return False

    def _clear(self) -> None:
        self.anomaly = None
        self.lamps = ()
        self.details = {}

    def as_dict(self) -> dict[str, Any]:
        """Return the watch as stored."""
        return {
            "was_on": self.was_on,
            "off_at": self.off_at,
            "on_at": self.on_at,
            "before": self.before,
            "on_checked": self.on_checked,
            "dark_reading": list(self.dark_reading) if self.dark_reading else None,
            "baseline": list(self.baseline) if self.baseline else None,
            "retries": self.retries,
            "last_retry": self.last_retry,
            "anomaly": self.anomaly,
            "lamps": list(self.lamps),
            "details": dict(self.details),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AnomalyWatch:
        """Read a stored watch."""

        def pair(value: Any) -> tuple[float, float] | None:
            if not value:
                return None
            return float(value[0]), float(value[1])

        def number(value: Any) -> float | None:
            return None if value is None else float(value)

        anomaly = data.get("anomaly")
        return cls(
            was_on=bool(data.get("was_on", False)),
            off_at=number(data.get("off_at")),
            on_at=number(data.get("on_at")),
            before=number(data.get("before")),
            on_checked=bool(data.get("on_checked", True)),
            dark_reading=pair(data.get("dark_reading")),
            baseline=pair(data.get("baseline")),
            retries=int(data.get("retries", 0)),
            last_retry=number(data.get("last_retry")),
            anomaly=anomaly if anomaly in (LAMP_WITHOUT_EFFECT, LIGHT_WITHOUT_LAMP) else None,
            lamps=tuple(str(lamp) for lamp in data.get("lamps") or ()),
            details={str(k): float(v) for k, v in (data.get("details") or {}).items()},
        )
