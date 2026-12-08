import pytest

from custom_components.circadian_layers.engine.defaults import Layer
from custom_components.circadian_layers.engine.distribution import (
    Lamp,
    distribute,
    resolve_weights,
)

C, A, T, N = Layer.CEILING, Layer.AMBIENT, Layer.TASK, Layer.NIGHT


def test_resolve_weights_moves_absent_layer_to_fallback():
    result = resolve_weights({C: 0.6, A: 0.4, N: 0.0}, {A})
    assert result == {A: pytest.approx(1)}


def test_resolve_weights_night_falls_back_to_ambient():
    assert resolve_weights({N: 1.0}, {C, A}) == {A: pytest.approx(1)}


def test_resolve_weights_without_fallback_drops_share():
    assert resolve_weights({N: 1.0}, {C, A}, no_fallback={N}) == {}


def test_resolve_weights_renormalises():
    # Task has no lamp: its share goes to its first fallback, Ambient.
    result = resolve_weights({C: 0.3, A: 0.3, T: 0.4}, {C, A})
    assert result[C] == pytest.approx(0.3)
    assert result[A] == pytest.approx(0.7)


def test_resolve_weights_empty_when_nothing_applies():
    assert resolve_weights({C: 0.0}, {C}) == {}


def test_lamp_validation():
    with pytest.raises(ValueError):
        Lamp("bad", C, 0)
    with pytest.raises(ValueError):
        Lamp("bad", C, 100, min_level=1.2)


def test_proportional_same_level_for_all_lamps():
    lamps = [Lamp("big", A, 800), Lamp("small", A, 250)]
    result = distribute({A: 525}, lamps)
    big, small = result.settings["big"], result.settings["small"]
    assert big.level == pytest.approx(small.level)
    assert big.lumens == pytest.approx(400)
    assert small.lumens == pytest.approx(125)
    assert result.unmet_lumens == pytest.approx(0)


def test_layer_saturation_spills_to_other_layers():
    lamps = [Lamp("ceil", C, 1000), Lamp("amb", A, 200)]
    result = distribute({C: 300, A: 600}, lamps)
    assert result.settings["amb"].level == pytest.approx(1)
    assert result.settings["ceil"].lumens == pytest.approx(700)
    assert result.delivered_lumens == pytest.approx(900)


def test_saturation_everywhere_reports_unmet():
    lamps = [Lamp("ceil", C, 500), Lamp("amb", A, 200)]
    result = distribute({C: 1000, A: 1000}, lamps)
    assert all(s.level == pytest.approx(1) for s in result.settings.values())
    assert result.unmet_lumens == pytest.approx(1300)


def test_spill_does_not_wake_a_layer_without_share():
    lamps = [Lamp("ceil", C, 1000), Lamp("amb", A, 200)]
    result = distribute({A: 600}, lamps)
    assert result.settings["ceil"].level == 0
    assert result.unmet_lumens == pytest.approx(400)


def test_lamp_below_minimum_is_switched_off_and_others_take_over():
    lamps = [Lamp("strong", A, 1000, min_level=0.01), Lamp("flicker", A, 100, min_level=0.2)]
    result = distribute({A: 55}, lamps)
    assert result.settings["flicker"].level == 0
    assert result.settings["strong"].lumens == pytest.approx(55)


def test_single_lamp_rounded_up_to_minimum():
    lamps = [Lamp("only", N, 100, min_level=0.1)]
    result = distribute({N: 6}, lamps)
    assert result.settings["only"].level == pytest.approx(0.1)


def test_single_lamp_switched_off_when_far_below_minimum():
    lamps = [Lamp("only", N, 100, min_level=0.1)]
    result = distribute({N: 3}, lamps)
    assert not result.settings["only"].is_on
    assert result.unmet_lumens == pytest.approx(3)


def test_primary_lamp_first_then_top_up():
    lamps = [
        Lamp("side", C, 800),
        Lamp("main", C, 400, primary=True),
        Lamp("small", C, 200),
    ]
    result = distribute({C: 600}, lamps)
    assert result.settings["main"].level == pytest.approx(1)
    # Then the strongest of the others.
    assert result.settings["side"].lumens == pytest.approx(200)
    assert result.settings["small"].level == 0


def test_primary_top_up_respects_minimum():
    lamps = [Lamp("main", C, 400, primary=True), Lamp("extra", C, 1000, min_level=0.05)]
    # 410 lm: extra would get 10 lm = 1 %, under half its 5 % minimum: off.
    result = distribute({C: 410}, lamps)
    assert result.settings["main"].level == pytest.approx(1)
    assert result.settings["extra"].level == 0


def test_every_lamp_gets_a_setting():
    lamps = [Lamp("a", A, 300), Lamp("n", N, 50)]
    result = distribute({A: 100}, lamps)
    assert set(result.settings) == {"a", "n"}
    assert result.layer_lumens[N] == 0


def test_no_lamp_level_above_one():
    lamps = [Lamp("a", A, 300), Lamp("b", A, 300, primary=True), Lamp("c", C, 100)]
    result = distribute({A: 5000, C: 5000}, lamps)
    assert all(0 <= s.level <= 1 for s in result.settings.values())


# --- lamps that can only be switched on or off ---------------------------------


def test_switch_only_lamp_goes_on_only_when_its_whole_output_is_needed():
    lamp = Lamp("onoff", A, 750, switch_only=True)
    almost = distribute({A: 740}, [lamp]).settings["onoff"]  # 99 % of its output
    enough = distribute({A: 750}, [lamp]).settings["onoff"]
    assert almost.level == 0
    assert enough.level == 1
    assert enough.lumens == 750


def test_switch_only_lamp_off_gives_its_share_to_other_layers():
    # A dim evening: the on/off lamp alone in Ambient would give far more than needed.
    lamps = [Lamp("onoff", A, 750, switch_only=True), Lamp("spot", C, 600)]
    result = distribute({A: 150, C: 50}, lamps)
    assert result.settings["onoff"].level == 0
    assert result.settings["spot"].lumens == pytest.approx(200)


def test_switch_only_lamp_threshold_is_configurable():
    onoff_lamp = Lamp("onoff", A, 750, switch_only=True, onoff_threshold=0.2)
    assert distribute({A: 200}, [onoff_lamp]).settings["onoff"].level == 1


def test_dimmable_lamps_are_used_before_switch_only_lamps():
    dimmable = Lamp("ceiling", A, 800)
    onoff_lamp = Lamp("onoff", A, 750, switch_only=True)
    result = distribute({A: 600}, [dimmable, onoff_lamp])
    assert result.settings["onoff"].level == 0
    assert result.settings["ceiling"].level == pytest.approx(0.75)


def test_switch_only_lamp_goes_on_when_dimmable_lamps_are_short():
    dimmable = Lamp("ceiling", A, 800)
    onoff_lamp = Lamp("onoff", A, 750, switch_only=True)
    result = distribute({A: 1450}, [dimmable, onoff_lamp])
    # 1450 lm needed, the dimmable lamp gives 800: the 650 lm left are less than the
    # on/off lamp's 750 lm, so it stays off.
    assert result.settings["onoff"].level == 0
    # From 1550 lm, 750 lm are left: it goes on at full output with the dimmable lamp.
    result = distribute({A: 1550}, [dimmable, onoff_lamp])
    assert result.settings["onoff"].level == 1
    assert result.settings["ceiling"].lumens == pytest.approx(800)
    assert result.delivered_lumens == pytest.approx(1550)


def test_switch_only_lamp_stays_off_for_a_small_shortfall():
    dimmable = Lamp("ceiling", A, 800)
    onoff_lamp = Lamp("onoff", A, 750, switch_only=True)
    result = distribute({A: 900}, [dimmable, onoff_lamp])  # 100 lm short = 13 %
    assert result.settings["onoff"].level == 0
    assert result.settings["ceiling"].level == 1
    assert result.unmet_lumens == pytest.approx(100)


def test_ceiling_takes_no_spill_late_in_the_evening():
    lamps = [Lamp("ceiling", C, 3000), Lamp("lamp", A, 500)]
    day = distribute({C: 200, A: 1000}, lamps)
    assert day.settings["ceiling"].lumens == pytest.approx(700)
    evening = distribute({C: 200, A: 1000}, lamps, spill_into_ceiling=0.0)
    assert evening.settings["ceiling"].lumens == pytest.approx(200)
    assert evening.settings["lamp"].level == pytest.approx(1.0)
    half = distribute({C: 200, A: 1000}, lamps, spill_into_ceiling=0.5)
    assert half.settings["ceiling"].lumens == pytest.approx(700)
