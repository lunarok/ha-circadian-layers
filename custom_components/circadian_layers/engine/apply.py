"""Turn a lamp setting into a command the lamp can execute.

Colour follows the lamp's capabilities: colour temperature in kelvins when the
lamp supports it, or an xy colour on the Planckian locus for temperatures below
the lamp's range when it has colour (very warm evening light, as HCL does).
A command is only sent when the change is visible.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace

from .photometry import level_to_brightness

# Colour modes as Home Assistant names them.
MODE_ONOFF = "onoff"
MODE_COLOR_TEMP = "color_temp"
COLOR_MODES = frozenset({"hs", "xy", "rgb", "rgbw", "rgbww"})
DIMMABLE_MODES = frozenset({"brightness", MODE_COLOR_TEMP, "white"}) | COLOR_MODES

# How a lamp is driven (diagnostic).
KIND_ONOFF = "onoff"
KIND_BRIGHTNESS = "brightness"
KIND_COLOR_TEMP = "color_temp"
KIND_COLOR = "color"

# Smallest changes worth a command. PROVISIONAL.
BRIGHTNESS_STEP = 3
"""Out of 255: about 1 %, below what the eye notices in a steady room."""
KELVIN_STEP = 50
XY_STEP = 0.005

# PROVISIONAL: deep red for the night (CIE 1931 xy), about 620-630 nm. Its melanopic
# effect is far below warm white (see MELANOPIC_DER_AMBER); the EDI estimate
# keeps the white value, so it stays on the safe side.
NIGHT_RED_XY = (0.68, 0.31)

KIM_MIN_KELVIN = 1667
KIM_MAX_KELVIN = 25000


@dataclass(frozen=True)
class LampCapabilities:
    """What a lamp can do, read from its state attributes."""

    color_modes: frozenset[str]
    min_kelvin: int | None = None
    max_kelvin: int | None = None
    gamma: float = 1.0

    @classmethod
    def from_modes(
        cls,
        modes: Iterable[str] | None,
        min_kelvin: int | None = None,
        max_kelvin: int | None = None,
        gamma: float = 1.0,
    ) -> LampCapabilities:
        """Build from ``supported_color_modes`` (None or empty: on/off only)."""
        return cls(frozenset(modes or (MODE_ONOFF,)), min_kelvin, max_kelvin, gamma)

    @property
    def dimmable(self) -> bool:
        """True when the lamp accepts a brightness."""
        return bool(self.color_modes & DIMMABLE_MODES)

    @property
    def has_color(self) -> bool:
        """True when the lamp accepts an xy colour."""
        return bool(self.color_modes & COLOR_MODES)

    def white_only(self) -> LampCapabilities:
        """Return the lamp driven by colour temperature only.

        For lamps whose colour channel lights a separate source (an accent ring
        around a white panel, for example): a colour would light that source
        instead of the main light. Lamps without colour temperature are left as
        they are.
        """
        if MODE_COLOR_TEMP not in self.color_modes:
            return self
        return replace(self, color_modes=self.color_modes - COLOR_MODES)

    @property
    def kind(self) -> str:
        """How the lamp is driven: onoff, brightness, color_temp or color."""
        if not self.dimmable:
            return KIND_ONOFF
        if self.has_color:
            return KIND_COLOR
        if MODE_COLOR_TEMP in self.color_modes:
            return KIND_COLOR_TEMP
        return KIND_BRIGHTNESS


@dataclass(frozen=True)
class LampCommand:
    """Target or current state of a lamp."""

    on: bool
    brightness: int | None = None
    kelvin: int | None = None
    xy: tuple[float, float] | None = None


OFF = LampCommand(on=False)


def kelvin_to_xy(kelvin: float) -> tuple[float, float]:
    """Return the CIE 1931 xy point of a black body (Kim et al. 2002 approximation)."""
    t = min(max(kelvin, KIM_MIN_KELVIN), KIM_MAX_KELVIN)
    if t <= 4000:
        x = -0.2661239e9 / t**3 - 0.2343589e6 / t**2 + 0.8776956e3 / t + 0.179910
    else:
        x = -3.0258469e9 / t**3 + 2.1070379e6 / t**2 + 0.2226347e3 / t + 0.240390
    if t <= 2222:
        y = -1.1063814 * x**3 - 1.34811020 * x**2 + 2.18555832 * x - 0.20219683
    elif t <= 4000:
        y = -0.9549476 * x**3 - 1.37418593 * x**2 + 2.09137015 * x - 0.16748867
    else:
        y = 3.0817580 * x**3 - 5.87338670 * x**2 + 3.75112997 * x - 0.37001483
    return round(x, 4), round(y, 4)


def lamp_command(  # noqa: PLR0911 - one exit per lamp kind reads best
    level: float, cct_kelvin: float, caps: LampCapabilities, *, red: bool = False
) -> LampCommand:
    """Return the command for a lamp at ``level`` (0-1 of its lumens) and ``cct_kelvin``.

    ``red`` asks for red light instead of white, used at night on lamps whose
    owner chose it; it only applies to lamps that have colour.
    """
    if level <= 0:
        return OFF
    if not caps.dimmable:
        return LampCommand(on=True)
    brightness = level_to_brightness(level, caps.gamma)
    if red and caps.has_color:
        return LampCommand(on=True, brightness=brightness, xy=NIGHT_RED_XY)
    kelvin = round(cct_kelvin)
    if MODE_COLOR_TEMP in caps.color_modes:
        low = caps.min_kelvin or kelvin
        high = caps.max_kelvin or max(kelvin, low)
        if kelvin < low and caps.has_color:
            return LampCommand(on=True, brightness=brightness, xy=kelvin_to_xy(kelvin))
        return LampCommand(on=True, brightness=brightness, kelvin=min(max(kelvin, low), high))
    if caps.has_color:
        return LampCommand(on=True, brightness=brightness, xy=kelvin_to_xy(kelvin))
    return LampCommand(on=True, brightness=brightness)


@dataclass(frozen=True)
class Steps:
    """Smallest changes worth a command."""

    brightness: int = BRIGHTNESS_STEP
    kelvin: int = KELVIN_STEP
    xy: float = XY_STEP


STEPS = Steps()
GROUP_STEPS = Steps(brightness=5, kelvin=100, xy=0.01)
"""Groups: every command is a network broadcast, so only send larger changes. PROVISIONAL."""


def changed_parts(
    current: LampCommand, target: LampCommand, steps: Steps = STEPS
) -> tuple[bool, bool]:
    """Return whether the brightness and the colour of a lit lamp change visibly."""
    brightness = target.brightness is not None and (
        current.brightness is None
        or abs(current.brightness - target.brightness) >= steps.brightness
    )
    if target.kelvin is not None:
        colour = current.kelvin is None or abs(current.kelvin - target.kelvin) >= steps.kelvin
    elif target.xy is not None:
        colour = current.xy is None or (
            max(abs(a - b) for a, b in zip(current.xy, target.xy, strict=True)) >= steps.xy
        )
    else:
        colour = False
    return brightness, colour


def visible_change(current: LampCommand, target: LampCommand, steps: Steps = STEPS) -> bool:
    """Return True when going from ``current`` to ``target`` is worth a command."""
    if current.on != target.on:
        return True
    if not target.on:
        return False
    return any(changed_parts(current, target, steps))
