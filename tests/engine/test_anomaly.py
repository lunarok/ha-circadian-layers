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
    check_effect: bool = True,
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
            check_effect=check_effect,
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


STRIP = ("light.strip",)


def dark(watch: AnomalyWatch, start: float, readings, *, every: float = 60) -> float:
    """Readings with every lamp off since long before; return the time of the next one."""
    for index, lux in enumerate(readings):
        step(watch, start + index * every, measured=lux, changed_at=start - 1000)
    return start + len(readings) * every


def switch_on(
    watch: AnomalyWatch, at: float, readings, *, on=STRIP, expected: float = 60, **kwargs
) -> float:
    """Lamps on at ``at``, read every 20 s from 90 s on, then off; return when they went off."""
    step(watch, at, on=on, lamps_lux=expected, measured=readings[0], changed_at=at, **kwargs)
    now = at + an.SETTLE_SECONDS
    for lux in readings:
        step(watch, now, on=on, lamps_lux=expected, measured=lux, changed_at=at, **kwargs)
        now += 20
    step(watch, now, measured=readings[-1], changed_at=now, **kwargs)
    return now


def test_lamp_without_effect_needs_two_switch_ons():
    watch = AnomalyWatch()
    step(watch, 0, measured=2, changed_at=-1000)  # dark, every lamp off
    step(watch, 100, on=STRIP, lamps_lux=60, measured=2, changed_at=100)
    step(watch, 150, on=STRIP, lamps_lux=60, measured=2, reported_at=0, changed_at=100)
    assert not watch.suspect_lamps  # not settled yet
    step(watch, 300, on=STRIP, lamps_lux=60, measured=3, reported_at=0, changed_at=100)
    values = {"rise_lux": 1, "expected_rise_lux": 60, "before_lux": 2, "after_lux": 3}
    assert watch.anomaly is None
    assert watch.suspect_lamps == STRIP
    assert watch.suspect_details == values
    # Off, then on again, still dark: reported.
    step(watch, 400, measured=3, reported_at=300, changed_at=400)
    step(watch, 700, measured=2, changed_at=400)
    step(watch, 800, on=STRIP, lamps_lux=60, measured=2, changed_at=800)
    step(watch, 1000, on=STRIP, lamps_lux=60, measured=3, changed_at=800)
    assert watch.anomaly == an.LAMP_WITHOUT_EFFECT
    assert watch.lamps == STRIP
    assert watch.details == values
    assert not watch.suspect_lamps
    # A switch-on that lights the room clears it.
    step(watch, 1100, measured=3, changed_at=1100)
    step(watch, 1400, measured=2, changed_at=1100)
    step(watch, 1500, on=STRIP, lamps_lux=60, measured=2, changed_at=1500)
    step(watch, 1700, on=STRIP, lamps_lux=60, measured=58, changed_at=1500)
    assert watch.anomaly is None


def test_normal_switch_on_clears_the_suspicion():
    watch = AnomalyWatch()
    now = 0.0
    for after in (2, 60, 2, 60):
        now = switch_on(watch, dark(watch, now, [2] * 3), [after] * 4) + 300
        assert watch.anomaly is None
        assert bool(watch.suspect_lamps) == (after == 2)


def test_other_lamps_do_not_confirm():
    watch = AnomalyWatch()
    off = switch_on(watch, dark(watch, 0, [2] * 3), [2] * 4)
    switch_on(watch, dark(watch, off + 300, [2] * 3), [2] * 4, on=("light.other",))
    assert watch.anomaly is None
    assert watch.suspect_lamps == ("light.other",)


def test_spike_stays_out_of_the_reference():
    watch = AnomalyWatch()
    at = dark(watch, 0, [68] * 8 + [914])
    assert watch.dark_reading[0] == 68
    switch_on(watch, at, [124] * 4, expected=42.4)
    assert watch.before == 68
    assert not watch.suspect_lamps


def test_spikes_under_three_times_the_reference():
    """The measured case: 114 lx kept as the reference of a room at 68 lx."""
    watch = AnomalyWatch()
    at = dark(watch, 0, [68, 68, 114, 68, 68, 110, 68, 68, 114])
    switch_on(watch, at, [124] * 4, expected=42.4)
    assert watch.before == 68
    assert not watch.suspect_lamps


def test_spike_as_first_reading():
    watch = AnomalyWatch()
    dark(watch, 0, [914, 68])
    assert watch.dark_readings[-1][0] == 68
    dark(watch, 120, [68])
    assert watch.dark_reading[0] == 68


def test_burst_does_not_fill_the_reference():
    watch = AnomalyWatch()
    now = dark(watch, 0, [68] * 5)
    dark(watch, now, [150] * 25, every=1)
    assert watch.dark_reading[0] == 68


def test_lasting_rise_enters_the_reference():
    watch = AnomalyWatch()
    now = dark(watch, 0, [5] * 10)
    now = dark(watch, now, [60, 60])
    assert watch.dark_reading[0] == 5  # may still be a spike
    now = dark(watch, now, [60])
    assert watch.dark_reading[0] == 60
    # A slow rise (daybreak) is followed too.
    dark(watch, now, range(60, 120, 3))
    assert 95 <= watch.dark_reading[0] <= 110


def test_separate_spikes_are_not_a_lasting_rise():
    watch = AnomalyWatch()
    dark(watch, 0, [5, 5, 5, 200, 5, 200, 5, 200, 5, 200, 5])
    assert watch.dark_reading[0] == 5


def test_reading_with_the_lamps_on_is_a_median():
    watch = AnomalyWatch()
    switch_on(watch, dark(watch, 0, [2] * 3), [60, 3, 60, 60])
    assert not watch.suspect_lamps
    watch = AnomalyWatch()
    switch_on(watch, dark(watch, 0, [2] * 3), [3, 60, 3, 3])
    assert watch.suspect_details["after_lux"] == 3


def test_lamps_switched_off_before_the_end_of_the_window():
    watch = AnomalyWatch()
    switch_on(watch, dark(watch, 0, [2] * 3), [2])
    assert watch.suspect_lamps == STRIP


def test_check_turned_off():
    watch = AnomalyWatch()
    now = 0.0
    for _ in range(2):
        now = switch_on(watch, dark(watch, now, [2] * 3), [2] * 4) + 300
    assert watch.anomaly == an.LAMP_WITHOUT_EFFECT
    switch_on(watch, now, [2] * 4, check_effect=False)
    assert watch.anomaly is None
    assert not watch.suspect_lamps


def test_check_turned_off_keeps_light_without_lamp():
    watch = AnomalyWatch()
    off = lit_then_off(watch)
    step(watch, off + 90, measured=215, changed_at=off, check_effect=False)
    assert step(watch, off + 220, measured=215, changed_at=off, check_effect=False)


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


def test_suspicion_survives_a_restart():
    watch = AnomalyWatch()
    off = switch_on(watch, dark(watch, 0, [2] * 3), [2] * 4)
    watch = AnomalyWatch.from_dict(watch.as_dict())
    switch_on(watch, dark(watch, off + 300, [2] * 3), [2] * 4)
    assert watch.anomaly == an.LAMP_WITHOUT_EFFECT


def test_spike_after_a_restart_does_not_replace_the_reference():
    watch = AnomalyWatch()
    now = dark(watch, 0, [68] * 5)
    watch = AnomalyWatch.from_dict(watch.as_dict())
    dark(watch, now, [114])
    assert watch.dark_reading[0] == 68


def test_state_stored_by_an_older_version():
    old = {
        "was_on": False,
        "off_at": 10.0,
        "on_at": 5.0,
        "before": 2.0,
        "on_checked": True,
        "dark_reading": [2.0, 20.0],
        "baseline": [1.0, 5.0],
        "retries": 0,
        "last_retry": None,
        "anomaly": "lamp_without_effect",
        "lamps": ["light.strip"],
        "details": {"rise_lux": 1.0, "expected_rise_lux": 60.0},
    }
    watch = AnomalyWatch.from_dict(old)
    # It came from a single switch-on: a second one must confirm it.
    assert watch.anomaly is None
    assert watch.suspect_lamps == STRIP
    assert watch.dark_reading == (2.0, 20.0)
    kept = {"anomaly": "light_without_lamp", "details": {"measured_lux": 215, "expected_lux": 5}}
    assert AnomalyWatch.from_dict({**old, **kept}).anomaly == an.LIGHT_WITHOUT_LAMP
