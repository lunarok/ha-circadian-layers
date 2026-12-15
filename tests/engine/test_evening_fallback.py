"""Evening fallback of the Ambient share in rooms without Ambient lamps."""

from datetime import time

import pytest

from custom_components.circadian_layers.engine.curves import (
    PROFILE_MODERATE,
    PROFILE_STRICT,
    VisualTargets,
    apply_edi_cap,
)
from custom_components.circadian_layers.engine.defaults import Layer, Phase
from custom_components.circadian_layers.engine.distribution import (
    Lamp,
    distribute,
    resolve_shares,
    resolve_weights,
)
from custom_components.circadian_layers.engine.layers import evening_factor
from custom_components.circadian_layers.engine.plan import Room, plan_room, task_stands_in
from custom_components.circadian_layers.engine.schedule import circadian_clock

C, A, T, N = Layer.CEILING, Layer.AMBIENT, Layer.TASK, Layer.NIGHT

KITCHEN = Room(
    area_m2=12,
    targets=VisualTargets(day=300, evening=100, night=3),
    task_share=0.35,
    lamps=(
        Lamp("spot_1", C, 400),
        Lamp("spot_2", C, 400),
        Lamp("strip", T, 600),
    ),
)


def kitchen(hours_to_bedtime: float, *, room=KITCHEN, stand_in=True, profile=PROFILE_MODERATE):
    minutes = round((22 * 60) - hours_to_bedtime * 60)
    clock = circadian_clock(
        time(minutes // 60, minutes % 60),
        bedtime=time(22, 0),
        wake_time=time(7, 0),
        sun_elevation=-15,
        sun_rising=False,
    )
    return plan_room(room, clock, sun_elevation=-15, profile=profile, task_stand_in=stand_in)


def test_ambient_share_moves_progressively_to_task():
    weights = {C: 0.2, A: 0.8}
    day = resolve_weights(weights, {C, T})
    assert day == {C: pytest.approx(1.0)}
    half = resolve_weights(weights, {C, T}, evening=0.5)
    assert half[T] == pytest.approx(0.4)
    assert half[C] == pytest.approx(0.6)
    late = resolve_weights(weights, {C, T}, evening=1.0)
    assert late[T] == pytest.approx(0.8)


def test_missing_layer_takes_everything():
    assert resolve_weights({C: 0.2, A: 0.8}, {C}, evening=0.7) == {C: pytest.approx(1.0)}
    assert resolve_weights({C: 0.2, A: 0.8}, {T}, evening=0.0) == {T: pytest.approx(1.0)}


def test_origins_track_inherited_shares():
    shares = resolve_shares({C: 0.2, A: 0.5, T: 0.3}, {C, T}, evening=0.5)
    assert shares.own_share(T) == pytest.approx(0.3)
    assert shares.origins[T][A] == pytest.approx(0.25)
    assert shares.origins[C][A] == pytest.approx(0.25)


def test_stand_in_layer_only_gets_the_evening_part():
    weights = {C: 0.2, A: 0.5, T: 0.3}
    day = resolve_shares(weights, {C, T}, stand_in={T}, evening=0.0)
    assert day.weights == {C: pytest.approx(1.0)}
    evening = resolve_shares(weights, {C, T}, stand_in={T}, evening=0.5)
    assert evening.weights[T] == pytest.approx(0.4)  # half of ambient + half of its own
    assert evening.own_share(T) == pytest.approx(0.15)


def test_task_stands_in_only_without_ambient_lamps():
    assert task_stands_in(KITCHEN.lamps)
    assert not task_stands_in((*KITCHEN.lamps, Lamp("lamp", A, 400)))
    assert not task_stands_in((Lamp("strip", T, 600),))


def test_evening_factor():
    assert evening_factor(Phase.DAY, 5) == 0
    assert evening_factor(Phase.EVENING, 1.5) == pytest.approx(0.5)
    assert evening_factor(Phase.NIGHT, 0) == 1


def test_kitchen_by_day_keeps_the_ceiling():
    plan = kitchen(6)
    assert plan.weights == {C: pytest.approx(1.0)}
    assert plan.distribution.settings["strip"].level == 0


def test_kitchen_evening_moves_from_ceiling_to_task():
    task = []
    for hours in (3.0, 1.5, 0.5):
        plan = kitchen(hours)
        task.append(plan.weights.get(T, 0.0))
    assert task[0] == pytest.approx(0.0, abs=1e-6)
    assert task[0] < task[1] < task[2]
    assert kitchen(0.5).weights[C] < 0.1
    assert kitchen(0.5).share_from(T)[A] > 0


def test_ceiling_only_room_keeps_everything():
    room = Room(
        area_m2=12,
        targets=KITCHEN.targets,
        task_share=0.35,
        lamps=(Lamp("spot_1", C, 400),),
    )
    assert kitchen(0.5, room=room).weights == {C: pytest.approx(1.0)}


def test_inherited_task_share_stays_under_the_cap():
    lux = {T: 100.0}
    exempt = apply_edi_cap(lux, 2400, 5, task_exempt=True)
    assert exempt.layer_lux[T] == 100
    inherited = apply_edi_cap(lux, 2400, 5, task_exempt=True, task_own_share=0.0)
    assert inherited.layer_lux[T] < 100
    assert inherited.edi == pytest.approx(5)
    half = apply_edi_cap(lux, 2400, 5, task_exempt=True, task_own_share=0.5)
    assert 50 < half.layer_lux[T] < 100


def test_stand_in_kitchen_is_capped_even_with_task_exempt():
    # Stand-in Task lamps carry Ambient's share and must respect the cap.
    bright = Room(
        area_m2=12,
        targets=VisualTargets(day=500, evening=400, night=3),
        task_share=0.0,
        lamps=KITCHEN.lamps,
    )
    plan = kitchen(0.75, room=bright)
    strict = kitchen(0.75, room=bright, profile=PROFILE_STRICT)
    assert plan.capped
    assert plan.edi == pytest.approx(plan.target.edi_cap)
    assert plan.layer_lux == pytest.approx(strict.layer_lux)


def test_saturated_task_does_not_spill_into_ceiling_late():
    room = Room(
        area_m2=12,
        targets=VisualTargets(day=300, evening=100, night=3),
        task_share=0.35,
        lamps=(Lamp("spot", C, 2000), Lamp("strip", T, 50)),
    )
    late = kitchen(0.75, room=room)
    assert late.distribution.settings["strip"].level == pytest.approx(1.0)
    own_ceiling = late.weights.get(C, 0.0) * late.distribution.requested_lumens
    assert late.distribution.layer_lumens[C] == pytest.approx(own_ceiling, abs=1)
    assert late.distribution.unmet_lumens > 0


def test_spill_from_task_is_limited_like_ambient():
    budgets = {C: 100.0, T: 500.0}
    lamps = (Lamp("spot", C, 2000), Lamp("strip", T, 50))
    none = distribute(budgets, lamps, spill_into_ceiling=0.0)
    assert none.layer_lumens[C] == pytest.approx(100)
    full = distribute(budgets, lamps, spill_into_ceiling=1.0)
    assert full.layer_lumens[C] == pytest.approx(550)
