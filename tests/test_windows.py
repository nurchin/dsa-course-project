"""Bonus B-4: greedy service windows (earliest finish time)."""
import itertools
import random
import unittest

from clede.bonus.windows import ServiceWindow, select_windows
from clede.errors import DuplicateIdError, InvalidInputError
from clede.structures.sorting import merge_sort
from tests.support import engine_with


def windows(*triples):
    return [ServiceWindow(window_id, start, end) for window_id, start, end in triples]


def chosen_ids(plan):
    return [w.window_id for w in plan.chosen]


def overlap(a, b):
    return a.start < b.end and b.start < a.end


class SelectWindowsTest(unittest.TestCase):
    def test_textbook_example(self):
        pool = windows(("W1", 1, 4), ("W2", 3, 5), ("W3", 0, 6), ("W4", 5, 7), ("W5", 3, 9), ("W6", 5, 9),
                       ("W7", 6, 10), ("W8", 8, 11), ("W9", 8, 12), ("W10", 2, 14), ("W11", 12, 16))
        self.assertEqual(chosen_ids(select_windows(pool)), ["W1", "W4", "W8", "W11"])

    def test_touching_windows_do_not_overlap(self):
        self.assertEqual(chosen_ids(select_windows(windows(("A", 0, 2), ("B", 2, 4), ("C", 4, 6)))),
                         ["A", "B", "C"])

    def test_one_unit_of_overlap_is_an_overlap(self):
        self.assertEqual(chosen_ids(select_windows(windows(("A", 0, 3), ("B", 2, 5)))), ["A"])

    def test_tie_on_end_prefers_later_start_then_smaller_id(self):
        plan = select_windows(windows(("X", 1, 5), ("Y", 3, 5), ("Z", 5, 6), ("Y2", 3, 5)))
        self.assertEqual(chosen_ids(plan), ["Y", "Z"])
        self.assertEqual([w.window_id for w, _, _ in plan.steps], ["Y", "Y2", "X", "Z"])

    def test_empty_input(self):
        plan = select_windows([])
        self.assertEqual((plan.chosen, plan.steps), ([], []))

    def test_invalid_windows(self):
        with self.assertRaises(InvalidInputError):
            select_windows(windows(("A", 5, 5)))
        with self.assertRaises(InvalidInputError):
            select_windows(windows(("A", 6, 2)))
        with self.assertRaises(InvalidInputError):
            select_windows(windows(("A", -1, 2)))
        with self.assertRaises(DuplicateIdError):
            select_windows(windows(("A", 1, 2), ("A", 3, 4)))

    def test_matches_brute_force(self):
        rng = random.Random(11)
        for _ in range(200):
            count = rng.randint(0, 9)
            pool = []
            for i in range(count):
                start = rng.randint(0, 15)
                pool.append(ServiceWindow(f"W{i}", start, start + rng.randint(1, 6)))
            best = 0
            for size in range(count + 1):
                for subset in itertools.combinations(pool, size):
                    if all(not overlap(a, b) for a, b in itertools.combinations(subset, 2)):
                        best = max(best, size)
            plan = select_windows(pool)
            self.assertEqual(len(plan.chosen), best)
            for a, b in itertools.combinations(plan.chosen, 2):
                self.assertFalse(overlap(a, b))


class MergeSortTest(unittest.TestCase):
    def test_sorts_and_is_stable(self):
        rng = random.Random(5)
        data = [(rng.randint(0, 5), i) for i in range(200)]
        result = merge_sort(data, lambda a, b: a[0] < b[0])
        self.assertEqual(result, sorted(data, key=lambda x: x[0]))   # sorted() is stable too
        self.assertEqual(merge_sort([], lambda a, b: a < b), [])


class WindowsCommandTest(unittest.TestCase):
    def test_windows_command(self):
        engine = engine_with("VERTEX A\nVEHICLE V1 A ROUTINE")
        lines = engine.execute("WINDOWS V1 A:0:3 B:2:5 C:3:4").lines
        self.assertEqual(lines[0], "WINDOWS for V1: 2 of 3 selected: A[0,3) C[3,4)")
        self.assertEqual(lines[1:], ["  A[0,3): take", "  C[3,4): take", "  B[2,5): skip: starts at 2, before 4"])

    def test_windows_errors(self):
        engine = engine_with("VERTEX A\nVEHICLE V1 A ROUTINE")
        self.assertEqual(engine.execute("WINDOWS").lines, ["ERROR: usage: WINDOWS <vehicle> <id>:<start>:<end> ..."])
        self.assertEqual(engine.execute("WINDOWS V9 A:1:2").lines, ["ERROR: unknown vehicle V9"])
        self.assertEqual(engine.execute("WINDOWS V1 A:1").lines, ["ERROR: window 'A:1' is not <id>:<start>:<end>"])
        self.assertEqual(engine.execute("WINDOWS V1 A:x:2").lines, ["ERROR: start of A must be an integer, not 'x'"])
        self.assertEqual(engine.execute("WINDOWS V1 A:3:1").lines, ["ERROR: window A must have start < end"])


if __name__ == "__main__":
    unittest.main()
