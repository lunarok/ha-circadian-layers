from dataclasses import replace
from datetime import time

import pytest

from custom_components.circadian_layers.engine.curves import PROFILE_MODERATE, VisualTargets
from custom_components.circadian_layers.engine.defaults import Layer, Phase
from custom_components.circadian_layers.engine.distribution import Lamp
from custom_components.circadian_layers.engine.melanopic import melanopic_edi
from custom_components.circadian_layers.engine.plan import Room, plan_room
from custom_components.circadian_layers.engine.scenes import Scene
from custom_components.circadian_layers.engine.schedule import circadian_clock

LIVING = Room(
    area_m2=10,
    targets=VisualTargets(day=150, evening=75, night=3),
    task_share=0.15,
    lamps=(
        Lamp("ceiling_1", Layer.CEILING, 806),
        Lamp("ceiling_2", Layer.CEILING, 806),
        Lamp("floor_lamp", Layer.AMBIENT, 1055),
        Lamp("table_lamp", Layer.AMBIENT, 470),
        Lamp("reading", Layer.TASK, 400),
    ),
)


def plan(hour, minute=0, elevation=-10.0, rising=False, room=LIVING):
    clock = circadian_clock(
        time(hour, minute),
        bedtime=time(22, 30),
        wake_time=time(7, 0),
        sun_elevation=elevation,
        sun_rising=rising,
    )
    return plan_room(room, clock, sun_elevation=elevation, profile=PROFILE_MODERATE)


def test_daytime_plan_reaches_target():
    result = plan(13, elevation=35)
    assert result.target.phase is Phase.DAY
    assert not result.capped
    assert result.total_lux == pytest.approx(150)
    assert result.distribution.unmet_lumens == pytest.approx(0)
    assert (
        result.distribution.layer_lumens[Layer.CEILING]
        > (result.distribution.layer_lumens[Layer.AMBIENT])
    )


def test_evening_plan_respects_edi_cap_for_non_task_layers():
    result = plan(21, 30)  # 1 h before bedtime: cap 10 lx EDI
    assert result.target.phase is Phase.EVENING
    general = {k: v for k, v in result.layer_lux.items() if k is not Layer.TASK}
    assert melanopic_edi(general, result.target.cct_kelvin, conservative=True) <= 10 + 1e-6
    assert (
        result.distribution.layer_lumens[Layer.AMBIENT]
        > (result.distribution.layer_lumens[Layer.CEILING])
    )


def test_night_plan_without_night_lamp_uses_dim_ambient():
    result = plan(2, 0, elevation=-40)
    assert result.target.phase is Phase.NIGHT
    assert set(result.weights) == {Layer.AMBIENT}
    assert result.distribution.settings["ceiling_1"].level == 0
    assert result.total_lux == pytest.approx(3)


def test_lamps_override_leaves_manual_lamp_out():
    manual_free = tuple(lamp for lamp in LIVING.lamps if lamp.lamp_id != "floor_lamp")
    clock = circadian_clock(
        time(20, 0),
        bedtime=time(22, 30),
        wake_time=time(7, 0),
        sun_elevation=-10,
        sun_rising=False,
    )
    result = plan_room(
        LIVING, clock, sun_elevation=-10, profile=PROFILE_MODERATE, lamps=manual_free
    )
    assert "floor_lamp" not in result.distribution.settings
    assert result.distribution.settings["table_lamp"].is_on


def test_undersized_room_reports_unmet_lumens():
    big = Room(area_m2=25, targets=LIVING.targets, lamps=LIVING.lamps, task_share=0.15)
    result = plan(13, elevation=35, room=big)
    # 150 lx on 25 m2 with utilisation 0.5 needs 7500 lm; the lamps give 3537.
    assert result.distribution.requested_lumens == pytest.approx(7500)
    assert result.distribution.delivered_lumens == pytest.approx(3537)
    assert all(s.level == pytest.approx(1) for s in result.distribution.settings.values())
    assert result.unmet_lumens == pytest.approx(7500 - 3537)
    assert result.unmet_lux == pytest.approx((7500 - 3537) * 0.5 / 25)


def test_night_without_night_lamp_can_stay_dark():
    dark = Room(
        area_m2=10,
        targets=LIVING.targets,
        lamps=LIVING.lamps,
        night_fallback_to_ambient=False,
    )
    result = plan(2, 0, elevation=-40, room=dark)
    assert result.weights == {}
    assert not any(s.is_on for s in result.distribution.settings.values())


def test_daytime_plan_has_no_unmet_light():
    assert plan(13, elevation=35).unmet_lux == pytest.approx(0)


def test_coldest_white_caps_the_day_and_cleaning():
    capped = replace(LIVING, max_cct=3500)
    assert plan(13, elevation=35).target.cct_kelvin > 3500
    assert plan(13, elevation=35, room=capped).target.cct_kelvin == 3500
    clock = circadian_clock(
        time(13), bedtime=time(22, 30), wake_time=time(7), sun_elevation=35, sun_rising=False
    )
    cleaning = plan_room(
        capped, clock, sun_elevation=35, profile=PROFILE_MODERATE, scene=Scene.CLEANING
    )
    assert cleaning.target.cct_kelvin == 3500
    # Warmer targets are left alone.
    assert plan(21, 30, room=capped).target.cct_kelvin < 3500
