import pytest

from custom_components.circadian_layers.engine.decision import Reason, decide

BASE = {
    "automation_enabled": True,
    "allowed": True,
    "absence_pause": False,
    "presence": True,
    "target_lux": 150.0,
    "measured_lux": 50.0,
}


def run(**overrides):
    return decide(**{**BASE, **overrides})


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        ({"automation_enabled": False}, Reason.AUTOMATION_OFF),
        ({"motion_enabled": False}, Reason.MOTION_OFF),
        ({"allowed": False}, Reason.NOT_ALLOWED),
        ({"absence_pause": True}, Reason.ABSENCE_PAUSE),
        ({"presence": False}, Reason.NO_PRESENCE),
        ({"target_lux": 0}, Reason.NO_TARGET),
        ({"measured_lux": 180}, Reason.BRIGHT_ENOUGH),
        ({}, Reason.LIGHT_NEEDED),
    ],
)
def test_reasons(overrides, reason):
    assert run(**overrides).reason is reason


def test_bright_enough_reports_values():
    result = run(measured_lux=180)
    assert not result.light_needed
    assert result.measured_lux == 180
    assert result.threshold_lux == 150


def test_threshold_follows_the_target():
    assert run(measured_lux=100, target_lux=150).light_needed
    assert not run(measured_lux=100, target_lux=75).light_needed


def test_hysteresis_after_bright_enough():
    # 140 lx < 150 target, but within the 15 % band after a "bright enough" decision.
    assert not run(measured_lux=140, was_bright_enough=True).light_needed
    assert run(measured_lux=120, was_bright_enough=True).light_needed
    assert run(measured_lux=140).light_needed


def test_sun_elevation_fallback():
    high = run(measured_lux=None, sun_elevation=20, sun_elevation_threshold=5)
    assert high.reason is Reason.SUN_HIGH
    low = run(measured_lux=None, sun_elevation=2, sun_elevation_threshold=5)
    assert low.light_needed
