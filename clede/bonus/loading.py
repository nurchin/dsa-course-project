"""Bonus B-3: 0/1 package loading by dynamic programming.

One van has an integer weight capacity C. Each package i has an integer
weight w_i >= 1 and a value v_i >= 0 and is either loaded whole or not at
all. Choose packages with total weight <= C and the largest total value.

Table: best[i][c] = the largest value using only the first i packages with
capacity c.

  best[0][c] = 0
  best[i][c] = best[i-1][c]                              (leave package i)
             or best[i-1][c - w_i] + v_i  if w_i <= c    (load package i)
             whichever is larger; on a tie package i is left out.

The answer is best[n][C]. Walking back from i = n, package i was loaded
exactly when best[i][c] != best[i-1][c]; then c drops by w_i.
Time and memory are O(n * C).

Tie rule: when an optimal load exists without package i, package i is
left out. Packages are taken in ascending ID order and decided from the
last back, so among equally valuable loads the one that leaves out the
packages with larger IDs is chosen.
"""
from __future__ import annotations

from ..errors import InvalidInputError

MAX_CAPACITY = 10000


class LoadItem:
    __slots__ = ("item_id", "weight", "value")

    def __init__(self, item_id, weight, value):
        self.item_id = item_id
        self.weight = weight
        self.value = value


class LoadPlan:
    def __init__(self, capacity, chosen, considered):
        self.capacity = capacity
        self.chosen = chosen              # LoadItems, in input order
        self.considered = considered      # every LoadItem offered
        self.total_weight = sum(item.weight for item in chosen)
        self.total_value = sum(item.value for item in chosen)


def plan_load(items, capacity):
    """Return the LoadPlan of greatest total value within capacity."""
    if capacity < 0 or capacity > MAX_CAPACITY:
        raise InvalidInputError(f"capacity must be an integer from 0 to {MAX_CAPACITY}")
    for item in items:
        if item.weight < 1:
            raise InvalidInputError(f"weight of {item.item_id} must be at least 1")
        if item.value < 0:
            raise InvalidInputError(f"value of {item.item_id} must not be negative")

    count = len(items)
    best = [[0] * (capacity + 1) for _ in range(count + 1)]
    for i in range(1, count + 1):
        weight = items[i - 1].weight
        value = items[i - 1].value
        above = best[i - 1]
        row = best[i]
        for c in range(capacity + 1):
            row[c] = above[c]
            if weight <= c and above[c - weight] + value > row[c]:
                row[c] = above[c - weight] + value

    chosen_backwards = []
    c = capacity
    for i in range(count, 0, -1):
        if best[i][c] != best[i - 1][c]:
            chosen_backwards.append(items[i - 1])
            c -= items[i - 1].weight
    chosen = [chosen_backwards[i] for i in range(len(chosen_backwards) - 1, -1, -1)]
    return LoadPlan(capacity, chosen, list(items))
