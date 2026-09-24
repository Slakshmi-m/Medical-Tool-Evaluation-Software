@echo off
REM Baut EINE einzelne, portable VR-Bewertung.exe.
REM Doppelklick genuegt. Ergebnis: dist_onefile\VR-Bewertung.exe
REM Einmalig vorher: siehe README.md in diesem Ordner (.venv anlegen).
REM Alle Bundling-Optionen (Name, --paths, --add-data, onefile) stehen im
REM VR-Bewertung.spec - dieses Skript ruft nur den Spec-Build auf.
cd /d "%~dp0"
.venv\Scripts\pyinstaller.exe --noconfirm --distpath dist_onefile --workpath build_onefile VR-Bewertung.spec
echo.
if errorlevel 1 (
  echo Build fehlgeschlagen.
) else (
  echo Build fertig: dist_onefile\VR-Bewertung.exe
  copy /Y "dist_onefile\VR-Bewertung.exe" "..\..\VR-Bewertung.exe" >nul
  echo Kopie abgelegt in der Repo-Wurzel: VR-Bewertung.exe
)
pause
