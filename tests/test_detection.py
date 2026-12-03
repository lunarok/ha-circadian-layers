import pytest

from custom_components.circadian_layers.detection import guess_lamp
from custom_components.circadian_layers.engine.defaults import Layer


@pytest.mark.parametrize(
    ("texts", "lumens"),
    [
        (("Hue White E27 806 lumen",), 806),
        (("GU10 345lm spot",), 345),
        (("bulb E27 1055 lm",), 1055),
        (("Bulb E27",), None),
    ],
)
def test_lumens(texts, lumens):
    assert guess_lamp(*texts).lumens == lumens


def test_kind():
    assert guess_lamp("LED strip 5 m").lamp_kind == "led_strip"
    assert guess_lamp("Ruban LED cuisine").lamp_kind == "led_strip"
    assert guess_lamp("LED panel 60x60").lamp_kind == "led_panel"
    assert guess_lamp("bulb").lamp_kind is None


@pytest.mark.parametrize(
    ("name", "layer"),
    [
        ("Plafonnier salon", Layer.CEILING),
        ("Ceiling light", Layer.CEILING),
        ("Veilleuse couloir", Layer.NIGHT),
        ("Lampe de bureau", Layer.TASK),
        ("Lampadaire", None),
    ],
)
def test_layer(name, layer):
    assert guess_lamp(name).layer == layer


def test_ignores_missing_texts():
    assert guess_lamp(None, "", None).lumens is None
