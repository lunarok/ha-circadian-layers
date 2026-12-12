"""Dashboard card, served by the integration and loaded on every dashboard.

The card is a single JavaScript module in ``frontend/``. Serving it from here
means HACS users get it with the integration: no Lovelace resource to add by
hand, and the version in the URL makes browsers fetch it again after an update.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL, add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.loader import async_get_integration

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

CARD_FILE = Path(__file__).parent / "frontend" / "circadian-layers-card.js"
CARD_URL = f"/{DOMAIN}/circadian-layers-card.js"
_REGISTERED = f"{DOMAIN}_card_registered"


async def async_register_card(hass: HomeAssistant) -> None:
    """Serve the card and add it to the modules every dashboard loads, once per run.

    Without the web server or the frontend (a headless or test setup), there is
    no dashboard to load the card, so nothing is done.
    """
    if hass.data.get(_REGISTERED):
        return
    if getattr(hass, "http", None) is None or DATA_EXTRA_MODULE_URL not in hass.data:
        _LOGGER.debug("No frontend: the dashboard card is not registered")
        return
    hass.data[_REGISTERED] = True
    integration = await async_get_integration(hass, DOMAIN)
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(CARD_FILE), cache_headers=True)]
    )
    add_extra_js_url(hass, f"{CARD_URL}?v={integration.version}")
