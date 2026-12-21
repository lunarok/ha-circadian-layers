"""Default values for the engine.

PROVISIONAL: every value in this module is a first estimate taken from the
research note "Cibles lumineuses par défaut" (Brown et al. 2022, CIE TN 015:2023,
US DOE 2017/2018/2020, IES Lighting Handbook 10th ed., EN 12464-1:2021).
They are meant to be reviewed before the first release and most of them will be
user-editable. Values flagged ``LOW CONFIDENCE`` are extrapolated, not measured.
"""

from __future__ import annotations

from enum import StrEnum


class Layer(StrEnum):
    """Light layers, from the highest source to the lowest."""

    CEILING = "ceiling"
    AMBIENT = "ambient"
    TASK = "task"
    NIGHT = "night"


class Phase(StrEnum):
    """Circadian phase of the day."""

    MORNING = "morning"
    DAY = "day"
    EVENING = "evening"
    NIGHT = "night"


class RoomUsage(StrEnum):
    """Room usage, which selects the default visual targets."""

    PASSAGE = "passage"
    STAIRS = "stairs"
    LIVING = "living"
    KITCHEN = "kitchen"
    BEDROOM = "bedroom"
    OFFICE = "office"
    BATHROOM = "bathroom"
    OUTDOOR = "outdoor"
    """Garden, terrace, front: a fixed level and colour when it is dark (see ``outdoor``)."""


# --- Melanopic DER (CIE S 026, D65 = 1) -----------------------------------
# (cct_kelvin, typical, conservative) for white LEDs, interpolated linearly in CCT.
# "conservative" is used whenever we must not exceed a cap (evening, night).
# Computed on 2026-12-07 with the CIE S 026 toolbox action spectra (v1.049a)
# over the 128 commercial phosphor LEDs of the IES TM-30 spectral library
# (|Duv| < 0.012): typical = median, conservative = 90th percentile, per CCT bin.
# The library has no LED below 2500 K: 2200 K applies the LED/blackbody ratio seen
# at 2700-3000 K to the blackbody value (0.343), conservative = blackbody value.
# 5000 K and 6500 K keep the earlier, slightly higher values (few samples there;
# they agree with Brown et al. 2022).
MELANOPIC_DER_WHITE_LED: tuple[tuple[int, float, float], ...] = (
    (2200, 0.29, 0.35),
    (2700, 0.39, 0.48),
    (3000, 0.43, 0.50),
    (3500, 0.50, 0.55),
    (4000, 0.59, 0.65),
    (5000, 0.65, 0.77),
    (6500, 0.82, 0.96),
)
# Amber/red light on RGB lamps (typical, conservative). Same method: a red LED at
# 620-630 nm gives 0.002-0.003, a direct amber LED at 590 nm 0.02, a
# phosphor-converted amber LED 0.08 (the conservative value).
MELANOPIC_DER_AMBER: tuple[float, float] = (0.01, 0.08)

# --- Vertical (eye) / horizontal illuminance ratio per layer -----------------
# PROVISIONAL engineering estimates, to be calibrated in V2.
LAYER_VERTICAL_FACTOR: dict[Layer, float] = {
    Layer.CEILING: 0.5,
    Layer.AMBIENT: 0.8,
    Layer.TASK: 0.3,
    Layer.NIGHT: 0.3,
}

# --- Visual targets per room usage (average horizontal lux) ----------------
# PROVISIONAL. (day, evening, night); None means "no light at night".
ROOM_USAGE_TARGETS_LUX: dict[RoomUsage, tuple[float, float, float | None]] = {
    # Evening values lowered on 2026-12-08 (Cédric: evenings still too bright).
    RoomUsage.PASSAGE: (100, 40, 3),
    RoomUsage.STAIRS: (100, 60, 5),
    RoomUsage.LIVING: (150, 60, 3),
    # Evening 150 -> 100 lx on 2026-12-07 (Cédric found the kitchen too bright).
    RoomUsage.KITCHEN: (300, 100, 5),
    RoomUsage.BEDROOM: (100, 25, 1),
    RoomUsage.OFFICE: (300, 150, None),
    RoomUsage.BATHROOM: (200, 80, 3),
}
"""Indoor usages only: outdoor rooms use a fixed level (see ``outdoor``)."""

# PROVISIONAL. Share of the room target given to the Task layer by usage, when
# a task lamp is in use. Presence never switches task lamps on: they join the
# plan only once someone switches them on, or in the work and cleaning scenes.
# Open question: a separate task target in lux (300-500 lx on the work plane)
# may be a better model.
TASK_LAYER_SHARE: dict[RoomUsage, float] = {
    RoomUsage.PASSAGE: 0.0,
    RoomUsage.STAIRS: 0.0,
    RoomUsage.LIVING: 0.15,
    RoomUsage.KITCHEN: 0.35,
    RoomUsage.BEDROOM: 0.15,
    RoomUsage.OFFICE: 0.4,
    RoomUsage.BATHROOM: 0.25,
}

# Multiplier for the per-room "occupant with higher light needs" option.
# PROVISIONAL: the IES doubles its values for older eyes; 1.5 is a middle ground.
HIGHER_NEEDS_FACTOR = 1.5

# --- Circadian profiles -------------------------------------------------------
# Caps are melanopic EDI (lux at the eye) as a function of hours before bedtime.
# Points are (hours_before_bedtime, cap) in decreasing hours; above the first
# point there is no cap. The first point is a short ramp from a value that
# never binds, so the cap fades in instead of jumping.
UNCAPPED_EDI = 1000.0

# Strict: Brown et al. 2022 as written.
STRICT_EVENING_EDI_CAP: tuple[tuple[float, float], ...] = (
    (3.5, UNCAPPED_EDI),
    (3.0, 10.0),
    (0.0, 10.0),
)
# Moderate (default): 30 lx EDI at bedtime -3 h, down to 10 lx at -1 h
# (validated by Cédric on 2026-12-03).
MODERATE_EVENING_EDI_CAP: tuple[tuple[float, float], ...] = (
    (3.5, UNCAPPED_EDI),
    (3.0, 30.0),
    (1.0, 10.0),
    (0.0, 10.0),
)
# Night caps (between bedtime and wake time): sleeping rooms / other rooms.
STRICT_NIGHT_EDI_CAP = (1.0, 10.0)
MODERATE_NIGHT_EDI_CAP = (3.0, 10.0)

# Evening colour temperature ceilings, same (hours_before_bedtime, kelvin) shape.
STRICT_EVENING_CCT_CAP: tuple[tuple[float, float], ...] = (
    (3.5, 6500.0),
    (3.0, 2200.0),
    (0.0, 2200.0),
)
# Warmer from 2026-12-06 (Cédric found 2600-2700 K too white in the bedroom),
# and again on 2026-12-08 (evenings still too white everywhere).
MODERATE_EVENING_CCT_CAP: tuple[tuple[float, float], ...] = (
    (3.5, 6500.0),
    (3.0, 2400.0),
    (1.0, 2200.0),
    (0.0, 2200.0),
)
NIGHT_CCT = 2200.0

# Daytime colour temperature follows the sun: (elevation_deg, kelvin).
# PROVISIONAL: 4000-5000 K at day, 6500 K only if lamps allow and without glare.
# After dusk it keeps going down, to 2200 K once the sky is dark (-12 deg).
DAY_CCT_BY_ELEVATION: tuple[tuple[float, float], ...] = (
    (-12.0, 2200.0),
    (-6.0, 2400.0),
    (0.0, 2800.0),
    (15.0, 4000.0),
    (35.0, 5000.0),
)

DAY_EDI_GOAL = 250.0  # displayed, never enforced

# Length of the circadian evening window, in hours before bedtime.
EVENING_WINDOW_HOURS = 3.0
# The visual target moves from day to evening value between -3 h and this point.
EVENING_VISUAL_RAMP_END_HOURS = 1.0
# The visual target also follows the setting sun (Cédric, 2026-12-07: brightness
# should drop along the afternoon like the colour temperature, not only from
# bedtime -3 h). Between these elevations, on the setting side only, the target
# moves this share of the way from the day value to the evening value; the
# bedtime ramp above finishes the way. PROVISIONAL.
DUSK_VISUAL_START_ELEVATION = 10.0
DUSK_VISUAL_END_ELEVATION = -6.0
DUSK_VISUAL_SHARE = 0.7
# In the evening the light moves down: once the circadian evening starts, the
# Ceiling layer takes a shrinking part of what saturated Ambient lamps cannot
# produce (none from bedtime -1 h), so a weak Ambient layer leaves the room
# dimmer rather than pushing the ceiling up. PROVISIONAL.
CEILING_SPILL_END_HOURS = 1.0
# The Night layer fades in during the last part of the evening.
NIGHT_LAYER_FADE_IN_HOURS = 0.5
# Night ends at the first presence after the wake time (a floor). If nobody is
# detected, it ends anyway this many hours after the wake time. PROVISIONAL.
WAKE_LATEST_DELAY_HOURS = 3.0
# The morning phase ends when the sun reaches this elevation while rising.
MORNING_END_ELEVATION = 10.0

# --- Layer weights ------------------------------------------------------------
# Sun elevations (deg) between which "daylightness" goes from 0 to 1.
LAYER_SUN_LOW = -6.0
LAYER_SUN_HIGH = 20.0
# Floors so that neither ceiling nor ambient disappears before the evening.
CEILING_MIN_SHARE = 0.25
AMBIENT_MIN_SHARE = 0.25

# Where a layer's share goes when the room has no lamp in that layer.
LAYER_FALLBACK: dict[Layer, tuple[Layer, ...]] = {
    Layer.CEILING: (Layer.AMBIENT, Layer.TASK),
    Layer.AMBIENT: (Layer.CEILING, Layer.TASK),
    Layer.TASK: (Layer.AMBIENT, Layer.CEILING),
    Layer.NIGHT: (Layer.AMBIENT, Layer.TASK, Layer.CEILING),
}
# Fallback order for the evening part of a share (see ``evening_factor``): the
# light moves down in the evening, so a room without Ambient lamps passes the
# Ambient share to its Task lamps before its Ceiling lamps. The share moves
# from one order to the other along the evening ramp, without a jump.
LAYER_EVENING_FALLBACK: dict[Layer, tuple[Layer, ...]] = {
    **LAYER_FALLBACK,
    Layer.AMBIENT: (Layer.TASK, Layer.CEILING),
}

# --- Photometry ---------------------------------------------------------------
# PROVISIONAL. Utilisation factor: share of emitted lumens reaching the floor.
DEFAULT_UTILISATION_FACTOR = 0.5

# PROVISIONAL. Luminous efficacy (lm/W) used to estimate lumens from watts.
LAMP_EFFICACY_LM_PER_W: dict[str, float] = {
    "led_bulb": 100.0,
    "led_strip": 75.0,
    "led_panel": 100.0,
    "fluorescent": 60.0,
    "halogen": 15.0,
    "incandescent": 12.0,
}

# Default minimum dimming level (fraction of full output) below which many
# lamps flicker or switch off. PROVISIONAL.
DEFAULT_MIN_LEVEL = 0.02

# An on/off lamp (no dimming) is judged like the others, by its own output: it goes
# on only when what is still needed once the dimmable lamps are full reaches its
# whole output (share 1.0), so it never gives more light than needed. Otherwise it
# stays off and its share goes to the other layers. A lamp setting may lower the
# share to accept some excess light.
DEFAULT_ONOFF_THRESHOLD = 1.0

# Switch-on hysteresis: once off, light is needed only when the measured level
# drops below target * (1 - hysteresis).
DEFAULT_HYSTERESIS = 0.15
