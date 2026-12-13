"""Re-record tests/expected/*.out from the sample scripts.

Only run this after a deliberate change to the output format, and read the
diff before committing it:  python3 -m tests.make_expected
"""
import os

from tests.support import EXPECTED, SAMPLE_RUNS, sample_output


def main():
    os.makedirs(EXPECTED, exist_ok=True)
    for name, files, balanced in SAMPLE_RUNS:
        path = os.path.join(EXPECTED, name + ".out")
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(sample_output(files, balanced))
        print(f"wrote {os.path.relpath(path)}")


if __name__ == "__main__":
    main()
