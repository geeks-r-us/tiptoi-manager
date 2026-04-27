# Native Executables bauen

Die Anwendung wird mit PyInstaller als natives Artefakt gebaut. PyInstaller erstellt keine
verlässlichen Cross-Builds, deshalb muss der Build auf jeder Zielplattform separat laufen:
einmal unter Linux, einmal unter macOS und einmal unter Windows.

## Voraussetzungen

Python 3.12 oder neuer muss installiert sein. Danach im Repository:

```bash
python -m pip install -e ".[dev]"
```

Unter Linux kann die optionale udev-Erkennung mit eingebaut werden:

```bash
python -m pip install -e ".[dev,linux]"
```

## Build starten

Der gleiche Build-Wrapper funktioniert auf allen Plattformen:

```bash
python packaging/build_executable.py
```

Der Wrapper ruft intern PyInstaller mit `packaging/tiptoi-manager.spec` auf und schreibt die
Ausgabe in `dist/<plattform>/`.

## Artefakte starten

Linux:

```bash
./dist/linux/tiptoi-manager/tiptoi-manager
```

macOS:

```bash
open dist/macos/tiptoi-manager.app
```

Windows PowerShell:

```powershell
.\dist\windows\tiptoi-manager\tiptoi-manager.exe
```

## Portable Datenablage

Die gebauten Executables akzeptieren dieselben Argumente wie der Entwicklungsstart. Für eine
portable Datenablage:

Linux:

```bash
./dist/linux/tiptoi-manager/tiptoi-manager --data-dir ./local-data
```

macOS:

```bash
open dist/macos/tiptoi-manager.app --args --data-dir ./local-data
```

Windows PowerShell:

```powershell
.\dist\windows\tiptoi-manager\tiptoi-manager.exe --data-dir .\local-data
```

## Direkter PyInstaller-Aufruf

Falls der Wrapper nicht verwendet werden soll:

```bash
python -m PyInstaller --noconfirm --clean packaging/tiptoi-manager.spec
```

Der Wrapper ist bevorzugt, weil er die Ausgabe nach Plattform trennt und alte Build-Artefakte
vorher bereinigt.
