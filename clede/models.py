"""The records the engine keeps: packages, vehicles and requests."""
from __future__ import annotations

ROUTINE = "routine"
EMERGENCY = "emergency"

PENDING = "pending"
ASSIGNED = "assigned"
COMPLETED = "completed"
CANCELLED = "cancelled"

AVAILABLE = "available"
BUSY = "busy"


def route_text(path):
    return "-".join(path)


class Package:
    __slots__ = ("package_id", "destination", "weight", "value",
                 "active_request", "delivered_by")

    def __init__(self, package_id, destination, weight=1, value=1):
        self.package_id = package_id
        self.destination = destination
        self.weight = weight            # used by LOAD (bonus B-3)
        self.value = value              # used by LOAD (bonus B-3)
        self.active_request = None      # ID of its pending or assigned request
        self.delivered_by = None        # ID of the request that delivered it

    def status(self):
        if self.delivered_by is not None:
            return f"delivered by {self.delivered_by}"
        if self.active_request is not None:
            return f"requested by {self.active_request}"
        return "waiting"


class Vehicle:
    __slots__ = ("vehicle_id", "location", "can_routine", "can_emergency", "state", "task")

    def __init__(self, vehicle_id, location, can_routine, can_emergency):
        self.vehicle_id = vehicle_id
        self.location = location        # a vertex name
        self.can_routine = can_routine
        self.can_emergency = can_emergency
        self.state = AVAILABLE
        self.task = None                # ID of the request it is serving

    def can_serve(self, kind):
        return self.can_routine if kind == ROUTINE else self.can_emergency

    def capabilities(self):
        if self.can_routine and self.can_emergency:
            return "BOTH"
        return "ROUTINE" if self.can_routine else "EMERGENCY"


class Request:
    __slots__ = ("request_id", "kind", "destination", "arrival", "state",
                 "package_id", "urgency", "vehicle_id", "route", "cost")

    def __init__(self, request_id, kind, destination, arrival, package_id=None, urgency=None):
        self.request_id = request_id
        self.kind = kind
        self.destination = destination
        self.arrival = arrival          # arrival sequence number, unique
        self.state = PENDING
        self.package_id = package_id    # routine requests only
        self.urgency = urgency          # emergency requests only, 1..5
        self.vehicle_id = None          # set by DISPATCH
        self.route = None               # list of vertex names, set by DISPATCH
        self.cost = None                # route travel time, set by DISPATCH

    def label(self):
        if self.kind == EMERGENCY:
            return f"emergency, urgency {self.urgency}"
        return f"routine, package {self.package_id}"
