"""End to end: the sample scripts give their recorded output, and the CLI runs."""
import os
import subprocess
import sys
import tempfile
import unittest

from tests.support import EXPECTED, ROOT, SAMPLE_RUNS, SAMPLES, sample_output


class SampleOutputTest(unittest.TestCase):
    def test_samples_match_recorded_output(self):
        for name, files, balanced in SAMPLE_RUNS:
            with self.subTest(sample=name):
                with open(os.path.join(EXPECTED, name + ".out"), encoding="utf-8") as handle:
                    expected = handle.read()
                self.assertEqual(sample_output(files, balanced), expected)

    def test_samples_are_deterministic(self):
        for name, files, balanced in SAMPLE_RUNS:
            with self.subTest(sample=name):
                self.assertEqual(sample_output(files, balanced), sample_output(files, balanced))

    def test_no_internal_errors_in_samples(self):
        for name, files, balanced in SAMPLE_RUNS:
            with self.subTest(sample=name):
                self.assertNotIn("internal error", sample_output(files, balanced))


class CommandLineTest(unittest.TestCase):
    def cli(self, *args, stdin=""):
        return subprocess.run([sys.executable, "-m", "clede", *args], cwd=ROOT, input=stdin,
                              capture_output=True, text=True, timeout=60)

    def test_reference_scenario_from_the_command_line(self):
        result = self.cli(os.path.join(SAMPLES, "reference_scenario.txt"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("DISPATCHED: E1 (emergency, urgency 5) -> V1 at A\n      route A-B-C-D, cost 7", result.stdout)
        self.assertIn("COMPLETED: E1 by V1; V1 is available at D", result.stdout)

    def test_commands_from_stdin(self):
        result = self.cli(stdin="VERTEX A B\nROAD A B 4\nROUTE B A\nQUIT\nVERTEX C\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ROUTE B -> A: B-A, cost 4", result.stdout)
        self.assertNotIn("VERTEX C", result.stdout)                     # QUIT stops reading

    def test_missing_script_file(self):
        result = self.cli("no_such_file.txt")
        self.assertEqual(result.returncode, 2)
        self.assertIn("cannot read no_such_file.txt", result.stderr)

    def test_windows_notepad_file(self):
        # UTF-8 byte-order mark, CRLF line endings and tabs, as Notepad may save them.
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "notepad.txt")
            with open(path, "wb") as handle:
                handle.write(b"\xef\xbb\xbfVERTEX A B\r\nROAD\tA  B 3\r\nROUTE A B\r\n")
            result = self.cli(path)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("ERROR", result.stdout)
        self.assertIn("ROUTE A -> B: A-B, cost 3", result.stdout)

    def test_bst_flag(self):
        result = self.cli("--bst", os.path.join(SAMPLES, "bst_deletions.txt"))
        self.assertIn("package index: plain BST", result.stdout)


if __name__ == "__main__":
    unittest.main()
