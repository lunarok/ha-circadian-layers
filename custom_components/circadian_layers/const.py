"""Constants for the Home Assistant side of Circadian Layers."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

from .engine.defaults import LAMP_EFFICACY_LM_PER_W, Layer, RoomUsage

DOMAIN: Final = "circadian_layers"

# Subentry types
SUBENTRY_ROOM: Final = "room"
SUBENTRY_LAMP: Final = "lamp"

# Global entry (options)
CONF_BEDTIME: Final = "bedtime"
CONF_WAKE_TIME: Final = "wake_time"
CONF_BEDTIME_ENTITY: Final = "bedtime_entity"
"""An input_datetime or a time sensor that gives the bedtime, which may change daily."""
CONF_WAKE_ENTITY: Final = "wake_entity"
"""The same for the wake time. Both exist for the household and for each room."""
BEDTIME_ENTITY_DOMAINS: Final = ("input_datetime", "sensor")
CONF_PROFILE: Final = "profile"
CONF_MANUAL_TIMEOUT: Final = "manual_timeout"

# Household light sensor fallback chain: a list of {entity, mode, offset, factor,
# cloud_attenuation, cloud_exponent}.
CONF_FALLBACKS: Final = "illuminance_fallbacks"
CONF_STALE_MIN: Final = "fallback_stale_minutes"
DEFAULT_STALE_MIN: Final = 30.0
"""Minutes without news from a light sensor and its device before it counts as frozen
(household value, optional room override; 0: never frozen, only unavailability counts)."""
CONF_ENTITY: Final = "entity"
CONF_MODE: Final = "mode"
CONF_CLOUD_ATTENUATION: Final = "cloud_attenuation"
CONF_CLOUD_EXPONENT: Final = "cloud_exponent"

DEFAULT_BEDTIME: Final = "22:30:00"
DEFAULT_WAKE_TIME: Final = "07:00:00"
DEFAULT_MANUAL_TIMEOUT_MIN: Final = 60.0
"""A lamp changed by hand returns to automatic after this delay (0: when the room empties)."""

PROFILE_STRICT: Final = "strict"
PROFILE_MODERATE: Final = "moderate"
PROFILE_CUSTOM: Final = "custom"
PROFILES: Final = (PROFILE_MODERATE, PROFILE_STRICT, PROFILE_CUSTOM)
DEFAULT_PROFILE: Final = PROFILE_MODERATE

# Custom profile (household options): the moderate profile's shape with the
# user's own values. Defaults are the moderate profile's.
CONF_CUSTOM_EVENING_EDI: Final = "custom_evening_edi"
CONF_CUSTOM_LATE_EDI: Final = "custom_late_edi"
CONF_CUSTOM_EVENING_KELVIN: Final = "custom_evening_kelvin"
CONF_CUSTOM_LATE_KELVIN: Final = "custom_late_kelvin"
CONF_CUSTOM_NIGHT_EDI_BEDROOM: Final = "custom_night_edi_bedroom"
CONF_CUSTOM_NIGHT_EDI_OTHER: Final = "custom_night_edi_other"
CONF_CUSTOM_NIGHT_KELVIN: Final = "custom_night_kelvin"
CONF_CUSTOM_TASK_EXEMPT: Final = "custom_task_exempt"
CUSTOM_PROFILE_DEFAULTS: Final = {
    CONF_CUSTOM_EVENING_EDI: 30.0,
    CONF_CUSTOM_LATE_EDI: 10.0,
    CONF_CUSTOM_EVENING_KELVIN: 2400.0,
    CONF_CUSTOM_LATE_KELVIN: 2200.0,
    CONF_CUSTOM_NIGHT_EDI_BEDROOM: 3.0,
    CONF_CUSTOM_NIGHT_EDI_OTHER: 10.0,
    CONF_CUSTOM_NIGHT_KELVIN: 2200.0,
    CONF_CUSTOM_TASK_EXEMPT: True,
}
CUSTOM_PROFILE_KEYS: Final = tuple(CUSTOM_PROFILE_DEFAULTS)

# Room subentry
CONF_AREA: Final = "area"
# Zone of a room: several rooms may share one Home Assistant area, each with its own
# lamps and sensors. Not set: the area's main zone (the whole room when it is alone).
CONF_ZONE: Final = "zone"
CONF_ZONE_LIGHTS: Final = "zone_lights"
CONF_MOVE_LIGHTS: Final = "move_lights"
CONF_ZONE_MOVED: Final = "zone_moved_lights"
"""Lamps taken out of the zone because they left the area (shown in Repairs)."""
MAIN_ZONE: Final = "main"
"""Name of the main zone in the actions: no other zone can have it."""
CONF_USAGE: Final = "usage"
CONF_SURFACE: Final = "surface"
CONF_PRESENCE_SENSORS: Final = "presence_sensors"
CONF_ILLUMINANCE_SENSOR: Final = "illuminance_sensor"
CONF_ILLUMINANCE_FALLBACK: Final = "illuminance_fallback"
CONF_USE_GLOBAL_FALLBACK: Final = "use_global_fallback"
CONF_TRANSMISSION: Final = "outdoor_transmission_pct"
DEFAULT_TRANSMISSION_PCT: Final = 2.0
CONF_LINKED_ROOMS: Final = "linked_rooms"
CONF_LINKED_AMBIENT: Final = "linked_ambient_pct"
DEFAULT_LINKED_AMBIENT_PCT: Final = 20.0
"""Share of the room target lit, on ambient lamps, while a linked room is occupied and lit."""
CONF_LUX_OFFSET: Final = "lux_offset"
CONF_LUX_FACTOR: Final = "lux_factor"
CONF_OFF_DELAY: Final = "off_delay"
CONF_HIGHER_NEEDS: Final = "higher_light_needs"
CONF_EVENING_LEVEL: Final = "evening_level"
CONF_DAY_LEVEL: Final = "day_level"
CONF_MORNING_LEVEL: Final = "morning_level"
LEVEL_KEYS: Final = ("morning_level", "day_level", "evening_level")
"""Intensities in % of the default targets: household values, optional room overrides."""
DEFAULT_LEVEL_PCT: Final = 100.0
MIN_LEVEL_PCT: Final = 10.0
MAX_LEVEL_PCT: Final = 300.0
CONF_EVENING_KELVIN_SHIFT: Final = "evening_kelvin_shift"
CONF_NIGHT_WITHOUT_NIGHT_LAMP: Final = "night_without_night_lamp"
CONF_ALLOWED_FROM: Final = "allowed_from"
CONF_ALLOWED_UNTIL: Final = "allowed_until"
CONF_ALLOW_ENTITY: Final = "allow_entity"
ALLOW_ENTITY_DOMAINS: Final = ("binary_sensor", "input_boolean", "switch", "schedule")

# Outdoor rooms (usage "outdoor")
CONF_OUTDOOR_MODE: Final = "outdoor_mode"
CONF_OUTDOOR_LEVEL: Final = "outdoor_level_pct"
CONF_OUTDOOR_LATE_LEVEL: Final = "outdoor_late_level_pct"
CONF_OUTDOOR_LATE_FROM: Final = "outdoor_late_from"
CONF_OUTDOOR_KELVIN: Final = "outdoor_kelvin"
CONF_OUTDOOR_DARK_LUX: Final = "outdoor_dark_lux"
CONF_SCHEDULE_FROM: Final = "schedule_from"
CONF_SCHEDULE_UNTIL: Final = "schedule_until"
# Wake on first motion: the room waits for a new detection after its wake time.
CONF_WAKE_ON_MOTION: Final = "wake_on_motion"
CONF_WAKE_MAX_DELAY: Final = "wake_max_delay"
"""Hours after the wake time when the room wakes up anyway."""
DEFAULT_WAKE_MAX_DELAY_H: Final = 3.0
# Sensor settings by period: entity id -> value by day and by night.
CONF_PERIOD_SETTINGS: Final = "period_settings"
CONF_SETTING_ENTITY: Final = "setting_entity"
CONF_DAY_VALUE: Final = "day"
CONF_NIGHT_VALUE: Final = "night"
CONF_REMOVE: Final = "remove"

NIGHT_DIM_AMBIENT: Final = "dim_ambient"
NIGHT_OFF: Final = "off"
NIGHT_OPTIONS: Final = (NIGHT_DIM_AMBIENT, NIGHT_OFF)

ROOM_USAGES: Final = tuple(usage.value for usage in RoomUsage)
DEFAULT_USAGE: Final = RoomUsage.LIVING.value
DEFAULT_SURFACE: Final = 15.0
# 2 min after the last detection (Cédric, 2026-12-06: 5-10 min felt far too long).
DEFAULT_OFF_DELAY_MIN: Final = 2.0
PRESENCE_DEVICE_CLASSES: Final = ("motion", "occupancy", "presence")

# Lamps: settings of each light, kept in its room under CONF_LAMPS (keyed by
# entity id). Versions before 0.8 kept one "lamp" subentry per light.
CONF_LAMPS: Final = "lamps"
CONF_ENABLED: Final = "enabled"
CONF_ROOM: Final = "room"
CONF_LIGHT: Final = "light"
CONF_LAYER: Final = "layer"
CONF_LUMENS: Final = "lumens"
CONF_WATTS: Final = "watts"
CONF_LAMP_KIND: Final = "lamp_kind"
CONF_PRIMARY: Final = "primary"
CONF_MIN_LEVEL: Final = "min_level"
CONF_GAMMA: Final = "gamma"
CONF_PREFER_RED: Final = "prefer_red"
CONF_SEPARATE_COMMANDS: Final = "separate_commands"
CONF_WHITE_ONLY: Final = "white_only"
CONF_INSTANT_ON: Final = "instant_on"
"""Switch the lamp on without transition (LED strip controllers that stay dark otherwise)."""
CONF_START_LEVEL: Final = "start_level"
"""Level (%) a lamp is switched on at before going down to a lower target (empty: none)."""
# Was "onoff_threshold" (share of what the layer lacked, 30 %) before 0.13; the
# old value is ignored on purpose: it let a big on/off lamp go on for a small need.
CONF_ONOFF_THRESHOLD: Final = "onoff_min_need"
CONF_LAMP_COUNT: Final = "lamp_count"

LAYERS: Final = tuple(layer.value for layer in Layer)
DEFAULT_LAYER: Final = Layer.AMBIENT.value
LAMP_KINDS: Final = tuple(LAMP_EFFICACY_LM_PER_W)
DEFAULT_LAMP_KIND: Final = "led_bulb"
DEFAULT_MIN_LEVEL_PCT: Final = 2.0
DEFAULT_GAMMA: Final = 1.0
DEFAULT_ONOFF_THRESHOLD_PCT: Final = 100.0
"""An on/off lamp goes on when its layer still needs this share of its output."""

# Why presence may not switch a room on (Decision attribute ``not_allowed_by``).
NOT_ALLOWED_ENTITY: Final = "allow_entity"
NOT_ALLOWED_SCHEDULE: Final = "schedule"

# Commands to the lamps (household options): pacing for Zigbee networks, where a
# command to a group is a network broadcast.
CONF_ADAPT_TRANSITION: Final = "adapt_transition"
DEFAULT_ADAPT_TRANSITION_S: Final = 30.0
"""Transition of the gradual adaptation of a lit lamp (switching on keeps 1 s)."""
CONF_SPLIT_DELAY: Final = "split_delay_ms"
DEFAULT_SPLIT_DELAY_MS: Final = 0.0
"""Extra wait between brightness and colour of a split command, after half the transition."""
CONF_COMMAND_INTERVAL: Final = "command_interval_ms"
DEFAULT_COMMAND_INTERVAL_MS: Final = 300.0
"""Minimal interval between two commands, all rooms together."""
CONF_GROUP_BUDGET: Final = "group_budget"
DEFAULT_GROUP_BUDGET: Final = 4
"""Group commands per 10 s sliding window (0: no limit)."""
COMMAND_KEYS: Final = (
    CONF_ADAPT_TRANSITION,
    CONF_SPLIT_DELAY,
    CONF_COMMAND_INTERVAL,
    CONF_GROUP_BUDGET,
    "intercept",
    "detect_outside_changes",
)

# Coldest white (household value, optional room override); empty: no ceiling.
CONF_MAX_KELVIN: Final = "max_kelvin"
MIN_MAX_KELVIN: Final = 2700
MAX_MAX_KELVIN: Final = 6500

# What a change made by hand pauses: only the property changed (brightness or
# colour), or everything (as before 1.2).
CONF_MANUAL_SCOPE: Final = "manual_scope"
MANUAL_SCOPE_CHANGED: Final = "changed"
MANUAL_SCOPE_ALL: Final = "all"
MANUAL_SCOPES: Final = (MANUAL_SCOPE_CHANGED, MANUAL_SCOPE_ALL)
DEFAULT_MANUAL_SCOPE: Final = MANUAL_SCOPE_CHANGED

# Switching on through Home Assistant: the command is completed with the room's
# brightness and colour before it leaves (household option).
CONF_INTERCEPT: Final = "intercept"
DEFAULT_INTERCEPT: Final = True
# Brightness or colour changed outside Home Assistant (dimmer, vendor app) on a
# lamp already on: manual control (household option).
CONF_DETECT_OUTSIDE: Final = "detect_outside_changes"
DEFAULT_DETECT_OUTSIDE: Final = True

# Parts of a lamp a change by hand can take over.
PART_BRIGHTNESS: Final = "brightness"
PART_COLOR: Final = "color"
ALL_PARTS: Final = frozenset({PART_BRIGHTNESS, PART_COLOR})

# What the room adapts (Adaptation select).
ADAPT_BOTH: Final = "both"
ADAPT_BRIGHTNESS: Final = "brightness"
ADAPT_COLOR: Final = "color"
ADAPT_MODES: Final = (ADAPT_BOTH, ADAPT_BRIGHTNESS, ADAPT_COLOR)

# Room intensity (number entity), in % of the room's targets, changed at runtime.
MIN_INTENSITY_PCT: Final = 10.0
MAX_INTENSITY_PCT: Final = 200.0

EVENT_MANUAL_CONTROL: Final = f"{DOMAIN}_manual_control"
"""Fired when a lamp comes under manual control (entity_id, room, area_id, zone, parts)."""

EVENT_ROOM_AWAKE: Final = f"{DOMAIN}_room_awake"
"""Fired when a room with "wake on first motion" wakes up (room, area_id, zone, at, cause)."""

# Daylight compensation (closed loop, V2): the room's own sensor keeps the lamps
# making up only what daylight does not bring. Household switch (off by default,
# Cédric 2026-12-11), optional room override ("on" / "off").
CONF_DAYLIGHT: Final = "daylight_compensation"
DEFAULT_DAYLIGHT: Final = False
DAYLIGHT_ON: Final = "on"
DAYLIGHT_OFF: Final = "off"
DAYLIGHT_CHOICES: Final = (DAYLIGHT_ON, DAYLIGHT_OFF)
CONF_CLOUD_DELAY: Final = "cloud_delay"
"""Minutes daylight must stay higher before the lamps go down (household)."""

# Publication of the room values (not of the plan): each is rounded to its step and
# written again only on a visible change, to keep the history database small.
PUBLISH_STEP_LUX: Final = 1
PUBLISH_FINE_STEP_LUX: Final = 0.1
PUBLISH_FINE_BELOW_LUX: Final = 10
"""Finer step of the melanopic EDI at low levels: the night ceiling can be 1 lx."""
PUBLISH_STEP_KELVIN: Final = 10
PUBLISH_STEP_LUMENS: Final = 10
PUBLISH_MIN_CHANGE: Final = 0.02
"""Share of the last published value a change must reach (and at least one step)."""
PUBLISH_MAX_AGE: Final = timedelta(minutes=15)
"""After this delay, a smaller change is published too."""
PUBLISH_ATTRIBUTES_INTERVAL: Final = timedelta(seconds=55)
"""Minimal interval between two writes of the decision and phase sensors when only
unrecorded attributes changed: just under the one-minute update, to never skip one."""

# Status of the daylight compensation of a room (diagnostic attribute).
DAYLIGHT_STATUS_OFF: Final = "off"
DAYLIGHT_STATUS_NO_SENSOR: Final = "no_own_sensor"
DAYLIGHT_STATUS_LEARNING: Final = "learning"
DAYLIGHT_STATUS_ACTIVE: Final = "active"

# Mismatch between the light measured by the room's own sensor and the state of
# its lamps (decision sensor attribute ``anomaly``, Repairs issue).
ANOMALY_LAMP_WITHOUT_EFFECT: Final = "lamp_without_effect"
ANOMALY_LIGHT_WITHOUT_LAMP: Final = "light_without_lamp"
# Room option of the first one ("on" / "off"). Not set: checked, unless the light
# sensor is in another area than the room.
CONF_CHECK_LAMP_EFFECT: Final = "check_lamp_effect"
CHECK_ON: Final = "on"
CHECK_OFF: Final = "off"
CHECK_CHOICES: Final = (CHECK_ON, CHECK_OFF)
