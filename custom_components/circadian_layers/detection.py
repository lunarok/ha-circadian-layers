"""Guess lamp properties from what Home Assistant already knows.

Zigbee2MQTT and many vendors put the output and the shape in the model or
description ("bulb E27 806 lumen", "GU10 spot", "LED strip"). Everything here
is a suggestion shown pre-filled in the form; the user can change it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .engine.defaults import Layer

_LUMENS = re.compile(r"(\d{2,5})\s*(?:lm\b|lumens?\b)", re.IGNORECASE)
_STRIP = re.compile(r"\b(strip|ruban|stripe|tira|fita)\b", re.IGNORECASE)
_PANEL = re.compile(r"\b(panel|panneau|dalle)\b", re.IGNORECASE)

# Words in the lamp or device name hinting at a layer (en, fr, de, es, pt, id).
_LAYER_HINTS: tuple[tuple[Layer, re.Pattern[str]], ...] = (
    (
        Layer.NIGHT,
        re.compile(r"\b(night|veilleuse|nacht|noche|noite|malam)\b", re.IGNORECASE),
    ),
    (
        Layer.TASK,
        re.compile(
            r"\b(desk|bureau|schreibtisch|escritorio|secretária|meja|task|tâche|plan de travail)\b",
            re.IGNORECASE,
        ),
    ),
    (
        Layer.CEILING,
        re.compile(
            r"\b(ceiling|plafon\w*|decke\w*|techo|teto|plafon|downlight|spot)\b", re.IGNORECASE
        ),
    ),
)


@dataclass(frozen=True)
class LampGuess:
    """Suggested values for a lamp form."""

    lumens: float | None = None
    lamp_kind: str | None = None
    layer: Layer | None = None


def guess_lamp(*texts: str | None) -> LampGuess:
    """Guess lumens, lamp kind and layer from names, model and description."""
    text = " ".join(t for t in texts if t)
    lumens = None
    if match := _LUMENS.search(text):
        lumens = float(match.group(1))
    kind = None
    if _STRIP.search(text):
        kind = "led_strip"
    elif _PANEL.search(text):
        kind = "led_panel"
    layer = next((layer for layer, pattern in _LAYER_HINTS if pattern.search(text)), None)
    return LampGuess(lumens=lumens, lamp_kind=kind, layer=layer)
