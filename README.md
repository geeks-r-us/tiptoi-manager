# tiptoi Manager Cross-Platform

Desktop-Anwendung zur Verwaltung von tiptoi-Audiodateien unter Linux, Windows und macOS.

## Rechtlicher Hinweis

Dieses Projekt ist ein unabhängiges Open-Source-Projekt und steht in keiner Beziehung zur
Ravensburger Verlag GmbH oder anderen Unternehmen der Ravensburger-Gruppe. Es ist weder von
Ravensburger entwickelt, geprüft, unterstützt, autorisiert noch gesponsert.

tiptoi, Ravensburger und zugehörige Produktnamen, Marken und Logos sind Eigentum der jeweiligen
Rechteinhaber. Sie werden hier ausschließlich beschreibend verwendet, um die Kompatibilität der
Anwendung mit entsprechenden Audiodateien und Geräten zu benennen.

## Status

Version 1.0.0 ist als erster stabiler Stand für GitHub-Releases vorbereitet.

- Katalogimport aus Ravensburger-Service-Seiten mit `.gme`-Links
- lokale SQLite-Metadatenbank
- Downloadverwaltung mit atomarem Speichern
- Bibliotheksansicht für lokale Downloads
- Geräteerkennung über plattformspezifische Adapter
- manuelle Zielpfadauswahl
- Stiftinventar für `.gme`-Dateien
- Sync-Vorschläge für Installation und Ersetzung
- sichere Prüfung von Schreibbarkeit und freiem Speicher
- bewusst kein automatisches Löschen unbekannter Dateien
- Sonderregel für Wissen & Quizzen mit automatischem Download und Upload von `WissenManage.gme`

Nicht enthalten sind Firmware-Updates, Login-/Lizenzverwaltung, Cloud-Sync und proprietäre
USB-Protokolle.

## Installation für Entwicklung

```bash
python -m pip install -e ".[dev]"
```

Alternativ mit `requirements.txt`:

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Unter Linux kann optional die udev-Erkennung installiert werden:

```bash
python -m pip install -e ".[dev,linux]"
```

## Start

```bash
tiptoi-manager
```

Nur Pfade und Datenbank initialisieren:

```bash
tiptoi-manager --no-gui
```

Portabler Lauf mit Daten unter einem frei gewählten Ordner:

```bash
tiptoi-manager --data-dir ./local-data
```

## Tests

```bash
python -m pytest
```

Ohne installierte Dev-Abhängigkeiten:

```bash
PYTHONPATH=src python -m unittest discover -s tests
```

## Architektur

```text
src/tiptoi_manager/
  app.py
  core/
    catalog_service.py
    download_service.py
    library_service.py
    rules_engine.py
    sync_service.py
  infra/
    http_client.py
    ravensburger_parser.py
    sqlite_repo.py
  platform/
    app_paths.py
    device_locator.py
    linux/
    windows/
    macos/
  ui/
    main_window.py
app/
  tiptoi_manager.py
tests/
docs/
packaging/
```

Der Core kennt keine Qt- oder Betriebssystem-APIs. Plattformunterschiede sind in
`tiptoi_manager.platform` gekapselt, die GUI spricht nur Services und Adapter an.

## Katalogquelle

Standardmäßig nutzt die Anwendung die Ravensburger-API:

```text
https://ttapiv2.ravensburger.com/api/v2/catalog/de_DE
```

Eine andere Katalogsprache kann beim Start gesetzt werden:

```bash
tiptoi-manager --catalog-language en_GB
```

Der alte HTML-Import bleibt als Fallback verfügbar:

```bash
tiptoi-manager --catalog-mode html --source-url "https://service.ravensburger.de/..."
```

Die API nutzt den öffentlichen tiptoi-Manager-v2 OAuth-Client. Für eigene Deployments können
die Zugangsdaten und Endpunkte überschrieben werden:

```bash
RAVENSBURGER_CLIENT_ID=... \
RAVENSBURGER_CLIENT_SECRET=... \
RAVENSBURGER_OAUTH_URL=https://oauth.ravensburger.com/oauth/token \
RAVENSBURGER_CATALOG_API_URL=https://ttapiv2.ravensburger.com/api/v2/catalog \
tiptoi-manager
```

## Build

Für native Artefakte wird PyInstaller genutzt. Der Build muss auf der jeweiligen Zielplattform
laufen, also je einmal unter Linux, macOS und Windows:

```bash
python -m pip install -e ".[dev]"
python packaging/build_executable.py
```

Die startbaren Artefakte landen unter `dist/<plattform>/`, zum Beispiel:

- Linux: `dist/linux/tiptoi-manager/tiptoi-manager`
- macOS: `dist/macos/tiptoi-manager.app`
- Windows: `dist/windows/tiptoi-manager/tiptoi-manager.exe`

Details stehen in `docs/build_executables.md`.

## GitHub Release

Releases werden über Git-Tags im Format `v1.0.0` gebaut. Der Workflow erstellt Tests,
Python-Paketartefakte und native PyInstaller-Artefakte für Linux, macOS und Windows.

```bash
git tag -a v1.0.0 -m "tiptoi Manager 1.0.0"
git push origin v1.0.0
```

Die Release-Checkliste steht in `docs/release.md`, Änderungen in `CHANGELOG.md`.
