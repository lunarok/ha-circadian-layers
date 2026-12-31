"""Config flow for Circadian Layers.

One global entry holds the household settings (bedtime, wake time, profile).
Rooms and lamps are config subentries of that entry: Home Assistant does not
let an integration add settings to an existing light or area, so they live here.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Iterable
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentry,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import (
    AreaSelector,
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TimeSelector,
)
from homeassistant.util import slugify

from .calibration import (
    LINEARITY_WARNING_R2,
    POINT_LEVELS,
    CalibrationError,
    Fit,
    async_restore_lamps,
    async_set_lamps,
    async_stable_reading,
    fit,
    snapshot,
)
from .const import (
    ALLOW_ENTITY_DOMAINS,
    BEDTIME_ENTITY_DOMAINS,
    CHECK_CHOICES,
    CONF_ADAPT_TRANSITION,
    CONF_ALLOW_ENTITY,
    CONF_ALLOWED_FROM,
    CONF_ALLOWED_UNTIL,
    CONF_AREA,
    CONF_BEDTIME,
    CONF_BEDTIME_ENTITY,
    CONF_CHECK_LAMP_EFFECT,
    CONF_CLOUD_ATTENUATION,
    CONF_CLOUD_DELAY,
    CONF_CLOUD_EXPONENT,
    CONF_COMMAND_INTERVAL,
    CONF_CUSTOM_EVENING_EDI,
    CONF_CUSTOM_EVENING_KELVIN,
    CONF_CUSTOM_LATE_EDI,
    CONF_CUSTOM_LATE_KELVIN,
    CONF_CUSTOM_NIGHT_EDI_BEDROOM,
    CONF_CUSTOM_NIGHT_EDI_OTHER,
    CONF_CUSTOM_NIGHT_KELVIN,
    CONF_CUSTOM_TASK_EXEMPT,
    CONF_DAY_VALUE,
    CONF_DAYLIGHT,
    CONF_DETECT_OUTSIDE,
    CONF_ENABLED,
    CONF_ENTITY,
    CONF_EVENING_KELVIN_SHIFT,
    CONF_FALLBACKS,
    CONF_GAMMA,
    CONF_GROUP_BUDGET,
    CONF_HIGHER_NEEDS,
    CONF_ILLUMINANCE_FALLBACK,
    CONF_ILLUMINANCE_SENSOR,
    CONF_INSTANT_ON,
    CONF_INTERCEPT,
    CONF_LAMP_COUNT,
    CONF_LAMP_KIND,
    CONF_LAMPS,
    CONF_LAYER,
    CONF_LIGHT,
    CONF_LINKED_AMBIENT,
    CONF_LINKED_ROOMS,
    CONF_LUMENS,
    CONF_LUX_FACTOR,
    CONF_LUX_OFFSET,
    CONF_MANUAL_SCOPE,
    CONF_MANUAL_TIMEOUT,
    CONF_MAX_KELVIN,
    CONF_MIN_LEVEL,
    CONF_MODE,
    CONF_MOVE_LIGHTS,
    CONF_NIGHT_VALUE,
    CONF_NIGHT_WITHOUT_NIGHT_LAMP,
    CONF_OFF_DELAY,
    CONF_ONOFF_THRESHOLD,
    CONF_OUTDOOR_DARK_LUX,
    CONF_OUTDOOR_KELVIN,
    CONF_OUTDOOR_LATE_FROM,
    CONF_OUTDOOR_LATE_LEVEL,
    CONF_OUTDOOR_LEVEL,
    CONF_OUTDOOR_MODE,
    CONF_PERIOD_SETTINGS,
    CONF_PREFER_RED,
    CONF_PRESENCE_SENSORS,
    CONF_PRIMARY,
    CONF_PROFILE,
    CONF_REMOVE,
    CONF_SCHEDULE_FROM,
    CONF_SCHEDULE_UNTIL,
    CONF_SEPARATE_COMMANDS,
    CONF_SETTING_ENTITY,
    CONF_SPLIT_DELAY,
    CONF_STALE_MIN,
    CONF_START_LEVEL,
    CONF_SURFACE,
    CONF_TRANSMISSION,
    CONF_USAGE,
    CONF_USE_GLOBAL_FALLBACK,
    CONF_WAKE_ENTITY,
    CONF_WAKE_MAX_DELAY,
    CONF_WAKE_ON_MOTION,
    CONF_WAKE_TIME,
    CONF_WATTS,
    CONF_WHITE_ONLY,
    CONF_ZONE,
    CONF_ZONE_LIGHTS,
    CONF_ZONE_MOVED,
    CUSTOM_PROFILE_DEFAULTS,
    DAYLIGHT_CHOICES,
    DEFAULT_ADAPT_TRANSITION_S,
    DEFAULT_BEDTIME,
    DEFAULT_COMMAND_INTERVAL_MS,
    DEFAULT_DAYLIGHT,
    DEFAULT_DETECT_OUTSIDE,
    DEFAULT_GAMMA,
    DEFAULT_GROUP_BUDGET,
    DEFAULT_INTERCEPT,
    DEFAULT_LAMP_KIND,
    DEFAULT_LAYER,
    DEFAULT_LEVEL_PCT,
    DEFAULT_LINKED_AMBIENT_PCT,
    DEFAULT_MANUAL_SCOPE,
    DEFAULT_MANUAL_TIMEOUT_MIN,
    DEFAULT_MIN_LEVEL_PCT,
    DEFAULT_OFF_DELAY_MIN,
    DEFAULT_ONOFF_THRESHOLD_PCT,
    DEFAULT_PROFILE,
    DEFAULT_SPLIT_DELAY_MS,
    DEFAULT_STALE_MIN,
    DEFAULT_SURFACE,
    DEFAULT_USAGE,
    DEFAULT_WAKE_MAX_DELAY_H,
    DEFAULT_WAKE_TIME,
    DOMAIN,
    LAMP_KINDS,
    LAYERS,
    LEVEL_KEYS,
    MAIN_ZONE,
    MANUAL_SCOPES,
    MAX_LEVEL_PCT,
    MAX_MAX_KELVIN,
    MIN_LEVEL_PCT,
    MIN_MAX_KELVIN,
    NIGHT_DIM_AMBIENT,
    NIGHT_OPTIONS,
    PRESENCE_DEVICE_CLASSES,
    PROFILE_CUSTOM,
    PROFILES,
    ROOM_USAGES,
    SUBENTRY_ROOM,
)
from .engine import outdoor
from .engine.curves import MIN_SHIFTED_CCT
from .engine.daylight import DEFAULT_CLOUD_DELAY_MIN
from .engine.defaults import UNCAPPED_EDI, RoomUsage
from .engine.illuminance import (
    DEFAULT_CLOUD_ATTENUATION,
    DEFAULT_CLOUD_EXPONENT,
    DEFAULT_IRRADIANCE_FACTOR,
    DEFAULT_TRANSMISSION,
    Conversion,
    ConversionMode,
)
from .engine.photometry import watts_to_lumens
from .lamps import (
    GROUP_MEMBER_ATTRIBUTES,
    area_lights,
    area_rooms,
    attach_area_lights,
    attached_elsewhere,
    detect_group,
    guess_values,
    has_separate_colour_light,
    lamp_owners,
    main_room,
    plan_zone_lamps,
    room_lamps,
    room_zone,
    store_lamps,
)
from .lamps import enabled as lamp_enabled
from .period_settings import SETTING_DOMAINS

TITLE = "Circadian Layers"
CONF_METER_LUX = "meter_lux"
CONF_OTHER_LIGHT = "other_light"
RELEASE_DELAY = 5.0
"""Seconds the room stays out of the controller after a calibration."""


def _select(options: tuple[str, ...], translation_key: str) -> SelectSelector:
    return SelectSelector(
        SelectSelectorConfig(
            options=list(options),
            translation_key=translation_key,
            mode=SelectSelectorMode.DROPDOWN,
        )
    )


def _number(
    *, min: float, max: float, step: float | str, unit: str | None = None
) -> NumberSelector:
    config = NumberSelectorConfig(min=min, max=max, step=step, mode=NumberSelectorMode.BOX)
    if unit:
        config["unit_of_measurement"] = unit
    return NumberSelector(config)


def _level() -> NumberSelector:
    return _number(min=MIN_LEVEL_PCT, max=MAX_LEVEL_PCT, step=5, unit="%")


def _max_kelvin() -> NumberSelector:
    return _number(min=MIN_MAX_KELVIN, max=MAX_MAX_KELVIN, step=100, unit="K")


def _off_delay() -> NumberSelector:
    return _number(min=0.5, max=120, step=0.5, unit="min")


def _time_entity() -> EntitySelector:
    return EntitySelector(EntitySelectorConfig(domain=list(BEDTIME_ENTITY_DOMAINS)))


def _settings_schema(values: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_BEDTIME, default=values.get(CONF_BEDTIME, DEFAULT_BEDTIME)
            ): TimeSelector(),
            vol.Optional(
                CONF_BEDTIME_ENTITY, description=_suggested(values, CONF_BEDTIME_ENTITY)
            ): _time_entity(),
            vol.Required(
                CONF_WAKE_TIME, default=values.get(CONF_WAKE_TIME, DEFAULT_WAKE_TIME)
            ): TimeSelector(),
            vol.Optional(CONF_WAKE_ENTITY, description=_suggested(values, CONF_WAKE_ENTITY)): (
                _time_entity()
            ),
            vol.Required(CONF_PROFILE, default=values.get(CONF_PROFILE, DEFAULT_PROFILE)): _select(
                PROFILES, "profile"
            ),
            vol.Required(
                CONF_MANUAL_TIMEOUT,
                default=values.get(CONF_MANUAL_TIMEOUT, DEFAULT_MANUAL_TIMEOUT_MIN),
            ): _number(min=0, max=720, step=5, unit="min"),
            vol.Required(
                CONF_MANUAL_SCOPE, default=values.get(CONF_MANUAL_SCOPE, DEFAULT_MANUAL_SCOPE)
            ): _select(MANUAL_SCOPES, "manual_scope"),
            **{
                vol.Required(key, default=values.get(key, DEFAULT_LEVEL_PCT)): _level()
                for key in LEVEL_KEYS
            },
            vol.Required(
                CONF_OFF_DELAY, default=values.get(CONF_OFF_DELAY, DEFAULT_OFF_DELAY_MIN)
            ): _off_delay(),
            vol.Required(
                CONF_EVENING_KELVIN_SHIFT, default=values.get(CONF_EVENING_KELVIN_SHIFT, 0)
            ): _number(min=-600, max=600, step=50, unit="K"),
            # Empty: no ceiling on the coldest white.
            vol.Optional(
                CONF_MAX_KELVIN, description=_suggested(values, CONF_MAX_KELVIN)
            ): _max_kelvin(),
        }
    )


def _custom_profile_schema(values: dict[str, Any]) -> vol.Schema:
    def default(key: str) -> Any:
        return values.get(key, CUSTOM_PROFILE_DEFAULTS[key])

    edi = _number(min=0, max=UNCAPPED_EDI, step=0.5, unit="lx")
    kelvin = _number(min=MIN_SHIFTED_CCT, max=6500, step=50, unit="K")
    return vol.Schema(
        {
            vol.Required(CONF_CUSTOM_EVENING_EDI, default=default(CONF_CUSTOM_EVENING_EDI)): edi,
            vol.Required(CONF_CUSTOM_LATE_EDI, default=default(CONF_CUSTOM_LATE_EDI)): edi,
            vol.Required(
                CONF_CUSTOM_EVENING_KELVIN, default=default(CONF_CUSTOM_EVENING_KELVIN)
            ): kelvin,
            vol.Required(CONF_CUSTOM_LATE_KELVIN, default=default(CONF_CUSTOM_LATE_KELVIN)): kelvin,
            vol.Required(
                CONF_CUSTOM_NIGHT_EDI_BEDROOM, default=default(CONF_CUSTOM_NIGHT_EDI_BEDROOM)
            ): edi,
            vol.Required(
                CONF_CUSTOM_NIGHT_EDI_OTHER, default=default(CONF_CUSTOM_NIGHT_EDI_OTHER)
            ): edi,
            vol.Required(
                CONF_CUSTOM_NIGHT_KELVIN, default=default(CONF_CUSTOM_NIGHT_KELVIN)
            ): kelvin,
            vol.Required(
                CONF_CUSTOM_TASK_EXEMPT, default=default(CONF_CUSTOM_TASK_EXEMPT)
            ): BooleanSelector(),
        }
    )


def _daylight_schema(values: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_DAYLIGHT, default=values.get(CONF_DAYLIGHT, DEFAULT_DAYLIGHT)
            ): BooleanSelector(),
            vol.Required(
                CONF_CLOUD_DELAY, default=values.get(CONF_CLOUD_DELAY, DEFAULT_CLOUD_DELAY_MIN)
            ): _number(min=0, max=60, step=0.5, unit="min"),
        }
    )


def _commands_schema(values: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_ADAPT_TRANSITION,
                default=values.get(CONF_ADAPT_TRANSITION, DEFAULT_ADAPT_TRANSITION_S),
            ): _number(min=0, max=120, step=1, unit="s"),
            vol.Required(
                CONF_SPLIT_DELAY, default=values.get(CONF_SPLIT_DELAY, DEFAULT_SPLIT_DELAY_MS)
            ): _number(min=0, max=10000, step=50, unit="ms"),
            vol.Required(
                CONF_COMMAND_INTERVAL,
                default=values.get(CONF_COMMAND_INTERVAL, DEFAULT_COMMAND_INTERVAL_MS),
            ): _number(min=0, max=5000, step=50, unit="ms"),
            vol.Required(
                CONF_GROUP_BUDGET, default=values.get(CONF_GROUP_BUDGET, DEFAULT_GROUP_BUDGET)
            ): _number(min=0, max=50, step=1),
            vol.Required(
                CONF_INTERCEPT, default=values.get(CONF_INTERCEPT, DEFAULT_INTERCEPT)
            ): BooleanSelector(),
            vol.Required(
                CONF_DETECT_OUTSIDE, default=values.get(CONF_DETECT_OUTSIDE, DEFAULT_DETECT_OUTSIDE)
            ): BooleanSelector(),
        }
    )


class CircadianLayersConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create the single global entry."""

    VERSION = 1
    MINOR_VERSION = 3
    """1.2: lamps moved from their own subentries into their room.
    1.3: room intensities and switch-off delay became optional overrides."""

    _settings: dict[str, Any]

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the household settings."""
        if user_input is not None:
            if user_input.get(CONF_PROFILE) == PROFILE_CUSTOM:
                self._settings = user_input
                return await self.async_step_custom_profile()
            return self.async_create_entry(title=TITLE, data={}, options=user_input)
        return self.async_show_form(step_id="user", data_schema=_settings_schema({}))

    async def async_step_custom_profile(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the values of the custom profile."""
        if user_input is not None:
            return self.async_create_entry(
                title=TITLE, data={}, options={**self._settings, **user_input}
            )
        return self.async_show_form(
            step_id="custom_profile", data_schema=_custom_profile_schema({})
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return CircadianLayersOptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Rooms are subentries; their lamps are settings of the room."""
        return {SUBENTRY_ROOM: RoomSubentryFlow}


SETTINGS_KEYS = (
    CONF_BEDTIME,
    CONF_BEDTIME_ENTITY,
    CONF_WAKE_TIME,
    CONF_WAKE_ENTITY,
    CONF_PROFILE,
    CONF_MANUAL_TIMEOUT,
    CONF_MANUAL_SCOPE,
    *LEVEL_KEYS,
    CONF_OFF_DELAY,
    CONF_EVENING_KELVIN_SHIFT,
    CONF_MAX_KELVIN,
)
CONVERSION_MODES = tuple(mode.value for mode in ConversionMode)
CONF_LUX_AT_0 = "lux_at_0"
CONF_LUX_AT_100 = "lux_at_100"


def guess_conversion(hass: HomeAssistant, entity_id: str) -> str:
    """Suggest how to read a sensor from its domain, unit and name."""
    if entity_id.startswith("sun."):
        return ConversionMode.SUN_ONLY.value
    state = hass.states.get(entity_id)
    unit = state.attributes.get("unit_of_measurement") if state else None
    if unit == "W/m²":
        return ConversionMode.IRRADIANCE.value
    if unit == "%":
        if "cloud" in entity_id or "nuage" in entity_id:
            return ConversionMode.CLOUD_COVER.value
        return ConversionMode.PERCENT.value
    return ConversionMode.LUX.value


def _fallbacks_schema(values: dict[str, Any]) -> vol.Schema:
    entities = [item[CONF_ENTITY] for item in values.get(CONF_FALLBACKS, ())]
    return vol.Schema(
        {
            vol.Optional(CONF_FALLBACKS, default=entities): EntitySelector(
                EntitySelectorConfig(domain=["sensor", "sun"], multiple=True, reorder=True)
            ),
            vol.Required(
                CONF_STALE_MIN, default=values.get(CONF_STALE_MIN, DEFAULT_STALE_MIN)
            ): _number(min=0, max=1440, step=5, unit="min"),
        }
    )


def _conversion_schema(values: dict[str, Any]) -> vol.Schema:
    mode = values.get(CONF_MODE, ConversionMode.LUX.value)
    factor = values.get(CONF_LUX_FACTOR)
    if factor is None:
        factor = DEFAULT_IRRADIANCE_FACTOR if mode == ConversionMode.IRRADIANCE else 1.0
    return vol.Schema(
        {
            vol.Required(CONF_MODE, default=mode): _select(CONVERSION_MODES, "conversion_mode"),
            vol.Required(CONF_LUX_FACTOR, default=factor): _number(
                min=0.001, max=100000, step="any"
            ),
            vol.Required(CONF_LUX_OFFSET, default=values.get(CONF_LUX_OFFSET, 0.0)): _number(
                min=-100000, max=100000, step=0.1
            ),
            vol.Required(CONF_LUX_AT_0, default=values.get(CONF_LUX_AT_0, 0.0)): _number(
                min=0, max=200000, step=1, unit="lx"
            ),
            vol.Required(CONF_LUX_AT_100, default=values.get(CONF_LUX_AT_100, 1000.0)): _number(
                min=0, max=200000, step=1, unit="lx"
            ),
            vol.Required(
                CONF_CLOUD_ATTENUATION,
                default=values.get(CONF_CLOUD_ATTENUATION, DEFAULT_CLOUD_ATTENUATION),
            ): _number(min=0, max=1, step=0.01),
            vol.Required(
                CONF_CLOUD_EXPONENT,
                default=values.get(CONF_CLOUD_EXPONENT, DEFAULT_CLOUD_EXPONENT),
            ): _number(min=0.5, max=10, step=0.1),
        }
    )


def _conversion_item(entity: str, user_input: dict[str, Any]) -> dict[str, Any]:
    """Store a sensor's conversion; a 0-100 % level becomes an offset and a factor."""
    item = {CONF_ENTITY: entity, **user_input}
    if item[CONF_MODE] == ConversionMode.PERCENT:
        linear = Conversion.from_percent(float(item[CONF_LUX_AT_0]), float(item[CONF_LUX_AT_100]))
        item[CONF_LUX_OFFSET] = round(linear.offset, 4)
        item[CONF_LUX_FACTOR] = round(linear.factor, 6)
    return item


class CircadianLayersOptionsFlow(OptionsFlow):
    """Change the household settings or the light sensor fallback chain."""

    _chain: list[str]
    _items: list[dict[str, Any]]
    _stale: float

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose what to change."""
        return self.async_show_menu(
            step_id="init", menu_options=["settings", "daylight", "fallbacks", "commands"]
        )

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the same form as the initial setup."""
        options = dict(self.config_entry.options)
        if user_input is not None:
            kept = {k: v for k, v in options.items() if k not in SETTINGS_KEYS}
            self._settings = {**kept, **user_input}
            if user_input.get(CONF_PROFILE) == PROFILE_CUSTOM:
                return await self.async_step_custom_profile()
            return self.async_create_entry(data=self._settings)
        return self.async_show_form(step_id="settings", data_schema=_settings_schema(options))

    _settings: dict[str, Any]

    async def async_step_custom_profile(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the values of the custom profile."""
        if user_input is not None:
            return self.async_create_entry(data={**self._settings, **user_input})
        return self.async_show_form(
            step_id="custom_profile",
            data_schema=_custom_profile_schema(dict(self.config_entry.options)),
        )

    async def async_step_daylight(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Daylight compensation with each room's own light sensor (closed loop)."""
        options = dict(self.config_entry.options)
        if user_input is not None:
            return self.async_create_entry(data={**options, **user_input})
        return self.async_show_form(step_id="daylight", data_schema=_daylight_schema(options))

    async def async_step_commands(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pace the commands sent to the lamps (Zigbee networks and groups)."""
        options = dict(self.config_entry.options)
        if user_input is not None:
            return self.async_create_entry(data={**options, **user_input})
        return self.async_show_form(step_id="commands", data_schema=_commands_schema(options))

    async def async_step_fallbacks(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick the household's fallback light sensors, in order."""
        options = dict(self.config_entry.options)
        if user_input is not None:
            self._chain = list(user_input.get(CONF_FALLBACKS) or [])
            self._stale = float(user_input[CONF_STALE_MIN])
            self._items = []
            return await self.async_step_fallback_sensor()
        return self.async_show_form(step_id="fallbacks", data_schema=_fallbacks_schema(options))

    async def async_step_fallback_sensor(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Say how to read each sensor of the chain, one after the other."""
        if user_input is not None:
            self._items.append(_conversion_item(self._chain[len(self._items)], user_input))
        if len(self._items) == len(self._chain):
            options = dict(self.config_entry.options)
            return self.async_create_entry(
                data={**options, CONF_FALLBACKS: self._items, CONF_STALE_MIN: self._stale}
            )
        entity = self._chain[len(self._items)]
        known = {
            item[CONF_ENTITY]: item for item in self.config_entry.options.get(CONF_FALLBACKS, ())
        }
        values = dict(known.get(entity) or {CONF_MODE: guess_conversion(self.hass, entity)})
        return self.async_show_form(
            step_id="fallback_sensor",
            data_schema=_conversion_schema(values),
            description_placeholders={
                "sensor": _state_name(self.hass, entity),
                "number": str(len(self._items) + 1),
                "total": str(len(self._chain)),
            },
        )


# --- Rooms ----------------------------------------------------------------------


def area_entities(hass: HomeAssistant, area_id: str) -> list[er.RegistryEntry]:
    """Return entities in an area, directly or through their device."""
    entities = er.async_get(hass)
    devices = dr.async_get(hass)
    result = []
    for entry in entities.entities.values():
        if entry.disabled_by is not None:
            continue
        if entry.area_id == area_id:
            result.append(entry)
        elif entry.area_id is None and entry.device_id:
            device = devices.async_get(entry.device_id)
            if device is not None and device.area_id == area_id:
                result.append(entry)
    return result


def entity_device_class(hass: HomeAssistant, entry: er.RegistryEntry) -> str | None:
    """Return the device class of an entity, from the registry or its state."""
    if entry.device_class or entry.original_device_class:
        return entry.device_class or entry.original_device_class
    state = hass.states.get(entry.entity_id)
    return state.attributes.get("device_class") if state else None


def _suggested(values: dict[str, Any], key: str) -> dict[str, Any] | None:
    value = values.get(key)
    return {"suggested_value": value} if value else None


def _suggested_number(values: dict[str, Any], key: str) -> dict[str, Any] | None:
    """Suggest a stored number, 0 included."""
    value = values.get(key)
    return None if value is None or value == "" else {"suggested_value": value}


def _other_rooms(entry: ConfigEntry, room_id: str | None) -> list[SelectOptionDict]:
    return [
        SelectOptionDict(value=subentry_id, label=subentry.title)
        for subentry_id, subentry in sorted(entry.subentries.items(), key=lambda i: i[1].title)
        if subentry.subentry_type == SUBENTRY_ROOM and subentry_id != room_id
    ]


def _room_schema(
    hass: HomeAssistant, values: dict[str, Any], rooms: list[SelectOptionDict] | None = None
) -> vol.Schema:
    illuminance = values.get(CONF_ILLUMINANCE_SENSOR)
    linked: dict[Any, Any] = {}
    if rooms:
        known = {option["value"] for option in rooms}
        linked = {
            vol.Optional(
                CONF_LINKED_ROOMS,
                default=[r for r in values.get(CONF_LINKED_ROOMS, ()) if r in known],
            ): SelectSelector(
                SelectSelectorConfig(options=rooms, multiple=True, mode=SelectSelectorMode.DROPDOWN)
            ),
            vol.Required(
                CONF_LINKED_AMBIENT,
                default=values.get(CONF_LINKED_AMBIENT, DEFAULT_LINKED_AMBIENT_PCT),
            ): _number(min=0, max=100, step=1, unit="%"),
        }
    return vol.Schema(
        {
            vol.Required(CONF_USAGE, default=values.get(CONF_USAGE, DEFAULT_USAGE)): _select(
                ROOM_USAGES, "room_usage"
            ),
            vol.Required(CONF_SURFACE, default=values.get(CONF_SURFACE, DEFAULT_SURFACE)): _number(
                min=1, max=500, step=0.5, unit="m²"
            ),
            vol.Optional(
                CONF_PRESENCE_SENSORS, default=values.get(CONF_PRESENCE_SENSORS, [])
            ): EntitySelector(
                EntitySelectorConfig(
                    domain="binary_sensor",
                    device_class=list(PRESENCE_DEVICE_CLASSES),
                    multiple=True,
                )
            ),
            # Empty: the household's delay.
            vol.Optional(
                CONF_OFF_DELAY, description=_suggested(values, CONF_OFF_DELAY)
            ): _off_delay(),
            vol.Optional(
                CONF_ILLUMINANCE_SENSOR,
                description={"suggested_value": illuminance} if illuminance else None,
            ): EntitySelector(EntitySelectorConfig(domain="sensor")),
            vol.Optional(
                CONF_ILLUMINANCE_FALLBACK, description=_suggested(values, CONF_ILLUMINANCE_FALLBACK)
            ): EntitySelector(EntitySelectorConfig(domain="sensor")),
            vol.Required(
                CONF_USE_GLOBAL_FALLBACK, default=values.get(CONF_USE_GLOBAL_FALLBACK, True)
            ): BooleanSelector(),
            # Empty: the household's delay; 0: the room's sensor is never taken as frozen.
            vol.Optional(
                CONF_STALE_MIN, description=_suggested_number(values, CONF_STALE_MIN)
            ): _number(min=0, max=1440, step=5, unit="min"),
            vol.Required(
                CONF_TRANSMISSION,
                default=values.get(CONF_TRANSMISSION, DEFAULT_TRANSMISSION * 100),
            ): _number(min=0.1, max=100, step=0.1, unit="%"),
            vol.Required(
                CONF_HIGHER_NEEDS, default=values.get(CONF_HIGHER_NEEDS, False)
            ): BooleanSelector(),
            # Empty: the household's intensities.
            **{
                vol.Optional(key, description=_suggested(values, key)): _level()
                for key in LEVEL_KEYS
            },
            vol.Optional(
                CONF_MAX_KELVIN, description=_suggested(values, CONF_MAX_KELVIN)
            ): _max_kelvin(),
            vol.Optional(
                CONF_BEDTIME, description=_suggested(values, CONF_BEDTIME)
            ): TimeSelector(),
            vol.Optional(
                CONF_BEDTIME_ENTITY, description=_suggested(values, CONF_BEDTIME_ENTITY)
            ): _time_entity(),
            vol.Optional(
                CONF_WAKE_TIME, description=_suggested(values, CONF_WAKE_TIME)
            ): TimeSelector(),
            vol.Optional(
                CONF_WAKE_ENTITY, description=_suggested(values, CONF_WAKE_ENTITY)
            ): _time_entity(),
            vol.Required(
                CONF_WAKE_ON_MOTION, default=values.get(CONF_WAKE_ON_MOTION, False)
            ): BooleanSelector(),
            vol.Required(
                CONF_WAKE_MAX_DELAY,
                default=values.get(CONF_WAKE_MAX_DELAY, DEFAULT_WAKE_MAX_DELAY_H),
            ): _number(min=0.5, max=12, step=0.5, unit="h"),
            # Empty: the household's daylight compensation.
            vol.Optional(CONF_DAYLIGHT, description=_suggested(values, CONF_DAYLIGHT)): _select(
                DAYLIGHT_CHOICES, "daylight_compensation"
            ),
            # Empty: checked, unless the light sensor is in another area.
            vol.Optional(
                CONF_CHECK_LAMP_EFFECT, description=_suggested(values, CONF_CHECK_LAMP_EFFECT)
            ): _select(CHECK_CHOICES, "check_lamp_effect"),
            # Empty: the household's profile.
            vol.Optional(CONF_PROFILE, description=_suggested(values, CONF_PROFILE)): _select(
                PROFILES, "profile"
            ),
            vol.Required(
                CONF_NIGHT_WITHOUT_NIGHT_LAMP,
                default=values.get(CONF_NIGHT_WITHOUT_NIGHT_LAMP, NIGHT_DIM_AMBIENT),
            ): _select(NIGHT_OPTIONS, "night_without_night_lamp"),
            vol.Optional(
                CONF_ALLOWED_FROM, description=_suggested(values, CONF_ALLOWED_FROM)
            ): TimeSelector(),
            vol.Optional(
                CONF_ALLOWED_UNTIL, description=_suggested(values, CONF_ALLOWED_UNTIL)
            ): TimeSelector(),
            vol.Optional(
                CONF_ALLOW_ENTITY, description=_suggested(values, CONF_ALLOW_ENTITY)
            ): EntitySelector(EntitySelectorConfig(domain=list(ALLOW_ENTITY_DOMAINS))),
            **linked,
        }
    )


OUTDOOR_KEYS = (
    CONF_OUTDOOR_MODE,
    CONF_OUTDOOR_LEVEL,
    CONF_OUTDOOR_LATE_LEVEL,
    CONF_OUTDOOR_LATE_FROM,
    CONF_OUTDOOR_KELVIN,
    CONF_OUTDOOR_DARK_LUX,
    CONF_SCHEDULE_FROM,
    CONF_SCHEDULE_UNTIL,
)


def _outdoor_schema(values: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_OUTDOOR_MODE,
                default=values.get(CONF_OUTDOOR_MODE, outdoor.OutdoorMode.PRESENCE.value),
            ): _select(tuple(mode.value for mode in outdoor.OutdoorMode), "outdoor_mode"),
            vol.Required(
                CONF_OUTDOOR_LEVEL,
                default=values.get(CONF_OUTDOOR_LEVEL, outdoor.DEFAULT_LEVEL * 100),
            ): _number(min=1, max=100, step=1, unit="%"),
            vol.Required(
                CONF_OUTDOOR_LATE_LEVEL,
                default=values.get(CONF_OUTDOOR_LATE_LEVEL, outdoor.DEFAULT_REDUCED_LEVEL * 100),
            ): _number(min=1, max=100, step=1, unit="%"),
            vol.Optional(
                CONF_OUTDOOR_LATE_FROM, description=_suggested(values, CONF_OUTDOOR_LATE_FROM)
            ): TimeSelector(),
            vol.Required(
                CONF_OUTDOOR_KELVIN,
                default=values.get(CONF_OUTDOOR_KELVIN, outdoor.DEFAULT_KELVIN),
            ): _number(min=outdoor.MIN_KELVIN, max=outdoor.MAX_KELVIN, step=50, unit="K"),
            vol.Required(
                CONF_OUTDOOR_DARK_LUX,
                default=values.get(CONF_OUTDOOR_DARK_LUX, outdoor.DEFAULT_DARK_LUX),
            ): _number(min=1, max=1000, step=1, unit="lx"),
            vol.Optional(
                CONF_SCHEDULE_FROM, description=_suggested(values, CONF_SCHEDULE_FROM)
            ): TimeSelector(),
            vol.Optional(
                CONF_SCHEDULE_UNTIL, description=_suggested(values, CONF_SCHEDULE_UNTIL)
            ): TimeSelector(),
        }
    )


def _is_outdoor(values: dict[str, Any]) -> bool:
    return values.get(CONF_USAGE) == RoomUsage.OUTDOOR.value


def _room_defaults(
    hass: HomeAssistant, area_id: str, zones: Iterable[ConfigSubentry] = ()
) -> dict[str, Any]:
    """Pre-fill presence and illuminance sensors found in the area.

    Those the other ``zones`` of the area use come last (light level) or are left
    to them (presence).
    """
    used = {sensor for zone in zones for sensor in zone.data.get(CONF_PRESENCE_SENSORS) or ()}
    used_lux = {zone.data.get(CONF_ILLUMINANCE_SENSOR) for zone in zones}
    presence: list[str] = []
    illuminance: list[str] = []
    for entry in area_entities(hass, area_id):
        if entry.platform == DOMAIN:
            continue  # what another zone computes is no detector
        device_class = entity_device_class(hass, entry)
        if entry.domain == "binary_sensor" and device_class in PRESENCE_DEVICE_CLASSES:
            if entry.entity_id not in used:
                presence.append(entry.entity_id)
        elif entry.domain == "sensor" and device_class == "illuminance":
            illuminance.append(entry.entity_id)
    defaults: dict[str, Any] = {CONF_PRESENCE_SENSORS: sorted(presence)}
    if illuminance:
        free = [sensor for sensor in illuminance if sensor not in used_lux]
        defaults[CONF_ILLUMINANCE_SENSOR] = (free or illuminance)[0]
    return defaults


ZONE_SEPARATOR = " · "


class RoomSubentryFlow(ConfigSubentryFlow):
    """Add or change a room: a Home Assistant area, or a zone of it."""

    _area_id: str
    _zone: str | None = None
    _zone_lights: list[str]

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Pick the area, and name the zone if only a part of it is wanted.

        In an area that already has its main zone, the next step asks for the zone.
        """
        errors: dict[str, str] = {}
        if user_input is not None:
            self._area_id = user_input[CONF_AREA]
            self._zone = room_zone(user_input)
            if self._zone and self._zone_name_taken(self._zone):
                errors[CONF_ZONE] = "zone_name_taken"
            elif self._zone or main_room(self._get_entry(), self._area_id):
                return await self.async_step_zone_lights()
            else:
                return await self.async_step_room()
        values = user_input or {}
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_AREA, description=_suggested(values, CONF_AREA)
                    ): AreaSelector(),
                    vol.Optional(
                        CONF_ZONE, description=_suggested(values, CONF_ZONE)
                    ): TextSelector(),
                }
            ),
            errors=errors,
        )

    # --- zones of an area ----------------------------------------------------

    def _room_id(self) -> str | None:
        """Return the room being changed (None: a new one)."""
        if self.source != SOURCE_RECONFIGURE:
            return None
        return self._get_reconfigure_subentry().subentry_id

    def _area_name(self) -> str:
        area = ar.async_get(self.hass).async_get_area(self._area_id)
        return area.name if area else self._area_id

    def _title(self) -> str:
        name = self._area_name()
        return f"{name}{ZONE_SEPARATOR}{self._zone}" if self._zone else name

    def _zone_name_taken(self, name: str) -> bool:
        taken = {MAIN_ZONE} | {
            (room_zone(subentry.data) or MAIN_ZONE).casefold()
            for subentry_id, subentry in area_rooms(self._get_entry(), self._area_id).items()
            if subentry_id != self._room_id()
        }
        return name.casefold() in taken

    def _zone_unique_id(self) -> str:
        """Return ``<area>`` for the main zone, else ``<area>:<slug of the zone>``.

        A renamed zone keeps the id of its first name, which may then be in the way.
        """
        if not self._zone:
            return self._area_id
        used = {subentry.unique_id for subentry in self._get_entry().subentries.values()}
        base = candidate = f"{self._area_id}:{slugify(self._zone)}"
        number = 2
        while candidate in used:
            candidate = f"{base}_{number}"
            number += 1
        return candidate

    def _owner_label(self, owner: ConfigSubentry) -> str:
        return room_zone(owner.data) or owner.title

    def _zone_options(self, own: Iterable[str]) -> list[SelectOptionDict]:
        """Return the lights of the area, with the zone (or room) that has each of them."""
        owners = lamp_owners(self._get_entry())
        options = []
        for light in sorted({*area_lights(self.hass, self._area_id), *own}):
            label = _state_name(self.hass, light)
            owner = owners.get(light)
            if owner is not None and self._is_other_zone(owner):
                label = f"{label} ({self._owner_label(owner)})"
            options.append(SelectOptionDict(value=light, label=label))
        return options

    def _is_other_zone(self, owner: ConfigSubentry) -> bool:
        """Return True for a room other than this zone and the main zone it takes from."""
        main = main_room(self._get_entry(), self._area_id)
        return owner.subentry_id not in (self._room_id(), main.subentry_id if main else None)

    def _zone_group_conflict(self, chosen: list[str]) -> str | None:
        """Return the light that overlaps, as group or member, with one new to the zone."""
        entry, room_id = self._get_entry(), self._room_id()
        own = room_lamps(entry.subentries[room_id].data) if room_id else {}
        planned = plan_zone_lamps(self.hass, entry, self._area_id, room_id, chosen)
        after = {
            subentry_id: room_lamps(subentry.data)
            for subentry_id, subentry in entry.subentries.items()
            if subentry.subentry_type == SUBENTRY_ROOM
        } | planned
        driven = {
            light
            for lamps in after.values()
            for light, values in lamps.items()
            if lamp_enabled(values)
        }
        for light in chosen:
            if light not in own and (other := group_conflict(self.hass, light, driven - {light})):
                return other
        return None

    async def async_step_zone_lights(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Name the zone and pick its lamps."""
        reconfiguring = self.source == SOURCE_RECONFIGURE
        own: list[str] = []
        if reconfiguring:
            subentry = self._get_reconfigure_subentry()
            self._area_id = subentry.data[CONF_AREA]
            self._zone = room_zone(subentry.data)
            own = sorted(room_lamps(subentry.data))
        errors: dict[str, str] = {}
        placeholders = {"area": self._area_name(), "zone": "", "other": ""}
        ask_move = False
        if user_input is not None:
            name = room_zone(user_input)
            chosen = user_input.get(CONF_ZONE_LIGHTS) or []
            owners = lamp_owners(self._get_entry())
            others = {
                self._owner_label(owners[light])
                for light in chosen
                if light in owners and self._is_other_zone(owners[light])
            }
            ask_move = bool(others)
            if not name or self._zone_name_taken(name):
                errors[CONF_ZONE] = "zone_name_taken" if name else "zone_no_name"
            elif not chosen:
                errors[CONF_ZONE_LIGHTS] = "zone_no_lights"
            elif others and not user_input.get(CONF_MOVE_LIGHTS):
                errors["base"] = "light_in_other_zone"
                placeholders["zone"] = ", ".join(sorted(others))
            elif conflict := self._zone_group_conflict(chosen):
                errors["base"] = "group_conflict"
                placeholders["other"] = _state_name(self.hass, conflict)
            else:
                self._zone, self._zone_lights = name, chosen
                return self._save_zone() if reconfiguring else await self.async_step_room()
        values = user_input or {CONF_ZONE: self._zone, CONF_ZONE_LIGHTS: own}
        fields: dict[Any, Any] = {
            vol.Optional(CONF_ZONE, description=_suggested(values, CONF_ZONE)): TextSelector(),
            vol.Optional(
                CONF_ZONE_LIGHTS, default=values.get(CONF_ZONE_LIGHTS) or []
            ): SelectSelector(
                SelectSelectorConfig(
                    options=self._zone_options(own), multiple=True, mode=SelectSelectorMode.LIST
                )
            ),
        }
        if ask_move:
            fields[vol.Required(CONF_MOVE_LIGHTS, default=values.get(CONF_MOVE_LIGHTS, False))] = (
                BooleanSelector()
            )
        return self.async_show_form(
            step_id="zone_lights",
            data_schema=vol.Schema(fields),
            errors=errors,
            description_placeholders=placeholders,
        )

    def _take_zone_lamps(self) -> dict[str, dict[str, Any]]:
        """Take the zone's lamps from the rooms that have them; return them."""
        entry, room_id = self._get_entry(), self._room_id()
        planned = plan_zone_lamps(self.hass, entry, self._area_id, room_id, self._zone_lights)
        lamps = planned.pop(room_id)
        store_lamps(self.hass, entry, {str(room): values for room, values in planned.items()})
        return lamps

    def _save_zone(self) -> SubentryFlowResult:
        subentry = self._get_reconfigure_subentry()
        data = {**subentry.data, CONF_ZONE: self._zone, CONF_LAMPS: self._take_zone_lamps()}
        data.pop(CONF_ZONE_MOVED, None)  # seen, now that the list is confirmed
        return self.async_update_and_abort(
            self._get_entry(), subentry, data=data, title=self._title()
        )

    async def async_step_room(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Describe the room."""
        if user_input is not None:
            self._room_input = user_input
            if _is_outdoor(user_input):
                return await self.async_step_outdoor()
            return self._create_room()
        return self.async_show_form(
            step_id="room",
            data_schema=_room_schema(
                self.hass,
                _room_defaults(
                    self.hass,
                    self._area_id,
                    area_rooms(self._get_entry(), self._area_id).values(),
                ),
                _other_rooms(self._get_entry(), None),
            ),
            description_placeholders={"area": self._title()},
        )

    _room_input: dict[str, Any]

    def _create_room(self, extra: dict[str, Any] | None = None) -> SubentryFlowResult:
        data = {CONF_AREA: self._area_id, **self._room_input, **(extra or {})}
        if self._zone:
            data[CONF_ZONE] = self._zone
            data[CONF_LAMPS] = self._take_zone_lamps()
        elif main_room(self._get_entry(), self._area_id):
            return self.async_abort(reason="already_configured")  # added meanwhile
        else:
            data[CONF_LAMPS] = attach_area_lights(
                self.hass, self._area_id, {}, attached_elsewhere(self._get_entry(), None)
            )
        return self.async_create_entry(
            title=self._title(), data=data, unique_id=self._zone_unique_id()
        )

    async def async_step_outdoor(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Ask for the outdoor settings: trigger, level, colour, darkness."""
        reconfiguring = self.source == "reconfigure"
        if user_input is not None:
            if reconfiguring:
                return self._save_settings(user_input)
            return self._create_room(user_input)
        values = dict(self._get_reconfigure_subentry().data) if reconfiguring else {}
        return self.async_show_form(step_id="outdoor", data_schema=_outdoor_schema(values))

    def _save_settings(self, extra: dict[str, Any] | None = None) -> SubentryFlowResult:
        subentry = self._get_reconfigure_subentry()
        user_input = self._room_input
        data = {
            CONF_AREA: subentry.data[CONF_AREA],
            **user_input,
            **(extra or {}),
            CONF_LAMPS: room_lamps(subentry.data),
        }
        # Edited in their own menu, not in this form.
        for key in (CONF_PERIOD_SETTINGS, CONF_ZONE, CONF_ZONE_MOVED):
            if key in subentry.data:
                data[key] = subentry.data[key]
        # A calibration belongs to its sensor.
        if user_input.get(CONF_ILLUMINANCE_SENSOR) == subentry.data.get(CONF_ILLUMINANCE_SENSOR):
            for key in (CONF_LUX_OFFSET, CONF_LUX_FACTOR):
                if key in subentry.data:
                    data[key] = subentry.data[key]
        return self.async_update_and_abort(self._get_entry(), subentry, data=data)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Change the room's settings or calibrate its light sensor."""
        subentry = self._get_reconfigure_subentry()
        options = ["settings", "lamps", "sensor_settings", "calibrate"]
        if room_zone(subentry.data):
            options.insert(1, "zone_lights")
        return self.async_show_menu(
            step_id="reconfigure",
            menu_options=options,
            description_placeholders={"area": subentry.title},
        )

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Change the room's settings."""
        subentry = self._get_reconfigure_subentry()
        if user_input is not None:
            self._room_input = user_input
            if _is_outdoor(user_input):
                return await self.async_step_outdoor()
            return self._save_settings()
        return self.async_show_form(
            step_id="settings",
            data_schema=_room_schema(
                self.hass,
                dict(subentry.data),
                _other_rooms(self._get_entry(), subentry.subentry_id),
            ),
            description_placeholders={"area": subentry.title},
        )

    # --- lamps ---------------------------------------------------------------

    _light: str

    def _lamp_options(self) -> list[SelectOptionDict]:
        subentry = self._get_reconfigure_subentry()
        lamps = room_lamps(subentry.data)
        lights = set(lamps)
        if not room_zone(subentry.data):
            lights |= set(
                area_lights(self.hass, subentry.data.get(CONF_AREA))
            ) - attached_elsewhere(self._get_entry(), subentry.subentry_id)
        return [
            SelectOptionDict(
                value=light,
                label=f"{_state_name(self.hass, light)} "
                f"({'✓' if light in lamps and lamp_enabled(lamps[light]) else '✗'})",
            )
            for light in sorted(lights)
        ]

    async def async_step_zone_lamps(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Pick a lamp of the zone to change (the list has its own menu entry)."""
        return await self.async_step_lamps(user_input)

    async def async_step_lamps(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Pick a lamp of the room (or another light) to change."""
        subentry = self._get_reconfigure_subentry()
        errors: dict[str, str] = {}
        if user_input is not None:
            light = user_input.get(CONF_OTHER_LIGHT) or user_input.get(CONF_LIGHT)
            elsewhere = attached_elsewhere(self._get_entry(), subentry.subentry_id)
            if not light:
                errors["base"] = "no_light"
            elif light in elsewhere:
                errors["base"] = "in_another_room"
            else:
                self._light = light
                return await self.async_step_lamp()
        options = self._lamp_options()
        fields: dict[Any, Any] = {}
        if options:
            fields[vol.Optional(CONF_LIGHT)] = SelectSelector(
                SelectSelectorConfig(options=options, mode=SelectSelectorMode.LIST)
            )
        zone = room_zone(subentry.data)
        if not zone:
            fields[vol.Optional(CONF_OTHER_LIGHT)] = EntitySelector(
                EntitySelectorConfig(domain="light")
            )
        return self.async_show_form(
            step_id="zone_lamps" if zone else "lamps",
            data_schema=vol.Schema(fields),
            errors=errors,
            description_placeholders={"area": subentry.title},
        )

    async def async_step_lamp(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Change one lamp: used by the automations or not, and its photometry."""
        subentry = self._get_reconfigure_subentry()
        lamps = room_lamps(subentry.data)
        errors: dict[str, str] = {}
        if user_input is not None:
            data, errors = _validate_lamp(user_input)
            if not errors and data[CONF_ENABLED]:
                others = {
                    light
                    for room in self._get_entry().subentries.values()
                    if room.subentry_type == SUBENTRY_ROOM
                    for light, values in room_lamps(room.data).items()
                    if lamp_enabled(values) and light != self._light
                }
                if conflict := group_conflict(self.hass, self._light, others):
                    errors["base"] = "group_conflict"
                    self._conflict = conflict
            if not errors:
                if not data.get(CONF_WATTS):
                    data.pop(CONF_WATTS, None)
                lamps[self._light] = data
                return self.async_update_and_abort(
                    self._get_entry(), subentry, data={**subentry.data, CONF_LAMPS: lamps}
                )
        if user_input is not None:
            values = user_input
        elif self._light in lamps:
            values = lamps[self._light]
        else:
            values = {**guess_values(self.hass, self._light), CONF_ENABLED: True}
        return self.async_show_form(
            step_id="lamp",
            data_schema=_lamp_schema(
                values,
                group=detect_group(self.hass, self._light),
                accent=has_separate_colour_light(self.hass, self._light),
            ),
            errors=errors,
            description_placeholders={
                "light": _state_name(self.hass, self._light),
                "other": getattr(self, "_conflict", ""),
            },
        )

    # --- sensor settings by period ------------------------------------------

    _setting: str

    def _period_settings(self) -> dict[str, dict[str, Any]]:
        return dict(self._get_reconfigure_subentry().data.get(CONF_PERIOD_SETTINGS) or {})

    async def async_step_sensor_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Pick a setting of the room to change, or a new entity to add."""
        subentry = self._get_reconfigure_subentry()
        settings = self._period_settings()
        errors: dict[str, str] = {}
        if user_input is not None:
            entity = user_input.get(CONF_SETTING_ENTITY) or user_input.get(CONF_ENTITY)
            if not entity:
                errors["base"] = "no_setting"
            elif entity not in settings and self.hass.states.get(entity) is None:
                errors["base"] = "setting_unavailable"
            else:
                self._setting = entity
                return await self.async_step_sensor_setting()
        fields: dict[Any, Any] = {}
        if settings:
            fields[vol.Optional(CONF_ENTITY)] = SelectSelector(
                SelectSelectorConfig(
                    options=[
                        SelectOptionDict(
                            value=entity,
                            label=f"{_state_name(self.hass, entity)} "
                            f"({values.get(CONF_DAY_VALUE)} / {values.get(CONF_NIGHT_VALUE)})",
                        )
                        for entity, values in sorted(settings.items())
                    ],
                    mode=SelectSelectorMode.LIST,
                )
            )
        fields[vol.Optional(CONF_SETTING_ENTITY)] = EntitySelector(
            EntitySelectorConfig(domain=list(SETTING_DOMAINS))
        )
        return self.async_show_form(
            step_id="sensor_settings",
            data_schema=vol.Schema(fields),
            errors=errors,
            description_placeholders={"area": subentry.title},
        )

    async def async_step_sensor_setting(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Day and night values of one setting, or remove it."""
        subentry = self._get_reconfigure_subentry()
        settings = self._period_settings()
        entity = self._setting
        state = self.hass.states.get(entity)
        is_number = entity.startswith("number.")
        errors: dict[str, str] = {}
        limits = _number_limits(state) if is_number else None
        if user_input is not None:
            if user_input.get(CONF_REMOVE):
                settings.pop(entity, None)
                return self.async_update_and_abort(
                    self._get_entry(),
                    subentry,
                    data={**subentry.data, CONF_PERIOD_SETTINGS: settings},
                )
            values, error = _validate_setting(entity, state, user_input)
            if error:
                errors["base"] = error
            else:
                settings[entity] = values
                return self.async_update_and_abort(
                    self._get_entry(),
                    subentry,
                    data={**subentry.data, CONF_PERIOD_SETTINGS: settings},
                )
        current = user_input or settings.get(entity) or {}
        fields: dict[Any, Any] = {}
        for key in (CONF_DAY_VALUE, CONF_NIGHT_VALUE):
            marker = vol.Required(key, description=_suggested_number(current, key))
            if is_number:
                fields[marker] = NumberSelector(
                    NumberSelectorConfig(mode=NumberSelectorMode.BOX, step="any")
                )
            else:
                fields[marker] = SelectSelector(
                    SelectSelectorConfig(
                        options=_select_options(state), custom_value=True, sort=False
                    )
                )
        if entity in settings:
            fields[vol.Optional(CONF_REMOVE, default=False)] = BooleanSelector()
        low, high = limits or (None, None)
        return self.async_show_form(
            step_id="sensor_setting",
            data_schema=vol.Schema(fields),
            errors=errors,
            description_placeholders={
                "entity": _state_name(self.hass, entity),
                "min": _plain(low),
                "max": _plain(high),
            },
        )

    # --- light sensor calibration -------------------------------------------

    _saved_lamps: dict[str, dict[str, Any] | None] | None = None
    _points: list[tuple[float, float | None]]
    _reading: float | None = None
    _measure_task: asyncio.Task[float | None] | None = None
    _fit: Fit | None = None

    def _calibration_target(self) -> tuple[str, str | None, list[str]]:
        subentry = self._get_reconfigure_subentry()
        lamps = [
            light for light, values in room_lamps(subentry.data).items() if lamp_enabled(values)
        ]
        return subentry.subentry_id, subentry.data.get(CONF_ILLUMINANCE_SENSOR), sorted(lamps)

    def _coordinator(self) -> Any:
        return getattr(self._get_entry(), "runtime_data", None)

    async def async_step_calibrate(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Explain the calibration, then take the lamps over."""
        room_id, sensor, lamps = self._calibration_target()
        if not sensor:
            return self.async_abort(reason="no_illuminance_sensor")
        if not lamps:
            return self.async_abort(reason="no_lamps")
        if user_input is None:
            return self.async_show_form(
                step_id="calibrate",
                data_schema=vol.Schema({}),
                description_placeholders={
                    "sensor": _state_name(self.hass, sensor),
                    "lamps": ", ".join(_state_name(self.hass, lamp) for lamp in lamps),
                },
            )
        if self._saved_lamps is None:
            self._saved_lamps = {lamp: snapshot(self.hass.states.get(lamp)) for lamp in lamps}
        coordinator = self._coordinator()
        if coordinator is not None:
            coordinator.calibrating.add(room_id)
        self._points = []
        self._fit = None
        return await self.async_step_measure()

    async def _async_measure(self, sensor: str, lamps: list[str], level: int) -> float | None:
        since = time.time()
        await async_set_lamps(self.hass, lamps, level)
        return await async_stable_reading(self.hass, sensor, since)

    async def async_step_measure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Set the lamps for the next point and wait for the sensor to settle."""
        _room_id, sensor, lamps = self._calibration_target()
        level = POINT_LEVELS[len(self._points)]
        started = self._measure_task is None
        if self._measure_task is None:
            self._measure_task = self.hass.async_create_task(
                self._async_measure(str(sensor), lamps, level)
            )
        # Always show the progress once: going straight on would hand this
        # step's input to the next form.
        if started or not self._measure_task.done():
            return self.async_show_progress(
                step_id="measure",
                progress_action="measure",
                progress_task=self._measure_task,
                description_placeholders={"level": str(level)},
            )
        try:
            self._reading = self._measure_task.result()
        except Exception:
            self._reading = None
        self._measure_task = None
        if self._reading is None:
            return self.async_show_progress_done(next_step_id="calibration_failed")
        return self.async_show_progress_done(next_step_id="point")

    async def async_step_point(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Show the sensor reading and ask for the light meter value."""
        index = len(self._points)
        if user_input is not None:
            lux = user_input.get(CONF_METER_LUX)
            self._points.append((float(self._reading or 0.0), None if lux is None else float(lux)))
            if len(self._points) < len(POINT_LEVELS):
                return await self.async_step_measure()
            return await self.async_step_calibration_result()
        key = (
            vol.Optional(CONF_METER_LUX, default=0) if index == 0 else vol.Optional(CONF_METER_LUX)
        )
        return self.async_show_form(
            step_id="point",
            data_schema=vol.Schema({key: _number(min=0, max=100000, step=0.1, unit="lx")}),
            description_placeholders={
                "number": str(index + 1),
                "total": str(len(POINT_LEVELS)),
                "level": str(POINT_LEVELS[index]),
                "value": _format(self._reading),
            },
        )

    async def async_step_calibration_result(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Show the fitted correction before saving it."""
        try:
            self._fit = fit(self._points)
        except CalibrationError:
            return await self.async_step_calibration_failed()
        result = self._fit
        table = "\n".join(
            f"- {POINT_LEVELS[i]} %: {_format(raw)} → "
            f"{_format(lux) if lux is not None else '-'} lx "
            f"(≈ {_format(max(0.0, (raw - result.offset) * result.factor))} lx)"
            for i, (raw, lux) in enumerate(self._points)
        )
        linear = result.r2 is None or result.r2 >= LINEARITY_WARNING_R2
        return self.async_show_menu(
            step_id="calibration_result" if linear else "calibration_result_not_linear",
            menu_options=["calibration_save", "calibrate", "calibration_cancel"],
            description_placeholders={
                "table": table,
                "offset": _format(result.offset),
                "factor": f"{result.factor:.3g}",
                "r2": "-" if result.r2 is None else f"{result.r2:.3f}",
            },
        )

    async def async_step_calibration_result_not_linear(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Menu step only (the result, with a warning)."""
        return await self.async_step_calibration_result()

    async def async_step_calibration_failed(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Offer to start again: the sensor did not answer or does not rise with light."""
        return self.async_show_menu(
            step_id="calibration_failed", menu_options=["calibrate", "calibration_cancel"]
        )

    async def _async_end_calibration(self) -> None:
        room_id, _sensor, _lamps = self._calibration_target()
        if self._saved_lamps is not None:
            saved, self._saved_lamps = self._saved_lamps, None
            await async_restore_lamps(self.hass, saved)
        coordinator = self._coordinator()
        if coordinator is not None:
            # Give the lamps time to report the restored state before the
            # controller watches them again (it would take it for a wall switch).
            if RELEASE_DELAY > 0:
                self.hass.loop.call_later(RELEASE_DELAY, coordinator.calibrating.discard, room_id)
            else:
                coordinator.calibrating.discard(room_id)

    async def async_step_calibration_save(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Save the correction and give the lamps back."""
        await self._async_end_calibration()
        subentry = self._get_reconfigure_subentry()
        assert self._fit is not None
        data = {
            **subentry.data,
            CONF_LUX_OFFSET: round(self._fit.offset, 2),
            CONF_LUX_FACTOR: round(self._fit.factor, 4),
        }
        return self.async_update_and_abort(
            self._get_entry(), subentry, data=data, reason="calibrated"
        )

    async def async_step_calibration_cancel(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Give the lamps back without saving."""
        await self._async_end_calibration()
        return self.async_abort(reason="calibration_cancelled")

    @callback
    def async_remove(self) -> None:
        """Give the lamps back when the dialog is closed during a calibration."""
        if self._measure_task is not None and not self._measure_task.done():
            self._measure_task.cancel()
        if self._saved_lamps is not None:
            self.hass.async_create_task(self._async_end_calibration())


def _plain(value: float | None) -> str:
    if value is None:
        return "-"
    return f"{value:g}"


def _select_options(state: Any) -> list[str]:
    """Options of a select entity (empty when it is unavailable)."""
    if state is None or state.state == "unavailable":
        return []
    return [str(option) for option in state.attributes.get("options") or ()]


def _number_limits(state: Any) -> tuple[float, float] | None:
    """Minimum and maximum of a number entity (None when it is unavailable)."""
    if state is None or state.state == "unavailable":
        return None
    try:
        return float(state.attributes["min"]), float(state.attributes["max"])
    except (KeyError, TypeError, ValueError):
        return None


def _validate_setting(
    entity: str, state: Any, user_input: dict[str, Any]
) -> tuple[dict[str, Any], str | None]:
    """Check both values against the entity: its options, or its limits."""
    day, night = user_input.get(CONF_DAY_VALUE), user_input.get(CONF_NIGHT_VALUE)
    if day in (None, "") or night in (None, ""):
        return {}, "setting_values"
    if entity.startswith("number."):
        return _validate_number(state, day, night)
    options = _select_options(state)
    if not options:
        return {}, "setting_unavailable"
    if str(day) not in options or str(night) not in options:
        return {}, "setting_not_an_option"
    return {CONF_DAY_VALUE: str(day), CONF_NIGHT_VALUE: str(night)}, None


def _validate_number(state: Any, day: Any, night: Any) -> tuple[dict[str, Any], str | None]:
    """Both values must be numbers within the entity's minimum and maximum."""
    limits = _number_limits(state)
    if limits is None:
        return {}, "setting_unavailable"
    try:
        values = (float(day), float(night))
    except (TypeError, ValueError):
        return {}, "setting_out_of_range"
    if any(not limits[0] <= value <= limits[1] for value in values):
        return {}, "setting_out_of_range"
    return {CONF_DAY_VALUE: values[0], CONF_NIGHT_VALUE: values[1]}, None


def _state_name(hass: HomeAssistant, entity_id: str) -> str:
    state = hass.states.get(entity_id)
    return state.name if state else entity_id


def _format(value: float | None) -> str:
    if value is None:
        return "-"
    return f"{value:.0f}" if abs(value) >= 10 else f"{value:.1f}"


# --- Lamps ----------------------------------------------------------------------


def _group_members(hass: HomeAssistant, entity_id: str) -> set[str]:
    """Return the members of a light group, or an empty set."""
    state = hass.states.get(entity_id)
    if state is None:
        return set()
    for attribute in GROUP_MEMBER_ATTRIBUTES:
        members = state.attributes.get(attribute)
        if isinstance(members, list | tuple):
            return set(members)
    return set()


def group_conflict(hass: HomeAssistant, entity_id: str, configured: set[str]) -> str | None:
    """Return the configured light that overlaps with ``entity_id`` as group or member.

    A group and its members must never both be driven: the lamps would get two
    commands each.
    """
    members = _group_members(hass, entity_id)
    if overlap := members & configured:
        return sorted(overlap)[0]
    for other in configured:
        if entity_id in _group_members(hass, other):
            return other
    return None


def _lamp_schema(
    values: dict[str, Any], *, group: bool = False, accent: bool = False
) -> vol.Schema:
    lumens = values.get(CONF_LUMENS)
    watts = values.get(CONF_WATTS)
    return vol.Schema(
        {
            vol.Required(CONF_ENABLED, default=values.get(CONF_ENABLED, True)): BooleanSelector(),
            vol.Required(CONF_LAYER, default=values.get(CONF_LAYER, DEFAULT_LAYER)): _select(
                LAYERS, "layer"
            ),
            vol.Optional(
                CONF_LUMENS, description={"suggested_value": lumens} if lumens else None
            ): _number(min=1, max=50000, step=1, unit="lm"),
            vol.Optional(
                CONF_WATTS, description={"suggested_value": watts} if watts else None
            ): _number(min=0.1, max=1000, step=0.1, unit="W"),
            vol.Required(
                CONF_LAMP_KIND, default=values.get(CONF_LAMP_KIND, DEFAULT_LAMP_KIND)
            ): _select(LAMP_KINDS, "lamp_kind"),
            vol.Required(CONF_LAMP_COUNT, default=values.get(CONF_LAMP_COUNT, 1)): _number(
                min=1, max=50, step=1
            ),
            vol.Required(CONF_PRIMARY, default=values.get(CONF_PRIMARY, False)): BooleanSelector(),
            vol.Required(
                CONF_MIN_LEVEL, default=values.get(CONF_MIN_LEVEL, DEFAULT_MIN_LEVEL_PCT)
            ): _number(min=0, max=50, step=0.5, unit="%"),
            vol.Required(
                CONF_ONOFF_THRESHOLD,
                default=values.get(CONF_ONOFF_THRESHOLD, DEFAULT_ONOFF_THRESHOLD_PCT),
            ): _number(min=10, max=100, step=5, unit="%"),
            vol.Required(CONF_GAMMA, default=values.get(CONF_GAMMA, DEFAULT_GAMMA)): _number(
                min=0.5, max=3, step=0.1
            ),
            vol.Required(
                CONF_PREFER_RED, default=values.get(CONF_PREFER_RED, False)
            ): BooleanSelector(),
            vol.Required(
                CONF_SEPARATE_COMMANDS,
                default=values.get(CONF_SEPARATE_COMMANDS, group),
            ): BooleanSelector(),
            vol.Required(
                CONF_WHITE_ONLY, default=values.get(CONF_WHITE_ONLY, accent)
            ): BooleanSelector(),
            vol.Required(
                CONF_INSTANT_ON, default=values.get(CONF_INSTANT_ON, False)
            ): BooleanSelector(),
            # Empty: none (the lamp is switched on straight at its target).
            vol.Optional(
                CONF_START_LEVEL, description=_suggested(values, CONF_START_LEVEL)
            ): _number(min=1, max=100, step=1, unit="%"),
        }
    )


def _validate_lamp(user_input: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    """Fill lumens from watts when needed; return the data and form errors."""
    data = dict(user_input)
    if CONF_LAMP_COUNT in data:
        data[CONF_LAMP_COUNT] = int(data[CONF_LAMP_COUNT])
    if not data.get(CONF_ENABLED, True) or data.get(CONF_LUMENS):
        return data, {}
    if data.get(CONF_WATTS):
        data[CONF_LUMENS] = round(watts_to_lumens(data[CONF_WATTS], data[CONF_LAMP_KIND]))
        return data, {}
    return data, {"base": "lumens_or_watts"}
