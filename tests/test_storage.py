"""Run: python -m pytest tests  (or: python tests/test_storage.py)"""
import filecmp
import os
import sqlite3
import sys
import tempfile
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from openpyxl import Workbook  # noqa: E402  (only to build old-style Excel files for the import test)

import storage  # noqa: E402
from storage import Store, db_summary  # noqa: E402


def fresh(mirror=""):
    d = tempfile.mkdtemp()
    return Store(os.path.join(d, "data", "tracker.db"), mirror)


def tables(path):
    con = sqlite3.connect(path)
    try:
        return {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        con.close()


def test_new_database_created():
    s = fresh()
    assert s.path.endswith("tracker.db") and {"items", "tasks", "log", "meta"} <= tables(s.path)
    assert not s.dirty and s.load_note == "" and not s.mirror_pending


def test_book_progress_logs_and_completes():
    s = fresh()
    b = s.add_item("Book", "Deep Work", total=300)
    assert b.status == "Active" and b.started
    assert s.set_progress(b.id, 40) is False
    assert s.set_progress(b.id, 90) is False
    assert b.current == 90 and b.percent == 30
    assert [e.change for e in s.log] == [40, 50]
    assert s.stats()["pages_today"] == 90 and s.stats()["pages_week"] == 90 and s.stats()["pages_year"] == 90
    last_year = f"{date.today().year - 1}-12-31 21:00:00"           # last year's reading isn't counted
    s.log.append(storage.LogEntry(last_year, b.id, b.title, "Book", 0, 500, 500, "pages"))
    assert s.stats()["pages_year"] == 90 and s.stats()["days_read_year"] == 1    # two updates, one day
    s.log.pop()
    earlier = f"{date.today().year}-01-01 08:00:00"
    if earlier[:10] != date.today().isoformat():
        s.log.append(storage.LogEntry(earlier, b.id, b.title, "Book", 0, 7, 7, "pages"))
        assert s.stats()["days_read_year"] == 2 and s.stats()["pages_year"] == 97
        s.log.pop()
    assert s.set_progress(b.id, 999) is True        # clamps to total and completes
    assert b.current == 300 and b.status == "Completed" and b.completed
    assert s.stats()["completed_year"] == 1


def test_percent_never_rounds_up_to_100():
    s = fresh()
    b = s.add_item("Book", "Long", total=1000)
    s.set_progress(b.id, 999)
    assert b.percent == 99 and b.status == "Active"


def test_project_total_fixed_at_100():
    s = fresh()
    p = s.add_item("Project", "Site", total=555)
    assert p.total == 100
    s.set_progress(p.id, 100)
    assert p.status == "Completed"


def test_planned_start_plan_reopen():
    s = fresh()
    c = s.add_item("Course", "ML", total=20, status="Planned")
    assert c.status == "Planned" and not c.started
    assert s.items_by("Planned") == [c] and s.items_by("Active") == []
    s.start_item(c.id)
    assert c.status == "Active" and c.started
    s.plan_item(c.id)
    assert c.status == "Planned"
    s.set_progress(c.id, 3)                       # progress on planned item starts it
    assert c.status == "Active"
    s.complete_item(c.id)
    assert c.status == "Completed" and c.current == 20
    s.reopen_item(c.id)
    assert c.status == "Active" and c.completed == ""


def test_checklist_drives_progress():
    s = fresh()
    p = s.add_item("Project", "App")
    t1 = s.add_task(p.id, "Design")
    t2 = s.add_task(p.id, "Build")
    s.add_task(p.id, "   ")                        # blank ignored
    assert len(s.tasks_for(p.id)) == 2
    assert p.current == 0                         # checklist off: manual
    s.set_use_checklist(p.id, True)
    assert s.set_task_done(t1.id, True) is False
    assert p.current == 50 and t1.done_on
    assert s.set_task_done(t2.id, True) is True   # all steps done -> completed
    assert p.status == "Completed"
    s.add_task(p.id, "Polish")                    # new step -> back in progress
    assert p.status == "Active" and p.current == 67
    t3 = s.tasks_for(p.id)[-1]
    assert s.delete_task(t3.id) is True           # removing last open step completes it
    assert p.status == "Completed"
    s.set_task_done(t1.id, False)
    assert p.status == "Active" and p.current == 50
    s.rename_task(t1.id, "UI design")
    assert t1.text == "UI design"


def test_progress_mode_any_type_and_switching():
    s = fresh()
    # numbers mode: steps (kept from an earlier checklist) never move progress
    b = s.add_item("Book", "B", total=100, current=30)
    t = s.add_task(b.id, "chapter 1"); s.set_task_done(t.id, True)
    assert b.current == 30 and not s.checklist_drives(b)
    # created in checklist mode: typed progress is ignored, steps drive it
    c = s.add_item("Book", "C", total=200, current=50, use_checklist=True)
    assert c.use_checklist and c.current == 0
    t1, t2 = s.add_task(c.id, "Part 1"), s.add_task(c.id, "Part 2")
    s.set_task_done(t1.id, True); assert c.current == 100
    assert s.log[-1].unit == "checklist" and s.stats()["pages_today"] == 0   # not "pages read"
    # switch numbers -> checklist in Edit: progress follows the existing steps
    assert s.update_item(b.id, type_="Book", title="B", total=100, current=99, notes="",
                         use_checklist=True) is True and b.status == "Completed"
    # switch back to numbers: the typed value is used again
    s.update_item(b.id, type_="Book", title="B", total=100, current=40, notes="", use_checklist=False)
    assert not b.use_checklist and b.current == 40 and b.status == "Active"
    # switching to checklist with no steps yet starts at 0
    e = s.add_item("Screen", "E", total=12, current=6)
    s.update_item(e.id, type_="Screen", title="E", total=12, current=6, notes="", use_checklist=True)
    assert e.current == 0 and e.use_checklist
    # use_checklist=None (not given) keeps the mode
    s.update_item(c.id, type_="Book", title="C2", total=200, current=0, notes="")
    assert c.use_checklist and c.current == 100
    # "Mark as completed" on a checklist item ticks every step, so they agree
    s.complete_item(c.id)
    assert all(t.done for t in s.tasks_for(c.id)) and c.current == 200


def test_checklist_progress_resynced_on_load():
    s = fresh()
    p = s.add_item("Surah", "Al-Mulk", total=9, use_checklist=True)
    for i in range(3):
        s.add_task(p.id, f"step {i}")
    s.set_task_done(s.tasks_for(p.id)[0].id, True)
    assert p.current == 3
    p.current = 1; s.dirty = True; s.save()           # an old version left it out of step
    s2 = Store(s.path)
    assert s2.get(p.id).current == 3 and not s2.dirty
    assert storage._read_db(s.path)[0][0]["current"] == 3          # corrected value saved right away


def test_checklist_small_total_never_completes_early():
    s = fresh()
    p = s.add_item("Surah", "S", total=2, use_checklist=True)
    ts = [s.add_task(p.id, f"step {i}") for i in range(13)]
    for t in ts[:12]:
        assert s.set_task_done(t.id, True) is False
    assert p.status == "Active" and p.current == 1      # 12/13 would round up to 2 = done
    assert s.set_task_done(ts[12].id, True) is True and p.status == "Completed"


def test_edit_item_and_delete():
    s = fresh()
    b = s.add_item("Book", "Old", total=200, current=50)
    assert b.current == 50 and s.log == []         # initial progress isn't "today's reading"
    s.update_item(b.id, type_="Book", title="New", total=100, current=60, notes=" n ")
    assert (b.title, b.total, b.current, b.notes) == ("New", 100, 60, "n")
    assert s.update_item(b.id, type_="Book", title="New", total=60, current=60, notes="") is True
    assert b.status == "Completed"
    s.add_task(b.id, "x")
    s.delete_item(b.id)
    assert s.items == [] and s.tasks == []
    try:
        s.add_item("Book", "  ")
        raise AssertionError("blank title accepted")
    except ValueError:
        pass


def test_roundtrip_through_database():
    s = fresh()
    p = s.add_item("Project", "Proj", notes="hello")
    s.set_use_checklist(p.id, True)
    t = s.add_task(p.id, "Step one")
    s.set_task_done(t.id, True)
    s.add_item("Book", "Planned book", total=250, status="Planned")
    b = s.add_item("Book", "Read", total=100)
    s.set_progress(b.id, 100)

    s2 = Store(s.path)
    assert len(s2.items) == 3 and len(s2.tasks) == 1 and len(s2.log) == len(s.log)
    for a in s.items:
        c = s2.get(a.id)
        assert (a.type, a.title, a.status, a.current, a.total, a.use_checklist, a.notes,
                a.created, a.started, a.completed, a.updated) == \
               (c.type, c.title, c.status, c.current, c.total, c.use_checklist, c.notes,
                c.created, c.started, c.completed, c.updated)
    assert s2.tasks[0].done and s2.tasks[0].done_on
    assert (s2.items, s2.tasks, s2.log) == (s.items, s.tasks, s.log)       # order kept too
    assert [f for f in os.listdir(s2.backup_dir) if f.endswith(".db")]        # daily backup made
    assert db_summary(s.path)["items"] == 3


def test_save_failure_keeps_changes_and_retries():
    s = fresh()
    real = storage._connect

    def locked(*a, **k):
        raise sqlite3.OperationalError("database is locked")
    storage._connect = locked
    try:
        s.add_item("Book", "While locked", total=10)
        assert s.dirty and "database is locked" in s.save_error
    finally:
        storage._connect = real
    assert s.save() and not s.dirty and s.save_error == ""
    assert Store(s.path).items[0].title == "While locked"


def test_damaged_database_is_set_aside():
    d = tempfile.mkdtemp()
    path = os.path.join(d, "tracker.db")
    with open(path, "w") as f:
        f.write("not a database " * 100)
    s = Store(path)
    assert s.load_warning and s.items == []
    assert any("_damaged_" in f for f in os.listdir(d))
    assert Store(path).items == [] and not Store(path).load_warning     # the fresh one works


def old_excel(folder, extra_rows=True):
    """An Excel file like the ones the app wrote before the database (with some hand edits)."""
    os.makedirs(folder, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "Items"
    ws.append(["id", "type", "title", "status", "current", "total", "use_checklist",
               "notes", "created", "started", "completed", "updated", "seasons"])   # no 'pinned', old 'seasons'
    ws.append(["x1", "Book", "Old book", "Active", 5, 50, False, "note", "2026-12-01", "2026-12-02", None,
               "2026-12-10 08:00:00", None])
    ws.append(["x2", "Screen", "Old show", "Active", 30, 89, False, "", None, None, None, None, "25, 64"])
    ws.append(["x3", "Course", "Edited", "Active", 120.0, 100, "no", "", None, None, None, None, None])
    if extra_rows:
        ws.append([None] * 13)                           # blank row
    ws.append(["x4", "Project", "Steps", "Active", 0, 100, "yes", "", None, None, None, None, None])
    t = wb.create_sheet("Tasks")
    t.append(["id", "item_id", "text", "done", "created", "done_on"])
    t.append(["t1", "x4", "one", True, "2026-12-01", "2026-12-03"])
    t.append(["t2", "x4", "two", False, "2026-12-01", None])
    t.append(["t3", "gone", "orphan", False, None, None])
    lg = wb.create_sheet("Log")
    lg.append(["timestamp", "item_id", "title", "type", "from", "to", "change", "unit"])
    lg.append(["2026-12-10 08:00:00", "x1", "Old book", "Book", 0, 5, 5, "pages"])
    path = os.path.join(folder, "tracker.xlsx")
    wb.save(path)
    return path


def test_old_excel_file_is_imported_once_and_kept():
    d = os.path.join(tempfile.mkdtemp(), "data")
    xl = old_excel(d)
    s = Store(os.path.join(d, "tracker.db"))
    assert "moved from Excel" in s.load_note and not os.path.exists(xl)
    assert os.path.exists(os.path.join(d, "tracker_excel_before_database.xlsx"))   # never deleted
    b, sh, c, p = (s.get(i) for i in ("x1", "x2", "x3", "x4"))
    assert (b.title, b.current, b.total, b.notes, b.created, b.started, b.updated) == \
           ("Old book", 5, 50, "note", "2026-12-01", "2026-12-02", "2026-12-10 08:00:00")
    assert b.pinned is False and (sh.current, sh.total) == (30, 89)
    assert c.current == 100 and c.use_checklist is False          # float above total clamped; "no" -> False
    assert p.use_checklist and p.current == 50                     # 1 of 2 steps ticked
    assert [t.id for t in s.tasks] == ["t1", "t2"] and len(s.log) == 1 and s.log[0].unit == "pages"
    # next start: loads the database, doesn't import again
    s2 = Store(s.path)
    assert s2.load_note == "" and (s2.items, s2.tasks, s2.log) == (s.items, s.tasks, s.log)


def test_failed_import_leaves_excel_untouched():
    d = os.path.join(tempfile.mkdtemp(), "data")
    xl = old_excel(d)
    real = storage._read_db
    storage._read_db = lambda path: ([], [], [])          # the read-back check will not match
    try:
        try:
            Store(os.path.join(d, "tracker.db"))
            raise AssertionError("import should have failed")
        except RuntimeError as exc:
            assert "didn't match" in str(exc)
    finally:
        storage._read_db = real
    assert os.path.exists(xl) and not os.path.exists(os.path.join(d, "tracker.db"))


def test_mirror_is_kept_identical():
    m = tempfile.mkdtemp()
    s = fresh(m)
    mp = os.path.join(m, "tracker.db")
    assert filecmp.cmp(s.path, mp, shallow=False) and not s.mirror_pending and s.mirror_synced
    b = s.add_item("Book", "Mirrored", total=10)
    s.set_progress(b.id, 4)
    assert filecmp.cmp(s.path, mp, shallow=False)
    assert Store(mp).get(b.id).current == 4                        # the copy is a full, usable database
    assert not [f for f in os.listdir(m) if f.endswith(".tmp")]


def test_mirror_conflict_main_copy_wins():
    m = tempfile.mkdtemp()
    s = fresh(m)
    s.add_item("Book", "Main", total=10)
    other = Store(os.path.join(m, "tracker.db"))                   # someone changes the mirror copy
    other.add_item("Book", "Only in mirror", total=5)
    other.items[0].title = "Changed in mirror"
    other.save()
    s2 = Store(s.path, m)                                          # next start: mirror made the same as main
    assert filecmp.cmp(s2.path, os.path.join(m, "tracker.db"), shallow=False)
    assert [i.title for i in Store(os.path.join(m, "tracker.db")).items] == ["Main"]


def test_mirror_unavailable_then_retried():
    root = tempfile.mkdtemp()
    m = os.path.join(root, "Google Drive", "Tracker")               # not there yet (Drive not started)
    s = fresh(m)
    assert s.mirror_pending and "isn't available" in s.mirror_error
    s.add_item("Book", "Saved anyway", total=10)
    assert not s.dirty and Store(s.path).items[0].title == "Saved anyway"   # main copy unaffected
    os.makedirs(m)
    assert s.sync_mirror() and not s.mirror_pending and s.mirror_error == ""
    assert filecmp.cmp(s.path, os.path.join(m, "tracker.db"), shallow=False)
    # copy failing (e.g. file locked by the sync program) is retried, and never leaves a partial file
    real = storage.shutil.copyfile
    storage.shutil.copyfile = lambda *a, **k: (_ for _ in ()).throw(PermissionError(13, "Access is denied"))
    try:
        s.add_item("Book", "Second", total=10)
        assert s.mirror_pending and "denied" in s.mirror_error
    finally:
        storage.shutil.copyfile = real
    assert s.sync_mirror() and [i.title for i in Store(os.path.join(m, "tracker.db")).items] == \
        ["Saved anyway", "Second"]


def test_mirror_not_updated_while_unsaved():
    m = tempfile.mkdtemp()
    s = fresh(m)
    s.dirty = True
    assert s.sync_mirror() is False and s.mirror_pending


def test_set_and_remove_mirror():
    s = fresh()
    s.add_item("Book", "B", total=10)
    m = tempfile.mkdtemp()
    assert s.set_mirror(m) and os.path.exists(os.path.join(m, "tracker.db"))
    assert s.set_mirror("") and s.mirror_dir == "" and not s.mirror_pending
    s.add_item("Book", "Not mirrored", total=10)
    assert len(Store(os.path.join(m, "tracker.db")).items) == 1     # old copy kept, no longer updated


def test_new_pc_restores_from_mirror():
    m = tempfile.mkdtemp()
    s = fresh(m)
    s.add_item("Book", "From the other PC", total=10)
    d = tempfile.mkdtemp()
    s2 = Store(os.path.join(d, "data", "tracker.db"), m)            # no main copy yet on this PC
    assert [i.title for i in s2.items] == ["From the other PC"] and "restored" in s2.load_note


def test_restore_from_keeps_current_data_in_backups():
    s = fresh()
    s.add_item("Book", "Current", total=10)
    other = fresh()
    other.add_item("Book", "Other", total=10)
    s.restore_from(other.path)
    assert [i.title for i in s.items] == ["Other"] and [i.title for i in Store(s.path).items] == ["Other"]
    kept = [f for f in os.listdir(s.backup_dir) if f.startswith("tracker_before_restore_")]
    assert kept and [i.title for i in Store(os.path.join(s.backup_dir, kept[0])).items] == ["Current"]
    # restoring from a safety backup within the same second must restore that backup, not overwrite it
    s.restore_from(os.path.join(s.backup_dir, kept[0]))
    assert [i.title for i in s.items] == ["Current"]
    s.restore_from(os.path.join(s.backup_dir, kept[0]))
    assert [i.title for i in s.items] == ["Current"]
    assert len([f for f in os.listdir(s.backup_dir) if f.startswith("tracker_before_restore_")]) == 3
    bad = os.path.join(tempfile.mkdtemp(), "x.db")
    open(bad, "w").write("junk")
    try:
        s.restore_from(bad)
        raise AssertionError("accepted a non-database")
    except ValueError:
        pass
    assert [i.title for i in s.items] == ["Current"]


def test_screen_episodes_like_a_book():
    s = fresh()
    sh = s.add_item("Screen", "Dark", total=26, current=12)
    assert sh.total == 26 and sh.current == 12 and s.unit(sh) == "episodes" and sh.status == "Active"
    s.set_progress(sh.id, 15); assert sh.current == 15 and s.log[-1].unit == "episodes"
    s.set_progress(sh.id, 26); assert sh.status == "Completed"
    # more episodes come out: raising the total reopens it
    assert s.update_item(sh.id, type_="Screen", title="Dark", total=32, current=26, notes="") is False
    assert sh.status == "Active" and sh.total == 32 and sh.completed == ""
    s2 = Store(s.path)
    assert (s2.get(sh.id).total, s2.get(sh.id).current) == (32, 26)


def test_surah_type_and_checklist_mode():
    s = fresh()
    su = s.add_item("Surah", "Al-Mulk", total=30)
    assert s.unit(su) == "ayahs" and su.total == 30
    t1, t2, t3 = (s.add_task(su.id, f"Ayah {a}") for a in ("1-10", "11-20", "21-30"))
    s.set_use_checklist(su.id, True)
    assert s.checklist_drives(su) and su.current == 0
    s.set_task_done(t1.id, True); assert su.current == 10 and s.log[-1].unit == "checklist"
    s.set_task_done(t2.id, True); s.set_task_done(t3.id, True)
    assert su.current == 30 and su.status == "Completed"
    s.set_task_done(t3.id, False); assert su.status == "Active" and su.current == 20
    assert Store(s.path).get(su.id).use_checklist is True          # survives a reload
    bk = s.add_item("Book", "B", total=50); s.add_task(bk.id, "ch 1")
    s.set_use_checklist(bk.id, True); assert s.checklist_drives(bk)       # any type can use it now


def test_pinning_order_and_unpin_on_complete():
    s = fresh()
    a = s.add_item("Book", "A", total=10)
    b = s.add_item("Book", "B", total=10)
    c = s.add_item("Surah", "C", total=10)
    s.set_progress(b.id, 1)
    a.updated, c.updated, b.updated = ("2026-01-01 10:00:00", "2026-01-02 10:00:00",
                                       "2026-01-03 10:00:00")   # b most recently updated
    assert s.items_by("Active")[0] is b
    upd = a.updated
    s.set_pinned(a.id, True)
    s.set_pinned(c.id, True)
    assert a.updated == upd                       # pinning doesn't count as an update
    order = s.items_by("Active")
    assert {order[0].id, order[1].id} == {a.id, c.id} and order[2] is b
    assert s.items_by("Active", "Book")[0] is a
    s.set_progress(a.id, 10)
    assert a.status == "Completed" and not a.pinned
    s.set_pinned(c.id, False)
    assert Store(s.path).get(c.id).pinned is False
    s.set_pinned(b.id, True)
    assert Store(s.path).get(b.id).pinned is True


def test_builtin_types_seeded_and_editable():
    s = fresh()
    assert [t.key for t in s.types] == ["Project", "Book", "Course", "Surah", "Screen"]
    b = s.add_item("Book", "B", total=100, current=10)
    s.update_type("Book", "Reading", unit="pages", total_label="How many pages?", quick_steps="2, 4")
    s2 = Store(s.path)
    t = s2.type_of("Book")
    assert (t.name, t.text("total"), t.text("current"), t.steps()) == \
        ("Reading", "How many pages?", "Pages already read", [2, 4])     # empty labels keep their default
    assert s2.get(b.id).type == "Book" and s2.get(b.id).current == 10        # renaming never touches items


def test_custom_type_add_use_and_persist():
    s = fresh()
    t = s.add_type("Podcast", unit="episodes", add_label="Listened today", quick_steps="1, 3, x, 0, 3")
    assert t.key.startswith("t_") and t.color and t.steps() == [1, 3]
    assert t.text("total") == "Total episodes" and t.text("add") == "Listened today"
    p = s.add_item(t.key, "Huberman Lab", total=40, current=5)
    s.set_progress(p.id, 8)
    assert s.unit(p) == "episodes" and s.log[-1].unit == "episodes"
    w = s.add_type("Fitness goal", percent=True)
    g = s.add_item(w.key, "Run 10k", total=999, current=30)
    assert g.total == 100 and s.unit(g) == "%"                              # percent types are out of 100
    s2 = Store(s.path)
    assert [x.name for x in s2.types][-2:] == ["Podcast", "Fitness goal"]
    assert s2.get(p.id).current == 8 and s2.type_of(p.type).name == "Podcast"
    for bad, fields in (("", {}), ("podcast", {}), ("Empty unit", {"unit": ""})):
        try:
            s.add_type(bad, **fields)
            raise AssertionError(f"accepted {bad!r}")
        except ValueError:
            pass


def test_type_delete_only_when_unused_and_move():
    s = fresh()
    t = s.add_type("Article", unit="articles")
    a = s.add_item(t.key, "Read 20 articles", total=20)
    try:
        s.delete_type(t.key)
        raise AssertionError("deleted a type in use")
    except ValueError as exc:
        assert "1 item still use" in str(exc)
    s.update_item(a.id, type_="Book", title=a.title, total=20, current=0, notes="")
    s.delete_type(t.key)
    assert all(x.key != t.key for x in s.types) and s.get(a.id).type == "Book"
    s.move_type("Screen", -1)
    assert [x.key for x in s.types][3:5] == ["Screen", "Surah"]
    assert [x.key for x in Store(s.path).types][3:5] == ["Screen", "Surah"]


def test_type_switch_to_percent_rescales_items():
    s = fresh()
    t = s.add_type("Course hours", unit="hours")
    c = s.add_item(t.key, "C", total=40, current=10)
    s.update_type(t.key, "Course hours", percent=True)
    assert (c.current, c.total) == (25, 100) and s.unit(c) == "%"


def test_old_database_without_types_and_unknown_type_kept():
    s = fresh()
    s.add_item("Book", "Kept", total=10)
    con = sqlite3.connect(s.path)
    con.execute("DROP TABLE types")
    con.execute("UPDATE items SET type = 'Podcast'")      # a type the app doesn't know
    con.commit()
    con.close()
    s2 = Store(s.path)
    it = s2.items[0]
    assert it.type == "Podcast" and s2.type_of("Podcast").name == "Podcast"    # made a type for it, nothing lost
    assert [t.key for t in s2.types][:5] == ["Project", "Book", "Course", "Surah", "Screen"]
    assert "types" in tables(s2.path)


def test_type_colours_are_unique():
    s = fresh()
    colours = lambda st: [t.color for t in st.types]
    assert len(set(colours(s))) == len(s.types)
    try:
        s.add_type("Clash", unit="x", color="#3794ff")            # Project's colour (any case)
        raise AssertionError("accepted a taken colour")
    except ValueError as exc:
        assert "already used by “Project”" in str(exc)
    try:
        s.update_type("Book", "Book", unit="pages", color="#C586C0")   # Course's colour
        raise AssertionError("accepted a taken colour on edit")
    except ValueError:
        pass
    s.update_type("Book", "Book", unit="pages", color="#4EC9B0")       # keeping its own colour is fine
    for n in range(30):                                                # far past the 18-colour palette
        s.add_type(f"Type {n}", unit="things")
    assert len(set(c.upper() for c in colours(s))) == len(s.types) == 35
    assert len(set(colours(Store(s.path)))) == 35


def test_duplicate_colours_fixed_on_load():
    s = fresh()
    s.add_type("Podcast", unit="episodes")
    con = sqlite3.connect(s.path)
    con.execute("UPDATE types SET color = '#3794ff' WHERE key IN ('Book', 'Course')")   # clash with Project
    con.execute("UPDATE types SET color = 'not a colour' WHERE name = 'Podcast'")
    con.commit()
    con.close()
    s2 = Store(s.path)
    cs = [t.color for t in s2.types]
    assert s2.type_of("Project").color == "#3794FF"                     # the first one keeps its colour
    assert len(set(cs)) == len(cs) and all(c.startswith("#") and len(c) == 7 for c in cs)
    assert [r["color"] for r in storage._read_db(s.path)[3]] == cs       # the fix was saved


def test_checklist_steps_reorder_and_move_between_columns():
    s = fresh()
    p = s.add_item("Project", "P", use_checklist=True)
    other = s.add_item("Project", "Other", use_checklist=True)
    a, b, c, d = (s.add_task(p.id, x) for x in "ABCD")
    o1 = s.add_task(other.id, "other step")
    order = lambda done=False: [t.text for t in s.tasks_for(p.id) if t.done == done]
    s.move_task(d.id, False, 1)                     # last -> second
    assert order() == ["A", "D", "B", "C"]
    s.move_task(a.id, False, 99)                    # first -> end (index past the end)
    assert order() == ["D", "B", "C", "A"]
    s.move_task(c.id, False, 0)
    assert order() == ["C", "D", "B", "A"] and p.current == 0
    assert s.move_task(b.id, True, 0) is False      # drag to Completed = tick it
    assert b.done and b.done_on and p.current == 25 and order(True) == ["B"]
    s.move_task(c.id, True, 0)                      # completed column has its own order
    assert order(True) == ["C", "B"]
    s.move_task(b.id, False, 0)                     # back to Plan = untick it
    assert not b.done and b.done_on == "" and order() == ["B", "D", "A"]
    for t in (b, d):
        s.move_task(t.id, True, 5)
    assert s.move_task(a.id, True, 0) is True and p.status == "Completed"   # last step dragged across
    assert [t.text for t in s.tasks_for(other.id)] == ["other step"]         # other items untouched
    s2 = Store(s.path)
    assert [t.text for t in s2.tasks_for(p.id) if t.done] == ["A", "C", "B", "D"]   # order saved
    assert s.move_task("nope", True, 0) is False


class fake_today:
    """with fake_today("2026-12-01"): ... makes storage think it's that day."""
    def __init__(self, iso):
        self.iso = iso

    def set(self, iso):
        self.iso = iso

    def __enter__(self):
        self.real = storage.today
        storage.today = lambda: self.iso
        return self

    def __exit__(self, *exc):
        storage.today = self.real


def test_habit_days_tick_backfill_streak_and_complete():
    s = fresh()
    with fake_today("2026-12-01") as day:
        h = s.add_habit("  Read Quran after Fajr ", days=5)
        assert h.title == "Read Quran after Fajr" and h.status == "Active" and h.start == "2026-12-01"
        assert s.habit_day(h) == 1 and s.habit_done(h) == 0 and s.habit_missed(h) == []
        assert s.set_habit_day(h.id, "2026-12-01", True) is False
        assert s.habit_done(h) == 1 and s.habit_streak(h) == 1
        day.set("2026-12-04")                      # a new day: nothing ticked for today yet
        assert "2026-12-04" not in h.done_days and s.habit_day(h) == 4
        assert s.habit_missed(h) == ["2026-12-02", "2026-12-03"]
        assert s.habit_streak(h) == 0
        s.set_habit_day(h.id, "2026-12-03", True)  # a forgotten day, ticked later
        assert s.habit_streak(h) == 1 and s.habit_missed(h) == ["2026-12-02"]
        s.set_habit_day(h.id, "2026-12-04", True)
        assert s.habit_streak(h) == 2 and s.habit_done(h) == 3
        for bad in ("2026-11-30", "2026-12-05", "not a date"):   # before day 1, the future, junk
            try:
                s.set_habit_day(h.id, bad, True)
                raise AssertionError(bad)
            except ValueError:
                pass
        s.set_habit_day(h.id, "2026-12-04", False)               # untick
        assert s.habit_done(h) == 2
        s.set_habit_day(h.id, "2026-12-04", True)
        s.set_habit_day(h.id, "2026-12-04", True)                # ticking twice counts once
        assert s.habit_done(h) == 3
        assert s.set_habit_day(h.id, "2026-12-02", False) is False
        day.set("2026-12-05")
        s.set_habit_day(h.id, "2026-12-05", True)
        assert s.set_habit_day(h.id, "2026-12-02", True) is True    # 5 of 5 days: completed
        assert h.status == "Completed" and h.completed == "2026-12-05"
        assert s.set_habit_day(h.id, "2026-12-02", False) is False  # a completed habit isn't changed here
        assert s.habit_done(h) == 5
        r = Store(s.path)                                           # everything survives a restart
        h2 = r.habit(h.id)
        assert (h2.title, h2.days, h2.status, h2.start, h2.completed, h2.done_days) == \
            (h.title, 5, "Completed", "2026-12-01", "2026-12-05", h.done_days)


def test_habit_extend_plan_start_edit_delete():
    s = fresh()
    with fake_today("2026-12-01") as day:
        h = s.add_habit("Walk 10k steps", days=2)
        s.set_habit_day(h.id, "2026-12-01", True)
        day.set("2026-12-02")
        assert s.set_habit_day(h.id, "2026-12-02", True) is True
        assert s.extend_habit(h.id, 3) is False                     # not satisfied: 3 more days
        assert h.days == 5 and h.status == "Active" and h.completed == ""
        assert s.habit_done(h) == 2                                 # ticked days are kept
        for bad in (0, -2):
            try:
                s.extend_habit(h.id, bad)
                raise AssertionError(bad)
            except ValueError:
                pass
        # editing: rename, fewer days completes it, more days reopens it
        assert s.update_habit(h.id, title="Walk 8k steps", days=2) is True
        assert h.status == "Completed" and h.title == "Walk 8k steps"
        assert s.update_habit(h.id, title="Walk 8k steps", days=2, notes="evening") is False
        assert h.status == "Completed" and h.notes == "evening"     # same days: stays completed
        assert s.update_habit(h.id, title="Walk 8k steps", days=10) is False and h.status == "Active"
        try:
            s.update_habit(h.id, title="  ", days=10)
            raise AssertionError("empty title")
        except ValueError:
            pass
        try:
            s.update_habit(h.id, title="x", days=10, start="2026-12-09")
            raise AssertionError("future start")
        except ValueError:
            pass
        s.update_habit(h.id, title="Walk 8k steps", days=10, start="2026-11-28")   # started earlier
        assert h.start == "2026-11-28" and s.habit_day(h) == 5
        assert s.habit_missed(h) == ["2026-11-28", "2026-11-29", "2026-11-30"]
        # a habit for the future
        f = s.add_habit("Learn Arabic", days=40, planned=True)
        assert f.status == "Planned" and f.start == "" and s.habit_done(f) == 0 and s.habit_day(f) == 0
        assert s.set_habit_day(f.id, "2026-12-02", True) is False and f.done_days == set()  # not started
        assert s.habit_count("Planned") == 1 and s.habits_by("Active") == [h]
        day.set("2026-12-10")
        s.start_habit(f.id)
        assert f.status == "Active" and f.start == "2026-12-10" and s.habit_day(f) == 1
        s.set_habit_day(f.id, "2026-12-10", True)
        s.plan_habit(f.id)                                          # back to the future list
        assert f.status == "Planned" and s.habit_done(f) == 0
        day.set("2026-12-12")
        s.start_habit(f.id)                                         # an earlier tick doesn't count again
        assert s.habit_done(f) == 0 and s.habit_missed(f) == []
        s.complete_habit(f.id)                                      # marked completed by hand
        assert f.status == "Completed" and f.completed == "2026-12-12"
        assert s.extend_habit(f.id, 7) is False and f.status == "Active" and f.days == 47
        for bad_days in (0, storage.MAX_HABIT_DAYS + 1):
            try:
                s.add_habit("x", days=bad_days)
                raise AssertionError(bad_days)
            except ValueError:
                pass
        try:
            s.add_habit("   ")
            raise AssertionError("empty")
        except ValueError:
            pass
        s.delete_habit(f.id)
        assert s.habit(f.id) is None and [x.id for x in Store(s.path).habits] == [h.id]


def test_habits_in_old_databases_and_tolerant_load():
    s = fresh()
    s.add_item("Book", "Old book", total=100)
    con = sqlite3.connect(s.path)                       # a database from before habits existed
    con.execute("DROP TABLE habits")
    con.execute("DROP TABLE habit_days")
    con.commit()
    con.close()
    r = Store(s.path)
    assert r.habits == [] and [i.title for i in r.items] == ["Old book"]
    r.add_habit("Sleep by 11", days=21)
    assert {"habits", "habit_days"} <= tables(r.path)   # created on the next save
    con = sqlite3.connect(r.path)                       # hand-edited / broken rows
    con.execute("INSERT INTO habits VALUES ('x1', 5, '', 3, 'Active', '2026-12-01', '', '2026-12-01', '', '')")
    con.execute("INSERT INTO habits VALUES ('x2', 6, 'Odd', -4, 'weird', '', '', 'bad', '', '')")
    con.execute("INSERT INTO habit_days VALUES ('nobody', '2026-12-01')")
    con.execute("INSERT INTO habit_days VALUES ('x2', 'not a date')")
    con.commit()
    con.close()
    t = Store(r.path)
    assert [h.title for h in t.habits] == ["Sleep by 11", "Odd"]
    odd = t.habits[1]
    assert odd.days == 1 and odd.status == "Active" and odd.start and odd.done_days == set()
    assert storage.SCHEMA_VERSION == "3"
    # the mirror carries habits too
    m = tempfile.mkdtemp()
    t.set_mirror(m)
    assert filecmp.cmp(t.path, os.path.join(m, "tracker.db"), shallow=False)
    assert [h.title for h in Store(os.path.join(tempfile.mkdtemp(), "data", "tracker.db"), m).habits] == \
        ["Sleep by 11", "Odd"]


if __name__ == "__main__":
    fns = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for fn in fns:
        fn()
        print("ok  ", fn.__name__)
    print(f"\nAll {len(fns)} storage tests passed.")
