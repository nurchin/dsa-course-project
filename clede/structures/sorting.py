"""Merge sort, used by the service-window greedy (bonus B-4)."""
from __future__ import annotations


def merge_sort(items, before):
    """Return a new list of items, sorted so that before(a, b) puts a first.

    Stable: items that do not come before one another keep their input order.
    O(n log n) time.
    """
    if len(items) <= 1:
        return list(items)
    middle = len(items) // 2
    left = merge_sort(items[:middle], before)
    right = merge_sort(items[middle:], before)
    merged = []
    i = j = 0
    while i < len(left) and j < len(right):
        if before(right[j], left[i]):
            merged.append(right[j])
            j += 1
        else:
            merged.append(left[i])
            i += 1
    while i < len(left):
        merged.append(left[i])
        i += 1
    while j < len(right):
        merged.append(right[j])
        j += 1
    return merged
