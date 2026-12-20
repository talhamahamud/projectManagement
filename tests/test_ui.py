"""Drives the real UI off-screen and asserts behaviour. Run: python tests/test_ui.py
Screenshots of every screen are saved to a temp folder (printed at the end) for visual review.
Uses a temporary database - never touches data/tracker.db or your real settings."""
import os, sys, tempfile
APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, APP)
OUT = tempfile.mkdtemp(prefix="tracker_shots_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", "C:/Windows/Fonts")

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox
import main as M
from storage import Store

app = QApplication(sys.argv)
M.apply_theme(app)
tmp = tempfile.mkdtemp()
store = Store(os.path.join(tmp, "data", "tracker.db"))
SETTINGS = {}                                     # never write the real registry from this test
M.set_setting = lambda name, value: SETTINGS.__setitem__(name, value) or True
win = M.MainWindow(store); win.resize(1100, 740); win.show(); app.processEvents()

def shot(w, name):
    app.processEvents(); w.grab().save(os.path.join(OUT, name + ".png"))

def cards():
    return [win.list.itemAt(i).widget() for i in range(win.list.count() - 1)
            if isinstance(win.list.itemAt(i).widget(), M.ItemCard)]

def when_modal(fn):
    """run fn(dialog) once the next modal dialog opens"""
    def tick():
        d = app.activeModalWidget()
        if d is None:
            QTimer.singleShot(20, tick); return
        fn(d)
    QTimer.singleShot(20, tick)

shot(win, "01_empty")

# --- add via the real "+ New" button flow
def fill_book(d):
    assert isinstance(d, M.ItemDialog)
    for b in d.type_group.buttons():
        if b.text() == "Book": b.click()
    d.title.setText("Atomic Habits"); d.total.setValue(320); d.current.setValue(48)
    d.notes.setPlainText("Read 20 pages before bed")
    shot(d, "02_add_dialog"); d._accept()
when_modal(fill_book); win.add_btn.click(); app.processEvents()
assert len(cards()) == 1 and store.items[0].current == 48

# validation: blank title keeps dialog open
d = M.ItemDialog(win, store); d._accept(); assert d.error.text() and d.result() == 0
d.title.setText("Bad"); [b.click() for b in d.type_group.buttons() if b.text() == "Course"]
d.total.setValue(10); d.current.setValue(11); d._accept(); assert "can't be more" in d.error.text()

for t, title, total, cur, when in [("Project", "Portfolio website", 100, 35, "Start now"),
                                    ("Course", "Machine Learning Specialization", 24, 9, "Start now"),
                                    ("Book", "Deep Work", 296, 0, "Plan for later"),
                                    ("Project", "Home lab server", 100, 0, "Plan for later"),
                                    ("Book", "The Pragmatic Programmer", 352, 352, "Start now")]:
    d = M.ItemDialog(win, store)
    [b.click() for b in d.type_group.buttons() if b.text() == t]
    assert d.total.isVisible() == (t != "Project") or not d.isVisible()
    d.title.setText(title); d.total.setValue(total); d.current.setValue(cur)
    [b.click() for b in d.when_group.buttons() if b.text() == when]
    d._accept()
win.refresh()
assert store.count("Active") == 3 and store.count("Planned") == 2 and store.count("Completed") == 1

# --- update via card "Update" button (real flow)
book = next(i for i in store.items if i.title == "Atomic Habits")
def do_update(d):
    assert isinstance(d, M.UpdateDialog)
    d.add.setValue(25)
    assert d.set.value() == 73, d.set.value()
    d.set.setValue(80); assert d.add.value() == 32
    d.set.setValue(30); assert d.add.value() == 0     # correction below current
    d.add.setValue(32)
    shot(d, "03_update_dialog"); d._accept()
when_modal(do_update); win.update_progress(book.id)
assert book.current == 80 and store.stats()["pages_today"] == 32

# finishing via update completes + moves
course = next(i for i in store.items if i.type == "Course")
d = M.UpdateDialog(win, store, course); d.set.setValue(course.total); d._accept()
assert d.completed_now and course.status == "Completed"; store.reopen_item(course.id)
store.set_progress(course.id, 9)

# --- numbers mode: the progress bar opens the numbers update dialog
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt
proj = next(i for i in store.items if i.title == "Portfolio website")
win.refresh()
def card_of(item_id):
    return next(c for c in cards() if c.it.id == item_id)
def is_update(d):
    assert isinstance(d, M.UpdateDialog); d.reject()
when_modal(is_update); QTest.mouseClick(card_of(proj.id).findChild(M.ProgressBar), Qt.LeftButton)
app.processEvents()

# --- switch the project to checklist mode in Edit
def to_checklist(d):
    assert isinstance(d, M.ItemDialog) and M.checked_text(d.mode_group) == "Numbers"
    assert d.basic.isVisibleTo(d)
    [b.click() for b in d.mode_group.buttons() if b.text() == "Checklist"]
    assert not d.basic.isVisibleTo(d) and "ticked" in d.mode_hint.text()
    shot(d, "04a_edit_checklist_mode"); d._accept()
when_modal(to_checklist); win.edit_item(proj.id)
assert proj.use_checklist and proj.current == 0          # no steps yet -> 0, not the old 35
assert M.progress_text(proj, store.tasks_for(proj.id)) == "No steps yet"

# --- checklist via clicking the progress bar (real flow)
card = card_of(proj.id)
bar = card.findChild(M.ProgressBar)
def do_checklist(d):
    assert isinstance(d, M.ChecklistDialog)
    for s in ["Wireframes & layout", "Build landing page", "Projects section with case studies",
              "Contact form", "Deploy to hosting"]:
        d.add_input.setText(s); d._add()
    d.add_input.setText("   "); d._add()
    ts = store.tasks_for(proj.id); assert len(ts) == 5
    d._toggle(ts[0].id, True); d._toggle(ts[1].id, True)
    assert d.plan_head.text().endswith("3") and d.done_head.text().endswith("2")
    assert proj.current == 40 and d.summary.text().startswith("2 / 5 steps")
    assert not d.findChildren(M.QCheckBox)                # no more "calculate from checklist" box
    shot(d, "04_checklist")
    d.accept()
when_modal(do_checklist)
QTest.mouseClick(bar, Qt.LeftButton)
app.processEvents()
assert proj.use_checklist and proj.current == 40

# the Update button opens the checklist too
def is_checklist(d):
    assert isinstance(d, M.ChecklistDialog); d.accept()
when_modal(is_checklist)
[b for b in card_of(proj.id).findChildren(M.QPushButton) if b.text() == "Update"][0].click()
app.processEvents()
assert "2 / 5 steps" in [l.text() for l in card_of(proj.id).findChildren(M.QLabel) if "steps" in l.text()][0]

# --- a new item created in checklist mode opens its checklist straight away
def new_checklist_course(d):
    [b.click() for b in d.type_group.buttons() if b.text() == "Course"]
    [b.click() for b in d.mode_group.buttons() if b.text() == "Checklist"]
    d.title.setText("Rust course"); d.current.setValue(5)
    when_modal(add_steps); d._accept()
def add_steps(d):
    assert isinstance(d, M.ChecklistDialog)
    for s in ("Ownership", "Traits", "Async"):
        d.add_input.setText(s); d._add()
    d._toggle(store.tasks_for(d.item_id)[0].id, True); d.accept()
when_modal(new_checklist_course); win.add_btn.click(); app.processEvents()
rust = next(i for i in store.items if i.title == "Rust course")
assert rust.use_checklist and len(store.tasks_for(rust.id)) == 3 and rust.percent == 33

# --- and back to numbers: typed value again, steps hidden from the card
def to_numbers(d):
    [b.click() for b in d.mode_group.buttons() if b.text() == "Numbers"]
    assert d.basic.isVisibleTo(d); d.total.setValue(20); d.current.setValue(4); d._accept()
when_modal(to_numbers); win.edit_item(rust.id)
assert not rust.use_checklist and rust.current == 4 and rust.total == 20
assert not [l for l in card_of(rust.id).findChildren(M.QLabel) if "steps" in l.text()]
store.delete_item(rust.id); win.refresh()
# percent shown from steps exactly, even when the total is smaller than the step count
odd = store.add_item("Surah", "Odd", total=9, use_checklist=True)
for i in range(13):
    store.add_task(odd.id, f"s{i}")
for t in store.tasks_for(odd.id)[:2]:
    store.set_task_done(t.id, True)
win.refresh()
assert "15%" in [l.text() for l in card_of(odd.id).findChildren(M.QLabel)]
store.delete_item(odd.id); win.refresh()

# completing all steps in checklist completes project + signal
d = M.ChecklistDialog(win, store, proj); got = []
d.completed.connect(got.append)
for t in store.tasks_for(proj.id):
    if not t.done: d._toggle(t.id, True)
assert got == ["Portfolio website"] and proj.status == "Completed"
d._toggle(store.tasks_for(proj.id)[-1].id, False); assert proj.status == "Active" and proj.current == 80
d._delete(store.tasks_for(proj.id)[-1].id); assert got == ["Portfolio website"] * 2
d._toggle(store.tasks_for(proj.id)[0].id, False); assert proj.status == "Active"
d.close()

# --- menu actions
hl = next(i for i in store.items if i.title == "Home lab server")
win.start(hl.id); assert hl.status == "Active"
win.plan(hl.id); assert hl.status == "Planned"
win.complete(hl.id); assert hl.status == "Completed" and win.toast.isVisible()
win.reopen(hl.id); assert hl.status == "Active"
win.plan(hl.id)
orig = QMessageBox.question
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Cancel)
win.delete(hl.id); assert store.get(hl.id)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
tmpi = store.add_item("Book", "temp", 10); win.delete(tmpi.id); assert not store.get(tmpi.id)
QMessageBox.question = orig

# edit flow
def do_edit(d):
    d.title.setText("Atomic Habits (2nd read)"); d._accept()
when_modal(do_edit); win.edit_item(book.id); assert book.title.startswith("Atomic Habits (2nd")

# context menu builds without error
def close_menu():
    m = app.activePopupWidget()
    if m: m.close()
    else: QTimer.singleShot(20, close_menu)
for c in cards():
    QTimer.singleShot(20, close_menu); c._menu(c)

# filters & pages
win.toast.hide()
win.show_page("Active"); shot(win, "05_in_progress")
for f in ("Books", "Projects", "Courses", "All"):
    win.set_filter(f)
    assert all(c.it.type == {"Books": "Book", "Projects": "Project", "Courses": "Course"}.get(f, c.it.type) for c in cards())
win.show_page("Planned"); shot(win, "06_planned")
win.show_page("Completed"); shot(win, "07_completed")
win.show_page("Active")

# save failure status, then automatic retry
import sqlite3, storage, filecmp
real = storage._connect
storage._connect = lambda *a, **k: (_ for _ in ()).throw(sqlite3.OperationalError("disk I/O error"))
store.set_progress(book.id, 90); win.refresh()
assert "disk I/O error" in win.status.text() and store.dirty
storage._connect = real
win._retry_save(); assert not store.dirty and win.status.text() == "All changes saved"

# ================= Settings: no Excel, gear button, startup option, backup folder =================
assert not [b for b in win.findChildren(M.QPushButton) if "Excel" in b.text()]
assert not [c for c in win.findChildren(M.QCheckBox) if c.window() is win]   # startup option moved
assert win.settings_btn.text() == "Settings" and not win.settings_btn.icon().isNull()
drive = tempfile.mkdtemp(prefix="gdrive_")
orig_pick = M.QFileDialog.getExistingDirectory
def settings_flow(d):
    assert isinstance(d, M.SettingsDialog)
    assert d.autostart.text() == "Open when Windows starts" and d.mirror_path.text() == "Not set up"
    assert not d.open_btn.isVisibleTo(d)
    shot(d, "12a_settings_empty")
    # click the real button: it must open the folder picker and use the folder picked there
    asked = []
    M.QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: asked.append(a) or drive)
    d.choose_btn.click()
    M.QFileDialog.getExistingDirectory = orig_pick
    assert asked, "Choose folder didn't open the folder picker"
    assert store.mirror_dir == drive and SETTINGS[M.BACKUP_SETTING] == drive
    assert "Up to date" in d.mirror_state.text() and d.open_btn.isVisibleTo(d)
    assert filecmp.cmp(store.path, os.path.join(drive, "tracker.db"), shallow=False)
    shot(d, "12_settings"); d.accept()
when_modal(settings_flow); win.settings_btn.click(); app.processEvents()
assert "Backup copy up to date" in win.status.text()
store.set_progress(book.id, 95)                                   # every change reaches the copy
assert Store(os.path.join(drive, "tracker.db")).get(book.id).current == 95

# the backup folder disappears (e.g. Drive not running): warning, then automatic catch-up
gone = drive + "_moved"
os.rename(drive, gone)
store.set_progress(book.id, 96); win.refresh()
assert "Backup copy not updated" in win.status.text() and store.mirror_pending
os.rename(gone, drive)
win._retry_save()
assert "Backup copy up to date" in win.status.text()
assert Store(os.path.join(drive, "tracker.db")).get(book.id).current == 96

# a folder that already holds a different tracker database: main copy wins when asked
other_dir = tempfile.mkdtemp(prefix="gdrive_other_")
o = Store(os.path.join(other_dir, "tracker.db")); o.add_item("Book", "From elsewhere", total=5)
d = M.SettingsDialog(win)
def answer(choice):
    def fn(box):
        assert isinstance(box, QMessageBox) and "already has a tracker database" in box.text()
        shot(box, "12b_conflict")
        [b for b in box.buttons() if b.text() == choice][0].click()
    return fn
when_modal(answer("Cancel")); d.choose_folder(other_dir)
assert store.mirror_dir == drive                                    # cancelled: nothing changed
when_modal(answer("Replace it with this PC's data")); d.choose_folder(other_dir)
assert store.mirror_dir == other_dir and filecmp.cmp(store.path, os.path.join(other_dir, "tracker.db"), shallow=False)
# "stop using" keeps the old copy but stops updating it
orig_q = QMessageBox.question
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
d.remove_folder()
QMessageBox.question = orig_q
assert store.mirror_dir == "" and SETTINGS[M.BACKUP_SETTING] == "" and d.mirror_path.text() == "Not set up"
assert win.status.text() == "All changes saved"
# "use that copy here instead" (e.g. a new PC): this PC's data is backed up first, then replaced
mine_before = [(i.id, i.current) for i in store.items]
orig_w = QMessageBox.warning
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Yes)
o2_dir = tempfile.mkdtemp(prefix="gdrive_restore_")
o2 = Store(os.path.join(o2_dir, "tracker.db")); o2.add_item("Book", "Other PC book", total=7)
when_modal(answer("Use that copy here instead")); d.choose_folder(o2_dir)
QMessageBox.warning = orig_w
assert [i.title for i in store.items] == ["Other PC book"] and store.mirror_dir == o2_dir
kept = [f for f in os.listdir(store.backup_dir) if f.startswith("tracker_before_restore_")]
assert [(i.id, i.current) for i in Store(os.path.join(store.backup_dir, kept[0])).items] == mine_before
store.restore_from(os.path.join(store.backup_dir, kept[0]))      # put the test data back
assert [(i.id, i.current) for i in store.items] == mine_before
# cancelling the folder picker changes nothing
M.QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: "")
d.choose_btn.click()
M.QFileDialog.getExistingDirectory = orig_pick
assert store.mirror_dir == o2_dir
d.choose_folder(drive); d.close(); win.refresh()

# ================= Surah =================
def pick(group, text):
    [b.click() for b in group.buttons() if b.text() == text]

d = M.ItemDialog(win, store)
pick(d.type_group, "Surah")
assert d.title.completer() is d.surah_completer and d.total.isVisibleTo(d)
d.title.setText("mulk"); d._title_done()                 # typed name, then tab out
assert d.title.text() == "Al-Mulk" and d.total.value() == 30
d.title.setText(""); d._pick_surah(M.surahs.CHOICES[35])  # picked "36. Ya-Sin (83 ayahs)" from the list
app.processEvents()
assert d.title.text() == "Ya-Sin" and d.total.value() == 83
d.current.setValue(20); shot(d, "08_add_surah"); d._accept()
surah = next(i for i in store.items if i.type == "Surah")
assert (surah.title, surah.total, surah.current, surah.unit) == ("Ya-Sin", 83, 20, "ayahs")
pick(d.type_group, "Book"); assert d.title.completer() is None   # no surah list for other types
u = M.UpdateDialog(win, store, surah)
assert u.add.maximum() == 63
u.add.setValue(10); assert u.set.value() == 30; u._accept()
assert surah.current == 30 and store.log[-1].unit == "ayahs"

# ================= Screen =================
d = M.ItemDialog(win, store)
pick(d.type_group, "Screen")
assert d.total.isVisibleTo(d) and d.current.isVisibleTo(d)
assert d.total_lbl.text() == "Total episodes" and d.current_lbl.text() == "Watched up to (episode)"
assert not hasattr(d, "seasons") and not [w for w in d.findChildren(M.QLineEdit)
                                          if w is not d.title and not isinstance(w.parent(), M.QSpinBox)]  # no seasons field
d.title.setText("Attack on Titan"); d.total.setValue(89); d.current.setValue(90)
d._accept(); assert "more than the total" in d.error.text()
d.current.setValue(30)
shot(d, "09_add_screen"); d._accept()
show = next(i for i in store.items if i.type == "Screen")
assert show.total == 89 and show.current == 30
assert M.progress_text(show) == "Episode 30 of 89"

def do_screen_update(d):
    assert d.add.suffix() == "" and d.set.suffix() == " / 89"
    assert not [b for b in d.findChildren(M.QPushButton) if "season" in b.text().lower()]
    [b for b in d.findChildren(M.QPushButton) if b.text() == "+1 episode"][0].click()
    assert d.set.value() == 31 and "Episode 31 of 89" in d.preview.text()
    d.add.setValue(9); assert d.set.value() == 39
    shot(d, "10_update_screen"); d._accept()
when_modal(do_screen_update); win.update_progress(show.id)
assert show.current == 39 and store.log[-1].unit == "episodes"

d = M.UpdateDialog(win, store, show)
[b for b in d.findChildren(M.QPushButton) if b.text() == "Finished"][0].click()
assert d.set.value() == 89 and "will be marked complete" in d.preview.text()
d._accept(); assert show.status == "Completed"

def more_episodes(d):       # new episodes came out: raising the total reopens the show
    assert d.total.value() == 89
    d.total.setValue(101); d._accept()
when_modal(more_episodes); win.edit_item(show.id)
assert show.status == "Active" and show.total == 101 and show.current == 89

# ================= Pinning =================
win.show_page("Active"); win.set_filter("All")
last = cards()[-1].it
assert not last.pinned
cards()[-1].pin_btn.click(); app.processEvents()
assert last.pinned and cards()[0].it is last and cards()[0].property("pinned") is True
# cards must get their full height right after a refresh (they used to be squashed briefly)
assert all(c.height() >= c.minimumSizeHint().height() for c in cards())
assert win.toast.text() == "Pinned to top"
second = cards()[-1].it
cards()[-1].pin_btn.click(); app.processEvents()
assert {cards()[0].it.id, cards()[1].it.id} == {last.id, second.id}
store.set_progress(cards()[2].it.id, cards()[2].it.current)  # no-op update keeps pins on top
win.refresh(); assert {cards()[0].it.id, cards()[1].it.id} == {last.id, second.id}
cards()[0].pin_btn.click(); app.processEvents()
assert sum(c.it.pinned for c in cards()) == 1
for f, t in (("Surahs", "Surah"), ("Screen", "Screen")):
    win.set_filter(f); assert cards() and all(c.it.type == t for c in cards())
win.set_filter("All"); win.toast.hide(); shot(win, "11_pinned_and_new_types")
store.complete_item(second.id); assert not second.pinned

# reload from the database matches
s2 = Store(store.path)
assert [(i.title, i.status, i.current, i.total, i.pinned) for i in s2.items] == \
       [(i.title, i.status, i.current, i.total, i.pinned) for i in store.items]
assert [(i.title, i.status, i.current) for i in s2.items] == [(i.title, i.status, i.current) for i in store.items]
print("UI checks passed. items:", [(i.type, i.title, i.status, i.current, i.total) for i in store.items])
print("screenshots:", OUT)
