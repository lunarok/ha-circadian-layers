"""Daylight compensation: learning each lamp's share at the sensor, cloud filter."""

import pytest

from custom_components.circadian_layers.engine import daylight as dl
from custom_components.circadian_layers.engine.curves import PROFILE_MODERATE, VisualTargets
from custom_components.circadian_layers.engine.defaults import Layer, Phase
from custom_components.circadian_layers.engine.distribution import Lamp
from custom_components.circadian_layers.engine.plan import Room, plan_room
from custom_components.circadian_layers.engine.scenes import Scene
from custom_components.circadian_layers.engine.schedule import CircadianClock

PRIOR = {"a": 0.05, "b": 0.05}
TRUE = {"a": 0.02, "b": 0.08}


def sample(a: float, b: float, at: float = 0.0, **kwargs) -> dl.Sample:
    lumens = {k: v for k, v in (("a", a), ("b", b)) if v}
    return dl.Sample(lumens=lumens, lux=dl.lamps_lux(TRUE, lumens), at=at, **kwargs)


def test_shares_are_learned_from_varied_samples():
    samples = [sample(800, 0), sample(0, 500), sample(400, 500), sample(800, 250)]
    shares = dl.learn_shares(samples, PRIOR)
    assert shares["a"] == pytest.approx(TRUE["a"], rel=0.15)
    assert shares["b"] == pytest.approx(TRUE["b"], rel=0.15)


def test_without_samples_the_estimate_is_used():
    assert dl.learn_shares([], PRIOR) == PRIOR


def test_a_measured_lamp_keeps_its_measured_share():
    samples = [dl.Sample(lumens={"a": 1000}, lux=33.0, at=0, measured=True)]
    shares = dl.learn_shares(samples, PRIOR)
    assert shares["a"] == pytest.approx(0.033)
    assert shares["b"] == PRIOR["b"]


def test_lamps_always_together_stay_near_the_estimate_ratio():
    shares = dl.learn_shares([sample(500, 500), sample(250, 250)], PRIOR)
    # Together they explain the readings; each stays within the bounds.
    assert dl.lamps_lux(shares, {"a": 500, "b": 500}) == pytest.approx(50, rel=0.1)
    assert all(dl.MIN_FACTOR * 0.05 <= v <= dl.MAX_FACTOR * 0.05 for v in shares.values())


def test_same_outputs_replace_a_sample_only_after_a_while():
    samples = dl.add_sample([], sample(800, 0, at=0))
    assert len(dl.add_sample(samples, sample(800, 0, at=60))) == 1
    assert dl.add_sample(samples, sample(800, 0, at=60))[0].at == 0
    later = dl.add_sample(samples, sample(800, 0, at=dl.SAMPLE_EVERY_SECONDS + 1))
    assert [s.at for s in later] == [dl.SAMPLE_EVERY_SECONDS + 1]
    assert len(dl.add_sample(samples, sample(0, 500, at=60))) == 2


def test_samples_are_capped():
    samples: list[dl.Sample] = []
    for index in range(dl.MAX_SAMPLES + 5):
        samples = dl.add_sample(samples, sample(100 * 1.2**index, 0, at=index))
    assert len(samples) == dl.MAX_SAMPLES
    assert samples[0].at == 5


def test_distinct_samples():
    assert dl.distinct_samples([sample(800, 0), sample(810, 0), sample(0, 500)]) == 2


def test_filter_follows_drops_at_once_and_rises_after_the_delay():
    filt = dl.DaylightFilter()
    filt.add(0, 100, 300)
    filt.add(60, 20, 300)  # a cloud
    assert filt.value(60, 300, 3600) == 20
    filt.add(120, 100, 300)  # the sun is back
    assert filt.value(120, 300, 3600) == 20
    filt.add(400, 100, 300)
    assert filt.value(400, 300, 3600) == 100
    assert filt.value(400 + 4000, 300, 3600) is None


def test_lamps_keep_a_minimal_share():
    assert dl.lamp_lux_needed(100, None) == 100
    assert dl.lamp_lux_needed(100, 30) == 70
    assert dl.lamp_lux_needed(100, 500) == 100 * dl.MIN_LAMP_SHARE


DAY = CircadianClock(phase=Phase.DAY, hours_to_bedtime=8.0, hours_since_bedtime=0.0)
ROOM = Room(
    area_m2=20,
    targets=VisualTargets(day=150, evening=60, night=3),
    lamps=(Lamp("ceiling", Layer.CEILING, 3000), Lamp("floor", Layer.AMBIENT, 3000)),
)


def test_plan_makes_up_only_the_missing_light():
    full = plan_room(ROOM, DAY, sun_elevation=40, profile=PROFILE_MODERATE)
    compensated = plan_room(ROOM, DAY, sun_elevation=40, profile=PROFILE_MODERATE, daylight_lux=50)
    assert compensated.target.visual_lux == full.target.visual_lux
    assert compensated.total_lux == pytest.approx(full.total_lux - 50)
    assert compensated.daylight_lux == pytest.approx(50)


def test_plan_ignores_daylight_at_night_and_in_scenes():
    night = CircadianClock(phase=Phase.NIGHT, hours_to_bedtime=0.0, hours_since_bedtime=1.0)
    plan = plan_room(ROOM, night, sun_elevation=-20, profile=PROFILE_MODERATE, daylight_lux=50)
    assert plan.daylight_lux == 0
    cinema = plan_room(
        ROOM, DAY, sun_elevation=40, profile=PROFILE_MODERATE, daylight_lux=50, scene=Scene.CINEMA
    )
    assert cinema.daylight_lux == 0
