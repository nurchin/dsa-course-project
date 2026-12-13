"""Bonus B-4: greedy service windows for one vehicle.

Each service window is a half-open interval [start, end) of integer times
with 0 <= start < end. The vehicle can serve one window at a time; pick the
largest number of windows that do not overlap.

Greedy, earliest finish time first:
  1. Sort the windows by end time (our merge sort).
  2. Walk them in that order; take a window if it starts at or after the
     end of the last window taken, otherwise skip it.

Why this is optimal: the window that ends first leaves the most room for
the rest, so some optimal answer contains it; repeat the argument on the
windows that start after it ends.

Endpoint rule: intervals are half-open, so [1,3) and [3,5) do not overlap
and both can be taken; a window that starts before the last end is
skipped. Zero-length windows (start == end) are rejected.

Tie rule: windows with the same end time are ordered by later start first
(the shorter window), then by smaller ID. Two windows with the same end
always overlap, so this only decides which of them is taken, never how many.
Sorting O(n log n), the scan O(n).
"""
from __future__ import annotations

from ..errors import DuplicateIdError, InvalidInputError
from ..structures.sorting import merge_sort


class ServiceWindow:
    __slots__ = ("window_id", "start", "end")

    def __init__(self, window_id, start, end):
        self.window_id = window_id
        self.start = start
        self.end = end

    def text(self):
        return f"{self.window_id}[{self.start},{self.end})"


def finishes_first(a, b):
    if a.end != b.end:
        return a.end < b.end
    if a.start != b.start:
        return a.start > b.start
    return a.window_id < b.window_id


class WindowPlan:
    def __init__(self, chosen, steps):
        self.chosen = chosen   # ServiceWindows taken, in time order
        self.steps = steps     # (window, taken?, note) in the order considered


def select_windows(windows):
    """Return the WindowPlan with the largest number of non-overlapping windows."""
    for i, window in enumerate(windows):
        if window.start < 0 or window.end < 0:
            raise InvalidInputError(f"window {window.window_id} has a negative time")
        if window.start >= window.end:
            raise InvalidInputError(f"window {window.window_id} must have start < end")
        for j in range(i):
            if windows[j].window_id == window.window_id:
                raise DuplicateIdError(f"duplicate window ID {window.window_id}")

    chosen = []
    steps = []
    last_end = None
    for window in merge_sort(list(windows), finishes_first):
        if last_end is None or window.start >= last_end:
            chosen.append(window)
            steps.append((window, True, "take"))
            last_end = window.end
        else:
            steps.append((window, False, f"skip: starts at {window.start}, before {last_end}"))
    return WindowPlan(chosen, steps)
