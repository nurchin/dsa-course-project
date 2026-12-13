"""Integrated dispatcher (FR-3.3).

It owns the two pending structures:
  routine requests   -> RoutineQueue  (FIFO, arrival order)
  emergency requests -> EmergencyQueue (binary heap: urgency, then arrival)

dispatch() picks one request and one vehicle by the Section 2 rules:

 1. Emergencies, best first. Pop them off the heap one at a time and take
    the first one that is serviceable. Every emergency popped and skipped
    is pushed back afterwards. Their (urgency, arrival) keys are unchanged
    and unique, so the heap gives them back in exactly the same order.
 2. Only if no emergency is serviceable: routine requests, front to back.
    Take the first serviceable one and unlink it from the queue; the
    requests before and after it keep their order.
 3. A request is serviceable when some available vehicle that may do its
    kind of work has a route to its destination. Among those vehicles the
    one with the lowest route cost wins; equal costs go to the smaller
    vehicle ID (string order).

Routes come from Dijkstra run from each vehicle's location. Within one
DISPATCH the result for a location is computed once and reused, so the
reported route is exactly what ROUTE <location> <destination> prints.

dispatch() only chooses and removes the request from its pending
structure; the engine then marks the request assigned and the vehicle busy.
"""
from __future__ import annotations

from .models import AVAILABLE, EMERGENCY
from .structures.binary_heap import EmergencyQueue
from .structures.fifo_queue import RoutineQueue


class DispatchResult:
    """The outcome of one DISPATCH: a choice, or the reason there is none."""

    def __init__(self):
        self.request = None
        self.vehicle = None
        self.route = None
        self.cost = None
        self.bypassed = []   # (request, reason) for each request skipped first
        self.reason = None   # set when no assignment is possible

    @property
    def assigned(self):
        return self.request is not None


class _RouteCache:
    """Dijkstra results by source vertex, for the duration of one DISPATCH."""

    def __init__(self, graph):
        self._graph = graph
        self._by_source = [None] * graph.vertex_count  # raw array, by vertex index

    def paths_from(self, vertex):
        index = self._graph.index_of(vertex)
        if self._by_source[index] is None:
            self._by_source[index] = self._graph.shortest_paths(vertex)
        return self._by_source[index]


class Dispatcher:
    def __init__(self, graph, roster):
        self.graph = graph
        self.roster = roster
        self.routine = RoutineQueue()
        self.emergency = EmergencyQueue()

    def pending_count(self):
        return len(self.routine) + len(self.emergency)

    def add_pending(self, request):
        if request.kind == EMERGENCY:
            self.emergency.insert(request)
        else:
            self.routine.enqueue(request)

    def cancel(self, request):
        """Take a pending request out of its queue or heap."""
        if request.kind == EMERGENCY:
            self.emergency.remove(request.request_id)
        else:
            self.routine.remove(request.request_id)

    def dispatch(self):
        result = DispatchResult()
        pending = self.pending_count()
        if pending == 0:
            result.reason = "there are no pending requests"
            return result
        routes = _RouteCache(self.graph)

        # 1. Emergencies in heap order.
        popped = []
        while not self.emergency.is_empty():
            request = self.emergency.remove_highest()
            popped.append(request)
            vehicle, route, cost, why_not = self._best_vehicle(request, routes)
            if vehicle is not None:
                result.request, result.vehicle = request, vehicle
                result.route, result.cost = route, cost
                break
            result.bypassed.append((request, why_not))
        for request in popped:
            if request is not result.request:
                self.emergency.insert(request)
        if result.assigned:
            return result

        # 2. Routine requests in FIFO order.
        for request in self.routine:
            vehicle, route, cost, why_not = self._best_vehicle(request, routes)
            if vehicle is not None:
                result.request, result.vehicle = request, vehicle
                result.route, result.cost = route, cost
                break
            result.bypassed.append((request, why_not))
        if result.assigned:
            self.routine.remove(result.request.request_id)
            return result

        if pending == 1:
            result.reason = "the only pending request is not serviceable"
        else:
            result.reason = f"none of the {pending} pending requests is serviceable"
        return result

    def _best_vehicle(self, request, routes):
        """(vehicle, route, cost, None) for the best vehicle, or a reason why none."""
        best = None
        best_cost = None
        eligible = 0
        for vehicle in self.roster:
            if vehicle.state != AVAILABLE or not vehicle.can_serve(request.kind):
                continue
            eligible += 1
            cost = routes.paths_from(vehicle.location).cost_to(request.destination)
            if cost is None:
                continue
            if (best is None or cost < best_cost
                    or (cost == best_cost and vehicle.vehicle_id < best.vehicle_id)):
                best, best_cost = vehicle, cost
        kind = "emergency" if request.kind == EMERGENCY else "routine"
        if best is None:
            if eligible == 0:
                return None, None, None, f"no available {kind}-capable vehicle"
            return None, None, None, (f"{request.destination} is unreachable from every "
                                      f"available {kind}-capable vehicle")
        route = routes.paths_from(best.location).path_to(request.destination)
        return best, route, best_cost, None
