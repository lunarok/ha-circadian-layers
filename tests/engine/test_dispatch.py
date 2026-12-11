"""The household queue of lamp commands: spacing, priority, group budget, split calls."""

from custom_components.circadian_layers.engine.dispatch import Dispatcher, Job


def drain(dispatcher: Dispatcher, now: float) -> list[tuple[str, str]]:
    """Take everything sendable at ``now`` (the clock does not move)."""
    sent = []
    while True:
        job, call, _wait = dispatcher.take(now)
        if job is None:
            return sent
        sent.append((job.lamp, call))


def test_commands_are_spaced():
    dispatcher = Dispatcher(min_interval=0.3)
    dispatcher.submit(Job("light.a", ["a"]))
    dispatcher.submit(Job("light.b", ["b"]))
    assert drain(dispatcher, 0.0) == [("light.a", "a")]
    job, _call, wait = dispatcher.take(0.1)
    assert job is None
    assert abs(wait - 0.2) < 1e-9
    assert drain(dispatcher, 0.3) == [("light.b", "b")]
    assert dispatcher.take(0.3) == (None, None, None)


def test_switching_goes_before_adaptation():
    dispatcher = Dispatcher(min_interval=0)
    dispatcher.submit(Job("light.adapt", ["adapt"]))
    dispatcher.submit(Job("light.on", ["on"], priority=True))
    assert [lamp for lamp, _ in drain(dispatcher, 0.0)] == ["light.on", "light.adapt"]


def test_group_budget_holds_adaptation_back():
    dispatcher = Dispatcher(min_interval=0, group_budget=2)
    for name in "abc":
        dispatcher.submit(Job(f"light.{name}", [name], group=True))
    assert len(drain(dispatcher, 0.0)) == 2
    assert dispatcher.stats.deferred == 1
    job, _call, wait = dispatcher.take(1.0)
    assert job is None
    assert wait == 9.0  # room in the 10 s window
    assert drain(dispatcher, 10.0) == [("light.c", "c")]


def test_group_budget_never_holds_switching_on_back():
    dispatcher = Dispatcher(min_interval=0, group_budget=1)
    dispatcher.submit(Job("light.a", ["a"], group=True))
    dispatcher.submit(Job("light.b", ["on"], group=True, priority=True, exempt=True))
    dispatcher.submit(Job("light.c", ["on"], group=True, priority=True, exempt=True))
    dispatcher.submit(Job("light.d", ["off"], group=True, priority=True))
    assert {lamp for lamp, _ in drain(dispatcher, 0.0)} == {"light.b", "light.c"}
    assert set(dispatcher.pending) == {"light.a", "light.d"}
    # Switching off goes before the adaptation once there is room.
    assert drain(dispatcher, 10.0) == [("light.d", "off")]


def test_single_lamps_are_not_counted_in_the_group_budget():
    dispatcher = Dispatcher(min_interval=0, group_budget=1)
    dispatcher.submit(Job("light.g", ["g"], group=True))
    dispatcher.submit(Job("light.x", ["x"]))
    dispatcher.submit(Job("light.y", ["y"]))
    assert len(drain(dispatcher, 0.0)) == 3


def test_split_calls_wait_and_a_new_command_cancels_the_rest():
    dispatcher = Dispatcher(min_interval=0)
    dispatcher.submit(Job("light.g", ["brightness", "colour"], split_delay=15))
    assert drain(dispatcher, 0.0) == [("light.g", "brightness")]
    assert drain(dispatcher, 10.0) == []
    assert drain(dispatcher, 15.0) == [("light.g", "colour")]

    dispatcher.submit(Job("light.g", ["brightness", "colour"], split_delay=15))
    assert drain(dispatcher, 20.0) == [("light.g", "brightness")]
    dispatcher.submit(Job("light.g", ["off"], priority=True))
    assert drain(dispatcher, 21.0) == [("light.g", "off")]
    assert drain(dispatcher, 40.0) == []


def test_replacing_keeps_the_place_and_same_key_is_not_queued_twice():
    dispatcher = Dispatcher(min_interval=0)
    assert dispatcher.submit(Job("light.a", ["v1"], not_before=5, key=1))
    assert not dispatcher.submit(Job("light.a", ["v1"], not_before=50, key=1))
    assert dispatcher.submit(Job("light.a", ["v2"], not_before=50, key=2))
    assert dispatcher.stats.replaced == 1
    assert drain(dispatcher, 5.0) == [("light.a", "v2")]


def test_offset_jobs_wait_for_their_time():
    dispatcher = Dispatcher(min_interval=0)
    dispatcher.submit(Job("light.a", ["a"], not_before=12))
    job, _call, wait = dispatcher.take(2.0)
    assert job is None
    assert wait == 10.0


def test_bursts_are_measured():
    dispatcher = Dispatcher(min_interval=0, group_budget=0)
    for name in "abcd":
        dispatcher.submit(Job(f"light.{name}", [name], group=True))
    drain(dispatcher, 100.0)
    assert dispatcher.burst(100.0) == 4
    assert dispatcher.burst(111.0) == 0
    assert dispatcher.stats.peak_burst == 4
    assert dispatcher.stats.peak_burst_at == 100.0
