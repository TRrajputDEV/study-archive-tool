# Study Archive Tool

A personal capture-and-index tool for Fedora Linux. Press a hotkey, select a
region of your screen, and it OCRs the text and files it away into a
searchable local archive. It never contacts any website or AI service — it
only reads pixels already on your screen.

## What it does
1. `capture.py` opens flameshot's region selector.
2. You drag a box around whatever's visible (a question, a diagram, anything).
3. Tesseract OCRs the text out of the screenshot.
4. A small popup asks for a **source** (e.g. `TCS - Assignment 3`) and
   **tags** (e.g. `quant, time-and-work`).
5. Everything is saved under `~/study-archive/YYYY-MM-DD/`:
   - `HH-MM-SS_source.png` — the screenshot
   - `HH-MM-SS_source.md` — the OCR'd text + metadata, human-readable
   - An entry in `~/study-archive/index.db` (SQLite) for fast search

## Install (Fedora)

```bash
sudo dnf install flameshot tesseract zenity
pip3 install --user pytesseract pillow
```

## Usage

Run manually:
```bash
python3 capture.py
```

### Bind it to a hotkey (recommended)
GNOME Settings → Keyboard → Keyboard Shortcuts → Custom Shortcuts → Add:
- Name: `Study Archive Capture`
- Command: `python3 /full/path/to/capture.py`
- Shortcut: e.g. `Ctrl+Alt+S`

Now one keypress → select region → OCR → tag → saved.

## Searching your archive

```bash
# Full-text search across everything you've OCR'd
python3 search.py "time and work"

# Filter by tag
python3 search.py --tag quant

# Filter by source (company/assignment)
python3 search.py --source "TCS"

# Filter by date
python3 search.py --date 2026-07-30

# List everything, newest first
python3 search.py --list
```

Since every entry is also a plain `.md` file, you can also just `grep -r`
through `~/study-archive/` directly, or open the folder in any note app
(Obsidian, VS Code, etc.) if you want a nicer browsing experience later.

## Notes
- If a capture has a lot of visual noise (diagrams, tables), OCR won't be
  perfect — the screenshot itself is always saved regardless, so you never
  lose the original.
- This tool does not answer questions, does not call any AI API, and does
  not interact with any website beyond capturing what's already rendered
  on your screen — it's just a fast personal filing system.
