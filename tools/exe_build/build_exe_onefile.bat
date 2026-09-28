@echo off
REM Baut EINE einzelne, portable VR-Bewertung.exe (--onefile).
REM Doppelklick genuegt. Ergebnis: dist_onefile\VR-Bewertung.exe
REM Einmalig vorher: siehe README.md in diesem Ordner (.venv anlegen).
cd /d "%~dp0"
.venv\Scripts\pyinstaller.exe --noconfirm --onefile --name VR-Bewertung --distpath dist_onefile --workpath build_onefile --paths ..\.. --add-data "..\..\app\templates;app\templates" launcher.py
echo.
if errorlevel 1 (
  echo Build fehlgeschlagen.
) else (
  echo Build fertig: dist_onefile\VR-Bewertung.exe
  copy /Y "dist_onefile\VR-Bewertung.exe" "..\..\VR-Bewertung.exe" >nul
  echo Kopie abgelegt in der Repo-Wurzel: VR-Bewertung.exe
)
pause
