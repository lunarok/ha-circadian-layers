import pytest

from custom_components.circadian_layers.engine.illuminance import (
    Conversion,
    ConversionMode,
    clear_sky_lux,
    to_lux,
)


def test_clear_sky():
    assert clear_sky_lux(90) == pytest.approx(128_000)
    assert clear_sky_lux(30) == pytest.approx(64_000)
    assert clear_sky_lux(0) == pytest.approx(400)
    assert clear_sky_lux(-2) == pytest.approx(40)
    assert clear_sky_lux(-7) == 0


def test_linear_conversions():
    assert to_lux(100, Conversion(), 0) == 100
    assert to_lux(10, Conversion(ConversionMode.IRRADIANCE, factor=120), 0) == 1200
    assert to_lux(5, Conversion(offset=10, factor=2), 0) == 0  # never negative


def test_percent_from_two_points():
    conversion = Conversion.from_percent(20, 1020)
    assert to_lux(0, conversion, 0) == pytest.approx(20)
    assert to_lux(50, conversion, 0) == pytest.approx(520)
    assert to_lux(100, conversion, 0) == pytest.approx(1020)


def test_cloud_cover():
    conversion = Conversion(ConversionMode.CLOUD_COVER)
    assert to_lux(0, conversion, 30) == pytest.approx(64_000)
    assert to_lux(100, conversion, 30) == pytest.approx(6_400)
    assert to_lux(None, conversion, 30) is None


def test_sun_only_needs_no_value():
    assert to_lux(None, Conversion(ConversionMode.SUN_ONLY), 30) == pytest.approx(64_000)
