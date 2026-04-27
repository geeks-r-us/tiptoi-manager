# Anwenderhandbuch

## Start

```bash
python -m pip install -e .
tiptoi-manager
```

Falls PySide6 nicht installiert werden kann, lässt sich die Servicekonfiguration prüfen:

```bash
tiptoi-manager --no-gui
```

Für portable Tests kann ein eigenes Datenverzeichnis verwendet werden:

```bash
tiptoi-manager --data-dir ./local-data
```

## Grundfunktionen

- **Katalog aktualisieren** lädt die Metadaten aus der Ravensburger-API.
- **Katalog** zeigt Titel, lokale Verfügbarkeit, Stiftstatus und Sonderhinweise.
- **Bibliothek** zeigt heruntergeladene `.gme`-Dateien.
- **Stift** erlaubt automatische Geräteerkennung oder manuelle Auswahl eines Zielordners.
- **Sync-Vorschlag** vergleicht lokale Bibliothek und Zielgerät.

Unbekannte Dateien auf dem Stift werden angezeigt, aber nicht automatisch gelöscht.

## Katalogquelle

Standard ist die Ravensburger-API mit Sprache `de_DE`.

```bash
tiptoi-manager --catalog-language de_DE
```

Der HTML-Import ist nur noch ein Fallback:

```bash
tiptoi-manager --catalog-mode html
```
