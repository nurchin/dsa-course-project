# Campus Logistics and Emergency Dispatch Engine (CLEDE)

Fall 2026 Data Structures & Algorithms (CSCI-2304 - 11146), course project version 1.

**Group 10**, submission file `Group10-CLEDE.zip`.

A deterministic, command-driven console simulation that dispatches campus
service vehicles to routine deliveries and emergencies over a static road map.

## Team

Group 10 has two members.

| Member | Student ID |
|--------|------------|
| Murad Aghamirzayev | 17488 |
| Nurchin Mammadli | 19764 |

## Language and version

Python 3, tested with **Python 3.10.11**, 3.11 and 3.12 (3.8 or newer should work).
Only the standard library is used; there is nothing to install.

All required structures are our own code: the BST/AVL tree, the vehicle
linked list, the FIFO queue, the binary heap, the adjacency-list graph with
Dijkstra, and the audit doubly linked list. Python lists are used only as raw
array storage (the heap array, the graph's vertex array, the arrival-order
record of requests, the dynamic-programming table), which the specification
allows. No `heapq`, `collections.deque`, `bisect`, `sorted`, graph library or
similar replaces any of them. The only built-in dictionaries map command
keywords to the functions that handle them; they store no simulation data.

## Build

Python needs no build step. To check that every file compiles:

```
python3 -m compileall -q clede tests
```

On Windows, write `python` (or `py`) wherever this README says `python3`.

## Run

Run the commands below from this folder (the one that contains `clede/`).

```
python3 -m clede samples/reference_scenario.txt                   # Section 4 reference scenario
python3 -m clede samples/campus_map.txt samples/demo_day.txt      # a full day on an 11-building campus
python3 -m clede --bst samples/bst_deletions.txt                  # FR-2.1 deletion cases on a plain BST
python3 -m clede                                                  # interactive: type commands, QUIT to leave
python3 -m clede -i samples/campus_map.txt                        # load the map, then continue interactively
```

Options:

| Option | Meaning |
|--------|---------|
| `script ...` | Command files, run in order on one shared simulation. |
| `-i`, `--interactive` | After the scripts, read commands from the keyboard. |
| `--bst` | Use the plain (unbalanced) BST for the package index instead of the AVL tree. |

With no script and a terminal, the program is interactive. With no script and
piped input (`python3 -m clede < file.txt`), it runs the input as a script.
Command files may be UTF-8 with or without a byte-order mark (as Windows
Notepad saves them), with Windows or Unix line endings, and with spaces or
tabs between words.

Each command is one **event**. In script mode the output shows `#<event> <command>`
followed by the result, indented. The same input always gives the same output.

## Command syntax

Keywords are case-insensitive; IDs are case-sensitive. Text after `#` is a comment.

| Command | Effect |
|---------|--------|
| `VERTEX <name> [<name> ...]` | Add buildings/intersections. |
| `ROAD <a> <b> <time>` | Add a two-way road; `time` is an integer >= 0. |
| `FREEZE` | Finish the map. The first `VEHICLE`, `PACKAGE`, `ROUTINE` or `EMERGENCY` also freezes it. |
| `VEHICLE <id> <vertex> ROUTINE\|EMERGENCY\|BOTH` | Add an available vehicle with its capabilities. |
| `PACKAGE <id> <destination> [<weight> <value>]` | Add a package to the index (weight/value default to 1, used by `LOAD`). |
| `REMOVE VEHICLE <id>` | Delete a vehicle (only when available). |
| `REMOVE PACKAGE <id>` | Delete a package (not while a pending or assigned request uses it). Prints the deletion case. |
| `FIND VEHICLE <id>` / `FIND PACKAGE <id>` | Look up; `FIND PACKAGE` prints the tree search path. |
| `ROUTINE <request id> <package id>` | New routine request; its destination is the package's destination. |
| `EMERGENCY <request id> <vertex> <urgency>` | New emergency; urgency 1 (lowest) to 5 (highest). |
| `DISPATCH` | Assign one pending request to one vehicle, or report that none is possible. |
| `COMPLETE <request id>` | Finish an assigned request; the vehicle becomes available at the destination. |
| `CANCEL <request id>` | Cancel a pending request. |
| `ROUTE <from> <to>` | Shortest route and its travel time, or "unreachable". |
| `SHOW REQUESTS` | All requests in arrival order, with state, vehicle, route and cost. |
| `SHOW REQUEST <id>` | One request in detail. |
| `SHOW VEHICLES` | The roster: location, capabilities, state, task. |
| `SHOW PACKAGES` | Packages in ascending ID order (in-order tree walk). |
| `SHOW TREE` | The package tree, with each node's height and balance factor. |
| `SHOW QUEUES` | Routine queue front to back; emergency heap in priority order and as its array. |
| `SHOW MAP` | Vertices, roads, travel times and closed roads. |
| `SHOW LOG` / `SHOW LOG LAST <n>` | The audit log oldest first / the newest `n` entries, newest first. |
| `VERIFY` | Cross-check every structure (tree rules, heap property, queue order, request/vehicle/package links). |
| `CLOSE <a> <b>` / `REOPEN <a> <b>` | Bonus B-2: close or reopen a road. |
| `LOAD <vehicle> <capacity>` | Bonus B-3: best 0/1 load of waiting packages for one van. |
| `WINDOWS <vehicle> <id>:<start>:<end> ...` | Bonus B-4: most non-overlapping service windows. |
| `HELP` | The command list. |
| `QUIT` / `EXIT` | Stop reading input. |

Reference scenario (from `samples/reference_scenario.txt`):

```
VERTEX A B C D
ROAD A B 2
ROAD B C 3
ROAD A C 8
ROAD C D 2
ROAD B D 7
VEHICLE V1 A BOTH
PACKAGE P1 C
ROUTINE R1 P1
EMERGENCY E1 D 5
DISPATCH        ->  DISPATCHED: E1 (emergency, urgency 5) -> V1 at A
                      route A-B-C-D, cost 7
COMPLETE E1     ->  COMPLETED: E1 by V1; V1 is available at D
SHOW REQUESTS   ->  R1 is still pending
```

## Rules and conventions

**IDs.** 1 to 32 characters: letters, digits, `_`, `-`, `.`, starting with a
letter or digit. Vertices, vehicles, packages and requests each have their own
namespace; routine and emergency requests share one. IDs are compared as
strings (`V10` comes before `V2`). A removed vehicle's or package's ID may be
used again; a request ID never can, because requests are kept for history.

**Rejected input.** Every rejected command prints `ERROR: <reason>`, is written
to the audit log, consumes an event number, and changes nothing. That covers
malformed commands (wrong argument count, non-integer or out-of-range numbers,
bad ID characters, unknown commands), unknown IDs, duplicate IDs, illegal state
changes, and changes to the frozen map. The program does not crash on any input.

**State changes.**

| Entity | Allowed transitions | Command |
|--------|--------------------|---------|
| Request | pending -> assigned | `DISPATCH` |
| | assigned -> completed | `COMPLETE` |
| | pending -> cancelled | `CANCEL` |
| Vehicle | available -> busy | `DISPATCH` |
| | busy -> available (moves to the destination) | `COMPLETE` |

Anything else is rejected, for example completing a pending request, cancelling
an assigned one, or removing a busy vehicle. A package can have at most one
pending or assigned request; once delivered it cannot be requested again; it
cannot be deleted while a pending or assigned request refers to it.

**Static map.** Roads are two-way. Travel times are integers >= 0; negative
times, self-loops and duplicate roads are rejected. After the map is frozen,
`VERTEX` and `ROAD` are rejected (closing roads, bonus B-2, only toggles
whether an existing road is usable).

**Dispatch rules** (`clede/dispatcher.py`).

1. Emergencies first, in heap order: urgency high to low, then arrival early to late.
   The first *serviceable* one is chosen.
2. If no emergency is serviceable, routine requests in FIFO order; the first
   serviceable one is chosen.
3. A request is serviceable when an available vehicle with the right capability
   has a route to its destination. Among those, the vehicle with the lowest
   route cost wins; equal costs go to the smaller vehicle ID.
4. Requests that were skipped stay pending in their original order. The output
   lists each one with the reason ("no available emergency-capable vehicle", or
   "unreachable from every available ... vehicle").
5. If nothing is serviceable: `NO ASSIGNMENT POSSIBLE` with the reasons.

A vehicle on a trip finishes it; trips are never interrupted. The vehicle's
location changes only at `COMPLETE`.

**Equal-cost routes.** Dijkstra settles vertices in order of distance, ties going
to the vertex added to the map first, and keeps the first route found when a
later one costs the same. So equal-cost choices are always made the same way,
and `ROUTE` prints exactly the route `DISPATCH` uses.

## Data structures

| Requirement | Structure | File | Main operations |
|-------------|-----------|------|-----------------|
| FR-2.1 Package index | Binary search tree; AVL tree by default (B-1) | `clede/structures/bst.py` | insert, find, delete: O(h); AVL keeps h = O(log n) |
| FR-2.2 Vehicle roster | Singly linked list with head and tail | `clede/structures/vehicle_list.py` | insert O(1) after duplicate check, find/update/delete O(n) |
| FR-3.1 Routine queue | Linked-list FIFO queue | `clede/structures/fifo_queue.py` | enqueue, dequeue, peek O(1); remove by ID O(n) |
| FR-3.2 Emergency queue | Array binary heap | `clede/structures/binary_heap.py` | insert, remove root O(log n); remove by ID O(n) |
| FR-4.1 Map and routing | Adjacency lists (linked edge nodes) + Dijkstra on our heap | `clede/structures/graph.py` | Dijkstra O((V + E) log V) |
| FR-5.1 Audit log | Append-only doubly linked list of frozen entries | `clede/structures/audit_log.py` | append O(1), walk forwards or backwards |
| FR-3.3 Dispatcher | Uses the queue, heap, roster and graph | `clede/dispatcher.py` | one Dijkstra per distinct vehicle location per `DISPATCH` |
| FR-1.1 Commands | Parser and state changes | `clede/engine.py`, `clede/cli.py` | |

Requests are also kept in an AVL tree keyed by request ID (for `COMPLETE` and
`CANCEL` lookups), and vertex names map to array indexes through an AVL tree.

**BST deletion cases** (`REMOVE PACKAGE` prints which one applied):
*leaf*: unlink the node; *one child*: the child takes the node's place;
*two children*: copy in the in-order successor (smallest key of the right
subtree) and remove that successor, which has at most one child. Deleting from
an empty index is rejected. `samples/bst_deletions.txt` shows all four.

## Bonus extensions

The specification accepts **at most two** bonus extensions for assessment.

**Claimed: B-1 and B-2.**

| Code | Extension | Demonstration | Tests |
|------|-----------|---------------|-------|
| **B-1** (claimed) | AVL package index: balanced after every insert and delete; LL, RR, LR and RL rotations are reported. | `python3 -m clede samples/bonus_b1_avl.txt` (and with `--bst` for the unbalanced shape) | `tests/test_avl.py` |
| **B-2** (claimed) | Dynamic road closures: `CLOSE`/`REOPEN`; closed roads are unusable by `ROUTE` and `DISPATCH`; routes are recomputed on demand. | `python3 -m clede samples/bonus_b2_closures.txt` | `tests/test_closures.py` |
| B-3 (also implemented, not claimed) | 0/1 package loading by dynamic programming. | `python3 -m clede samples/bonus_b3_loading.txt` | `tests/test_loading.py` |
| B-4 (also implemented, not claimed) | Greedy service windows, earliest finish time first. | `python3 -m clede samples/bonus_b4_windows.txt` | `tests/test_windows.py` |

**B-1 rotations.** After each insert or delete, every node on the path back to
the root updates its height and checks its balance factor
`height(left) - height(right)`:
LL (left child leans left) -> right rotation; RR -> left rotation;
LR (left child leans right) -> left rotation at the child, then right rotation;
RL -> right rotation at the child, then left rotation.

**B-2 details.** A closure affects both directions of the road. A trip that is
already assigned keeps its route (trips are not interrupted). Closing a closed
road, reopening an open one, or naming a road that does not exist is rejected.

**B-3 details.** `LOAD <vehicle> <capacity>` (capacity 0 to 10000) considers
every package that is not delivered and not on an assigned trip, in ascending ID
order. `best[i][c]` is the largest value using the first `i` packages within
capacity `c`; package `i` is taken only if that is strictly better. Tie rule:
when an optimal load exists without a package, that package is left out
(decided from the largest ID back). `LOAD` only plans; it changes no state.

**B-4 details.** Windows are half-open `[start, end)` with integer
`0 <= start < end`. Endpoint rule: a window may start exactly when the previous
one ends (`[1,3)` and `[3,5)` do not overlap). Tie rule: equal end times go to
the later start (the shorter window), then the smaller ID. The output lists
each window in greedy order with "take" or the reason it was skipped.

## Tests

From this folder:

```
python3 -m unittest discover -s tests -v
```

141 tests, all passing; they take about three seconds. They cover:

| File | What it checks |
|------|----------------|
| `test_bst.py` | empty tree, insert/find, duplicate keys, leaf / one-child / two-children deletion, a 3000-deep degenerate tree, random operations against a sorted list |
| `test_avl.py` | each rotation case on insert and delete, the AVL height bound under 4000 random operations |
| `test_vehicle_list.py` | insert order, lookup, status updates, deletion at head/middle/tail, empty list |
| `test_fifo_queue.py` | FIFO order, peek, empty queue, cancellation from any position |
| `test_binary_heap.py` | urgency then arrival order, equal priorities, empty heap, removal, random operations against sorting |
| `test_graph.py` | reference route, unreachable vertices, zero weights, negative weights, duplicates, frozen map, Dijkstra against Floyd-Warshall on random graphs |
| `test_closures.py` | B-2 changed routes, unreachable routes, reopening, dispatch with closures |
| `test_audit_log.py` | append-only, frozen entries, forward/backward walks, every command logged with increasing event numbers |
| `test_dispatcher.py` | reference scenario, emergency/routine ordering and ties, vehicle choice and ID ties, capabilities, bypassing unserviceable requests in place, no assignment possible, random sessions checked with `VERIFY` after every command |
| `test_reference_model.py` | the dispatcher against an independent model (plain dictionaries, Floyd-Warshall, brute-force rules) over 150 random sessions: every DISPATCH must pick the same request, vehicle and cost, and every COMPLETE, CANCEL, CLOSE, REOPEN and REMOVE must be accepted or rejected exactly as the model says |
| `test_engine.py` | duplicate IDs, unknown IDs, illegal state transitions, malformed input, empty operations, rejected commands leave the state unchanged, determinism, 3000 random garbage lines without a crash |
| `test_loading.py`, `test_windows.py` | B-3 and B-4 against brute force, tie and endpoint rules, bad input |
| `test_samples.py` | every sample script gives its recorded output in `tests/expected/`; the command line runs, including a Notepad-style file |

`tests/expected/*.out` holds the recorded output of each sample. After a
deliberate change to the output format, re-record it with
`python3 -m tests.make_expected` and review the difference.

## Files

```
clede/
  __main__.py, cli.py     command-line front end
  engine.py               command parsing, state changes, inspection, VERIFY
  dispatcher.py           FR-3.3 selection rules
  models.py               Package, Vehicle, Request records
  errors.py               rejection types
  structures/             bst.py, vehicle_list.py, fifo_queue.py, binary_heap.py,
                          graph.py, audit_log.py, sorting.py (merge sort for B-4)
  bonus/                  loading.py (B-3), windows.py (B-4)
samples/                  reference scenario, campus map, demo day, BST and bonus demos
tests/                    unit tests and recorded sample outputs
```

## Contributions

| Member | Contribution |
|--------|--------------|
| Murad Aghamirzayev (17488) | Campus graph and Dijkstra routing (FR-4.1), road closures (B-2), integrated dispatcher (FR-3.3), command interface and state model (FR-1.1), audit log (FR-5.1), sample inputs, end-to-end and dispatcher tests |
| Nurchin Mammadli (19764) | Package index BST and AVL tree (FR-2.1, B-1), vehicle linked list (FR-2.2), routine FIFO queue (FR-3.1), emergency binary heap (FR-3.2), 0/1 loading (B-3), service windows (B-4), unit tests for these structures |
