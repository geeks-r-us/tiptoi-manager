# Changelog

Alle nennenswerten Änderungen an diesem Projekt werden hier dokumentiert.

## 1.1.0 - 2026-12-29

### Geändert

- Katalog, Bibliothek und Stiftinhalt sind jetzt über eigene Bereiche erreichbar.
  Die Kopfzeile zeigt den Verbindungsstatus und den freien Speicher des Stifts.
- Der Katalog zeigt für jeden Titel, ob er auf dem Computer gespeichert und auf
  dem Stift installiert ist. Die Seitenleiste zeigt Details und passende Aktionen
  für die Auswahl. Beim Wechsel zwischen Liste und Kacheln bleibt die Auswahl erhalten.
- Beim Übertragen ausgewählter Titel lädt die App fehlende Dateien automatisch herunter.
  Vor dem Kopieren zeigt eine Vorschau, welche Dateien installiert oder ersetzt werden.
  Beim Abbrechen bleiben die Downloads auf dem Computer.
- Die App fragt vor dem Überschreiben lokaler Dateien beim Import vom Stift nach.
  Vor dem Löschen zeigt sie den Zielordner und die betroffenen Dateinamen.

### Behoben

- SQLite-Verbindungen werden nach der Nutzung geschlossen, auch bei Fehlern.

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
