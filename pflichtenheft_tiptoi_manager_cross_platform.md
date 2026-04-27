# Pflichtenheft

## Projektname
**tiptoi Manager Cross-Platform**

## Dokumentversion
Version 1.0  
Stand: 17.04.2026

---

## 1. Einleitung

### 1.1 Ziel des Dokuments
Dieses Pflichtenheft beschreibt die fachlichen und technischen Anforderungen an eine plattformübergreifende Desktop-Anwendung zur Verwaltung von tiptoi-Inhalten unter Linux, Windows und macOS.

Die Anwendung soll es ermöglichen, verfügbare tiptoi-Audiodateien anzuzeigen, herunterzuladen, lokal zu verwalten und mit einem per USB angeschlossenen tiptoi-Stift zu synchronisieren.

### 1.2 Ausgangssituation
Für tiptoi existiert ein offizieller Manager für Windows und macOS. Für Linux ist kein offizieller Manager vorgesehen. Audiodateien können jedoch manuell heruntergeladen und auf den angeschlossenen Stift kopiert werden. Daraus ergibt sich die Möglichkeit, eine eigene Desktop-Anwendung zu entwickeln, die diesen Workflow vereinheitlicht und automatisiert.

### 1.3 Projektziel
Ziel ist die Entwicklung einer stabilen, benutzerfreundlichen und erweiterbaren Desktop-Anwendung mit gemeinsamer Codebasis für Linux, Windows und macOS.

Die Anwendung soll:
- offizielle tiptoi-Audiodateien katalogisieren,
- Titel herunterladen,
- lokale Bibliotheken verwalten,
- angeschlossene Stifte erkennen,
- Inhalte sicher synchronisieren,
- Sonderfälle einzelner Produktreihen berücksichtigen.

### 1.4 Abgrenzung
Nicht Bestandteil des initialen Lieferumfangs sind:
- vollständige Nachbildung aller Funktionen des offiziellen Ravensburger Managers,
- Firmware-Updates,
- Reverse Engineering proprietärer Protokolle,
- vollständige Lizenzverwaltung für geschützte Kaufinhalte,
- Cloud-Synchronisation,
- Mobile Apps.

---

## 2. Begriffe und Definitionen

| Begriff | Bedeutung |
|---|---|
| Audiodatei | Vom tiptoi-System genutzte Inhaltsdatei, im Regelfall als `.gme` |
| Stift | tiptoi-Stift als Zielgerät für Audiodateien |
| Katalog | Gesamtheit der in der Anwendung verfügbaren Titelmetadaten |
| Bibliothek | Lokal auf dem Rechner gespeicherte, heruntergeladene Inhalte |
| Synchronisation | Übertragung lokaler Inhalte auf den Stift inklusive Prüfung und Abgleich |
| Sonderinhalt | Titel mit zusätzlichen Regeln oder Abhängigkeiten, z. B. „Wissen & Quizzen“ |
| Plattformadapter | Betriebssystemspezifische Komponente für Geräteerkennung, Pfade und Integration |

---

## 3. Systemkontext

### 3.1 Zielplattformen
Die Anwendung muss auf folgenden Desktop-Plattformen lauffähig sein:
- Linux
- Windows
- macOS

### 3.2 Externe Systeme
Das System interagiert mit:
- offiziellen Ravensburger-Webseiten für Audiodateien und Hilfeseiten,
- lokalem Dateisystem des Benutzerrechners,
- als Laufwerk eingebundenem tiptoi-Stift,
- optional betriebssystemspezifischen Diensten zur Laufwerkserkennung.

### 3.3 Grundannahmen
- Der tiptoi-Stift ist für den Synchronisationsprozess als beschreibbares Speichermedium zugänglich.
- Audiodateien können aus offiziellen Quellen bezogen werden.
- Die Anwendung arbeitet primär dateibasiert und nicht über proprietäre USB-Protokolle.
- Kaufinhalte mit Lizenzbindung werden im MVP nicht vollständig unterstützt.

---

## 4. Produktübersicht

### 4.1 Produktvision
Die Anwendung ist ein plattformübergreifender Desktop-Manager für tiptoi-Inhalte mit Fokus auf einfache Bedienung, sichere Synchronisation und langfristige Wartbarkeit.

### 4.2 Zielgruppen
- Eltern mit Linux-, Windows- oder macOS-Rechnern
- technisch versierte Nutzer ohne offiziellen Linux-Support
- Nutzer mit mehreren tiptoi-Stiften oder lokalen Inhaltsarchiven

### 4.3 Nutzen
- einheitlicher Workflow auf allen unterstützten Desktop-Systemen,
- schnelle Auffindbarkeit verfügbarer Titel,
- lokaler Überblick über heruntergeladene Inhalte,
- vereinfachte Installation auf dem Stift,
- geringere Fehlerwahrscheinlichkeit gegenüber rein manueller Dateiverwaltung.

---

## 5. Fachliche Anforderungen

### 5.1 Muss-Anforderungen

#### FA-001 Katalogaktualisierung
Die Anwendung muss verfügbare Titel aus offiziellen Quellen abrufen und lokal als Katalog speichern.

#### FA-002 Titelliste
Die Anwendung muss verfügbare Titel in einer GUI darstellen.

#### FA-003 Suche und Filter
Die Anwendung muss Titel nach Namen suchen und nach Kategorien filtern können.

#### FA-004 Detailanzeige
Die Anwendung muss zu einem Titel Detailinformationen anzeigen können, insbesondere Name, Kategorie, Dateiname, Downloadstatus und Installationsstatus.

#### FA-005 Download
Die Anwendung muss einzelne Titel herunterladen und lokal speichern können.

#### FA-006 Lokale Bibliothek
Die Anwendung muss lokal gespeicherte Titel in einer Bibliotheksansicht verwalten.

#### FA-007 Geräteerkennung
Die Anwendung muss einen angeschlossenen tiptoi-Stift erkennen oder den Nutzer eine manuelle Auswahl eines Ziel-Laufwerks treffen lassen.

#### FA-008 Inhaltsanzeige auf dem Stift
Die Anwendung muss vorhandene Audiodateien auf dem Stift anzeigen.

#### FA-009 Installation auf den Stift
Die Anwendung muss lokal vorhandene Titel auf den Stift kopieren können.

#### FA-010 Entfernen vom Stift
Die Anwendung muss Titel vom Stift löschen können.

#### FA-011 Soll-Ist-Abgleich
Die Anwendung muss Unterschiede zwischen lokaler Bibliothek und Stiftbestand erkennen und als Synchronisationsvorschlag darstellen.

#### FA-012 Sichere Synchronisation
Die Anwendung muss vor dem Kopieren Schreibbarkeit und freien Speicher prüfen.

#### FA-013 Fehlerbehandlung
Die Anwendung muss Download-, Geräte- und Dateisystemfehler verständlich anzeigen.

#### FA-014 Sonderregeln
Die Anwendung muss definierte Sonderfälle berücksichtigen, insbesondere verknüpfte Inhalte der Reihe „Wissen & Quizzen“.

#### FA-015 Plattformübergreifendes Verhalten
Die Anwendung muss auf Linux, Windows und macOS fachlich möglichst identisch funktionieren.

### 5.2 Soll-Anforderungen

#### FA-016 Update-Erkennung
Die Anwendung soll erkennen können, ob eine lokal gespeicherte Audiodatei gegenüber dem Katalog veraltet sein könnte.

#### FA-017 Mehrfachauswahl
Die Anwendung soll mehrere Titel gesammelt herunterladen oder installieren können.

#### FA-018 Verlauf
Die Anwendung soll Download- und Synchronisationsvorgänge protokollieren.

#### FA-019 Konflikthinweise
Die Anwendung soll auf mögliche Konflikte oder Dubletten hinweisen.

#### FA-020 Gerätemerkung
Die Anwendung soll bereits bekannte Stifte oder Ziel-Laufwerke wiedererkennen können.

### 5.3 Kann-Anforderungen

#### FA-021 Mehrsprachige Oberfläche
Die Anwendung kann später eine deutsche und englische Oberfläche unterstützen.

#### FA-022 Experimentelle API-Integration
Die Anwendung kann in einer späteren Ausbaustufe optionale experimentelle Integrationen erhalten.

#### FA-023 Portable Distribution
Die Anwendung kann als portable Variante ohne klassischen Installer bereitgestellt werden.

---

## 6. Nicht-funktionale Anforderungen

### 6.1 Bedienbarkeit
- Die GUI muss ohne Terminalnutzung bedienbar sein.
- Wichtige Aktionen müssen in maximal drei Interaktionsschritten erreichbar sein.
- Kritische Aktionen wie Löschen oder Ersetzen müssen bestätigt werden können.

### 6.2 Zuverlässigkeit
- Die Anwendung darf unbekannte Dateien auf dem Stift nicht automatisch löschen.
- Abgebrochene Synchronisationsvorgänge dürfen die lokale Bibliothek nicht beschädigen.
- Kopiervorgänge müssen protokolliert werden.

### 6.3 Wartbarkeit
- Die Codebasis muss modular aufgebaut sein.
- Plattformabhängige Logik muss strikt von der fachlichen Kernlogik getrennt sein.
- Alle wichtigen Geschäftsregeln müssen automatisiert testbar sein.

### 6.4 Portierbarkeit
- Der Kern der Anwendung muss auf allen Plattformen identisch sein.
- Plattformunterschiede sind ausschließlich über Adapter zu kapseln.

### 6.5 Performance
- Die GUI soll beim Laden der Hauptansichten reaktionsfähig bleiben.
- Längere Operationen wie Downloads oder Dateiscans dürfen die Benutzeroberfläche nicht blockieren.

### 6.6 Sicherheit
- Es dürfen nur definierte Zielpfade beschrieben werden.
- Netzwerkzugriffe müssen auf die vorgesehenen Quellen begrenzt werden.
- Es dürfen keine sensiblen Zugangsdaten gespeichert werden, solange kein offizieller Login-Flow umgesetzt ist.

### 6.7 Nachvollziehbarkeit
- Fehler und Synchronisationsereignisse müssen in einer Logdatei nachvollziehbar gespeichert werden.
- Nutzerrelevante Fehler müssen in verständlicher Sprache erscheinen.

---

## 7. Systemarchitektur

### 7.1 Architekturprinzip
Die Lösung wird nach dem Prinzip **Shared Core + Platform Adapter** aufgebaut.

### 7.2 Architekturebenen

#### Präsentationsschicht
- GUI mit PySide6
- Viewmodels
- Dialoge und Statusanzeigen

#### Fachlogik
- Katalogverwaltung
- Downloadverwaltung
- Bibliotheksverwaltung
- Synchronisationslogik
- Regelwerk für Sonderfälle

#### Infrastruktur
- HTML-Parser für offizielle Quellen
- SQLite-Zugriff
- Dateisystemzugriff
- Logging

#### Plattformadapter
- Linux-Adapter
- Windows-Adapter
- macOS-Adapter

### 7.3 Schichtenregel
- Die GUI darf nicht direkt auf OS-spezifische APIs zugreifen.
- OS-spezifische Funktionen werden nur über Interfaces angesprochen.
- Der Fachkern kennt keine betriebssystemspezifischen Details.

---

## 8. Technische Architektur

### 8.1 Technologiestack
- Programmiersprache: Python 3.12 oder neuer
- GUI-Framework: PySide6
- HTTP-Client: httpx
- Datenhaltung: SQLite
- Konfigurations- und Datenmodelle: pydantic oder äquivalente Lösung
- Optional für Linux-Geräteerkennung: pyudev

### 8.2 Interne Module

#### core.catalog_service
Verantwortlich für Katalogaktualisierung, Parsing-Ergebnisse und Titelnormalisierung.

#### core.download_service
Verantwortlich für Downloads, Dateispeicherung und Fehlerbehandlung.

#### core.library_service
Verantwortlich für Verwaltung der lokalen Bibliothek.

#### core.sync_service
Verantwortlich für Soll-Ist-Abgleich und Kopierlogik.

#### core.rules_engine
Verantwortlich für Sonderregeln und Abhängigkeiten.

#### platform.device_locator
Verantwortlich für Erkennung potenzieller Zielgeräte.

#### platform.mount_resolver
Verantwortlich für Ermittlung des tatsächlichen Zielpfades.

#### platform.app_paths
Verantwortlich für systemkonforme Speicherorte der Anwendung.

#### infra.sqlite_repo
Verantwortlich für Persistenz der lokalen Metadaten.

#### infra.ravensburger_parser
Verantwortlich für das Extrahieren von Metadaten und Download-Links aus offiziellen Webseiten.

---

## 9. Datenmodell

### 9.1 Entitäten

#### Titel
- interne ID
- externer Schlüssel, soweit vorhanden
- Name
- Kategorie
- Serie
- Sprache
- Dateiname
- Download-URL
- Quelle
- Kennzeichen für Sonderregeln
- Kennzeichen für Registrierungsbedarf
- Zeitstempel der letzten Katalogsichtung

#### Download
- interne ID
- Titelreferenz
- lokaler Dateipfad
- Dateigröße
- Prüfinformationen
- Downloadzeitpunkt
- Status

#### Gerät
- interne ID
- Plattform
- Mount- oder Laufwerkspfad
- Label oder Anzeigename
- Zeitstempel der letzten Erkennung

#### Gerätedatei
- interne ID
- Gerätebezug
- Dateiname
- Dateigröße
- Änderungsdatum
- referenzierter Titel, soweit zuordenbar

#### Abhängigkeit
- Ursprungstitel
- benötigter Titel oder Systemdatei
- Typ der Abhängigkeit

### 9.2 Persistenzanforderungen
- Lokale Metadaten müssen in SQLite gespeichert werden.
- Downloads müssen als Dateien im lokalen Downloadbereich vorliegen.
- Logs müssen getrennt von Katalog- und Nutzdaten gespeichert werden.

---

## 10. GUI-Konzept

### 10.1 Hauptansichten

#### Dashboard
Zeigt:
- Gerätestatus
- Katalogstatus
- Anzahl lokaler Downloads
- letzte Synchronisation
- Schnellaktionen

#### Katalogansicht
Zeigt:
- Titelliste
- Suchfeld
- Filter
- Download- und Installationsstatus
- Aktionen pro Titel

#### Detailansicht
Zeigt:
- Metadaten des Titels
- lokale Verfügbarkeit
- Geräteverfügbarkeit
- Hinweise zu Sonderfällen

#### Stiftansicht
Zeigt:
- verbundenes Zielgerät
- Speicherbelegung
- installierte Dateien
- nicht zuordenbare Dateien
- Aktionen zum Löschen oder Synchronisieren

#### Einstellungsansicht
Zeigt:
- Downloadpfad
- Logging-Stufe
- Geräteerkennungsverhalten
- Bestätigungsoptionen

### 10.2 GUI-Verhalten
- Lange Operationen müssen asynchron oder in Worker-Threads laufen.
- Fortschritte müssen visuell angezeigt werden.
- Fehlermeldungen müssen verständlich und handlungsorientiert sein.
- Plattformübliche Kurzbefehle und Dialoge sollen soweit sinnvoll unterstützt werden.

---

## 11. Synchronisationslogik

### 11.1 Standardablauf
1. Zielgerät erkennen oder auswählen.
2. vorhandene Dateien auf dem Stift inventarisieren.
3. lokale Bibliothek lesen.
4. Soll-Ist-Abgleich durchführen.
5. geplante Änderungen anzeigen.
6. Speicherplatz und Schreibbarkeit prüfen.
7. Dateien kopieren, ersetzen oder löschen.
8. Ergebnis protokollieren.

### 11.2 Regeln
- Eine lokal vorhandene, aber auf dem Stift fehlende Datei kann installiert werden.
- Eine auf dem Stift vorhandene, lokal nicht bekannte Datei darf nicht automatisch gelöscht werden.
- Eine auf dem Stift vorhandene veraltete Datei kann ersetzt werden.
- Vor einem Lösch- oder Ersetzungsvorgang muss auf Wunsch bestätigt werden.

### 11.3 Sonderfälle
- Für „Wissen & Quizzen“ muss die erforderliche Verknüpfungsdatei mitberücksichtigt werden.
- Titel mit Kennzeichen „Registrierung erforderlich“ dürfen im MVP höchstens als eingeschränkt unterstützt markiert werden.
- Nicht unterstützte Spezialformate müssen als solche kenntlich gemacht werden.

---

## 12. Plattformanforderungen

### 12.1 Gemeinsame Vorgaben
- Alle Plattformen verwenden denselben Fachkern.
- Unterschiede in Pfaden, Laufwerken und Systemintegration sind über Adapter zu lösen.

### 12.2 Linux
- Erkennung gemounteter Wechselmedien
- Unterstützung typischer Mountpoints wie `/media`, `/run/media` oder äquivalente Desktop-Umgebungs-Pfade
- Nutzung von Dateisystemmerkmalen zur Erkennung des Stifts

### 12.3 Windows
- Erkennung geeigneter Laufwerksbuchstaben für Wechselmedien
- Unterstützung plattformtypischer Dateipfade und Explorer-Integration
- Beachtung von Zugriffsrechten und Dateisperren

### 12.4 macOS
- Erkennung externer Volumes, typischerweise unter `/Volumes`
- Unterstützung von Finder-Integration
- Berücksichtigung plattformspezifischer Distributionsanforderungen

---

## 13. Fehler- und Ausnahmebehandlung

### 13.1 Fehlerklassen
- Netzwerkfehler
- Parsingfehler
- Dateisystemfehler
- Geräteerkennungsfehler
- Berechtigungsfehler
- Integritätsfehler
- nicht unterstützte Sonderfälle

### 13.2 Anforderungen an Fehlerbehandlung
- Jeder Fehler muss intern protokolliert werden.
- Nutzer erhalten eine verständliche Meldung.
- Kritische Fehler dürfen nicht zu Datenverlust in der lokalen Bibliothek führen.
- Nicht kritische Fehler dürfen die Anwendung nicht vollständig beenden.

---

## 14. Logging und Diagnose

### 14.1 Mindestumfang
Die Anwendung muss folgende Ereignisse protokollieren:
- Katalogabrufe
- Downloads
- Geräteerkennung
- Synchronisationsvorgänge
- Fehler und Ausnahmen

### 14.2 Datenschutz
- Logs dürfen keine unnötigen personenbezogenen Daten enthalten.
- Zugangsdaten dürfen nicht in Logs erscheinen.

---

## 15. Tests und Qualitätssicherung

### 15.1 Testarten

#### Unit-Tests
Für:
- Geschäftsregeln
- Parserlogik
- Bibliothekslogik
- Synchronisationsentscheidungen

#### Integrationstests
Für:
- Datenbankzugriffe
- Downloadabläufe
- Dateisystemzugriffe
- Plattformadapter

#### GUI-Tests
Für:
- Hauptabläufe
- Statuswechsel
- Fehlermeldungen

#### Manuelle Systemtests
Für:
- Linux
- Windows
- macOS
- reale oder simulierte Wechseldatenträger

### 15.2 Abnahmekriterien
Die Anwendung gilt als abnahmefähig, wenn:
- Katalogdaten geladen werden können,
- Titel heruntergeladen werden können,
- ein angeschlossener Stift erkannt oder auswählbar ist,
- Dateien erfolgreich auf den Stift kopiert werden,
- Sonderhinweise korrekt erscheinen,
- keine kritischen Fehler in den Hauptabläufen auftreten.

---

## 16. Build, Deployment und Distribution

### 16.1 Build-Vorgaben
- Für jede Plattform muss ein nativer Build erzeugt werden.
- Es wird keine plattformübergreifende Einmal-Kompilierung vorausgesetzt.
- Build-Prozesse sollen automatisierbar sein.

### 16.2 Distributionsformate
- Linux: AppImage, tar.gz oder distributionsabhängiges Paket
- Windows: Installer oder portable EXE/ZIP
- macOS: `.app` und optional `.dmg`

### 16.3 Release-Anforderungen
- Versionierung nach semantischem Schema
- Reproduzierbare Build-Konfiguration
- Release-Notizen
- Prüfsummen der Artefakte

---

## 17. Sicherheit und Betrieb

### 17.1 Sicherheitsanforderungen
- Nur explizit freigegebene Zielpfade dürfen beschrieben werden.
- Schreiboperationen auf dem Stift müssen vorab validiert werden.
- Manipulative oder unbekannte Zielgeräte dürfen nicht stillschweigend akzeptiert werden.

### 17.2 Betriebsanforderungen
- Die Anwendung muss auch ohne angeschlossenen Stift nutzbar sein.
- Katalog und Bibliothek müssen offline einsehbar bleiben, sofern Daten bereits lokal vorhanden sind.
- Die Anwendung muss beim Ausfall externer Webquellen kontrolliert reagieren.

---

## 18. Roadmap und Ausbaustufen

### 18.1 MVP
- gemeinsamer Kern
- GUI für alle Plattformen
- Katalogimport
- Download
- Geräteerkennung
- Synchronisation von `.gme`
- Sonderlogik für „Wissen & Quizzen“

### 18.2 Ausbau 1
- Update-Erkennung
- Mehrfachoperationen
- bessere Gerätewiedererkennung
- portable Distributionen

### 18.3 Ausbau 2
- weitergehende Sonderfallunterstützung
- mehrsprachige Oberfläche
- experimentelle optionale Erweiterungen

---

## 19. Risiken

### 19.1 Fachliche Risiken
- Änderungen an offiziellen Webseiten können das Parsing beeinflussen.
- Einige Inhalte oder Stiftgenerationen können Sonderbehandlungen erfordern.
- Lizenzgebundene Kaufinhalte können außerhalb des MVP nur eingeschränkt unterstützt werden.

### 19.2 Technische Risiken
- Unterschiedliche Plattformmechanismen zur Geräteerkennung
- Betriebssystemspezifische Zugriffs- und Signierungsanforderungen
- Unterschiede im Verhalten externer Laufwerke und Dateisperren

### 19.3 Projektbezogene Risiken
- erhöhter Testaufwand durch drei Plattformen
- zusätzlicher Aufwand für Packaging und Release-Prozesse

---

## 20. Liefergegenstand

Der Liefergegenstand des initialen Projekts umfasst:
- Quellcode der Desktop-Anwendung
- Build-Konfiguration für Linux, Windows und macOS
- lauffähige Release-Artefakte je Plattform
- technische Dokumentation
- Anwenderdokumentation für Installation und Grundfunktionen
- Testkonzept

---

## 21. Abnahme

Die Abnahme erfolgt anhand der definierten Muss-Anforderungen und der Abnahmekriterien gemäß Kapitel 15.

Ein Release wird akzeptiert, wenn die Kernfunktionen auf allen drei Zielplattformen in mindestens einer freigegebenen Testumgebung erfolgreich nachgewiesen wurden.

---

## 22. Anhang: Empfohlene Projektstruktur

```text
app/
core/
platform/
  linux/
  windows/
  macos/
infra/
ui/
tests/
packaging/
```

### 22.1 Verbindliche Strukturprinzipien
- Plattformcode nur im Verzeichnis `platform/`
- Fachlogik nur im Verzeichnis `core/`
- GUI ohne direkte OS-spezifische Implementierungen
- Tests getrennt nach Unit, Integration und System

---

## 23. Zusammenfassung

Es wird eine plattformübergreifende Desktop-Anwendung entwickelt, die offizielle tiptoi-Audiodateien katalogisiert, herunterlädt, lokal verwaltet und sicher auf einen angeschlossenen tiptoi-Stift synchronisiert. Die Lösung basiert auf einer gemeinsamen Codebasis mit PySide6-Oberfläche, einem fachlichen Shared Core und klar getrennten Plattformadaptern für Linux, Windows und macOS.

