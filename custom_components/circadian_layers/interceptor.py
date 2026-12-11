"""Complete switch-on commands with the room's brightness and colour before they leave.

Without it, a lamp switched on from an app, a voice assistant or a button lights
up at its last brightness and colour, then the integration corrects it: a flash,
and a second command on the network. The interceptor sits in front of Home
Assistant's ``light.turn_on`` and ``light.toggle``: when the controller has just
adopted lamps switched on by a plain command (see ``LightController``), it adds
their brightness and colour to that command, or splits it when lamps need
different values. Every other command goes through untouched.

Home Assistant has no public way to do this: the handler of the service is
replaced, as Adaptive Lighting does. It is installed once per run and never
removed, so that a reload never drops another integration's own wrapper; when
Circadian Layers is unloaded it just lets every call through. Any error lets the
original call through as it was.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.components.light import DOMAIN as LIGHT_DOMAIN
from homeassistant.const import (
    ATTR_DOMAIN,
    ATTR_SERVICE,
    EVENT_SERVICE_REGISTERED,
    SERVICE_TOGGLE,
    SERVICE_TURN_ON,
)
from homeassistant.core import Event, HassJobType, HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import Unauthorized

from .const import DOMAIN

if TYPE_CHECKING:
    from collections.abc import Callable

    from .controller import LightController

_LOGGER = logging.getLogger(__name__)

SERVICES = (SERVICE_TURN_ON, SERVICE_TOGGLE)
_DATA = "interceptor"
_MARK = "_circadian_layers_proxy"


class _State:
    """Shared by every load of the integration during one run of Home Assistant."""

    def __init__(self) -> None:
        self.controller: LightController | None = None


@callback
def async_setup_interceptor(hass: HomeAssistant, controller: LightController) -> Callable[[], None]:
    """Route switch-on commands through ``controller``; return the function that stops it."""
    state: _State = hass.data.setdefault(DOMAIN, {}).setdefault(_DATA, _State())
    state.controller = controller

    @callback
    def install() -> None:
        installed = [_install(hass, service, state) for service in SERVICES]
        # turn_on is what matters; toggle comes along when it exists.
        controller.interceptor_ready = installed[0]

    @callback
    def on_registered(event: Event) -> None:
        if event.data.get(ATTR_DOMAIN) == LIGHT_DOMAIN and event.data.get(ATTR_SERVICE) in SERVICES:
            install()

    install()
    unsubscribe = hass.bus.async_listen(EVENT_SERVICE_REGISTERED, on_registered)

    @callback
    def stop() -> None:
        unsubscribe()
        controller.interceptor_ready = False
        if state.controller is controller:
            state.controller = None

    return stop


async def _run(target: Any, call: ServiceCall) -> Any:
    result = target(call)
    if inspect.isawaitable(result):
        return await result
    return result


def _install(hass: HomeAssistant, service: str, state: _State) -> bool:
    """Put the proxy in front of a light service; True when it is (or already was) there."""
    existing = hass.services.async_services_internal().get(LIGHT_DOMAIN, {}).get(service)
    if existing is None:
        return False
    original = existing.job.target
    if getattr(original, _MARK, False):
        return True

    async def proxy(call: ServiceCall) -> Any:
        controller = state.controller
        calls: list[dict[str, Any]] | None = None
        if controller is not None:
            try:
                calls = controller.complete_switch_on(call)
            except Unauthorized:
                raise
            except Exception:
                _LOGGER.exception("Could not complete %s, sent as it was", call)
                calls = None
        if not calls:
            return await _run(original, call)
        results = await asyncio.gather(
            *(
                _run(original, ServiceCall(hass, call.domain, call.service, data, call.context))
                for data in calls
            ),
            return_exceptions=True,
        )
        for result in results:
            if isinstance(result, BaseException):
                raise result
        return None

    setattr(proxy, _MARK, True)
    hass.services.async_register(
        LIGHT_DOMAIN,
        service,
        proxy,
        existing.schema,
        supports_response=existing.supports_response,
        job_type=HassJobType.Coroutinefunction,
        description_placeholders=existing.description_placeholders,
    )
    _LOGGER.debug("light.%s goes through Circadian Layers", service)
    return True
