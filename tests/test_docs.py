"""The user guide must exist in every language and keep the same structure."""

import re
from pathlib import Path

import pytest

from custom_components.circadian_layers.engine.defaults import ROOM_USAGE_TARGETS_LUX
from tests.test_translations import LANGUAGES

GUIDES = Path(__file__).parents[1] / "docs" / "user-guide"
HEADING = re.compile(r"^(#{1,6}) ", re.MULTILINE)
TABLE_ROW = re.compile(r"^\|.*\|$", re.MULTILINE)
NUMBER = re.compile(r"\b\d+(?:[.,]\d+)?\b")


def read(language: str) -> str:
    return (GUIDES / f"{language}.md").read_text(encoding="utf-8")


def test_no_unexpected_guide():
    assert {p.stem for p in GUIDES.glob("*.md")} == set(LANGUAGES)


@pytest.mark.parametrize("language", LANGUAGES)
def test_same_headings_as_english(language):
    assert HEADING.findall(read(language)) == HEADING.findall(read("en"))


@pytest.mark.parametrize("language", LANGUAGES)
def test_same_tables_as_english(language):
    assert len(TABLE_ROW.findall(read(language))) == len(TABLE_ROW.findall(read("en")))


@pytest.mark.parametrize("language", LANGUAGES)
def test_same_figures_in_tables_as_english(language):
    """Values in tables (targets, caps) must be updated in every language."""

    def figures(text: str) -> list[str]:
        rows = TABLE_ROW.findall(text)
        return [n.replace(",", ".") for row in rows for n in NUMBER.findall(row)]

    assert figures(read(language)) == figures(read("en"))


def test_default_values_table_matches_engine():
    """The English guide must show the engine's current default targets."""
    section = read("en").split("## Default values", 1)[1].split("\n## ", 1)[0]
    rows = [row for row in TABLE_ROW.findall(section) if not set(row) <= set("|- ")][1:]
    documented = [
        tuple(float(n) if n else None for n in (NUMBER.findall(cell) or [""])[:1])
        for row in rows
        for cell in row.strip("|").split("|")[1:]
    ]
    expected = [
        (float(value),) if value is not None else (None,)
        for targets in ROOM_USAGE_TARGETS_LUX.values()
        for value in targets
    ]
    assert documented == expected
