"""Scenes: temporary modes chosen per room that change what the engine plans.

PROVISIONAL: the effect of each scene is a first proposal, to be reviewed.

* normal: the circadian plan;
* cleaning: every lamp of the room at full output, no circadian cap;
* cinema: dim ambient light only (``CINEMA_LUX``), circadian cap still applies;
* sleep: the room behaves as at night (night layer, night target and cap);
* work: day target kept in the evening and a larger Task share
  (``WORK_TASK_SHARE``); the moderate profile lets the Task layer exceed the cap.
"""

from __future__ import annotations

from enum import StrEnum

# PROVISIONAL: dim enough for a screen, bright enough to move around.
CINEMA_LUX = 10.0
# PROVISIONAL: share of the room target given to the Task layer in the work scene.
WORK_TASK_SHARE = 0.5
# PROVISIONAL: colour temperature for cleaning, neutral white.
CLEANING_CCT = 4000.0


class Scene(StrEnum):
    """Scene of a room. Values double as translation keys."""

    NORMAL = "normal"
    CLEANING = "cleaning"
    CINEMA = "cinema"
    SLEEP = "sleep"
    WORK = "work"


# Scenes in which presence switches task lamps on too (otherwise they light
# only once someone switches them on).
TASK_SCENES = frozenset({Scene.WORK, Scene.CLEANING})
