"""Binary heap (FR-3.2), used for pending emergencies and by Dijkstra.

The heap is an array: the children of index i are 2i+1 and 2i+2, its
parent is (i-1)//2. before(a, b) says whether a must leave the heap before
b; the root is always an item that no other item comes before.

  push     append, then sift up                     O(log n)
  pop      take the root, move the last item to the
           root, then sift down                     O(log n)
  remove   find the item (linear scan), replace it
           with the last item, sift up or down      O(n)

EmergencyQueue orders requests by urgency (5 first), then by arrival
(earlier first). Arrival numbers are unique, so no two requests tie and
the order is fully deterministic.
"""
from __future__ import annotations

from ..errors import EmptyStructureError, UnknownIdError


def _less(a, b):
    return a < b


class BinaryHeap:
    def __init__(self, before=None, name="heap"):
        self.name = name
        self._before = before if before is not None else _less
        self._items = []  # raw array storage

    def __len__(self):
        return len(self._items)

    def is_empty(self):
        return not self._items

    def push(self, item):
        self._items.append(item)
        self._sift_up(len(self._items) - 1)

    def peek(self):
        if not self._items:
            raise EmptyStructureError(f"the {self.name} is empty")
        return self._items[0]

    def pop(self):
        """Remove and return the root (the item that comes first)."""
        if not self._items:
            raise EmptyStructureError(f"the {self.name} is empty")
        root = self._items[0]
        last = self._items.pop()
        if self._items:
            self._items[0] = last
            self._sift_down(0)
        return root

    def remove_where(self, matches, description="item"):
        """Remove and return the first item (in array order) where matches(item)."""
        if not self._items:
            raise EmptyStructureError(f"the {self.name} is empty")
        index = -1
        for i in range(len(self._items)):
            if matches(self._items[i]):
                index = i
                break
        if index < 0:
            raise UnknownIdError(f"{description} is not in the {self.name}")
        removed = self._items[index]
        last = self._items.pop()
        if index < len(self._items):
            self._items[index] = last
            parent = (index - 1) // 2
            if index > 0 and self._before(self._items[index], self._items[parent]):
                self._sift_up(index)
            else:
                self._sift_down(index)
        return removed

    def array(self):
        """A copy of the heap array, root first (the layout, not sorted order)."""
        return list(self._items)

    def in_priority_order(self):
        """All items in the order pop() would return them; the heap is unchanged."""
        copy = BinaryHeap(self._before, self.name)
        copy._items = list(self._items)
        ordered = []
        while not copy.is_empty():
            ordered.append(copy.pop())
        return ordered

    def is_valid(self):
        """Check the heap property: no child comes before its parent."""
        for child in range(1, len(self._items)):
            if self._before(self._items[child], self._items[(child - 1) // 2]):
                return False
        return True

    def _sift_up(self, index):
        items = self._items
        while index > 0:
            parent = (index - 1) // 2
            if not self._before(items[index], items[parent]):
                break
            items[index], items[parent] = items[parent], items[index]
            index = parent

    def _sift_down(self, index):
        items = self._items
        size = len(items)
        while True:
            left = 2 * index + 1
            right = left + 1
            first = index
            if left < size and self._before(items[left], items[first]):
                first = left
            if right < size and self._before(items[right], items[first]):
                first = right
            if first == index:
                break
            items[index], items[first] = items[first], items[index]
            index = first


def more_urgent(a, b):
    """True if emergency a must be served before emergency b."""
    if a.urgency != b.urgency:
        return a.urgency > b.urgency
    return a.arrival < b.arrival


class EmergencyQueue(BinaryHeap):
    """Max-heap of pending emergencies: highest urgency, then earliest arrival."""

    def __init__(self):
        super().__init__(before=more_urgent, name="emergency heap")

    def insert(self, request):
        self.push(request)

    def remove_highest(self):
        return self.pop()

    def remove(self, request_id):
        return self.remove_where(lambda r: r.request_id == request_id, request_id)
