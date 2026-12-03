from datetime import datetime, time

import pytest

from custom_components.circadian_layers.engine.defaults import Phase
from custom_components.circadian_layers.engine.schedule import circadian_clock, hours_until

BED = time(22, 30)
WAKE = time(7, 0)


def clock(hour, minute=0, *, elevation=30.0, rising=False, bedtime=BED, sleep=False):
    return circadian_clock(
        time(hour, minute),
        bedtime=bedtime,
        wake_time=WAKE,
        sun_elevation=elevation,
        sun_rising=rising,
        sleep_mode=sleep,
    )


def test_hours_until_wraps_midnight():
    assert hours_until(time(23, 0), time(1, 0)) == pytest.approx(2)
    assert hours_until(datetime(2026, 12, 3, 22, 30), time(22, 30)) == 0
    assert hours_until(time(22, 31), time(22, 30)) == pytest.approx(24 - 1 / 60)


@pytest.mark.parametrize(
    ("hour", "minute", "elevation", "rising", "phase"),
    [
        (12, 0, 30, False, Phase.DAY),
        (7, 30, 2, True, Phase.MORNING),
        (7, 30, 15, True, Phase.DAY),
        (19, 0, -10, False, Phase.DAY),
        (19, 30, -10, False, Phase.EVENING),
        (22, 29, -20, False, Phase.EVENING),
        (22, 30, -20, False, Phase.NIGHT),
        (3, 0, -30, False, Phase.NIGHT),
        (6, 59, -5, True, Phase.NIGHT),
        (7, 0, -5, True, Phase.MORNING),
    ],
)
def test_phases(hour, minute, elevation, rising, phase):
    assert clock(hour, minute, elevation=elevation, rising=rising).phase is phase


def test_bedtime_after_midnight():
    late = time(0, 30)
    assert clock(22, 0, elevation=-20, bedtime=late).phase is Phase.EVENING
    assert clock(0, 45, elevation=-20, bedtime=late).phase is Phase.NIGHT
    assert clock(20, 0, elevation=-20, bedtime=late).phase is Phase.DAY


def test_sleep_mode_forces_night():
    assert clock(15, 0, sleep=True).phase is Phase.NIGHT


def test_hours_to_bedtime_reported():
    result = clock(21, 0, elevation=-15)
    assert result.hours_to_bedtime == pytest.approx(1.5)
    assert result.hours_since_bedtime == pytest.approx(22.5)


def test_night_lasts_until_first_presence_after_wake_time():
    def at(hour, minute, awake):
        return circadian_clock(
            time(hour, minute),
            bedtime=BED,
            wake_time=WAKE,
            sun_elevation=-5,
            sun_rising=True,
            awake=awake,
        ).phase

    assert at(7, 30, awake=False) is Phase.NIGHT
    assert at(7, 30, awake=True) is Phase.MORNING
    # Presence before the floor does not end the night.
    assert at(6, 30, awake=True) is Phase.NIGHT
    # Nobody detected: the night ends anyway 3 h after the wake time.
    assert at(9, 59, awake=False) is Phase.NIGHT
    assert at(10, 0, awake=False) is not Phase.NIGHT
