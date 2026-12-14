# Changelog

Was sich wann geändert hat. Das *Warum* steht in [docs/entscheidungen.md](../../docs/entscheidungen.md).
Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach
[SemVer](https://semver.org/lang/de/) und gelten für das Plugin `feld`.

Faustregel: Jede Änderung, die bei Nutzern ankommen soll, hebt die Version in
`plugins/feld/.claude-plugin/plugin.json` und bekommt hier einen Eintrag.

## [Unreleased]

## [0.9.0] - 2026-12-14

### Added
- `geodaten-quellen`: neue Referenz `welt.md` für Weltkarten.
  - Natural Earth mit Ländern aus deutscher Sicht (nur in 10m).
  - Hauptstädte, Flaggen (Wikidata, flag-icons), Meere und Relief (GEBCO).
  - Verwaltungsebenen weltweit aus geoBoundaries.
  - Grenzen eines früheren Stichjahrs aus CShapes (CC BY-NC-SA, nicht kommerziell).
- `statistik-quellen`: neue Referenz `welt.md` für Weltstatistik.
  - Weltbank, UN WPP, FAOSTAT, Our World in Data.
  - Kochrezept Rand-Tafel: Land, Hauptstadt, Fläche, Einwohner, Flagge.
  - Join an Natural Earth über ISO 3166 in `join-an-geometrie.md`, mit den gemessenen Fehltreffern.
  - Lizenzen der Weltquellen in `lizenzen.md`.
- `geodaten-quellen`: Rheinland-Pfalz und Hessen.
  - Einzellagen des Weinbaus als WFS der Landwirtschaftskammer RLP.
  - DGM1 RLP als Download per Metalink, DGM1 Hessen (dl-de/zero).
  - JSON-Suche der Geoportale RLP und Hessen.
- `geodaten-quellen`: offener Bahnfahrplan Rumäniens als XML auf data.gov.ro.

### Changed
- `geodaten-quellen`: `SKILL.md` nennt nur noch QGIS 4 und QField 4.
  Die genauen Versionen stehen allein in `qgis-qfield-integration.md`.
- `geodaten-quellen`: Katalogsuche nur noch in `datensaetze-entdecken.md`, mit einem CSW-Pfad.
- `geodaten-quellen`: Overpass nur noch in `global-offen.md`.
  Aufruf als POST mit User-Agent, Wiederholen unter Last, Prüfung auf HTML-Fehlerseiten.
- `geodaten-quellen`: Reste aus Projekten sind als Beispiele gekennzeichnet.
  Der doppelte Abschnitt zu Wildbienen ist entfallen.

### Removed
- `geodaten-quellen`: Verweise auf das abgeschaltete INSPIRE-Geoportal.

## [0.8.0] - 2026-12-14

### Changed
- `imhof` und `bildlook` sind in das neue Plugin `atelier` umgezogen und fehlen in `feld`. Wer nur
  `feld` installiert hat, installiert zusätzlich `atelier@carnot`, um sie weiter zu nutzen. Die
  Skills sind beim Umzug unverändert; ihre Neuerungen stehen im Changelog von `atelier`.

## [0.7.1] - 2026-12-10

### Fixed
- `imhof` läuft unter Windows: Die Skripte lesen und schreiben UTF-8 und geben UTF-8 aus, statt mit
  `UnicodeEncodeError` abzubrechen, wo Python nicht in UTF-8 arbeitet (Windows vor Python 3.15).
  Das Reference Board nimmt unter Windows Arial. `SKILL.md` nennt die Befehle ohne `make` und `python3`.

## [0.7.0] - 2026-12-07

### Added
- `imhof`, `frame_fit.py`: Maßstab und Projektion einer Karte aus Passpunkten statt aus der
  Maßstabsleiste. Passt eine Ähnlichkeitstransformation in Kandidaten-Projektionen ein; die mit
  Drehung ≈ 0 und kleinsten Residuen ist die der Karte. Braucht pyproj (`requirements.txt`).
- `imhof`, `build_specimens.py`: Karten, die das Skript nicht selbst geschrieben hat, bleiben beim
  erneuten Lauf erhalten (`--force` ersetzt sie). `--size-family` benennt den Abschnitt der Maße in
  der Sprache der Seite. Ein Maßstab `1:n` steht als Zahl im Wert und als `1:n` im `usage`-Text.
- `imhof`, Token-Format: Punktsignaturen können einen Inhalt tragen (`label`: Ziffer, `i`, `P`).
  Specimens und Legende zeichnen ihn, QGIS bekommt eine FontMarker-Ebene darüber.
- `imhof`, SKILL.md: Showcase zuerst, Symbolkarten als klassischer Katalog, Kartenrand ×2–2,5
  neben 1:1; Shell-Rezepte für bash und zsh, Geofabrik-GeoPackages und `OGR_GEOM_AREA`.

### Changed
- `imhof`: Das Laufprotokoll (Messungen, Farbproben, Skripte des Laufs) gehört nicht mehr nach
  `project/tools/`, sondern liegt neben dem Artefakt. Die Übergabe enthält Daten und Text, keinen
  Code aus dem Lauf.

### Fixed
- `imhof`, `build_specimens.py`: Schraffuren erscheinen in den Specimens im Winkel, den QGIS
  zeichnet. Bisher kam 90° waagerecht statt senkrecht heraus.

## [0.6.1] - 2026-12-07

### Fixed
- `duengeberatung`: offene Prüfpunkte gegen Primärquellen geklärt, Stand Dezember 2026; drei
  bleiben offen und nennen, wo sie sich klären. Korrigiert: Nmin-Pflicht und sieben Monate
  Lagerkapazität in Roten Gebieten waren Länderoptionen, die Harnstoff-Einarbeitungspflicht gilt
  nicht für AHL, vor Herbst-Festmist und -Kompost verlangt das LELF keine N-DBE (Anrechnung im
  Frühjahr mit 10 %, Kompost 4/3/3 %). Neu belegt: Mindestwirksamkeiten nach DüV Anlage 3,
  BioAbfV-Mengen, N-Obergrenzen von Bioland, Naturland und Demeter, Kalisalze bei den Verbänden,
  GLÖZ 4 an Gräben in Brandenburg, Moorschutzförderung, Kalkbedarf nach VDLUFA, N-Mineralisierung
  auf Niedermoor.
- `feldbegehung`: gegen QField 4.4 und QFieldSync 4.24 geprüft und mit Quellen belegt.
  Kontextlayer über *Befugnisse* sperren statt `is_geometry_locked`, `@cloud_username` statt
  `@user_full_name`, Ausschnitt der Basiskarte über den Interessensbereich, der Kabel-Sync
  überschreibt statt Konflikte zu lösen, GNSS-Genauigkeit belegt. Praxiszahlen als Erfahrungswerte
  gekennzeichnet.
- `bodenprobenverfahren-aufnehmen`: analytische Aussagen belegt (`references/quellen.md`).
  Sättigungen sind nur bei gleicher KAK-Bestimmung vergleichbar und auf kalkhaltigen Böden nicht;
  pH in Wasser liegt im Mittel etwa 0,5 über CaCl₂.
- `nutzhanf`: Hanf gilt als selbstverträglich, Anbaupausen werden mit Sclerotinia und Botrytis
  begründet. Neu in `recht-und-sorten.md`: wer anbauen darf (KCanG), Anzeige, Saatgutetiketten,
  Blühmeldung nur auf Anforderung der BLE, Probenahme und Ernte.
- `regenerativer-ackerbau`: Humusvorräte auf äquivalente Bodenmasse vergleichen; Albrecht/Kinsey
  als Stufe C eingeordnet; Näser-Zitat vollständig.
- `feldbotanik`: Bodenzahl 7–100, Grünlandgrundzahl 7–88, nur die Ackerzahl kann über 100 liegen;
  ÖR-5-Kennarten erfasst der Betrieb selbst nach Landesverfahren; Instrument beim geschützten
  Biotop.

## [0.6.0] - 2026-12-07

### Added
- Fünf betriebsnahe Skills aus dem Claude-Account, anonymisiert. Betriebsdaten, Personen,
  Abnehmer, Labore und Ablageorte stehen in keinem davon; sie lesen das Betriebsprofil
  (`betriebsprofil.md` im Betriebsordner) über einen Abschnitt `## Betriebsprofil`, der nennt,
  welche Profil-Abschnitte sie brauchen. Für Profil-Marker gilt in allen fünf dieselbe Regel:
  Öffentlich Prüfbares klären sie selbst, bestätigen lassen sie nur, woran die Antwort hängt, und
  fehlen Angaben, liefern sie Rechenweg und Spanne statt einer geratenen Zahl.
- `duengeberatung`: Düngeberatung, konventionell und ökologisch, Schwerpunkt leichte Böden und
  Brandenburger Landesrecht. Evidenzstufen A/B/C wie `regenerativer-ackerbau`; neu ein Teil zu
  Mineraldüngern. Rechtsstand Dezember 2026: die zwei 170er-Grenzen getrennt (DüV für alle
  organischen Dünger einschließlich Kompost, EU-Öko-VO nur für Wirtschaftsdünger),
  Ertragsniveau im Ø von fünf Jahren, Aufzeichnung binnen 14 Tagen seit 2025, GLÖZ 1, 2, 4, 8, 9
  und Öko-Regelungen nach aktuellem Verordnungstext (keine Pflichtbrache mehr, ÖR 2 ohne
  Düngeverbot), Lagerkapazität und Feldrandmiete, Gewässerabstände, Aufhebung der Roten Gebiete
  in Brandenburg als Schwebezustand markiert, Branntkalk im Öko-Landbau unzulässig,
  Kaliumchlorid natürlichen Ursprungs zulässig.
- `braugerste-beratung`: Anbau, Qualität, Ernte und Lagerung von Braugerste, ökologisch und
  konventionell; Vertragsmenge in der Anbauplanung. Korrigiert: N-Größen getrennt (Entzug,
  DüV-Bedarfswert, Düngebedarf), Vollbauchigkeit ist erwünscht, niedriges Protein im Öko-Anbau
  nicht selten, Sortenliste mit Stand Februar 2026, Trocknungstemperatur nach Eingangsfeuchte.
  Neu: Fruchtfolgeplatz als Obergrenze der Fläche, Fusarium und DON nach Mais als Vorfrucht,
  Nmin aus dem Profil für die Schlagwahl. Quellen in `references/quellen.md`.
- `agrarantrag-bb-gis`: Agrarantrag Brandenburg mit QGIS und QField, Plausibilitätsprüfung des
  Nutzungsnachweises mit `scripts/nn_check.py` (pyshp, shapely); Abgleich mit dem Profil. GLÖZ 8
  ohne Pflichtbrache.
- `feldbegehung`: Begehung und mobile Erfassung mit QField, von der Planung bis zum
  Begehungsprotokoll; Widget-Regeln und Fundortschutz im Skill selbst.
- `bodenprobenverfahren-aufnehmen`: ein neues Boden- oder Pflanzenanalyse-Verfahren in eine
  Bodenproben-Pipeline aufnehmen; beschreibt die Rollen einer Pipeline dieser Bauart, ihre
  Entscheidungsregeln und Fallen. Die konkrete Pipeline ist Eingabe (Profil und LIESMICH).

### Changed
- `betriebsprofil`: Die Vorlage kennt den Vermerk `— bestätigt <wer>, <Datum>` für einzelne Werte
  in vorbefüllten Abschnitten und das Feld „Saattermin und Saatstärke“ unter Kulturen im Fokus;
  `braugerste-beratung` liest Nmin aus `## 5 Analytik`.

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
