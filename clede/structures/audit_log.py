"""Audit log (FR-5.1): an append-only doubly linked list.

The class offers append and read-only traversal (forwards from the oldest
entry, backwards from the newest) and nothing that edits or removes. Each
AuditEntry is a frozen dataclass, so an entry cannot be changed after it
is written. Event numbers must never go down, which keeps the log in
chronological order.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AuditEntry:
    event: int
    kind: str  # CMD, QUERY, DISPATCH, COMPLETE, CANCEL or ERROR
    text: str

    def __str__(self):
        return f"#{self.event:<4} {self.kind:<8} {self.text}"


class _Node:
    __slots__ = ("entry", "prev", "next")

    def __init__(self, entry):
        self.entry = entry
        self.prev = None
        self.next = None


class AuditLog:
    def __init__(self):
        self._head = None
        self._tail = None
        self._size = 0

    def __len__(self):
        return self._size

    def is_empty(self):
        return self._head is None

    def append(self, event, kind, text):
        """Add an entry at the end and return it."""
        if self._tail is not None and event < self._tail.entry.event:
            raise ValueError(f"event #{event} would come before #{self._tail.entry.event}")
        entry = AuditEntry(event, kind, text)
        node = _Node(entry)
        if self._tail is None:
            self._head = self._tail = node
        else:
            node.prev = self._tail
            self._tail.next = node
            self._tail = node
        self._size += 1
        return entry

    def __iter__(self):
        """Entries from oldest to newest (walks the next links)."""
        node = self._head
        while node is not None:
            yield node.entry
            node = node.next

    def newest_first(self):
        """Entries from newest to oldest (walks the prev links)."""
        node = self._tail
        while node is not None:
            yield node.entry
            node = node.prev

    def last(self, count):
        """The newest count entries, newest first."""
        result = []
        for entry in self.newest_first():
            if len(result) >= count:
                break
            result.append(entry)
        return result
