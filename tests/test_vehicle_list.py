"""FR-2.2: the vehicle roster linked list."""
import unittest

from clede.errors import DuplicateIdError, EmptyStructureError, InvalidInputError, UnknownIdError
from clede.models import Vehicle
from clede.structures.vehicle_list import VehicleRoster


def roster_of(*ids):
    roster = VehicleRoster()
    for vehicle_id in ids:
        roster.insert(Vehicle(vehicle_id, "A", True, True))
    return roster


def ids(roster):
    return [vehicle.vehicle_id for vehicle in roster]


class VehicleRosterTest(unittest.TestCase):
    def test_empty_roster(self):
        roster = VehicleRoster()
        self.assertTrue(roster.is_empty())
        self.assertEqual(ids(roster), [])
        self.assertIsNone(roster.find("V1"))
        with self.assertRaises(EmptyStructureError):
            roster.remove("V1")

    def test_insert_keeps_order_and_lookup_works(self):
        roster = roster_of("V3", "V1", "V2")
        self.assertEqual(ids(roster), ["V3", "V1", "V2"])
        self.assertEqual(len(roster), 3)
        self.assertEqual(roster.find("V1").vehicle_id, "V1")
        self.assertIsNone(roster.find("V9"))

    def test_duplicate_id_is_rejected(self):
        roster = roster_of("V1")
        with self.assertRaises(DuplicateIdError):
            roster.insert(Vehicle("V1", "B", True, False))
        self.assertEqual(len(roster), 1)
        self.assertEqual(roster.find("V1").location, "A")

    def test_status_update(self):
        roster = roster_of("V1", "V2")
        roster.update_status("V2", "busy")
        self.assertEqual(roster.find("V2").state, "busy")
        roster.update_status("V2", "available")
        self.assertEqual(roster.find("V2").state, "available")
        with self.assertRaises(InvalidInputError):
            roster.update_status("V1", "flying")
        with self.assertRaises(UnknownIdError):
            roster.update_status("V9", "busy")

    def test_remove_head_middle_and_tail(self):
        roster = roster_of("V1", "V2", "V3", "V4")
        self.assertEqual(roster.remove("V1").vehicle_id, "V1")
        self.assertEqual(ids(roster), ["V2", "V3", "V4"])
        roster.remove("V3")
        self.assertEqual(ids(roster), ["V2", "V4"])
        roster.remove("V4")
        self.assertEqual(ids(roster), ["V2"])
        roster.insert(Vehicle("V5", "A", True, True))   # the tail pointer must be right
        self.assertEqual(ids(roster), ["V2", "V5"])
        with self.assertRaises(UnknownIdError):
            roster.remove("V9")

    def test_remove_last_vehicle_empties_the_list(self):
        roster = roster_of("V1")
        roster.remove("V1")
        self.assertTrue(roster.is_empty())
        self.assertIsNone(roster.tail)
        roster.insert(Vehicle("V2", "A", True, True))
        self.assertEqual(ids(roster), ["V2"])


if __name__ == "__main__":
    unittest.main()
