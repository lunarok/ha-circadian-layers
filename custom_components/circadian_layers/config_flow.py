"""Config flow for Circadian Layers.

One global entry holds the household settings (bedtime, wake time, profile).
Rooms and lamps are config subentries of that entry: Home Assistant does not
let an integration add settings to an existing light or area, so they live here.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.const import ATTR_ENTITY_ID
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
    TimeSelector,
)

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
    CONF_ALLOW_ENTITY,
    CONF_ALLOWED_FROM,
    CONF_ALLOWED_UNTIL,
    CONF_AREA,
    CONF_BEDTIME,
    CONF_GAMMA,
    CONF_HIGHER_NEEDS,
    CONF_ILLUMINANCE_SENSOR,
    CONF_LAMP_KIND,
    CONF_LAYER,
    CONF_LIGHT,
    CONF_LUMENS,
    CONF_LUX_FACTOR,
    CONF_LUX_OFFSET,
    CONF_MANUAL_TIMEOUT,
    CONF_MIN_LEVEL,
    CONF_NIGHT_WITHOUT_NIGHT_LAMP,
    CONF_OFF_DELAY,
    CONF_PREFER_RED,
    CONF_PRESENCE_SENSORS,
    CONF_PRIMARY,
    CONF_PROFILE,
    CONF_ROOM,
    CONF_SURFACE,
    CONF_USAGE,
    CONF_WAKE_TIME,
    CONF_WATTS,
    DEFAULT_BEDTIME,
    DEFAULT_GAMMA,
    DEFAULT_LAMP_KIND,
    DEFAULT_LAYER,
    DEFAULT_MANUAL_TIMEOUT_MIN,
    DEFAULT_MIN_LEVEL_PCT,
    DEFAULT_OFF_DELAY_MIN,
    DEFAULT_PROFILE,
    DEFAULT_SURFACE,
    DEFAULT_USAGE,
    DEFAULT_WAKE_TIME,
    DOMAIN,
    LAMP_KINDS,
    LAYERS,
    NIGHT_DIM_AMBIENT,
    NIGHT_OPTIONS,
    PRESENCE_DEVICE_CLASSES,
    PROFILES,
    ROOM_USAGES,
    SUBENTRY_LAMP,
    SUBENTRY_ROOM,
)
from .detection import guess_lamp
from .engine.photometry import watts_to_lumens

TITLE = "Circadian Layers"
CONF_METER_LUX = "meter_lux"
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


def _number(*, min: float, max: float, step: float, unit: str | None = None) -> NumberSelector:
    config = NumberSelectorConfig(min=min, max=max, step=step, mode=NumberSelectorMode.BOX)
    if unit:
        config["unit_of_measurement"] = unit
    return NumberSelector(config)


def _settings_schema(values: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_BEDTIME, default=values.get(CONF_BEDTIME, DEFAULT_BEDTIME)
            ): TimeSelector(),
            vol.Required(
                CONF_WAKE_TIME, default=values.get(CONF_WAKE_TIME, DEFAULT_WAKE_TIME)
            ): TimeSelector(),
            vol.Required(CONF_PROFILE, default=values.get(CONF_PROFILE, DEFAULT_PROFILE)): _select(
                PROFILES, "profile"
            ),
            vol.Required(
                CONF_MANUAL_TIMEOUT,
                default=values.get(CONF_MANUAL_TIMEOUT, DEFAULT_MANUAL_TIMEOUT_MIN),
            ): _number(min=0, max=720, step=5, unit="min"),
        }
    )


class CircadianLayersConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create the single global entry."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the household settings."""
        if user_input is not None:
            return self.async_create_entry(title=TITLE, data={}, options=user_input)
        return self.async_show_form(step_id="user", data_schema=_settings_schema({}))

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
        """Rooms and lamps are subentries."""
        return {SUBENTRY_ROOM: RoomSubentryFlow, SUBENTRY_LAMP: LampSubentryFlow}


class CircadianLayersOptionsFlow(OptionsFlow):
    """Change the household settings."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the same form as the initial setup."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init", data_schema=_settings_schema(dict(self.config_entry.options))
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


def _room_schema(hass: HomeAssistant, values: dict[str, Any]) -> vol.Schema:
    illuminance = values.get(CONF_ILLUMINANCE_SENSOR)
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
            vol.Required(
                CONF_OFF_DELAY, default=values.get(CONF_OFF_DELAY, DEFAULT_OFF_DELAY_MIN)
            ): _number(min=0.5, max=120, step=0.5, unit="min"),
            vol.Optional(
                CONF_ILLUMINANCE_SENSOR,
                description={"suggested_value": illuminance} if illuminance else None,
            ): EntitySelector(EntitySelectorConfig(domain="sensor")),
            vol.Required(
                CONF_HIGHER_NEEDS, default=values.get(CONF_HIGHER_NEEDS, False)
            ): BooleanSelector(),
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
        }
    )


def _room_defaults(hass: HomeAssistant, area_id: str) -> dict[str, Any]:
    """Pre-fill presence and illuminance sensors found in the area."""
    presence: list[str] = []
    illuminance: str | None = None
    for entry in area_entities(hass, area_id):
        device_class = entity_device_class(hass, entry)
        if entry.domain == "binary_sensor" and device_class in PRESENCE_DEVICE_CLASSES:
            presence.append(entry.entity_id)
        elif entry.domain == "sensor" and device_class == "illuminance" and illuminance is None:
            illuminance = entry.entity_id
    defaults: dict[str, Any] = {CONF_PRESENCE_SENSORS: sorted(presence)}
    if illuminance:
        defaults[CONF_ILLUMINANCE_SENSOR] = illuminance
    return defaults


class RoomSubentryFlow(ConfigSubentryFlow):
    """Add or change a room (one per Home Assistant area)."""

    _area_id: str

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Pick the area."""
        if user_input is not None:
            self._area_id = user_input[CONF_AREA]
            for subentry in self._get_entry().subentries.values():
                if subentry.subentry_type == SUBENTRY_ROOM and subentry.unique_id == self._area_id:
                    return self.async_abort(reason="already_configured")
            return await self.async_step_room()
        return self.async_show_form(
            step_id="user", data_schema=vol.Schema({vol.Required(CONF_AREA): AreaSelector()})
        )

    async def async_step_room(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Describe the room."""
        area = ar.async_get(self.hass).async_get_area(self._area_id)
        area_name = area.name if area else self._area_id
        if user_input is not None:
            return self.async_create_entry(
                title=area_name,
                data={CONF_AREA: self._area_id, **user_input},
                unique_id=self._area_id,
            )
        return self.async_show_form(
            step_id="room",
            data_schema=_room_schema(self.hass, _room_defaults(self.hass, self._area_id)),
            description_placeholders={"area": area_name},
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Change the room's settings or calibrate its light sensor."""
        return self.async_show_menu(
            step_id="reconfigure",
            menu_options=["settings", "calibrate"],
            description_placeholders={"area": self._get_reconfigure_subentry().title},
        )

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Change the room's settings."""
        subentry = self._get_reconfigure_subentry()
        if user_input is not None:
            data = {CONF_AREA: subentry.data[CONF_AREA], **user_input}
            # A calibration belongs to its sensor.
            if user_input.get(CONF_ILLUMINANCE_SENSOR) == subentry.data.get(
                CONF_ILLUMINANCE_SENSOR
            ):
                for key in (CONF_LUX_OFFSET, CONF_LUX_FACTOR):
                    if key in subentry.data:
                        data[key] = subentry.data[key]
            return self.async_update_and_abort(self._get_entry(), subentry, data=data)
        return self.async_show_form(
            step_id="settings",
            data_schema=_room_schema(self.hass, dict(subentry.data)),
            description_placeholders={"area": subentry.title},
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
            lamp.data[CONF_LIGHT]
            for lamp in self._get_entry().subentries.values()
            if lamp.subentry_type == SUBENTRY_LAMP
            and lamp.data.get(CONF_ROOM) == subentry.subentry_id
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
    members = state.attributes.get(ATTR_ENTITY_ID)
    return set(members) if isinstance(members, list | tuple) else set()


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


def _lamp_schema(values: dict[str, Any], rooms: list[SelectOptionDict]) -> vol.Schema:
    lumens = values.get(CONF_LUMENS)
    watts = values.get(CONF_WATTS)
    return vol.Schema(
        {
            vol.Required(CONF_ROOM, default=values.get(CONF_ROOM, rooms[0]["value"])): (
                SelectSelector(SelectSelectorConfig(options=rooms))
            ),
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
            vol.Required(CONF_PRIMARY, default=values.get(CONF_PRIMARY, False)): BooleanSelector(),
            vol.Required(
                CONF_MIN_LEVEL, default=values.get(CONF_MIN_LEVEL, DEFAULT_MIN_LEVEL_PCT)
            ): _number(min=0, max=50, step=0.5, unit="%"),
            vol.Required(CONF_GAMMA, default=values.get(CONF_GAMMA, DEFAULT_GAMMA)): _number(
                min=0.5, max=3, step=0.1
            ),
            vol.Required(
                CONF_PREFER_RED, default=values.get(CONF_PREFER_RED, False)
            ): BooleanSelector(),
        }
    )


def _validate_lamp(user_input: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    """Fill lumens from watts when needed; return the data and form errors."""
    data = dict(user_input)
    if data.get(CONF_LUMENS):
        return data, {}
    if data.get(CONF_WATTS):
        data[CONF_LUMENS] = round(watts_to_lumens(data[CONF_WATTS], data[CONF_LAMP_KIND]))
        return data, {}
    return data, {"base": "lumens_or_watts"}


class LampSubentryFlow(ConfigSubentryFlow):
    """Add or change a lamp."""

    _light: str

    def _rooms(self) -> list[SelectOptionDict]:
        return [
            SelectOptionDict(value=subentry_id, label=subentry.title)
            for subentry_id, subentry in self._get_entry().subentries.items()
            if subentry.subentry_type == SUBENTRY_ROOM
        ]

    def _configured_lights(self, exclude: str | None = None) -> set[str]:
        return {
            subentry.data[CONF_LIGHT]
            for subentry in self._get_entry().subentries.values()
            if subentry.subentry_type == SUBENTRY_LAMP and subentry.data[CONF_LIGHT] != exclude
        }

    def _room_for_area(self, area_id: str | None) -> str | None:
        for subentry_id, subentry in self._get_entry().subentries.items():
            if subentry.subentry_type == SUBENTRY_ROOM and subentry.data[CONF_AREA] == area_id:
                return subentry_id
        return None

    def _guess(self, entity_id: str) -> dict[str, Any]:
        """Pre-fill the lamp form from the registries."""
        entity = er.async_get(self.hass).async_get(entity_id)
        device = (
            dr.async_get(self.hass).async_get(entity.device_id)
            if entity and entity.device_id
            else None
        )
        state = self.hass.states.get(entity_id)
        texts = [
            state.name if state else None,
            entity.original_name if entity else None,
            device.name if device else None,
            device.model if device else None,
            device.model_id if device else None,
        ]
        guess = guess_lamp(*texts)
        area_id = (entity.area_id if entity else None) or (device.area_id if device else None)
        values: dict[str, Any] = {}
        if room := self._room_for_area(area_id):
            values[CONF_ROOM] = room
        if guess.lumens:
            values[CONF_LUMENS] = guess.lumens
        if guess.lamp_kind:
            values[CONF_LAMP_KIND] = guess.lamp_kind
        if guess.layer:
            values[CONF_LAYER] = guess.layer.value
        return values

    def _title(self, entity_id: str) -> str:
        state = self.hass.states.get(entity_id)
        return state.name if state else entity_id

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Pick the light."""
        if not self._rooms():
            return self.async_abort(reason="no_rooms")
        errors: dict[str, str] = {}
        configured = self._configured_lights()
        if user_input is not None:
            light = user_input[CONF_LIGHT]
            if light in configured:
                return self.async_abort(reason="already_configured")
            if conflict := group_conflict(self.hass, light, configured):
                errors["base"] = "group_conflict"
                self._conflict = conflict
            else:
                self._light = light
                return await self.async_step_lamp()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_LIGHT): EntitySelector(
                        EntitySelectorConfig(domain="light", exclude_entities=sorted(configured))
                    )
                }
            ),
            errors=errors,
            description_placeholders={"other": getattr(self, "_conflict", "")},
        )

    async def async_step_lamp(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Describe the lamp."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data, errors = _validate_lamp(user_input)
            if not errors:
                return self.async_create_entry(
                    title=self._title(self._light),
                    data={CONF_LIGHT: self._light, **data},
                    unique_id=self._light,
                )
        values = user_input if user_input is not None else self._guess(self._light)
        return self.async_show_form(
            step_id="lamp",
            data_schema=_lamp_schema(values, self._rooms()),
            errors=errors,
            description_placeholders={"light": self._title(self._light)},
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Change a lamp."""
        subentry = self._get_reconfigure_subentry()
        light = subentry.data[CONF_LIGHT]
        errors: dict[str, str] = {}
        if user_input is not None:
            data, errors = _validate_lamp(user_input)
            if not errors:
                if not data.get(CONF_WATTS):
                    data.pop(CONF_WATTS, None)
                return self.async_update_and_abort(
                    self._get_entry(), subentry, data={CONF_LIGHT: light, **data}
                )
        values = user_input if user_input is not None else dict(subentry.data)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_lamp_schema(values, self._rooms()),
            errors=errors,
            description_placeholders={"light": subentry.title},
        )
