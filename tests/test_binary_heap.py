"""FR-3.2: the emergency binary heap (and the generic heap Dijkstra uses)."""
import random
import unittest

from clede.errors import EmptyStructureError, UnknownIdError
from clede.models import EMERGENCY, Request
from clede.structures.binary_heap import BinaryHeap, EmergencyQueue


def emergency(request_id, urgency, arrival):
    return Request(request_id, EMERGENCY, "A", arrival, urgency=urgency)


def drain(heap):
    order = []
    while not heap.is_empty():
        order.append(heap.remove_highest().request_id)
    return order


class EmergencyQueueTest(unittest.TestCase):
    def test_empty_heap(self):
        heap = EmergencyQueue()
        self.assertTrue(heap.is_empty())
        with self.assertRaises(EmptyStructureError):
            heap.remove_highest()
        with self.assertRaises(EmptyStructureError):
            heap.peek()
        with self.assertRaises(EmptyStructureError):
            heap.remove("E1")
        self.assertEqual(heap.in_priority_order(), [])

    def test_highest_urgency_first(self):
        heap = EmergencyQueue()
        for request_id, urgency, arrival in [("E1", 2, 1), ("E2", 5, 2), ("E3", 1, 3), ("E4", 4, 4)]:
            heap.insert(emergency(request_id, urgency, arrival))
        self.assertEqual(heap.peek().request_id, "E2")
        self.assertEqual(drain(heap), ["E2", "E4", "E1", "E3"])

    def test_equal_urgency_goes_by_arrival(self):
        heap = EmergencyQueue()
        # inserted out of arrival order on purpose
        for request_id, arrival in [("E3", 3), ("E1", 1), ("E5", 5), ("E2", 2), ("E4", 4)]:
            heap.insert(emergency(request_id, 3, arrival))
        self.assertEqual(drain(heap), ["E1", "E2", "E3", "E4", "E5"])

    def test_in_priority_order_does_not_change_the_heap(self):
        heap = EmergencyQueue()
        for i, urgency in enumerate([1, 5, 3], start=1):
            heap.insert(emergency(f"E{i}", urgency, i))
        before = [r.request_id for r in heap.array()]
        self.assertEqual([r.request_id for r in heap.in_priority_order()], ["E2", "E3", "E1"])
        self.assertEqual([r.request_id for r in heap.array()], before)

    def test_remove_any_request(self):
        heap = EmergencyQueue()
        for i in range(1, 9):
            heap.insert(emergency(f"E{i}", (i * 3) % 5 + 1, i))
        heap.remove("E4")
        heap.remove("E1")
        self.assertTrue(heap.is_valid())
        with self.assertRaises(UnknownIdError):
            heap.remove("E4")
        remaining = drain(heap)
        self.assertNotIn("E4", remaining)
        self.assertEqual(len(remaining), 6)

    def test_random_operations_match_sorting(self):
        rng = random.Random(77)
        heap = EmergencyQueue()
        reference = []
        arrival = 0
        for _ in range(2000):
            action = rng.random()
            if action < 0.55 or not reference:
                arrival += 1
                item = emergency(f"E{arrival}", rng.randint(1, 5), arrival)
                heap.insert(item)
                reference.append(item)
            elif action < 0.8:
                expected = min(reference, key=lambda r: (-r.urgency, r.arrival))
                self.assertIs(heap.remove_highest(), expected)
                reference.remove(expected)
            else:
                victim = rng.choice(reference)
                self.assertIs(heap.remove(victim.request_id), victim)
                reference.remove(victim)
            self.assertTrue(heap.is_valid())
            self.assertEqual(len(heap), len(reference))
        expected_order = [r.request_id for r in sorted(reference, key=lambda r: (-r.urgency, r.arrival))]
        self.assertEqual(drain(heap), expected_order)


class GenericHeapTest(unittest.TestCase):
    def test_min_heap_of_tuples(self):
        heap = BinaryHeap()
        for item in [(5, 1), (2, 3), (2, 1), (9, 0), (0, 4)]:
            heap.push(item)
        self.assertEqual([heap.pop() for _ in range(5)], [(0, 4), (2, 1), (2, 3), (5, 1), (9, 0)])


if __name__ == "__main__":
    unittest.main()
