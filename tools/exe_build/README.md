# exe_build — build a standalone `VR-Bewertung.exe`

Packs the Flask app into a Windows executable so UKK staff can run the tool by
double-clicking, with no Python installation. `launcher.py` picks a free port,
serves the app with waitress and opens the browser.

**Windows only** — PyInstaller does not cross-compile.

## One-time setup

```
py -m venv .venv
.venv\Scripts\pip install -r ..\..\requirements.txt -r requirements.txt
```

## Build

Double-click `build_exe_onefile.bat`. Result: `dist_onefile\VR-Bewertung.exe`,
also copied to the repo root. Both are ignored by git, as are `.venv\` and the
`build_onefile\` work directory.

**If the .exe fails to start on a locked-down UKK machine:** a `--onefile` build
unpacks itself into `%TEMP%` on every launch, which some policies block. The fix
is a `--onedir` build — same command with `--onedir` instead of
`--onefile --distpath dist_onefile --workpath build_onefile`. That produces a
folder that has to be copied as a whole, but starts faster and touches no temp
directory. Not scripted here because it has not been needed yet.
