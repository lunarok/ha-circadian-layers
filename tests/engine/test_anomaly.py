"""Gap between the light the room's sensor measures and the state of its lamps."""

from custom_components.circadian_layers.engine import anomaly as an
from custom_components.circadian_layers.engine.anomaly import AnomalyWatch, Inputs

SPOTS = ("light.spot_1", "light.spot_2", "light.spot_3")


def step(
    watch: AnomalyWatch,
    now: float,
    *,
    on: tuple[str, ...] = (),
    lamps_lux: float = 0.0,
    measured: float,
    reported_at: float | None = None,
    changed_at: float | None = None,
    eligible: bool = True,
    empty: bool = True,
) -> bool:
    return watch.update(
        Inputs(
            now=now,
            eligible=eligible,
            lamps_on=on,
            lamps_lux=lamps_lux,
            measured=measured,
            reported_at=now if reported_at is None else reported_at,
            lamps_changed_at=changed_at,
            empty=empty,
        )
    )


def lit_then_off(watch: AnomalyWatch) -> float:
    """Spots on at night (240 lx from them, 5 lx of street light), then all off at t=1000."""
    step(watch, 0, on=SPOTS, lamps_lux=240, measured=245, changed_at=-200)
    assert watch.baseline is not None
    assert watch.baseline[0] == 5
    # Off at 1000: Home Assistant shows every spot off.
    step(watch, 1000, measured=245, reported_at=0, changed_at=1000)
    return 1000


def test_thresholds():
    assert an.light_without_lamp(215, 5)
    assert not an.light_without_lamp(20, 5)  # less than 20 lx above
    assert not an.light_without_lamp(80, 30)  # less than 3 times
    assert an.lamp_without_effect(1, 60)
    assert not an.lamp_without_effect(40, 60)
    assert not an.lamp_without_effect(0, 4)  # too small to tell


def test_light_without_lamp_is_switched_off_again_twice_then_reported():
    watch = AnomalyWatch()
    off = lit_then_off(watch)
    # The sensor reports 215 lx: two spots missed the broadcast.
    assert not step(watch, off + 30, measured=215, changed_at=off)  # too early
    assert not step(watch, off + 90, measured=215, changed_at=off)  # gap starts
    assert step(watch, off + 220, measured=215, reported_at=off + 30, changed_at=off)
    assert watch.retries == 1
    # Still there after the first retry: waits for the spacing and the persistence.
    assert not step(watch, off + 300, measured=215, reported_at=off + 30, changed_at=off)
    assert not step(watch, off + 420, measured=215, reported_at=off + 30, changed_at=off)
    assert step(watch, off + 560, measured=215, reported_at=off + 30, changed_at=off)
    assert watch.retries == 2
    assert not step(watch, off + 800, measured=215, reported_at=off + 30, changed_at=off)
    assert not step(watch, off + 1000, measured=215, reported_at=off + 30, changed_at=off)
    assert watch.anomaly == an.LIGHT_WITHOUT_LAMP
    assert watch.details == {"measured_lux": 215, "expected_lux": 5}
    # No loop: nothing more is sent.
    for later in range(1100, 5000, 120):
        assert not step(watch, off + later, measured=215, reported_at=off + 30, changed_at=off)
    # The spots go out (switched off by hand): the anomaly clears.
    assert not step(watch, off + 5100, measured=6, changed_at=off)
    assert watch.anomaly is None


def test_first_retry_fixes_it():
    watch = AnomalyWatch()
    off = lit_then_off(watch)
    step(watch, off + 90, measured=215, changed_at=off)
    assert step(watch, off + 220, measured=215, changed_at=off)
    step(watch, off + 300, measured=7, changed_at=off)
    assert watch.anomaly is None
    assert watch.retries == 0


def test_brief_light_is_ignored():
    watch = AnomalyWatch()
    off = lit_then_off(watch)
    step(watch, off + 90, measured=5, changed_at=off)
    assert not step(watch, off + 200, measured=120, changed_at=off)  # fridge door
    assert not step(watch, off + 260, measured=5, changed_at=off)
    assert not step(watch, off + 400, measured=5, changed_at=off)
    assert watch.anomaly is None


def test_sensor_that_only_reports_changes():
    """A lamp stuck on: the value never changes, the silence says it stands."""
    watch = AnomalyWatch()
    step(watch, 0, on=("light.strip",), lamps_lux=100, measured=105, changed_at=-200)
    step(watch, 1000, measured=105, reported_at=0, changed_at=1000)
    assert not step(watch, 1100, measured=105, reported_at=0, changed_at=1000)  # no news yet
    assert not step(watch, 1200, measured=105, reported_at=0, changed_at=1000)  # silent 200 s
    assert step(watch, 1330, measured=105, reported_at=0, changed_at=1000)


def test_nothing_without_the_guards():
    for kwargs in ({"eligible": False}, {"empty": False}):
        watch = AnomalyWatch()
        off = lit_then_off(watch)
        for later in range(60, 2000, 60):
            assert not step(watch, off + later, measured=215, changed_at=off, **kwargs)
        assert watch.anomaly is None


def test_no_baseline_no_conclusion():
    """Never seen lit at night (or too long ago): the expected level is unknown."""
    watch = AnomalyWatch()
    for later in range(0, 2000, 60):
        assert not step(watch, later, measured=215)
    watch = AnomalyWatch()
    off = lit_then_off(watch)
    late = off + an.BASELINE_MAX_AGE + 10
    for later in range(0, 2000, 60):
        assert not step(watch, late + later, measured=215, changed_at=off)


def test_lamp_without_effect():
    watch = AnomalyWatch()
    step(watch, 0, measured=2, changed_at=-1000)  # dark, every lamp off
    step(watch, 100, on=("light.strip",), lamps_lux=60, measured=2, changed_at=100)
    step(watch, 150, on=("light.strip",), lamps_lux=60, measured=2, reported_at=0, changed_at=100)
    assert watch.anomaly is None  # not settled yet
    step(watch, 300, on=("light.strip",), lamps_lux=60, measured=3, reported_at=0, changed_at=100)
    assert watch.anomaly == an.LAMP_WITHOUT_EFFECT
    assert watch.lamps == ("light.strip",)
    assert watch.details == {"rise_lux": 1, "expected_rise_lux": 60}
    # Off, then on again and it lights: the anomaly clears.
    step(watch, 400, measured=3, reported_at=300, changed_at=400)
    step(watch, 700, measured=2, changed_at=400)
    step(watch, 800, on=("light.strip",), lamps_lux=60, measured=2, changed_at=800)
    step(watch, 1000, on=("light.strip",), lamps_lux=60, measured=58, changed_at=800)
    assert watch.anomaly is None


def test_lamp_with_effect_is_not_flagged():
    watch = AnomalyWatch()
    step(watch, 0, measured=2, changed_at=-1000)
    step(watch, 100, on=("light.strip",), lamps_lux=60, measured=2, changed_at=100)
    step(watch, 300, on=("light.strip",), lamps_lux=60, measured=55, changed_at=100)
    assert watch.anomaly is None
    assert watch.on_checked


def test_stored_and_read_back():
    watch = AnomalyWatch()
    off = lit_then_off(watch)
    step(watch, off + 90, measured=215, changed_at=off)
    step(watch, off + 220, measured=215, changed_at=off)
    copy = AnomalyWatch.from_dict(watch.as_dict())
    assert copy.as_dict() == watch.as_dict()
    assert copy.retries == 1
    assert copy.baseline == watch.baseline
