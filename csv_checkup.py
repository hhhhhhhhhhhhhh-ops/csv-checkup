"""Report structural CSV errors without printing paths, headers, or cell data."""

import argparse
import csv
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class Issue:
    code: str
    message: str
    line: int | None = None
    end_line: int | None = None


@dataclass
class Result:
    columns: int = 0
    data_rows: int = 0
    issue_count: int = 0
    complete: bool = True
    file_error: bool = False
    issues: list[Issue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.issue_count == 0


def inspect_csv(path: Path, delimiter: str = ",", max_issues: int = 20) -> Result:
    """Scan once; retain at most max_issues entries and count all findings."""
    result = Result()

    def add(code, message, line=None, end_line=None):
        result.issue_count += 1
        if len(result.issues) < max_issues:
            result.issues.append(Issue(code, message, line, end_line))

    first_line = 1
    try:
        # newline="" lets the CSV parser handle quoted multiline values and CRLF.
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, delimiter=delimiter, strict=True)
            header = next(reader, None)
            if not header:
                add("missing-header", "The first record must contain column headers.", 1, 1)
                result.complete = False
                return result

            result.columns = len(header)
            seen = {}
            for column, value in enumerate(header, 1):
                name = value.strip()
                if not name:
                    add("empty-header", f"Header column {column} is empty.", 1, reader.line_num)
                elif name in seen:
                    add(
                        "duplicate-header",
                        f"Header columns {seen[name]} and {column} have the same name.",
                        1,
                        reader.line_num,
                    )
                else:
                    seen[name] = column

            while True:
                first_line = reader.line_num + 1
                row = next(reader, None)
                if row is None:
                    break
                result.data_rows += 1
                if len(row) != result.columns:
                    add(
                        "row-width",
                        f"Expected {result.columns} fields; found {len(row)}.",
                        first_line,
                        reader.line_num,
                    )
    except UnicodeError:
        # Decoding can read ahead; avoid guessing the physical line number.
        add("encoding", "Input is not valid UTF-8 (a UTF-8 BOM is allowed).")
        result.complete = False
    except csv.Error:
        add("csv-syntax", "CSV parsing stopped: invalid quoting or a field exceeds the parser limit.", first_line, reader.line_num)
        result.complete = False
    except OSError:
        add("file-error", "Could not open or read the input file.")
        result.file_error = True
        result.complete = False
    return result


def present_text(result: Result) -> None:
    for issue in result.issues:
        where = ""
        if issue.line is not None:
            span = str(issue.line)
            if issue.end_line is not None and issue.end_line != issue.line:
                span += f"-{issue.end_line}"
            where = f"line {span}: "
        print(f"{where}{issue.code}: {issue.message}")

    omitted = result.issue_count - len(result.issues)
    if omitted:
        print(f"{omitted} more issue(s) not shown.")
    status = "Scan stopped" if not result.complete else "Scan complete"
    print(f"{status}: {result.data_rows} data row(s), {result.columns} column(s), {result.issue_count} issue(s).")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="Local UTF-8 CSV file")
    parser.add_argument("--delimiter", choices=("comma", "semicolon", "tab"), default="comma")
    parser.add_argument("--max-issues", type=int, default=20, help="Max displayed findings; zero shows counts only")
    parser.add_argument("--json", action="store_true", help="Write machine-readable results to standard output")
    args = parser.parse_args(argv)
    if args.max_issues < 0:
        parser.error("--max-issues cannot be negative.")

    delimiters = {"comma": ",", "semicolon": ";", "tab": "\t"}
    result = inspect_csv(args.file, delimiters[args.delimiter], args.max_issues)
    if args.json:
        print(json.dumps({**asdict(result), "ok": result.ok}))
    else:
        present_text(result)

    if not result.ok:
        return 2 if result.file_error else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
