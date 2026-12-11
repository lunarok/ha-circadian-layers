import pytest

from custom_components.circadian_layers.engine.apply import (
    GROUP_STEPS,
    NIGHT_RED_XY,
    OFF,
    LampCapabilities,
    LampCommand,
    changed_parts,
    kelvin_to_xy,
    lamp_command,
    outside_change,
    visible_change,
    without,
)

WHITE = LampCapabilities.from_modes(["color_temp"], 2200, 6500)
WHITE_2700 = LampCapabilities.from_modes(["color_temp"], 2700, 6500)
COLOR_2700 = LampCapabilities.from_modes(["color_temp", "xy"], 2700, 6500)
RGB = LampCapabilities.from_modes(["hs"])
DIMMER = LampCapabilities.from_modes(["brightness"])
SWITCH = LampCapabilities.from_modes(None)


@pytest.mark.parametrize(
    ("kelvin", "xy"),
    [(2700, (0.4599, 0.4106)), (4000, (0.3805, 0.3768)), (6500, (0.3135, 0.3237))],
)
def test_kelvin_to_xy_matches_the_planckian_locus(kelvin, xy):
    assert kelvin_to_xy(kelvin) == pytest.approx(xy, abs=0.002)


def test_level_zero_is_off():
    assert lamp_command(0, 3000, WHITE) == OFF


def test_white_lamp_gets_kelvins_clamped_to_its_range():
    assert lamp_command(0.5, 3000, WHITE) == LampCommand(True, 128, kelvin=3000)
    assert lamp_command(0.5, 2200, WHITE_2700).kelvin == 2700


def test_colour_lamp_goes_below_its_white_range_in_xy():
    command = lamp_command(0.1, 2200, COLOR_2700)
    assert command.kelvin is None
    assert command.xy == kelvin_to_xy(2200)


def test_colour_only_lamp_uses_xy():
    assert lamp_command(1, 3000, RGB).xy == kelvin_to_xy(3000)


def test_dimmer_and_switch():
    assert lamp_command(0.5, 3000, DIMMER) == LampCommand(True, 128)
    assert lamp_command(0.01, 3000, SWITCH) == LampCommand(True)


def test_gamma_changes_brightness():
    caps = LampCapabilities.from_modes(["brightness"], gamma=2.0)
    assert lamp_command(0.25, 3000, caps).brightness == 128


def test_visible_change_ignores_tiny_steps():
    current = LampCommand(True, 100, kelvin=3000)
    assert not visible_change(current, LampCommand(True, 101, kelvin=3020))
    assert visible_change(current, LampCommand(True, 110, kelvin=3000))
    assert visible_change(current, LampCommand(True, 100, kelvin=2900))
    assert visible_change(current, OFF)
    assert not visible_change(OFF, OFF)
    assert visible_change(current, LampCommand(True, 100, xy=(0.5, 0.41)))


def test_red_at_night_only_on_colour_lamps():
    assert lamp_command(0.1, 2200, COLOR_2700, red=True).xy == NIGHT_RED_XY
    assert lamp_command(0.1, 2200, RGB, red=True).xy == NIGHT_RED_XY
    assert lamp_command(0.1, 2200, WHITE, red=True) == lamp_command(0.1, 2200, WHITE)


@pytest.mark.parametrize(
    ("modes", "kind"),
    [
        (["onoff"], "onoff"),
        (None, "onoff"),
        (["brightness"], "brightness"),
        (["color_temp"], "color_temp"),
        (["color_temp", "xy"], "color"),
        (["rgbww"], "color"),
    ],
)
def test_lamp_kind(modes, kind):
    assert LampCapabilities.from_modes(modes).kind == kind


def test_switch_only_lamp_never_gets_brightness_or_colour():
    caps = LampCapabilities.from_modes(["onoff"])
    for red in (False, True):
        command = lamp_command(0.4, 1800, caps, red=red)
        assert command == LampCommand(on=True)


def test_brightness_only_lamp_never_gets_a_colour():
    command = lamp_command(0.5, 2200, DIMMER, red=True)
    assert command.brightness is not None
    assert command.kelvin is None
    assert command.xy is None


def test_groups_need_larger_changes():
    current = LampCommand(True, 100, kelvin=3000)
    assert visible_change(current, LampCommand(True, 104, kelvin=3000))
    assert not visible_change(current, LampCommand(True, 104, kelvin=3080), GROUP_STEPS)
    assert changed_parts(current, LampCommand(True, 101, kelvin=3100), GROUP_STEPS) == (
        False,
        True,
    )
    assert changed_parts(current, LampCommand(True, 106, kelvin=3020), GROUP_STEPS) == (
        True,
        False,
    )


def test_without_drops_parts_but_keeps_switching():
    command = LampCommand(on=True, brightness=100, kelvin=3000)
    assert without(command, brightness=True) == LampCommand(on=True, kelvin=3000)
    assert without(command, colour=True) == LampCommand(on=True, brightness=100)
    assert without(OFF, brightness=True) == OFF


def test_outside_change_tells_a_dimmer_from_our_own_lamp():
    asked = LampCommand(on=True, brightness=150, kelvin=3000)
    at_target = LampCommand(on=True, brightness=150, kelvin=3000)
    # A dimmer: brightness moves away from what was asked.
    assert outside_change(at_target, LampCommand(True, 60, 3000), asked) == (True, False)
    # Rounding: a step of a few units is not a change.
    assert outside_change(at_target, LampCommand(True, 146, 3000), asked) == (False, False)
    # Same colour reported as xy: not a change.
    as_xy = LampCommand(True, 150, None, kelvin_to_xy(3000))
    assert outside_change(at_target, as_xy, asked) == (False, False)
    # Another colour from the maker's app.
    assert outside_change(at_target, LampCommand(True, 150, 6000), asked) == (False, True)
    # A lamp stopping at its own warmest white moves towards the request: not a change.
    warm = LampCommand(on=True, brightness=150, kelvin=2200)
    assert outside_change(LampCommand(True, 150, 4000), LampCommand(True, 150, 2700), warm) == (
        False,
        False,
    )
