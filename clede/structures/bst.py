"""Package index (FR-2.1): a binary search tree, and its AVL form (bonus B-1).

Both trees map a key to a value. Keys are compared with < and ==, so
string IDs are ordered character by character ("P10" < "P2").

BinarySearchTree does no balancing. Its insert, find, delete and traversal
are iterative, so even a list-shaped tree (keys inserted in sorted order)
cannot hit Python's recursion limit.

AVLTree keeps |height(left) - height(right)| <= 1 at every node by rotating
after each insert and delete. Its height is O(log n), so its recursive
insert and delete are safe.

delete() returns a DeleteReport that names the case that applied:
  "leaf"          the node has no children: it is unlinked;
  "one child"     the node is replaced by its only child;
  "two children"  the node takes the key and value of its in-order
                  successor (the smallest key in its right subtree), and
                  that successor, which has no left child, is removed.
"""
from __future__ import annotations

from ..errors import DuplicateIdError, EmptyStructureError, UnknownIdError


class TreeNode:
    __slots__ = ("key", "value", "left", "right", "height")

    def __init__(self, key, value):
        self.key = key
        self.value = value
        self.left = None
        self.right = None
        self.height = 1  # a leaf has height 1; an empty subtree has height 0


def _height(node):
    return node.height if node is not None else 0


class DeleteReport:
    """What delete() did: the removed key and value, the case, rotations."""

    __slots__ = ("key", "value", "case", "successor", "rotations")

    def __init__(self):
        self.key = None
        self.value = None
        self.case = None
        self.successor = None
        self.rotations = []

    def describe(self):
        if self.case == "two children":
            return f"two children; replaced by in-order successor {self.successor}"
        return self.case


class BinarySearchTree:
    """Ordinary (unbalanced) binary search tree."""

    kind = "plain BST"

    def __init__(self):
        self.root = None
        self._size = 0

    def __len__(self):
        return self._size

    def is_empty(self):
        return self.root is None

    # ----- search -----------------------------------------------------------

    def find(self, key):
        """Return the value stored under key, or None if key is absent."""
        node = self.root
        while node is not None:
            if key == node.key:
                return node.value
            node = node.left if key < node.key else node.right
        return None

    def contains(self, key):
        return self.search_path(key)[1]

    def search_path(self, key):
        """Return (keys visited from the root, found?) for a lookup of key."""
        visited = []
        node = self.root
        while node is not None:
            visited.append(node.key)
            if key == node.key:
                return visited, True
            node = node.left if key < node.key else node.right
        return visited, False

    # ----- insert -----------------------------------------------------------

    def insert(self, key, value):
        """Insert key -> value; return the rotations made (none in a plain BST).

        Raises DuplicateIdError if key is already present; the tree is unchanged.
        """
        new = TreeNode(key, value)
        if self.root is None:
            self.root = new
        else:
            node = self.root
            while True:
                if key == node.key:
                    raise DuplicateIdError(f"key {key} is already in the tree")
                if key < node.key:
                    if node.left is None:
                        node.left = new
                        break
                    node = node.left
                else:
                    if node.right is None:
                        node.right = new
                        break
                    node = node.right
        self._size += 1
        return []

    # ----- delete -----------------------------------------------------------

    def delete(self, key):
        """Remove key and return a DeleteReport.

        Raises EmptyStructureError on an empty tree and UnknownIdError if key
        is absent; in both cases the tree is unchanged.
        """
        if self.root is None:
            raise EmptyStructureError("the tree is empty")
        parent = None
        node = self.root
        while node is not None and node.key != key:
            parent = node
            node = node.left if key < node.key else node.right
        if node is None:
            raise UnknownIdError(f"key {key} is not in the tree")

        report = DeleteReport()
        report.key, report.value = node.key, node.value
        if node.left is None and node.right is None:
            report.case = "leaf"
            self._replace_child(parent, node, None)
        elif node.left is None or node.right is None:
            report.case = "one child"
            child = node.left if node.left is not None else node.right
            self._replace_child(parent, node, child)
        else:
            report.case = "two children"
            successor_parent = node
            successor = node.right
            while successor.left is not None:
                successor_parent = successor
                successor = successor.left
            report.successor = successor.key
            # The successor has no left child: splice it out by its right child.
            if successor_parent is node:
                successor_parent.right = successor.right
            else:
                successor_parent.left = successor.right
            node.key, node.value = successor.key, successor.value
        self._size -= 1
        return report

    def _replace_child(self, parent, node, child):
        if parent is None:
            self.root = child
        elif parent.left is node:
            parent.left = child
        else:
            parent.right = child

    # ----- traversal and display -----------------------------------------------

    def items(self):
        """Yield (key, value) pairs in ascending key order (in-order walk)."""
        stack = []
        node = self.root
        while stack or node is not None:
            while node is not None:
                stack.append(node)
                node = node.left
            node = stack.pop()
            yield node.key, node.value
            node = node.right

    def keys(self):
        return [key for key, _ in self.items()]

    def values(self):
        return [value for _, value in self.items()]

    def height(self):
        self._refresh_heights()
        return _height(self.root)

    def _refresh_heights(self):
        """Recompute every node's height (a plain BST does not maintain them)."""
        if self.root is None:
            return
        stack = [(self.root, False)]
        while stack:
            node, children_done = stack.pop()
            if children_done:
                node.height = 1 + max(_height(node.left), _height(node.right))
            else:
                stack.append((node, True))
                if node.left is not None:
                    stack.append((node.left, False))
                if node.right is not None:
                    stack.append((node.right, False))

    def render(self):
        """Return the tree as text lines: one node per line, children indented."""
        if self.root is None:
            return ["(empty)"]
        self._refresh_heights()
        lines = []
        # Each stack entry: node, prefix for its line, "L: "/"R: " label, is last child?
        stack = [(self.root, "", "", True)]
        while stack:
            node, prefix, label, is_last = stack.pop()
            balance = _height(node.left) - _height(node.right)
            text = f"{node.key} (h={node.height}, bf={balance:+d})" if balance else f"{node.key} (h={node.height}, bf=0)"
            if node is self.root:
                lines.append(text)
                child_prefix = ""
            else:
                lines.append(prefix + ("`-- " if is_last else "|-- ") + label + text)
                child_prefix = prefix + ("    " if is_last else "|   ")
            children = []
            if node.left is not None:
                children.append(("L: ", node.left))
            if node.right is not None:
                children.append(("R: ", node.right))
            # Push in reverse so the left child is printed first.
            for i in range(len(children) - 1, -1, -1):
                child_label, child = children[i]
                stack.append((child, child_prefix, child_label, i == len(children) - 1))
        return lines

    def is_valid(self):
        """Check the search-tree order and the size counter."""
        count = 0
        stack = [(self.root, None, None)]
        while stack:
            node, low, high = stack.pop()
            if node is None:
                continue
            if low is not None and not low < node.key:
                return False
            if high is not None and not node.key < high:
                return False
            count += 1
            stack.append((node.left, low, node.key))
            stack.append((node.right, node.key, high))
        return count == self._size


class AVLTree(BinarySearchTree):
    """Self-balancing BST (bonus B-1). insert/delete report their rotations.

    Rotation cases, named after where the taller grandchild sits:
      LL: left child's left subtree too tall    -> one right rotation
      RR: right child's right subtree too tall  -> one left rotation
      LR: left child's right subtree too tall   -> left rotation at the
          child, then right rotation at the node
      RL: right child's left subtree too tall   -> right rotation at the
          child, then left rotation at the node
    """

    kind = "AVL tree"

    def insert(self, key, value):
        rotations = []
        self.root = self._insert(self.root, key, value, rotations)
        self._size += 1
        return rotations

    def _insert(self, node, key, value, rotations):
        if node is None:
            return TreeNode(key, value)
        if key == node.key:
            # Raised before any link changes, so the tree is untouched.
            raise DuplicateIdError(f"key {key} is already in the tree")
        if key < node.key:
            node.left = self._insert(node.left, key, value, rotations)
        else:
            node.right = self._insert(node.right, key, value, rotations)
        return self._rebalance(node, rotations)

    def delete(self, key):
        if self.root is None:
            raise EmptyStructureError("the tree is empty")
        report = DeleteReport()
        self.root = self._delete(self.root, key, report)
        self._size -= 1
        return report

    def _delete(self, node, key, report):
        if node is None:
            raise UnknownIdError(f"key {key} is not in the tree")
        if key < node.key:
            node.left = self._delete(node.left, key, report)
        elif node.key < key:
            node.right = self._delete(node.right, key, report)
        else:
            report.key, report.value = node.key, node.value
            if node.left is None and node.right is None:
                report.case = "leaf"
                return None
            if node.left is None or node.right is None:
                report.case = "one child"
                return node.left if node.left is not None else node.right
            report.case = "two children"
            successor = node.right
            while successor.left is not None:
                successor = successor.left
            report.successor = successor.key
            node.key, node.value = successor.key, successor.value
            node.right = self._remove_min(node.right, report.rotations)
        return self._rebalance(node, report.rotations)

    def _remove_min(self, node, rotations):
        if node.left is None:
            return node.right
        node.left = self._remove_min(node.left, rotations)
        return self._rebalance(node, rotations)

    def _refresh_heights(self):
        pass  # heights are kept up to date by every insert and delete

    # ----- balancing ------------------------------------------------------------

    @staticmethod
    def _update(node):
        node.height = 1 + max(_height(node.left), _height(node.right))

    def _rotate_right(self, top):
        new_top = top.left
        top.left = new_top.right
        new_top.right = top
        self._update(top)
        self._update(new_top)
        return new_top

    def _rotate_left(self, top):
        new_top = top.right
        top.right = new_top.left
        new_top.left = top
        self._update(top)
        self._update(new_top)
        return new_top

    def _rebalance(self, node, rotations):
        self._update(node)
        balance = _height(node.left) - _height(node.right)
        if balance > 1:
            child = node.left
            if _height(child.left) >= _height(child.right):
                rotations.append(f"LL case at {node.key}: right rotation")
                return self._rotate_right(node)
            rotations.append(f"LR case at {node.key}: left rotation at {child.key}, "
                             f"then right rotation at {node.key}")
            node.left = self._rotate_left(child)
            return self._rotate_right(node)
        if balance < -1:
            child = node.right
            if _height(child.right) >= _height(child.left):
                rotations.append(f"RR case at {node.key}: left rotation")
                return self._rotate_left(node)
            rotations.append(f"RL case at {node.key}: right rotation at {child.key}, "
                             f"then left rotation at {node.key}")
            node.right = self._rotate_right(child)
            return self._rotate_left(node)
        return node

    def is_valid(self):
        """Check order, size, stored heights and the AVL balance condition."""
        return super().is_valid() and self._checked_height(self.root) >= 0

    def _checked_height(self, node):
        """Return the true height of node's subtree, or -1 if anything is off."""
        if node is None:
            return 0
        left = self._checked_height(node.left)
        right = self._checked_height(node.right)
        if left < 0 or right < 0 or abs(left - right) > 1:
            return -1
        height = 1 + max(left, right)
        return height if height == node.height else -1
