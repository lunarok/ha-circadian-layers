"""Every label must exist, non-empty, in every supported language."""

import json
import re
from pathlib import Path

import pytest

from custom_components.circadian_layers.engine.decision import Reason
from custom_components.circadian_layers.engine.defaults import Layer, Phase, RoomUsage
from custom_components.circadian_layers.engine.scenes import Scene

TRANSLATIONS = Path(__file__).parents[1] / "custom_components" / "circadian_layers" / "translations"
REFERENCE = "en"
LANGUAGES = ("en", "fr", "de", "es", "pt", "id", "eu")
PLACEHOLDER = re.compile(r"\{[a-z_]+\}")


def load(language: str) -> dict:
    return json.loads((TRANSLATIONS / f"{language}.json").read_text(encoding="utf-8"))


def flatten(tree: dict, prefix: str = "") -> dict[str, str]:
    flat: dict[str, str] = {}
    for key, value in tree.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            flat.update(flatten(value, path))
        else:
            flat[path] = value
    return flat


def test_no_unexpected_language_file():
    assert {p.stem for p in TRANSLATIONS.glob("*.json")} == set(LANGUAGES)


@pytest.mark.parametrize("language", LANGUAGES)
def test_same_keys_as_reference(language):
    reference = flatten(load(REFERENCE))
    labels = flatten(load(language))
    missing = sorted(set(reference) - set(labels))
    extra = sorted(set(labels) - set(reference))
    assert not missing, f"{language}: missing {missing}"
    assert not extra, f"{language}: unknown keys {extra}"


@pytest.mark.parametrize("language", LANGUAGES)
def test_labels_are_non_empty_strings(language):
    for key, value in flatten(load(language)).items():
        assert isinstance(value, str), f"{language}: {key} is not a string"
        assert value.strip(), f"{language}: {key} is empty"


@pytest.mark.parametrize("language", LANGUAGES)
def test_placeholders_match_reference(language):
    reference = flatten(load(REFERENCE))
    for key, value in flatten(load(language)).items():
        assert set(PLACEHOLDER.findall(value)) == set(PLACEHOLDER.findall(reference[key])), (
            f"{language}: placeholders differ in {key}"
        )


@pytest.mark.parametrize(
    ("enum", "path"),
    [
        (Reason, ("entity", "sensor", "decision", "state")),
        (Phase, ("entity", "sensor", "phase", "state")),
        (Scene, ("entity", "select", "scene", "state")),
        (Layer, ("selector", "layer", "options")),
        (RoomUsage, ("selector", "room_usage", "options")),
    ],
)
def test_every_engine_value_has_a_label(enum, path):
    node = load(REFERENCE)
    for part in path:
        node = node[part]
    missing = sorted(member.value for member in enum if member.value not in node)
    assert not missing, f"{'.'.join(path)}: no label for {missing}"
