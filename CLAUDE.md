# Personal Tracker

A personal Windows desktop app to track anything with a progress bar. **Track types are fully customisable**
(name, colour, % or a count, unit, all wording, quick buttons). It starts with five: **Project** (%), **Book** (pages),
**Course** (lessons), **Surah** (ayahs) and **Screen** (TV series / anime, by episode).
There's also a **habit tracker** (sidebar section HABITS). Single user, the owner's own PC. Python 3.12 + PySide6 (Qt) UI, all data stored in a SQLite database
(`data/tracker.db`), with an optional identical copy in a folder the owner picks (their Google Drive folder).
Shipped as a single `Tracker.exe` that starts automatically at Windows sign-in.

## Owner's requirements (keep these true)
- Very clean, minimal, professional UI. Background is VS Code's dark color `#1E1E1E`.
- Every item has a progress bar. Projects are out of 100%, books are pages, courses are lessons, surahs are ayahs,
  and screen is episodes (shown as "Episode 5 of 24"; **no seasons**: the owner asked to remove them). The owner updates progress daily.
- Any item can be **pinned** so it stays at the top of its section.
- The owner can **make their own track types** (Settings → Manage track types…, or "+ New type" in the add window)
  and rename / reword / recolour / reorder / delete them. A type can only be deleted when no item uses it.
- **Every type has its own colour**: no two types may share one. Taken colours can't be picked, and duplicates found
  on load are fixed automatically (the first type keeps its colour).
- When an item reaches its total it moves to **Completed** automatically.
- Future books, courses and projects can be added to **Planned**.
- Every item tracks progress **one way only**, chosen right after the title when adding (changeable in Edit):
  **Numbers** (type total / done, e.g. "Total pages" / "Pages already read") or **Checklist** (a mini window with
  **Plan** on the left and **Completed** on the right; progress = ticked steps). The two must never mix.
  The Update button and the progress bar open whichever one the item uses.
- Checklist steps can be **reordered by dragging** (hold a step, move it up/down; the blue line shows where it lands).
  Dragging a step to the other column ticks / unticks it. Both columns follow the saved order.
- All data lives in a database. The **main copy** is `data/tracker.db`. A **backup copy** can be kept in any folder
  (Settings → Backup copy, e.g. the owner's `G:\My Drive\...`). The main copy always wins: if the two differ, the
  backup copy is overwritten so it's exactly the same. **Excel is no longer used** (the owner asked to remove it).
- **Never lose the owner's data.** Their old Excel file is kept as `data/tracker_excel_before_database.xlsx`, and a full
  copy of the data folder from before the switch is in `C:\Users\User\Documents\Tracker_data_backup_before_database_2026-12-20`.
- The app can open automatically when the PC starts. That option, the backup folder and the data folder are in the
  Settings window behind the gear button at the bottom of the sidebar.
- **Habit tracker**: a sidebar section **HABITS** under LIBRARY with three pages: **Habit I Want To Build**
  (the owner's exact title; today's checklist), **Future habits** (to build later) and **Completed habits**.
  Microsoft To Do style: a centred column (max 720 px; habits are added with "+ New habit" only), round tick circles, and a
  collapsible "Done today" group. Each habit has a number of days; progress = days ticked / days.
  Every new day starts unticked. Forgotten days can be ticked later (the days window). A completed habit can be
  **extended** ("Extend…") when the owner isn't satisfied, which puts it back in Habit I Want To Build.
- **Recheck every function after changes** (see Testing). The owner asked for this explicitly.

## Files
| Path | What it is |
|---|---|
| `main.py` | The whole UI: theme, widgets, dialogs, main window, Windows integration, `main()` |
| `storage.py` | Data model, SQLite persistence and the backup-copy mirror (`Store`). No Qt in here. |
| `surahs.py` | The 114 surahs with ayah counts (6236 in total, checked by an assert); `find()` matches "67", "mulk", "Al-Mulk" |
| `tests/test_storage.py` | 36 logic tests for `Store`: database, Excel import, backup copy, track types, habits (temporary files only) |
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
- **types**: `key, position, name, color, unit, percent, total_label, current_label, add_label, set_label, title_hint, quick_steps`.
  Items store the type **key**, so renaming never touches items. The five built-in keys are `Project, Book, Course,
  Surah, Screen` (`BUILTIN_TYPES`, seeded into new databases and into databases from before this table existed);
  new types get `t_<id>`. Empty labels fall back to defaults from `unit` (`TrackType.text()`).
- **habits**: `id, position, title, days, status (Active|Planned|Completed), start, notes, created, completed, updated`.
  `start` is day 1 (ISO date), `""` while Planned.
- **habit_days**: `habit_id, day` (primary key both). One row per ticked day.
- **meta**: `schema_version` = 3 (3 added the habit tables; older databases get them on the next save,
  `_read_habits()` returns empty lists when they're missing).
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
- **Track types**: `types`, `type_of(key)`, `unit(item)`, `add_type(name, **fields)`, `update_type(key, name, **fields)`,
  `delete_type(key)` (ValueError if any item uses it, or it's the last one), `move_type(key, ±1)`, `items_of_type(key)`.
  Names must be unique (case-insensitive); counted types need a unit. **Colours must be unique**: `_clean_type`
  rejects a colour another type uses (`norm_color` → `#RRGGBB` uppercase), `free_color()` / `Store.free_color()`
  give the first unused palette colour (18 in `TYPE_COLORS`), then generated golden-angle colours, so there's never
  a limit. `_unique_colors()` runs on every load: invalid or duplicate colours are replaced and saved. Switching a type to % rescales its items to
  x/100. On load an unknown stored type (e.g. a hand-edited row) becomes a new type named after it, so nothing is lost.
- Special behaviour still keyed to built-in keys: `Surah` (surah list in the title box), `Screen` ("Episode X of Y",
  "+1 episode"), `Book` (the "Pages read in <year>" tile counts Book log rows that aren't checklist-driven).
- `Store._total()` validates per type: percent types (like Project) are always 100, others at least 1.
- Percent types' `total` is always 100. `current` is clamped to `0..total`. `percent` rounds **down**, so 99.6% shows 99%, never 100% before the item is done.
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
- **Habits** (`Habit` dataclass, `done_days` = set of ISO dates; read by `_read_habits`/`_ingest_habits`, kept
  separate from `_read_db`, which still returns 4 lists):
  - `add_habit(title, days, planned=False, notes)`, `update_habit(id, title=, days=, notes=, start=)`,
    `set_habit_day(id, iso, done)`, `start_habit`, `plan_habit`, `complete_habit` (by hand), `extend_habit(id, n)`,
    `delete_habit`.
  - Queries: `habits_by(status)`, `habit_count`, `habit_done(h)` (ticks from `start` to today),
    `habit_day(h)` (today is day N), `habit_date(h, n)`, `habit_streak(h)`, `habit_missed(h)`.
  - Only **Active** habits can be ticked, and only days from `start` up to today (`ValueError` otherwise).
    Ticking the same day twice counts once.
  - It completes when `habit_done >= days`, so missed days don't end it. Days can run past the planned length
    (shown as "Day 34").
  - Extending (or editing to more days than ticked) reopens a Completed habit; editing to fewer completes it.
    Same days → status unchanged.
  - Moving to Planned clears `start`. Restarting gives a new day 1, and older ticks are kept but don't count.
  - `days` is 1..`MAX_HABIT_DAYS` (3650).
  - All habit code calls `storage.today()` at call time, so tests swap `storage.today` to simulate other days
    (`fake_today` in `test_storage.py`, `set_today` in `test_ui.py`). `main.py` also uses `storage.today()`.
  - Habit ticks are **not** written to `log`.
- Every mutating method calls `_commit()`, which saves immediately (and updates the backup copy).
- On load, rows go through `_ingest()`, which is tolerant (bad types, out-of-range values, orphan steps are fixed or skipped).

## UI (`main.py`)
- Palette constants at the top (`BG #1E1E1E`, `SIDEBAR #252526`, `ACCENT #0E639C`, type colors:
  done `#89D185`, pin `#E2C08D`). Type colours come from each `TrackType` (choices: `storage.TYPE_COLORS`).
  The filter row is built from the types that have items (`MainWindow._build_filters`); `set_filter()` takes "All"
  or a type key/name. One Qt stylesheet `STYLE`,
  plus `apply_theme()` (Fusion style and a dark palette; the palette is needed for visible placeholder text). Font: Segoe UI.
- `MainWindow`:
  - Sidebar: In progress / Planned / Completed with counts; at the bottom a **Settings** button with a gear icon
    (`gear_icon()`, drawn with QPainter) and the save status ("All changes saved" / "Backup copy up to date" / warnings).
  - Content: title, "+ New" (Ctrl+N), 3 stat tiles (in progress, pages read this year · today · days read this year (`days_read_year`), completed this year),
    filter (All/Projects/Books/Courses/Surahs/Screen), list of `ItemCard`s.
  - `refresh()` rebuilds the whole list. Call it after any store change.
- `ItemCard`:
  - Type tag, title, and a button: Update (Active), Start (Planned) or "✓ Completed date" (Completed).
  - A pin button (`pin_icon()` is drawn with QPainter; grey when off, gold when on). Pinned cards have the
    `pinned` property, which gives them a faint gold border.
  - "⋯" menu: checklist, edit, pin/unpin, complete, move to planned, reopen, delete with confirmation.
  - Clickable `ProgressBar`, a meta line, and optional notes.
- Dialogs:
  - `ItemDialog`: add or edit. Type picker (`type_picker()`: one button per type, 5 per row, plus "+ New type" which
    opens `TypeDialog` and selects the new type; buttons carry the type key, read with `checked_key()`), title, then "Track progress by" Numbers / Checklist (`mode_group`):
    Checklist hides the total/current fields. Projects hide `total`. New items get "Start now" or "Plan for later".
    Adding a Checklist item opens its checklist straight away so the steps can be entered.
    - Surah: the title field gets a `QCompleter` over `surahs.CHOICES` (contains-match). Picking from it or tabbing out
      sets the title to the surah's name and `total` to its ayah count.
    - Screen: same fields as Book, labelled "Total episodes" and "Watched up to (episode)".
  - `UpdateDialog` (Numbers items only): "+ today" and "set to" spin boxes, kept in sync, plus quick +N buttons and
    "Finished". Screen gets "+1 episode / +2 / +5". Labels and steps come from `ADD_LABEL`/`SET_LABEL`/`QUICK_STEPS`.
  - `TypeDialog`: name, colour swatches, "A count" / "Percent (0–100%)", unit, optional wording for each label (the
    default is shown as placeholder text), quick buttons. `TypesDialog`: list with ↑ ↓ Edit Delete and "+ New type".
  - `SettingsDialog` (gear button): "Open when Windows starts" checkbox; "Manage track types…"; Backup copy: path, Choose/Change folder…,
    Open folder, Copy now, Stop using; data folder path + Open data folder. If the chosen folder already has a different
    `tracker.db`, it asks: "Replace it with this PC's data" (default) / "Use that copy here instead" (confirms, then
    `restore_from`) / Cancel. It refuses the main data folder itself.
  - `ChecklistDialog` (Checklist items): the Plan/Completed mini window. Enter adds a step, the circle toggles it,
    × deletes it, double-click renames it. Each step is a `TaskRow` (grip "⠿", open-hand cursor): holding and moving it
    starts a `QDrag` with mime `TASK_MIME` (the task id). Each column's inner widget is a `DropList` that shows a
    blue `marker` line during `dragMoveEvent` and, on drop, calls `drop_task(id, done, index)` →
    `Store.move_task(task_id, done, index)` (index among that column's *other* steps; moving across columns ticks /
    unticks). The columns are rebuilt in `finish_drag()`, called by the source row **after** `drag.exec()` returns,
    never during the drop (the dragged row would be deleted while Qt still uses it). Both columns use the saved order
    (Completed used to be sorted newest-first). It emits `completed(title)`. There's no mode checkbox in it any more.
  - `MainWindow.update_progress()` routes by mode: checklist → `open_checklist()`, numbers → `UpdateDialog`.
    The card's progress bar does the same (not clickable for a Completed Numbers item). The "⋯" menu shows
    "Open checklist" or "Update progress…" accordingly.
- **Habits UI** (`main.py`, section "habits"):
  - `HABIT_PAGES` keys `H_Active` / `H_Planned` / `H_Completed` share `nav_group` with the library pages.
  - `MainWindow.stack` (`QStackedWidget`): index 0 is the library (tiles, filters, card list), index 1 is
    `HabitsView`. `refresh()` routes to `_refresh_habits()` on habit pages (`is_habit_page()`).
    "+ New" / Ctrl+N add a habit there.
  - `HabitsView`: the centred column (no add box: the owner asked to keep only "+ New habit"), `rows`,
    and `done_head` (the collapsible "Done today" button). It keeps the scroll position the same way as
    `refresh()`.
  - `HabitRow`: a `CheckCircle` (a painted round tick: green when done, dashed when not started), title (struck
    through when done today), meta line, and "N missed days, tick them" (`missed_btn`). On the right: a mini bar
    and %, Start / Extend…, and a "⋯" menu. Clicking the row opens the days window.
  - `HabitDialog`: add or edit. Name, days spin with quick buttons 7/21/30/40/66/100 (`days` property), Start
    today / Plan for later; when editing, "Day 1 was" (`QDateEdit`, max today) and an optional note.
  - `HabitDaysDialog`: one `DayCell` per day, 7 per row. Its `state` property is done / missed / today / future,
    styled in `STYLE`. Clicking ticks or unticks; read-only unless Active. "Extend timeline…" opens `ExtendDialog`.
  - `MainWindow.day_timer` (30 s) calls `_check_new_day()`, which refreshes after midnight so today starts unticked.
- `button(text, name, slot)` connects `clicked`, which passes a `checked` bool to the slot. Never wire it straight to a
  method with an optional first argument (e.g. `choose_folder(folder=None)` got `False` and did nothing): use
  `lambda: self.method()`. Tests should click the real button, not just call the method.
- Qt reads `#RRGGBBAA` as `#AARRGGBB`, so never append alpha to a hex colour in a stylesheet: use `rgba(color, a)`.
  (This made type-tag borders the wrong colour until 2026-12-21.)
- `TypeDialog` colour swatches: 9 per row; colours used by other types are disabled, crossed out, with the tooltip
  "Used by <type>".
- A real `QDrag.exec()` on Windows waits for the physical mouse button, so it hangs in scripted tests. `test_ui.py`
  swaps `PySide6.QtGui.QDrag` for a fake that drops on the target, and calls the real drag/drop handlers.
- `fit_height(dialog)`: Qt sizes dialogs without word-wrap heights, which clipped the Settings text; Settings calls it on show.
- `x.exec() or other()` skips `other()` when the dialog is accepted (exec returns 1). That bug left cards showing an old
  type name; call things on separate lines.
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
- 2026-12-21: made track types fully customisable (table `types`, `TrackType`, `TypeDialog`, `TypesDialog`,
  "+ New type" in the add window, dynamic filters). The owner's five types became editable types with the same keys;
  their data was unchanged (14 items, 29 steps, 52 history entries). Database backup before the change:
  `C:\Users\User\Documents\Tracker_data_backup_before_database_2026-12-20\tracker_before_custom_types_2026-12-21.db`.
  The owner has set the backup copy to `G:\My Drive\Tracker Data`. Rebuilt the exe.
- 2026-12-21: every track type must have its own colour (enforced on add/edit, fixed on load); the palette grew to 18
  with generated colours beyond it. Fixed type-tag borders and faded swatches using `#RRGGBBAA` (Qt reads it as
  ARGB). The owner's 6 types already had distinct colours, so nothing changed in their data. Rebuilt the exe.
- 2026-12-21: checklist steps can be reordered by drag and drop (within a column and across, which ticks/unticks);
  `Store.move_task`, `TaskRow`, `DropList`. The order is saved. Rebuilt the exe. The owner's data was unchanged
  (15 items, 38 steps, 52 history entries); backup: `...\tracker_before_step_reorder_2026-12-21.db`.
- 2026-12-23: added the habit tracker (sidebar HABITS: Habit I Want To Build / Future habits / Completed habits),
  tables `habits` + `habit_days`, schema 3, the days window with back-ticking, and extend. Added 3 storage tests,
  UI habit tests (screenshots 18–23) and 4 habit scroll checks. Rebuilt the exe.
  The owner's data was unchanged (17 items, 73 steps, 75 history entries, 6 types, 0 habits); backup:
  `...\tracker_before_habits_2026-12-23.db`.
- 2026-12-23: the middle tile shows pages read this year (was this week) and today.
- 2026-12-25: removed the "Add a habit" box (only "+ New habit" now); the pages tile also shows how many days this
  year had pages read ("read on N days"). Rebuilt the exe.
