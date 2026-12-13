"""FR-3.3: the integrated dispatcher, through engine commands."""
import random
import unittest

from clede.engine import Engine
from tests.support import REFERENCE_MAP, engine_with, run


def queue_ids(engine):
    return [r.request_id for r in engine.dispatcher.routine]


def heap_ids(engine):
    return [r.request_id for r in engine.dispatcher.emergency.in_priority_order()]


def dispatched(outcome):
    """(request ID, vehicle ID) from a DISPATCHED line, or None."""
    first = outcome.lines[0]
    if not first.startswith("DISPATCHED: "):
        return None
    words = first.split()
    return words[1], words[words.index("->") + 1]


class ReferenceScenarioTest(unittest.TestCase):
    def test_reference_scenario(self):
        engine = engine_with(REFERENCE_MAP + """
            VEHICLE V1 A BOTH
            PACKAGE P1 C
            ROUTINE R1 P1
            EMERGENCY E1 D 5
        """)
        outcome = engine.execute("DISPATCH")
        self.assertEqual(outcome.lines, ["DISPATCHED: E1 (emergency, urgency 5) -> V1 at A",
                                         "  route A-B-C-D, cost 7"])
        e1 = engine.requests.find("E1")
        self.assertEqual((e1.state, e1.vehicle_id, e1.route, e1.cost), ("assigned", "V1", ["A", "B", "C", "D"], 7))
        self.assertEqual(engine.roster.find("V1").state, "busy")

        self.assertTrue(engine.execute("COMPLETE E1").ok)
        v1 = engine.roster.find("V1")
        self.assertEqual((v1.state, v1.location, v1.task), ("available", "D", None))
        self.assertEqual(engine.requests.find("E1").state, "completed")
        self.assertEqual(engine.requests.find("R1").state, "pending")
        self.assertEqual(queue_ids(engine), ["R1"])
        self.assertEqual(engine.check_consistency(), [])


class SelectionOrderTest(unittest.TestCase):
    def setUp(self):
        # Several vehicles at A so every request is serviceable.
        self.engine = engine_with(REFERENCE_MAP + """
            VEHICLE V1 A BOTH
            VEHICLE V2 A BOTH
            VEHICLE V3 A BOTH
            VEHICLE V4 A BOTH
            VEHICLE V5 A BOTH
            PACKAGE P1 B
            PACKAGE P2 C
        """)

    def order(self, count):
        return [dispatched(self.engine.execute("DISPATCH"))[0] for _ in range(count)]

    def test_emergency_beats_earlier_routine(self):
        run(self.engine, "ROUTINE R1 P1\nEMERGENCY E1 D 1")
        self.assertEqual(self.order(2), ["E1", "R1"])

    def test_emergencies_by_urgency_then_arrival(self):
        run(self.engine, "EMERGENCY E1 B 3\nEMERGENCY E2 C 5\nEMERGENCY E3 D 3\nEMERGENCY E4 B 5\nEMERGENCY E5 C 1")
        self.assertEqual(self.order(5), ["E2", "E4", "E1", "E3", "E5"])

    def test_routine_requests_are_fifo(self):
        run(self.engine, "ROUTINE R2 P2\nROUTINE R1 P1")
        self.assertEqual(self.order(2), ["R2", "R1"])

    def test_no_pending_requests(self):
        outcome = self.engine.execute("DISPATCH")
        self.assertEqual(outcome.lines, ["NO ASSIGNMENT POSSIBLE: there are no pending requests"])
        self.assertTrue(outcome.ok)


class VehicleChoiceTest(unittest.TestCase):
    def test_shortest_route_wins(self):
        engine = engine_with(REFERENCE_MAP + "VEHICLE V1 A BOTH\nVEHICLE V2 C BOTH\nEMERGENCY E1 D 5")
        outcome = engine.execute("DISPATCH")
        self.assertEqual(dispatched(outcome), ("E1", "V2"))
        self.assertEqual(outcome.lines[1], "  route C-D, cost 2")

    def test_equal_cost_goes_to_the_smaller_id(self):
        engine = engine_with(REFERENCE_MAP + "VEHICLE V2 A BOTH\nVEHICLE V10 A BOTH\nVEHICLE V1 C BOTH\nEMERGENCY E1 B 5")
        # V2, V10 (cost 2 from A) and V1 (cost 3 from C): V10 < V2 in string order
        self.assertEqual(dispatched(engine.execute("DISPATCH")), ("E1", "V10"))

    def test_tie_regardless_of_roster_order(self):
        engine = engine_with(REFERENCE_MAP + "VEHICLE Vb A BOTH\nVEHICLE Va A BOTH\nEMERGENCY E1 D 5")
        self.assertEqual(dispatched(engine.execute("DISPATCH")), ("E1", "Va"))

    def test_capabilities_are_respected(self):
        engine = engine_with(REFERENCE_MAP + """
            VEHICLE R A ROUTINE
            VEHICLE E D EMERGENCY
            PACKAGE P1 A
            ROUTINE R1 P1
            EMERGENCY E1 A 5
        """)
        self.assertEqual(dispatched(engine.execute("DISPATCH")), ("E1", "E"))   # the closer R cannot take it
        self.assertEqual(dispatched(engine.execute("DISPATCH")), ("R1", "R"))

    def test_busy_vehicles_are_not_used(self):
        engine = engine_with(REFERENCE_MAP + "VEHICLE V1 A BOTH\nEMERGENCY E1 B 5\nEMERGENCY E2 C 5\nDISPATCH")
        outcome = engine.execute("DISPATCH")
        self.assertEqual(outcome.lines[0], "NO ASSIGNMENT POSSIBLE: the only pending request is not serviceable")
        self.assertIn("no available emergency-capable vehicle", outcome.lines[1])
        engine.execute("COMPLETE E1")
        self.assertEqual(dispatched(engine.execute("DISPATCH")), ("E2", "V1"))
        self.assertEqual(engine.requests.find("E2").route, ["B", "C"])   # starts from B now


class BypassTest(unittest.TestCase):
    def setUp(self):
        self.engine = engine_with(REFERENCE_MAP.replace("VERTEX A B C D", "VERTEX A B C D X Y") + """
            VEHICLE V1 A BOTH
            PACKAGE PX X
            PACKAGE PY Y
            PACKAGE PB B
        """)

    def test_unreachable_emergencies_are_bypassed_in_place(self):
        run(self.engine, "EMERGENCY E1 X 5\nEMERGENCY E2 Y 5\nEMERGENCY E3 C 2\nEMERGENCY E4 X 4")
        outcome = self.engine.execute("DISPATCH")
        self.assertEqual(dispatched(outcome), ("E3", "V1"))
        self.assertEqual([line.split()[1] for line in outcome.lines[2:]], ["E1", "E2", "E4"])
        self.assertEqual(heap_ids(self.engine), ["E1", "E2", "E4"])
        self.assertTrue(self.engine.dispatcher.emergency.is_valid())

    def test_unserviceable_emergency_falls_through_to_routine(self):
        run(self.engine, "ROUTINE R1 PX\nROUTINE R2 PB\nROUTINE R3 PY\nEMERGENCY E1 X 5")
        outcome = self.engine.execute("DISPATCH")
        self.assertEqual(dispatched(outcome), ("R2", "V1"))
        self.assertEqual(queue_ids(self.engine), ["R1", "R3"])      # original order kept
        self.assertEqual(heap_ids(self.engine), ["E1"])

    def test_nothing_serviceable(self):
        run(self.engine, "ROUTINE R1 PX\nEMERGENCY E1 Y 5")
        outcome = self.engine.execute("DISPATCH")
        self.assertEqual(outcome.lines[0], "NO ASSIGNMENT POSSIBLE: none of the 2 pending requests is serviceable")
        self.assertEqual(len(outcome.lines), 3)
        self.assertEqual(queue_ids(self.engine), ["R1"])
        self.assertEqual(heap_ids(self.engine), ["E1"])
        self.assertEqual(self.engine.roster.find("V1").state, "available")

    def test_no_vehicles_at_all(self):
        engine = engine_with(REFERENCE_MAP + "EMERGENCY E1 A 3")
        outcome = engine.execute("DISPATCH")
        self.assertIn("no available emergency-capable vehicle", outcome.lines[1])


class CancelAndCompleteTest(unittest.TestCase):
    def setUp(self):
        self.engine = engine_with(REFERENCE_MAP + """
            VEHICLE V1 A BOTH
            PACKAGE P1 B
            PACKAGE P2 C
            PACKAGE P3 D
            ROUTINE R1 P1
            ROUTINE R2 P2
            ROUTINE R3 P3
            EMERGENCY E1 B 4
            EMERGENCY E2 C 4
        """)

    def test_cancel_routine_from_the_middle(self):
        self.assertTrue(self.engine.execute("CANCEL R2").ok)
        self.assertEqual(queue_ids(self.engine), ["R1", "R3"])
        self.assertIsNone(self.engine.packages.find("P2").active_request)
        self.assertEqual(self.engine.check_consistency(), [])

    def test_cancel_emergency_from_the_heap(self):
        self.engine.execute("CANCEL E1")
        self.assertEqual(heap_ids(self.engine), ["E2"])
        self.assertEqual(dispatched(self.engine.execute("DISPATCH")), ("E2", "V1"))

    def test_complete_frees_the_vehicle_and_delivers_the_package(self):
        run(self.engine, "CANCEL E1\nCANCEL E2\nDISPATCH")
        self.assertEqual(self.engine.requests.find("R1").state, "assigned")
        self.engine.execute("COMPLETE R1")
        self.assertEqual(self.engine.packages.find("P1").delivered_by, "R1")
        self.assertEqual(self.engine.roster.find("V1").location, "B")
        self.assertEqual(self.engine.check_consistency(), [])


class RandomConsistencyTest(unittest.TestCase):
    """Random command sequences: all structures must agree after every command."""

    def test_random_sessions_stay_consistent(self):
        for seed in range(8):
            rng = random.Random(seed)
            engine = Engine(balanced_index=seed % 2 == 0)
            run(engine, REFERENCE_MAP.replace("VERTEX A B C D", "VERTEX A B C D E") + "ROAD D E 1")
            vertices = ["A", "B", "C", "D", "E", "Z"]
            names = [f"X{i}" for i in range(12)]
            for _ in range(400):
                command = rng.choice([
                    lambda: f"VEHICLE {rng.choice(names)} {rng.choice(vertices)} "
                            f"{rng.choice(['ROUTINE', 'EMERGENCY', 'BOTH'])}",
                    lambda: f"PACKAGE {rng.choice(names)} {rng.choice(vertices)}",
                    lambda: f"ROUTINE {rng.choice(names)} {rng.choice(names)}",
                    lambda: f"EMERGENCY {rng.choice(names)} {rng.choice(vertices)} {rng.randint(0, 6)}",
                    lambda: "DISPATCH",
                    lambda: "DISPATCH",
                    lambda: f"COMPLETE {rng.choice(names)}",
                    lambda: f"CANCEL {rng.choice(names)}",
                    lambda: f"REMOVE VEHICLE {rng.choice(names)}",
                    lambda: f"REMOVE PACKAGE {rng.choice(names)}",
                    lambda: f"CLOSE {rng.choice(vertices)} {rng.choice(vertices)}",
                    lambda: f"REOPEN {rng.choice(vertices)} {rng.choice(vertices)}",
                ])()
                outcome = engine.execute(command)
                self.assertNotIn("internal error", " ".join(outcome.lines), command)
                problems = engine.check_consistency()
                self.assertEqual(problems, [], f"seed {seed}, after {command}")
            self.assertTrue(engine.execute("VERIFY").lines[0].startswith("OK"))


if __name__ == "__main__":
    unittest.main()
