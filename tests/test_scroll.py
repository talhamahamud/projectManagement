"""The list must keep its scroll position after Update / New / Edit / pin / menu actions.

Needs a REAL window (the off-screen platform doesn't move keyboard focus like Windows does, so the bug
doesn't show there). The window is placed off-screen at x=-5000 and closes itself; a 30 s safety timer
quits even if something hangs. Uses a temporary data file only.
"""
import os
import sys
import tempfile

os.environ.pop("QT_QPA_PLATFORM", None)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

app = QApplication(sys.argv)
import main as M  # noqa: E402
from storage import Store  # noqa: E402

M.apply_theme(app)
QTimer.singleShot(30000, lambda: (print("TIMEOUT"), os._exit(1)))

st = Store(os.path.join(tempfile.mkdtemp(), "tracker.db"))
for i in range(12):
    st.add_item("Book", f"Book {i}", 300, 10)
chk = st.add_item("Project", "Checklist project", use_checklist=True)
st.add_task(chk.id, "step")
for i in range(16):
    st.add_habit(f"Habit {i}", days=30)
win = M.MainWindow(st)
win.resize(1100, 740)
win.move(-5000, 100)
win.show()
win.activateWindow()
app.processEvents()
sb = win.scroll.verticalScrollBar()


def pump():
    for _ in range(6):
        app.processEvents()
        QTest.qWait(15)


def when_modal(fn):
    def tick():
        d = app.activeModalWidget()
        if d is None:
            QTimer.singleShot(20, tick)
            return
        fn(d)
    QTimer.singleShot(20, tick)


def card(title):
    return next(c for c in win.findChildren(M.ItemCard) if c.isVisible() and c.it.title == title)


def check(name, action, dialog_fn=None, sb=sb):
    sb.setValue(sb.maximum() // 2)
    pump()
    before = sb.value()
    if dialog_fn:
        when_modal(dialog_fn)
    action()
    pump()
    assert abs(sb.value() - before) <= 2, f"{name}: scrolled from {before} to {sb.value()}"
    print(f"ok   {name}: stayed at {sb.value()} (max {sb.maximum()})")


def update_btn(title):
    b = [b for b in card(title).findChildren(M.QPushButton) if b.text() == "Update"][0]
    b.setFocus()
    QTest.mouseClick(b, Qt.LeftButton)


def save_update(d):
    d.add.setValue(5)
    d._accept()


check("Update button (numbers)", lambda: update_btn("Book 6"), save_update)
check("Update button (checklist)", lambda: update_btn("Checklist project"), lambda d: d.accept())
check("progress bar click", lambda: QTest.mouseClick(card("Book 7").findChild(M.ProgressBar), Qt.LeftButton),
      save_update)


def add_new(d):
    d.title.setText("A new book")
    d._accept()


check("+ New", lambda: QTest.mouseClick(win.add_btn, Qt.LeftButton), add_new)
check("Edit", lambda: win.edit_item(card("Book 5").it.id), lambda d: d._accept())
check("pin button", lambda: QTest.mouseClick(card("Book 8").pin_btn, Qt.LeftButton))
check("unpin button", lambda: QTest.mouseClick(card("Book 8").pin_btn, Qt.LeftButton))
check("menu: move to Planned", lambda: win.plan(card("Book 4").it.id))

# habits: ticking / unticking today or opening the days keeps the list where it was
win.show_page("H_Active")
pump()
hsb = win.habits_view.scroll.verticalScrollBar()
assert hsb.maximum() > 0, "the habit list should be long enough to scroll"


def habit_row(title):
    return next(r for r in win.habits_view.rows if r.h.title == title)


def tick(title):
    c = habit_row(title).check
    c.setFocus()
    QTest.mouseClick(c, Qt.LeftButton)


check("habit: tick today", lambda: tick("Habit 9"), sb=hsb)
check("habit: tick another", lambda: tick("Habit 10"), sb=hsb)
check("habit: untick", lambda: tick("Habit 9"), sb=hsb)
check("habit: open days", lambda: win.open_habit_days(habit_row("Habit 11").h.id), lambda d: d.accept(), sb=hsb)
win.close()
print("\nScroll checks passed.")
