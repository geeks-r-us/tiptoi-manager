# Release vorbereiten

Diese Checkliste beschreibt den Release-Prozess für GitHub.

## Voraussetzungen

- Der Arbeitsstand ist getestet.
- `pyproject.toml` und `src/tiptoi_manager/__init__.py` enthalten dieselbe Version.
- `CHANGELOG.md` enthält einen Eintrag für die Release-Version.
- Der rechtliche Hinweis in `README.md` ist enthalten und aktuell.
- GitHub Actions ist im Repository aktiviert.

## Lokale Prüfung

```bash
PYTHONPATH=src python -m unittest discover -s tests
PYTHONPATH=src python -m compileall -q src tests
```

Optional mit Dev-Abhängigkeiten:

```bash
python -m pytest
python packaging/build_executable.py
```

## Release erstellen

Für Version 1.1.0:

```bash
git tag -a v1.1.0 -m "tiptoi Manager 1.1.0"
git push origin v1.1.0
```

Der Workflow `.github/workflows/release.yml` baut danach:

- Python Source Distribution und Wheel
- Linux-Artefakt als `.tar.gz`
- macOS-Artefakt als `.tar.gz`
- Windows-Artefakt als `.zip`

Die Artefakte werden an den GitHub Release gehängt.

## Nach dem Release

- GitHub Release Notes prüfen.
- Artefakte auf mindestens einer Zielplattform herunterladen und starten.
- Falls nötig, Hotfix als `v1.1.1` vorbereiten.
