@echo off
rem Rebuilds Tracker.exe from main.py. Your data\ folder is not touched.
cd /d "%~dp0"
python -m PyInstaller --noconfirm --clean --onefile --windowed --name Tracker ^
  --icon "%~dp0icon.ico" --workpath build --specpath build --distpath . ^
  --exclude-module tkinter --exclude-module PySide6.QtNetwork --exclude-module PySide6.QtQml ^
  --exclude-module PySide6.QtQuick --exclude-module PySide6.QtWebEngineCore ^
  --exclude-module PySide6.QtMultimedia --exclude-module PySide6.QtPdf --exclude-module PySide6.QtSql ^
  --exclude-module PySide6.QtOpenGL --exclude-module PySide6.QtSvg --exclude-module PySide6.QtTest ^
  main.py
rmdir /s /q build
echo.
echo Done: Tracker.exe
pause
