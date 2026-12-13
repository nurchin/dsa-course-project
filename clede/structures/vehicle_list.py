"""Vehicle roster (FR-2.2): a singly linked list of vehicles.

Vehicles stay in the order they were added. Lookup, status update and
deletion walk the list from the head, which is O(n); a campus fleet is
small, and the dispatcher scans every vehicle anyway.
"""
from __future__ import annotations

from ..errors import DuplicateIdError, EmptyStructureError, InvalidInputError, UnknownIdError

VEHICLE_STATES = ("available", "busy")


class _Node:
    __slots__ = ("vehicle", "next")

    def __init__(self, vehicle):
        self.vehicle = vehicle
        self.next = None


class VehicleRoster:
    """Singly linked list with head and tail pointers, keyed by vehicle_id."""

    def __init__(self):
        self.head = None
        self.tail = None
        self._size = 0

    def __len__(self):
        return self._size

    def is_empty(self):
        return self.head is None

    def __iter__(self):
        node = self.head
        while node is not None:
            yield node.vehicle
            node = node.next

    def insert(self, vehicle):
        """Append vehicle at the tail. Raises DuplicateIdError for a used ID."""
        if self.find(vehicle.vehicle_id) is not None:
            raise DuplicateIdError(f"duplicate vehicle ID {vehicle.vehicle_id}")
        node = _Node(vehicle)
        if self.tail is None:
            self.head = self.tail = node
        else:
            self.tail.next = node
            self.tail = node
        self._size += 1

    def find(self, vehicle_id):
        """Return the vehicle with this ID, or None."""
        node = self.head
        while node is not None:
            if node.vehicle.vehicle_id == vehicle_id:
                return node.vehicle
            node = node.next
        return None

    def update_status(self, vehicle_id, state):
        """Set a vehicle's state to "available" or "busy" and return it."""
        if state not in VEHICLE_STATES:
            raise InvalidInputError(f"vehicle state must be available or busy, not {state}")
        vehicle = self.find(vehicle_id)
        if vehicle is None:
            raise UnknownIdError(f"unknown vehicle {vehicle_id}")
        vehicle.state = state
        return vehicle

    def remove(self, vehicle_id):
        """Unlink and return the vehicle with this ID."""
        if self.head is None:
            raise EmptyStructureError("the vehicle roster is empty")
        previous = None
        node = self.head
        while node is not None and node.vehicle.vehicle_id != vehicle_id:
            previous = node
            node = node.next
        if node is None:
            raise UnknownIdError(f"unknown vehicle {vehicle_id}")
        if previous is None:
            self.head = node.next
        else:
            previous.next = node.next
        if node is self.tail:
            self.tail = previous
        self._size -= 1
        return node.vehicle
