"""Shared helpers for the tests."""
from __future__ import annotations

import io
import os

from clede.cli import run_lines
from clede.engine import Engine

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")
EXPECTED = os.path.join(ROOT, "tests", "expected")

REFERENCE_MAP = """
VERTEX A B C D
ROAD A B 2
ROAD B C 3
ROAD A C 8
ROAD C D 2
ROAD B D 7
"""

# (expected-output name, sample files in order, AVL index?)
SAMPLE_RUNS = [
    ("reference_scenario", ["reference_scenario.txt"], True),
    ("demo_day", ["campus_map.txt", "demo_day.txt"], True),
    ("bst_deletions", ["bst_deletions.txt"], False),
    ("bonus_b1_avl", ["bonus_b1_avl.txt"], True),
    ("bonus_b2_closures", ["bonus_b2_closures.txt"], True),
    ("bonus_b3_loading", ["bonus_b3_loading.txt"], True),
    ("bonus_b4_windows", ["bonus_b4_windows.txt"], True),
]


def run(engine, script):
    """Run each line of script; return the list of Outcomes (blank lines skipped)."""
    outcomes = []
    for line in script.strip().splitlines():
        outcome = engine.execute(line)
        if outcome is not None:
            outcomes.append(outcome)
    return outcomes


def last(engine, line):
    """Run one command and return its Outcome."""
    return engine.execute(line)


def engine_with(script, balanced=True):
    engine = Engine(balanced_index=balanced)
    for outcome in run(engine, script):
        assert outcome.ok, f"setup command failed: {outcome.command}: {outcome.lines}"
    return engine


def sample_output(files, balanced=True):
    """Run sample files through the CLI loop on one engine; return the text printed."""
    engine = Engine(balanced_index=balanced)
    buffer = io.StringIO()
    for name in files:
        with open(os.path.join(SAMPLES, name), encoding="utf-8") as handle:
            run_lines(engine, handle.read().splitlines(), buffer)
    return buffer.getvalue()


def state_snapshot(engine):
    """Text of every inspection view; equal snapshots mean equal visible state."""
    views = []
    for command in ("SHOW REQUESTS", "SHOW VEHICLES", "SHOW PACKAGES", "SHOW TREE",
                    "SHOW QUEUES", "SHOW MAP"):
        method = engine._show
        views.append("\n".join(method(command.split()[1:]).lines))
    return "\n".join(views)
