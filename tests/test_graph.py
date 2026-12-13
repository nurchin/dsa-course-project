"""FR-4.1: the static graph and Dijkstra routing."""
import random
import unittest

from clede.errors import DuplicateIdError, InvalidInputError, MapFrozenError, UnknownIdError
from clede.structures.graph import CampusGraph


def reference_graph():
    graph = CampusGraph()
    for name in "ABCD":
        graph.add_vertex(name)
    for a, b, w in [("A", "B", 2), ("B", "C", 3), ("A", "C", 8), ("C", "D", 2), ("B", "D", 7)]:
        graph.add_road(a, b, w)
    return graph


class RoutingTest(unittest.TestCase):
    def test_reference_route(self):
        self.assertEqual(reference_graph().shortest_path("A", "D"), (["A", "B", "C", "D"], 7))

    def test_route_both_directions(self):
        graph = reference_graph()
        self.assertEqual(graph.shortest_path("D", "A"), (["D", "C", "B", "A"], 7))
        self.assertEqual(graph.shortest_path("A", "C"), (["A", "B", "C"], 5))

    def test_route_to_itself(self):
        self.assertEqual(reference_graph().shortest_path("B", "B"), (["B"], 0))

    def test_unreachable_destination(self):
        graph = reference_graph()
        graph.add_vertex("E")
        self.assertEqual(graph.shortest_path("A", "E"), (None, None))
        paths = graph.shortest_paths("E")
        self.assertIsNone(paths.cost_to("A"))
        self.assertIsNone(paths.path_to("A"))

    def test_zero_weight_roads(self):
        graph = CampusGraph()
        for name in "XYZ":
            graph.add_vertex(name)
        graph.add_road("X", "Y", 0)
        graph.add_road("Y", "Z", 0)
        graph.add_road("X", "Z", 1)
        self.assertEqual(graph.shortest_path("X", "Z"), (["X", "Y", "Z"], 0))

    def test_equal_cost_routes_are_deterministic(self):
        graph = CampusGraph()
        for name in "SLRT":
            graph.add_vertex(name)
        graph.add_road("S", "L", 1)
        graph.add_road("S", "R", 1)
        graph.add_road("L", "T", 1)
        graph.add_road("R", "T", 1)
        first = graph.shortest_path("S", "T")
        for _ in range(5):
            self.assertEqual(graph.shortest_path("S", "T"), first)
        self.assertEqual(first, (["S", "L", "T"], 2))  # L was added before R

    def test_matches_floyd_warshall_on_random_graphs(self):
        rng = random.Random(42)
        for _ in range(40):
            count = rng.randint(2, 9)
            names = [f"N{i}" for i in range(count)]
            graph = CampusGraph()
            for name in names:
                graph.add_vertex(name)
            inf = float("inf")
            dist = [[0 if i == j else inf for j in range(count)] for i in range(count)]
            weights = {}
            for i in range(count):
                for j in range(i + 1, count):
                    if rng.random() < 0.4:
                        w = rng.randint(0, 9)
                        graph.add_road(names[i], names[j], w)
                        dist[i][j] = dist[j][i] = w
                        weights[(i, j)] = weights[(j, i)] = w
            for k in range(count):
                for i in range(count):
                    for j in range(count):
                        if dist[i][k] + dist[k][j] < dist[i][j]:
                            dist[i][j] = dist[i][k] + dist[k][j]
            for i in range(count):
                for j in range(count):
                    path, cost = graph.shortest_path(names[i], names[j])
                    if dist[i][j] == inf:
                        self.assertIsNone(path)
                        continue
                    self.assertEqual(cost, dist[i][j])
                    # the path is real and its roads add up to the cost
                    self.assertEqual((path[0], path[-1]), (names[i], names[j]))
                    total = 0
                    for a, b in zip(path, path[1:]):
                        total += weights[(names.index(a), names.index(b))]
                    self.assertEqual(total, cost)


class MapValidationTest(unittest.TestCase):
    def test_negative_weight_rejected(self):
        graph = reference_graph()
        graph.add_vertex("E")
        with self.assertRaises(InvalidInputError):
            graph.add_road("D", "E", -1)
        self.assertIsNone(graph.find_road("D", "E"))

    def test_duplicate_road_rejected_in_either_direction(self):
        graph = reference_graph()
        with self.assertRaises(DuplicateIdError):
            graph.add_road("A", "B", 4)
        with self.assertRaises(DuplicateIdError):
            graph.add_road("B", "A", 4)
        self.assertEqual(graph.road_count, 5)

    def test_self_loop_and_unknown_vertex_rejected(self):
        graph = reference_graph()
        with self.assertRaises(InvalidInputError):
            graph.add_road("A", "A", 1)
        with self.assertRaises(UnknownIdError):
            graph.add_road("A", "Z", 1)
        with self.assertRaises(UnknownIdError):
            graph.shortest_path("A", "Z")
        with self.assertRaises(UnknownIdError):
            graph.shortest_path("Z", "A")

    def test_duplicate_vertex_rejected(self):
        graph = reference_graph()
        with self.assertRaises(DuplicateIdError):
            graph.add_vertex("A")
        self.assertEqual(graph.vertex_count, 4)

    def test_frozen_map_is_static(self):
        graph = reference_graph()
        graph.freeze()
        with self.assertRaises(MapFrozenError):
            graph.add_vertex("E")
        with self.assertRaises(MapFrozenError):
            graph.add_road("A", "D", 1)
        self.assertEqual((graph.vertex_count, graph.road_count), (4, 5))

    def test_neighbours_in_insertion_order(self):
        self.assertEqual(reference_graph().neighbours("B"),
                         [("A", 2, True), ("C", 3, True), ("D", 7, True)])


if __name__ == "__main__":
    unittest.main()
