"""FR-2.1: the plain binary search tree (insert, find, the four deletion cases)."""
import random
import unittest

from clede.errors import DuplicateIdError, EmptyStructureError, UnknownIdError
from clede.structures.bst import BinarySearchTree


def build(keys):
    tree = BinarySearchTree()
    for key in keys:
        tree.insert(key, f"value-{key}")
    return tree


def shape(node):
    """Nested tuples (key, left, right) for comparing tree shapes."""
    if node is None:
        return None
    return (node.key, shape(node.left), shape(node.right))


class EmptyTreeTest(unittest.TestCase):
    def test_empty_tree_operations(self):
        tree = BinarySearchTree()
        self.assertTrue(tree.is_empty())
        self.assertEqual(len(tree), 0)
        self.assertIsNone(tree.find(5))
        self.assertEqual(tree.keys(), [])
        self.assertEqual(tree.height(), 0)
        self.assertEqual(tree.render(), ["(empty)"])
        self.assertEqual(tree.search_path(5), ([], False))
        self.assertTrue(tree.is_valid())

    def test_delete_from_empty_tree_is_rejected(self):
        with self.assertRaises(EmptyStructureError):
            BinarySearchTree().delete(5)


class InsertFindTest(unittest.TestCase):
    def test_insert_and_find(self):
        tree = build([50, 30, 70, 20, 40])
        self.assertEqual(tree.find(40), "value-40")
        self.assertIsNone(tree.find(45))
        self.assertTrue(tree.contains(20))
        self.assertFalse(tree.contains(99))
        self.assertEqual(len(tree), 5)

    def test_in_order_walk_is_sorted(self):
        self.assertEqual(build([50, 30, 70, 20, 40, 60, 80]).keys(), [20, 30, 40, 50, 60, 70, 80])

    def test_string_keys_use_string_order(self):
        self.assertEqual(build(["P2", "P10", "P1"]).keys(), ["P1", "P10", "P2"])

    def test_duplicate_insert_is_rejected_and_tree_unchanged(self):
        tree = build([50, 30, 70])
        before = shape(tree.root)
        with self.assertRaises(DuplicateIdError):
            tree.insert(30, "again")
        self.assertEqual(shape(tree.root), before)
        self.assertEqual(len(tree), 3)
        self.assertEqual(tree.find(30), "value-30")

    def test_search_path(self):
        tree = build([50, 30, 70, 60])
        self.assertEqual(tree.search_path(60), ([50, 70, 60], True))
        self.assertEqual(tree.search_path(65), ([50, 70, 60], False))


class DeleteTest(unittest.TestCase):
    def setUp(self):
        #         50
        #      30     70
        #    20  40  60  80
        #              65
        self.tree = build([50, 30, 70, 20, 40, 60, 80, 65])

    def test_delete_leaf(self):
        report = self.tree.delete(20)
        self.assertEqual(report.case, "leaf")
        self.assertEqual(report.value, "value-20")
        self.assertEqual(shape(self.tree.root),
                         (50, (30, None, (40, None, None)),
                          (70, (60, None, (65, None, None)), (80, None, None))))

    def test_delete_node_with_only_right_child(self):
        report = self.tree.delete(60)
        self.assertEqual(report.case, "one child")
        self.assertEqual(shape(self.tree.root.right), (70, (65, None, None), (80, None, None)))

    def test_delete_node_with_only_left_child(self):
        self.tree.delete(40)
        report = self.tree.delete(30)          # 30 now has only 20
        self.assertEqual(report.case, "one child")
        self.assertEqual(shape(self.tree.root.left), (20, None, None))

    def test_delete_two_children_successor_deep(self):
        report = self.tree.delete(50)
        self.assertEqual(report.case, "two children")
        self.assertEqual(report.successor, 60)
        self.assertEqual(report.value, "value-50")
        self.assertEqual(self.tree.root.key, 60)
        self.assertEqual(self.tree.find(60), "value-60")
        self.assertEqual(shape(self.tree.root.right), (70, (65, None, None), (80, None, None)))
        self.assertTrue(self.tree.is_valid())

    def test_delete_two_children_successor_is_right_child(self):
        report = self.tree.delete(30)          # successor 40 is 30's right child
        self.assertEqual((report.case, report.successor), ("two children", 40))
        self.assertEqual(shape(self.tree.root.left), (40, (20, None, None), None))

    def test_delete_root_leaf_and_root_with_one_child(self):
        tree = build([1])
        self.assertEqual(tree.delete(1).case, "leaf")
        self.assertTrue(tree.is_empty())
        tree = build([1, 2])
        self.assertEqual(tree.delete(1).case, "one child")
        self.assertEqual(tree.root.key, 2)

    def test_delete_unknown_key_is_rejected_and_tree_unchanged(self):
        before = shape(self.tree.root)
        with self.assertRaises(UnknownIdError):
            self.tree.delete(99)
        self.assertEqual(shape(self.tree.root), before)
        self.assertEqual(len(self.tree), 8)

    def test_delete_everything(self):
        for key in [50, 30, 70, 20, 40, 60, 80, 65]:
            self.tree.delete(key)
            self.assertTrue(self.tree.is_valid())
        self.assertTrue(self.tree.is_empty())
        with self.assertRaises(EmptyStructureError):
            self.tree.delete(50)


class StressTest(unittest.TestCase):
    def test_sorted_inserts_make_a_deep_tree_without_recursion_errors(self):
        tree = build(range(3000))
        self.assertEqual(tree.height(), 3000)
        self.assertEqual(tree.find(2999), "value-2999")
        self.assertEqual(len(tree.render()), 3000)
        self.assertTrue(tree.is_valid())
        for key in range(3000):
            tree.delete(key)
        self.assertTrue(tree.is_empty())

    def test_random_operations_match_a_sorted_list(self):
        rng = random.Random(2304)
        tree = BinarySearchTree()
        reference = []
        for _ in range(3000):
            key = rng.randrange(400)
            if key in reference:
                if rng.random() < 0.5:
                    tree.delete(key)
                    reference.remove(key)
                else:
                    with self.assertRaises(DuplicateIdError):
                        tree.insert(key, key)
            else:
                tree.insert(key, key)
                reference.append(key)
            self.assertTrue(tree.is_valid())
        self.assertEqual(tree.keys(), sorted(reference))


if __name__ == "__main__":
    unittest.main()
