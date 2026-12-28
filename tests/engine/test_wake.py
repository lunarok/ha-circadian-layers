"""Wake on first motion and dated bedtime or wake values."""

from datetime import datetime, time, timedelta

import pytest

from custom_components.circadian_layers.engine.schedule import between_bed_and_wake
from custom_components.circadian_layers.engine.wake import (
    WakeCause,
    for_a_later_night,
    last_occurrence,
    wake_step,
)

WAKE = datetime(2026, 6, 16, 7, 0)


def step(minutes: float, *, armed=True, in_night=False, motion=None, hours=3.0):
    return wake_step(
        armed=armed,
        in_night=in_night,
        last_wake=WAKE,
        last_motion=None if motion is None else WAKE + timedelta(minutes=motion),
        now=WAKE + timedelta(minutes=minutes),
        max_delay=timedelta(hours=hours),
    )


def test_the_night_arms_the_room():
    assert step(-60, armed=False, in_night=True, motion=-90).armed


def test_enabled_during_the_day_does_not_wait():
    result = step(30, armed=False)
    assert (result.armed, result.pending, result.cause) == (False, False, None)


@pytest.mark.parametrize("motion", [None, -1])
def test_waits_without_a_new_motion(motion):
    result = step(30, motion=motion)
    assert (result.armed, result.pending, result.cause) == (True, True, None)


@pytest.mark.parametrize("motion", [0, 30])
def test_wakes_on_motion(motion):
    result = step(30, motion=motion)
    assert (result.armed, result.pending, result.cause) == (False, False, WakeCause.MOTION)


def test_wakes_after_the_delay():
    assert step(59, hours=1).pending
    assert step(60, hours=1).cause is WakeCause.MAX_DELAY


def test_last_occurrence():
    assert last_occurrence(WAKE, time(7)) == WAKE
    assert last_occurrence(WAKE, time(22, 30)) == datetime(2026, 6, 15, 22, 30)


def test_between_bed_and_wake():
    assert between_bed_and_wake(time(23), time(22), time(7))
    assert not between_bed_and_wake(time(7), time(22), time(7))
    assert between_bed_and_wake(time(1), time(0, 30), time(7))


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        (datetime(2026, 6, 16, 7, 1), True),  # the alarm just rang: tomorrow's is for tonight
        (datetime(2026, 6, 16, 22, 30), False),  # that night has begun
        (datetime(2026, 6, 17, 10, 0), False),  # past
    ],
)
def test_next_alarm_only_counts_from_the_night_before_it(now, expected):
    assert for_a_later_night(datetime(2026, 6, 17, 9, 0), time(22, 30), now) is expected
