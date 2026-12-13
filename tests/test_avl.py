"""Bonus B-1: the AVL package index stays balanced; each rotation case is shown."""
import math
import random
import unittest

from clede.errors import DuplicateIdError, UnknownIdError
from clede.structures.bst import AVLTree
from tests.support import engine_with


def build(keys):
    tree = AVLTree()
    rotations = []
    for key in keys:
        rotations.extend(tree.insert(key, key))
    return tree, rotations


def shape(node):
    if node is None:
        return None
    return (node.key, shape(node.left), shape(node.right))


class RotationCasesTest(unittest.TestCase):
    def test_ll_case_single_right_rotation(self):
        tree, rotations = build([30, 20, 10])
        self.assertEqual(rotations, ["LL case at 30: right rotation"])
        self.assertEqual(shape(tree.root), (20, (10, None, None), (30, None, None)))

    def test_rr_case_single_left_rotation(self):
        tree, rotations = build([10, 20, 30])
        self.assertEqual(rotations, ["RR case at 10: left rotation"])
        self.assertEqual(shape(tree.root), (20, (10, None, None), (30, None, None)))

    def test_lr_case_double_rotation(self):
        tree, rotations = build([30, 10, 20])
        self.assertEqual(rotations, ["LR case at 30: left rotation at 10, then right rotation at 30"])
        self.assertEqual(shape(tree.root), (20, (10, None, None), (30, None, None)))

    def test_rl_case_double_rotation(self):
        tree, rotations = build([10, 30, 20])
        self.assertEqual(rotations, ["RL case at 10: right rotation at 30, then left rotation at 10"])
        self.assertEqual(shape(tree.root), (20, (10, None, None), (30, None, None)))

    def test_rotation_deeper_in_the_tree(self):
        tree, rotations = build([20, 10, 40, 30, 50, 45, 47])
        self.assertIn("LR case at 50: left rotation at 45, then right rotation at 50", rotations)
        self.assertTrue(tree.is_valid())

    def test_delete_triggers_rebalancing(self):
        tree, _ = build([20, 10, 30, 40])
        report = tree.delete(10)                    # 20 becomes right-heavy
        self.assertEqual(report.case, "leaf")
        self.assertEqual(report.rotations, ["RR case at 20: left rotation"])
        self.assertEqual(shape(tree.root), (30, (20, None, None), (40, None, None)))

    def test_delete_two_children_rebalances(self):
        tree, _ = build([40, 20, 60, 10, 30, 50, 70, 5])
        report = tree.delete(40)
        self.assertEqual((report.case, report.successor), ("two children", 50))
        self.assertTrue(tree.is_valid())
        self.assertEqual(tree.keys(), [5, 10, 20, 30, 50, 60, 70])

    def test_single_rotation_on_delete_when_child_is_balanced(self):
        tree, _ = build([20, 10, 30, 5, 15])
        report = tree.delete(30)                    # left child 10 has balance 0
        self.assertEqual(report.rotations, ["LL case at 20: right rotation"])
        self.assertTrue(tree.is_valid())


class BalanceTest(unittest.TestCase):
    def test_sorted_inserts_stay_logarithmic(self):
        tree, rotations = build(range(1023))
        self.assertEqual(tree.height(), 10)        # a perfect tree of 1023 keys
        self.assertTrue(rotations)
        self.assertTrue(tree.is_valid())

    def test_random_inserts_and_deletes_keep_the_avl_property(self):
        rng = random.Random(1201)
        tree = AVLTree()
        present = []
        for _ in range(4000):
            key = rng.randrange(1000)
            if key in present and rng.random() < 0.6:
                tree.delete(key)
                present.remove(key)
            elif key not in present:
                tree.insert(key, str(key))
                present.append(key)
            self.assertTrue(tree.is_valid())
            if present:
                self.assertLessEqual(tree.height(), 1.45 * math.log2(len(present) + 2))
        self.assertEqual(tree.keys(), sorted(present))

    def test_failed_operations_leave_the_tree_unchanged(self):
        tree, _ = build([2, 1, 3])
        before = shape(tree.root)
        with self.assertRaises(DuplicateIdError):
            tree.insert(1, "x")
        with self.assertRaises(UnknownIdError):
            tree.delete(9)
        self.assertEqual(shape(tree.root), before)
        self.assertEqual(len(tree), 3)


class EngineAvlTest(unittest.TestCase):
    def test_package_commands_report_rotations(self):
        engine = engine_with("VERTEX Hub")
        engine.execute("PACKAGE K10 Hub")
        engine.execute("PACKAGE K20 Hub")
        outcome = engine.execute("PACKAGE K30 Hub")
        self.assertIn("  AVL rebalance: RR case at K10: left rotation", outcome.lines)
        tree = engine.execute("SHOW TREE").lines
        self.assertEqual(tree[0], "package index: AVL tree, 3 packages, height 2")
        self.assertEqual(tree[1], "  K20 (h=2, bf=0)")

    def test_plain_bst_mode_does_not_rotate(self):
        engine = engine_with("VERTEX Hub", balanced=False)
        for key in ("K10", "K20", "K30"):
            self.assertEqual(len(engine.execute(f"PACKAGE {key} Hub").lines), 1 if key != "K10" else 2)
        self.assertEqual(engine.execute("SHOW TREE").lines[0],
                         "package index: plain BST, 3 packages, height 3")


if __name__ == "__main__":
    unittest.main()
