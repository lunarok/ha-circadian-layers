"""The dashboard card is served by the integration and loaded on every dashboard."""

from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL, UrlManager
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.circadian_layers.card import CARD_FILE, CARD_URL
from custom_components.circadian_layers.const import DOMAIN


async def test_card_is_served_and_loaded(
    hass: HomeAssistant, entry: MockConfigEntry, hass_client_no_auth
):
    assert await async_setup_component(hass, "http", {})
    added: list[str] = []
    hass.data[DATA_EXTRA_MODULE_URL] = UrlManager(lambda change, url: added.append(url), [])

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    version = (await async_get_integration(hass, DOMAIN)).version
    assert version == "2.0.0"
    assert added == [f"{CARD_URL}?v={version}"]

    client = await hass_client_no_auth()
    response = await client.get(CARD_URL)
    assert response.status == 200
    assert await response.text() == CARD_FILE.read_text(encoding="utf-8")


async def test_no_frontend_no_card(hass: HomeAssistant, entry: MockConfigEntry):
    """Without the frontend (headless setup), the integration still starts."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert DATA_EXTRA_MODULE_URL not in hass.data
