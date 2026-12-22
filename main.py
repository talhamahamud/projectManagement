"""Personal Tracker - projects, books, courses, surahs and screen (TV / anime), plus a habit tracker.
Data is stored in the database data/tracker.db, with an optional identical copy in a folder of your
choice (e.g. Google Drive). See storage.py."""
from __future__ import annotations

import os
import sys
from datetime import date, timedelta

from PySide6.QtCore import QDate, QPoint, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (QAction, QColor, QFont, QIcon, QPainter, QPainterPath, QPen,
                           QPixmap)
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QCompleter, QDateEdit,
                               QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QInputDialog,
                               QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox,
                               QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy,
                               QSpinBox, QStackedWidget, QVBoxLayout, QWidget)

import storage
import surahs
from storage import (DB_NAME, MAX_HABIT_DAYS, TYPE_COLORS, Habit, Item, Store, Task, TrackType,
                     db_summary, norm_color)

APP_DIR = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
DATA_FILE = os.path.join(APP_DIR, "data", DB_NAME)

# ---------------------------------------------------------------- palette (VS Code Dark+)
BG = "#1E1E1E"
SIDEBAR = "#252526"
CARD = "#252526"
CARD_BORDER = "#2F2F31"
HOVER = "#2A2D2E"
INPUT = "#313131"
LINE = "#3C3C3C"
TEXT = "#CCCCCC"
TEXT_BRIGHT = "#E7E7E7"
MUTED = "#8B8B8B"
ACCENT = "#0E639C"
ACCENT_HOVER = "#1177BB"
FOCUS = "#007FD4"
TRACK = "#333333"
GREEN = "#89D185"
RED = "#F14C4C"
PIN_COLOR = "#E2C08D"

STYLE = f"""
* {{ font-family: 'Segoe UI'; font-size: 10pt; color: {TEXT}; }}
QMainWindow, #Content {{ background: {BG}; }}
QDialog, QMessageBox, QInputDialog {{ background: {SIDEBAR}; }}
#Sidebar {{ background: {SIDEBAR}; border-right: 1px solid #2B2B2B; }}
QLabel {{ background: transparent; }}
#AppName {{ font-size: 13pt; font-weight: 600; color: {TEXT_BRIGHT}; }}
#SideHead {{ color: {MUTED}; font-size: 8pt; font-weight: 600; letter-spacing: 1px; }}
#PageTitle {{ font-size: 18pt; font-weight: 600; color: {TEXT_BRIGHT}; }}
#Sub {{ color: {MUTED}; }}
#Small {{ color: {MUTED}; font-size: 9pt; }}
#Status {{ color: {MUTED}; font-size: 8.5pt; }}
#StatusWarn {{ color: #CCA700; font-size: 8.5pt; }}
#Section {{ color: {TEXT_BRIGHT}; font-size: 10.5pt; font-weight: 600; }}
#Path {{ color: {TEXT}; background: {INPUT}; border: 1px solid {LINE}; border-radius: 4px; padding: 6px 8px; }}

QPushButton {{ background: {INPUT}; border: 1px solid {LINE}; border-radius: 5px;
               padding: 6px 14px; color: {TEXT}; }}
QPushButton:hover {{ background: #3A3A3A; }}
QPushButton:disabled {{ color: #5A5A5A; border-color: #333333; }}
QPushButton#Primary {{ background: {ACCENT}; border: 1px solid {ACCENT}; color: white; }}
QPushButton#Primary:hover {{ background: {ACCENT_HOVER}; border-color: {ACCENT_HOVER}; }}
QPushButton#Danger {{ background: transparent; border: 1px solid #5A2A2A; color: {RED}; }}
QPushButton#Danger:hover {{ background: #3A2222; }}
QPushButton#Ghost {{ background: transparent; border: none; color: {MUTED}; padding: 4px 8px; }}
QPushButton#Ghost:hover {{ background: {HOVER}; color: {TEXT_BRIGHT}; }}
QPushButton#Pin, QPushButton#PinOn {{ background: transparent; border: none; border-radius: 5px; padding: 0; }}
QPushButton#Pin:hover, QPushButton#PinOn:hover {{ background: {HOVER}; }}
QPushButton#NewType {{ background: transparent; border: 1px dashed {LINE}; color: {MUTED}; }}
QPushButton#NewType:hover {{ color: {TEXT_BRIGHT}; border-color: {FOCUS}; }}
QPushButton#Swatch {{ border-radius: 11px; padding: 0; }}
QPushButton#Nav {{ background: transparent; border: none; border-radius: 5px; text-align: left;
                   padding: 7px 12px; color: #B5B5B5; }}
QPushButton#Nav:hover {{ background: {HOVER}; }}
QPushButton#Nav:checked {{ background: #37373D; color: white; }}
QPushButton#Seg {{ background: transparent; border: 1px solid {LINE}; border-radius: 5px;
                   padding: 5px 14px; color: {MUTED}; }}
QPushButton#Seg:hover {{ color: {TEXT_BRIGHT}; }}
QPushButton#Seg:checked {{ background: #37373D; border-color: #555555; color: white; }}

QLineEdit, QSpinBox, QPlainTextEdit {{ background: {INPUT}; border: 1px solid {LINE};
    border-radius: 4px; padding: 6px 8px; selection-background-color: #264F78; }}
QLineEdit:focus, QSpinBox:focus, QPlainTextEdit:focus {{ border: 1px solid {FOCUS}; }}

QCheckBox {{ spacing: 8px; background: transparent; }}
QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid #6B6B6B;
                        border-radius: 3px; background: {INPUT}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {FOCUS}; }}

#Card {{ background: {CARD}; border: 1px solid {CARD_BORDER}; border-radius: 8px; }}
#Card:hover {{ border-color: #45454A; }}
#Card[pinned="true"] {{ border-color: #4D4636; }}
#Card[pinned="true"]:hover {{ border-color: #6A5F45; }}
#Tile {{ background: {CARD}; border: 1px solid {CARD_BORDER}; border-radius: 8px; }}
#TileValue {{ font-size: 16pt; font-weight: 600; color: {TEXT_BRIGHT}; }}
#Column {{ background: {BG}; border: 1px solid {CARD_BORDER}; border-radius: 8px; }}
#TaskRow {{ background: transparent; border-radius: 5px; }}
#TaskRow:hover {{ background: {HOVER}; }}
#Grip {{ color: #6B6B6B; font-size: 11pt; padding: 1px 0 0 2px; }}
#TaskRow:hover #Grip {{ color: {TEXT}; }}

QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: #424242; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #4F4F4F; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page
    {{ height: 0; background: none; }}

QMenu {{ background: {SIDEBAR}; border: 1px solid #454545; padding: 4px; }}
QMenu::item {{ padding: 6px 22px; border-radius: 4px; }}
QMenu::item:selected {{ background: #04395E; color: white; }}
QMenu::separator {{ height: 1px; background: #454545; margin: 4px 6px; }}
QListView#Popup {{ background: {SIDEBAR}; border: 1px solid #454545; outline: 0; padding: 2px; }}
QListView#Popup::item {{ padding: 5px 8px; }}
QListView#Popup::item:selected {{ background: #04395E; color: white; }}
QToolTip {{ background: {SIDEBAR}; color: {TEXT}; border: 1px solid #454545; padding: 4px; }}
#Toast {{ background: {ACCENT}; color: white; border-radius: 6px; padding: 10px 18px; }}

QDateEdit {{ background: {INPUT}; border: 1px solid {LINE}; border-radius: 4px; padding: 6px 8px; }}
QDateEdit:focus {{ border: 1px solid {FOCUS}; }}
#HabitRow {{ background: {CARD}; border: 1px solid {CARD_BORDER}; border-radius: 6px; }}
#HabitRow:hover {{ background: #2A2A2C; border-color: #45454A; }}
#HabitTitle {{ font-size: 10.5pt; color: {TEXT_BRIGHT}; }}
#HabitTitleDone {{ font-size: 10.5pt; color: {MUTED}; }}
QLineEdit#AddHabit {{ background: {CARD}; border: 1px solid {CARD_BORDER}; border-radius: 6px;
                      padding: 11px 14px; font-size: 10.5pt; }}
QLineEdit#AddHabit:focus {{ border: 1px solid {FOCUS}; }}
QPushButton#GroupHead {{ background: transparent; border: none; text-align: left; padding: 6px 4px;
                         color: {TEXT}; font-weight: 600; }}
QPushButton#GroupHead:hover {{ color: white; }}
QPushButton#Link {{ background: transparent; border: none; padding: 0; color: #D7BA7D; font-size: 9pt; }}
QPushButton#Link:hover {{ color: #F0D29A; text-decoration: underline; }}
QPushButton#DayCell {{ background: {INPUT}; border: 1px solid {LINE}; border-radius: 6px; padding: 0;
                       font-size: 8.5pt; color: {TEXT}; }}
QPushButton#DayCell:hover {{ border-color: {FOCUS}; }}
QPushButton#DayCell[state="done"] {{ background: rgba(137, 209, 133, 0.22); border-color: {GREEN};
                                      color: #E4F7E2; }}
QPushButton#DayCell[state="missed"] {{ border: 1px dashed #8A6D3B; color: #D7BA7D; }}
QPushButton#DayCell[state="today"] {{ border: 1px solid {FOCUS}; color: white; }}
QPushButton#DayCell[state="future"] {{ background: transparent; border: 1px solid #2E2E2E; color: #5A5A5A; }}
"""


def nice_date(iso: str) -> str:
    if not iso:
        return ""
    d = date.fromisoformat(iso[:10])
    return d.strftime("%b %d") if d.year == date.today().year else d.strftime("%b %d, %Y")


MODES = ("Numbers", "Checklist")


def plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def steps_text(tasks) -> str:
    return f"{sum(t.done for t in tasks)} / {len(tasks)} steps" if tasks else "No steps yet"


def item_fraction(it: Item, tasks=None) -> float:
    """Checklist items show the share of ticked steps exactly (current/total is rounded)."""
    if it.use_checklist and tasks:
        return sum(t.done for t in tasks) / len(tasks)
    return it.fraction


def item_percent(it: Item, tasks=None) -> int:
    return int(item_fraction(it, tasks) * 100 + 1e-9)


def value_text(tt: TrackType, value: int, total: int) -> str:
    """'40% complete', 'Episode 5 of 24' or '90 / 320 pages'."""
    if tt.percent:
        return f"{value}% complete"
    if tt.key == "Screen":
        return f"Episode {value} of {total}" if value else f"Not started  ·  {total} episodes"
    return f"{value} / {total} {tt.unit_word}"


def progress_text(it: Item, tt: TrackType, tasks=None) -> str:
    """Progress line for a card. Pass the item's tasks for checklist-mode items."""
    if it.use_checklist and tasks is not None:
        return steps_text(tasks)
    return value_text(tt, it.current, it.total)


def gear_icon(color: str) -> QIcon:
    """Settings gear, drawn so it's crisp at any size."""
    import math
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(32, 32)
    path = QPainterPath()
    teeth, r_out, r_in = 8, 29, 22
    for i in range(teeth * 2):
        a0 = math.pi * i / teeth
        r = r_out if i % 2 == 0 else r_in
        for da in (-0.17, 0.17):
            x, y = r * math.cos(a0 + da), r * math.sin(a0 + da)
            path.lineTo(x, y) if path.elementCount() else path.moveTo(x, y)
    path.closeSubpath()
    hole = QPainterPath()
    hole.addEllipse(-9, -9, 18, 18)
    p.fillPath(path.subtracted(hole), QColor(color))
    p.end()
    return QIcon(pm)


def app_icon() -> QIcon:
    pm = QPixmap(256, 256)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(4, 4)
    p.setBrush(QColor(ACCENT))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(QRectF(2, 2, 60, 60), 14, 14)
    p.setBrush(QColor("#FFFFFF"))
    for i, w in enumerate((40, 28, 34)):
        p.drawRoundedRect(QRectF(12, 15 + i * 13, w, 7), 3.5, 3.5)
    p.end()
    return QIcon(pm)


def pin_icon(color: str) -> QIcon:
    """A small push-pin, drawn so it matches the theme at any size."""
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(32, 32)
    p.rotate(45)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color))
    p.drawRoundedRect(QRectF(-9, -27, 18, 8), 3, 3)              # head
    p.drawRect(QRectF(-5, -20, 10, 14))                           # body
    p.drawRoundedRect(QRectF(-14, -7, 28, 6), 3, 3)               # collar
    p.drawRect(QRectF(-1.6, -1, 3.2, 25))                         # needle
    p.end()
    return QIcon(pm)


# ---------------------------------------------------------------- widgets
class ProgressBar(QWidget):
    clicked = Signal()

    def __init__(self, color: str, value: float = 0.0, clickable: bool = True,
                 thickness: int = 8, parent=None):
        super().__init__(parent)
        self.color = QColor(color)
        self.value = value
        self.clickable = clickable
        self.thickness = thickness
        self.hover = False
        self.setFixedHeight(thickness + 10)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        if clickable:
            self.setCursor(Qt.PointingHandCursor)
            self.setAttribute(Qt.WA_Hover)

    def set_value(self, v: float):
        self.value = max(0.0, min(1.0, v))
        self.update()

    def enterEvent(self, e):
        self.hover = True
        self.update()

    def leaveEvent(self, e):
        self.hover = False
        self.update()

    def mouseReleaseEvent(self, e):
        if self.clickable and e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h = self.thickness
        y = (self.height() - h) / 2
        r = h / 2
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#3A3A3A" if self.hover and self.clickable else TRACK))
        p.drawRoundedRect(QRectF(0, y, self.width(), h), r, r)
        if self.value > 0:
            w = max(h, self.width() * self.value)
            c = QColor(self.color)
            if self.hover and self.clickable:
                c = c.lighter(118)
            p.setBrush(c)
            p.drawRoundedRect(QRectF(0, y, w, h), r, r)
        p.end()


def label(text: str = "", name: str | None = None, wrap: bool = False) -> QLabel:
    lb = QLabel(text)
    if name:
        lb.setObjectName(name)
    lb.setWordWrap(wrap)
    return lb


def button(text: str, name: str | None = None, slot=None, tip: str = "") -> QPushButton:
    b = QPushButton(text)
    if name:
        b.setObjectName(name)
    b.setCursor(Qt.PointingHandCursor)
    if slot:
        b.clicked.connect(slot)
    if tip:
        b.setToolTip(tip)
    return b


def rgba(color: str, alpha: float) -> str:
    """'#3794FF', 0.33 -> 'rgba(55, 148, 255, 84)'. (Qt reads '#3794FF55' as #AARRGGBB: wrong colour.)"""
    c = QColor(color)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {round(alpha * 255)})"


class TypeTag(QLabel):
    def __init__(self, tt: TrackType):
        super().__init__(tt.name.upper())
        c = tt.color
        self.setStyleSheet(f"color: {c}; font-size: 7.5pt; font-weight: 700; letter-spacing: 1px;"
                           f"border: 1px solid {rgba(c, 0.33)}; border-radius: 3px; padding: 1px 6px;")
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)


def segmented(options, current, parent_layout) -> QButtonGroup:
    group = QButtonGroup(parent_layout)
    group.setExclusive(True)
    row = QHBoxLayout()
    row.setSpacing(6)
    for opt in options:
        b = button(opt, "Seg")
        b.setCheckable(True)
        b.setChecked(opt == current)
        group.addButton(b)
        row.addWidget(b)
    row.addStretch()
    parent_layout.addLayout(row)
    return group


def type_picker(store: Store, current: str, on_pick, on_new=None) -> tuple[QWidget, QButtonGroup]:
    """One button per track type (wrapping onto more rows when there are many), plus "+ New type"."""
    box = QWidget()
    rows = QVBoxLayout(box)
    rows.setContentsMargins(0, 0, 0, 0)
    rows.setSpacing(6)
    group = QButtonGroup(box)
    group.setExclusive(True)
    per_row = 5
    widgets = []
    for t in store.types:
        b = button(t.name, "Seg")
        b.setProperty("key", t.key)
        b.setCheckable(True)
        b.setChecked(t.key == current)
        group.addButton(b)
        widgets.append(b)
    if group.checkedButton() is None and group.buttons():
        group.buttons()[0].setChecked(True)
    if on_new:
        nb = button("+ New type", "Ghost", lambda: on_new(), "Make your own kind of track")
        nb.setObjectName("NewType")
        widgets.append(nb)
    for start in range(0, len(widgets), per_row):      # rows of buttons that fit their text
        row = QHBoxLayout()
        row.setSpacing(6)
        for w in widgets[start:start + per_row]:
            row.addWidget(w)
        row.addStretch()
        rows.addLayout(row)
    group.buttonClicked.connect(lambda _: on_pick())
    return box, group


def checked_key(group: QButtonGroup) -> str:
    b = group.checkedButton()
    return b.property("key") if b else ""


def checked_text(group: QButtonGroup) -> str:
    b = group.checkedButton()
    return b.text() if b else ""


def no_arrows(spin: QSpinBox) -> QSpinBox:
    spin.setButtonSymbols(QSpinBox.NoButtons)
    spin.setMinimumWidth(110)
    return spin


# ---------------------------------------------------------------- dialogs
class ItemDialog(QDialog):
    """Add a new item or edit an existing one."""

    def __init__(self, parent, store: Store, item: Item | None = None, status: str = "Active"):
        super().__init__(parent)
        self.store = store
        self.item = item
        self.completed_now = False
        self.setWindowTitle("Edit" if item else "New item")
        self.setMinimumWidth(500)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 20)
        lay.setSpacing(8)
        lay.addWidget(label("Edit item" if item else "Add something to track", "PageTitle"))
        lay.addSpacing(6)

        lay.addWidget(label("Type", "Small"))
        self.type_slot = QVBoxLayout()
        self.type_slot.setContentsMargins(0, 0, 0, 0)
        lay.addLayout(self.type_slot)
        self.type_box = None
        self._build_types(item.type if item else ("Book" if any(t.key == "Book" for t in store.types)
                                                    else store.types[0].key))

        lay.addWidget(label("Title", "Small"))
        self.title = QLineEdit(item.title if item else "")
        lay.addWidget(self.title)
        self.surah_completer = QCompleter(surahs.CHOICES, self)
        self.surah_completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.surah_completer.setFilterMode(Qt.MatchContains)
        self.surah_completer.setMaxVisibleItems(8)
        self.surah_completer.popup().setObjectName("Popup")
        self.surah_completer.activated.connect(self._pick_surah)
        self.title.editingFinished.connect(self._title_done)

        lay.addWidget(label("Track progress by", "Small"))
        self.mode_group = segmented(MODES, "Checklist" if item and item.use_checklist else "Numbers", lay)
        self.mode_group.buttonClicked.connect(lambda _: self._update_fields())
        self.mode_hint = label("", "Small", wrap=True)
        lay.addWidget(self.mode_hint)

        # total + current
        self.basic = QWidget()
        grid = QGridLayout(self.basic)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(4)
        self.total_lbl = label("", "Small")
        self.total = no_arrows(QSpinBox())
        self.total.setRange(1, 100000)
        self.total.setValue(item.total if item and not store.type_of(item.type).percent else 300)
        self.current_lbl = label("", "Small")
        self.current = no_arrows(QSpinBox())
        self.current.setRange(0, 100000)
        self.current.setValue(item.current if item else 0)
        grid.addWidget(self.total_lbl, 0, 0)
        grid.addWidget(self.current_lbl, 0, 1)
        grid.addWidget(self.total, 1, 0)
        grid.addWidget(self.current, 1, 1)
        lay.addWidget(self.basic)

        self.when_group = None
        if not item:
            lay.addWidget(label("When", "Small"))
            self.when_group = segmented(("Start now", "Plan for later"),
                                        "Plan for later" if status == "Planned" else "Start now", lay)

        lay.addWidget(label("Notes (optional)", "Small"))
        self.notes = QPlainTextEdit(item.notes if item else "")
        self.notes.setFixedHeight(70)
        lay.addWidget(self.notes)

        self.error = label("", None, wrap=True)
        self.error.setStyleSheet(f"color: {RED};")
        lay.addWidget(self.error)

        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button("Cancel", None, self.reject))
        self.ok = button("Save" if item else "Add", "Primary", self._accept)
        self.ok.setDefault(True)
        row.addWidget(self.ok)
        lay.addLayout(row)
        self._update_fields()
        self.title.setFocus()

    def type_(self) -> str:
        return checked_key(self.type_group)

    def _build_types(self, current: str):
        if self.type_box is not None:
            self.type_box.setParent(None)
            self.type_box.deleteLater()
        self.type_box, self.type_group = type_picker(self.store, current, self._update_fields, self._new_type)
        self.type_slot.addWidget(self.type_box)
        self.type_box.show()

    def _new_type(self):
        d = TypeDialog(self, self.store)
        if d.exec() and d.result_type:
            self._build_types(d.result_type.key)
            self._update_fields()

    def checklist_mode(self) -> bool:
        return checked_text(self.mode_group) == "Checklist"

    def _update_fields(self):
        t = self.type_()
        tt = self.store.type_of(t)
        chk = self.checklist_mode()
        self.basic.setVisible(not chk)
        unit = tt.unit_word
        if chk:
            self.mode_hint.setText("Progress = steps ticked off ÷ all steps. "
                                   + ("You'll add the steps next." if not self.item else
                                      "Edit the steps from the Update button."))
        else:
            self.mode_hint.setText(f"You enter the {unit} yourself each time you update.")
        self.total_lbl.setVisible(not tt.percent)
        self.total.setVisible(not tt.percent)
        self.total_lbl.setText(tt.text("total"))
        self.current_lbl.setText(tt.text("current"))
        self.current.setSuffix(" %" if tt.percent else "")
        self.title.setPlaceholderText(tt.text("hint"))
        self.title.setCompleter(self.surah_completer if t == "Surah" else None)
        self.error.setText("")
        self.adjustSize()

    def _pick_surah(self, text: str):
        found = surahs.find(text)
        if found:
            name, ayahs = found
            # the completer writes the full choice text after this signal: replace it afterwards
            QTimer.singleShot(0, lambda: self.title.setText(name))
            self.total.setValue(ayahs)

    def _title_done(self):
        if self.type_() != "Surah":
            return
        found = surahs.find(self.title.text())
        if found:
            name, ayahs = found
            if self.title.text() != name:
                self.title.setText(name)
            self.total.setValue(ayahs)

    def _accept(self):
        t = self.type_()
        if t == "Surah":
            self._title_done()
        title = self.title.text().strip()
        if not title:
            self.error.setText("Please enter a title.")
            self.title.setFocus()
            return
        chk = self.checklist_mode()
        total = 100 if self.store.type_of(t).percent else self.total.value()
        current = self.current.value()
        if not chk and current > total:
            self.error.setText(f"Progress can't be more than the total ({total}).")
            return
        notes = self.notes.toPlainText()
        try:
            if self.item:
                self.completed_now = self.store.update_item(
                    self.item.id, type_=t, title=title, total=total, current=current,
                    notes=notes, use_checklist=chk)
            else:
                status = "Planned" if checked_text(self.when_group) == "Plan for later" else "Active"
                it = self.store.add_item(t, title, total, current, status, notes, use_checklist=chk)
                self.completed_now = it.status == "Completed"
                self.item = it
        except ValueError as exc:
            self.error.setText(str(exc))
            return
        self.accept()


class UpdateDialog(QDialog):
    """Daily progress update: add what you did today, or set the exact value."""

    def __init__(self, parent, store: Store, item: Item):
        super().__init__(parent)
        self.store = store
        self.item = item
        self.completed_now = False
        self.setWindowTitle("Update progress")
        self.setMinimumWidth(440)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 20)
        lay.setSpacing(8)
        self.tt = tt = store.type_of(item.type)
        head = QHBoxLayout()
        head.addWidget(TypeTag(tt))
        head.addStretch()
        lay.addLayout(head)
        t = label(item.title, "PageTitle", wrap=True)
        lay.addWidget(t)
        lay.addSpacing(4)

        self.bar = ProgressBar(tt.color, item.fraction, clickable=False)
        lay.addWidget(self.bar)
        self.preview = label("", "Sub")
        lay.addWidget(self.preview)
        lay.addSpacing(6)

        self.add = no_arrows(QSpinBox())
        self.add.setRange(0, item.total - item.current)
        self.add.setPrefix("+ ")
        self.set = no_arrows(QSpinBox())
        self.set.setRange(0, item.total)
        self.set.setValue(item.current)
        if tt.percent:
            self.add.setSuffix(" %")
            self.set.setSuffix(" %")
        else:
            self.set.setSuffix(f" / {item.total}")
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(4)
        grid.addWidget(label(tt.text("add"), "Small"), 0, 0)
        grid.addWidget(label(tt.text("set"), "Small"), 0, 1)
        grid.addWidget(self.add, 1, 0)
        grid.addWidget(self.set, 1, 1)
        lay.addLayout(grid)

        quick = QHBoxLayout()
        quick.setSpacing(6)
        for s in tt.steps():
            txt = f"+{s} episode" if tt.key == "Screen" and s == 1 else f"+{s}"
            quick.addWidget(button(txt, "Seg", lambda _=False, s=s: self.add.setValue(self.add.value() + s)))
        quick.addWidget(button("Finished", "Seg", lambda: self.set.setValue(item.total)))
        quick.addStretch()
        lay.addLayout(quick)

        self.add.valueChanged.connect(self._from_add)
        self.set.valueChanged.connect(self._from_set)

        lay.addSpacing(8)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button("Cancel", None, self.reject))
        ok = button("Save", "Primary", self._accept)
        ok.setDefault(True)
        row.addWidget(ok)
        lay.addLayout(row)
        self._refresh_preview(item.current)
        self.add.setFocus()
        self.add.selectAll()

    def _from_add(self, v):
        self.set.blockSignals(True)
        self.set.setValue(min(self.item.total, self.item.current + v))
        self.set.blockSignals(False)
        self._refresh_preview(self.set.value())

    def _from_set(self, v):
        self.add.blockSignals(True)
        self.add.setValue(max(0, v - self.item.current))
        self.add.blockSignals(False)
        self._refresh_preview(v)

    def _refresh_preview(self, value):
        it = self.item
        frac = value / it.total if it.total else 0
        self.bar.set_value(frac)
        txt = value_text(self.tt, value, it.total)
        if not self.tt.percent:
            txt += f"  ·  {int(frac * 100)}%"
        if value >= it.total:
            txt += "  ·  will be marked complete"
        self.preview.setText(txt)

    def _accept(self):
        self.completed_now = self.store.set_progress(self.item.id, self.set.value())
        self.accept()


class TaskText(QLabel):
    double_clicked = Signal()

    def mouseDoubleClickEvent(self, e):
        self.double_clicked.emit()


TASK_MIME = "application/x-personal-tracker-task"


class TaskRow(QFrame):
    """One checklist step. Hold it and drag it up/down (or to the other column) to change its place."""

    def __init__(self, dialog: "ChecklistDialog", task: Task):
        super().__init__()
        self.dialog = dialog
        self.task_id = task.id
        self.done = task.done
        self._press = None
        self.setObjectName("TaskRow")
        self.setAttribute(Qt.WA_Hover)
        self.setCursor(Qt.OpenHandCursor)
        self.setToolTip("Hold and drag to change the order")

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._press = e.position().toPoint()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        self._press = None
        super().mouseReleaseEvent(e)

    def mouseMoveEvent(self, e):
        if (self._press is None or not (e.buttons() & Qt.LeftButton)
                or (e.position().toPoint() - self._press).manhattanLength() < QApplication.startDragDistance()):
            return super().mouseMoveEvent(e)
        self._press = None
        from PySide6.QtCore import QMimeData
        from PySide6.QtGui import QDrag
        mime = QMimeData()
        mime.setData(TASK_MIME, self.task_id.encode())
        drag = QDrag(self)
        drag.setMimeData(mime)
        pm = self.grab()
        faded = QPixmap(pm.size())
        faded.fill(Qt.transparent)
        p = QPainter(faded)
        p.setOpacity(0.85)
        p.fillRect(faded.rect(), QColor(HOVER))
        p.drawPixmap(0, 0, pm)
        p.end()
        drag.setPixmap(faded)
        drag.setHotSpot(e.position().toPoint())
        self.setCursor(Qt.ClosedHandCursor)
        dialog = self.dialog
        drag.exec(Qt.MoveAction)
        dialog.finish_drag()          # rebuild only after the drag is over (this row may be replaced)


class DropList(QWidget):
    """A checklist column that accepts dropped steps and shows where they'll land."""

    def __init__(self, dialog: "ChecklistDialog", done: bool):
        super().__init__()
        self.dialog = dialog
        self.done = done
        self.setAcceptDrops(True)
        self.marker = QFrame(self)
        self.marker.setFixedHeight(2)
        self.marker.setStyleSheet(f"background: {FOCUS}; border-radius: 1px;")
        self.marker.hide()

    def rows(self) -> list[TaskRow]:
        lay = self.layout()
        out = []
        for n in range(lay.count()):
            w = lay.itemAt(n).widget()
            if isinstance(w, TaskRow):
                out.append(w)
        return out

    def index_at(self, y: int, moving_id: str) -> int:
        """Drop position among this column's other steps for a drop at height y."""
        others = [r for r in self.rows() if r.task_id != moving_id]
        return sum(1 for r in others if r.geometry().center().y() < y)

    def _marker_y(self, index: int, moving_id: str) -> int:
        others = [r for r in self.rows() if r.task_id != moving_id]
        if not others:
            return 2
        if index < len(others):
            return others[index].geometry().top() - 1
        return others[-1].geometry().bottom() + 1

    @staticmethod
    def _task_id(e) -> str:
        md = e.mimeData()
        return bytes(md.data(TASK_MIME)).decode() if md.hasFormat(TASK_MIME) else ""

    def dragEnterEvent(self, e):
        if self._task_id(e):
            e.acceptProposedAction()
        else:
            e.ignore()

    def dragMoveEvent(self, e):
        tid = self._task_id(e)
        if not tid:
            return e.ignore()
        y = e.position().toPoint().y()
        idx = self.index_at(y, tid)
        self.marker.setGeometry(4, max(0, self._marker_y(idx, tid)), max(10, self.width() - 12), 2)
        self.marker.show()
        self.marker.raise_()
        e.acceptProposedAction()

    def dragLeaveEvent(self, e):
        self.marker.hide()

    def dropEvent(self, e):
        self.marker.hide()
        tid = self._task_id(e)
        if not tid:
            return e.ignore()
        self.dialog.drop_task(tid, self.done, self.index_at(e.position().toPoint().y(), tid))
        e.acceptProposedAction()


class ChecklistDialog(QDialog):
    """Mini window: Plan (left) and Completed (right) steps for an item. Steps can be dragged to reorder."""
    completed = Signal(str)

    def __init__(self, parent, store: Store, item: Item):
        super().__init__(parent)
        self.store = store
        self.item_id = item.id
        self.setWindowTitle(item.title)
        self.resize(720, 470)
        self.setMinimumSize(560, 360)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 18, 22, 16)
        lay.setSpacing(10)

        head = QHBoxLayout()
        head.addWidget(TypeTag(store.type_of(item.type)))
        head.addSpacing(6)
        self.title = label(item.title, "AppName")
        head.addWidget(self.title, 1)
        self.summary = label("", "Sub")
        head.addWidget(self.summary)
        lay.addLayout(head)
        self.bar = ProgressBar(store.type_of(item.type).color, item.fraction, clickable=False, thickness=6)
        lay.addWidget(self.bar)

        cols = QHBoxLayout()
        cols.setSpacing(12)
        self._drag_result = None      # set by a drop, applied in finish_drag()
        self.plan_box, self.plan_list, self.plan_head = self._column("PLAN", False)
        self.done_box, self.done_list, self.done_head = self._column("COMPLETED", True)
        self.add_input = QLineEdit()
        self.add_input.setPlaceholderText("Add a step and press Enter")
        self.add_input.returnPressed.connect(self._add)
        self.plan_box.layout().addWidget(self.add_input)
        cols.addWidget(self.plan_box, 1)
        cols.addWidget(self.done_box, 1)
        lay.addLayout(cols, 1)

        foot = QHBoxLayout()
        foot.addWidget(label("Progress comes from the steps you tick off", "Small"))
        foot.addStretch()
        foot.addWidget(label("Drag ⠿ to reorder  ·  double-click to rename", "Small"))
        foot.addSpacing(10)
        close = button("Close", "Primary", self.accept)
        close.setAutoDefault(False)
        foot.addWidget(close)
        lay.addLayout(foot)
        self.rebuild()
        self.add_input.setFocus()

    def _column(self, title, done: bool):
        box = QFrame()
        box.setObjectName("Column")
        v = QVBoxLayout(box)
        v.setContentsMargins(12, 12, 12, 12)
        v.setSpacing(8)
        head = label(title, "SideHead")
        v.addWidget(head)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = DropList(self, done)
        lst = QVBoxLayout(inner)
        lst.setContentsMargins(0, 0, 4, 0)
        lst.setSpacing(2)
        lst.addStretch()
        scroll.setWidget(inner)
        v.addWidget(scroll, 1)
        return box, lst, head

    def item(self) -> Item:
        return self.store.get(self.item_id)

    def rebuild(self):
        it = self.item()
        tasks = self.store.tasks_for(self.item_id)
        plan = [t for t in tasks if not t.done]
        done = [t for t in tasks if t.done]          # both columns follow the saved (draggable) order
        for lst, rows, is_done in ((self.plan_list, plan, False), (self.done_list, done, True)):
            while lst.count() > 1:
                w = lst.takeAt(0).widget()
                if w:
                    w.setParent(None)
                    w.deleteLater()
            if not rows:
                empty = label("Nothing yet" if is_done else "No planned steps", "Small")
                empty.setAlignment(Qt.AlignCenter)
                empty.setContentsMargins(0, 18, 0, 0)
                lst.insertWidget(lst.count() - 1, empty)
                empty.show()
            for t in rows:
                row = self._row(t)
                lst.insertWidget(lst.count() - 1, row)
                row.show()   # count it in the layout right away
        self.plan_head.setText(f"PLAN  ·  {len(plan)}")
        self.done_head.setText(f"COMPLETED  ·  {len(done)}")
        self.bar.set_value(item_fraction(it, tasks))
        self.summary.setText(f"{steps_text(tasks)}  ·  {item_percent(it, tasks)}%")

    def _row(self, t: Task) -> QWidget:
        row = TaskRow(self, t)
        h = QHBoxLayout(row)
        h.setContentsMargins(2, 4, 4, 4)
        h.setSpacing(6)
        grip = label("⠿", "Grip")
        grip.setToolTip("Hold and drag to change the order")
        h.addWidget(grip, 0, Qt.AlignTop)
        tick = button("✓" if t.done else "", "Ghost",
                      lambda: self._toggle(t.id, not t.done),
                      "Move back to plan" if t.done else "Mark as completed")
        tick.setFixedSize(22, 22)
        color = GREEN if t.done else "#6B6B6B"
        tick.setStyleSheet(f"QPushButton {{ border: 1.5px solid {color}; border-radius: 11px;"
                           f"color: {GREEN}; padding: 0; font-weight: 700; background: transparent; }}"
                           f"QPushButton:hover {{ border-color: {GREEN}; background: #2E3B2E; }}")
        h.addWidget(tick, 0, Qt.AlignTop)
        txt = TaskText(t.text)
        txt.setWordWrap(True)
        txt.setToolTip(f"Added {nice_date(t.created)}" + (f" · done {nice_date(t.done_on)}" if t.done else ""))
        if t.done:
            f = txt.font()
            f.setStrikeOut(True)
            txt.setFont(f)
            txt.setStyleSheet(f"color: {MUTED};")
        txt.double_clicked.connect(lambda: self._rename(t.id, t.text))
        h.addWidget(txt, 1)
        rm = button("×", "Ghost", lambda: self._delete(t.id), "Delete step")
        rm.setFixedSize(22, 22)
        rm.setStyleSheet("QPushButton { padding: 0; font-size: 12pt; }")
        h.addWidget(rm, 0, Qt.AlignTop)
        return row

    def _after(self, completed: bool):
        self.rebuild()
        if completed:
            self.completed.emit(self.item().title)

    def drop_task(self, task_id: str, done: bool, index: int):
        """A step was dropped at `index` in the Plan (done=False) or Completed (done=True) column."""
        completed = self.store.move_task(task_id, done, index)
        self._drag_result = completed

    def finish_drag(self):
        """Called when a drag ends: redraw the columns now that the dragged row isn't in use."""
        if self._drag_result is None:
            return
        completed, self._drag_result = self._drag_result, None
        self._after(completed)

    def _add(self):
        text = self.add_input.text().strip()
        if not text:
            self.add_input.clear()
            return
        self.store.add_task(self.item_id, text)
        self.add_input.clear()
        self._after(False)

    def _toggle(self, task_id, done):
        self._after(self.store.set_task_done(task_id, done))

    def _delete(self, task_id):
        self._after(self.store.delete_task(task_id))

    def _rename(self, task_id, old):
        text, ok = QInputDialog.getText(self, "Rename step", "Step:", QLineEdit.Normal, old)
        if ok and text.strip():
            self.store.rename_task(task_id, text)
            self.rebuild()


def fit_height(dlg: QDialog):
    """Grow a dialog so word-wrapped labels aren't clipped (Qt sizes dialogs without heightForWidth)."""
    lay = dlg.layout()
    lay.activate()
    need = lay.heightForWidth(dlg.width()) if lay.hasHeightForWidth() else lay.sizeHint().height()
    if need > dlg.height():
        dlg.resize(dlg.width(), need)
    dlg.setMinimumHeight(need)


class TypeDialog(QDialog):
    """Create or edit a track type: name, colour, % or counted, and all the wording."""

    FIELDS = (("total_label", "total", "Total field"), ("current_label", "current", "Done-so-far field"),
              ("add_label", "add", "“Today” field in Update"), ("set_label", "set", "“Set to” field in Update"),
              ("title_hint", "hint", "Example title"))

    def __init__(self, parent, store: Store, tt: TrackType | None = None):
        super().__init__(parent)
        self.store = store
        self.tt = tt
        self.result_type: TrackType | None = None
        self.setWindowTitle("Edit type" if tt else "New type")
        self.setMinimumWidth(520)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 20)
        lay.setSpacing(8)
        lay.addWidget(label(f"Edit “{tt.name}”" if tt else "New track type", "PageTitle"))
        lay.addSpacing(4)

        lay.addWidget(label("Name", "Small"))
        self.name = QLineEdit(tt.name if tt else "")
        self.name.setPlaceholderText("e.g. Podcast, Workout, Language, Article")
        lay.addWidget(self.name)

        lay.addWidget(label("Colour (each type has its own; taken colours are crossed out)", "Small"))
        self.color_group = QButtonGroup(self)
        own = norm_color(tt.color) if tt else ""
        start = own or store.free_color()
        colors = list(TYPE_COLORS)
        if own and own not in colors:
            colors.append(own)                     # a generated colour this type already has
        if start not in colors:
            colors.append(start)                   # palette full: offer a newly generated free colour
        grid = QGridLayout()
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(6)
        for n, c in enumerate(colors):
            owner = store.color_owner(c, tt.key if tt else "")
            b = button("✕" if owner else "", "Swatch", tip=f"Used by {owner.name}" if owner else c)
            b.setProperty("key", c)
            b.setCheckable(True)
            b.setFixedSize(22, 22)
            b.setEnabled(owner is None)
            b.setStyleSheet(f"QPushButton {{ background: {c}; border: 2px solid {BG}; border-radius: 11px;"
                            f" color: {BG}; font-size: 9pt; font-weight: 700; padding: 0; }}"
                            f"QPushButton:checked {{ border: 2px solid white; }}"
                            f"QPushButton:disabled {{ background: {rgba(c, 0.30)}; color: {TEXT}; }}")
            b.setChecked(c == start)
            self.color_group.addButton(b)
            grid.addWidget(b, n // 9, n % 9)
        grid.setColumnStretch(9, 1)
        lay.addLayout(grid)

        lay.addWidget(label("Measure progress as", "Small"))
        self.measure = segmented(("A count", "Percent (0–100%)"),
                                 "Percent (0–100%)" if tt and tt.percent else "A count", lay)
        self.measure.buttonClicked.connect(lambda _: self._changed())
        self.unit_lbl = label("What do you count? (plural)", "Small")
        lay.addWidget(self.unit_lbl)
        self.unit = QLineEdit(tt.unit if tt and not tt.percent else "")
        self.unit.setPlaceholderText("e.g. pages, episodes, km, chapters")
        self.unit.textChanged.connect(lambda _: self._changed())
        lay.addWidget(self.unit)

        lay.addSpacing(6)
        lay.addWidget(label("Wording (optional: leave empty to use the suggestion shown)", "Small"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(6)
        self.edits = {}
        for n, (attr, _which, cap) in enumerate(self.FIELDS):
            e = QLineEdit(getattr(tt, attr) if tt else "")
            self.edits[attr] = e
            grid.addWidget(label(cap, "Small"), n, 0)
            grid.addWidget(e, n, 1)
        grid.addWidget(label("Quick buttons in Update", "Small"), len(self.FIELDS), 0)
        self.steps = QLineEdit(tt.quick_steps if tt else "1, 5, 10")
        self.steps.setPlaceholderText("e.g. 1, 5, 10")
        grid.addWidget(self.steps, len(self.FIELDS), 1)
        grid.setColumnStretch(1, 1)
        lay.addLayout(grid)

        self.error = label("", None, wrap=True)
        self.error.setStyleSheet(f"color: {RED};")
        lay.addWidget(self.error)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button("Cancel", None, self.reject))
        ok = button("Save" if tt else "Create", "Primary", self._accept)
        ok.setDefault(True)
        row.addWidget(ok)
        lay.addLayout(row)
        self.name.textChanged.connect(lambda _: self._changed())
        self._changed()
        self.name.setFocus()

    def _fields(self) -> dict:
        f = {"color": checked_key(self.color_group) or self.store.free_color(self.tt.key if self.tt else ""),
             "percent": checked_text(self.measure).startswith("Percent"),
             "unit": self.unit.text().strip(), "quick_steps": self.steps.text().strip() or "1, 5, 10"}
        f.update({attr: e.text().strip() for attr, e in self.edits.items()})
        return f

    def _changed(self):
        """Show the default wording as placeholders, so empty fields read sensibly."""
        f = self._fields()
        pct = f["percent"]
        self.unit_lbl.setVisible(not pct)
        self.unit.setVisible(not pct)
        preview = TrackType("x", self.name.text().strip() or "item", unit=f["unit"] or "steps", percent=pct)
        for attr, which, _cap in self.FIELDS:
            self.edits[attr].setPlaceholderText(preview.text(which) or "(not shown for percent types)")
            self.edits[attr].setEnabled(not (pct and which == "total"))
        self.error.setText("")

    def _accept(self):
        f = self._fields()
        if f["percent"]:
            f["unit"] = "%"
            f["total_label"] = ""
        try:
            if self.tt:
                self.result_type = self.store.update_type(self.tt.key, self.name.text(), **f)
            else:
                self.result_type = self.store.add_type(self.name.text(), **f)
        except ValueError as exc:
            self.error.setText(str(exc))
            return
        self.accept()


class TypesDialog(QDialog):
    """List of track types: add, edit, reorder, delete (only when no item uses it)."""

    def __init__(self, parent, store: Store):
        super().__init__(parent)
        self.store = store
        self.setWindowTitle("Track types")
        self.setMinimumWidth(560)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 20)
        lay.setSpacing(8)
        head = QHBoxLayout()
        head.addWidget(label("Track types", "PageTitle"), 1)
        nb = button("+  New type", "Primary", lambda: self._edit(None))
        nb.setAutoDefault(False)
        head.addWidget(nb)
        lay.addLayout(head)
        lay.addWidget(label("Renaming a type or changing its wording never changes your items.", "Sub", wrap=True))
        lay.addSpacing(4)
        self.rows = QVBoxLayout()
        self.rows.setSpacing(4)
        lay.addLayout(self.rows)
        self.error = label("", None, wrap=True)
        self.error.setStyleSheet(f"color: {RED};")
        lay.addWidget(self.error)
        row = QHBoxLayout()
        row.addStretch()
        close = button("Close", "Primary", self.accept)
        close.setDefault(True)
        row.addWidget(close)
        lay.addLayout(row)
        self.rebuild()

    def rebuild(self):
        while self.rows.count():
            w = self.rows.takeAt(0).widget()
            if w:
                w.setParent(None)
                w.deleteLater()
        for n, t in enumerate(self.store.types):
            r = QFrame()
            r.setObjectName("TaskRow")
            h = QHBoxLayout(r)
            h.setContentsMargins(8, 6, 6, 6)
            h.setSpacing(8)
            h.addWidget(TypeTag(t))
            used = self.store.items_of_type(t.key)
            what = "in %" if t.percent else f"counts {t.unit_word}"
            h.addWidget(label(f"{what}  ·  {plural(used, 'item')}", "Small"), 1)
            for txt, tip, fn, on in (("↑", "Move up", lambda _=False, k=t.key: self._move(k, -1), n > 0),
                                     ("↓", "Move down", lambda _=False, k=t.key: self._move(k, 1),
                                      n < len(self.store.types) - 1)):
                b = button(txt, "Ghost", fn, tip)
                b.setFixedWidth(28)
                b.setEnabled(on)
                h.addWidget(b)
            e = button("Edit", None, lambda _=False, tt=t: self._edit(tt))
            d = button("Delete", "Ghost", lambda _=False, tt=t: self._delete(tt),
                       "Only types that no item uses can be deleted")
            for b in (e, d):
                b.setAutoDefault(False)
                h.addWidget(b)
            self.rows.addWidget(r)
            r.show()
        self.adjustSize()

    def _edit(self, tt):
        if TypeDialog(self, self.store, tt).exec():
            self.error.setText("")
            self.rebuild()

    def _move(self, key, step):
        self.store.move_type(key, step)
        self.rebuild()

    def _delete(self, tt):
        try:
            if self.store.items_of_type(tt.key):
                self.store.delete_type(tt.key)        # raises with the reason
            r = QMessageBox.question(self, "Delete type", f"Delete the type “{tt.name}”?",
                                     QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel)
            if r != QMessageBox.Yes:
                return
            self.store.delete_type(tt.key)
        except ValueError as exc:
            self.error.setText(str(exc))
            return
        self.error.setText("")
        self.rebuild()


class SettingsDialog(QDialog):
    """Open at Windows start, the backup copy folder (e.g. Google Drive) and the data folder."""

    def __init__(self, win: "MainWindow"):
        super().__init__(win)
        self.win = win
        self.store = win.store
        self.setWindowTitle("Settings")
        self.setMinimumWidth(560)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 20)
        lay.setSpacing(8)
        lay.addWidget(label("Settings", "PageTitle"))
        lay.addSpacing(8)

        lay.addWidget(label("Startup", "Section"))
        self.autostart = QCheckBox("Open when Windows starts")
        self.autostart.setChecked(autostart_enabled())
        self.autostart.setToolTip("Start the tracker automatically when you sign in to Windows")
        self.autostart.toggled.connect(self._toggle_autostart)
        lay.addWidget(self.autostart)
        lay.addSpacing(14)

        lay.addWidget(label("Backup copy", "Section"))
        lay.addWidget(label("Keep a second copy of your database in another folder, for example your "
                            "Google Drive folder. The database on this PC is the main copy: after every "
                            "change, the copy in that folder is made exactly the same as it.", "Sub", wrap=True))
        self.mirror_path = label("", "Path", wrap=True)
        self.mirror_path.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.mirror_path)
        self.mirror_state = label("", "Small", wrap=True)
        lay.addWidget(self.mirror_state)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.choose_btn = button("Choose folder…", "Primary", lambda: self.choose_folder())  # clicked() passes a bool
        self.open_btn = button("Open folder", None, lambda: os.startfile(self.store.mirror_dir))
        self.sync_btn = button("Copy now", None, self._sync_now, "Bring the backup copy up to date now")
        self.remove_btn = button("Stop using", None, self.remove_folder)
        for b in (self.choose_btn, self.open_btn, self.sync_btn, self.remove_btn):
            b.setAutoDefault(False)
            row.addWidget(b)
        row.addStretch()
        lay.addLayout(row)
        lay.addSpacing(14)

        lay.addWidget(label("Track types", "Section"))
        lay.addWidget(label("Make your own kinds of tracks with their own name, colour and wording, "
                            "or change the ones you have.", "Sub", wrap=True))
        row = QHBoxLayout()
        tb = button("Manage track types…", None, self._manage_types)
        tb.setAutoDefault(False)
        row.addWidget(tb)
        row.addStretch()
        lay.addLayout(row)
        lay.addSpacing(14)

        lay.addWidget(label("Data on this PC (main copy)", "Section"))
        p = label(self.store.path, "Path", wrap=True)
        p.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(p)
        lay.addWidget(label("A dated copy is also kept every day in the backups folder next to it "
                            "(last 14 days).", "Small", wrap=True))
        row = QHBoxLayout()
        ob = button("Open data folder", None, lambda: os.startfile(self.store.folder))
        ob.setAutoDefault(False)
        row.addWidget(ob)
        row.addStretch()
        lay.addLayout(row)

        lay.addSpacing(10)
        row = QHBoxLayout()
        row.addStretch()
        close = button("Close", "Primary", self.accept)
        close.setDefault(True)
        row.addWidget(close)
        lay.addLayout(row)
        self._refresh()

    def _manage_types(self):
        TypesDialog(self, self.store).exec()
        self.win.refresh()        # names / colours / filters may have changed

    def _refresh(self):
        st = self.store
        on = bool(st.mirror_dir)
        self.mirror_path.setText(st.mirror_dir if on else "Not set up")
        if not on:
            self.mirror_state.setText("")
        elif st.mirror_error:
            self.mirror_state.setText(f"⚠  Not up to date: {st.mirror_error}. It's retried automatically.")
            self.mirror_state.setStyleSheet("color: #CCA700;")
        else:
            when = st.mirror_synced[11:16] if st.mirror_synced else ""
            self.mirror_state.setText(f"✓  Up to date{'  ·  checked ' + when if when else ''}")
            self.mirror_state.setStyleSheet(f"color: {GREEN};")
        self.choose_btn.setText("Change folder…" if on else "Choose folder…")
        for b in (self.open_btn, self.sync_btn, self.remove_btn):
            b.setVisible(on)
        self.win._update_status()
        if self.isVisible():
            fit_height(self)

    def showEvent(self, e):
        super().showEvent(e)
        fit_height(self)

    def _toggle_autostart(self, on: bool):
        if set_autostart(on):
            self.win.show_toast("Will open when Windows starts" if on else "Won't open at startup")
        else:
            self.autostart.blockSignals(True)
            self.autostart.setChecked(not on)
            self.autostart.blockSignals(False)
            QMessageBox.warning(self, "Startup", "Couldn't change the Windows startup setting.")

    def choose_folder(self, folder: str | None = None):
        if folder is None:
            folder = QFileDialog.getExistingDirectory(self, "Folder for the backup copy",
                                                      self.store.mirror_dir or os.path.expanduser("~"))
        if not folder:
            return
        folder = os.path.abspath(folder)
        if os.path.normcase(folder) == os.path.normcase(self.store.folder):
            QMessageBox.warning(self, "Backup copy", "Choose a different folder from the one the main "
                                                     "database is in.")
            return
        if not self._check_existing(folder):
            return
        self.store.set_mirror(folder)
        set_setting(BACKUP_SETTING, folder)
        self._refresh()
        self.win.refresh()

    def _check_existing(self, folder: str) -> bool:
        """The folder may already hold a tracker database (e.g. from another PC). Returns False to cancel."""
        target = os.path.join(folder, DB_NAME)
        if not os.path.exists(target):
            return True
        import filecmp
        if filecmp.cmp(target, self.store.path, shallow=False):
            return True
        info = db_summary(target)
        box = QMessageBox(self)
        box.setWindowTitle("Backup copy")
        box.setIcon(QMessageBox.Question)
        if info is None:
            box.setText(f"That folder already has a file named {DB_NAME}, but it isn't a tracker database.\n\n"
                        "It will be replaced by a copy of your data.")
            box.addButton("Replace it", QMessageBox.AcceptRole)
            box.addButton(QMessageBox.Cancel)
            box.exec()
            return box.buttonRole(box.clickedButton()) == QMessageBox.AcceptRole
        when = info["updated"][:16] or "unknown"
        mine = len(self.store.items)
        box.setText(f"That folder already has a tracker database:\n"
                    f"{plural(info['items'], 'item')}, last change {when}.\n\n"
                    f"This PC has {plural(mine, 'item')}. The data on this PC is the main copy, so the copy "
                    f"in that folder will be replaced to match it.")
        keep = box.addButton("Replace it with this PC's data", QMessageBox.AcceptRole)
        use = box.addButton("Use that copy here instead", QMessageBox.DestructiveRole)
        box.addButton(QMessageBox.Cancel)
        box.setDefaultButton(keep)
        box.exec()
        clicked = box.clickedButton()
        if clicked is keep:
            return True
        if clicked is use:
            r = QMessageBox.warning(
                self, "Use that copy",
                f"Replace the data on this PC with the copy from that folder ({plural(info['items'], 'item')})?\n\n"
                "Your current data is kept first in the backups folder.",
                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel)
            if r == QMessageBox.Yes:
                try:
                    self.store.restore_from(target)
                except (ValueError, OSError) as exc:
                    QMessageBox.warning(self, "Use that copy", f"Couldn't use that copy: {exc}")
                    return False
                self.win.show_toast("Data loaded from the backup copy")
                return True
        return False

    def _sync_now(self):
        if self.store.dirty:
            self.store.save()
        self.store.sync_mirror()
        self._refresh()

    def remove_folder(self):
        r = QMessageBox.question(self, "Stop using the backup copy",
                                 "Stop keeping a copy in this folder?\n\n"
                                 "The copy already there stays, but won't be updated any more.",
                                 QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel)
        if r == QMessageBox.Yes:
            self.store.set_mirror("")
            set_setting(BACKUP_SETTING, "")
            self._refresh()


# ---------------------------------------------------------------- item card
class ItemCard(QFrame):
    def __init__(self, win: "MainWindow", it: Item):
        super().__init__()
        self.win = win
        self.it = it
        self.setObjectName("Card")
        self.setProperty("pinned", it.pinned)
        self.setAttribute(Qt.WA_Hover)
        v = QVBoxLayout(self)
        v.setContentsMargins(18, 14, 14, 14)
        v.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(10)
        tt = win.store.type_of(it.type)
        top.addWidget(TypeTag(tt), 0, Qt.AlignVCenter)
        title = label(it.title)
        title.setStyleSheet(f"font-size: 11.5pt; font-weight: 600; color: {TEXT_BRIGHT};")
        title.setTextInteractionFlags(Qt.TextSelectableByMouse)
        top.addWidget(title, 1)
        if it.status == "Active":
            top.addWidget(button("Update", "Primary", lambda: win.update_progress(it.id),
                                 "Log today's progress"))
        elif it.status == "Planned":
            top.addWidget(button("Start", None, lambda: win.start(it.id), "Move to In progress"))
        else:
            done = label(f"✓  Completed {nice_date(it.completed)}")
            done.setStyleSheet(f"color: {GREEN}; font-size: 9pt;")
            top.addWidget(done)
        pin = button("", "Ghost", lambda: win.toggle_pin(it.id),
                     "Unpin" if it.pinned else "Pin to top")
        pin.setObjectName("PinOn" if it.pinned else "Pin")
        pin.setIcon(pin_icon(PIN_COLOR if it.pinned else "#6B6B6B"))
        pin.setIconSize(QSize(15, 15))
        pin.setFixedSize(30, 30)
        top.addWidget(pin)
        self.pin_btn = pin
        more = button("⋯", "Ghost", tip="More")
        more.setFixedWidth(34)
        more.setStyleSheet("QPushButton { font-size: 13pt; padding: 0 0 4px 0; }")
        more.clicked.connect(lambda: self._menu(more))
        top.addWidget(more)
        v.addLayout(top)

        bar_row = QHBoxLayout()
        bar_row.setSpacing(12)
        color = GREEN if it.status == "Completed" else tt.color
        # the bar opens the same view as Update (checklist or numbers); finished numbers items aren't editable here
        tasks = win.store.tasks_for(it.id)
        clickable = it.use_checklist or it.status != "Completed"
        bar = ProgressBar(color, item_fraction(it, tasks), clickable=clickable)
        if clickable:
            bar.setToolTip("Click to open the checklist" if it.use_checklist else "Click to update progress")
            bar.clicked.connect(lambda: win.update_progress(it.id))
        bar_row.addWidget(bar, 1)
        pct = label(f"{item_percent(it, tasks)}%")
        pct.setStyleSheet(f"color: {TEXT_BRIGHT}; font-weight: 600;")
        pct.setMinimumWidth(40)
        pct.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        bar_row.addWidget(pct)
        v.addLayout(bar_row)

        meta = [progress_text(it, tt, tasks)]
        if it.status == "Active" and it.started:
            meta.append(f"started {nice_date(it.started)}")
        elif it.status == "Planned":
            meta.append(f"added {nice_date(it.created)}")
        if it.status == "Active":
            meta.append(f"updated {nice_date(it.updated)}")
        v.addWidget(label("  ·  ".join(meta), "Small"))
        if it.notes:
            n = label(it.notes, "Small", wrap=True)
            n.setStyleSheet(f"color: #9D9D9D; font-size: 9pt; font-style: italic;")
            v.addWidget(n)

    def _menu(self, anchor: QWidget):
        w, it = self.win, self.it
        m = QMenu(self)
        if it.use_checklist:
            m.addAction("Open checklist", lambda: w.open_checklist(it.id))
        elif it.status != "Completed":
            m.addAction("Update progress…", lambda: w.update_progress(it.id))
        m.addAction("Edit…", lambda: w.edit_item(it.id))
        m.addAction("Unpin" if it.pinned else "Pin to top", lambda: w.toggle_pin(it.id))
        m.addSeparator()
        if it.status == "Active":
            m.addAction("Mark as completed", lambda: w.complete(it.id))
            m.addAction("Move to Planned", lambda: w.plan(it.id))
        elif it.status == "Planned":
            m.addAction("Start now", lambda: w.start(it.id))
            m.addAction("Mark as completed", lambda: w.complete(it.id))
        else:
            m.addAction("Reopen (move to In progress)", lambda: w.reopen(it.id))
        m.addSeparator()
        m.addAction("Delete", lambda: w.delete(it.id))
        m.exec(anchor.mapToGlobal(QPoint(0, anchor.height())))


# ---------------------------------------------------------------- habits
HABIT_COLOR = "#3794FF"
HABIT_QUICK_DAYS = (7, 21, 30, 40, 66, 100)


def day_label(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d:%a} {d.day} {d:%b}"


def long_today() -> str:
    d = date.fromisoformat(storage.today())
    return f"{d:%A}, {d.day} {d:%B}"


class CheckCircle(QPushButton):
    """The round Microsoft To Do style tick box."""

    def __init__(self, checked: bool = False, enabled: bool = True, tip: str = ""):
        super().__init__()
        self.setCheckable(True)
        self.setChecked(checked)
        self.setEnabled(enabled)
        self.setFixedSize(26, 26)
        self.setAttribute(Qt.WA_Hover)
        if enabled:
            self.setCursor(Qt.PointingHandCursor)
        if tip:
            self.setToolTip(tip)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(3.5, 3.5, self.width() - 7, self.height() - 7)
        check = QPainterPath()
        check.moveTo(r.left() + r.width() * 0.27, r.top() + r.height() * 0.52)
        check.lineTo(r.left() + r.width() * 0.44, r.top() + r.height() * 0.68)
        check.lineTo(r.left() + r.width() * 0.74, r.top() + r.height() * 0.36)
        if self.isChecked():
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(GREEN))
            p.drawEllipse(r)
            p.setPen(QPen(QColor(BG), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            p.drawPath(check)
        else:
            hover = self.underMouse() and self.isEnabled()
            pen = QPen(QColor(TEXT if hover else "#8B8B8B"), 1.6)
            if not self.isEnabled():          # not started yet (future habits)
                pen = QPen(QColor("#5A5A5A"), 1.4, Qt.DashLine)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(r)
            if hover:
                p.setPen(QPen(QColor("#8B8B8B"), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.drawPath(check)
        p.end()


def days_picker(spin: QSpinBox, parent_layout):
    """Quick buttons (7, 21, 30 ...) that set a days spin box."""
    row = QHBoxLayout()
    row.setSpacing(6)
    for n in HABIT_QUICK_DAYS:
        b = button(str(n), "Seg", lambda _=False, v=n: spin.setValue(v), f"{n} days")
        b.setProperty("days", n)
        row.addWidget(b)
    row.addStretch()
    parent_layout.addLayout(row)
    return row


class HabitDialog(QDialog):
    """Add a habit (name, how many days, start now / later) or edit one."""

    def __init__(self, win: "MainWindow", habit: Habit | None = None, planned: bool = False, title: str = ""):
        super().__init__(win)
        self.win, self.store, self.habit = win, win.store, habit
        self.completed_now = False
        self.result_habit: Habit | None = None
        self.setWindowTitle("Edit habit" if habit else "New habit")
        self.setMinimumWidth(460)
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 22, 24, 20)
        v.setSpacing(8)
        head = label("Edit habit" if habit else "A habit I want to build", "PageTitle")
        head.setStyleSheet("font-size: 15pt;")
        v.addWidget(head)
        v.addSpacing(6)

        v.addWidget(label("Habit", "Small"))
        self.title = QLineEdit(habit.title if habit else title)
        self.title.setPlaceholderText("e.g. Read 10 pages, Walk 30 minutes, Pray Tahajjud")
        v.addWidget(self.title)
        v.addSpacing(4)

        v.addWidget(label("How many days do you want to keep it up?", "Small"))
        self.days = no_arrows(QSpinBox())
        self.days.setRange(1, MAX_HABIT_DAYS)
        self.days.setSuffix(" days")
        self.days.setValue(habit.days if habit else 30)
        self.days.setMaximumWidth(140)
        v.addWidget(self.days)
        days_picker(self.days, v)

        self.when = None
        self.start = None
        if not habit:
            v.addSpacing(4)
            v.addWidget(label("When", "Small"))
            self.when = segmented(("Start today", "Plan for later"),
                                  "Plan for later" if planned else "Start today", v)
        elif habit.status != "Planned":
            v.addSpacing(4)
            v.addWidget(label("Day 1 was", "Small"))
            self.start = QDateEdit(QDate.fromString(habit.start, "yyyy-MM-dd"))
            self.start.setDisplayFormat("ddd d MMM yyyy")
            self.start.setCalendarPopup(True)
            self.start.setMaximumDate(QDate.fromString(storage.today(), "yyyy-MM-dd"))
            self.start.setMaximumWidth(200)
            v.addWidget(self.start)

        v.addSpacing(4)
        v.addWidget(label("Note (optional)", "Small"))
        self.notes = QLineEdit(habit.notes if habit else "")
        self.notes.setPlaceholderText("e.g. after Fajr, before bed")
        v.addWidget(self.notes)

        self.error = label("", None, wrap=True)
        self.error.setStyleSheet(f"color: {RED};")
        self.error.hide()
        v.addWidget(self.error)
        v.addSpacing(10)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button("Cancel", None, self.reject))
        self.ok = button("Save" if habit else "Add habit", "Primary", lambda: self._save())
        self.ok.setDefault(True)
        row.addWidget(self.ok)
        v.addLayout(row)
        self.title.setFocus()

    def _save(self):
        try:
            if self.habit:
                start = self.start.date().toString("yyyy-MM-dd") if self.start else None
                self.completed_now = self.store.update_habit(
                    self.habit.id, title=self.title.text(), days=self.days.value(),
                    notes=self.notes.text(), start=start)
                self.result_habit = self.habit
            else:
                self.result_habit = self.store.add_habit(
                    self.title.text(), self.days.value(),
                    planned=checked_text(self.when) == "Plan for later", notes=self.notes.text())
        except ValueError as exc:
            self.error.setText(str(exc))
            self.error.show()
            return
        self.accept()


class ExtendDialog(QDialog):
    """Not satisfied yet: add more days to a habit's timeline."""

    def __init__(self, win: "MainWindow", habit: Habit):
        super().__init__(win)
        self.store, self.habit = win.store, habit
        self.setWindowTitle("Extend habit")
        self.setMinimumWidth(420)
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 22, 24, 20)
        v.setSpacing(8)
        head = label(f"Extend “{habit.title}”", "PageTitle", wrap=True)
        head.setStyleSheet("font-size: 14pt;")
        v.addWidget(head)
        done = self.store.habit_done(habit)
        v.addWidget(label(f"{done} of {plural(habit.days, 'day')} done so far. "
                          "Add more days to keep building it.", "Sub", wrap=True))
        v.addSpacing(6)
        v.addWidget(label("Add more days", "Small"))
        self.more = no_arrows(QSpinBox())
        self.more.setRange(1, max(1, MAX_HABIT_DAYS - habit.days))
        self.more.setSuffix(" days")
        self.more.setValue(min(7, self.more.maximum()))
        self.more.setMaximumWidth(140)
        v.addWidget(self.more)
        days_picker(self.more, v)
        self.total = label("", "Small")
        v.addWidget(self.total)
        self.more.valueChanged.connect(self._show_total)
        self._show_total()
        v.addSpacing(10)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button("Cancel", None, self.reject))
        ok = button("Extend", "Primary", lambda: self._save())
        ok.setDefault(True)
        row.addWidget(ok)
        v.addLayout(row)
        fit_height(self)

    def _show_total(self):
        self.total.setText(f"New timeline: {plural(self.habit.days + self.more.value(), 'day')}")

    def _save(self):
        self.store.extend_habit(self.habit.id, self.more.value())
        self.accept()


class HabitDaysDialog(QDialog):
    """Every day of a habit as a square: click one to tick or untick it (also days you forgot)."""
    completed = Signal(str)
    COLS = 7

    def __init__(self, win: "MainWindow", habit: Habit):
        super().__init__(win)
        self.win, self.store, self.habit = win, win.store, habit
        self.setWindowTitle(habit.title)
        self.setMinimumWidth(500)
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 20, 24, 18)
        v.setSpacing(8)
        self.head = label(habit.title, "PageTitle", wrap=True)
        self.head.setStyleSheet("font-size: 14pt;")
        v.addWidget(self.head)
        self.bar = ProgressBar(HABIT_COLOR, 0, clickable=False)
        v.addWidget(self.bar)
        self.summary = label("", "Sub", wrap=True)
        v.addWidget(self.summary)
        v.addSpacing(4)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        self.grid = QGridLayout(inner)
        self.grid.setContentsMargins(0, 0, 6, 0)
        self.grid.setSpacing(6)
        self.scroll.setWidget(inner)
        v.addWidget(self.scroll, 1)
        self.hint = label("", "Small", wrap=True)
        v.addWidget(self.hint)
        row = QHBoxLayout()
        self.extend_btn = button("Extend timeline…", None, lambda: self._extend(),
                                 "Add more days to this habit")
        row.addWidget(self.extend_btn)
        row.addStretch()
        close = button("Close", "Primary", self.accept)
        close.setDefault(True)
        row.addWidget(close)
        v.addLayout(row)
        self.cells: dict[str, QPushButton] = {}
        self.build()

    def day_count(self) -> int:
        h, st = self.habit, self.store
        last = max([(date.fromisoformat(d) - date.fromisoformat(h.start)).days + 1
                    for d in h.done_days if d >= h.start] + [0]) if h.start else 0
        n = max(h.days, last)
        if h.status == "Active":
            n = max(n, st.habit_day(h))
        return n

    def build(self):
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w:
                w.setParent(None)
                w.deleteLater()
        self.cells = {}
        h = self.habit
        for n in range(1, self.day_count() + 1):
            iso = self.store.habit_date(h, n)
            d = date.fromisoformat(iso)
            cell = QPushButton(f"{n}\n{d.day} {d:%b}")
            cell.setObjectName("DayCell")
            cell.setFixedSize(58, 48)
            cell.setProperty("iso", iso)
            cell.clicked.connect(lambda _=False, x=iso: self.toggle(x))
            self.grid.addWidget(cell, (n - 1) // self.COLS, (n - 1) % self.COLS)
            cell.show()
            self.cells[iso] = cell
        self.update_view()
        rows = (self.day_count() + self.COLS - 1) // self.COLS
        self.scroll.setMinimumHeight(min(rows, 6) * 54)

    def update_view(self):
        h, st = self.habit, self.store
        t = storage.today()
        active = h.status == "Active"
        for iso, cell in self.cells.items():
            if iso in h.done_days:
                state = "done"
            elif iso > t:
                state = "future"
            elif iso == t:
                state = "today"
            else:
                state = "missed" if active else ""
            cell.setProperty("state", state)
            cell.setEnabled(active and iso <= t)
            cell.setCursor(Qt.PointingHandCursor if cell.isEnabled() else Qt.ArrowCursor)
            n = (date.fromisoformat(iso) - date.fromisoformat(h.start)).days + 1
            word = {"done": "done", "future": "coming up", "today": "today, not ticked yet",
                    "missed": "missed: click to tick it"}.get(state, "not ticked")
            cell.setToolTip(f"Day {n} · {day_label(iso)} · {word}")
            cell.style().unpolish(cell)
            cell.style().polish(cell)
        done = st.habit_done(h)
        self.bar.color = QColor(GREEN if h.status == "Completed" else HABIT_COLOR)
        self.bar.set_value(done / h.days if h.days else 0)
        parts = [f"{done} of {plural(h.days, 'day')} done"]
        if active:
            parts.insert(0, f"Day {st.habit_day(h)}")
            streak = st.habit_streak(h)
            if streak:
                parts.append(f"{streak}-day streak")
            missed = len(st.habit_missed(h))
            if missed:
                parts.append(f"{plural(missed, 'missed day')}")
        elif h.status == "Completed":
            parts.append(f"completed {nice_date(h.completed)}")
        self.summary.setText("  ·  ".join(parts))
        self.hint.setText("Click a day to tick or untick it, including days you forgot."
                          if active else "This habit is completed. Not satisfied? Extend the timeline "
                                         "to keep building it.")
        self.extend_btn.setText("Extend timeline…")

    def toggle(self, iso: str):
        h = self.habit
        if h.status != "Active":
            return
        if self.store.set_habit_day(h.id, iso, iso not in h.done_days):
            self.completed.emit(h.title)
        self.update_view()

    def _extend(self):
        if ExtendDialog(self.win, self.habit).exec():
            self.build()


class HabitRow(QFrame):
    def __init__(self, win: "MainWindow", h: Habit):
        super().__init__()
        self.win, self.h = win, h
        st = win.store
        self.setObjectName("HabitRow")
        self.setAttribute(Qt.WA_Hover)
        if h.status != "Planned":
            self.setCursor(Qt.PointingHandCursor)
            self.setToolTip("Click to see every day")
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 10, 12, 10)
        row.setSpacing(12)
        t = storage.today()
        done_today = t in h.done_days
        if h.status == "Active":
            self.check = CheckCircle(done_today, tip="Untick today" if done_today else "Done today")
            self.check.clicked.connect(lambda: win.toggle_habit_today(h.id))
        else:
            self.check = CheckCircle(h.status == "Completed", enabled=False)
        row.addWidget(self.check, 0, Qt.AlignVCenter)

        text = QVBoxLayout()
        text.setSpacing(1)
        title = label(h.title, "HabitTitleDone" if (h.status == "Active" and done_today) else "HabitTitle")
        if h.status == "Active" and done_today:
            f = title.font()
            f.setStrikeOut(True)
            title.setFont(f)
        text.addWidget(title)
        meta = QHBoxLayout()
        meta.setSpacing(6)
        done = st.habit_done(h)
        if h.status == "Active":
            day = st.habit_day(h)
            parts = [f"Day {day} of {h.days}" if day <= h.days else f"Day {day}",
                     f"{done} / {plural(h.days, 'day')} done"]
            streak = st.habit_streak(h)
            if streak > 1:
                parts.append(f"{streak}-day streak")
        elif h.status == "Planned":
            parts = [plural(h.days, "day"), f"added {nice_date(h.created)}"]
        else:
            parts = [f"{done} / {plural(h.days, 'day')} done", f"completed {nice_date(h.completed)}"]
        if h.notes:
            parts.append(h.notes)
        meta.addWidget(label("  ·  ".join(parts), "Small"))
        self.missed_btn = None
        missed = len(st.habit_missed(h))
        if missed:
            self.missed_btn = button(f"·  {plural(missed, 'missed day')}, tick them", "Link",
                                     lambda: win.open_habit_days(h.id), "Tick days you forgot")
            meta.addWidget(self.missed_btn)
        meta.addStretch()
        text.addLayout(meta)
        row.addLayout(text, 1)

        if h.status != "Planned":
            bar = ProgressBar(GREEN if h.status == "Completed" else HABIT_COLOR,
                              done / h.days if h.days else 0, clickable=False, thickness=5)
            bar.setFixedWidth(90)
            row.addWidget(bar, 0, Qt.AlignVCenter)
            pct = label(f"{min(100, int(done * 100 / h.days))}%", "Small")
            pct.setMinimumWidth(34)
            pct.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            row.addWidget(pct)
        if h.status == "Planned":
            row.addWidget(button("Start", None, lambda: win.start_habit(h.id), "Start building it today"))
        elif h.status == "Completed":
            row.addWidget(button("Extend…", None, lambda: win.extend_habit(h.id),
                                 "Not satisfied? Add more days"))
        more = button("⋯", "Ghost", tip="More")
        more.setFixedWidth(34)
        more.setStyleSheet("QPushButton { font-size: 13pt; padding: 0 0 4px 0; }")
        more.clicked.connect(lambda: self._menu(more))
        row.addWidget(more)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.h.status != "Planned" and self.rect().contains(e.position().toPoint()):
            self.win.open_habit_days(self.h.id)

    def _menu(self, anchor: QWidget):
        w, h = self.win, self.h
        m = QMenu(self)
        if h.status != "Planned":
            m.addAction("Open days…", lambda: w.open_habit_days(h.id))
        m.addAction("Edit…", lambda: w.edit_habit(h.id))
        m.addSeparator()
        if h.status == "Active":
            m.addAction("Extend timeline…", lambda: w.extend_habit(h.id))
            m.addAction("Mark as completed", lambda: w.complete_habit(h.id))
            m.addAction("Move to Future habits", lambda: w.plan_habit(h.id))
        elif h.status == "Planned":
            m.addAction("Start today", lambda: w.start_habit(h.id))
        else:
            m.addAction("Extend timeline…", lambda: w.extend_habit(h.id))
        m.addSeparator()
        m.addAction("Delete", lambda: w.delete_habit(h.id))
        m.exec(anchor.mapToGlobal(QPoint(0, anchor.height())))


class HabitsView(QWidget):
    """The habit pages: a centred, Microsoft To Do style list."""

    def __init__(self, win: "MainWindow"):
        super().__init__()
        self.win = win
        self.page = "H_Active"
        self.done_open = True
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        center = QHBoxLayout(inner)
        center.setContentsMargins(0, 4, 8, 12)
        center.addStretch(1)
        self.column = QWidget()
        self.column.setMaximumWidth(720)
        self.column.setMinimumWidth(420)
        self.column.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        col = QVBoxLayout(self.column)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(6)
        self.add_box = QLineEdit()
        self.add_box.setObjectName("AddHabit")
        self.add_box.returnPressed.connect(self._add_from_box)
        col.addWidget(self.add_box)
        col.addSpacing(6)
        self.list = QVBoxLayout()
        self.list.setSpacing(6)
        col.addLayout(self.list)
        col.addStretch()
        center.addWidget(self.column, 30)
        center.addStretch(1)
        self.scroll.setWidget(inner)
        outer.addWidget(self.scroll)
        self.rows: list[HabitRow] = []
        self.done_head: QPushButton | None = None

    def _add_from_box(self):
        text = self.add_box.text().strip()
        if text and self.win.add_habit(text):
            self.add_box.clear()

    def _toggle_done_group(self):
        self.done_open = not self.done_open
        self.refresh()

    def refresh(self, page: str | None = None):
        if page:
            self.page = page
        st = self.win.store
        sb = self.scroll.verticalScrollBar()
        keep = sb.value()
        fw = QApplication.focusWidget()
        if fw is not None and self.scroll.isAncestorOf(fw) and fw is not self.add_box:
            self.scroll.setFocus(Qt.OtherFocusReason)
        while self.list.count():
            w = self.list.takeAt(0).widget()
            if w:
                w.setParent(None)
                w.deleteLater()
        self.rows, self.done_head = [], None
        status = self.page[2:]
        self.add_box.setVisible(status != "Completed")
        self.add_box.setPlaceholderText("+   Add a habit you want to build" if status == "Active"
                                        else "+   Add a habit to build later")
        habits = st.habits_by(status)
        widgets: list[QWidget] = []
        if status == "Active":
            t = storage.today()
            todo = [h for h in habits if t not in h.done_days]
            done = [h for h in habits if t in h.done_days]
            widgets += [self._row(h) for h in todo]
            if done:
                self.done_head = button(f"{'▾' if self.done_open else '▸'}   Done today   {len(done)}",
                                        "GroupHead", lambda: self._toggle_done_group())
                if todo:
                    widgets.append(self._spacer(8))
                widgets.append(self.done_head)
                if self.done_open:
                    widgets += [self._row(h) for h in done]
        else:
            widgets += [self._row(h) for h in habits]
        if not habits:
            msg = {"Active": "No habits yet.\nType one above and press Enter, or click “+ New habit”.",
                   "Planned": "No future habits yet.\nAdd one above to start it later.",
                   "Completed": "No completed habits yet. Keep going, one day at a time!"}[status]
            empty = label(msg, "Sub")
            empty.setAlignment(Qt.AlignCenter)
            empty.setContentsMargins(0, 50, 0, 0)
            widgets.append(empty)
        for w in widgets:
            self.list.addWidget(w)
            w.show()
        self.list.activate()
        inner = self.scroll.widget()
        vw = self.scroll.viewport().width()
        need = max(inner.minimumSizeHint().height(), inner.heightForWidth(vw))
        inner.setMinimumHeight(need)
        inner.resize(vw, max(self.scroll.viewport().height(), need))
        sb.setValue(min(keep, sb.maximum()))

    def _row(self, h: Habit) -> HabitRow:
        r = HabitRow(self.win, h)
        self.rows.append(r)
        return r

    @staticmethod
    def _spacer(hgt: int) -> QWidget:
        w = QWidget()
        w.setFixedHeight(hgt)
        return w


# ---------------------------------------------------------------- main window
PAGES = (("Active", "In progress"), ("Planned", "Planned"), ("Completed", "Completed"))
SUBTITLES = {
    "Active": "Update daily. Click a progress bar to update it.",
    "Planned": "Future books, courses and projects.",
    "Completed": "Everything you've finished.",
}
HABIT_PAGES = (("H_Active", "Habit I Want To Build"), ("H_Planned", "Future habits"),
               ("H_Completed", "Completed habits"))
HABIT_SUBTITLES = {
    "H_Planned": "Habits you want to start building later.",
    "H_Completed": "Habits you've built. Not satisfied with one? Extend its timeline.",
}


class MainWindow(QMainWindow):
    def __init__(self, store: Store):
        super().__init__()
        self.store = store
        self.page = "Active"
        self.filter = "All"
        self.setWindowTitle("Personal Tracker")
        self.setWindowIcon(app_icon())
        self.resize(1080, 720)
        self.setMinimumSize(820, 540)

        root = QWidget()
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        self.setCentralWidget(root)

        # ---- sidebar
        side = QFrame()
        side.setObjectName("Sidebar")
        side.setFixedWidth(230)
        s = QVBoxLayout(side)
        s.setContentsMargins(14, 20, 14, 16)
        s.setSpacing(4)
        brand = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(app_icon().pixmap(22, 22))
        brand.addWidget(logo)
        brand.addWidget(label("Tracker", "AppName"), 1)
        s.addLayout(brand)
        s.addSpacing(22)
        s.addWidget(label("  LIBRARY", "SideHead"))
        s.addSpacing(4)
        self.nav = {}
        self.nav_group = QButtonGroup(self)
        for key, name in PAGES:
            b = button(name, "Nav", lambda _=False, k=key: self.show_page(k))
            b.setCheckable(True)
            self.nav_group.addButton(b)
            self.nav[key] = b
            s.addWidget(b)
        s.addSpacing(18)
        s.addWidget(label("  HABITS", "SideHead"))
        s.addSpacing(4)
        for key, name in HABIT_PAGES:
            b = button(name, "Nav", lambda _=False, k=key: self.show_page(k))
            b.setCheckable(True)
            self.nav_group.addButton(b)
            self.nav[key] = b
            s.addWidget(b)
        s.addStretch()
        self.settings_btn = button("Settings", "Nav", self.open_settings,
                                   "Backup folder (Google Drive), open at Windows start, data folder")
        self.settings_btn.setIcon(gear_icon("#C5C5C5"))
        self.settings_btn.setIconSize(QSize(16, 16))
        s.addWidget(self.settings_btn)
        s.addSpacing(8)
        self.status = label("", "Status", wrap=True)
        s.addWidget(self.status)
        h.addWidget(side)

        # ---- content
        content = QWidget()
        content.setObjectName("Content")
        c = QVBoxLayout(content)
        c.setContentsMargins(36, 28, 36, 20)
        c.setSpacing(14)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        self.page_title = label("", "PageTitle")
        self.page_sub = label("", "Sub")
        titles.addWidget(self.page_title)
        titles.addWidget(self.page_sub)
        header.addLayout(titles, 1)
        self.add_btn = button("+  New", "Primary", lambda: self.add_item(),
                              "Add a project, book, course, surah or show (Ctrl+N)")
        header.addWidget(self.add_btn, 0, Qt.AlignTop)
        c.addLayout(header)

        # library pages (items) and habit pages share the header; the rest is swapped
        self.stack = QStackedWidget()
        library = QWidget()
        lib = QVBoxLayout(library)
        lib.setContentsMargins(0, 0, 0, 0)
        lib.setSpacing(14)
        self.stack.addWidget(library)
        self.habits_view = HabitsView(self)
        self.stack.addWidget(self.habits_view)
        c.addWidget(self.stack, 1)

        self.tiles_row = QHBoxLayout()
        self.tiles_row.setSpacing(12)
        self.tiles = {}
        for key, cap in (("active", "In progress"), ("pages_week", "Pages read this week"),
                         ("completed_year", "Completed this year")):
            tile = QFrame()
            tile.setObjectName("Tile")
            tv = QVBoxLayout(tile)
            tv.setContentsMargins(16, 12, 16, 12)
            tv.setSpacing(0)
            val = label("0", "TileValue")
            cap_lbl = label(cap, "Small")
            tv.addWidget(val)
            tv.addWidget(cap_lbl)
            self.tiles[key] = (val, cap_lbl)
            self.tiles_row.addWidget(tile)
        lib.addLayout(self.tiles_row)

        frow = QHBoxLayout()
        frow.setSpacing(6)
        # "All" + one button per track type that has items (rebuilt in refresh when types change)
        self.filter_box = QWidget()
        self.filter_row = QHBoxLayout(self.filter_box)
        self.filter_row.setContentsMargins(0, 0, 0, 0)
        self.filter_row.setSpacing(6)
        self.filter_group = QButtonGroup(self)
        self._filter_sig = None
        frow.addWidget(self.filter_box)
        frow.addStretch()
        self.count_lbl = label("", "Small")
        frow.addWidget(self.count_lbl)
        lib.addLayout(frow)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        self.list = QVBoxLayout(inner)
        self.list.setContentsMargins(0, 0, 8, 8)
        self.list.setSpacing(10)
        self.list.addStretch()
        self.scroll.setWidget(inner)
        lib.addWidget(self.scroll, 1)
        h.addWidget(content, 1)

        self.toast = QLabel(content)
        self.toast.setObjectName("Toast")
        self.toast.hide()
        self.toast_timer = QTimer(self)
        self.toast_timer.setSingleShot(True)
        self.toast_timer.timeout.connect(self.toast.hide)

        new_act = QAction(self)
        new_act.setShortcut("Ctrl+N")
        new_act.triggered.connect(lambda: self.add_item())
        self.addAction(new_act)

        # retry saving / updating the backup copy (e.g. Google Drive not ready yet at sign-in)
        self.retry = QTimer(self)
        self.retry.timeout.connect(self._retry_save)
        self.retry.start(3000)
        # a new day: habits start unticked again
        self.day = storage.today()
        self.day_timer = QTimer(self)
        self.day_timer.timeout.connect(self._check_new_day)
        self.day_timer.start(30000)

        self.show_page("Active")
        if store.load_warning:
            QTimer.singleShot(200, lambda: QMessageBox.warning(self, "Data file", store.load_warning))
        elif store.load_note:
            QTimer.singleShot(200, lambda: QMessageBox.information(self, "Database", store.load_note))

    # ------------------------------------------------------------ rendering
    def is_habit_page(self) -> bool:
        return self.page.startswith("H_")

    def show_page(self, key: str):
        self.page = key
        self.nav[key].setChecked(True)
        self.refresh()
        self.scroll.verticalScrollBar().setValue(0)
        self.habits_view.scroll.verticalScrollBar().setValue(0)

    def _check_new_day(self):
        if storage.today() != self.day:
            self.day = storage.today()
            self.refresh()

    def set_filter(self, f: str):
        """f: "All", or a track type's key or name."""
        if f != "All":
            low = f.lower()
            t = next((t for t in self.store.types if low in (t.key.lower(), t.name.lower())), None)
            f = t.key if t else "All"
        self.filter = f
        self.refresh()
        self.scroll.verticalScrollBar().setValue(0)

    def refresh(self):
        st = self.store
        for key, name in PAGES:
            self.nav[key].setText(f"{name}   {st.count(key)}" if st.count(key) else name)
        for key, name in HABIT_PAGES:
            n = st.habit_count(key[2:])
            self.nav[key].setText(f"{name}   {n}" if n else name)
        if self.is_habit_page():
            self._refresh_habits()
            return
        self.stack.setCurrentIndex(0)
        title = dict(PAGES)[self.page]
        self.page_title.setText(title)
        self.page_sub.setText(SUBTITLES[self.page])
        self.add_btn.setText("+  Plan new" if self.page == "Planned" else "+  New")

        stats = st.stats()
        self.tiles["active"][0].setText(str(stats["active"]))
        self.tiles["pages_week"][0].setText(str(stats["pages_week"]))
        self.tiles["pages_week"][1].setText(
            f"Pages read this week  ·  {stats['pages_today']} today")
        self.tiles["completed_year"][0].setText(str(stats["completed_year"]))
        self.tiles["completed_year"][1].setText(f"Completed in {stats['year']}")

        if self.filter != "All" and not any(t.key == self.filter for t in st.types):
            self.filter = "All"                     # its type was deleted
        self._build_filters()
        type_ = None if self.filter == "All" else self.filter
        items = st.items_by(self.page, type_)
        # Keep the list where it was. If a card's button has keyboard focus (e.g. the Update button that
        # opened a dialog), deleting it makes Qt hand focus to another card and scroll to it: move focus
        # out of the list first, and put the scroll position back afterwards.
        sb = self.scroll.verticalScrollBar()
        keep = sb.value()
        fw = QApplication.focusWidget()
        if fw is not None and self.scroll.isAncestorOf(fw):
            self.scroll.setFocus(Qt.OtherFocusReason)
        while self.list.count() > 1:
            w = self.list.takeAt(0).widget()
            if w:
                w.setParent(None)
                w.deleteLater()
        if not items:
            msg = {"Active": "Nothing in progress yet.\nClick “+ New” to add something to track.",
                   "Planned": "No future plans yet.\nClick “+ Plan new” to add one.",
                   "Completed": "Nothing completed yet. You'll get there!"}[self.page]
            empty = label(msg, "Sub")
            empty.setAlignment(Qt.AlignCenter)
            empty.setContentsMargins(0, 60, 0, 0)
            self.list.insertWidget(0, empty)
            empty.show()
        for i, it in enumerate(items):
            card = ItemCard(self, it)
            self.list.insertWidget(i, card)
            card.show()   # new children are hidden until shown; hidden ones get no height
        self.count_lbl.setText(f"{len(items)} item{'s' if len(items) != 1 else ''}")
        self._update_status()
        # lay the new cards out now; otherwise they're briefly squashed into the old height
        self.list.activate()
        inner = self.scroll.widget()
        vw = self.scroll.viewport().width()
        need = max(inner.minimumSizeHint().height(), inner.heightForWidth(vw))
        inner.setMinimumHeight(need)   # the scroll area always honours an explicit minimum
        inner.resize(vw, max(self.scroll.viewport().height(), need))
        sb.setValue(min(keep, sb.maximum()))

    def _refresh_habits(self):
        st = self.store
        self.stack.setCurrentIndex(1)
        self.page_title.setText(dict(HABIT_PAGES)[self.page])
        if self.page == "H_Active":
            active = st.habits_by("Active")
            t = storage.today()
            done = sum(1 for h in active if t in h.done_days)
            self.page_sub.setText(f"{long_today()}  ·  {done} of {len(active)} done today" if active
                                  else f"{long_today()}  ·  Build a habit one day at a time.")
        else:
            self.page_sub.setText(HABIT_SUBTITLES[self.page])
        self.add_btn.setText("+  Plan habit" if self.page == "H_Planned" else "+  New habit")
        self.add_btn.setVisible(True)
        self.habits_view.refresh(self.page)
        self._update_status()

    def _build_filters(self):
        used = {i.type for i in self.store.items}
        shown = [t for t in self.store.types if t.key in used or t.key == self.filter]
        sig = tuple((t.key, t.name) for t in shown) + (self.filter,)
        if sig == self._filter_sig:
            return
        self._filter_sig = sig
        for b in self.filter_group.buttons():
            self.filter_group.removeButton(b)
            b.setParent(None)
            b.deleteLater()
        for key, name in [("All", "All")] + [(t.key, t.name) for t in shown]:
            b = button(name, "Seg", lambda _=False, k=key: self.set_filter(k))
            b.setProperty("key", key)
            b.setCheckable(True)
            b.setChecked(key == self.filter)
            self.filter_group.addButton(b)
            self.filter_row.addWidget(b)
            b.show()

    def _update_status(self):
        st = self.store
        if st.save_error:
            self.status.setObjectName("StatusWarn")
            self.status.setText("⚠  " + st.save_error)
        elif st.mirror_error:
            self.status.setObjectName("StatusWarn")
            self.status.setText(f"Saved on this PC.\n⚠  Backup copy not updated: {st.mirror_error}. "
                                "Retrying automatically.")
        else:
            self.status.setObjectName("Status")
            self.status.setText("All changes saved" + ("\nBackup copy up to date" if st.mirror_dir else ""))
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def open_settings(self):
        SettingsDialog(self).exec()
        self._update_status()

    def _retry_save(self):
        st = self.store
        before = (st.save_error, st.mirror_error)
        if st.dirty:
            st.save()
        elif st.mirror_pending:
            st.sync_mirror()
        if (st.save_error, st.mirror_error) != before:
            self._update_status()

    def show_toast(self, text: str):
        self.toast.setText(text)
        self.toast.adjustSize()
        parent = self.toast.parentWidget()
        self.toast.move((parent.width() - self.toast.width()) // 2, parent.height() - self.toast.height() - 24)
        self.toast.raise_()
        self.toast.show()
        self.toast_timer.start(3200)

    def _celebrate(self, title: str):
        self.show_toast(f"🎉  “{title}” completed. Moved to Completed.")

    # ------------------------------------------------------------ actions
    def add_item(self):
        if self.is_habit_page():
            self.add_habit()
            return
        d = ItemDialog(self, self.store, status="Planned" if self.page == "Planned" else "Active")
        if d.exec():
            it = d.item
            if d.completed_now:
                self._celebrate(it.title)
            elif it.status != self.page and self.page != "Completed":
                self.show_toast(f"Added to {dict(PAGES)[it.status]}")
            self.refresh()
            if it.use_checklist:       # checklist mode: add the steps right away
                self.open_checklist(it.id)

    def edit_item(self, item_id: str):
        it = self.store.get(item_id)
        if not it:
            return
        d = ItemDialog(self, self.store, it)
        if d.exec():
            if d.completed_now:
                self._celebrate(it.title)
            self.refresh()

    def update_progress(self, item_id: str):
        """Update / progress bar: opens the checklist or the numbers dialog, per the item's mode."""
        it = self.store.get(item_id)
        if not it:
            return
        if it.use_checklist:
            self.open_checklist(item_id)
            return
        d = UpdateDialog(self, self.store, it)
        d.exec()
        if d.completed_now:
            self._celebrate(it.title)
        self.refresh()

    def open_checklist(self, item_id: str):
        it = self.store.get(item_id)
        if not it:
            return
        d = ChecklistDialog(self, self.store, it)
        d.completed.connect(self._celebrate)
        d.exec()
        self.refresh()

    def toggle_pin(self, item_id):
        it = self.store.get(item_id)
        if not it:
            return
        self.store.set_pinned(item_id, not it.pinned)
        self.show_toast("Pinned to top" if it.pinned else "Unpinned")
        self.refresh()

    def start(self, item_id):
        self.store.start_item(item_id)
        self.show_toast("Moved to In progress")
        self.refresh()

    def plan(self, item_id):
        self.store.plan_item(item_id)
        self.show_toast("Moved to Planned")
        self.refresh()

    def complete(self, item_id):
        it = self.store.get(item_id)
        self.store.complete_item(item_id)
        self._celebrate(it.title)
        self.refresh()

    def reopen(self, item_id):
        self.store.reopen_item(item_id)
        self.show_toast("Moved back to In progress")
        self.refresh()

    def delete(self, item_id):
        it = self.store.get(item_id)
        if not it:
            return
        r = QMessageBox.question(self, "Delete",
                                 f"Delete “{it.title}” and its checklist?\n"
                                 f"Its past progress stays in the history.",
                                 QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel)
        if r == QMessageBox.Yes:
            self.store.delete_item(item_id)
            self.refresh()

    # ------------------------------------------------------------ habit actions
    def _habit_done(self, title: str):
        self.show_toast(f"🎉  “{title}”: habit built! Moved to Completed habits.")

    def add_habit(self, title: str = "") -> bool:
        d = HabitDialog(self, planned=self.page == "H_Planned", title=title)
        if not d.exec():
            return False
        h = d.result_habit
        if h.status == "Planned" and self.page != "H_Planned":
            self.show_toast("Added to Future habits")
        elif h.status == "Active" and self.page != "H_Active":
            self.show_toast("Added to Habit I Want To Build")
        self.refresh()
        return True

    def edit_habit(self, habit_id: str):
        h = self.store.habit(habit_id)
        if not h:
            return
        before = h.status
        d = HabitDialog(self, h)
        if d.exec():
            if d.completed_now:
                self._habit_done(h.title)
            elif before == "Completed" and h.status == "Active":
                self.show_toast("Moved back to Habit I Want To Build")
            self.refresh()

    def toggle_habit_today(self, habit_id: str):
        h = self.store.habit(habit_id)
        if not h or h.status != "Active":
            return
        t = storage.today()
        if self.store.set_habit_day(habit_id, t, t not in h.done_days):
            self._habit_done(h.title)
        self.refresh()

    def open_habit_days(self, habit_id: str):
        h = self.store.habit(habit_id)
        if not h or h.status == "Planned":
            return
        d = HabitDaysDialog(self, h)
        d.completed.connect(self._habit_done)
        d.exec()
        self.refresh()

    def extend_habit(self, habit_id: str):
        h = self.store.habit(habit_id)
        if not h:
            return
        was = h.status
        if ExtendDialog(self, h).exec():
            self.show_toast(f"Extended to {plural(h.days, 'day')}"
                            + ("  ·  back in Habit I Want To Build" if was == "Completed" else ""))
            self.refresh()

    def start_habit(self, habit_id: str):
        self.store.start_habit(habit_id)
        self.show_toast("Started today. Moved to Habit I Want To Build")
        self.refresh()

    def plan_habit(self, habit_id: str):
        self.store.plan_habit(habit_id)
        self.show_toast("Moved to Future habits")
        self.refresh()

    def complete_habit(self, habit_id: str):
        h = self.store.habit(habit_id)
        if not h:
            return
        self.store.complete_habit(habit_id)
        self._habit_done(h.title)
        self.refresh()

    def delete_habit(self, habit_id: str):
        h = self.store.habit(habit_id)
        if not h:
            return
        r = QMessageBox.question(self, "Delete habit",
                                 f"Delete the habit “{h.title}” and all its ticked days?",
                                 QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel)
        if r == QMessageBox.Yes:
            self.store.delete_habit(habit_id)
            self.refresh()

    def closeEvent(self, e):
        if not self.store.dirty and self.store.mirror_pending:
            self.store.sync_mirror()      # last try; otherwise it's done at the next start
        while self.store.dirty and not self.store.save():
            r = QMessageBox.warning(
                self, "Not saved",
                self.store.save_error + "\n\nRetry, or quit without saving the latest change?",
                QMessageBox.Retry | QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Retry)
            if r == QMessageBox.Discard:
                break
            if r == QMessageBox.Cancel:
                e.ignore()
                return
        e.accept()


# ---------------------------------------------------------------- Windows integration
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_KEY = r"Software\PersonalTracker"
RUN_NAME = "PersonalTracker"
BACKUP_SETTING = "BackupFolder"     # folder for the identical backup copy (e.g. Google Drive)
WINDOW_TITLE = "Personal Tracker"
_mutex = None  # keeps the single-instance lock alive


def startup_command() -> str:
    """The command Windows runs at sign-in: the exe, or pythonw + main.py from source."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return f'"{pyw}" "{os.path.abspath(__file__)}"'


def autostart_enabled() -> bool:
    if sys.platform != "win32":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, RUN_NAME)
            return True
    except OSError:
        return False


def set_autostart(on: bool) -> bool:
    """Add/remove the app from Windows startup and remember the choice. Returns success."""
    if sys.platform != "win32":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if on:
                winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, startup_command())
            else:
                try:
                    winreg.DeleteValue(k, RUN_NAME)
                except FileNotFoundError:
                    pass
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, APP_KEY) as k:
            winreg.SetValueEx(k, "AutostartChoice", 0, winreg.REG_DWORD, int(on))
        return True
    except OSError:
        return False


def init_autostart():
    """First run: turn startup on. Later runs: keep the user's choice and fix the path
    if the exe was moved."""
    if sys.platform != "win32":
        return
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, APP_KEY) as k:
            choice = winreg.QueryValueEx(k, "AutostartChoice")[0]
    except OSError:
        choice = None
    if choice is None or choice:
        current = None
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
                current = winreg.QueryValueEx(k, RUN_NAME)[0]
        except OSError:
            pass
        if current != startup_command():
            set_autostart(True)


def already_running() -> bool:
    """Only one copy may run (two would overwrite each other's Excel saves).
    If one is open, bring it to the front and return True."""
    global _mutex
    if sys.platform != "win32":
        return False
    import ctypes
    k32, u32 = ctypes.windll.kernel32, ctypes.windll.user32
    k32.SetLastError(0)
    _mutex = k32.CreateMutexW(None, False, "PersonalTracker.SingleInstance")
    if k32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        hwnd = u32.FindWindowW(None, WINDOW_TITLE)
        if hwnd:
            u32.ShowWindow(hwnd, 9)  # SW_RESTORE
            u32.SetForegroundWindow(hwnd)
        return True
    return False


def apply_theme(app: QApplication):
    from PySide6.QtGui import QPalette
    app.setStyle("Fusion")
    pal = app.palette()
    for role, col in ((QPalette.Window, SIDEBAR), (QPalette.Base, INPUT), (QPalette.Text, TEXT),
                      (QPalette.WindowText, TEXT), (QPalette.ButtonText, TEXT), (QPalette.Button, INPUT),
                      (QPalette.PlaceholderText, "#6E6E6E"), (QPalette.Highlight, "#264F78"),
                      (QPalette.HighlightedText, "#FFFFFF"), (QPalette.ToolTipBase, SIDEBAR),
                      (QPalette.ToolTipText, TEXT)):
        pal.setColor(role, QColor(col))
    app.setPalette(pal)
    app.setStyleSheet(STYLE)
    app.setWindowIcon(app_icon())


def get_setting(name: str, default: str = "") -> str:
    if sys.platform != "win32":
        return default
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, APP_KEY) as k:
            return str(winreg.QueryValueEx(k, name)[0])
    except OSError:
        return default


def set_setting(name: str, value: str) -> bool:
    if sys.platform != "win32":
        return False
    import winreg
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, APP_KEY) as k:
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, value)
        return True
    except OSError:
        return False


def main():
    if sys.platform == "win32":
        try:  # own taskbar icon instead of the python one
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("personal.tracker")
        except Exception:
            pass
    if already_running():
        return
    init_autostart()
    app = QApplication(sys.argv)
    apply_theme(app)
    try:
        store = Store(DATA_FILE, get_setting(BACKUP_SETTING))
    except Exception as exc:   # e.g. the one-time Excel import failed: the Excel file is left untouched
        QMessageBox.critical(None, "Personal Tracker", f"Couldn't open your data:\n{exc}")
        return
    win = MainWindow(store)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
