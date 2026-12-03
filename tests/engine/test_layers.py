import pytest

from custom_components.circadian_layers.engine.defaults import Layer, Phase
from custom_components.circadian_layers.engine.layers import layer_weights


def weights(phase=Phase.DAY, elevation=40.0, hours=8.0, task=0.0):
    return layer_weights(
        phase=phase, sun_elevation=elevation, hours_to_bedtime=hours, task_share=task
    )


@pytest.mark.parametrize(
    ("phase", "elevation", "hours", "task"),
    [
        (Phase.DAY, 40, 8, 0),
        (Phase.DAY, 40, 8, 0.4),
        (Phase.MORNING, 2, 15, 0.2),
        (Phase.EVENING, -10, 2, 0.15),
        (Phase.EVENING, -10, 0.2, 0.15),
        (Phase.NIGHT, -30, 20, 0.3),
    ],
)
def test_weights_sum_to_one(phase, elevation, hours, task):
    assert sum(weights(phase, elevation, hours, task).values()) == pytest.approx(1)


def test_high_sun_ceiling_dominant():
    result = weights(elevation=40)
    assert result[Layer.CEILING] > result[Layer.AMBIENT]
    assert result[Layer.NIGHT] == 0


def test_low_sun_ambient_dominant():
    result = weights(elevation=-10)
    assert result[Layer.AMBIENT] > result[Layer.CEILING]
    assert result[Layer.CEILING] > 0  # still present before the evening


def test_ceiling_fades_through_evening():
    ceilings = [weights(Phase.EVENING, -10, h / 10)[Layer.CEILING] for h in range(30, 0, -1)]
    assert ceilings == sorted(ceilings, reverse=True)
    assert weights(Phase.EVENING, -10, 0.01)[Layer.CEILING] < 0.01


def test_night_layer_fades_in_last_half_hour():
    assert weights(Phase.EVENING, -10, 1.0)[Layer.NIGHT] == 0
    assert 0 < weights(Phase.EVENING, -10, 0.25)[Layer.NIGHT] < 1
    assert weights(Phase.EVENING, -10, 0.0)[Layer.NIGHT] == pytest.approx(1)


def test_night_is_night_layer_only():
    assert weights(Phase.NIGHT) == {
        Layer.CEILING: 0,
        Layer.AMBIENT: 0,
        Layer.TASK: 0,
        Layer.NIGHT: 1,
    }


def test_task_share_respected():
    assert weights(task=0.4)[Layer.TASK] == pytest.approx(0.4)


def test_weights_continuous_over_the_day():
    """No jump larger than a few percent between two samples one degree apart."""
    previous = weights(elevation=-20)
    for elevation in range(-19, 61):
        current = weights(elevation=elevation)
        for layer in Layer:
            assert abs(current[layer] - previous[layer]) < 0.05
        previous = current
