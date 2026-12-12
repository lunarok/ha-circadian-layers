"""The dashboard card must have every label in every language, matching the entities."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.test_translations import LANGUAGES, REFERENCE, TRANSLATIONS

CARD = (
    Path(__file__).parents[1]
    / "custom_components"
    / "circadian_layers"
    / "frontend"
    / "circadian-layers-card.js"
)
BLOCK = re.compile(
    r"/\* STRINGS-BEGIN \*/\s*const STRINGS = (\{.*?\});\s*/\* STRINGS-END \*/", re.DOTALL
)

# Card labels that name an entity: they must read as the entity does in Home Assistant.
ENTITY_LABELS = {
    "automation": ("switch", "automation"),
    "motion": ("switch", "motion"),
    "sleep_mode": ("switch", "sleep_mode"),
    "absence_pause": ("switch", "absence_pause"),
    "intensity": ("number", "intensity"),
    "scene": ("select", "scene"),
}

# Translation keys the card looks up in the entity registry.
CARD_KEYS = re.compile(r"\be(?:ntities)?\.([a-z_]+)\b")


def card_strings() -> dict[str, dict[str, str]]:
    match = BLOCK.search(CARD.read_text(encoding="utf-8"))
    assert match, "STRINGS block not found in the card"
    return json.loads(match.group(1))


def entity_names(language: str) -> dict:
    return json.loads((TRANSLATIONS / f"{language}.json").read_text(encoding="utf-8"))["entity"]


def test_card_languages():
    assert set(card_strings()) == set(LANGUAGES)


@pytest.mark.parametrize("language", LANGUAGES)
def test_card_labels_complete(language):
    labels = card_strings()
    assert set(labels[language]) == set(labels[REFERENCE]), language
    for key, value in labels[language].items():
        assert isinstance(value, str), f"{language}: {key}"
        assert value.strip(), f"{language}: {key} is empty"


@pytest.mark.parametrize("language", LANGUAGES)
def test_card_labels_match_entity_names(language):
    labels = card_strings()[language]
    names = entity_names(language)
    for key, (platform, translation_key) in ENTITY_LABELS.items():
        assert labels[key] == names[platform][translation_key]["name"], f"{language}: {key}"


def test_card_reads_existing_entities():
    """Every entity the card reads is one the integration creates."""
    names = entity_names(REFERENCE)
    known = {key for platform in names.values() for key in platform}
    used = set(CARD_KEYS.findall(CARD.read_text(encoding="utf-8")))
    assert used - {"entity_id", "device_id", "translation_key", "platform"} <= known


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_card_is_valid_javascript():
    subprocess.run(["node", "--check", str(CARD)], check=True)
