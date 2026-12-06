import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from csv_checkup import inspect_csv


CLI = Path(__file__).with_name("csv_checkup.py")


class CsvCheckupTest(unittest.TestCase):
    def setUp(self):
        scope = tempfile.TemporaryDirectory()
        self.addCleanup(scope.cleanup)
        self.path = Path(scope.name) / "sensitive-filename.csv"

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(CLI), str(self.path), *args],
            text=True,
            capture_output=True,
            check=False,
        )

    def test_multiline_bom_crlf_and_semicolon(self):
        self.path.write_bytes('\ufeffa;b\r\n"one; two\nthree";four\r\n'.encode("utf-8"))
        result = inspect_csv(self.path, ";")
        self.assertTrue(result.ok)
        self.assertTrue(result.complete)
        self.assertEqual((result.columns, result.data_rows), (2, 1))

    def test_validation_reports_physical_line_ranges_without_values(self):
        self.path.write_text('secret_name, secret_name,\n"private\ntext",2\n', encoding="utf-8")
        cli = self.run_cli("--json")
        self.assertEqual(cli.returncode, 1)
        result = json.loads(cli.stdout)
        self.assertEqual([x["code"] for x in result["issues"]], ["duplicate-header", "empty-header", "row-width"])
        self.assertEqual((result["issues"][-1]["line"], result["issues"][-1]["end_line"]), (2, 3))
        self.assertNotIn("sensitive-filename", cli.stdout + cli.stderr)
        self.assertNotIn("secret_name", cli.stdout + cli.stderr)
        self.assertNotIn("private", cli.stdout + cli.stderr)

    def test_issue_limit_preserves_the_total(self):
        self.path.write_text("a,b\n1\n2\n3\n", encoding="utf-8")
        result = inspect_csv(self.path, max_issues=1)
        self.assertEqual(len(result.issues), 1)
        self.assertEqual(result.issue_count, 3)

    def test_invalid_encoding_is_reported_without_echoing_input(self):
        self.path.write_bytes(b"col\n\xffclient_data\n")
        cli = self.run_cli()
        self.assertEqual(cli.returncode, 1)
        self.assertIn("encoding:", cli.stdout)
        self.assertNotIn("client_data", cli.stdout + cli.stderr)

    def test_open_quote_stops_the_scan(self):
        self.path.write_text('one,two\n"not finished\n', encoding="utf-8")
        result = inspect_csv(self.path)
        self.assertFalse(result.complete)
        self.assertEqual(result.issues[0].code, "csv-syntax")
        self.assertEqual(result.issues[0].line, 2)

    def test_missing_header_is_a_data_issue(self):
        self.path.write_bytes(b"")
        result = inspect_csv(self.path)
        self.assertFalse(result.complete)
        self.assertEqual(result.issues[0].code, "missing-header")

    def test_all_details_can_be_hidden_without_losing_exit_status(self):
        cli = self.run_cli("--max-issues", "0", "--json")
        self.assertEqual(cli.returncode, 2)
        result = json.loads(cli.stdout)
        self.assertTrue(result["file_error"])
        self.assertEqual(result["issues"], [])
        self.assertEqual(result["issue_count"], 1)


if __name__ == "__main__":
    unittest.main()
