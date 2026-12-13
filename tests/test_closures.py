"""Bonus B-2: dynamic road closures; routes are recomputed on demand."""
import unittest

from clede.errors import IllegalStateError, UnknownIdError
from tests.support import REFERENCE_MAP, engine_with
from tests.test_graph import reference_graph


class ClosureGraphTest(unittest.TestCase):
    def test_closing_changes_the_route(self):
        graph = reference_graph()
        graph.set_road_open("B", "C", False)
        self.assertEqual(graph.shortest_path("A", "D"), (["A", "B", "D"], 9))
        graph.set_road_open("B", "D", False)
        self.assertEqual(graph.shortest_path("A", "D"), (["A", "C", "D"], 10))

    def test_closing_can_make_a_destination_unreachable(self):
        graph = reference_graph()
        graph.set_road_open("C", "D", False)
        graph.set_road_open("B", "D", False)
        self.assertEqual(graph.shortest_path("A", "D"), (None, None))
        self.assertEqual(graph.shortest_path("A", "C"), (["A", "B", "C"], 5))

    def test_reopening_restores_the_route(self):
        graph = reference_graph()
        graph.set_road_open("C", "D", False)
        graph.set_road_open("B", "D", False)
        graph.set_road_open("D", "C", True)          # either name order works
        self.assertEqual(graph.shortest_path("A", "D"), (["A", "B", "C", "D"], 7))

    def test_closure_applies_in_both_directions(self):
        graph = reference_graph()
        graph.set_road_open("A", "B", False)
        self.assertEqual(graph.shortest_path("A", "B"), (["A", "C", "B"], 11))
        self.assertEqual(graph.shortest_path("B", "A"), (["B", "C", "A"], 11))

    def test_closures_work_on_a_frozen_map(self):
        graph = reference_graph()
        graph.freeze()
        graph.set_road_open("A", "B", False)
        self.assertFalse(graph.find_road("A", "B").is_open)

    def test_invalid_closures_are_rejected(self):
        graph = reference_graph()
        graph.set_road_open("A", "B", False)
        with self.assertRaises(IllegalStateError):
            graph.set_road_open("A", "B", False)
        with self.assertRaises(IllegalStateError):
            graph.set_road_open("B", "C", True)
        with self.assertRaises(UnknownIdError):
            graph.set_road_open("A", "D", False)        # no such road
        with self.assertRaises(UnknownIdError):
            graph.set_road_open("A", "Z", False)        # no such vertex


class ClosureEngineTest(unittest.TestCase):
    def test_dispatch_uses_open_roads_only(self):
        engine = engine_with(REFERENCE_MAP + "VEHICLE V1 A BOTH\nEMERGENCY E1 D 5\nCLOSE C D\nCLOSE B D")
        outcome = engine.execute("DISPATCH")
        self.assertEqual(outcome.lines[0], "NO ASSIGNMENT POSSIBLE: the only pending request is not serviceable")
        self.assertIn("unreachable", outcome.lines[1])
        engine.execute("REOPEN B D")
        outcome = engine.execute("DISPATCH")
        self.assertEqual(outcome.lines[1], "  route A-B-D, cost 9")

    def test_closing_a_road_does_not_interrupt_an_assigned_trip(self):
        engine = engine_with(REFERENCE_MAP + "VEHICLE V1 A BOTH\nEMERGENCY E1 D 5\nDISPATCH")
        self.assertTrue(engine.execute("CLOSE C D").ok)
        request = engine.requests.find("E1")
        self.assertEqual(request.route, ["A", "B", "C", "D"])
        self.assertTrue(engine.execute("COMPLETE E1").ok)
        self.assertEqual(engine.roster.find("V1").location, "D")

    def test_route_command_reflects_closures(self):
        engine = engine_with(REFERENCE_MAP + "FREEZE")
        self.assertEqual(engine.execute("ROUTE A D").lines, ["ROUTE A -> D: A-B-C-D, cost 7"])
        engine.execute("CLOSE B C")
        self.assertEqual(engine.execute("ROUTE A D").lines, ["ROUTE A -> D: A-B-D, cost 9"])
        engine.execute("CLOSE B D")
        engine.execute("CLOSE A C")
        self.assertEqual(engine.execute("ROUTE A D").lines, ["ROUTE A -> D: unreachable"])
        self.assertIn("closed roads: B-C, A-C, B-D", engine.execute("SHOW MAP").lines)

    def test_closure_errors_from_commands(self):
        engine = engine_with(REFERENCE_MAP)
        self.assertEqual(engine.execute("CLOSE A D").lines, ["ERROR: there is no road between A and D"])
        self.assertEqual(engine.execute("REOPEN A B").lines, ["ERROR: road A-B is already open"])
        self.assertEqual(engine.execute("CLOSE A").lines, ["ERROR: usage: CLOSE <a> <b>"])
        self.assertEqual(engine.execute("CLOSE A Q").lines, ["ERROR: unknown vertex Q"])


if __name__ == "__main__":
    unittest.main()
