from datetime import time

import pytest

from custom_components.circadian_layers.engine.curves import PROFILE_MODERATE
from custom_components.circadian_layers.engine.defaults import Layer, Phase
from custom_components.circadian_layers.engine.plan import plan_room
from custom_components.circadian_layers.engine.scenes import CINEMA_LUX, Scene
from custom_components.circadian_layers.engine.schedule import circadian_clock
from tests.engine.test_plan import LIVING


def plan(scene, hour=13, elevation=35.0):
    clock = circadian_clock(
        time(hour, 0),
        bedtime=time(22, 30),
        wake_time=time(7, 0),
        sun_elevation=elevation,
        sun_rising=False,
    )
    return plan_room(LIVING, clock, sun_elevation=elevation, profile=PROFILE_MODERATE, scene=scene)


def test_normal_is_the_default():
    assert plan(Scene.NORMAL) == plan_room(
        LIVING,
        circadian_clock(
            time(13, 0),
            bedtime=time(22, 30),
            wake_time=time(7, 0),
            sun_elevation=35.0,
            sun_rising=False,
        ),
        sun_elevation=35.0,
        profile=PROFILE_MODERATE,
    )


def test_cleaning_puts_every_lamp_at_full_output_even_late():
    result = plan(Scene.CLEANING, hour=22, elevation=-20)
    assert {s.level for s in result.distribution.settings.values()} == {1.0}
    assert not result.capped
    assert result.target.edi_cap is None


def test_sleep_forces_the_night():
    result = plan(Scene.SLEEP)
    assert result.target.phase is Phase.NIGHT
    assert set(result.weights) == {Layer.AMBIENT}  # no night lamp: dim ambient
    assert result.total_lux == pytest.approx(3)


def test_cinema_is_dim_ambient_only():
    result = plan(Scene.CINEMA)
    assert set(result.weights) == {Layer.AMBIENT}
    assert result.total_lux == pytest.approx(CINEMA_LUX)


def test_work_keeps_the_day_target_in_the_evening_with_more_task_light():
    normal = plan(Scene.NORMAL, hour=21, elevation=-10)
    work = plan(Scene.WORK, hour=21, elevation=-10)
    assert work.target.visual_lux > normal.target.visual_lux
    assert work.layer_lux[Layer.TASK] > normal.layer_lux[Layer.TASK]
