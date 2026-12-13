"""FR-5.1: the append-only audit log."""
import dataclasses
import unittest

from clede.engine import Engine
from clede.structures.audit_log import AuditLog
from tests.support import REFERENCE_MAP, run


class AuditLogStructureTest(unittest.TestCase):
    def test_empty_log(self):
        log = AuditLog()
        self.assertTrue(log.is_empty())
        self.assertEqual(list(log), [])
        self.assertEqual(list(log.newest_first()), [])
        self.assertEqual(log.last(3), [])

    def test_forward_and_backward_traversal(self):
        log = AuditLog()
        for event in range(1, 6):
            log.append(event, "CMD", f"command {event}")
        self.assertEqual([e.event for e in log], [1, 2, 3, 4, 5])
        self.assertEqual([e.event for e in log.newest_first()], [5, 4, 3, 2, 1])
        self.assertEqual([e.event for e in log.last(2)], [5, 4])
        self.assertEqual(len(log.last(10)), 5)

    def test_entries_cannot_be_edited(self):
        log = AuditLog()
        entry = log.append(1, "CMD", "VERTEX A")
        with self.assertRaises(dataclasses.FrozenInstanceError):
            entry.text = "something else"
        self.assertEqual(list(log)[0].text, "VERTEX A")

    def test_no_way_to_remove_or_edit(self):
        for name in ("remove", "delete", "pop", "clear", "update", "edit", "insert", "__setitem__", "__delitem__"):
            self.assertFalse(hasattr(AuditLog, name), name)

    def test_events_cannot_go_back_in_time(self):
        log = AuditLog()
        log.append(5, "CMD", "x")
        with self.assertRaises(ValueError):
            log.append(4, "CMD", "y")
        log.append(5, "CMD", "same event is fine")
        self.assertEqual(len(log), 2)

    def test_entry_format(self):
        self.assertEqual(str(AuditLog().append(12, "DISPATCH", "E1 -> V1")), "#12   DISPATCH E1 -> V1")


class EngineLoggingTest(unittest.TestCase):
    def test_every_command_is_logged_with_increasing_event_numbers(self):
        engine = Engine()
        script = REFERENCE_MAP + """
            VEHICLE V1 A BOTH
            # a comment line is not an event

            PACKAGE P1 C
            ROUTINE R1 P1
            EMERGENCY E1 D 5
            DISPATCH
            COMPLETE R1
            COMPLETE E1
            CANCEL R1
            SHOW REQUESTS
        """
        outcomes = run(engine, script)
        entries = list(engine.log)
        self.assertEqual(len(entries), len(outcomes))
        self.assertEqual([e.event for e in entries], list(range(1, len(outcomes) + 1)))
        kinds = [e.kind for e in entries]
        self.assertEqual(kinds[-6:], ["CMD", "DISPATCH", "ERROR", "COMPLETE", "CANCEL", "QUERY"])
        self.assertEqual(entries[-1].text, "SHOW REQUESTS")

    def test_specific_entries(self):
        engine = Engine()
        run(engine, REFERENCE_MAP + "VEHICLE V1 A BOTH\nEMERGENCY E1 D 5\nDISPATCH\nCOMPLETE E9\nCOMPLETE E1")
        entries = list(engine.log)
        self.assertEqual(str(entries[8]), "#9    DISPATCH E1 -> V1, route A-B-C-D, cost 7")
        self.assertEqual(str(entries[9]), "#10   ERROR    COMPLETE E9: unknown request E9")
        self.assertEqual(str(entries[10]), "#11   COMPLETE E1 by V1; V1 is available at D")

    def test_show_log_last(self):
        engine = Engine()
        run(engine, "VERTEX A\nVERTEX B\nVERTEX C")
        lines = engine.execute("SHOW LOG LAST 2").lines
        self.assertEqual(lines[0], "audit log: last 2 of 3 entries, newest first")
        self.assertEqual(lines[1:], ["  #3    CMD      VERTEX C", "  #2    CMD      VERTEX B"])
        self.assertEqual(engine.execute("SHOW LOG LAST 0").lines,
                         ["ERROR: LAST count must be at least 1, not 0"])
        self.assertEqual(engine.execute("SHOW LOG FIRST 2").lines, ["ERROR: usage: SHOW LOG [LAST <n>]"])


if __name__ == "__main__":
    unittest.main()
