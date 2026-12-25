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
win.show_page("Active")
assert win.tiles["pages_year"][0].text() == "32" and \
    win.tiles["pages_year"][1].text() == f"Pages read in {store.stats()['year']}  ·  32 today  ·  read on 1 day"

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
assert M.progress_text(proj, store.type_of(proj.type), store.tasks_for(proj.id)) == "No steps yet"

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
for f in ("Book", "project", "Course", "All"):           # by name or key, any case
    win.set_filter(f)
    assert all(c.it.type == {"Book": "Book", "project": "Project", "Course": "Course"}.get(f, c.it.type) for c in cards())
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
assert (surah.title, surah.total, surah.current, store.unit(surah)) == ("Ya-Sin", 83, 20, "ayahs")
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
assert M.progress_text(show, store.type_of(show.type)) == "Episode 30 of 89"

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
for f, t in (("Surah", "Surah"), ("Screen", "Screen")):
    win.set_filter(f); assert cards() and all(c.it.type == t for c in cards())
win.set_filter("All"); win.toast.hide(); shot(win, "11_pinned_and_new_types")
store.complete_item(second.id); assert not second.pinned

# ================= Checklist: drag steps to reorder =================
from PySide6.QtCore import QMimeData, QPointF, QPoint
from PySide6.QtGui import QDropEvent, QDragMoveEvent, QMouseEvent
import PySide6.QtGui as QtGui
dragp = store.add_item("Project", "Drag test", use_checklist=True)
for x in ("First", "Second", "Third", "Fourth"):
    store.add_task(dragp.id, x)
cd = M.ChecklistDialog(win, store, dragp); cd.show(); app.processEvents()
plan_w = cd.plan_list.parentWidget(); done_w = cd.done_list.parentWidget()
texts = lambda w: [r.findChild(M.TaskText).text() for r in w.rows()]
assert texts(plan_w) == ["First", "Second", "Third", "Fourth"]
assert all(r.findChild(M.QLabel, "Grip") for r in plan_w.rows())             # every row has a grip

def drop_on(widget, task_id, y, move_first=True):
    md = QMimeData(); md.setData(M.TASK_MIME, task_id.encode())
    if move_first:
        mv = QDragMoveEvent(QPoint(20, y), Qt.MoveAction, md, Qt.LeftButton, Qt.NoModifier)
        widget.dragMoveEvent(mv); assert mv.isAccepted() and widget.marker.isVisible()
    ev = QDropEvent(QPointF(20, y), Qt.MoveAction, md, Qt.LeftButton, Qt.NoModifier)
    widget.dropEvent(ev); assert not widget.marker.isVisible()

# hold the last step with the mouse and move it: a real drag starts; drop it between First and Second
class FakeDrag:
    def __init__(self, src): self.src = src
    def setMimeData(self, md): self.md = md
    def setPixmap(self, pm): self.pm = pm
    def setHotSpot(self, p): pass
    def exec(self, *a):
        tid = bytes(self.md.data(M.TASK_MIME)).decode()
        first = plan_w.rows()[0].geometry()
        drop_on(plan_w, tid, first.bottom() + 2)
        return Qt.MoveAction
real_drag = QtGui.QDrag
QtGui.QDrag = FakeDrag
last = plan_w.rows()[-1]
press = QMouseEvent(QMouseEvent.MouseButtonPress, QPointF(40, 8), QPointF(40, 8), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
last.mousePressEvent(press)
move = QMouseEvent(QMouseEvent.MouseMove, QPointF(40, 40), QPointF(40, 40), Qt.NoButton, Qt.LeftButton, Qt.NoModifier)
last.mouseMoveEvent(move)
QtGui.QDrag = real_drag
app.processEvents()
assert texts(plan_w) == ["First", "Fourth", "Second", "Third"], texts(plan_w)
assert [t.text for t in store.tasks_for(dragp.id)] == ["First", "Fourth", "Second", "Third"]

step = lambda name: next(t.id for t in store.tasks_for(dragp.id) if t.text == name)
# drop at the very top / bottom
drop_on(plan_w, step("Third"), 1); cd.finish_drag()
assert texts(plan_w) == ["Third", "First", "Fourth", "Second"]
drop_on(plan_w, step("Third"), plan_w.height() - 2); cd.finish_drag()
assert texts(plan_w) == ["First", "Fourth", "Second", "Third"]
# drag into Completed ticks it, and back unticks it
drop_on(done_w, step("Fourth"), 5); cd.finish_drag()
assert texts(done_w) == ["Fourth"] and dragp.current == 25 and "1 / 4 steps" in cd.summary.text()
shot(cd, "17_checklist_drag")
drop_on(done_w, step("First"), 1); cd.finish_drag()                          # above Fourth
assert texts(done_w) == ["First", "Fourth"]
drop_on(plan_w, step("Fourth"), 1); cd.finish_drag()
assert texts(done_w) == ["First"] and texts(plan_w) == ["Fourth", "Second", "Third"]
# a drag that's dropped nowhere changes nothing
before = [t.text for t in store.tasks_for(dragp.id)]
cd.finish_drag(); assert [t.text for t in store.tasks_for(dragp.id)] == before
# things that aren't steps can't be dropped
md = QMimeData(); md.setText("hello")
ev = QDropEvent(QPointF(20, 5), Qt.MoveAction, md, Qt.LeftButton, Qt.NoModifier)
plan_w.dropEvent(ev); assert not ev.isAccepted()
cd.close()
assert [t.text for t in Store(store.path).tasks_for(dragp.id)] == [t.text for t in store.tasks_for(dragp.id)]
store.delete_item(dragp.id); win.refresh()

# ================= Custom track types =================
def make_type(td):
    assert isinstance(td, M.TypeDialog)
    taken = {b.property("key"): b for b in td.color_group.buttons()}
    assert not taken["#4EC9B0"].isEnabled() and taken["#4EC9B0"].toolTip() == "Used by Book"
    assert td.color_group.checkedButton().isEnabled()                          # starts on a free colour
    td.name.setText("Podcast"); td.unit.setText("episodes")
    assert td.edits["add_label"].placeholderText() == "Episodes done today"     # default shown as a hint
    td.edits["add_label"].setText("Listened today"); td.steps.setText("1, 3")
    [b for b in td.color_group.buttons() if b.property("key") == "#9CDCFE"][0].click()
    shot(td, "13_new_type"); td._accept()
def add_podcast(d):
    assert isinstance(d, M.ItemDialog)
    when_modal(make_type)
    [b for b in d.type_box.findChildren(M.QPushButton) if b.text() == "+ New type"][0].click()
    app.processEvents()
    assert d.store.type_of(d.type_()).name == "Podcast"                       # new type picked right away
    assert d.total_lbl.text() == "Total episodes" and d.current_lbl.text() == "Episodes already done"
    d.title.setText("Huberman Lab"); d.total.setValue(40); d.current.setValue(5)
    shot(d, "14_add_custom_item"); d._accept()
when_modal(add_podcast); win.add_btn.click(); app.processEvents()
pod = next(i for i in store.items if i.title == "Huberman Lab")
ptype = store.type_of(pod.type)
assert ptype.name == "Podcast" and ptype.color == "#9CDCFE" and pod.current == 5
card = card_of(pod.id)
assert card.findChild(M.TypeTag).text() == "PODCAST"
assert "5 / 40 episodes" in [l.text() for l in card.findChildren(M.QLabel) if "episodes" in l.text()][0]
assert "Podcast" in [b.text() for b in win.filter_group.buttons()]           # its filter appears
win.set_filter("Podcast"); assert [c.it.id for c in cards()] == [pod.id]; win.set_filter("All")
u = M.UpdateDialog(win, store, pod)
assert "Listened today" in [l.text() for l in u.findChildren(M.QLabel)]
assert [b.text() for b in u.findChildren(M.QPushButton) if b.text().startswith("+")] == ["+1", "+3"]
u.add.setValue(3); u._accept(); assert pod.current == 8 and store.log[-1].unit == "episodes"

# manage types: rename, wording, can't delete while used, delete when unused
def manage(td):
    assert isinstance(td, M.TypesDialog)
    rows = [r for r in td.findChildren(M.QFrame) if r.objectName() == "TaskRow"]
    assert len(rows) == len(store.types) == 6
    shot(td, "15_track_types")
    def rename(ed):
        own = ed.color_group.checkedButton()
        assert own.property("key") == "#9CDCFE" and own.isEnabled()           # its own colour stays selectable
        ed.name.setText("Podcasts"); ed._accept()
    when_modal(rename); td._edit(ptype)
    assert ptype.name == "Podcasts" and store.get(pod.id).type == ptype.key
    td._delete(ptype); assert "still use this type" in td.error.text() and ptype in store.types
    spare = store.add_type("Spare", unit="things"); td.rebuild()
    orig = QMessageBox.question
    QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
    td._delete(spare)
    QMessageBox.question = orig
    assert spare not in store.types
    td.accept()
d = M.SettingsDialog(win)
when_modal(manage)
[b for b in d.findChildren(M.QPushButton) if b.text() == "Manage track types…"][0].click()
app.processEvents(); d.close()
assert card_of(pod.id).findChild(M.TypeTag).text() == "PODCASTS"             # cards follow the rename
win.toast.hide(); shot(win, "16_custom_type_card")

# ================= Habits =================
import storage
from datetime import date, timedelta
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
REAL_TODAY = storage.today
T0 = date.fromisoformat(REAL_TODAY())
def ago(n): return (T0 - timedelta(days=n)).isoformat()
def set_today(iso): storage.today = (lambda: iso) if iso else REAL_TODAY
def hrows(): return list(win.habits_view.rows)
def hrow(title): return next(r for r in hrows() if r.h.title == title)

win.nav["H_Active"].click(); app.processEvents()
assert win.page == "H_Active" and win.stack.currentIndex() == 1
assert win.page_title.text() == "Habit I Want To Build" and "Build a habit" in win.page_sub.text()
assert win.add_btn.text() == "+  New habit" and not win.habits_view.findChildren(M.QLineEdit)   # no add box

# "+ New habit": name, pick the days in the dialog
def fill_habit(d):
    assert isinstance(d, M.HabitDialog) and d.title.text() == ""
    d.title.setText("Read Quran after Fajr")
    assert M.checked_text(d.when) == "Start today"
    [b for b in d.findChildren(M.QPushButton) if b.property("days") == 21][0].click()
    assert d.days.value() == 21
    d.notes.setText("after Fajr")
    shot(d, "18_add_habit"); d.ok.click()
when_modal(fill_habit)
win.add_btn.click(); app.processEvents()
quran = store.habits[0]
assert (quran.days, quran.status, quran.start, quran.notes) == (21, "Active", REAL_TODAY(), "after Fajr")
assert [r.h.title for r in hrows()] == ["Read Quran after Fajr"]
assert win.nav["H_Active"].text().endswith("1")

# validation: no name keeps the dialog open
d = M.HabitDialog(win); d.ok.click(); assert d.error.text() and d.result() == 0 and len(store.habits) == 1

# tick today with the round check: it moves to "Done today", struck through
hrow("Read Quran after Fajr").check.click(); app.processEvents()
assert REAL_TODAY() in quran.done_days and "1 of 1 done today" in win.page_sub.text()
assert win.habits_view.done_head is not None and "Done today" in win.habits_view.done_head.text()
assert hrow("Read Quran after Fajr").findChild(M.QLabel, "HabitTitleDone").font().strikeOut()
win.habits_view.done_head.click(); app.processEvents()          # collapse the group
assert hrows() == [] and "▸" in win.habits_view.done_head.text()
win.habits_view.done_head.click(); app.processEvents()
assert len(hrows()) == 1
hrow("Read Quran after Fajr").check.click(); app.processEvents()   # untick
assert REAL_TODAY() not in quran.done_days and win.habits_view.done_head is None

# a habit started 4 days ago with forgotten days: the missed link opens the days, tick one there
set_today(ago(4)); walk = store.add_habit("Walk 30 minutes", days=5); set_today(None)
store.set_habit_day(walk.id, ago(4), True); store.set_habit_day(walk.id, ago(3), True)
win.refresh()
r = hrow("Walk 30 minutes")
assert r.missed_btn is not None and "2 missed days" in r.missed_btn.text()
def tick_forgotten(d):
    assert isinstance(d, M.HabitDaysDialog) and len(d.cells) == 5
    assert d.cells[ago(2)].property("state") == "missed" and d.cells[ago(0)].property("state") == "today"
    d.cells[ago(2)].click()
    assert d.cells[ago(2)].property("state") == "done" and "3 of 5 days done" in d.summary.text()
    shot(d, "19_habit_days"); d.accept()
when_modal(tick_forgotten); r.missed_btn.click(); app.processEvents()
assert ago(2) in walk.done_days and "1 missed day" in hrow("Walk 30 minutes").missed_btn.text()
shot(win, "20_habits_today")

# clicking the row itself opens the days too; ticking the last days completes the habit
got = []
def finish_walk(d):
    d.cells[ago(1)].click(); d.cells[ago(0)].click()
    got.append(d.summary.text()); d.accept()
when_modal(finish_walk)
QTest.mouseClick(hrow("Walk 30 minutes"), Qt.LeftButton, pos=hrow("Walk 30 minutes").rect().center() - M.QPoint(150, 0))
app.processEvents()
assert walk.status == "Completed" and walk.completed == REAL_TODAY() and "completed" in got[0]
assert win.toast.isVisible() and "habit built" in win.toast.text()
assert [r.h.title for r in hrows()] == ["Read Quran after Fajr"]

# completed: not satisfied -> Extend
win.nav["H_Completed"].click(); app.processEvents()
assert win.page_title.text() == "Completed habits"
assert [r.h.title for r in hrows()] == ["Walk 30 minutes"]
d = M.HabitDaysDialog(win, walk)                                   # read-only once completed
assert not any(c.isEnabled() for c in d.cells.values()) and "Extend" in d.hint.text(); d.close()
shot(win, "21_habits_completed")
def extend(d):
    assert isinstance(d, M.ExtendDialog)
    [b for b in d.findChildren(M.QPushButton) if b.property("days") == 7][0].click()
    assert "12 days" in d.total.text()
    shot(d, "22_extend"); d._save()
when_modal(extend)
[b for b in hrow("Walk 30 minutes").findChildren(M.QPushButton) if b.text() == "Extend…"][0].click()
app.processEvents()
assert walk.status == "Active" and walk.days == 12 and walk.completed == "" and len(walk.done_days) == 5
d = M.HabitDaysDialog(win, walk)                                   # the extra days are coming up
tomorrow = d.cells[(T0 + timedelta(days=1)).isoformat()]
assert len(d.cells) == 12 and tomorrow.property("state") == "future" and not tomorrow.isEnabled(); d.close()
assert hrows() == []

# future habits: "+ Plan habit" defaults to later; Start moves it to today's list
win.nav["H_Planned"].click(); app.processEvents()
assert win.add_btn.text() == "+  Plan habit"
def plan(d):
    assert M.checked_text(d.when) == "Plan for later"
    d.title.setText("Learn 5 Arabic words"); d.days.setValue(40); d.ok.click()
when_modal(plan); win.add_btn.click(); app.processEvents()
arabic = next(h for h in store.habits if h.title == "Learn 5 Arabic words")
assert arabic.status == "Planned" and not hrow("Learn 5 Arabic words").check.isEnabled()
shot(win, "23_habits_future")
[b for b in hrow("Learn 5 Arabic words").findChildren(M.QPushButton) if b.text() == "Start"][0].click()
app.processEvents()
assert arabic.status == "Active" and arabic.start == REAL_TODAY() and hrows() == []

# menus build; edit moves day 1; delete asks first
win.nav["H_Active"].click(); app.processEvents()
QTimer.singleShot(50, close_menu)
[b for b in hrow("Learn 5 Arabic words").findChildren(M.QPushButton) if b.text() == "⋯"][0].click()
def edit_start(d):
    assert isinstance(d, M.HabitDialog) and d.start is not None
    d.start.setDate(M.QDate.fromString(ago(2), "yyyy-MM-dd")); d.ok.click()
when_modal(edit_start); win.edit_habit(arabic.id); app.processEvents()
assert arabic.start == ago(2) and store.habit_day(arabic) == 3 and len(store.habit_missed(arabic)) == 2
win.plan_habit(arabic.id); assert arabic.status == "Planned"
orig = QMessageBox.question
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Cancel)
win.delete_habit(arabic.id); assert store.habit(arabic.id)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
win.delete_habit(arabic.id); assert store.habit(arabic.id) is None
QMessageBox.question = orig

# a new day: today's ticks start empty again (yesterday's tick is kept)
hrow("Read Quran after Fajr").check.click(); app.processEvents()
assert win.habits_view.done_head is not None
set_today((T0 + timedelta(days=1)).isoformat()); win._check_new_day(); app.processEvents()
assert win.habits_view.done_head is None and store.habit_done(quran) == 1
assert "0 of 2 done today" in win.page_sub.text(), win.page_sub.text()
assert hrow("Read Quran after Fajr").missed_btn is None          # yesterday was ticked
set_today(None); win._check_new_day(); app.processEvents()

# Ctrl+N on a habit page adds a habit, not an item; library pages are unchanged
n_items = len(store.items)
def cancel(d):
    assert isinstance(d, M.HabitDialog); d.reject()
when_modal(cancel); win.add_item(); app.processEvents()
assert len(store.items) == n_items
win.nav["Active"].click(); app.processEvents()
assert win.stack.currentIndex() == 0 and win.page_title.text() == "In progress" and cards()
sh = Store(store.path)
assert [(h.title, h.status, h.days, h.start, h.done_days) for h in sh.habits] == \
       [(h.title, h.status, h.days, h.start, h.done_days) for h in store.habits]

# reload from the database matches
s2 = Store(store.path)
assert [(i.title, i.status, i.current, i.total, i.pinned) for i in s2.items] == \
       [(i.title, i.status, i.current, i.total, i.pinned) for i in store.items]
assert s2.types == store.types
assert [(i.title, i.status, i.current) for i in s2.items] == [(i.title, i.status, i.current) for i in store.items]
print("UI checks passed. items:", [(i.type, i.title, i.status, i.current, i.total) for i in store.items])
print("screenshots:", OUT)
