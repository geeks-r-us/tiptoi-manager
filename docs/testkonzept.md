# Testkonzept

## Automatisierte Tests

- Unit-Tests prüfen Parserlogik, Sonderregeln und Sync-Entscheidungen.
- Integrationstests prüfen den SQLite-Zugriff und Dateisystemabläufe.
- GUI-Tests sind für eine spätere Ausbaustufe vorgesehen, weil sie eine Qt-Testumgebung benötigen.

## Manuelle Systemtests

1. Anwendung starten und Katalog aktualisieren.
2. Einen Titel suchen, herunterladen und in der Bibliothek prüfen.
3. Einen leeren Ordner als simulierten Stift auswählen.
4. Sync-Vorschlag erstellen und ausführen.
5. Prüfen, dass unbekannte `.gme`-Dateien auf dem Ziel nicht automatisch gelöscht werden.
6. Wissen-&-Quizzen-Titel testen und automatischen Download/Upload von `WissenManage.gme` prüfen.
