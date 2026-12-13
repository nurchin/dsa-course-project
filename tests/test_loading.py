"""Bonus B-3: 0/1 package loading by dynamic programming."""
import itertools
import random
import unittest

from clede.bonus.loading import LoadItem, plan_load
from clede.errors import InvalidInputError
from tests.support import engine_with


def items(*triples):
    return [LoadItem(item_id, weight, value) for item_id, weight, value in triples]


def chosen_ids(plan):
    return [item.item_id for item in plan.chosen]


class PlanLoadTest(unittest.TestCase):
    def test_textbook_example_beats_greedy(self):
        plan = plan_load(items(("L1", 1, 1), ("L2", 3, 4), ("L3", 4, 5), ("L4", 5, 7)), 7)
        self.assertEqual(chosen_ids(plan), ["L2", "L3"])
        self.assertEqual((plan.total_weight, plan.total_value), (7, 9))

    def test_capacity_zero_and_no_items(self):
        self.assertEqual(chosen_ids(plan_load(items(("A", 1, 5)), 0)), [])
        plan = plan_load([], 10)
        self.assertEqual((plan.chosen, plan.total_value), ([], 0))

    def test_everything_fits(self):
        plan = plan_load(items(("A", 2, 3), ("B", 3, 4)), 100)
        self.assertEqual(chosen_ids(plan), ["A", "B"])

    def test_tie_rule_leaves_out_later_items(self):
        # A and B are worth the same; the one decided last (B) is left out.
        self.assertEqual(chosen_ids(plan_load(items(("A", 2, 5), ("B", 2, 5)), 2)), ["A"])
        # A zero-value package is never loaded.
        self.assertEqual(chosen_ids(plan_load(items(("A", 1, 0), ("B", 1, 3)), 5)), ["B"])

    def test_invalid_input(self):
        with self.assertRaises(InvalidInputError):
            plan_load(items(("A", 1, 1)), -1)
        with self.assertRaises(InvalidInputError):
            plan_load(items(("A", 1, 1)), 10001)
        with self.assertRaises(InvalidInputError):
            plan_load(items(("A", 0, 1)), 5)
        with self.assertRaises(InvalidInputError):
            plan_load(items(("A", 1, -1)), 5)

    def test_matches_brute_force(self):
        rng = random.Random(3)
        for _ in range(200):
            count = rng.randint(0, 9)
            pool = items(*[(f"I{i}", rng.randint(1, 10), rng.randint(0, 20)) for i in range(count)])
            capacity = rng.randint(0, 30)
            best = 0
            for size in range(count + 1):
                for subset in itertools.combinations(pool, size):
                    if sum(i.weight for i in subset) <= capacity:
                        best = max(best, sum(i.value for i in subset))
            plan = plan_load(pool, capacity)
            self.assertEqual(plan.total_value, best)
            self.assertLessEqual(plan.total_weight, capacity)
            self.assertEqual(len(set(chosen_ids(plan))), len(plan.chosen))


class LoadCommandTest(unittest.TestCase):
    def test_load_offers_only_waiting_packages(self):
        engine = engine_with("""
            VERTEX Depot Hall
            ROAD Depot Hall 5
            VEHICLE Van1 Depot ROUTINE
            VEHICLE Van2 Depot ROUTINE
            PACKAGE L1 Hall 1 1
            PACKAGE L2 Hall 3 4
            PACKAGE L3 Hall 4 5
            PACKAGE L4 Hall 5 7
            PACKAGE L5 Hall 2 50
            ROUTINE R1 L4
            DISPATCH
            COMPLETE R1
            ROUTINE R5 L5
            DISPATCH
            ROUTINE R2 L2
        """)
        # L4 is delivered; L5 is assigned to Van1's trip; L2 is pending (still offered).
        self.assertEqual(engine.requests.find("R5").state, "assigned")
        lines = engine.execute("LOAD Van2 7").lines
        self.assertEqual(lines[0], "LOAD PLAN for Van2, capacity 7: L2, L3 (weight 7 of 7, value 9)")
        self.assertEqual(lines[1], "  candidates: L1 (w 1, v 1), L2 (w 3, v 4), L3 (w 4, v 5)")

    def test_load_errors(self):
        engine = engine_with("VERTEX A\nVEHICLE V1 A ROUTINE")
        self.assertEqual(engine.execute("LOAD V1 5").lines,
                         ["LOAD PLAN for V1, capacity 5: no waiting packages to load"])
        self.assertEqual(engine.execute("LOAD V9 5").lines, ["ERROR: unknown vehicle V9"])
        self.assertEqual(engine.execute("LOAD V1 -2").lines, ["ERROR: capacity must be from 0 to 10000, not -2"])
        self.assertEqual(engine.execute("LOAD V1").lines, ["ERROR: usage: LOAD <vehicle> <capacity>"])


if __name__ == "__main__":
    unittest.main()
