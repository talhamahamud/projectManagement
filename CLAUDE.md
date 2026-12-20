# Personal Tracker

A personal Windows desktop app to track **projects** (%), **books** (pages), **courses** (lessons),
**surahs** (ayahs) and **screen** (TV series / anime, by episode).
Single user, the owner's own PC. Python 3.12 + PySide6 (Qt) UI, all data stored in a SQLite database
(`data/tracker.db`), with an optional identical copy in a folder the owner picks (their Google Drive folder).
Shipped as a single `Tracker.exe` that starts automatically at Windows sign-in.

## Owner's requirements (keep these true)
- Very clean, minimal, professional UI. Background is VS Code's dark color `#1E1E1E`.
- Every item has a progress bar. Projects are out of 100%, books are pages, courses are lessons, surahs are ayahs,
  and screen is episodes (shown as "Episode 5 of 24"; **no seasons**: the owner asked to remove them). The owner updates progress daily.
- Any item can be **pinned** so it stays at the top of its section.
- When an item reaches its total it moves to **Completed** automatically.
- Future books, courses and projects can be added to **Planned**.
- Every item tracks progress **one way only**, chosen right after the title when adding (changeable in Edit):
  **Numbers** (type total / done, e.g. "Total pages" / "Pages already read") or **Checklist** (a mini window with
  **Plan** on the left and **Completed** on the right; progress = ticked steps). The two must never mix.
  The Update button and the progress bar open whichever one the item uses.
- All data lives in a database. The **main copy** is `data/tracker.db`. A **backup copy** can be kept in any folder
  (Settings → Backup copy, e.g. the owner's `G:\My Drive\...`). The main copy always wins: if the two differ, the
  backup copy is overwritten so it's exactly the same. **Excel is no longer used** (the owner asked to remove it).
- **Never lose the owner's data.** Their old Excel file is kept as `data/tracker_excel_before_database.xlsx`, and a full
  copy of the data folder from before the switch is in `C:\Users\User\Documents\Tracker_data_backup_before_database_2026-12-20`.
- The app can open automatically when the PC starts. That option, the backup folder and the data folder are in the
  Settings window behind the gear button at the bottom of the sidebar.
- **Recheck every function after changes** (see Testing). The owner asked for this explicitly.

## Files
| Path | What it is |
|---|---|
| `main.py` | The whole UI: theme, widgets, dialogs, main window, Windows integration, `main()` |
| `storage.py` | Data model, SQLite persistence and the backup-copy mirror (`Store`). No Qt in here. |
| `surahs.py` | The 114 surahs with ayah counts (6236 in total, checked by an assert); `find()` matches "67", "mulk", "Al-Mulk" |
| `tests/test_storage.py` | 25 logic tests for `Store`: database, Excel import, backup copy (temporary files only) |
| `tests/test_ui.py` | Drives the real UI off-screen (clicks, dialogs, menus, filters). Saves screenshots to a temp folder for visual review. |
| `tests/test_scroll.py` | Checks the list keeps its scroll position after Update / New / Edit / pin / menu actions. Uses a **real** window placed off-screen (x=-5000) that closes itself; temp data only. |
| `tests/test_autostart.py` | Tests the startup feature. **Writes the real HKCU Run key**, then restores the previous value. |
| `Tracker.exe` | Built app (PyInstaller onefile, windowed, about 62 MB, about 4 s to start because it unpacks) |
| `build_exe.bat` | Rebuilds `Tracker.exe` from `main.py` |
| `icon.ico` | App icon, generated from `app_icon()` in `main.py` (blue rounded square with 3 white bars) |
| `Start Tracker.bat` | Runs from source with `pythonw main.py` (no console) |
| `data/tracker.db` | **The owner's real data (main copy). Never delete or overwrite it in tests.** |
| `data/tracker_excel_before_database.xlsx` | The owner's old Excel data, kept after the one-time import. Not used. Don't delete. |
| `data/backups/` | `tracker_YYYY-MM-DD.db`, one per day at app start, newest 14 kept. Older `.xlsx` backups are left alone. `tracker_before_restore_*.db` is made before "use that copy here". |

## Data model (`storage.py`)
SQLite file, `journal_mode=DELETE` (one self-contained file, safe to copy). Tables:
- **items**: `id, position, type (Project|Book|Course|Surah|Screen), title, status (Active|Planned|Completed), current, total, use_checklist, notes, created, started, completed, updated, pinned`
- **tasks**: `id, position, item_id, text, done, created, done_on` (the Plan/Completed checklist steps)
- **log**: `seq, timestamp, item_id, title, type, from_value, to_value, change, unit`. One row per progress change; the daily history.
  Rows stay after an item is deleted (on purpose). Initial progress entered when adding an item is **not** logged.
- **meta**: `schema_version` = 1.
- `position` / `seq` keep the in-memory order. Dates are ISO text (`YYYY-MM-DD`, `YYYY-MM-DD HH:MM:SS`), booleans 0/1.
- `save()` rewrites all tables in **one transaction** (all or nothing), then calls `sync_mirror()`. The data is small,
  so a full rewrite is fine. A failure (`sqlite3.Error`/`OSError`) keeps `dirty=True` and sets `save_error`; the UI
  retries every 3 s (`MainWindow._retry_save`), and on close offers Retry / Discard / Cancel.
- `_connect()` closes the connection if setup fails. Without that, Windows can't rename a damaged file.
- **Start-up order** in `Store.__init__(path, mirror_dir)`:
  1. `tracker.db` exists → load it. If damaged → renamed `*_damaged_<stamp>.db`, fresh database, `load_warning`.
  2. else old `data/tracker.xlsx` exists → **one-time import** (`_read_old_excel`, by header name, tolerant), save,
     read back and compare with what was imported. Only if identical, rename the Excel file to
     `tracker_excel_before_database.xlsx` (never deleted). If the compare fails, the new db is removed and
     `RuntimeError` is raised; `main()` shows it and the Excel file is untouched. Sets `load_note` (shown once).
  3. else the mirror has a tracker database → restore from it (new PC), `load_note`.
  4. else a new empty database.
  Then: save if `dirty` (e.g. checklist resync), daily backup, `sync_mirror()`.
- **Backup copy (mirror)**, `mirror_dir` (folder) → `<folder>/tracker.db`:
  - `sync_mirror()` makes it identical to the main copy. It skips the copy if the bytes already match (so Google Drive
    doesn't re-upload), else copies to `.tmp`, `os.replace`s it, and compares again. It never copies while `dirty`.
  - On failure (folder missing, e.g. Drive not started yet at sign-in; file locked) it sets `mirror_pending` and
    `mirror_error`. The UI retries every 3 s and shows a yellow line in the sidebar. The main copy is never affected.
  - `set_mirror(folder or "")`, `restore_from(file)` (keeps the current db in backups first; rejects non-databases),
    and `db_summary(path)` for the "folder already has a database" question.
  - The chosen folder is stored in the registry `HKCU\Software\PersonalTracker\BackupFolder` (`get_setting`/`set_setting`
    in `main.py`), and passed to `Store` in `main()`.

Rules implemented in `Store`:
- `Store._total()` validates per type: Project `total` is always 100, others at least 1. Screen works exactly like Book.
- Project `total` is always 100. `current` is clamped to `0..total`. `percent` rounds **down**, so 99.6% shows 99%, never 100% before the item is done.
- Reaching `total` sets status to Completed with today's date (`_apply_progress` returns `True`; the UI then shows a toast).
- Adding progress to a Planned item makes it Active.
- **Progress mode** is the `use_checklist` column: False = Numbers, True = Checklist. Any type can use either.
  - Checklist: `current` = round(done / steps × total), but never `total` until every step is ticked
    (`_checklist_value`). With no steps yet it's left alone. The UI shows the percent from the steps directly
    (`item_fraction()`/`item_percent()` in `main.py`), because `current` is rounded to whole units.
  - Numbers: steps (if any, e.g. left from checklist mode) are kept in the file but hidden and never move progress.
  - Switching to Checklist (`update_item(use_checklist=True)` or `set_use_checklist`) recomputes from the steps,
    or sets 0 if there are none (unless the item was Completed). Switching to Numbers uses the typed value.
  - `add_item(use_checklist=True)` ignores the typed `current`. "Mark as completed" ticks every step.
  - On load, checklist items are re-synced to their steps (older versions could let them drift); sets `dirty`.
  - Checklist-driven log rows have unit `checklist`, so a Book in checklist mode doesn't count as "pages read".
  - If a step is un-ticked or added on a completed item, the item goes back to Active.
- Editing a Completed item so that `current < total` (e.g. raising a finished show's total when new episodes come out) reopens it.
- **Pinning**: `set_pinned()` doesn't touch `updated`. `items_by()` sorts pinned items first (stable sort, keeping the
  normal order inside each group). Completing an item unpins it.
- Every mutating method calls `_commit()`, which saves immediately (and updates the backup copy).
- On load, rows go through `_ingest()`, which is tolerant (bad types, out-of-range values, orphan steps are fixed or skipped).

## UI (`main.py`)
- Palette constants at the top (`BG #1E1E1E`, `SIDEBAR #252526`, `ACCENT #0E639C`, type colors:
  Project `#3794FF`, Book `#4EC9B0`, Course `#C586C0`, Surah `#DCDCAA`, Screen `#F48771`, done `#89D185`,
  pin `#E2C08D`). `TYPE_ORDER` sets the type button order; `FILTERS` maps the filter buttons to types. One Qt stylesheet `STYLE`,
  plus `apply_theme()` (Fusion style and a dark palette; the palette is needed for visible placeholder text). Font: Segoe UI.
- `MainWindow`:
  - Sidebar: In progress / Planned / Completed with counts; at the bottom a **Settings** button with a gear icon
    (`gear_icon()`, drawn with QPainter) and the save status ("All changes saved" / "Backup copy up to date" / warnings).
  - Content: title, "+ New" (Ctrl+N), 3 stat tiles (in progress, pages this week · today, completed this year),
    filter (All/Projects/Books/Courses/Surahs/Screen), list of `ItemCard`s.
  - `refresh()` rebuilds the whole list. Call it after any store change.
- `ItemCard`:
  - Type tag, title, and a button: Update (Active), Start (Planned) or "✓ Completed date" (Completed).
  - A pin button (`pin_icon()` is drawn with QPainter; grey when off, gold when on). Pinned cards have the
    `pinned` property, which gives them a faint gold border.
  - "⋯" menu: checklist, edit, pin/unpin, complete, move to planned, reopen, delete with confirmation.
  - Clickable `ProgressBar`, a meta line, and optional notes.
- Dialogs:
  - `ItemDialog`: add or edit. Type picker, title, then "Track progress by" Numbers / Checklist (`mode_group`):
    Checklist hides the total/current fields. Projects hide `total`. New items get "Start now" or "Plan for later".
    Adding a Checklist item opens its checklist straight away so the steps can be entered.
    - Surah: the title field gets a `QCompleter` over `surahs.CHOICES` (contains-match). Picking from it or tabbing out
      sets the title to the surah's name and `total` to its ayah count.
    - Screen: same fields as Book, labelled "Total episodes" and "Watched up to (episode)".
  - `UpdateDialog` (Numbers items only): "+ today" and "set to" spin boxes, kept in sync, plus quick +N buttons and
    "Finished". Screen gets "+1 episode / +2 / +5". Labels and steps come from `ADD_LABEL`/`SET_LABEL`/`QUICK_STEPS`.
  - `SettingsDialog` (gear button): "Open when Windows starts" checkbox; Backup copy: path, Choose/Change folder…,
    Open folder, Copy now, Stop using; data folder path + Open data folder. If the chosen folder already has a different
    `tracker.db`, it asks: "Replace it with this PC's data" (default) / "Use that copy here instead" (confirms, then
    `restore_from`) / Cancel. It refuses the main data folder itself.
  - `ChecklistDialog` (Checklist items): the Plan/Completed mini window. Enter adds a step, the circle toggles it,
    × deletes it, double-click renames it. It emits `completed(title)`. There's no mode checkbox in it any more.
  - `MainWindow.update_progress()` routes by mode: checklist → `open_checklist()`, numbers → `UpdateDialog`.
    The card's progress bar does the same (not clickable for a Completed Numbers item). The "⋯" menu shows
    "Open checklist" or "Update progress…" accordingly.
- `button(text, name, slot)` connects `clicked`, which passes a `checked` bool to the slot. Never wire it straight to a
  method with an optional first argument (e.g. `choose_folder(folder=None)` got `False` and did nothing): use
  `lambda: self.method()`. Tests should click the real button, not just call the method.
- When removing widgets from a layout, call `w.setParent(None)` **before** `deleteLater()`. Otherwise the old rows
  stay visible and overlap the new ones (this bug was found and fixed).
- When inserting widgets into a visible layout, call `.show()` on them right away. New children stay hidden until a later
  pass, and hidden widgets get no height, which squashes the cards. `refresh()` then runs `activate()` and sets the
  list's minimum height (`test_ui.py` checks for this).
- **Scroll position**: `refresh()` saves the scroll value and restores it at the end, and first moves keyboard focus
  out of the list if a card's button has it. Otherwise, deleting the focused Update/pin button makes Qt give focus to
  another card and the list jumps (to near the bottom). Page and filter changes scroll back to the top on purpose.
  The off-screen platform doesn't reproduce this, so `tests/test_scroll.py` uses a real window.

## Windows integration (`main.py`)
- **Autostart**:
  - Uses the registry value `HKCU\Software\Microsoft\Windows\CurrentVersion\Run\PersonalTracker`, which holds the quoted exe path
    (or the `pythonw main.py` command when running from source).
  - The user's choice is stored in `HKCU\Software\PersonalTracker\AutostartChoice`.
  - `init_autostart()`, run in `main()`, turns startup on at first run. Later it respects the user's choice and rewrites the
    path if the exe moved, or if the value points to the source command.
  - Note: running from source (or `test_autostart.py` without its restore) points the entry at `pythonw main.py`.
    Launching `Tracker.exe` once switches it back.
- **Single instance**: a named mutex `PersonalTracker.SingleInstance`. A second launch brings the window titled
  exactly `Personal Tracker` (`WINDOW_TITLE`) to the front and exits. Two instances would overwrite each other's saves.
  Don't rename the window title without updating `WINDOW_TITLE`.
- `DATA_FILE` (`data/tracker.db`) is based on the exe folder when frozen (`sys.executable`), otherwise on `main.py`'s folder.
  So **`Tracker.exe` must stay next to `data/`**. The working directory at sign-in is System32, which is fine because paths are absolute.

## Testing: run all four after every change
```
python tests/test_storage.py
python tests/test_ui.py          # then look at the screenshots it prints, to check the visual design
python tests/test_scroll.py      # real window, off-screen; closes itself
python tests/test_autostart.py
```
- `test_ui.py` uses `QT_QPA_PLATFORM=offscreen` and `QT_QPA_FONTDIR=C:/Windows/Fonts` (fonts show as boxes without it).
  It opens modal dialogs through `when_modal()` timers and drives them.
- A `QTimer` must be created **after** `QApplication` exists, or it never fires. Don't launch the real app in a test
  without a working auto-close, or a window stays open on the owner's screen.
- `test_ui.py` replaces `M.set_setting` so it never writes the real BackupFolder registry value.
- After rebuilding the exe, smoke-test it:
  - Launch `Tracker.exe`, wait for a window titled "Personal Tracker", then `CloseMainWindow()`. Check it exits and that
    `data/tracker.db` still has the owner's items (`storage._read_db`).
  - A second launch should exit by itself.

## Building
- Close any running Tracker first (the exe is locked while it runs), then run `build_exe.bat`, or the PyInstaller command
  inside it: `--onefile --windowed --icon icon.ico`, unused Qt modules excluded.
- `QtNetwork` is excluded, so don't use `QLocalServer`/`QLocalSocket` without removing that exclusion.

## Environment
Windows 11, Python 3.12 (`C:\Users\User\AppData\Local\Programs\Python\Python312`), packages: PySide6, openpyxl,
pyinstaller, Pillow (only for creating `icon.ico`). openpyxl is now only used for the one-time Excel import
(imported lazily inside `_read_old_excel`; PyInstaller still bundles it). sqlite3 is in the standard library.
Google Drive for desktop is installed: drive `G:`, folder `G:\My Drive`. There's no git repo.

## History
- 2026-12-16: built the app, Excel storage, checklist mini window, tests, and `Tracker.exe`.
- 2026-12-17: added autostart at Windows sign-in (with a sidebar toggle) and the single-instance guard; rebuilt the exe.
- 2026-12-17: added the Surah type (built-in list of 114 surahs) and the Screen type (seasons/episodes); added pinning;
  fixed cards being squashed after a refresh; rebuilt the exe. The owner's existing "Quran" item is still a Book.
- 2026-12-17: at the owner's request, removed seasons from Screen: it is now total episodes + "watched up to",
  shown as "Episode X of Y", like a book. Removed `EpisodePicker` and the season helpers; rebuilt the exe.
  Note: running `build_exe.bat` via `cmd /c` from PowerShell failed silently; running the PyInstaller command directly works.
- 2026-12-18: the owner asked for "Calculate progress from this checklist" for surahs too: added Surah to
  `CHECKLIST_TYPES` (Book and Screen still can't); rebuilt the exe.
- 2026-12-18: the owner found numbers and checklist progress clashing. Made it one mode per item (Numbers or Checklist),
  chosen when adding and changeable in Edit; Update and the progress bar open the matching view. Removed
  `CHECKLIST_TYPES` and the checkbox in the checklist window. The owner's RuO2 and "Read each memorised surah 10 times"
  were already checklist-driven and kept that mode; everything else is Numbers.
- 2026-12-18: fixed the list jumping to the bottom after Update / New (focus moved to another card when the focused
  button was rebuilt); added `tests/test_scroll.py`; rebuilt the exe. Noticed the owner's "Open when Windows starts"
  was off (AutostartChoice = 0), most likely unticked in the app; left as is and told the owner.
- 2026-12-20: at the owner's request, replaced Excel with a SQLite database (`data/tracker.db`) plus an optional
  identical backup copy in a folder they choose (Google Drive); the main copy always wins. Moved "Open when Windows
  starts" into a Settings window behind a gear button; removed the Excel buttons. Moved the owner's real data
  (14 items, 30 steps, 41 history entries; verified field by field), kept the Excel file, and made a full copy of
  the data folder in Documents first. Added 7 storage tests and Settings tests; rebuilt the exe.
  The backup folder wasn't set yet (the owner picks it in Settings); autostart was still off (AutostartChoice = 0).
- 2026-12-20: fixed Settings → "Choose folder…" doing nothing (clicked() passed False as the folder); the test now
  clicks the real button. Fixed `restore_from` overwriting its own source when restoring a `tracker_before_restore_*`
  file within the same second (the source is copied first, and safety backups get unique names). Rebuilt the exe.
