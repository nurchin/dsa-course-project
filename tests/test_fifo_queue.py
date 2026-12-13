"""FR-3.1: the routine FIFO queue."""
import unittest

from clede.errors import EmptyStructureError, UnknownIdError
from clede.models import ROUTINE, Request
from clede.structures.fifo_queue import LinkedQueue, RoutineQueue


def request(request_id, arrival):
    return Request(request_id, ROUTINE, "A", arrival, package_id="P" + request_id)


def ids(queue):
    return [r.request_id for r in queue]


class FifoQueueTest(unittest.TestCase):
    def test_empty_queue(self):
        queue = RoutineQueue()
        self.assertTrue(queue.is_empty())
        self.assertEqual(len(queue), 0)
        with self.assertRaises(EmptyStructureError):
            queue.dequeue()
        with self.assertRaises(EmptyStructureError):
            queue.peek()
        with self.assertRaises(EmptyStructureError):
            queue.remove("R1")

    def test_first_in_first_out(self):
        queue = RoutineQueue()
        for i in range(1, 6):
            queue.enqueue(request(f"R{i}", i))
        self.assertEqual(queue.peek().request_id, "R1")
        self.assertEqual(len(queue), 5)           # peek does not remove
        self.assertEqual([queue.dequeue().request_id for _ in range(5)], ["R1", "R2", "R3", "R4", "R5"])
        self.assertTrue(queue.is_empty())

    def test_interleaved_enqueue_and_dequeue(self):
        queue = LinkedQueue()
        queue.enqueue(1)
        queue.enqueue(2)
        self.assertEqual(queue.dequeue(), 1)
        queue.enqueue(3)
        self.assertEqual(queue.dequeue(), 2)
        self.assertEqual(queue.dequeue(), 3)
        queue.enqueue(4)                         # works again after becoming empty
        self.assertEqual(queue.peek(), 4)

    def test_cancellation_keeps_the_others_in_order(self):
        queue = RoutineQueue()
        for i in range(1, 6):
            queue.enqueue(request(f"R{i}", i))
        queue.remove("R3")                        # middle
        self.assertEqual(ids(queue), ["R1", "R2", "R4", "R5"])
        queue.remove("R1")                        # front
        self.assertEqual(queue.peek().request_id, "R2")
        queue.remove("R5")                        # back
        queue.enqueue(request("R6", 6))           # tail pointer still right
        self.assertEqual(ids(queue), ["R2", "R4", "R6"])
        with self.assertRaises(UnknownIdError):
            queue.remove("R9")
        self.assertEqual(len(queue), 3)

    def test_remove_only_item(self):
        queue = RoutineQueue()
        queue.enqueue(request("R1", 1))
        queue.remove("R1")
        self.assertTrue(queue.is_empty())
        queue.enqueue(request("R2", 2))
        self.assertEqual(ids(queue), ["R2"])


if __name__ == "__main__":
    unittest.main()
