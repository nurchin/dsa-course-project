"""Campus map (FR-4.1): an adjacency-list graph with Dijkstra routing.

Vertices live in an array, each with a singly linked list of edge nodes.
A road is two-way: it is stored once as a Road object and referenced by
one edge node in each endpoint's list, so closing it (bonus B-2) closes
both directions at once. Vertex names map to array indexes through an AVL
tree, so lookup by name is O(log V).

Travel times are integers >= 0; negative times are rejected. After
freeze() no vertex or road can be added (the required map is static);
closing and reopening roads only toggles Road.is_open.

Dijkstra uses our own BinaryHeap with (distance, vertex index) entries and
lazy deletion. Ties are deterministic: of two vertices at equal distance
the one added to the map first is settled first, and a distance is only
replaced by a strictly smaller one.
"""
from __future__ import annotations

from ..errors import (DuplicateIdError, IllegalStateError, InvalidInputError,
                      MapFrozenError, UnknownIdError)
from .binary_heap import BinaryHeap
from .bst import AVLTree


class Road:
    __slots__ = ("a", "b", "weight", "is_open")

    def __init__(self, a, b, weight):
        self.a = a  # vertex names, as given in the ROAD command
        self.b = b
        self.weight = weight
        self.is_open = True

    def label(self):
        return f"{self.a}-{self.b}"


class _EdgeNode:
    __slots__ = ("target", "road", "next")

    def __init__(self, target, road):
        self.target = target  # index of the vertex at the other end
        self.road = road
        self.next = None


class _Vertex:
    __slots__ = ("name", "index", "first_edge", "last_edge")

    def __init__(self, name, index):
        self.name = name
        self.index = index
        self.first_edge = None
        self.last_edge = None


class ShortestPaths:
    """Result of one Dijkstra run: distances and predecessors from a source."""

    def __init__(self, graph, source, dist, prev):
        self._graph = graph
        self.source = source
        self._dist = dist
        self._prev = prev

    def cost_to(self, name):
        """Shortest travel time to name, or None if it is unreachable."""
        return self._dist[self._graph.index_of(name)]

    def path_to(self, name):
        """Vertex names from the source to name, or None if unreachable."""
        index = self._graph.index_of(name)
        if self._dist[index] is None:
            return None
        reversed_path = []
        while index != -1:
            reversed_path.append(self._graph.name_of(index))
            index = self._prev[index]
        path = []
        for i in range(len(reversed_path) - 1, -1, -1):
            path.append(reversed_path[i])
        return path


class CampusGraph:
    def __init__(self):
        self._vertices = []        # raw array of _Vertex, by index
        self._index = AVLTree()    # vertex name -> index
        self._roads = []           # raw array of Road, in the order added
        self.frozen = False

    # ----- building the map --------------------------------------------------

    def add_vertex(self, name):
        if self.frozen:
            raise MapFrozenError("the map is static after initialization; no vertex can be added")
        if self._index.find(name) is not None:
            raise DuplicateIdError(f"duplicate vertex {name}")
        index = len(self._vertices)
        self._vertices.append(_Vertex(name, index))
        self._index.insert(name, index)
        return index

    def add_road(self, a, b, weight):
        """Add a two-way road a-b with the given travel time."""
        if self.frozen:
            raise MapFrozenError("the map is static after initialization; no road can be added")
        ia = self.index_of(a)
        ib = self.index_of(b)
        if ia == ib:
            raise InvalidInputError(f"road {a}-{b} would connect a vertex to itself")
        if weight < 0:
            raise InvalidInputError(f"negative travel time {weight} rejected for road {a}-{b}")
        if self._find_edge(ia, ib) is not None:
            raise DuplicateIdError(f"duplicate road {a}-{b}")
        road = Road(a, b, weight)
        self._link(ia, ib, road)
        self._link(ib, ia, road)
        self._roads.append(road)
        return road

    def freeze(self):
        self.frozen = True

    def _link(self, source, target, road):
        node = _EdgeNode(target, road)
        vertex = self._vertices[source]
        if vertex.last_edge is None:
            vertex.first_edge = vertex.last_edge = node
        else:
            vertex.last_edge.next = node
            vertex.last_edge = node

    def _find_edge(self, source, target):
        edge = self._vertices[source].first_edge
        while edge is not None:
            if edge.target == target:
                return edge
            edge = edge.next
        return None

    # ----- lookups ------------------------------------------------------------

    @property
    def vertex_count(self):
        return len(self._vertices)

    @property
    def road_count(self):
        return len(self._roads)

    def has_vertex(self, name):
        return self._index.find(name) is not None

    def index_of(self, name):
        index = self._index.find(name)
        if index is None:
            raise UnknownIdError(f"unknown vertex {name}")
        return index

    def name_of(self, index):
        return self._vertices[index].name

    def vertex_names(self):
        return [vertex.name for vertex in self._vertices]

    def roads(self):
        return list(self._roads)

    def find_road(self, a, b):
        edge = self._find_edge(self.index_of(a), self.index_of(b))
        return edge.road if edge is not None else None

    def neighbours(self, name):
        """(neighbour name, travel time, open?) for each road at name, in order added."""
        result = []
        edge = self._vertices[self.index_of(name)].first_edge
        while edge is not None:
            result.append((self._vertices[edge.target].name, edge.road.weight, edge.road.is_open))
            edge = edge.next
        return result

    # ----- road closures (bonus B-2) ------------------------------------------

    def set_road_open(self, a, b, is_open):
        """Close (is_open=False) or reopen (True) the road a-b; return it."""
        road = self.find_road(a, b)
        if road is None:
            raise UnknownIdError(f"there is no road between {a} and {b}")
        if road.is_open == is_open:
            raise IllegalStateError(f"road {road.label()} is already {'open' if is_open else 'closed'}")
        road.is_open = is_open
        return road

    # ----- routing --------------------------------------------------------------

    def shortest_paths(self, source):
        """Dijkstra from the vertex named source over the open roads."""
        start = self.index_of(source)
        count = len(self._vertices)
        dist = [None] * count   # None means "not reached (yet)"
        prev = [-1] * count
        settled = [False] * count
        dist[start] = 0
        heap = BinaryHeap(name="Dijkstra frontier")
        heap.push((0, start))
        while not heap.is_empty():
            distance, u = heap.pop()
            if settled[u]:
                continue  # a stale entry: u was settled with a shorter distance
            settled[u] = True
            edge = self._vertices[u].first_edge
            while edge is not None:
                road = edge.road
                v = edge.target
                if road.is_open and not settled[v]:
                    candidate = distance + road.weight
                    if dist[v] is None or candidate < dist[v]:
                        dist[v] = candidate
                        prev[v] = u
                        heap.push((candidate, v))
                edge = edge.next
        return ShortestPaths(self, start, dist, prev)

    def shortest_path(self, source, target):
        """(path as a list of names, total cost), or (None, None) if unreachable."""
        self.index_of(target)  # reject an unknown target before running Dijkstra
        paths = self.shortest_paths(source)
        cost = paths.cost_to(target)
        if cost is None:
            return None, None
        return paths.path_to(target), cost
