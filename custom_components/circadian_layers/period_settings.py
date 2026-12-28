"""Sensor settings that follow each room's night: a value by day, another by night.

Presence radars often have a mode or a sensitivity that suits the day (still
people are kept) but not the night (a sleeper or a pet keeps the room occupied
for hours). Each room may list ``select`` or ``number`` entities with a day and a
night value. The room's own night (its bedtime, or sleep mode, until the
room wakes up) decides which one applies. With "wake on first motion", the night
value stays until that motion.

* When the room enters or leaves the night, the value of the new period is sent,
  then sent once more ``RESEND_DELAY`` later: many of these settings are
  write-only (the entity shows the last value sent, not what the device holds),
  so a lost command would otherwise go unnoticed.
* A setting changed by hand stays until the next switch.
* At start-up (Home Assistant or a reload of the entry) the value of the current
  period is sent only when it differs from the last one sent: a period that
  changed while Home Assistant was stopped, a new line or a new value. A setting
  changed by hand during the night is not overwritten by a reload.
* An entity that is missing or unavailable gets its value as soon as it comes back.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, State, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.util import dt as dt_util

from .const import CONF_DAY_VALUE, CONF_NIGHT_VALUE

_LOGGER = logging.getLogger(__name__)

RESEND_DELAY = 30.0
"""Seconds before the value of a switch is sent once more."""

DAY = "day"
NIGHT = "night"

SELECT = "select"
NUMBER = "number"
SETTING_DOMAINS = (SELECT, NUMBER)

OK = "ok"
FAILED = "failed"
WAITING = "waiting"
"""The entity is missing or unavailable: the value is sent when it comes back."""


@dataclass(frozen=True)
class PeriodSetting:
    """One line: an entity and its value by day and by night."""

    entity_id: str
    day: str | float
    night: str | float

    def value(self, period: str) -> str | float:
        """Return the value of the period."""
        return self.night if period == NIGHT else self.day


def parse_settings(raw: Mapping[str, Any] | None) -> tuple[PeriodSetting, ...]:
    """Read the lines saved in a room (entity id -> day and night values)."""
    settings = []
    for entity_id, values in (raw or {}).items():
        domain = entity_id.split(".", 1)[0]
        if domain not in SETTING_DOMAINS or not isinstance(values, Mapping):
            continue
        day, night = values.get(CONF_DAY_VALUE), values.get(CONF_NIGHT_VALUE)
        if day is None or night is None:
            continue
        if domain == NUMBER:
            try:
                day, night = float(day), float(night)
            except (TypeError, ValueError):
                continue
        else:
            day, night = str(day), str(night)
        settings.append(PeriodSetting(entity_id, day, night))
    return tuple(settings)


def same_value(entity_id: str, a: Any, b: Any) -> bool:
    """Compare two values of a setting (numbers as numbers)."""
    if a is None or b is None:
        return a is b
    if entity_id.startswith(f"{NUMBER}."):
        try:
            return abs(float(a) - float(b)) < 1e-9
        except (TypeError, ValueError):
            return False
    return str(a) == str(b)


def _available(state: State | None) -> bool:
    return state is not None and state.state != STATE_UNAVAILABLE


class PeriodSettings:
    """Send each room's sensor settings when the room's period changes."""

    def __init__(self, hass: HomeAssistant, rooms: Mapping[str, tuple[PeriodSetting, ...]]) -> None:
        """Lines of each room (rooms without lines are left out)."""
        self.hass = hass
        self.rooms = {room: lines for room, lines in rooms.items() if lines}
        self.sent: dict[str, Any] = {}
        """Last value sent to each entity (saved: compared at start-up)."""
        self.last_switch: dict[str, dict[str, Any]] = {}
        """Diagnostic of each room's last switch: period, time and result by entity."""
        self._period: dict[str, str] = {}
        self._waiting: dict[str, tuple[str, str]] = {}
        """Entities to send to when they come back: entity -> (room, period)."""
        self._timers: list[Any] = []
        self._unsubscribe: Any = None

    @property
    def entities(self) -> list[str]:
        """Every entity driven, sorted."""
        return sorted({line.entity_id for lines in self.rooms.values() for line in lines})

    # --- lifecycle -------------------------------------------------------------

    @callback
    def async_start(self) -> None:
        """Follow the entities, to send what waits for them once they are back."""
        if self.entities:
            self._unsubscribe = async_track_state_change_event(
                self.hass, self.entities, self._on_entity
            )
        for entity_id in list(self._waiting):
            if _available(self.hass.states.get(entity_id)):
                self._send_waiting(entity_id)

    @callback
    def async_stop(self) -> None:
        """Cancel the pending resends and stop following the entities."""
        for cancel in self._timers:
            cancel()
        self._timers.clear()
        if self._unsubscribe:
            self._unsubscribe()
            self._unsubscribe = None

    def restore(self, data: Mapping[str, Any] | None) -> None:
        """Restore what was saved before the restart."""
        data = data or {}
        known = set(self.entities)
        self.sent = {
            entity: value for entity, value in (data.get("sent") or {}).items() if entity in known
        }
        self.last_switch = {
            room: dict(value)
            for room, value in (data.get("last_switch") or {}).items()
            if room in self.rooms and isinstance(value, Mapping)
        }

    def snapshot(self) -> dict[str, Any]:
        """Return what must survive a restart."""
        return {
            "sent": dict(sorted(self.sent.items())),
            "last_switch": {room: dict(value) for room, value in sorted(self.last_switch.items())},
        }

    # --- periods ---------------------------------------------------------------

    @callback
    def update(self, room_id: str, night: bool, now: datetime | None = None) -> None:
        """Take the room's current period; send its values when it changed."""
        lines = self.rooms.get(room_id)
        if not lines:
            return
        period = NIGHT if night else DAY
        before = self._period.get(room_id)
        if before == period:
            return
        self._period[room_id] = period
        if before is None:
            # Start-up: only what differs from the last value sent.
            lines = tuple(
                line
                for line in lines
                if not same_value(line.entity_id, self.sent.get(line.entity_id), line.value(period))
            )
            if not lines:
                return
        moment = now or dt_util.utcnow()
        self.last_switch[room_id] = {
            "period": period,
            "at": moment.isoformat(),
            "start_up": before is None,
            "entities": {},
        }
        for line in lines:
            self._send(room_id, line, period, resend=True)

    def period_of(self, room_id: str) -> str | None:
        """Return the period last taken for the room."""
        return self._period.get(room_id)

    def _line(self, room_id: str, entity_id: str) -> PeriodSetting | None:
        return next(
            (line for line in self.rooms.get(room_id, ()) if line.entity_id == entity_id), None
        )

    def _result(self, room_id: str, entity_id: str, result: str) -> None:
        switch = self.last_switch.get(room_id)
        if switch is not None:
            switch.setdefault("entities", {})[entity_id] = result

    # --- sending ---------------------------------------------------------------

    @callback
    def _send(self, room_id: str, line: PeriodSetting, period: str, *, resend: bool) -> None:
        entity_id = line.entity_id
        value = line.value(period)
        if not _available(self.hass.states.get(entity_id)):
            _LOGGER.warning(
                "%s is unavailable: its %s value (%s) is sent when it comes back",
                entity_id,
                period,
                value,
            )
            self._waiting[entity_id] = (room_id, period)
            self._result(room_id, entity_id, WAITING)
            return
        self._waiting.pop(entity_id, None)
        self.sent[entity_id] = value
        sent_at = dt_util.utcnow()
        self.hass.async_create_task(self._async_call(room_id, entity_id, value, period))
        if resend:

            @callback
            def _again(_now: datetime) -> None:
                self._timers.remove(cancel)
                self._resend(room_id, entity_id, period, sent_at)

            cancel = async_call_later(self.hass, RESEND_DELAY, _again)
            self._timers.append(cancel)

    @callback
    def _resend(self, room_id: str, entity_id: str, period: str, sent_at: datetime) -> None:
        """Send the value once more, unless the period or the user changed it since."""
        if self._period.get(room_id) != period:
            return
        line = self._line(room_id, entity_id)
        if line is None:
            return
        state = self.hass.states.get(entity_id)
        value = line.value(period)
        if (
            _available(state)
            and state is not None
            and state.last_changed > sent_at
            and not same_value(entity_id, state.state, value)
        ):
            # Changed by hand after the switch: a preference until the next switch.
            return
        self._send(room_id, line, period, resend=False)

    async def _async_call(self, room_id: str, entity_id: str, value: Any, period: str) -> None:
        domain = entity_id.split(".", 1)[0]
        if domain == SELECT:
            service, data = "select_option", {"option": str(value)}
        else:
            service, data = "set_value", {"value": float(value)}
        try:
            await self.hass.services.async_call(
                domain, service, {"entity_id": entity_id, **data}, blocking=True
            )
        except (HomeAssistantError, ValueError) as err:
            _LOGGER.warning("Could not set %s to %s (%s): %s", entity_id, value, period, err)
            self._waiting[entity_id] = (room_id, period)
            self._result(room_id, entity_id, FAILED)
            return
        self._result(room_id, entity_id, OK)

    @callback
    def _on_entity(self, event: Event[EventStateChangedData]) -> None:
        """Send a waiting value once its entity is back."""
        entity_id = event.data["entity_id"]
        if entity_id not in self._waiting:
            return
        old, new = event.data["old_state"], event.data["new_state"]
        if _available(new) and not _available(old):
            self._send_waiting(entity_id)

    @callback
    def _send_waiting(self, entity_id: str) -> None:
        room_id, period = self._waiting.pop(entity_id)
        if self._period.get(room_id) != period:
            return
        if (line := self._line(room_id, entity_id)) is not None:
            self._send(room_id, line, period, resend=True)
