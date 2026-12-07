import pytest

from custom_components.circadian_layers.engine._math import (
    countdown_curve,
    interpolate,
    smoothstep,
)
from custom_components.circadian_layers.engine.defaults import Layer
from custom_components.circadian_layers.engine.melanopic import (
    eye_illuminance,
    melanopic_der,
    melanopic_edi,
)
from custom_components.circadian_layers.engine.photometry import (
    brightness_to_level,
    level_to_brightness,
    lumens_for_lux,
    lux_for_lumens,
    watts_to_lumens,
)


def test_smoothstep_edges_and_middle():
    assert smoothstep(0, 10, -1) == 0
    assert smoothstep(0, 10, 11) == 1
    assert smoothstep(0, 10, 5) == pytest.approx(0.5)
    # Decreasing edges work too (used for "hours before bedtime").
    assert smoothstep(3, 0, 3) == 0
    assert smoothstep(3, 0, 0) == 1


def test_interpolate_clamps_and_interpolates():
    points = [(0, 0), (10, 100)]
    assert interpolate(points, -5) == 0
    assert interpolate(points, 15) == 100
    assert interpolate(points, 2.5) == pytest.approx(25)


def test_countdown_curve_inactive_above_first_point():
    curve = ((3.0, 30.0), (1.0, 10.0), (0.0, 10.0))
    assert countdown_curve(curve, 5) is None
    assert countdown_curve(curve, 3) == pytest.approx(30)
    assert countdown_curve(curve, 2) == pytest.approx(20)
    assert countdown_curve(curve, 0.5) == pytest.approx(10)


def test_lux_lumens_round_trip():
    lumens = lumens_for_lux(100, area_m2=20, utilisation=0.5)
    assert lumens == pytest.approx(4000)
    assert lux_for_lumens(lumens, area_m2=20, utilisation=0.5) == pytest.approx(100)


def test_lux_lumens_rejects_bad_area():
    with pytest.raises(ValueError):
        lumens_for_lux(100, area_m2=0)


def test_watts_to_lumens():
    assert watts_to_lumens(9, "led_bulb") == pytest.approx(900)
    assert watts_to_lumens(40, "halogen") == pytest.approx(600)
    with pytest.raises(ValueError):
        watts_to_lumens(10, "candle")


def test_brightness_keeps_lamp_on_at_tiny_levels():
    assert level_to_brightness(0) == 0
    assert level_to_brightness(0.0001) == 1
    assert level_to_brightness(1) == 255
    assert level_to_brightness(2) == 255


def test_brightness_gamma_round_trip():
    for gamma in (1.0, 2.0):
        brightness = level_to_brightness(0.25, gamma)
        assert brightness_to_level(brightness, gamma) == pytest.approx(0.25, abs=0.01)
    # With gamma 2 a quarter of the lumens needs half the brightness.
    assert level_to_brightness(0.25, 2.0) == 128


def test_mder_interpolates_and_orders():
    assert melanopic_der(2700) == pytest.approx(0.39)
    assert melanopic_der(2700, conservative=True) == pytest.approx(0.48)
    assert melanopic_der(2850) == pytest.approx(0.41)
    # Clamped outside the table.
    assert melanopic_der(1800) == pytest.approx(0.29)
    assert melanopic_der(8000) == pytest.approx(0.82)
    assert melanopic_der(3000, amber=True) < melanopic_der(2200)
    # Warmer light is always less melanopic.
    values = [melanopic_der(k) for k in range(2200, 6501, 100)]
    assert values == sorted(values)


def test_edi_uses_layer_vertical_factor():
    layer_lux = {Layer.CEILING: 100.0, Layer.AMBIENT: 100.0}
    assert eye_illuminance(layer_lux) == pytest.approx(50 + 80)
    assert melanopic_edi(layer_lux, 2700) == pytest.approx(130 * 0.39)
