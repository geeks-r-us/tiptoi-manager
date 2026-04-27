# Changelog

Alle nennenswerten Änderungen an diesem Projekt werden hier dokumentiert.

## 1.0.0 - 2026-04-27

### Hinzugefügt

- Katalogimport über Ravensburger-API mit HTML-Fallback.
- Downloadverwaltung für `.gme`-Audiodateien mit atomarem Speichern.
- Lokale SQLite-Datenbank für Katalog, Downloads und Geräteinformationen.
- Stift-Erkennung für Linux, Windows und macOS mit manueller Zielpfadauswahl.
- Inventaransicht für `.gme`-Dateien auf dem Stift.
- Sync-Vorschläge für Installation, Ersetzung und Beibehalten vorhandener Dateien.
- Sicherer Upload mit Schreibbarkeits- und Speicherplatzprüfung.
- Import lokaler Stiftdateien in die Bibliothek.
- Wissen-&-Quizzen-Sonderbehandlung mit automatischem Download und Upload von
  `WissenManage.gme`.
- PyInstaller-Builds für native Artefakte je Zielplattform.
- GitHub Actions für CI und tag-basierte Release-Erstellung.

### Sicherheitsrelevant

- Unbekannte Dateien auf dem Stift werden angezeigt, aber nicht automatisch gelöscht.
- Dateisystemoperationen beschränken sich auf validierte `.gme`-Dateinamen.
