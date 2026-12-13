"""FR-1.1: commands, state transitions, rejected input, determinism."""
import random
import unittest

from clede.engine import Engine
from tests.support import REFERENCE_MAP, engine_with, run, state_snapshot

SETUP = REFERENCE_MAP + """
VEHICLE V1 A BOTH
VEHICLE V2 B ROUTINE
PACKAGE P1 C
PACKAGE P2 D
ROUTINE R1 P1
EMERGENCY E1 D 5
"""


def error_of(engine, command):
    outcome = engine.execute(command)
    assert not outcome.ok, f"{command} was accepted: {outcome.lines}"
    assert outcome.kind == "ERROR"
    return outcome.lines[0]


class RejectionTest(unittest.TestCase):
    def setUp(self):
        self.engine = engine_with(SETUP)

    def assertRejected(self, command, message):
        before = state_snapshot(self.engine)
        self.assertEqual(error_of(self.engine, command), "ERROR: " + message)
        self.assertEqual(state_snapshot(self.engine), before, f"{command} changed the state")
        self.assertEqual(self.engine.check_consistency(), [])

    def test_duplicate_ids(self):
        self.assertRejected("VEHICLE V1 C BOTH", "duplicate vehicle ID V1")
        self.assertRejected("PACKAGE P1 A", "duplicate package ID P1")
        self.assertRejected("EMERGENCY R1 A 3", "duplicate request ID R1")   # one namespace for requests
        self.assertRejected("ROUTINE E1 P2", "duplicate request ID E1")

    def test_duplicate_map_ids(self):
        engine = Engine()
        engine.execute("VERTEX A B")
        self.assertEqual(error_of(engine, "VERTEX C A"), "ERROR: duplicate vertex A")
        self.assertFalse(engine.graph.has_vertex("C"))                       # all or nothing
        self.assertEqual(error_of(engine, "VERTEX C C"), "ERROR: vertex C is listed twice")
        engine.execute("ROAD A B 1")
        self.assertEqual(error_of(engine, "ROAD B A 5"), "ERROR: duplicate road B-A")

    def test_unknown_ids(self):
        self.assertRejected("COMPLETE R9", "unknown request R9")
        self.assertRejected("CANCEL R9", "unknown request R9")
        self.assertRejected("ROUTINE R9 P9", "unknown package P9")
        self.assertRejected("EMERGENCY E9 Q 3", "unknown vertex Q")
        self.assertRejected("VEHICLE V9 Q BOTH", "unknown vertex Q")
        self.assertRejected("PACKAGE P9 Q", "unknown vertex Q")
        self.assertRejected("REMOVE VEHICLE V9", "unknown vehicle V9")
        self.assertRejected("REMOVE PACKAGE P9", "unknown package P9")
        self.assertRejected("ROUTE A Q", "unknown vertex Q")
        self.assertRejected("SHOW REQUEST R9", "unknown request R9")

    def test_invalid_id_syntax(self):
        self.assertRejected("VEHICLE V$1 A BOTH",
                            "invalid vehicle ID 'V$1': use 1-32 letters, digits, '_', '-' or '.', "
                            "starting with a letter or digit")
        self.assertRejected("PACKAGE " + "P" * 33 + " A", error_of(Engine(), "PACKAGE " + "P" * 33 + " A")[7:])
        self.assertIn("invalid request ID", error_of(self.engine, "ROUTINE -R2 P2"))
        self.assertIn("invalid vertex name", error_of(Engine(), "VERTEX café"))

    def test_illegal_state_transitions(self):
        self.assertRejected("COMPLETE R1",
                            "cannot complete R1: it is pending; only an assigned request can be completed")
        self.engine.execute("DISPATCH")                                       # E1 -> V1
        self.assertRejected("CANCEL E1", "cannot cancel E1: it is assigned; only a pending request can be cancelled")
        self.engine.execute("COMPLETE E1")
        self.assertRejected("COMPLETE E1",
                            "cannot complete E1: it is completed; only an assigned request can be completed")
        self.assertRejected("CANCEL E1", "cannot cancel E1: it is completed; only a pending request can be cancelled")
        self.engine.execute("CANCEL R1")
        self.assertRejected("CANCEL R1", "cannot cancel R1: it is cancelled; only a pending request can be cancelled")
        self.assertRejected("COMPLETE R1",
                            "cannot complete R1: it is cancelled; only an assigned request can be completed")

    def test_busy_vehicle_and_referenced_package(self):
        self.assertRejected("REMOVE PACKAGE P1", "cannot delete package P1: pending request R1 refers to it")
        self.engine.execute("CANCEL E1")
        self.engine.execute("DISPATCH")                                       # R1 -> V2 (B-C is 3)
        self.assertRejected("REMOVE VEHICLE V2", "cannot remove V2: it is busy with R1")
        self.assertRejected("REMOVE PACKAGE P1", "cannot delete package P1: assigned request R1 refers to it")
        self.assertRejected("ROUTINE R2 P1", "package P1 already has active request R1")
        self.engine.execute("COMPLETE R1")
        self.assertRejected("ROUTINE R2 P1", "package P1 was already delivered by R1")
        self.assertTrue(self.engine.execute("REMOVE PACKAGE P1").ok)          # allowed now
        self.assertTrue(self.engine.execute("REMOVE VEHICLE V2").ok)

    def test_malformed_input(self):
        self.assertRejected("FLY V1", "unknown command 'FLY'; type HELP for the list")
        self.assertRejected("VEHICLE V3 A", "usage: VEHICLE <id> <vertex> ROUTINE|EMERGENCY|BOTH")
        self.assertRejected("VEHICLE V3 A FLYING", "capability must be ROUTINE, EMERGENCY or BOTH, not 'FLYING'")
        self.assertRejected("PACKAGE P3 A 5", "usage: PACKAGE <id> <destination> [<weight> <value>]")
        self.assertRejected("PACKAGE P3 A 0 5", "weight must be at least 1, not 0")
        self.assertRejected("PACKAGE P3 A 2 -5", "value must not be negative, not -5")
        self.assertRejected("EMERGENCY E2 A", "usage: EMERGENCY <request id> <vertex> <urgency 1-5>")
        self.assertRejected("EMERGENCY E2 A 0", "urgency must be from 1 (lowest) to 5 (highest), not 0")
        self.assertRejected("EMERGENCY E2 A 6", "urgency must be from 1 (lowest) to 5 (highest), not 6")
        self.assertRejected("EMERGENCY E2 A high", "urgency must be an integer, not 'high'")
        self.assertRejected("EMERGENCY E2 A 2.5", "urgency must be an integer, not '2.5'")
        self.assertRejected("EMERGENCY E2 A 1_0", "urgency must be an integer, not '1_0'")
        self.assertRejected("DISPATCH now", "usage: DISPATCH")
        self.assertRejected("COMPLETE", "usage: COMPLETE <request id>")
        self.assertRejected("CANCEL R1 R2", "usage: CANCEL <request id>")
        self.assertRejected("REMOVE TRUCK V1", "usage: REMOVE VEHICLE <id> | REMOVE PACKAGE <id>")
        self.assertRejected("SHOW", error_of(self.engine, "SHOW EVERYTHING")[7:])
        self.assertRejected("ROUTE A", "usage: ROUTE <from> <to>")
        self.assertRejected("LOAD V1 big", "capacity must be an integer, not 'big'")
        self.assertRejected("HELP me", "usage: HELP")

    def test_map_is_static_after_initialization(self):
        self.assertRejected("VERTEX E", "the map is static: it was frozen at event #7, "
                                        "so VERTEX and ROAD are no longer accepted")
        self.assertRejected("ROAD A D 1", "the map is static: it was frozen at event #7, "
                                          "so VERTEX and ROAD are no longer accepted")

    def test_road_errors(self):
        engine = Engine()
        engine.execute("VERTEX A B")
        self.assertEqual(error_of(engine, "ROAD A B -3"), "ERROR: negative travel time -3 rejected for road A-B")
        self.assertEqual(error_of(engine, "ROAD A B x"), "ERROR: travel time must be an integer, not 'x'")
        self.assertEqual(error_of(engine, "ROAD A A 1"), "ERROR: road A-A would connect a vertex to itself")
        self.assertEqual(error_of(engine, "ROAD A Q 1"), "ERROR: unknown vertex Q")
        self.assertEqual(error_of(engine, "ROAD A B 1234567890123456"),
                         "ERROR: travel time '1234567890123456' has more than 15 digits")
        self.assertEqual(engine.graph.road_count, 0)
        self.assertEqual(error_of(Engine(), "FREEZE"), "ERROR: cannot freeze an empty map; add vertices first")

    def test_empty_structure_operations(self):
        engine = engine_with("VERTEX A")
        self.assertEqual(error_of(engine, "REMOVE PACKAGE P1"), "ERROR: the package index is empty; nothing to delete")
        self.assertEqual(error_of(engine, "REMOVE VEHICLE V1"), "ERROR: the vehicle roster is empty; nothing to remove")
        self.assertEqual(engine.execute("DISPATCH").lines, ["NO ASSIGNMENT POSSIBLE: there are no pending requests"])
        self.assertEqual(engine.execute("SHOW REQUESTS").lines, ["requests: none"])
        self.assertEqual(engine.execute("SHOW VEHICLES").lines, ["vehicles: none"])
        self.assertEqual(engine.execute("SHOW PACKAGES").lines, ["packages: none"])
        self.assertEqual(engine.execute("SHOW TREE").lines,
                         ["package index: AVL tree, 0 packages, height 0", "  (empty)"])
        self.assertEqual(engine.execute("SHOW QUEUES").lines[0], "routine queue, front to back (0): empty")
        self.assertEqual(engine.execute("FIND PACKAGE P1").lines,
                         ["NOT FOUND: no package P1", "  search path: (empty index)"])


class AcceptedCommandsTest(unittest.TestCase):
    def test_keywords_are_case_insensitive_and_ids_are_not(self):
        engine = engine_with("vertex A B\nroad a b 1".replace("road a b", "road A B"))
        self.assertTrue(engine.execute("vehicle v1 A both").ok)
        self.assertTrue(engine.execute("VEHICLE V1 A BOTH").ok)             # V1 differs from v1
        self.assertEqual(len(engine.roster), 2)

    def test_comments_and_blank_lines_are_not_events(self):
        engine = Engine()
        self.assertIsNone(engine.execute(""))
        self.assertIsNone(engine.execute("   # just a comment"))
        outcome = engine.execute("VERTEX A   # trailing comment")
        self.assertEqual((outcome.event, outcome.command), (1, "VERTEX A"))

    def test_find_and_show(self):
        engine = engine_with(SETUP)
        self.assertEqual(engine.execute("FIND VEHICLE V2").lines,
                         ["FOUND: vehicle V2 at B, can do ROUTINE, available"])
        self.assertEqual(engine.execute("FIND VEHICLE V7").lines, ["NOT FOUND: no vehicle V7"])
        self.assertEqual(engine.execute("FIND PACKAGE P1").lines[0],
                         "FOUND: package P1 -> C (weight 1, value 1), requested by R1")
        self.assertEqual(engine.execute("SHOW REQUEST E1").lines,
                         ["request E1: emergency, destination D, arrival 2, state pending", "  urgency 5"])
        self.assertTrue(engine.execute("HELP").lines[0].startswith("Map"))
        self.assertEqual(engine.execute("VERIFY").lines[0][:3], "OK:")

    def test_freeze_is_idempotent(self):
        engine = engine_with("VERTEX A\nFREEZE")
        self.assertEqual(engine.execute("FREEZE").lines, ["OK: map already frozen at event #2"])


class DeterminismTest(unittest.TestCase):
    def test_same_input_same_output(self):
        script = SETUP + "DISPATCH\nCANCEL R1\nCOMPLETE E1\nSHOW LOG\nSHOW REQUESTS\nSHOW TREE\nBAD\n"
        first = [(o.event, o.kind, o.lines) for o in run(Engine(), script)]
        second = [(o.event, o.kind, o.lines) for o in run(Engine(), script)]
        self.assertEqual(first, second)

    def test_garbage_input_never_crashes(self):
        rng = random.Random(9)
        words = ["VERTEX", "ROAD", "VEHICLE", "PACKAGE", "ROUTINE", "EMERGENCY", "DISPATCH", "COMPLETE",
                 "CANCEL", "REMOVE", "FIND", "SHOW", "ROUTE", "CLOSE", "REOPEN", "LOAD", "WINDOWS", "LOG",
                 "LAST", "VERIFY", "FREEZE", "A", "B", "V1", "P1", "R1", "-1", "0", "5", "99999999999999999",
                 "x:1:2", "::", "é", "BOTH", "PACKAGE", "TREE", "#", "''", "\t"]
        engine = Engine()
        run(engine, REFERENCE_MAP)
        for _ in range(3000):
            line = " ".join(rng.choice(words) for _ in range(rng.randint(1, 6)))
            outcome = engine.execute(line)
            if outcome is not None:
                self.assertNotIn("internal error", " ".join(outcome.lines), line)
        self.assertEqual(engine.check_consistency(), [])


if __name__ == "__main__":
    unittest.main()
