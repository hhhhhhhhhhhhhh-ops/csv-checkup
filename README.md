# CSV Checkup

Check the shape of a local CSV before importing it into a spreadsheet or pipeline. CSV Checkup prints only line and column numbers, field counts and generic diagnostics, never the input path, header names or cell values. It reads one file, uses no third-party packages, and makes no network requests.

## Run

Requires Python 3.10 or later. Run from this directory; on Windows, use `py -3` instead of `python3` if needed.

```sh
python3 csv_checkup.py example.csv
python3 csv_checkup.py export.csv --delimiter semicolon --json
python3 csv_checkup.py export.tsv --delimiter tab --max-issues 10
```

The example is synthetic. The program expects UTF-8 (with or without a UTF-8 BOM), a header in the first record, and comma-separated fields unless you select another delimiter. It checks for empty headers, duplicate header names after trimming whitespace (case-sensitive), and rows with too few or too many fields. Quoted fields can contain delimiters and line breaks. Blank data records count as zero-field rows. Line ranges count physical lines, not logical CSV records.

The scan streams the file and keeps only the configured number of detailed findings. JSON includes `ok`, `complete`, counts and the retained issue details. A missing header, invalid UTF-8, parser errors or an I/O failure stop the scan; counts on a stopped scan can be incomplete. This is a structure check, not a validator for data types, formulas or business rules. Treat a diagnostic log as potentially sensitive if even line counts can reveal information about your dataset.

Exit codes: **0** for a clean scan, **1** for invalid CSV data, **2** for an unreadable input file or invalid command arguments.

## Test

```sh
python3 -m unittest -v
```

MIT licensed. See [LICENSE](LICENSE).
