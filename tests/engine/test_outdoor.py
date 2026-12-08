from datetime import time

import pytest

from custom_components.circadian_layers.engine.decision import Reason, decide_outdoor
from custom_components.circadian_layers.engine.defaults import Layer
from custom_components.circadian_layers.engine.distribution import Lamp, distribute_level
from custom_components.circadian_layers.engine.outdoor import (
    OutdoorMode,
    OutdoorSettings,
    in_window,
    is_dark,
    outdoor_level,
    schedule_active,
)


def test_darkness_with_hysteresis():
    assert is_dark(measured_lux=15, sun_elevation=10, was_dark=False)
    assert not is_dark(measured_lux=30, sun_elevation=-10, was_dark=False)
    # Once dark, it takes more than 50 lx to be daylight again.
    assert is_dark(measured_lux=45, sun_elevation=10, was_dark=True)
    assert not is_dark(measured_lux=55, sun_elevation=10, was_dark=True)


def test_darkness_without_sensor_follows_the_sun():
    assert is_dark(measured_lux=None, sun_elevation=-3, was_dark=False)
    assert not is_dark(measured_lux=None, sun_elevation=-1, was_dark=True)


@pytest.mark.parametrize(
    ("now", "start", "end", "inside"),
    [
        (time(20), time(18), time(23), True),
        (time(23, 30), time(18), time(23), False),
        (time(1), time(22), time(6), True),
        (time(12), time(22), time(6), False),
        (time(3), time(12), time(12), True),
    ],
)
def test_in_window(now, start, end, inside):
    assert in_window(now, start, end) is inside


def test_schedule_until_only():
    settings = OutdoorSettings(mode=OutdoorMode.SCHEDULE, schedule_until=time(23))
    assert schedule_active(settings, time(19))
    assert not schedule_active(settings, time(23, 30))
    assert not schedule_active(settings, time(3))
    assert not schedule_active(OutdoorSettings(), time(19))  # presence mode: no schedule


def test_levels():
    settings = OutdoorSettings(
        mode=OutdoorMode.PRESENCE_OR_SCHEDULE, level=0.6, reduced_level=0.2, reduced_from=time(23)
    )
    assert outdoor_level(settings, time(21), presence=True) == 0.6
    assert outdoor_level(settings, time(21), presence=False) == 0.2
    assert outdoor_level(settings, time(23, 30), presence=True) == 0.2
    assert outdoor_level(settings, time(3), presence=True) == 0.2
    assert outdoor_level(OutdoorSettings(level=0.6), time(21), presence=False) == 0.6


def test_distribute_level_same_share_for_every_lamp():
    lamps = [
        Lamp("a", Layer.CEILING, 1000),
        Lamp("b", Layer.NIGHT, 200),
        Lamp("c", Layer.AMBIENT, 500, switch_only=True),
    ]
    result = distribute_level(0.6, lamps)
    assert result.settings["a"].level == pytest.approx(0.6)
    assert result.settings["b"].level == pytest.approx(0.6)
    assert result.settings["c"].level == 1
    # Outdoors the level is the user's choice: any level lights on/off lamps.
    assert distribute_level(0.2, lamps).settings["c"].level == 1
    assert distribute_level(0.0, lamps).settings["c"].level == 0


def outdoor_decision(**overrides):
    values = {
        "automation_enabled": True,
        "motion_enabled": True,
        "allowed": True,
        "absence_pause": False,
        "presence": False,
        "uses_presence": True,
        "schedule_active": False,
        "uses_schedule": False,
        "dark": True,
    }
    return decide_outdoor(**{**values, **overrides})


def test_outdoor_decision():
    assert outdoor_decision(dark=False, presence=True).reason is Reason.DAYLIGHT
    assert outdoor_decision().reason is Reason.NO_PRESENCE
    assert outdoor_decision(presence=True).light_needed
    schedule = {"uses_presence": False, "uses_schedule": True}
    assert outdoor_decision(**schedule, schedule_active=True).light_needed
    # The schedule ignores the pause while away and the motion switch.
    assert outdoor_decision(
        **schedule, schedule_active=True, absence_pause=True, motion_enabled=False
    ).light_needed
    assert outdoor_decision(**schedule, presence=True).reason is Reason.OUTSIDE_SCHEDULE
    both = {"uses_presence": True, "uses_schedule": True}
    assert outdoor_decision(**both, presence=True).light_needed
    assert outdoor_decision(**both, presence=True, motion_enabled=False).reason is (
        Reason.OUTSIDE_SCHEDULE
    )
