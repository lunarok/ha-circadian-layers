import pytest

from custom_components.circadian_layers.engine import curves
from custom_components.circadian_layers.engine.curves import (
    PROFILE_MODERATE,
    PROFILE_STRICT,
    VisualTargets,
    apply_edi_cap,
    custom_profile,
    day_cct,
    room_target,
    visual_lux,
)
from custom_components.circadian_layers.engine.defaults import NIGHT_CCT, Layer, Phase

LIVING = VisualTargets(day=150, evening=75, night=3)


def target(phase, hours, elevation=-10.0, profile=PROFILE_MODERATE, **kwargs):
    return room_target(
        phase=phase,
        hours_to_bedtime=hours,
        sun_elevation=elevation,
        targets=kwargs.pop("targets", LIVING),
        profile=profile,
        **kwargs,
    )


def test_day_cct_follows_sun():
    assert day_cct(-20) == pytest.approx(2200)
    assert day_cct(-6) == pytest.approx(2400)
    assert day_cct(15) == pytest.approx(4000)
    assert day_cct(60) == pytest.approx(5000)
    assert day_cct(5) < day_cct(10) < day_cct(20)


def test_visual_lux_ramps_from_day_to_evening():
    assert visual_lux(Phase.DAY, 6, LIVING) == 150
    assert visual_lux(Phase.EVENING, 3, LIVING) == pytest.approx(150)
    assert visual_lux(Phase.EVENING, 2, LIVING) == pytest.approx(112.5)
    assert visual_lux(Phase.EVENING, 1, LIVING) == pytest.approx(75)
    assert visual_lux(Phase.EVENING, 0.2, LIVING) == pytest.approx(75)
    assert visual_lux(Phase.NIGHT, 0, LIVING) == 3
    assert visual_lux(Phase.NIGHT, 0, VisualTargets(300, 150, None)) == 0


def test_no_cap_during_the_day():
    result = target(Phase.DAY, 8, elevation=40)
    assert result.edi_cap is None
    assert result.cct_kelvin == pytest.approx(5000)
    assert result.visual_lux == 150


def test_moderate_evening_caps():
    assert target(Phase.EVENING, 3).edi_cap == pytest.approx(30)
    assert target(Phase.EVENING, 2).edi_cap == pytest.approx(20)
    assert target(Phase.EVENING, 1).edi_cap == pytest.approx(10)
    assert target(Phase.EVENING, 0.1).edi_cap == pytest.approx(10)


def test_strict_evening_caps():
    assert target(Phase.EVENING, 3, profile=PROFILE_STRICT).edi_cap == pytest.approx(10)
    assert target(Phase.EVENING, 3, profile=PROFILE_STRICT).cct_kelvin == pytest.approx(2200)


def test_cap_fades_in_before_the_evening_window():
    early = target(Phase.DAY, 3.4).edi_cap
    assert early is not None
    assert early > 30


def test_evening_cct_never_rises_and_reaches_2200():
    values = [target(Phase.EVENING, h / 10, elevation=5).cct_kelvin for h in range(30, -1, -1)]
    assert values == sorted(values, reverse=True)
    assert values[0] == pytest.approx(2400)
    assert values[-1] == pytest.approx(2200)


def test_evening_cct_keeps_low_sun_value_when_warmer():
    # A dark sky already gives 2200 K: the cap does not raise it.
    assert target(Phase.EVENING, 2.5, elevation=-20).cct_kelvin == pytest.approx(2200)


def test_moderate_evening_cct_is_warm_an_hour_before_bedtime():
    assert target(Phase.EVENING, 1.0, elevation=5).cct_kelvin == pytest.approx(2200)
    assert target(Phase.EVENING, 2.0, elevation=5).cct_kelvin == pytest.approx(2300)


def test_night_targets():
    bedroom = target(Phase.NIGHT, 20, sleeping_room=True)
    other = target(Phase.NIGHT, 20)
    assert bedroom.edi_cap == 3
    assert other.edi_cap == 10
    assert bedroom.cct_kelvin == NIGHT_CCT
    assert target(Phase.NIGHT, 20, profile=PROFILE_STRICT, sleeping_room=True).edi_cap == 1


def test_need_factor_scales_visual_target_only():
    normal = target(Phase.EVENING, 2)
    higher = target(Phase.EVENING, 2, need_factor=1.5)
    assert higher.visual_lux == pytest.approx(normal.visual_lux * 1.5)
    assert higher.edi_cap == normal.edi_cap


def test_apply_edi_cap_scales_down():
    # 100 lx ceiling at 2700 K: 100 * 0.5 * 0.48 = 24 EDI > 10.
    result = apply_edi_cap({Layer.CEILING: 100.0}, 2700, 10, task_exempt=False)
    assert result.capped
    assert result.edi == pytest.approx(10)
    assert result.layer_lux[Layer.CEILING] == pytest.approx(100 * 10 / 24)


def test_apply_edi_cap_leaves_low_levels_alone():
    result = apply_edi_cap({Layer.AMBIENT: 10.0}, 2700, 10, task_exempt=False)
    assert not result.capped
    assert result.layer_lux[Layer.AMBIENT] == 10


def test_apply_edi_cap_without_cap():
    result = apply_edi_cap({Layer.CEILING: 500.0}, 5000, None, task_exempt=False)
    assert not result.capped
    assert result.layer_lux[Layer.CEILING] == 500


def test_task_layer_exempt_from_cap():
    lux = {Layer.AMBIENT: 100.0, Layer.TASK: 300.0}
    exempt = apply_edi_cap(lux, 2700, 10, task_exempt=True)
    assert exempt.layer_lux[Layer.TASK] == 300
    assert exempt.layer_lux[Layer.AMBIENT] * 0.8 * 0.48 == pytest.approx(10)
    strict = apply_edi_cap(lux, 2700, 10, task_exempt=False)
    assert strict.layer_lux[Layer.TASK] < 300
    assert strict.edi == pytest.approx(10)


def test_visual_target_follows_the_setting_sun():
    # Afternoon, sun still high: day value.
    assert visual_lux(Phase.DAY, 8, LIVING, sun_elevation=20, sun_rising=False) == 150
    # After dusk, well before bedtime: 70 % of the way to the evening value.
    assert visual_lux(Phase.DAY, 5, LIVING, sun_elevation=-10, sun_rising=False) == pytest.approx(
        150 - 0.7 * 75
    )
    # The bedtime ramp still finishes the way.
    assert visual_lux(
        Phase.EVENING, 1, LIVING, sun_elevation=-30, sun_rising=False
    ) == pytest.approx(75)
    # Mornings are never dimmed by a low sun.
    assert visual_lux(Phase.MORNING, 15, LIVING, sun_elevation=-5, sun_rising=True) == 150


def test_shifted_profile_moves_evening_ceilings_and_night_colour():
    warmer = curves.shifted(curves.PROFILE_MODERATE, -300)
    original = curves.PROFILE_MODERATE.evening_cct_cap
    assert warmer.evening_cct_cap[0] == original[0]
    assert [k for _h, k in warmer.evening_cct_cap[1:]] == [
        max(curves.MIN_SHIFTED_CCT, k - 300) for _h, k in original[1:]
    ]
    assert warmer.night_cct == curves.PROFILE_MODERATE.night_cct - 300
    assert curves.shifted(curves.PROFILE_MODERATE, 0) is curves.PROFILE_MODERATE
    assert curves.shifted(curves.PROFILE_STRICT, -1000).night_cct == curves.MIN_SHIFTED_CCT


def test_morning_target_fades_into_the_day():
    targets = VisualTargets(day=150, evening=75, night=3, morning=60)
    early = visual_lux(Phase.MORNING, 15, targets, sun_elevation=0, sun_rising=True)
    late = visual_lux(Phase.MORNING, 14, targets, sun_elevation=9.99, sun_rising=True)
    day = visual_lux(Phase.DAY, 10, targets, sun_elevation=20, sun_rising=True)
    assert early == 60
    assert 60 < late < 150
    assert day == 150
    # Without a morning target, the morning is the day.
    assert visual_lux(Phase.MORNING, 15, LIVING, sun_elevation=0) == LIVING.day


def test_custom_profile_never_gets_colder_towards_bedtime():
    profile = custom_profile(
        evening_edi=40,
        late_edi=10,
        evening_cct=2300,
        late_cct=2700,
        night_edi_sleeping_room=1,
        night_edi_other_room=10,
        night_cct=2200,
        task_exempt=True,
    )
    assert dict(profile.evening_cct_cap)[1.0] == 2300
    assert profile.evening_edi_cap[0][0] == 3.5  # fades in like the other profiles
