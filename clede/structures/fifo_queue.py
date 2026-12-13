"""Routine queue (FR-3.1): a FIFO queue on a singly linked list.

enqueue adds at the tail, dequeue takes from the head, peek reads the head;
all three are O(1). remove(key) unlinks one item from anywhere in the
queue (used to cancel a pending request, or to dispatch a request that sits
behind unserviceable ones) and leaves every other item in arrival order.
"""
from __future__ import annotations

from ..errors import EmptyStructureError, UnknownIdError


class _Node:
    __slots__ = ("item", "next")

    def __init__(self, item):
        self.item = item
        self.next = None


class LinkedQueue:
    """FIFO queue. key(item) gives the ID that remove() matches on."""

    def __init__(self, name="queue", key=None):
        self.name = name
        self._key = key if key is not None else (lambda item: item)
        self.head = None
        self.tail = None
        self._size = 0

    def __len__(self):
        return self._size

    def is_empty(self):
        return self.head is None

    def __iter__(self):
        """Yield items from front to back without removing them."""
        node = self.head
        while node is not None:
            yield node.item
            node = node.next

    def enqueue(self, item):
        node = _Node(item)
        if self.tail is None:
            self.head = self.tail = node
        else:
            self.tail.next = node
            self.tail = node
        self._size += 1

    def peek(self):
        if self.head is None:
            raise EmptyStructureError(f"the {self.name} is empty")
        return self.head.item

    def dequeue(self):
        if self.head is None:
            raise EmptyStructureError(f"the {self.name} is empty")
        node = self.head
        self.head = node.next
        if self.head is None:
            self.tail = None
        self._size -= 1
        return node.item

    def remove(self, key):
        """Unlink and return the item whose key(item) == key."""
        if self.head is None:
            raise EmptyStructureError(f"the {self.name} is empty")
        previous = None
        node = self.head
        while node is not None and self._key(node.item) != key:
            previous = node
            node = node.next
        if node is None:
            raise UnknownIdError(f"{key} is not in the {self.name}")
        if previous is None:
            self.head = node.next
        else:
            previous.next = node.next
        if node is self.tail:
            self.tail = previous
        self._size -= 1
        return node.item


class RoutineQueue(LinkedQueue):
    """FIFO queue of pending routine requests, matched by request_id."""

    def __init__(self):
        super().__init__(name="routine queue", key=lambda request: request.request_id)
