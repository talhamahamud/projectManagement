"""Tests the 'Open when Windows starts' feature. Run: python tests/test_autostart.py
NOTE: this writes the REAL HKCU Run key. It restores the previous value at the end."""
import os, sys, tempfile, winreg
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtWidgets import QApplication
import main as M
from storage import Store

def run_value():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, M.RUN_KEY) as k:
            return winreg.QueryValueEx(k, M.RUN_NAME)[0]
    except OSError:
        return None

def choice_value():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, M.APP_KEY) as k:
            return winreg.QueryValueEx(k, "AutostartChoice")[0]
    except OSError:
        return None

saved_run, saved_choice = run_value(), choice_value()
app = QApplication(sys.argv); M.apply_theme(app)
win = M.MainWindow(Store(os.path.join(tempfile.mkdtemp(), "t.db")))
win.show(); app.processEvents()
d = M.SettingsDialog(win)                        # the option lives in Settings (gear button)
d.autostart.setChecked(True); app.processEvents(); assert M.autostart_enabled()
d.autostart.setChecked(False); app.processEvents()
assert run_value() is None and not M.autostart_enabled() and win.toast.text().startswith("Won't")
d.autostart.setChecked(True); app.processEvents()
assert run_value() == M.startup_command() and "pythonw.exe" in run_value()
assert M.autostart_enabled()
# a moved exe / changed command gets corrected on next launch
with winreg.OpenKey(winreg.HKEY_CURRENT_USER, M.RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
    winreg.SetValueEx(k, M.RUN_NAME, 0, winreg.REG_SZ, '"C:\\old\\Tracker.exe"')
M.init_autostart(); assert run_value() == M.startup_command()
# user's 'off' choice is respected by init
M.set_autostart(False); M.init_autostart(); assert run_value() is None
# restore the user's original setting
M.set_autostart(saved_run is not None if saved_choice is None else bool(saved_choice))
if saved_run:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, M.RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, M.RUN_NAME, 0, winreg.REG_SZ, saved_run)
print("autostart checks passed:", run_value())

