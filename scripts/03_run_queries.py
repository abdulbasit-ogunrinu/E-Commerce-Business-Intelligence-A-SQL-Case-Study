"""
03_run_queries.py
-----------------
Executes every business query in sql/queries/ against data/olist.db and writes
each result set to docs/query_results/<query>.csv so the numbers in the
findings report can be checked against the database.

Run:  python scripts/03_run_queries.py            # run all
      python scripts/03_run_queries.py q03        # run queries whose name contains "q03"
"""

from __future__ import annotations

import csv
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "olist.db"
QUERY_DIRS = [ROOT / "sql" / "queries", ROOT / "sql" / "supporting"]
OUT = ROOT / "docs" / "query_results"
PREVIEW_ROWS = 8


def run_query(conn: sqlite3.Connection, path: Path) -> tuple[list[str], list[tuple]]:
    sql = path.read_text(encoding="utf-8").strip().rstrip(";")
    cur = conn.execute(sql)
    cols = [d[0] for d in cur.description]
    return cols, cur.fetchall()


def save_csv(path: Path, cols: list[str], rows: list[tuple]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(cols)
        writer.writerows(rows)


def main(argv: list[str]) -> int:
    if not DB.exists():
        raise SystemExit("Database not found. Run scripts/02_build_database.py first.")
    OUT.mkdir(parents=True, exist_ok=True)

    pattern = argv[1].lower() if len(argv) > 1 else ""
    files = sorted(f for d in QUERY_DIRS if d.exists() for f in d.glob("*.sql"))
    files = [f for f in files if pattern in f.stem.lower()]
    if not files:
        raise SystemExit(f"No query files matched {pattern!r} in {QUERY_DIRS}")

    conn = sqlite3.connect(DB)
    failures = 0
    try:
        for path in files:
            try:
                cols, rows = run_query(conn, path)
            except sqlite3.Error as exc:
                failures += 1
                print(f"\n{'=' * 78}\n{path.name}  ->  ERROR: {exc}\n")
                continue

            save_csv(OUT / f"{path.stem}.csv", cols, rows)

            print(f"\n{'=' * 78}\n{path.stem}   ({len(rows):,} rows)\n{'-' * 78}")
            print(" | ".join(str(c) for c in cols))
            print("-" * 78)
            for row in rows[:PREVIEW_ROWS]:
                print(" | ".join("" if v is None else str(v) for v in row))
            if len(rows) > PREVIEW_ROWS:
                print(f"... {len(rows) - PREVIEW_ROWS} more rows")
    finally:
        conn.close()

    print(f"\n{'=' * 78}\nCSV results written to {OUT}")
    if failures:
        print(f"{failures} query file(s) failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
