# Changelog

Was sich wann geändert hat. Das *Warum* steht in [docs/entscheidungen.md](../../docs/entscheidungen.md).
Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach
[SemVer](https://semver.org/lang/de/) und gelten für das Plugin `feld`.

Faustregel: Jede Änderung, die bei Nutzern ankommen soll, hebt die Version in
`plugins/feld/.claude-plugin/plugin.json` und bekommt hier einen Eintrag.

## [0.5.0] - 2026-12-07

### Added
- `betriebsprofil`: erhebt die Betriebsspezifika eines landwirtschaftlichen Betriebs im Gespräch,
  in Runden, und schreibt zwei Dateien in den Betriebsordner: `betriebsprofil.md`, die Eingabe
  der betriebsnahen Beratungs-Skills, und `steckbrief.md` mit Stand und nächsten Schritten für den
  Betrieb. Das Profil hat einen Kern für jeden Betrieb (Betrieb und Ziele, Standort und Böden,
  Anbausystem, Struktur, Analytik, Förderung und Bindungen, Ablagen und Daten, Rollen) und
  Bausteine, die nur gelten, wenn sie zutreffen (Tierhaltung und Wirtschaftsdünger, Grünland und
  Moor, Kulturen im Fokus, Vermarktung und Region, Klima und Nachhaltigkeit, Naturschutz).
  Konventionell und ökologisch gleichrangig. Je Abschnitt Stand und Quelle, Marker für Unsicheres
  und Offenes; der Antrags-Export als Shapefile-ZIP wird gelesen, unklare Codes werden erfragt.
  Ohne Skripte.

## [0.4.1] - 2026-12-06

### Fixed
- `imhof`, `build_specimens.py`: Die Typ-Ansicht in `project/tokens.json` füllt jetzt den
  Typografie-Abschnitt des Design-System-Artifacts. Bisher stand dort die Druckgröße in pt, die die
  Seite verwirft, und jede Rolle war eine eigene Familie in einer einzigen Gruppe. Jetzt gibt es eine
  Familie und eine Gruppe je Schrift, die Bildschirmgröße in px und die Druckgröße in pt im
  `usage`-Text. Die Typ-Karte liest den Schrift-Stack direkt aus der Rolle.
- `imhof`, `steps.py`: Bisher wurde jede mm-Zahl ohne Symbol- oder Strichnamen eine Strichbreite,
  darunter Blattformat, Länge der Maßstabsleiste und Abstände. Die Familie ergibt sich jetzt zuerst
  aus der Gruppe, dann aus dem Namen. Längen und Formate stehen in `steps.md` unter „not a step
  family“ und bekommen keine Stufen.

## [0.4.0] - 2026-12-06

### Added
- Skill `statistik-quellen`: amtliche und historische Statistik als Tabellen und Zeitreihen
  (Destatis, Regionaldatenbank, Zensus 2022, Agrarstatistik, histat, Eurostat, INS, RZS), Join
  an Geometrie über AGS, NUTS oder SIRUTA. Neu gegenüber der Account-Fassung:
  `references/lizenzen.md` mit Lizenz und Quellenangabe je Quelle; histat liegt jetzt bei SAFE
  Frankfurt.
- Skill `bildlook`: ob ein Bild hilft und welches, ein einheitlicher Look, Platzhalter,
  Bildbriefing, Technik je Medium. Gegenüber der Account-Fassung verallgemeinert: Der Hausstil
  des Projekts ist Eingabe, Zeitungs- und Bleistift-Look stehen als Beispiel.
- Skills `feldbotanik`, `regenerativer-ackerbau` und `nutzhanf` mit dem gemeinsamen Ordner
  `_landwissen`: redaktionelle Arbeit mit Belegpflicht, Statusangaben, Evidenzstufen und
  Rechtsstand. Die Descriptions nennen jetzt Ergebnis-Typ und Nachbar-Skills.

## [0.3.0] - 2026-12-06

### Added
- Skill `imhof`: leitet aus einer Kartenquelle (Fotos, Scans, QGIS-/MapLibre-Stile, Kataloge,
  offene Daten) ein Stilsystem als `tokens.json` (DTCG 2025.10, Herkunft je Wert) ab, im Gespräch
  mit dem Nutzer zugeschnitten. Daraus entstehen QGIS-Stilbibliothek, MapLibre-Farben,
  Typst-Tokens und ein Design-System-Artifact mit Referenztafel, dazu eine Übergabe an Claude
  Code, Claude Design oder Figma. Mit Python-Skripten, Tests (`make test`, `make synthetic`) und
  einem Benchmark. Eingezogen aus dem neueren lokalen Paket `distill-map-style`, überarbeitet und in `imhof` umbenannt.

### Changed
- `geodaten-quellen`: neuer Abschnitt „Laufzeit & Grenzen“ in `SKILL.md` (Claude Code, Claude-App/Cowork,
  Web Fetch, ohne Shell oder Netz; Overpass als POST aus der Shell); `verkehr-bahn.md` verweist darauf
  für schematische Linien.

## [0.2.0] - 2026-12-05

Bis 2026-12-05 hieß das Plugin `hof-skills`, und der Stand vom 2026-08-14 wurde ohne Versionssprung als 0.1.0 ausgeliefert.

### Changed
- Plugin heißt `feld` statt `hof-skills`.
- Skripte von `geodaten-quellen` sind ausführbar.
- Die Description von `geodaten-quellen` ist gekürzt.
- `BLUEPRINT.md` wurde zu `docs/landkarte.md`; `ANLEITUNG.md` und die ZIP-/Release-Anleitung sind entfallen.

## [0.1.0] - 2026-08-07

Erste Version. Am 2026-08-14 wurde nachgelegt, ohne die Version zu heben; beides steht hier.

### Added
- Marketplace `carnot` mit Plugin `hof-skills`.
- Skill `geodaten-quellen`: Quellen für Bund, Brandenburg, Rheinland-Pfalz/Loreley,
  Banat/Rumänien, global offene Daten, Naturschutz/Schutzgebiete, weitere Themen;
  Aufbereitung/Export, QGIS/QField-Integration.
- Skripte: `bbox_from_place.py`, `make_qlr.py`, `wfs_to_gpkg.sh`, `to_web_geojson.sh`.
- (2026-08-14) Referenzen `verkehr-bahn`, `arten-biodiversitaet`, `datensaetze-entdecken`
  (INSPIRE-Discovery); Humus/Boden-Kohlenstoff in `weitere-themen`.
- (2026-08-14) `BLUEPRINT.md` (Skill-Landkarte), `ANLEITUNG.md` (Anleitung für das Team), `LICENSE` (MIT).

### Fixed
- (2026-08-14) INSPIRE-Angaben in `geodaten-quellen`.
