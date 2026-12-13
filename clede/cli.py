"""Console front end.

  python3 -m clede [--bst] [-i] [script ...]

Scripts run in the order given, sharing one simulation; each command is
echoed as "#<event> <command>" with its result indented below. With no
script and a terminal on stdin, or with -i after the scripts, commands are
read interactively. With no script and piped stdin, stdin is run as a script.
Input may be UTF-8 with or without a byte-order mark, with any line endings.
"""
from __future__ import annotations

import argparse
import io
import sys

from .engine import Engine, strip_comment

QUIT_WORDS = ("QUIT", "EXIT")


def format_outcome(outcome, echo=True):
    lines = [f"#{outcome.event} {outcome.command}"] if echo else []
    lines.extend("    " + line for line in outcome.lines)
    return "\n".join(lines)


def run_lines(engine, lines, out, echo=True):
    """Run each line; return False if a QUIT/EXIT line stopped the run."""
    for line in lines:
        if strip_comment(line).upper() in QUIT_WORDS:
            return False
        outcome = engine.execute(line)
        if outcome is not None:
            print(format_outcome(outcome, echo), file=out)
    return True


def run_script_text(text, balanced_index=True):
    """Run a whole script on a fresh engine and return the printed output."""
    engine = Engine(balanced_index=balanced_index)
    buffer = io.StringIO()
    run_lines(engine, text.splitlines(), buffer)
    return buffer.getvalue()


def interactive(engine, out):
    print("Campus Logistics and Emergency Dispatch Engine. "
          "Type HELP for commands, QUIT to leave.", file=out)
    while True:
        try:
            line = input(f"clede #{engine.event + 1}> ")
        except (EOFError, KeyboardInterrupt):
            print(file=out)
            return
        if strip_comment(line).upper() in QUIT_WORDS:
            return
        outcome = engine.execute(line)
        if outcome is not None:
            print(format_outcome(outcome, echo=False), file=out)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python3 -m clede",
        description="Campus Logistics and Emergency Dispatch Engine (CLEDE).")
    parser.add_argument("scripts", nargs="*", help="command files to run, in order")
    parser.add_argument("-i", "--interactive", action="store_true",
                        help="read commands from the keyboard after the scripts")
    parser.add_argument("--bst", action="store_true",
                        help="use a plain BST for the package index instead of the AVL tree")
    options = parser.parse_args(argv)

    out = sys.stdout
    if hasattr(out, "reconfigure"):
        out.reconfigure(errors="backslashreplace")  # never fail on odd characters

    texts = []
    for path in options.scripts:
        try:
            with open(path, encoding="utf-8-sig", errors="replace") as handle:
                texts.append(handle.read())
        except OSError as exc:
            print(f"error: cannot read {path}: {exc.strerror}", file=sys.stderr)
            return 2

    engine = Engine(balanced_index=not options.bst)
    for text in texts:
        if not run_lines(engine, text.splitlines(), out):
            return 0
    if options.interactive or (not options.scripts and sys.stdin.isatty()):
        interactive(engine, out)
    elif not options.scripts:
        stdin = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8-sig", errors="replace")
        run_lines(engine, stdin, out)
    return 0
