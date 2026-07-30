#!/usr/bin/env python3
"""
Search your study archive.

Usage:
    python3 search.py "time and work"                # full-text search
    python3 search.py --tag quant                     # filter by tag
    python3 search.py --source "TCS Assignment 3"      # filter by source
    python3 search.py --date 2026-07-30                # filter by date
    python3 search.py --list                           # list everything, newest first
"""

import argparse
import sqlite3
from pathlib import Path

ARCHIVE_ROOT = Path.home() / "study-archive"
DB_PATH = ARCHIVE_ROOT / "index.db"


def connect():
    if not DB_PATH.exists():
        print(f"No archive found yet at {DB_PATH}. Run capture.py first.")
        raise SystemExit(1)
    return sqlite3.connect(DB_PATH)


def print_rows(rows):
    if not rows:
        print("No matching entries.")
        return
    for row in rows:
        entry_id, timestamp, source, tags, image_path, text_path, ocr_text = row
        snippet = (ocr_text or "").strip().replace("\n", " ")[:100]
        print(f"[{entry_id}] {timestamp}  source={source or '-'}  tags={tags or '-'}")
        print(f"    {snippet}{'...' if len(ocr_text or '') > 100 else ''}")
        print(f"    image: {image_path}")
        print()


def main():
    parser = argparse.ArgumentParser(description="Search the study archive")
    parser.add_argument("query", nargs="?", help="Full-text search over OCR'd content")
    parser.add_argument("--tag", help="Filter by tag (substring match)")
    parser.add_argument("--source", help="Filter by source (substring match)")
    parser.add_argument("--date", help="Filter by date, format YYYY-MM-DD")
    parser.add_argument("--list", action="store_true", help="List all entries, newest first")
    args = parser.parse_args()

    conn = connect()

    if args.list or not any([args.query, args.tag, args.source, args.date]):
        rows = conn.execute(
            "SELECT id, timestamp, source, tags, image_path, text_path, ocr_text "
            "FROM entries ORDER BY timestamp DESC"
        ).fetchall()
        print_rows(rows)
        return

    if args.query:
        rows = conn.execute(
            """
            SELECT e.id, e.timestamp, e.source, e.tags, e.image_path, e.text_path, e.ocr_text
            FROM entries e
            JOIN entries_fts f ON e.id = f.rowid
            WHERE entries_fts MATCH ?
            ORDER BY e.timestamp DESC
            """,
            (args.query,),
        ).fetchall()
        print_rows(rows)
        return

    clauses = []
    params = []
    if args.tag:
        clauses.append("tags LIKE ?")
        params.append(f"%{args.tag}%")
    if args.source:
        clauses.append("source LIKE ?")
        params.append(f"%{args.source}%")
    if args.date:
        clauses.append("timestamp LIKE ?")
        params.append(f"{args.date}%")

    sql = "SELECT id, timestamp, source, tags, image_path, text_path, ocr_text FROM entries"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY timestamp DESC"

    rows = conn.execute(sql, params).fetchall()
    print_rows(rows)


if __name__ == "__main__":
    main()
