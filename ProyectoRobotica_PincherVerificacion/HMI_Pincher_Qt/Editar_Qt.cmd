@echo off
setlocal
cd /d "%~dp0"
python -c "import PySide6, subprocess; from pathlib import Path; subprocess.Popen([str(Path(PySide6.__file__).with_name('designer.exe')), str(Path('CeldaPVC.ui').resolve())])"
if errorlevel 1 pause
