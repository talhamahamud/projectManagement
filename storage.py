"""Database storage for the Personal Tracker.

All data lives in one SQLite database file, data/tracker.db (the MAIN copy), with tables:
  items  - every project / book / course / surah / screen item
  tasks  - plan / completed checklist steps for an item
  log    - one row per progress update (your daily history)
  meta   - schema version etc.
  habits / habit_days - the habit tracker: each habit, and one row per day it was ticked

Optionally a second, identical copy is kept in a folder of the user's choice (e.g. a Google Drive
folder): the "mirror". The main copy always wins: after every save, and at start-up, the mirror is
overwritten so it matches the main copy exactly.

The first time this version starts it imports the old Excel file (data/tracker.xlsx) and then renames
that file to tracker_excel_before_database.xlsx, so the old data is never deleted.
"""
from __future__ import annotations

import dataclasses
import filecmp
import os
import shutil
import sqlite3
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

STATUSES = ("Active", "Planned", "Completed")
# Every item has one progress mode (the `use_checklist` column):
#   numbers   -> current/total are typed in (Update dialog)
#   checklist -> progress = ticked steps / all steps x total (Plan/Completed window)
CHECKLIST_UNIT = "checklist"     # log unit for checklist-driven changes (kept out of "pages read")

DB_NAME = "tracker.db"
OLD_EXCEL_NAME = "tracker.xlsx"                          # before 2026-12-20 the data lived here
OLD_EXCEL_DONE = "tracker_excel_before_database.xlsx"   # ...and is renamed to this after import
SCHEMA_VERSION = "3"      # 2: track types are data (table `types`); 3: habits (tables `habits`, `habit_days`)
KEEP_BACKUPS = 14

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id TEXT PRIMARY KEY, position INTEGER NOT NULL, type TEXT NOT NULL, title TEXT NOT NULL,
    status TEXT NOT NULL, current INTEGER NOT NULL, total INTEGER NOT NULL,
    use_checklist INTEGER NOT NULL, notes TEXT NOT NULL, created TEXT NOT NULL, started TEXT NOT NULL,
    completed TEXT NOT NULL, updated TEXT NOT NULL, pinned INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY, position INTEGER NOT NULL, item_id TEXT NOT NULL, text TEXT NOT NULL,
    done INTEGER NOT NULL, created TEXT NOT NULL, done_on TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS log (
    seq INTEGER PRIMARY KEY, timestamp TEXT NOT NULL, item_id TEXT NOT NULL, title TEXT NOT NULL,
    type TEXT NOT NULL, from_value INTEGER NOT NULL, to_value INTEGER NOT NULL,
    change INTEGER NOT NULL, unit TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS types (
    key TEXT PRIMARY KEY, position INTEGER NOT NULL, name TEXT NOT NULL, color TEXT NOT NULL,
    unit TEXT NOT NULL, percent INTEGER NOT NULL, total_label TEXT NOT NULL, current_label TEXT NOT NULL,
    add_label TEXT NOT NULL, set_label TEXT NOT NULL, title_hint TEXT NOT NULL, quick_steps TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS habits (
    id TEXT PRIMARY KEY, position INTEGER NOT NULL, title TEXT NOT NULL, days INTEGER NOT NULL,
    status TEXT NOT NULL, start TEXT NOT NULL, notes TEXT NOT NULL, created TEXT NOT NULL,
    completed TEXT NOT NULL, updated TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS habit_days (
    habit_id TEXT NOT NULL, day TEXT NOT NULL, PRIMARY KEY (habit_id, day));
"""
MAX_HABIT_DAYS = 3650
TYPE_COLS = ("key", "name", "color", "unit", "percent", "total_label", "current_label",
             "add_label", "set_label", "title_hint", "quick_steps")
# colours offered for track types (VS Code Dark+ syntax colours); green is kept for "completed"
TYPE_COLORS = ("#3794FF", "#4EC9B0", "#C586C0", "#DCDCAA", "#F48771", "#9CDCFE",
               "#CE9178", "#D7BA7D", "#B5CEA8", "#D16969", "#4FC1FF", "#E2C08D",
               "#C9A0FF", "#FFB86C", "#F2A0D8", "#8AA8FF", "#FF7A90", "#A8B8C8")
# every track type has its own colour: no two types may share one (checked case-insensitively)


def norm_color(c) -> str:
    """'#ab12cd' -> '#AB12CD'; anything that isn't #RRGGBB -> ''."""
    c = _str(c).strip().upper()
    if len(c) == 7 and c[0] == "#" and all(ch in "0123456789ABCDEF" for ch in c[1:]):
        return c
    return ""


def free_color(used) -> str:
    """First palette colour not in `used`; past the palette, generate new distinct ones."""
    used = {norm_color(u) for u in used}
    for c in TYPE_COLORS:
        if c not in used:
            return c
    import colorsys
    n = 0
    while True:            # golden-angle hues, soft enough for the dark theme
        r, g, b = colorsys.hls_to_rgb(((n * 137.508) % 360) / 360, 0.70, 0.55)
        c = "#%02X%02X%02X" % (round(r * 255), round(g * 255), round(b * 255))
        if c not in used:
            return c
        n += 1


def today() -> str:
    return date.today().isoformat()


def now() -> str:
    return datetime.now().replace(microsecond=0).isoformat(sep=" ")


def new_id() -> str:
    return uuid.uuid4().hex[:10]


# ---------------------------------------------------------------- converters
def _iso_date(v) -> str:
    if v is None or v == "":
        return ""
    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    try:
        return date.fromisoformat(str(v).strip()[:10]).isoformat()
    except ValueError:
        return ""


def _iso_dt(v) -> str:
    if v is None or v == "":
        return ""
    if isinstance(v, datetime):
        return v.replace(microsecond=0).isoformat(sep=" ")
    if isinstance(v, date):
        return datetime(v.year, v.month, v.day).isoformat(sep=" ")
    s = str(v).strip().replace("T", " ")
    try:
        return datetime.fromisoformat(s).replace(microsecond=0).isoformat(sep=" ")
    except ValueError:
        return ""


def _int(v, default=0) -> int:
    try:
        return int(round(float(v)))
    except (TypeError, ValueError):
        return default


def _bool(v) -> bool:
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v != 0
    return str(v).strip().lower() in ("true", "yes", "1", "y")


def _str(v) -> str:
    return "" if v is None else str(v)


# ---------------------------------------------------------------- models
@dataclass
class TrackType:
    """A kind of thing to track (Project, Book, ... or one the user made). Items refer to it by `key`,
    so renaming a type never touches its items. Empty labels are filled in from `unit`."""
    key: str
    name: str
    color: str = "#3794FF"
    unit: str = "steps"          # plural word, e.g. "pages"; "%" for percent types
    percent: bool = False        # True: always out of 100 (like Project)
    total_label: str = ""        # e.g. "Total pages"
    current_label: str = ""      # e.g. "Pages already read"
    add_label: str = ""          # e.g. "Pages read today"
    set_label: str = ""          # e.g. "Or set current page"
    title_hint: str = ""         # placeholder for the title, e.g. "e.g. Atomic Habits"
    quick_steps: str = "1, 5, 10"

    @property
    def unit_word(self) -> str:
        return "%" if self.percent else (self.unit.strip() or "steps")

    def text(self, which: str) -> str:
        """Label to show, with a sensible default when the user left it empty."""
        u = self.unit_word
        cap = u[:1].upper() + u[1:]
        default = {
            "total": "" if self.percent else f"Total {u}",
            "current": "Current progress (%)" if self.percent else f"{cap} already done",
            "add": "Progress made today" if self.percent else f"{cap} done today",
            "set": "Or set total progress" if self.percent else f"Or set {u} done",
            "hint": f"e.g. My {self.name.lower()}",
        }[which]
        own = {"total": self.total_label, "current": self.current_label, "add": self.add_label,
               "set": self.set_label, "hint": self.title_hint}[which].strip()
        return own or default

    def steps(self) -> list[int]:
        out = []
        for part in self.quick_steps.replace(";", ",").replace(" ", ",").split(","):
            n = _int(part, 0) if part.strip() else 0
            if n > 0 and n not in out:
                out.append(n)
        return out[:5] or [1, 5, 10]


# the five types the app started with; seeded into every new database (their keys never change)
BUILTIN_TYPES = (
    TrackType("Project", "Project", "#3794FF", "%", True, "", "Current progress (%)", "Progress made today",
              "Or set total progress", "e.g. Portfolio website", "5, 10, 25"),
    TrackType("Book", "Book", "#4EC9B0", "pages", False, "Total pages", "Pages already read",
              "Pages read today", "Or set current page", "e.g. Atomic Habits", "5, 10, 25"),
    TrackType("Course", "Course", "#C586C0", "lessons", False, "Total lessons / modules", "Lessons already done",
              "Lessons done today", "Or set lessons completed", "e.g. Machine Learning Specialization", "1, 2, 5"),
    TrackType("Surah", "Surah", "#DCDCAA", "ayahs", False, "Total ayahs", "Ayahs already done",
              "Ayahs done today", "Or set ayahs completed", "Type a surah name or number, e.g. Al-Mulk or 67",
              "1, 5, 10"),
    TrackType("Screen", "Screen", "#F48771", "episodes", False, "Total episodes", "Watched up to (episode)",
              "Episodes watched today", "Or set episode watched up to", "e.g. Breaking Bad, Attack on Titan",
              "1, 2, 5"),
)


@dataclass
class Item:
    id: str
    type: str
    title: str
    status: str = "Active"
    current: int = 0
    total: int = 100
    use_checklist: bool = False
    notes: str = ""
    created: str = field(default_factory=today)
    started: str = ""
    completed: str = ""
    updated: str = field(default_factory=now)
    pinned: bool = False

    @property
    def fraction(self) -> float:
        if self.total <= 0:
            return 0.0
        return max(0.0, min(1.0, self.current / self.total))

    @property
    def percent(self) -> int:
        # floor, so 99.6% is never shown as 100% before it is really done
        return int(self.fraction * 100)


@dataclass
class Task:
    id: str
    item_id: str
    text: str
    done: bool = False
    created: str = field(default_factory=today)
    done_on: str = ""


@dataclass
class LogEntry:
    timestamp: str
    item_id: str
    title: str
    type: str
    from_: int
    to: int
    change: int
    unit: str


@dataclass
class Habit:
    """A habit to build for `days` days. Each day it's done is ticked (done_days, ISO dates).
    Day 1 is `start`; days from start to today can be ticked, so a forgotten day can be ticked later.
    It's Completed once `days` days are ticked (or when marked completed); extending adds days."""
    id: str
    title: str
    days: int = 30
    status: str = "Active"       # Active | Planned (to build later) | Completed
    start: str = ""              # ISO date of day 1; "" while planned
    notes: str = ""
    created: str = field(default_factory=today)
    completed: str = ""
    updated: str = field(default_factory=now)
    done_days: set = field(default_factory=set)


# ---------------------------------------------------------------- store
def _connect(path: str) -> sqlite3.Connection:
    con = sqlite3.connect(path, timeout=5)
    try:
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=DELETE")   # one self-contained file: safe to copy
    except BaseException:
        con.close()      # never leave the file open (Windows couldn't rename a damaged file)
        raise
    return con


def _read_db(path: str) -> tuple[list[dict], list[dict], list[dict], list[dict]]:
    """Raw rows of a tracker database. Raises sqlite3.DatabaseError if it isn't one."""
    con = _connect(path)
    try:
        names = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"items", "tasks", "log"} <= names:
            raise sqlite3.DatabaseError("not a tracker database")
        items = [dict(r) for r in con.execute("SELECT * FROM items ORDER BY position")]
        tasks = [dict(r) for r in con.execute("SELECT * FROM tasks ORDER BY position")]
        log = [dict(r) | {"from": r["from_value"], "to": r["to_value"]}
               for r in con.execute("SELECT * FROM log ORDER BY seq")]
        types = ([dict(r) for r in con.execute("SELECT * FROM types ORDER BY position")]
                 if "types" in names else [])
        return items, tasks, log, types
    finally:
        con.close()


def _read_habits(path: str) -> tuple[list[dict], list[dict]]:
    """Raw habit rows (empty for databases from before habits existed)."""
    con = _connect(path)
    try:
        names = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        habits = ([dict(r) for r in con.execute("SELECT * FROM habits ORDER BY position")]
                  if "habits" in names else [])
        days = ([dict(r) for r in con.execute("SELECT * FROM habit_days ORDER BY habit_id, day")]
                if "habit_days" in names else [])
        return habits, days
    finally:
        con.close()


def db_summary(path: str) -> dict | None:
    """{'items': n, 'tasks': n, 'log': n, 'updated': latest change} for a database file, or None."""
    try:
        items, tasks, log, _ = _read_db(path)
    except (sqlite3.Error, OSError):
        return None
    latest = max([_str(i.get("updated")) for i in items] + [_str(e.get("timestamp")) for e in log] + [""])
    return {"items": len(items), "tasks": len(tasks), "log": len(log), "updated": latest}


def _read_old_excel(path: str) -> tuple[list[dict], list[dict], list[dict]]:
    """Rows of the old Excel file (sheets Items / Tasks / Log, read by header name)."""
    from openpyxl import load_workbook     # only needed for the one-time import
    wb = load_workbook(path, data_only=True)
    out = []
    for sheet in ("Items", "Tasks", "Log"):
        rows = []
        if sheet in wb.sheetnames:
            it = wb[sheet].iter_rows(values_only=True)
            header = next(it, None) or ()
            keys = [_str(h).strip().lower() for h in header]
            for values in it:
                if values is None or all(v in (None, "") for v in values):
                    continue
                rows.append({k: v for k, v in zip(keys, values) if k})
        out.append(rows)
    wb.close()
    return out[0], out[1], out[2], []


class Store:
    def __init__(self, path: str, mirror_dir: str = ""):
        """path: the main database file (data/tracker.db).
        mirror_dir: optional folder that keeps an identical copy (e.g. Google Drive)."""
        self.path = os.path.abspath(path)
        self.folder = os.path.dirname(self.path)
        self.backup_dir = os.path.join(self.folder, "backups")
        self.mirror_dir = os.path.abspath(mirror_dir) if mirror_dir else ""
        self.items: list[Item] = []
        self.tasks: list[Task] = []
        self.log: list[LogEntry] = []
        self.types: list[TrackType] = []
        self.habits: list[Habit] = []
        self.dirty = False          # True when changes are waiting to be written
        self.save_error = ""        # last save problem
        self.load_warning = ""      # set if a damaged file had to be set aside
        self.load_note = ""         # one-time info, e.g. "imported from Excel"
        self.mirror_pending = False  # True when the mirror still has to be brought up to date
        self.mirror_error = ""
        self.mirror_synced = ""     # time of the last successful mirror update / check
        os.makedirs(self.folder, exist_ok=True)

        old_excel = os.path.join(self.folder, OLD_EXCEL_NAME)
        if os.path.exists(self.path):
            self._load_db()
        elif os.path.exists(old_excel):
            self._import_excel(old_excel)
        elif self.mirror_path and db_summary(self.mirror_path):
            # new PC / lost main copy: start from the mirror
            shutil.copyfile(self.mirror_path, self.path)
            self._load_db()
            self.load_note = f"Your data was restored from the backup copy in:\n{self.mirror_dir}"
        else:
            self.types = [dataclasses.replace(t) for t in BUILTIN_TYPES]
            self.dirty = True
            self.save()
        if self.dirty:
            self.save()
        self._daily_backup()
        self.sync_mirror()

    # ------------------------------------------------------------ load/save
    @property
    def mirror_path(self) -> str:
        return os.path.join(self.mirror_dir, DB_NAME) if self.mirror_dir else ""

    def _load_db(self):
        try:
            self._ingest(*_read_db(self.path))
            self._ingest_habits(*_read_habits(self.path))
        except sqlite3.DatabaseError as exc:   # damaged / not a database
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            bad = self.path.replace(".db", f"_damaged_{stamp}.db")
            shutil.move(self.path, bad)
            self.items, self.tasks, self.log, self.types = [], [], [], [dataclasses.replace(t) for t in BUILTIN_TYPES]
            self.habits = []
            self.load_warning = (f"The database could not be read ({exc}).\n"
                                 f"It was kept as:\n{bad}\nA new empty database was created; "
                                 f"you can restore from the backups folder or the backup copy.")
            self.dirty = True

    def _import_excel(self, path: str):
        """One-time move from the old Excel file. The Excel file is renamed, never deleted."""
        self._ingest(*_read_old_excel(path))
        self.dirty = True
        if not self.save():
            raise RuntimeError(f"Could not create the database: {self.save_error}")
        check = Store.__new__(Store)       # read it back and compare before touching the Excel file
        check.items, check.tasks, check.log, check.types, check.dirty = [], [], [], [], False
        check._ingest(*_read_db(self.path))
        if (check.items, check.tasks, check.log, check.types) != (self.items, self.tasks, self.log, self.types):
            os.remove(self.path)
            raise RuntimeError("The database copy didn't match the Excel file; nothing was changed.")
        target = os.path.join(self.folder, OLD_EXCEL_DONE)
        if os.path.exists(target):
            target = target.replace(".xlsx", f"_{datetime.now():%Y%m%d-%H%M%S}.xlsx")
        moved = (f"Your data ({len(self.items)} items, {len(self.tasks)} checklist steps, "
                 f"{len(self.log)} history entries) was moved from Excel into the new database.\n")
        try:
            os.replace(path, target)
            self.load_note = moved + f"The old Excel file was kept as {os.path.basename(target)}."
        except OSError:      # e.g. open in Excel: leave it where it is (the database is used from now on)
            self.load_note = moved + "The old Excel file was left in place; it isn't used any more."

    def _ingest(self, item_rows, task_rows, log_rows, type_rows=()):
        """Turn raw rows (from the database or the old Excel file) into objects, tolerantly."""
        for row in type_rows:
            key = _str(row.get("key")).strip()
            if not key or any(t.key == key for t in self.types):
                continue
            self.types.append(TrackType(
                key=key, name=_str(row.get("name")).strip() or key, color=_str(row.get("color")) or TYPE_COLORS[0],
                unit=_str(row.get("unit")), percent=_bool(row.get("percent")),
                total_label=_str(row.get("total_label")), current_label=_str(row.get("current_label")),
                add_label=_str(row.get("add_label")), set_label=_str(row.get("set_label")),
                title_hint=_str(row.get("title_hint")), quick_steps=_str(row.get("quick_steps")) or "1, 5, 10"))
        if not self.types:            # databases from before types were data, and the old Excel file
            self.types = [dataclasses.replace(t) for t in BUILTIN_TYPES]
            self.dirty = True
        self._unique_colors()
        for row in item_rows:
            if not row.get("id") or not row.get("title"):
                continue
            typ = self._type_key_for(_str(row.get("type")).strip())
            status = _str(row.get("status")).strip().title()
            status = status if status in STATUSES else "Active"
            total = 100 if self.type_of(typ).percent else max(1, _int(row.get("total"), 1))
            self.items.append(Item(
                id=_str(row["id"]), type=typ, title=_str(row["title"]).strip(),
                status=status,
                current=max(0, min(total, _int(row.get("current")))),
                total=total,
                pinned=_bool(row.get("pinned")),
                use_checklist=_bool(row.get("use_checklist")),
                notes=_str(row.get("notes")),
                created=_iso_date(row.get("created")) or today(),
                started=_iso_date(row.get("started")),
                completed=_iso_date(row.get("completed")),
                updated=_iso_dt(row.get("updated")) or now(),
            ))
        ids = {i.id for i in self.items}
        for row in task_rows:
            if not row.get("id") or _str(row.get("item_id")) not in ids:
                continue
            self.tasks.append(Task(
                id=_str(row["id"]), item_id=_str(row["item_id"]),
                text=_str(row.get("text")).strip(), done=_bool(row.get("done")),
                created=_iso_date(row.get("created")) or today(),
                done_on=_iso_date(row.get("done_on")),
            ))
        for row in log_rows:
            ts = _iso_dt(row.get("timestamp"))
            if not ts:
                continue
            self.log.append(LogEntry(
                timestamp=ts, item_id=_str(row.get("item_id")),
                title=_str(row.get("title")), type=_str(row.get("type")),
                from_=_int(row.get("from")), to=_int(row.get("to")),
                change=_int(row.get("change")), unit=_str(row.get("unit")),
            ))
        # checklist-mode items: make progress match the ticked steps (older versions could let them drift)
        for it in self.items:
            value = self._checklist_value(it)
            if value is not None and value != it.current:
                it.current = value
                if value >= it.total and it.status != "Completed":
                    it.status, it.completed = "Completed", it.completed or today()
                elif value < it.total and it.status == "Completed":
                    it.status, it.completed = "Active", ""
                self.dirty = True

    def _ingest_habits(self, habit_rows, day_rows):
        for row in habit_rows:
            hid = _str(row.get("id")).strip()
            title = _str(row.get("title")).strip()
            if not hid or not title or any(h.id == hid for h in self.habits):
                continue
            status = _str(row.get("status")).strip().title()
            status = status if status in STATUSES else "Active"
            start = _iso_date(row.get("start"))
            if status != "Planned" and not start:
                start = _iso_date(row.get("created")) or today()
            self.habits.append(Habit(
                id=hid, title=title, days=max(1, min(MAX_HABIT_DAYS, _int(row.get("days"), 30))),
                status=status, start=start, notes=_str(row.get("notes")),
                created=_iso_date(row.get("created")) or today(),
                completed=_iso_date(row.get("completed")) if status == "Completed" else "",
                updated=_iso_dt(row.get("updated")) or now()))
        by_id = {h.id: h for h in self.habits}
        for row in day_rows:
            h, day = by_id.get(_str(row.get("habit_id"))), _iso_date(row.get("day"))
            if h and day:
                h.done_days.add(day)

    def _unique_colors(self):
        """Give every type its own colour: the first type keeps a colour, later duplicates get a free one."""
        seen = set()
        for t in self.types:
            c = norm_color(t.color)
            if not c or c in seen:
                c = free_color(seen | {norm_color(x.color) for x in self.types})
                self.dirty = True
            if c != t.color:
                t.color = c
                self.dirty = True
            seen.add(c)

    def _type_key_for(self, raw: str) -> str:
        """Type key for a stored value: exact key, else a case-insensitive key/name match, else a new type
        named after it (so nothing is ever lost), else the first type."""
        if any(t.key == raw for t in self.types):
            return raw
        low = raw.lower()
        for t in self.types:
            if low and low in (t.key.lower(), t.name.lower()):
                return t.key
        if raw:
            self.types.append(TrackType(raw, raw.title(), free_color(t.color for t in self.types)))
            self.dirty = True
            return raw
        return self.types[0].key

    def save(self) -> bool:
        """Write everything to the main database in one transaction (all or nothing),
        then bring the mirror up to date. Returns False (and keeps dirty) if it failed."""
        try:
            con = _connect(self.path)
            try:
                con.executescript(SCHEMA)
                with con:      # one transaction
                    con.execute("DELETE FROM items")
                    con.execute("DELETE FROM tasks")
                    con.execute("DELETE FROM log")
                    con.execute("DELETE FROM types")
                    con.execute("DELETE FROM habits")
                    con.execute("DELETE FROM habit_days")
                    con.executemany(
                        "INSERT INTO habits VALUES (?,?,?,?,?,?,?,?,?,?)",
                        [(h.id, n, h.title, h.days, h.status, h.start, h.notes, h.created, h.completed,
                          h.updated) for n, h in enumerate(self.habits)])
                    con.executemany(
                        "INSERT INTO habit_days VALUES (?,?)",
                        [(h.id, d) for h in self.habits for d in sorted(h.done_days)])
                    con.executemany(
                        "INSERT INTO types VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                        [(t.key, n, t.name, t.color, t.unit, int(t.percent), t.total_label, t.current_label,
                          t.add_label, t.set_label, t.title_hint, t.quick_steps)
                         for n, t in enumerate(self.types)])
                    con.executemany(
                        "INSERT INTO items VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        [(i.id, n, i.type, i.title, i.status, i.current, i.total, int(i.use_checklist),
                          i.notes, i.created, i.started, i.completed, i.updated, int(i.pinned))
                         for n, i in enumerate(self.items)])
                    con.executemany(
                        "INSERT INTO tasks VALUES (?,?,?,?,?,?,?)",
                        [(t.id, n, t.item_id, t.text, int(t.done), t.created, t.done_on)
                         for n, t in enumerate(self.tasks)])
                    con.executemany(
                        "INSERT INTO log VALUES (?,?,?,?,?,?,?,?,?)",
                        [(n, e.timestamp, e.item_id, e.title, e.type, e.from_, e.to, e.change, e.unit)
                         for n, e in enumerate(self.log)])
                    con.execute("INSERT OR REPLACE INTO meta VALUES ('schema_version', ?)", (SCHEMA_VERSION,))
            finally:
                con.close()
        except (sqlite3.Error, OSError) as exc:
            self.dirty = True
            self.save_error = f"Could not save: {exc}"
            return False
        self.dirty = False
        self.save_error = ""
        self.mirror_pending = bool(self.mirror_dir)
        self.sync_mirror()
        return True

    # ------------------------------------------------------------ mirror (e.g. Google Drive)
    def set_mirror(self, folder: str) -> bool:
        """Use a new mirror folder ('' = none) and copy the main database there now."""
        self.mirror_dir = os.path.abspath(folder) if folder else ""
        self.mirror_error = ""
        self.mirror_synced = ""
        self.mirror_pending = bool(self.mirror_dir)
        return self.sync_mirror()

    def sync_mirror(self) -> bool:
        """Make the mirror identical to the main database. The main copy always wins:
        whatever differs in the mirror is replaced. Returns True when the mirror is up to date."""
        if not self.mirror_dir:
            self.mirror_pending, self.mirror_error = False, ""
            return True
        if self.dirty:                # main copy not saved yet: never copy an older state
            self.mirror_pending = True
            return False
        target = self.mirror_path
        tmp = target + ".tmp"
        try:
            if not os.path.isdir(self.mirror_dir):
                raise FileNotFoundError(f"folder not found: {self.mirror_dir}")
            if not (os.path.exists(target) and filecmp.cmp(self.path, target, shallow=False)):
                shutil.copyfile(self.path, tmp)
                os.replace(tmp, target)        # atomic: the mirror is never half-written
                if not filecmp.cmp(self.path, target, shallow=False):
                    raise OSError("the copy doesn't match")
        except OSError as exc:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass
            self.mirror_pending = True
            self.mirror_error = ("the backup folder isn't available right now"
                                 if isinstance(exc, FileNotFoundError) else (exc.strerror or str(exc)))
            return False
        self.mirror_pending, self.mirror_error = False, ""
        self.mirror_synced = now()
        return True

    def restore_from(self, source: str):
        """Replace the main database with another tracker database (e.g. the mirror copy).
        The current main database is first kept in backups/. Raises ValueError if source isn't valid."""
        if not db_summary(source):
            raise ValueError("That file isn't a tracker database.")
        # take the new data first: the safety backup below must never overwrite the source
        shutil.copyfile(source, self.path + ".tmp")
        if not self.dirty or self.save():
            os.makedirs(self.backup_dir, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            keep, n = os.path.join(self.backup_dir, f"tracker_before_restore_{stamp}.db"), 1
            while os.path.exists(keep):
                n += 1
                keep = os.path.join(self.backup_dir, f"tracker_before_restore_{stamp}_{n}.db")
            shutil.copyfile(self.path, keep)
        os.replace(self.path + ".tmp", self.path)
        self.items, self.tasks, self.log, self.types, self.habits = [], [], [], [], []
        self.dirty = False
        self._load_db()
        if self.dirty:
            self.save()
        self.mirror_pending = bool(self.mirror_dir)
        self.sync_mirror()

    def _daily_backup(self):
        """Keep one copy per day in data/backups, newest KEEP_BACKUPS only (old .xlsx backups are left alone)."""
        try:
            os.makedirs(self.backup_dir, exist_ok=True)
            target = os.path.join(self.backup_dir, f"tracker_{today()}.db")
            if not os.path.exists(target) and os.path.exists(self.path):
                shutil.copyfile(self.path, target)
            files = sorted(f for f in os.listdir(self.backup_dir)
                           if f.startswith("tracker_20") and f.endswith(".db"))
            for old in files[:-KEEP_BACKUPS]:
                os.remove(os.path.join(self.backup_dir, old))
        except OSError:
            pass  # a backup problem must never stop the app

    def _commit(self):
        self.dirty = True
        self.save()

    # ------------------------------------------------------------ track types
    def type_of(self, key: str) -> TrackType:
        t = next((t for t in self.types if t.key == key), None)
        return t or TrackType(key, key or "Item", TYPE_COLORS[0])

    def free_color(self, except_key: str = "") -> str:
        """A colour no other type uses."""
        return free_color(t.color for t in self.types if t.key != except_key)

    def color_owner(self, color: str, except_key: str = "") -> TrackType | None:
        c = norm_color(color)
        return next((t for t in self.types if t.key != except_key and norm_color(t.color) == c), None)

    def unit(self, it: Item) -> str:
        return self.type_of(it.type).unit_word

    def items_of_type(self, key: str) -> int:
        return sum(1 for i in self.items if i.type == key)

    def _clean_type(self, name: str, fields: dict, key: str = "") -> dict:
        name = name.strip()
        if not name:
            raise ValueError("Please enter a name for the type.")
        if any(t.name.lower() == name.lower() and t.key != key for t in self.types):
            raise ValueError(f"There's already a type called “{name}”.")
        out = {"name": name}
        for k in TYPE_COLS[2:]:
            if k in fields:
                v = fields[k]
                out[k] = bool(v) if k == "percent" else _str(v).strip()
        if "color" in out:
            c = norm_color(out["color"])
            if not c:
                raise ValueError("Please pick a colour.")
            other = next((t for t in self.types if t.key != key and norm_color(t.color) == c), None)
            if other:
                raise ValueError(f"That colour is already used by “{other.name}”. Every type needs its own colour.")
            out["color"] = c
        if not out.get("percent", False) and "unit" in out and not out["unit"]:
            raise ValueError("Please enter what you count, e.g. pages, episodes or km.")
        return out

    def add_type(self, name: str, **fields) -> TrackType:
        """New track type. fields: color, unit, percent, total_label, current_label, add_label,
        set_label, title_hint, quick_steps (all optional except unit for counted types)."""
        f = self._clean_type(name, {"unit": "steps", **fields})
        t = TrackType(key="t_" + new_id(), **f)
        if "color" not in fields:
            t.color = self.free_color()
        self.types.append(t)
        self._commit()
        return t

    def update_type(self, key: str, name: str, **fields) -> TrackType:
        """Change a type's name/colour/wording. Switching to or from % rescales its items' progress."""
        t = next((t for t in self.types if t.key == key), None)
        if not t:
            raise ValueError("That type doesn't exist any more.")
        f = self._clean_type(name, fields, key)
        was_percent = t.percent
        for k, v in f.items():
            setattr(t, k, v)
        if t.percent != was_percent:
            for it in self.items:
                if it.type != key:
                    continue
                if t.percent:      # e.g. 30 / 300 pages -> 10 %
                    it.current, it.total = min(100, round(it.fraction * 100)), 100
                # from % to counted: keep "x of 100" (the user can set the real total in Edit)
                if it.use_checklist:
                    v = self._checklist_value(it)
                    if v is not None:
                        it.current = v
        self._commit()
        return t

    def delete_type(self, key: str):
        """Remove a type that no item uses. Raises ValueError otherwise (nothing is ever deleted with it)."""
        n = self.items_of_type(key)
        if n:
            raise ValueError(f"{n} item{'s' if n != 1 else ''} still use this type. "
                             "Change their type (Edit) or delete them first.")
        if len(self.types) <= 1:
            raise ValueError("You need at least one type.")
        self.types = [t for t in self.types if t.key != key]
        self._commit()

    def move_type(self, key: str, step: int):
        """Move a type up (-1) or down (+1) in the list."""
        i = next((n for n, t in enumerate(self.types) if t.key == key), None)
        if i is None:
            return
        j = max(0, min(len(self.types) - 1, i + step))
        if i != j:
            self.types.insert(j, self.types.pop(i))
            self._commit()

    # ------------------------------------------------------------ queries
    def get(self, item_id: str) -> Item | None:
        return next((i for i in self.items if i.id == item_id), None)

    def items_by(self, status: str, type_: str | None = None) -> list[Item]:
        out = [i for i in self.items if i.status == status and (not type_ or i.type == type_)]
        if status == "Completed":
            out.sort(key=lambda i: (i.completed, i.updated), reverse=True)
        elif status == "Planned":
            out.sort(key=lambda i: i.created)
        else:
            out.sort(key=lambda i: i.updated, reverse=True)
        out.sort(key=lambda i: not i.pinned)   # stable: pinned first, same order inside
        return out

    def count(self, status: str) -> int:
        return sum(1 for i in self.items if i.status == status)

    def tasks_for(self, item_id: str) -> list[Task]:
        return [t for t in self.tasks if t.item_id == item_id]

    def stats(self) -> dict:
        d = date.today()
        week_start = (d - timedelta(days=d.weekday())).isoformat()
        year = str(d.year)
        pages = [e for e in self.log if e.type == "Book" and e.unit != CHECKLIST_UNIT and e.change > 0]
        pages_week = sum(e.change for e in pages if e.timestamp[:10] >= week_start)
        pages_today = sum(e.change for e in pages if e.timestamp[:10] == d.isoformat())
        pages_year = sum(e.change for e in pages if e.timestamp[:4] == year)
        days_read_year = len({e.timestamp[:10] for e in pages if e.timestamp[:4] == year})
        return {
            "active": self.count("Active"),
            "planned": self.count("Planned"),
            "pages_week": pages_week,
            "pages_today": pages_today,
            "pages_year": pages_year,
            "days_read_year": days_read_year,     # days this year with at least one page read
            "completed_year": sum(1 for i in self.items
                                  if i.status == "Completed" and i.completed[:4] == year),
            "year": d.year,
        }

    # ------------------------------------------------------------ items
    def _total(self, type_: str, total) -> int:
        """Validated total for a type (percent types, like Project, are always 100)."""
        if not any(t.key == type_ for t in self.types):
            raise ValueError(f"Unknown type {type_}")
        return 100 if self.type_of(type_).percent else max(1, int(total))

    def add_item(self, type_: str, title: str, total: int = 100, current: int = 0,
                 status: str = "Active", notes: str = "", use_checklist: bool = False) -> Item:
        title = title.strip()
        if not title:
            raise ValueError("Title is required")
        total = self._total(type_, total)
        status = status if status in ("Active", "Planned") else "Active"
        it = Item(id=new_id(), type=type_, title=title, status=status, total=total,
                  notes=notes.strip(), use_checklist=bool(use_checklist))
        if status == "Active":
            it.started = today()
        self.items.append(it)
        current = 0 if it.use_checklist else max(0, min(int(current), total))
        if current:
            self._apply_progress(it, current, log=False)
        self._commit()
        return it

    def update_item(self, item_id: str, *, type_: str, title: str, total: int,
                    current: int, notes: str, use_checklist: bool | None = None) -> bool:
        """Edit details (and optionally the progress mode). Returns True if the edit completed the item.
        In checklist mode `current` is ignored: progress comes from the steps."""
        it = self.get(item_id)
        if not it:
            return False
        title = title.strip()
        if not title:
            raise ValueError("Title is required")
        it.total = self._total(type_, total)
        it.type = type_
        it.title = title
        it.notes = notes.strip()
        switched = use_checklist is not None and bool(use_checklist) != it.use_checklist
        if use_checklist is not None:
            it.use_checklist = bool(use_checklist)
        it.current = min(it.current, it.total)
        value = self._mode_value(it, switched, current)
        if it.status == "Completed" and value < it.total:
            it.status = "Active"   # e.g. the total was raised on a finished item
            it.completed = ""
        done = self._apply_progress(it, value)
        self._touch(it)
        self._commit()
        return done

    def delete_item(self, item_id: str):
        self.items = [i for i in self.items if i.id != item_id]
        self.tasks = [t for t in self.tasks if t.item_id != item_id]
        self._commit()

    def set_progress(self, item_id: str, value: int) -> bool:
        """Set current progress. Returns True if this update completed the item."""
        it = self.get(item_id)
        if not it:
            return False
        done = self._apply_progress(it, value)
        self._commit()
        return done

    def _apply_progress(self, it: Item, value: int, log: bool = True) -> bool:
        value = max(0, min(int(value), it.total))
        old = it.current
        if value != old:
            it.current = value
            self._touch(it)
            if log:
                self.log.append(LogEntry(now(), it.id, it.title, it.type, old, value, value - old,
                                         CHECKLIST_UNIT if it.use_checklist else self.unit(it)))
        if it.status == "Planned" and value > 0:
            it.status = "Active"
            it.started = it.started or today()
        if value >= it.total and it.status != "Completed":
            it.status = "Completed"
            it.completed = today()
            it.started = it.started or today()
            it.pinned = False      # finished items don't stay pinned
            return True
        return False

    def set_pinned(self, item_id: str, on: bool):
        """Pinned items are listed first in their section. Doesn't change 'updated'."""
        it = self.get(item_id)
        if it and it.pinned != bool(on):
            it.pinned = bool(on)
            self._commit()

    def start_item(self, item_id: str):
        it = self.get(item_id)
        if it and it.status == "Planned":
            it.status = "Active"
            it.started = it.started or today()
            self._touch(it)
            self._commit()

    def plan_item(self, item_id: str):
        it = self.get(item_id)
        if it and it.status == "Active":
            it.status = "Planned"
            self._touch(it)
            self._commit()

    def complete_item(self, item_id: str):
        it = self.get(item_id)
        if not it or it.status == "Completed":
            return
        if it.use_checklist:            # finishing means every step is done
            for t in self.tasks_for(it.id):
                if not t.done:
                    t.done, t.done_on = True, today()
        self._apply_progress(it, it.total)
        it.status = "Completed"
        it.completed = it.completed or today()
        it.pinned = False
        self._touch(it)
        self._commit()

    def reopen_item(self, item_id: str):
        it = self.get(item_id)
        if it and it.status == "Completed":
            it.status = "Active"
            it.completed = ""
            self._touch(it)
            self._commit()

    def _mode_value(self, it: Item, switched: bool, current: int) -> int:
        """Progress an item should have after an edit or a mode change."""
        if not it.use_checklist:
            return max(0, min(int(current), it.total))
        value = self._checklist_value(it)
        if value is not None:
            return value
        # checklist with no steps yet: start from 0 when switching (unless it was finished)
        return 0 if switched and it.status != "Completed" else it.current

    def set_use_checklist(self, item_id: str, on: bool) -> bool:
        """Switch the progress mode. Returns True if that completed the item."""
        it = self.get(item_id)
        if not it or it.use_checklist == bool(on):
            return False
        it.use_checklist = bool(on)
        value = self._mode_value(it, True, it.current)
        if it.status == "Completed" and value < it.total:
            it.status, it.completed = "Active", ""
        done = self._apply_progress(it, value)
        self._touch(it)
        self._commit()
        return done

    @staticmethod
    def _touch(it: Item):
        it.updated = now()

    # ------------------------------------------------------------ tasks
    def add_task(self, item_id: str, text: str) -> Task | None:
        text = text.strip()
        it = self.get(item_id)
        if not text or not it:
            return None
        t = Task(id=new_id(), item_id=item_id, text=text)
        self.tasks.append(t)
        self._sync_checklist(it)
        self._commit()
        return t

    def set_task_done(self, task_id: str, done: bool) -> bool:
        """Returns True if this change completed the parent item."""
        t = next((t for t in self.tasks if t.id == task_id), None)
        if not t:
            return False
        t.done = bool(done)
        t.done_on = today() if done else ""
        it = self.get(t.item_id)
        completed = self._sync_checklist(it) if it else False
        self._commit()
        return completed

    def rename_task(self, task_id: str, text: str):
        text = text.strip()
        t = next((t for t in self.tasks if t.id == task_id), None)
        if t and text:
            t.text = text
            self._commit()

    def delete_task(self, task_id: str) -> bool:
        t = next((t for t in self.tasks if t.id == task_id), None)
        if not t:
            return False
        self.tasks.remove(t)
        it = self.get(t.item_id)
        completed = self._sync_checklist(it) if it else False
        self._commit()
        return completed

    def move_task(self, task_id: str, done: bool, index: int) -> bool:
        """Drag-and-drop: put a step at `index` among its item's steps in the Plan (done=False) or
        Completed (done=True) column. Moving to the other column ticks / unticks it.
        The order is the order of self.tasks (saved as `position`). Returns True if that completed the item."""
        t = next((t for t in self.tasks if t.id == task_id), None)
        if not t:
            return False
        done = bool(done)
        column = [x for x in self.tasks if x.item_id == t.item_id and x.done == done and x is not t]
        index = max(0, min(int(index), len(column)))
        if t.done != done:
            t.done = done
            t.done_on = today() if done else ""
        self.tasks.remove(t)
        if index < len(column):                       # before the step now at that place
            self.tasks.insert(self.tasks.index(column[index]), t)
        elif column:                                  # after the last step of that column
            self.tasks.insert(self.tasks.index(column[-1]) + 1, t)
        else:                                         # column empty: after the item's other steps
            mine = [n for n, x in enumerate(self.tasks) if x.item_id == t.item_id]
            self.tasks.insert(mine[-1] + 1 if mine else len(self.tasks), t)
        it = self.get(t.item_id)
        completed = self._sync_checklist(it) if it else False
        self._commit()
        return completed

    def checklist_drives(self, it: Item) -> bool:
        """True when the item is in checklist mode."""
        return it.use_checklist

    def _checklist_value(self, it: Item) -> int | None:
        """Progress from ticked steps, or None if not in checklist mode / no steps yet."""
        ts = self.tasks_for(it.id) if it.use_checklist else []
        if not ts:
            return None
        done = sum(t.done for t in ts)
        if done == len(ts):
            return it.total
        # never reach the total (= completed) before every step is ticked, even with a small total
        return min(it.total - 1, round(done * it.total / len(ts)))

    def _sync_checklist(self, it: Item) -> bool:
        """In checklist mode, progress = share of completed steps."""
        value = self._checklist_value(it)
        if value is None:
            return False
        if it.status == "Completed" and value < it.total:
            it.status = "Active"      # a step was un-ticked / added: back in progress
            it.completed = ""
        return self._apply_progress(it, value)

    # ------------------------------------------------------------ habits
    def habit(self, habit_id: str) -> Habit | None:
        return next((h for h in self.habits if h.id == habit_id), None)

    def habits_by(self, status: str) -> list[Habit]:
        return [h for h in self.habits if h.status == status]

    def habit_count(self, status: str) -> int:
        return len(self.habits_by(status))

    @staticmethod
    def habit_done(h: Habit) -> int:
        """Days ticked since day 1 (ticks from before a restart of the habit don't count)."""
        if not h.start:
            return 0
        t = today()
        return sum(1 for d in h.done_days if h.start <= d <= t)

    @staticmethod
    def habit_day(h: Habit) -> int:
        """Which day of the habit today is (1 = the start day); 0 while planned."""
        if not h.start:
            return 0
        return (date.fromisoformat(today()) - date.fromisoformat(h.start)).days + 1

    @staticmethod
    def habit_date(h: Habit, n: int) -> str:
        """ISO date of day n (1-based)."""
        return (date.fromisoformat(h.start) + timedelta(days=n - 1)).isoformat()

    def habit_streak(self, h: Habit) -> int:
        """Days in a row up to today (or yesterday, if today isn't ticked yet)."""
        if not h.start:
            return 0
        d = date.fromisoformat(today())
        if d.isoformat() not in h.done_days:
            d -= timedelta(days=1)
        n = 0
        while d.isoformat() >= h.start and d.isoformat() in h.done_days:
            n += 1
            d -= timedelta(days=1)
        return n

    def habit_missed(self, h: Habit) -> list[str]:
        """Days before today that weren't ticked (only while the habit is being built)."""
        if h.status != "Active" or not h.start:
            return []
        out, d, t = [], date.fromisoformat(h.start), date.fromisoformat(today())
        while d < t:
            if d.isoformat() not in h.done_days:
                out.append(d.isoformat())
            d += timedelta(days=1)
        return out

    @staticmethod
    def _habit_days(days) -> int:
        n = _int(days, 0)
        if not 1 <= n <= MAX_HABIT_DAYS:
            raise ValueError(f"The number of days must be between 1 and {MAX_HABIT_DAYS}.")
        return n

    def _habit_check_done(self, h: Habit) -> bool:
        """Complete an active habit when enough days are ticked. Returns True if it just completed."""
        if h.status == "Active" and self.habit_done(h) >= h.days:
            h.status, h.completed = "Completed", today()
            return True
        return False

    def add_habit(self, title: str, days: int = 30, planned: bool = False, notes: str = "") -> Habit:
        title = (title or "").strip()
        if not title:
            raise ValueError("Give the habit a name.")
        h = Habit(id=new_id(), title=title, days=self._habit_days(days),
                  status="Planned" if planned else "Active",
                  start="" if planned else today(), notes=(notes or "").strip())
        self.habits.append(h)
        self._commit()
        return h

    def update_habit(self, habit_id: str, *, title: str, days: int, notes: str = "",
                     start: str | None = None) -> bool:
        """Edit a habit. start (ISO, not after today) moves day 1 of an active / completed habit.
        Returns True if the change completed it."""
        h = self.habit(habit_id)
        if not h:
            return False
        title = (title or "").strip()
        if not title:
            raise ValueError("Give the habit a name.")
        days = self._habit_days(days)
        if start is not None and h.status != "Planned":
            start = _iso_date(start)
            if not start or start > today():
                raise ValueError("The start day can't be in the future.")
            h.start = start
        old_days = h.days
        h.title, h.days, h.notes = title, days, (notes or "").strip()
        # raising the days of a completed habit above what's ticked reopens it (like extending)
        if h.status == "Completed" and days > old_days and self.habit_done(h) < days:
            h.status, h.completed = "Active", ""
        done_now = self._habit_check_done(h)
        h.updated = now()
        self._commit()
        return done_now

    def set_habit_day(self, habit_id: str, day: str, done: bool) -> bool:
        """Tick / untick one day of an active habit (any day from day 1 to today).
        Returns True if this completed the habit."""
        h = self.habit(habit_id)
        if not h or h.status != "Active":
            return False
        day = _iso_date(day)
        if not day or day < h.start or day > today():
            raise ValueError("Only days from the start of the habit up to today can be ticked.")
        if done:
            h.done_days.add(day)
        else:
            h.done_days.discard(day)
        done_now = self._habit_check_done(h)
        h.updated = now()
        self._commit()
        return done_now

    def start_habit(self, habit_id: str):
        h = self.habit(habit_id)
        if h and h.status == "Planned":
            h.status, h.start, h.completed, h.updated = "Active", today(), "", now()
            self._habit_check_done(h)
            self._commit()

    def plan_habit(self, habit_id: str):
        """Move a habit back to the future list (its ticked days are kept but no longer count)."""
        h = self.habit(habit_id)
        if h and h.status != "Planned":
            h.status, h.start, h.completed, h.updated = "Planned", "", "", now()
            self._commit()

    def complete_habit(self, habit_id: str):
        h = self.habit(habit_id)
        if h and h.status != "Completed":
            if not h.start:
                h.start = today()
            h.status, h.completed, h.updated = "Completed", today(), now()
            self._commit()

    def extend_habit(self, habit_id: str, more_days: int) -> bool:
        """Add days to the habit's timeline; a completed habit goes back to being built.
        Returns True if it is (still) completed afterwards."""
        h = self.habit(habit_id)
        if not h:
            return False
        more = _int(more_days, 0)
        if more < 1:
            raise ValueError("Add at least one day.")
        h.days = self._habit_days(h.days + more)
        if h.status == "Completed":
            h.status, h.completed = "Active", ""
        if h.status == "Active" and not h.start:
            h.start = today()
        done = self._habit_check_done(h)
        h.updated = now()
        self._commit()
        return done

    def delete_habit(self, habit_id: str):
        self.habits = [h for h in self.habits if h.id != habit_id]
        self._commit()
