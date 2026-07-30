#!/usr/bin/env python3
"""
Study Archive Capture Tool
---------------------------
Press a hotkey -> select a screen region -> OCR the text -> tag it -> save.

Saves:
  - PNG screenshot under archive/YYYY-MM-DD/
  - Extracted text as a companion .md file (human-readable, greppable)
  - An indexed row in archive/index.db (SQLite) for fast search by
    date, source, and tags.

Dependencies (Fedora):
    sudo dnf install flameshot tesseract zenity
    pip3 install --user pytesseract pillow

flameshot handles the region-selection UI. tesseract does OCR.
zenity provides the small "source / tags" popup dialog.
"""

import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import pytesseract
from PIL import Image

ARCHIVE_ROOT = Path.home() / "study-archive"
DB_PATH = ARCHIVE_ROOT / "index.db"


def ensure_db():
    ARCHIVE_ROOT.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            source TEXT,
            tags TEXT,
            image_path TEXT NOT NULL,
            text_path TEXT NOT NULL,
            ocr_text TEXT
        )
        """
    )
    # FTS5 virtual table for fast full-text search over OCR'd text
    conn.execute(
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS entries_fts USING fts5(
            ocr_text, source, tags, content='entries', content_rowid='id'
        )
        """
    )
    conn.commit()
    return conn


def capture_region_v2() -> Path | None:
    """
    More reliable approach: ask flameshot to save directly to a known path.
    Returns the path if a screenshot was taken, or None if the user cancelled
    (Escape key) or flameshot isn't installed.
    """
    ARCHIVE_ROOT.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="study_capture_"))
    tmp_file = tmp_dir / "shot.png"

    try:
        subprocess.run(
            ["flameshot", "gui", "--path", str(tmp_dir)],
            check=True,
        )
    except FileNotFoundError:
        print("ERROR: flameshot not found. Install with: sudo dnf install flameshot")
        return None
    except subprocess.CalledProcessError:
        return None

    # flameshot gui --path saves as <tmp_dir>/<timestamp>.png with an
    # auto-generated name, so find whatever PNG landed in tmp_dir.
    shots = sorted(tmp_dir.glob("*.png"), key=os.path.getmtime, reverse=True)
    if not shots:
        return None  # user pressed Escape / cancelled
    return shots[0]


def run_ocr(image_path: Path) -> str:
    img = Image.open(image_path)
    text = pytesseract.image_to_string(img)
    return text.strip()


def ask_metadata(default_source: str = "") -> tuple[str, str] | None:
    """
    Small GUI dialog (zenity) to grab source + tags.
    Returns (source, tags) or None if the user cancelled.
    """
    try:
        result = subprocess.run(
            [
                "zenity",
                "--forms",
                "--title=Save to Study Archive",
                "--text=Tag this question",
                "--add-entry=Source (e.g. company/assignment name)",
                "--add-entry=Tags (comma-separated, e.g. quant,time-work)",
            ],
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        print("zenity not found, saving with blank source/tags. "
              "Install with: sudo dnf install zenity")
        return ("", "")

    if result.returncode != 0:
        return None  # cancelled

    parts = result.stdout.strip().split("|")
    source = parts[0] if len(parts) > 0 else ""
    tags = parts[1] if len(parts) > 1 else ""
    return (source, tags)


def save_entry(conn, image_path: Path, ocr_text: str, source: str, tags: str):
    now = datetime.now()
    day_dir = ARCHIVE_ROOT / now.strftime("%Y-%m-%d")
    day_dir.mkdir(parents=True, exist_ok=True)

    stamp = now.strftime("%H-%M-%S")
    slug_source = "".join(c if c.isalnum() else "_" for c in source)[:40] or "untitled"
    base_name = f"{stamp}_{slug_source}"

    final_image_path = day_dir / f"{base_name}.png"
    final_text_path = day_dir / f"{base_name}.md"

    # Move screenshot into place (shutil.move handles moving across
    # filesystems, e.g. /tmp being tmpfs and $HOME being a real disk —
    # Path.replace()/os.replace() only rename in-place and fail for that)
    shutil.move(str(image_path), str(final_image_path))

    # Write a human-readable markdown companion file
    md_content = (
        f"# Captured entry\n\n"
        f"- **Date:** {now.strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"- **Source:** {source or '(none)'}\n"
        f"- **Tags:** {tags or '(none)'}\n"
        f"- **Image:** {final_image_path.name}\n\n"
        f"## Extracted text\n\n{ocr_text}\n"
    )
    final_text_path.write_text(md_content, encoding="utf-8")

    # Index in SQLite
    cur = conn.execute(
        """
        INSERT INTO entries (timestamp, source, tags, image_path, text_path, ocr_text)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (now.isoformat(), source, tags, str(final_image_path), str(final_text_path), ocr_text),
    )
    row_id = cur.lastrowid
    conn.execute(
        "INSERT INTO entries_fts (rowid, ocr_text, source, tags) VALUES (?, ?, ?, ?)",
        (row_id, ocr_text, source, tags),
    )
    conn.commit()

    print(f"Saved entry #{row_id}")
    print(f"  Image: {final_image_path}")
    print(f"  Notes: {final_text_path}")


def main():
    conn = ensure_db()

    shot_path = capture_region_v2()
    if shot_path is None:
        print("Capture cancelled or failed.")
        sys.exit(0)

    print("Running OCR...")
    text = run_ocr(shot_path)
    if not text:
        print("Warning: no text detected in the selected region.")

    meta = ask_metadata()
    if meta is None:
        print("Cancelled before saving. Screenshot kept at:", shot_path)
        sys.exit(0)

    source, tags = meta
    save_entry(conn, shot_path, text, source, tags)
    conn.close()


if __name__ == "__main__":
    main()