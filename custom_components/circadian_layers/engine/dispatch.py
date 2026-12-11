"""Pace the commands sent to the lamps, for every room at once.

A command to a Zigbee group is a network broadcast, and a Zigbee coordinator
only keeps a few broadcasts in flight (each one for several seconds). Sending
brightness and colour to several groups in the same second fills that table and
the coordinator drops commands. This queue:

* keeps at most one pending job per lamp: a newer command replaces the older one,
  which also cancels the colour half of a split command still waiting;
* spaces every command by a minimal interval;
* lets at most ``group_budget`` group commands out per sliding window, the
  others wait for room in the window (switching on is never held back: presence
  must light at once);
* sends switching on and off first, gradual adaptation after.

Pure Python, driven by explicit times, so it is tested without Home Assistant.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any

GROUP_WINDOW = 10.0
"""Seconds of the sliding window of the group budget, and of the burst statistic."""


@dataclass
class Job:
    """Commands for one lamp, sent one after the other."""

    lamp: str
    calls: list[Any]
    """What to send (opaque here), in order."""
    priority: bool = False
    """Switching on or off: sent before the gradual adaptation."""
    exempt: bool = False
    """Never held back by the group budget (switching on)."""
    group: bool = False
    """One command reaches several lamps (a broadcast)."""
    not_before: float = 0.0
    split_delay: float = 0.0
    """Seconds to wait between two calls of the job."""
    key: Any = None
    """What the job brings the lamp to: an equal key is not queued twice."""
    seq: int = 0


@dataclass
class DispatchStats:
    """Counters shown in the diagnostics."""

    sent: int = 0
    group_sent: int = 0
    deferred: int = 0
    """Group commands held back by the budget (sent later)."""
    replaced: int = 0
    """Pending commands replaced by a newer one before they went out."""
    refused: int = 0
    """Calls Home Assistant refused (counted by the caller)."""
    peak_burst: int = 0
    """Most commands sent within one window."""
    peak_burst_at: float | None = None


@dataclass
class Dispatcher:
    """The queue of lamp commands (see the module docstring)."""

    min_interval: float = 0.3
    group_budget: int = 4
    """Group commands per window; 0: no limit."""
    window: float = GROUP_WINDOW
    pending: dict[str, Job] = field(default_factory=dict)
    stats: DispatchStats = field(default_factory=DispatchStats)
    _last_sent: float | None = None
    _group_times: deque[float] = field(default_factory=deque)
    _all_times: deque[float] = field(default_factory=deque)
    _seq: int = 0

    def submit(self, job: Job) -> bool:
        """Queue ``job`` in place of the lamp's pending one; False if already queued."""
        old = self.pending.get(job.lamp)
        if old is not None:
            if old.key is not None and old.key == job.key and old.priority >= job.priority:
                return False
            self.stats.replaced += 1
            if not job.priority and not old.priority:
                # Keep its place: a room recomputed often must not push its lamps back.
                job.not_before = min(job.not_before, old.not_before)
        self._seq += 1
        job.seq = self._seq
        self.pending[job.lamp] = job
        return True

    def cancel(self, lamp: str) -> None:
        """Drop what is pending for ``lamp``."""
        self.pending.pop(lamp, None)

    def take(self, now: float) -> tuple[Job | None, Any, float | None]:
        """Return the job and call to send now, or how long to wait.

        Returns ``(job, call, None)`` when ``call`` must be sent now (the job's
        remaining calls stay queued, after its split delay), or
        ``(None, None, wait)``: nothing to send before ``wait`` seconds (None:
        nothing queued).
        """
        if not self.pending:
            return None, None, None
        self._forget(now)
        if self._last_sent is not None and now < self._last_sent + self.min_interval:
            return None, None, self._last_sent + self.min_interval - now
        ready = [job for job in self.pending.values() if job.not_before <= now]
        budget_free = self._group_room(now)
        sendable = [job for job in ready if job.exempt or not job.group or budget_free]
        for job in ready:
            if job not in sendable:
                # Held back by the group budget: wait for room in the window.
                self.stats.deferred += 1
                job.not_before = self._group_times[0] + self.window
        if not sendable:
            return None, None, min(job.not_before for job in self.pending.values()) - now
        job = min(sendable, key=lambda j: (not j.priority, j.not_before, j.seq))
        call = job.calls.pop(0)
        self._record(job, now)
        if job.calls:
            job.not_before = now + job.split_delay
        else:
            del self.pending[job.lamp]
        return job, call, None

    def burst(self, now: float) -> int:
        """Return the number of commands sent within the last window."""
        self._forget(now)
        return len(self._all_times)

    def _group_room(self, now: float) -> bool:
        return self.group_budget <= 0 or len(self._group_times) < self.group_budget

    def _record(self, job: Job, now: float) -> None:
        self._last_sent = now
        self.stats.sent += 1
        self._all_times.append(now)
        if job.group:
            self.stats.group_sent += 1
            self._group_times.append(now)
        if len(self._all_times) > self.stats.peak_burst:
            self.stats.peak_burst = len(self._all_times)
            self.stats.peak_burst_at = now

    def _forget(self, now: float) -> None:
        for times in (self._group_times, self._all_times):
            while times and times[0] <= now - self.window:
                times.popleft()
