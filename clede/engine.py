"""The simulation engine: command parsing, state changes and inspection (FR-1.1).

Engine.execute(line) runs one command and returns an Outcome: the event
number, the result lines, and the kind of audit entry written. Every
non-blank command is one event; events are numbered 1, 2, 3, ... so the
same input always yields the same numbered output. A rejected command
changes nothing, prints ERROR, and is still logged.

State lives in our own structures:
  graph        CampusGraph   adjacency lists + Dijkstra       (FR-4.1, B-2)
  packages     AVLTree, or BinarySearchTree with --bst         (FR-2.1, B-1)
  roster       VehicleRoster singly linked list                (FR-2.2)
  dispatcher   RoutineQueue + EmergencyQueue + selection       (FR-3.x)
  requests     AVLTree request ID -> Request (lookup by ID)
  arrivals     array of every Request in arrival order (raw storage)
  log          AuditLog doubly linked list                     (FR-5.1)
"""
from __future__ import annotations

import re

from .bonus.loading import MAX_CAPACITY, LoadItem, plan_load
from .bonus.windows import ServiceWindow, select_windows
from .dispatcher import Dispatcher
from .errors import (CledeError, DuplicateIdError, EmptyStructureError, IllegalStateError,
                     InvalidInputError, MapFrozenError, UnknownIdError)
from .models import (ASSIGNED, AVAILABLE, BUSY, CANCELLED, COMPLETED, EMERGENCY, PENDING,
                     ROUTINE, Package, Request, Vehicle, route_text)
from .structures.audit_log import AuditLog
from .structures.bst import AVLTree, BinarySearchTree
from .structures.graph import CampusGraph
from .structures.vehicle_list import VehicleRoster

ID_RULE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}")
INT_RULE = re.compile(r"-?[0-9]+")
MAX_DIGITS = 15

CAPABILITIES = {"ROUTINE": (True, False), "EMERGENCY": (False, True), "BOTH": (True, True)}

HELP_TEXT = """\
Map (static once initialized):
  VERTEX <name> [<name> ...]               add buildings or intersections
  ROAD <a> <b> <time>                      add a two-way road, time an integer >= 0
  FREEZE                                   end map setup (VEHICLE, PACKAGE, ROUTINE
                                           and EMERGENCY also freeze the map)
Vehicles and packages:
  VEHICLE <id> <vertex> ROUTINE|EMERGENCY|BOTH
  PACKAGE <id> <destination> [<weight> <value>]
  REMOVE VEHICLE <id>                      only an available vehicle
  REMOVE PACKAGE <id>                      not while a pending/assigned request uses it
  FIND VEHICLE <id> | FIND PACKAGE <id>
Requests:
  ROUTINE <request id> <package id>        delivery to the package's destination
  EMERGENCY <request id> <vertex> <urgency 1-5>
  DISPATCH                                 assign one pending request to one vehicle
  COMPLETE <request id>                    finish an assigned request
  CANCEL <request id>                      cancel a pending request
Inspection:
  ROUTE <from> <to>                        shortest route and travel time
  SHOW REQUESTS | SHOW REQUEST <id> | SHOW VEHICLES | SHOW PACKAGES
  SHOW TREE | SHOW QUEUES | SHOW MAP | SHOW LOG [LAST <n>]
  VERIFY                                   check that all structures agree
Bonus:
  CLOSE <a> <b> | REOPEN <a> <b>           B-2 road closures
  LOAD <vehicle> <capacity>                B-3 0/1 loading plan for one van
  WINDOWS <vehicle> <id>:<start>:<end> ... B-4 non-overlapping service windows
Other: HELP; QUIT or EXIT stops reading input. Text after # is a comment."""


def strip_comment(line):
    """The command part of an input line: text before any '#', trimmed."""
    return line.split("#", 1)[0].strip()


def quote(token):
    """Show a user-supplied token safely (ASCII only, at most 40 characters)."""
    text = ascii(token)
    return text if len(text) <= 40 else text[:37] + "..."


def plural(count, one, many):
    return f"{count} {one if count == 1 else many}"


def table(rows, indent="  "):
    """Format rows of strings as left-aligned columns."""
    widths = [0] * len(rows[0])
    for row in rows:
        for i, cell in enumerate(row):
            if len(cell) > widths[i]:
                widths[i] = len(cell)
    lines = []
    for row in rows:
        cells = [row[i].ljust(widths[i]) for i in range(len(row))]
        lines.append((indent + "  ".join(cells)).rstrip())
    return lines


class Outcome:
    """What one command produced."""

    __slots__ = ("event", "command", "kind", "lines")

    def __init__(self, event, command, kind, lines):
        self.event = event
        self.command = command
        self.kind = kind        # the audit entry kind; ERROR if rejected
        self.lines = lines

    @property
    def ok(self):
        return self.kind != "ERROR"


class _Result:
    __slots__ = ("kind", "lines", "text")

    def __init__(self, kind, lines, text=None):
        self.kind = kind
        self.lines = lines
        self.text = text        # audit text; None means "the command itself"


class Engine:
    def __init__(self, balanced_index=True):
        self.graph = CampusGraph()
        self.packages = AVLTree() if balanced_index else BinarySearchTree()
        self.roster = VehicleRoster()
        self.dispatcher = Dispatcher(self.graph, self.roster)
        self.requests = AVLTree()
        self.arrivals = []
        self.log = AuditLog()
        self.event = 0
        self.frozen_at = None
        self._commands = {
            "VERTEX": self._vertex, "ROAD": self._road, "FREEZE": self._freeze,
            "VEHICLE": self._vehicle, "PACKAGE": self._package,
            "ROUTINE": self._routine, "EMERGENCY": self._emergency,
            "DISPATCH": self._dispatch, "COMPLETE": self._complete, "CANCEL": self._cancel,
            "REMOVE": self._remove, "FIND": self._find, "ROUTE": self._route,
            "SHOW": self._show, "VERIFY": self._verify, "HELP": self._help,
            "CLOSE": self._close, "REOPEN": self._reopen,
            "LOAD": self._load, "WINDOWS": self._windows,
        }

    # ----- the event loop step --------------------------------------------------

    def execute(self, line):
        """Run one input line. Returns an Outcome, or None for a blank/comment line."""
        tokens = strip_comment(line).split()
        if not tokens:
            return None
        command = " ".join(tokens)
        self.event += 1
        try:
            handler = self._commands.get(tokens[0].upper())
            if handler is None:
                raise InvalidInputError(f"unknown command {quote(tokens[0])}; type HELP for the list")
            result = handler(tokens[1:])
            if result.text is None:
                result.text = command
        except CledeError as exc:
            result = _Result("ERROR", [f"ERROR: {exc}"], f"{command}: {exc}")
        except Exception as exc:  # last-resort guard: report, never crash
            message = f"internal error ({type(exc).__name__}: {exc})"
            result = _Result("ERROR", [f"ERROR: {message}"], f"{command}: {message}")
        self.log.append(self.event, result.kind, result.text)
        return Outcome(self.event, command, result.kind, result.lines)

    # ----- argument helpers ---------------------------------------------------------

    @staticmethod
    def _arity(args, count, usage):
        if len(args) != count:
            raise InvalidInputError(f"usage: {usage}")

    @staticmethod
    def _check_id(token, what):
        if not ID_RULE.fullmatch(token):
            raise InvalidInputError(
                f"invalid {what} {quote(token)}: use 1-32 letters, digits, '_', '-' or '.', "
                f"starting with a letter or digit")
        return token

    @staticmethod
    def _int(token, what):
        if not INT_RULE.fullmatch(token):
            raise InvalidInputError(f"{what} must be an integer, not {quote(token)}")
        if len(token.lstrip("-")) > MAX_DIGITS:
            raise InvalidInputError(f"{what} {quote(token)} has more than {MAX_DIGITS} digits")
        return int(token)

    def _vertex_name(self, token):
        self._check_id(token, "vertex name")
        if not self.graph.has_vertex(token):
            raise UnknownIdError(f"unknown vertex {token}")
        return token

    def _request(self, token):
        self._check_id(token, "request ID")
        request = self.requests.find(token)
        if request is None:
            raise UnknownIdError(f"unknown request {token}")
        return request

    def _check_map_open(self):
        if self.graph.frozen:
            raise MapFrozenError(f"the map is static: it was frozen at event #{self.frozen_at}, "
                                 f"so VERTEX and ROAD are no longer accepted")

    def _freeze_map(self, lines):
        if not self.graph.frozen:
            self.graph.freeze()
            self.frozen_at = self.event
            lines.append(f"map frozen: {plural(self.graph.vertex_count, 'vertex', 'vertices')}, "
                         f"{plural(self.graph.road_count, 'road', 'roads')} (static from now on)")

    # ----- map -----------------------------------------------------------------------

    def _vertex(self, args):
        if not args:
            raise InvalidInputError("usage: VERTEX <name> [<name> ...]")
        self._check_map_open()
        for i, name in enumerate(args):
            self._check_id(name, "vertex name")
            if self.graph.has_vertex(name):
                raise DuplicateIdError(f"duplicate vertex {name}")
            for j in range(i):
                if args[j] == name:
                    raise DuplicateIdError(f"vertex {name} is listed twice")
        for name in args:
            self.graph.add_vertex(name)
        noun = "vertex" if len(args) == 1 else "vertices"
        return _Result("CMD", [f"OK: added {noun} {', '.join(args)}"])

    def _road(self, args):
        self._arity(args, 3, "ROAD <a> <b> <time>")
        self._check_map_open()
        a, b = args[0], args[1]
        self._vertex_name(a)
        self._vertex_name(b)
        weight = self._int(args[2], "travel time")
        road = self.graph.add_road(a, b, weight)
        return _Result("CMD", [f"OK: road {road.label()}, travel time {weight}"])

    def _freeze(self, args):
        self._arity(args, 0, "FREEZE")
        if self.graph.frozen:
            return _Result("CMD", [f"OK: map already frozen at event #{self.frozen_at}"])
        if self.graph.vertex_count == 0:
            raise IllegalStateError("cannot freeze an empty map; add vertices first")
        lines = []
        self._freeze_map(lines)
        return _Result("CMD", ["OK: " + lines[0]])

    # ----- vehicles and packages ----------------------------------------------------

    def _vehicle(self, args):
        self._arity(args, 3, "VEHICLE <id> <vertex> ROUTINE|EMERGENCY|BOTH")
        vehicle_id = self._check_id(args[0], "vehicle ID")
        if self.roster.find(vehicle_id) is not None:
            raise DuplicateIdError(f"duplicate vehicle ID {vehicle_id}")
        location = self._vertex_name(args[1])
        flags = CAPABILITIES.get(args[2].upper())
        if flags is None:
            raise InvalidInputError(f"capability must be ROUTINE, EMERGENCY or BOTH, not {quote(args[2])}")
        vehicle = Vehicle(vehicle_id, location, flags[0], flags[1])
        self.roster.insert(vehicle)
        lines = [f"OK: vehicle {vehicle_id} at {location}, can do {vehicle.capabilities()}, available"]
        self._freeze_map(lines)
        return _Result("CMD", lines)

    def _package(self, args):
        if len(args) not in (2, 4):
            raise InvalidInputError("usage: PACKAGE <id> <destination> [<weight> <value>]")
        package_id = self._check_id(args[0], "package ID")
        if self.packages.find(package_id) is not None:
            raise DuplicateIdError(f"duplicate package ID {package_id}")
        destination = self._vertex_name(args[1])
        weight, value = 1, 1
        if len(args) == 4:
            weight = self._int(args[2], "weight")
            value = self._int(args[3], "value")
            if weight < 1:
                raise InvalidInputError(f"weight must be at least 1, not {weight}")
            if value < 0:
                raise InvalidInputError(f"value must not be negative, not {value}")
        rotations = self.packages.insert(package_id, Package(package_id, destination, weight, value))
        lines = [f"OK: package {package_id} -> {destination} (weight {weight}, value {value})"]
        for rotation in rotations:
            lines.append(f"  AVL rebalance: {rotation}")
        self._freeze_map(lines)
        return _Result("CMD", lines)

    def _remove(self, args):
        usage = "REMOVE VEHICLE <id> | REMOVE PACKAGE <id>"
        self._arity(args, 2, usage)
        what = args[0].upper()
        if what == "VEHICLE":
            return self._remove_vehicle(args[1])
        if what == "PACKAGE":
            return self._remove_package(args[1])
        raise InvalidInputError(f"usage: {usage}")

    def _remove_vehicle(self, token):
        vehicle_id = self._check_id(token, "vehicle ID")
        if self.roster.is_empty():
            raise EmptyStructureError("the vehicle roster is empty; nothing to remove")
        vehicle = self.roster.find(vehicle_id)
        if vehicle is None:
            raise UnknownIdError(f"unknown vehicle {vehicle_id}")
        if vehicle.state == BUSY:
            raise IllegalStateError(f"cannot remove {vehicle_id}: it is busy with {vehicle.task}")
        self.roster.remove(vehicle_id)
        return _Result("CMD", [f"OK: vehicle {vehicle_id} removed ({len(self.roster)} left)"])

    def _remove_package(self, token):
        package_id = self._check_id(token, "package ID")
        if self.packages.is_empty():
            raise EmptyStructureError("the package index is empty; nothing to delete")
        package = self.packages.find(package_id)
        if package is None:
            raise UnknownIdError(f"unknown package {package_id}")
        if package.active_request is not None:
            request = self.requests.find(package.active_request)
            raise IllegalStateError(f"cannot delete package {package_id}: {request.state} "
                                    f"request {request.request_id} refers to it")
        report = self.packages.delete(package_id)
        lines = [f"OK: package {package_id} deleted ({report.describe()})"]
        for rotation in report.rotations:
            lines.append(f"  AVL rebalance: {rotation}")
        return _Result("CMD", lines)

    def _find(self, args):
        usage = "FIND VEHICLE <id> | FIND PACKAGE <id>"
        self._arity(args, 2, usage)
        what = args[0].upper()
        if what == "VEHICLE":
            vehicle_id = self._check_id(args[1], "vehicle ID")
            vehicle = self.roster.find(vehicle_id)
            if vehicle is None:
                return _Result("QUERY", [f"NOT FOUND: no vehicle {vehicle_id}"])
            return _Result("QUERY", [f"FOUND: vehicle {self._vehicle_text(vehicle)}"])
        if what == "PACKAGE":
            package_id = self._check_id(args[1], "package ID")
            visited, found = self.packages.search_path(package_id)
            path = " -> ".join(visited) if visited else "(empty index)"
            if not found:
                return _Result("QUERY", [f"NOT FOUND: no package {package_id}", f"  search path: {path}"])
            package = self.packages.find(package_id)
            return _Result("QUERY", [
                f"FOUND: package {package_id} -> {package.destination} (weight {package.weight}, "
                f"value {package.value}), {package.status()}",
                f"  search path: {path}"])
        raise InvalidInputError(f"usage: {usage}")

    # ----- requests ------------------------------------------------------------------

    def _new_request_id(self, token):
        request_id = self._check_id(token, "request ID")
        if self.requests.find(request_id) is not None:
            raise DuplicateIdError(f"duplicate request ID {request_id}")
        return request_id

    def _register(self, request):
        self.requests.insert(request.request_id, request)
        self.arrivals.append(request)
        self.dispatcher.add_pending(request)

    def _routine(self, args):
        self._arity(args, 2, "ROUTINE <request id> <package id>")
        request_id = self._new_request_id(args[0])
        package_id = self._check_id(args[1], "package ID")
        package = self.packages.find(package_id)
        if package is None:
            raise UnknownIdError(f"unknown package {package_id}")
        if package.active_request is not None:
            raise IllegalStateError(f"package {package_id} already has active request {package.active_request}")
        if package.delivered_by is not None:
            raise IllegalStateError(f"package {package_id} was already delivered by {package.delivered_by}")
        request = Request(request_id, ROUTINE, package.destination, len(self.arrivals) + 1,
                          package_id=package_id)
        self._register(request)
        package.active_request = request_id
        lines = [f"OK: routine request {request_id} for package {package_id} -> {request.destination}, "
                 f"arrival {request.arrival}, pending"]
        self._freeze_map(lines)
        return _Result("CMD", lines)

    def _emergency(self, args):
        self._arity(args, 3, "EMERGENCY <request id> <vertex> <urgency 1-5>")
        request_id = self._new_request_id(args[0])
        destination = self._vertex_name(args[1])
        urgency = self._int(args[2], "urgency")
        if urgency < 1 or urgency > 5:
            raise InvalidInputError(f"urgency must be from 1 (lowest) to 5 (highest), not {urgency}")
        request = Request(request_id, EMERGENCY, destination, len(self.arrivals) + 1, urgency=urgency)
        self._register(request)
        lines = [f"OK: emergency request {request_id} at {destination}, urgency {urgency}, "
                 f"arrival {request.arrival}, pending"]
        self._freeze_map(lines)
        return _Result("CMD", lines)

    def _dispatch(self, args):
        self._arity(args, 0, "DISPATCH")
        result = self.dispatcher.dispatch()
        lines = []
        if result.assigned:
            request, vehicle = result.request, result.vehicle
            start = vehicle.location
            self.roster.update_status(vehicle.vehicle_id, BUSY)
            vehicle.task = request.request_id
            request.state = ASSIGNED
            request.vehicle_id = vehicle.vehicle_id
            request.route = result.route
            request.cost = result.cost
            route = route_text(result.route)
            lines.append(f"DISPATCHED: {request.request_id} ({request.label()}) -> {vehicle.vehicle_id} at {start}")
            lines.append(f"  route {route}, cost {result.cost}")
            text = f"{request.request_id} -> {vehicle.vehicle_id}, route {route}, cost {result.cost}"
        else:
            lines.append(f"NO ASSIGNMENT POSSIBLE: {result.reason}")
            text = f"no assignment possible: {result.reason}"
        for request, why in result.bypassed:
            lines.append(f"  bypassed {request.request_id} ({request.label()}): {why}; stays pending")
        return _Result("DISPATCH", lines, text)

    def _complete(self, args):
        self._arity(args, 1, "COMPLETE <request id>")
        request = self._request(args[0])
        if request.state != ASSIGNED:
            raise IllegalStateError(f"cannot complete {request.request_id}: it is {request.state}; "
                                    f"only an assigned request can be completed")
        vehicle = self.roster.update_status(request.vehicle_id, AVAILABLE)
        vehicle.task = None
        vehicle.location = request.destination
        request.state = COMPLETED
        if request.kind == ROUTINE:
            package = self.packages.find(request.package_id)
            package.active_request = None
            package.delivered_by = request.request_id
        text = (f"{request.request_id} by {vehicle.vehicle_id}; "
                f"{vehicle.vehicle_id} is available at {vehicle.location}")
        return _Result("COMPLETE", [f"COMPLETED: {text}"], text)

    def _cancel(self, args):
        self._arity(args, 1, "CANCEL <request id>")
        request = self._request(args[0])
        if request.state != PENDING:
            raise IllegalStateError(f"cannot cancel {request.request_id}: it is {request.state}; "
                                    f"only a pending request can be cancelled")
        self.dispatcher.cancel(request)
        request.state = CANCELLED
        if request.kind == ROUTINE:
            self.packages.find(request.package_id).active_request = None
        text = f"{request.request_id} ({request.label()}), was pending"
        return _Result("CANCEL", [f"CANCELLED: {text}"], text)

    # ----- routing and road closures ------------------------------------------------

    def _route(self, args):
        self._arity(args, 2, "ROUTE <from> <to>")
        source = self._vertex_name(args[0])
        target = self._vertex_name(args[1])
        path, cost = self.graph.shortest_path(source, target)
        if path is None:
            return _Result("QUERY", [f"ROUTE {source} -> {target}: unreachable"])
        return _Result("QUERY", [f"ROUTE {source} -> {target}: {route_text(path)}, cost {cost}"])

    def _set_road(self, args, is_open):
        word = "REOPEN" if is_open else "CLOSE"
        self._arity(args, 2, f"{word} <a> <b>")
        a = self._vertex_name(args[0])
        b = self._vertex_name(args[1])
        road = self.graph.set_road_open(a, b, is_open)
        state = "open again" if is_open else "closed"
        lines = [f"OK: road {road.label()} (travel time {road.weight}) is {state}; "
                 f"routes are recomputed on demand"]
        return _Result("CMD", lines)

    def _close(self, args):
        return self._set_road(args, False)

    def _reopen(self, args):
        return self._set_road(args, True)

    # ----- bonus planners ----------------------------------------------------------

    def _load(self, args):
        self._arity(args, 2, "LOAD <vehicle> <capacity>")
        vehicle_id = self._check_id(args[0], "vehicle ID")
        if self.roster.find(vehicle_id) is None:
            raise UnknownIdError(f"unknown vehicle {vehicle_id}")
        capacity = self._int(args[1], "capacity")
        if capacity < 0 or capacity > MAX_CAPACITY:
            raise InvalidInputError(f"capacity must be from 0 to {MAX_CAPACITY}, not {capacity}")
        items = []
        for package in self.packages.values():  # ascending ID order
            if package.delivered_by is not None:
                continue
            if package.active_request is not None:
                if self.requests.find(package.active_request).state == ASSIGNED:
                    continue  # already on another vehicle's trip
            items.append(LoadItem(package.package_id, package.weight, package.value))
        plan = plan_load(items, capacity)
        head = f"LOAD PLAN for {vehicle_id}, capacity {capacity}: "
        if not items:
            return _Result("QUERY", [head + "no waiting packages to load"])
        chosen = ", ".join(item.item_id for item in plan.chosen) if plan.chosen else "nothing fits"
        lines = [head + f"{chosen} (weight {plan.total_weight} of {capacity}, value {plan.total_value})",
                 "  candidates: " + ", ".join(f"{item.item_id} (w {item.weight}, v {item.value})"
                                             for item in items)]
        return _Result("QUERY", lines)

    def _windows(self, args):
        usage = "WINDOWS <vehicle> <id>:<start>:<end> ..."
        if not args:
            raise InvalidInputError(f"usage: {usage}")
        vehicle_id = self._check_id(args[0], "vehicle ID")
        if self.roster.find(vehicle_id) is None:
            raise UnknownIdError(f"unknown vehicle {vehicle_id}")
        windows = []
        for token in args[1:]:
            parts = token.split(":")
            if len(parts) != 3:
                raise InvalidInputError(f"window {quote(token)} is not <id>:<start>:<end>")
            window_id = self._check_id(parts[0], "window ID")
            start = self._int(parts[1], f"start of {window_id}")
            end = self._int(parts[2], f"end of {window_id}")
            windows.append(ServiceWindow(window_id, start, end))
        plan = select_windows(windows)
        chosen = " ".join(window.text() for window in plan.chosen) or "none"
        lines = [f"WINDOWS for {vehicle_id}: {len(plan.chosen)} of {len(windows)} selected: {chosen}"]
        for window, _, note in plan.steps:
            lines.append(f"  {window.text()}: {note}")
        return _Result("QUERY", lines)

    # ----- inspection ------------------------------------------------------------------

    def _help(self, args):
        self._arity(args, 0, "HELP")
        return _Result("QUERY", HELP_TEXT.splitlines())

    def _vehicle_text(self, vehicle):
        task = f" with {vehicle.task}" if vehicle.task is not None else ""
        return f"{vehicle.vehicle_id} at {vehicle.location}, can do {vehicle.capabilities()}, {vehicle.state}{task}"

    def _show(self, args):
        usage = ("SHOW REQUESTS | SHOW REQUEST <id> | SHOW VEHICLES | SHOW PACKAGES | "
                 "SHOW TREE | SHOW QUEUES | SHOW MAP | SHOW LOG [LAST <n>]")
        if not args:
            raise InvalidInputError(f"usage: {usage}")
        what = args[0].upper()
        rest = args[1:]
        if what == "REQUEST":
            self._arity(rest, 1, "SHOW REQUEST <id>")
            return _Result("QUERY", self._request_details(self._request(rest[0])))
        if what == "LOG":
            return _Result("QUERY", self._show_log(rest))
        shows = {"REQUESTS": self._show_requests, "VEHICLES": self._show_vehicles,
                 "PACKAGES": self._show_packages, "TREE": self._show_tree,
                 "QUEUES": self._show_queues, "MAP": self._show_map}
        show = shows.get(what)
        if show is None or rest:
            raise InvalidInputError(f"usage: {usage}")
        return _Result("QUERY", show())

    def _request_details(self, request):
        lines = [f"request {request.request_id}: {request.kind}, destination {request.destination}, "
                 f"arrival {request.arrival}, state {request.state}"]
        if request.kind == ROUTINE:
            lines.append(f"  package {request.package_id}")
        else:
            lines.append(f"  urgency {request.urgency}")
        if request.vehicle_id is not None:
            lines.append(f"  vehicle {request.vehicle_id}, route {route_text(request.route)}, cost {request.cost}")
        return lines

    def _show_requests(self):
        if not self.arrivals:
            return ["requests: none"]
        rows = [["ID", "TYPE", "DEST", "ARRIVAL", "STATE", "DETAILS"]]
        for request in self.arrivals:
            details = (f"package {request.package_id}" if request.kind == ROUTINE
                       else f"urgency {request.urgency}")
            if request.vehicle_id is not None:
                details += f"; {request.vehicle_id} via {route_text(request.route)}, cost {request.cost}"
            rows.append([request.request_id, request.kind, request.destination,
                         str(request.arrival), request.state, details])
        return [f"requests: {len(self.arrivals)}, in arrival order"] + table(rows)

    def _show_vehicles(self):
        if self.roster.is_empty():
            return ["vehicles: none"]
        rows = [["ID", "AT", "CAN DO", "STATE", "TASK"]]
        for vehicle in self.roster:
            rows.append([vehicle.vehicle_id, vehicle.location, vehicle.capabilities(),
                         vehicle.state, vehicle.task if vehicle.task is not None else "-"])
        return [f"vehicles: {len(self.roster)}, in roster (linked list) order"] + table(rows)

    def _show_packages(self):
        if self.packages.is_empty():
            return ["packages: none"]
        rows = [["ID", "DEST", "WEIGHT", "VALUE", "STATUS"]]
        for package in self.packages.values():
            rows.append([package.package_id, package.destination, str(package.weight),
                         str(package.value), package.status()])
        return [f"packages: {len(self.packages)}, in-order walk of the {self.packages.kind}"] + table(rows)

    def _show_tree(self):
        header = (f"package index: {self.packages.kind}, {len(self.packages)} packages, "
                  f"height {self.packages.height()}")
        return [header] + ["  " + line for line in self.packages.render()]

    def _show_queues(self):
        routine = [f"{r.request_id} (arrival {r.arrival}, {r.package_id} -> {r.destination})"
                   for r in self.dispatcher.routine]
        ordered = [f"{r.request_id} (urgency {r.urgency}, arrival {r.arrival}, at {r.destination})"
                   for r in self.dispatcher.emergency.in_priority_order()]
        array = [r.request_id for r in self.dispatcher.emergency.array()]
        return [
            f"routine queue, front to back ({len(routine)}): " + (", ".join(routine) or "empty"),
            f"emergency heap, in priority order ({len(ordered)}): " + (", ".join(ordered) or "empty"),
            "emergency heap array, index 0 = root: [" + ", ".join(array) + "]",
        ]

    def _show_map(self):
        state = "frozen" if self.graph.frozen else "still being built"
        lines = [f"map: {plural(self.graph.vertex_count, 'vertex', 'vertices')}, "
                 f"{plural(self.graph.road_count, 'road', 'roads')}, {state}"]
        for name in self.graph.vertex_names():
            parts = [f"{other} ({weight}{'' if is_open else ', closed'})"
                     for other, weight, is_open in self.graph.neighbours(name)]
            lines.append(f"  {name}: " + (", ".join(parts) if parts else "no roads"))
        closed = [road.label() for road in self.graph.roads() if not road.is_open]
        lines.append("closed roads: " + (", ".join(closed) if closed else "none"))
        return lines

    def _show_log(self, rest):
        if not rest:
            entries = list(self.log)
            return [f"audit log: {len(entries)} entries, oldest first"] + ["  " + str(e) for e in entries]
        if len(rest) == 2 and rest[0].upper() == "LAST":
            count = self._int(rest[1], "LAST count")
            if count < 1:
                raise InvalidInputError(f"LAST count must be at least 1, not {count}")
            entries = self.log.last(count)
            return ([f"audit log: last {len(entries)} of {len(self.log)} entries, newest first"]
                    + ["  " + str(e) for e in entries])
        raise InvalidInputError("usage: SHOW LOG [LAST <n>]")

    # ----- consistency check ------------------------------------------------------------

    def _verify(self, args):
        self._arity(args, 0, "VERIFY")
        problems = self.check_consistency()
        if problems:
            return _Result("QUERY", ["INCONSISTENT:"] + ["  " + p for p in problems],
                           f"VERIFY: {len(problems)} problems")
        return _Result("QUERY", [
            f"OK: all structures consistent ({self.packages.kind} valid, request index valid, "
            f"heap property holds, routine queue in arrival order, "
            f"vehicles, requests and packages agree)"])

    def check_consistency(self):
        """Cross-check every structure; return a list of problems (empty if none)."""
        problems = []
        if not self.packages.is_valid():
            problems.append(f"the package index breaks the {self.packages.kind} rules")
        if not self.requests.is_valid():
            problems.append("the request index breaks the AVL rules")
        if not self.dispatcher.emergency.is_valid():
            problems.append("the emergency heap property does not hold")

        queued = list(self.dispatcher.routine)
        heaped = self.dispatcher.emergency.array()
        previous = 0
        for request in queued:
            if request.kind != ROUTINE or request.state != PENDING:
                problems.append(f"{request.request_id} is in the routine queue but is a {request.state} {request.kind}")
            if request.arrival <= previous:
                problems.append("the routine queue is out of arrival order")
            previous = request.arrival
        for request in heaped:
            if request.kind != EMERGENCY or request.state != PENDING:
                problems.append(f"{request.request_id} is in the emergency heap but is a {request.state} {request.kind}")

        pending_routine = pending_emergency = 0
        for request in self.arrivals:
            if request.state == PENDING:
                where = queued if request.kind == ROUTINE else heaped
                found = False
                for other in where:
                    if other is request:
                        found = True
                if not found:
                    problems.append(f"pending {request.request_id} is missing from its queue")
                if request.kind == ROUTINE:
                    pending_routine += 1
                else:
                    pending_emergency += 1
            if request.state == ASSIGNED:
                vehicle = self.roster.find(request.vehicle_id)
                if vehicle is None or vehicle.state != BUSY or vehicle.task != request.request_id:
                    problems.append(f"assigned {request.request_id} and vehicle {request.vehicle_id} disagree")
            if request.kind == ROUTINE and request.state in (PENDING, ASSIGNED):
                package = self.packages.find(request.package_id)
                if package is None or package.active_request != request.request_id:
                    problems.append(f"{request.request_id} and package {request.package_id} disagree")
        if pending_routine != len(queued):
            problems.append(f"{pending_routine} pending routine requests but {len(queued)} queued")
        if pending_emergency != len(heaped):
            problems.append(f"{pending_emergency} pending emergencies but {len(heaped)} in the heap")

        for vehicle in self.roster:
            if not self.graph.has_vertex(vehicle.location):
                problems.append(f"vehicle {vehicle.vehicle_id} is at unknown vertex {vehicle.location}")
            if (vehicle.state == BUSY) != (vehicle.task is not None):
                problems.append(f"vehicle {vehicle.vehicle_id} state and task disagree")
            if vehicle.task is not None:
                request = self.requests.find(vehicle.task)
                if request is None or request.state != ASSIGNED or request.vehicle_id != vehicle.vehicle_id:
                    problems.append(f"vehicle {vehicle.vehicle_id} and request {vehicle.task} disagree")
        for package in self.packages.values():
            if package.active_request is not None:
                request = self.requests.find(package.active_request)
                if (request is None or request.state not in (PENDING, ASSIGNED)
                        or request.package_id != package.package_id):
                    problems.append(f"package {package.package_id} and request {package.active_request} disagree")

        previous = 0
        for entry in self.log:
            if entry.event < previous:
                problems.append("the audit log is out of order")
            previous = entry.event
        return problems
