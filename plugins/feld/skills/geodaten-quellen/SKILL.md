---
name: geodaten-quellen
description: >-
  Beschafft und erschließt frei zugängliche Geodaten als Layer für QGIS 4,
  QField 4 und Web: Quelle finden, Daten ziehen, aufbereiten, einbinden.
  Für Orthophotos/DOP, Höhenmodelle, Basiskarten, Grenzen, Flurstücke/ALKIS,
  Feldblöcke, Landnutzung, OpenStreetMap, Bahn/ÖPNV (GTFS), Schutzgebiete
  (Natura 2000, NSG/LSG), Artenverbreitung (GBIF), Boden/Humus, Klima (DWD),
  Gewässer, historische Karten, Weltkarten (Natural Earth, Flaggen, frühere
  Grenzen), Katalogsuche (data.europa.eu, GDI-DE). Quellen u. a. BKG,
  Geobroker BB, LVermGeo/LANIS RLP, BfN, ANCPI, OSM, Copernicus, via
  WMS/WFS/OAPIF/XYZ, Download, API. Export GeoJSON (EPSG:4326) oder GeoPackage;
  respektiert die vorgegebene Einbindungsart. Schwerpunkte Deutschland,
  Brandenburg, Loreley/Diethardt (RLP), Banat (Rumänien), global. NICHT für:
  Kartengestaltung (kartengestaltung), Agrarantrag/NN-Prüfung
  (agrarantrag-bb-gis), Tabellen und Kennzahlen (statistik-quellen),
  Feldaufnahme mit QField (feldbegehung), fachliche Datenbewertung.
---

# Geodaten-Quellen erschließen und beschaffen

## Wozu dieser Skill

Die meiste Zeit im GIS geht nicht ins Kartenmachen, sondern in die Frage
*„woher kommen eigentlich die Daten?"*. Dieser Skill ist das Adressbuch und die
Werkstatt dafür: Er weiß, welche **frei zugängliche** Quelle für einen Zweck
und eine Region die richtige ist, wie man sie in **QGIS 4** anbindet und wie
man daraus einen Layer macht, der **offline in QField 4** funktioniert.

Drei Betriebsarten, je nach Anfrage — der **Beschaffer ist der Default**:

1. **Beschaffen (Standard)** — die Daten selbst ziehen (WFS→GeoPackage, Download,
   Overpass, Copernicus-Kachel), auf den Interessens­ausschnitt clippen, ins
   passende CRS bringen und als Datei ablegen. Sobald ein konkreter Ausschnitt,
   ein Zielformat oder eine gewünschte Einbindung genannt ist: **machen, nicht
   nur beraten.**
2. **Beraten** — wenn kein Ausschnitt/Ziel genannt ist oder die Person explizit
   nur wissen will, *woher*: die passende Quelle nennen, mit fertigen
   Verbindungsparametern (URL, Layername, CRS, Encoding) und ggf. einer
   `.qlr`-Layerdefinition zum Reinziehen.
3. **Aufbereiten & Ausgeben** — beschaffte Daten in die *gewünschte* Ausgabe
   bringen: generalisieren, dissolve/merge, Attribute ausdünnen, ins Zielformat
   und -CRS exportieren (GeoJSON für Web/d3, GeoPackage fürs QGIS-Paket,
   Shapefile nur wenn verlangt). Siehe `references/aufbereiten-export.md`.

**Die vorgegebene Einbindung respektieren.** Anfragen haben oft die Form „gib mir
Quelle X, damit ich sie in QGIS *auf diese Weise* einbinden kann" — dann liefert
der Skill genau diese Einbindung (z. B. WMS-Verbindung, XYZ-URL, GeoJSON in 4326,
GPKG in 3035), nicht eine selbst gewählte. Nur wenn keine Einbindung genannt ist,
wählt der Skill die sinnvollste und begründet sie kurz.

## Leitprinzipien

- **Frei vor proprietär.** Bevorzuge offene Daten (dl-de/by-2-0, CC BY, CC0,
  Public Domain, ODbL, Copernicus). Weise bei Auflagen kurz auf die
  Namensnennung hin. Eine Ausnahme mit Fallstrick ist **WDPA/Protected Planet**:
  frei nur für nicht-kommerzielle Nutzung, **keine Weiterverteilung der
  Rohdaten** — deshalb nur als globaler Notnagel, für Europa immer EEA Natura
  2000 vorziehen.
- **Amtlich/lokal vor global, wenn Detail zählt.** Für einen konkreten Schlag
  bei Diethardt oder im Oderbruch ist der Landesdienst (RLP bzw. Brandenburg)
  besser als Natural Earth. Global­quellen (Natural Earth, Copernicus,
  Overture) sind für Übersicht, Ausland und Lückenfüllen da.
- **Richtiges Land, richtiger Dienst.** Häufige Verwechslung: **Loreley und
  56355 Diethardt liegen in Rheinland-Pfalz** (Rhein-Lahn-Kreis), nicht in
  Brandenburg. Also LVermGeo RLP / LANIS RLP, nicht der Geobroker. Prüfe bei
  jeder Anfrage zuerst, in welchem Bundesland/Staat der Ausschnitt liegt.
- **GeoPackage ist das Zielformat.** Für Weitergabe und Feldeinsatz ist eine
  `.gpkg` (mehrere Layer + Stile in einer Datei, editierbar, offline) dem
  Shapefile und losen WFS-Verbindungen überlegen. `.qlr` nur für reine
  Online-Dienst­definitionen (WMS/XYZ) sinnvoll.
- **Nichts erfinden.** Wenn eine URL nicht sicher ist, sag das und verweise auf
  den Katalog (Geobroker, geoportal.de, data.europa.eu; siehe
  `references/datensaetze-entdecken.md`), statt eine plausible URL zu raten.
  Endpunkte ändern sich; im Zweifel GetCapabilities abrufen und prüfen.

## Laufzeit & Grenzen

Stand Dezember 2026. Beschaffung (`curl`, `ogr2ogr`/GDAL, Skripte) braucht eine
Shell mit freiem Netz; wie weit das trägt, hängt von der Laufzeit ab.

- **Claude Code / eigene Maschine:** echtes GDAL und curl, kein Netz-Allowlisting nötig.
  **Der bevorzugte Ort für Beschaffung.** Redaktion und Design gehen überall.
- **Claude-App / Cowork:** Die Sandbox-Shell erreicht externe Hosts nur, wenn
  sie freigegeben sind. Einzelnutzer: *Settings → Capabilities → Use the
  internet while making files → Allowed websites → Add a website*; Team und
  Enterprise: Admin unter *Allow network egress* bzw. *Domain allowlist*. Die
  Voreinstellungen decken nur Paketquellen und GitHub, also weder
  `overpass-api.de` noch Landes-WFS. **Dem Nutzer die freizugebenden Hosts
  nennen**, bevor ein Abruf scheitert.
- **Web Fetch in Cowork** läuft in der Desktop-App und nimmt nur eine URL, keine
  Header, keinen Body. Overpass deshalb **als POST aus der Shell** absetzen
  (Query im Body). Lange GET-URLs meiden; für das API-Tool `web_fetch` sind 250
  Zeichen dokumentiert, für Cowork ist keine Grenze dokumentiert.
- **Ohne Shell oder Netz:** Layer **kuratiert von Hand** anlegen (bekannte oder
  OSM-Koordinaten), mit den Attributen `quelle`, `konfidenz` und
  `schematisch=true` kennzeichnen und später per CLI durch die echte Geometrie
  ersetzen. Eine schematische Linie über gesicherte Stützpunkte ist nur als
  gekennzeichneter Zwischenstand zulässig.

Belege (Stand Dezember 2026):
[Cowork: Netzwerkzugriff](https://claude.com/docs/cowork/guide/network-access),
[Claude Desktop: Web-Tools](https://claude.com/docs/third-party/claude-desktop/web-tools),
[API: Web-Fetch-Tool](https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-fetch-tool).

## Arbeitsablauf

1. **Zweck und Ausschnitt klären.** Was für ein Datum (Luftbild, Höhe, Grenze,
   Schutzgebiet, OSM-Feature …) und für welchen Raum (Koordinaten, Ort, Schlag,
   Bounding-Box)? Ohne Ausschnitt bleibt es bei Beratung; mit Ausschnitt kann
   aktiv beschafft und geclippt werden.
2. **Region → Bundesland/Staat bestimmen.** Danach richtet sich die
   Referenzdatei (siehe unten). Im Zweifel Bundesland aus PLZ/Ort ableiten.
3. **Quelle wählen.** Die richtige Referenzdatei lesen und den passenden Dienst
   heraussuchen. Bei Schutzgebieten immer zusätzlich `naturschutz-schutzgebiete.md`.
4. **Einbindung klären.** Wurde eine Einbindungsart genannt (WMS-Verbindung,
   XYZ, GeoJSON in 4326, GPKG in 3035, …)? Dann ist das die Zielausgabe. Sonst
   die sinnvollste wählen (meist GPKG) und kurz begründen.
5. **Anbinden, beschaffen oder aufbereiten.**
   - *Beraten:* Verbindungsparameter geben; für Online-Dienste optional eine
     `.qlr` mit `scripts/make_qlr.py` erzeugen.
   - *Beschaffen:* Mit `scripts/wfs_to_gpkg.sh` (WFS/Vektor) bzw. den in den
     Referenzen genannten Download-/API-Wegen ziehen, auf BBox clippen, CRS
     setzen, als `.gpkg` ablegen.
   - *Aufbereiten & ausgeben:* Nach `references/aufbereiten-export.md`
     generalisieren, Attribute ausdünnen und ins Zielformat exportieren —
     GeoJSON für Web/d3 (`scripts/to_web_geojson.sh`) und/oder GPKG fürs
     QGIS-Paket.
6. **QField-tauglich machen (falls Feldeinsatz).** Nach
   `references/qgis-qfield-integration.md`: Vektor als GPKG-Snapshot,
   Rasterhintergründe (WMS/XYZ) vorab als Basemap rastern — online Dienste sind
   im Feld ohne Netz nicht verfügbar.
7. **Kurz dokumentieren.** Quelle, Dienst-URL, Layer, CRS, Lizenz/Nachweis und
   Abrufdatum nennen, damit die Herkunft nachvollziehbar bleibt.

## Referenzdateien

Lies gezielt die zur Region und Aufgabe passende Datei — nicht alle auf einmal.

| Datei | Wann lesen |
|---|---|
| `references/deutschland-bund.md` | Bundesweite Basis: BKG (TopPlusOpen, VG250, DGM200), basemap.de, geoportal.de/Katalogsuche. Immer, wenn ein deutschlandweiter oder länderübergreifender Hintergrund/Grenze gebraucht wird. |
| `references/brandenburg.md` | Alles in Brandenburg: Geobroker/LGB — DOP20c, DGM/DOM (1 m), WebAtlasDE, ALKIS/Flurstücke, Feldblöcke (DFBK). CRS 25833, ISO-8859-1-Fallstrick. |
| `references/rheinland-pfalz-loreley.md` | Loreley, 56355 Diethardt, Rhein-Lahn-Kreis, ganz RLP: LVermGeo RLP (DOP, DGM1-Download, TK, ALKIS), LANIS-Naturschutz, Einzellagen Weinbau (LWK), Hessen an der Landesgrenze. CRS 25832. |
| `references/banat-rumaenien.md` | Banat und Rumänien allgemein: ANCPI-Geoportal (Orthophoto, Verwaltung), rumänischer INSPIRE-WFS, plus die paneuropäischen Copernicus-Layer, die das Banat abdecken. |
| `references/global-offen.md` | Weltweit und als Lückenfüller: Natural Earth, OSM (Geofabrik/Overpass/QuickOSM), Wikidata SPARQL, GeoNames, Copernicus DEM, OpenTopography, CORINE, ESA WorldCover, Overture. |
| `references/welt.md` | Welt- und Kontinentkarten: Natural Earth mit deutscher Sicht und Namen, Meerestiefen, Flaggen, Hauptstädte, Grenzen eines früheren Jahres (CShapes). |
| `references/datensaetze-entdecken.md` | Wenn unklar ist, *welcher* Dienst existiert: Katalog-/Datensatzsuche über data.europa.eu (INSPIRE-Geoportal abgeschaltet), OpenDataCat, GDI-DE, MetaVer BB, geoportal.rlp.de, QGIS-MetaSearch — plus 60-Sekunden-Bewertung und Kochrezept „vage Frage → Layer". |
| `references/naturschutz-schutzgebiete.md` | Jede Schutzgebiets-Anfrage: BfN (bundesweit alle Kategorien), Länder-WFS (BB, RLP), EEA Natura 2000 (Europa), WDPA (global, mit Vorsicht). Plus BB-Fachdaten über Schutzgebietsflächen hinaus (Biotopkartierung/§30/LRT, Ökokonto/EKIS, Arten-MTB). |
| `references/arten-biodiversitaet.md` | „Verbreitung von Art X": GBIF (Occurrence-Punkte + API), IUCN-Range, EU-Art.17-10-km-Raster, LCIE (Großraubtiere), Natura-2000-Arten, iNaturalist. Kochrezepte als Beispiele (Wildbiene Osmia, Braunbär) — inkl. schutzsensibler Verortung. |
| `references/weitere-themen.md` | Fachthemen jenseits der Basis: Boden (BGR BÜK, LBGR Brandenburg Bodenwertzahlen/Grablöcher, SoilGrids, Humus/SOC: HUMUS1000OB, Thünen BZE-LW), Klima/Wetter (DWD Open Data/CDC/GeoServer, RADOLAN), Gewässer & Wasserwirtschaft (LfU BB Gewässernetz/ÜSG/HW, WISE, HydroRIVERS), historische Karten (LGB Messtischblätter/Schmettau, Habsburger Aufnahmen fürs Banat). |
| `references/verkehr-bahn.md` | Schiene & ÖPNV: Bahnstrecken, Bahnhöfe/Halte, Liniennetze — OSM (Geofabrik/Overpass), GTFS-Feeds (Mobility Database/Transitland), nationale Portale (CFR/InfoFer mit offenem XML-Fahrplan, DB InfraGO/mobilithek), Wikidata-Bahnhöfe. Netz-Geometrie vs. Fahrplan-Zeiten trennen. |
| `references/aufbereiten-export.md` | Beschaffte Daten in die gewünschte Ausgabe bringen: generalisieren/vereinfachen für einen Zielmaßstab, dissolve/merge, Attribute ausdünnen, GeoJSON für Web/d3 (4326, RFC 7946, Koordinaten-Präzision, Dateigröße) und GeoPackage fürs QGIS-Paket. Enthält das kanonische ogr2ogr-Export-Muster. |
| `references/qgis-qfield-integration.md` | Wie es in QGIS 4 reinkommt und offline auf QField 4: Data-Source-Manager, CRS-/Encoding-Regeln, `.qlr` vs. `.gpkg`, `layer_styles`, QFieldSync, Offline-Rasterung. |

## Skripte

Ausführbare Helfer im `scripts/`-Ordner. Sie kapseln das, was sonst jede
Beschaffung neu erfinden müsste. Vor Nutzung ggf. `gdal`/`ogr2ogr` und `curl`
voraussetzen (in QGIS-Umgebungen vorhanden).

- **`scripts/wfs_to_gpkg.sh`** — zieht einen WFS-/OAPIF-FeatureType als
  GeoPackage-Snapshot, optional auf eine Bounding-Box geclippt und ins
  Ziel-CRS umprojiziert. Der robuste Standardweg, um Online-Vektordaten
  offline- und QField-tauglich zu machen. Aufruf-Hilfe: Skript ohne Argumente
  starten.
- **`scripts/make_qlr.py`** — erzeugt eine `.qlr`-Layerdefinition für einen
  Online-Dienst (WMS, WMTS, XYZ oder WFS), die man in QGIS nur noch ins Projekt
  zieht. Trägt URL, Layer, CRS und Format ein. Für den Büro-/Online-Einsatz;
  für Offline lieber GPKG. Aufruf-Hilfe: `python make_qlr.py --help`.
- **`scripts/bbox_from_place.py`** — kleine Hilfe, um aus einem Ort/einer PLZ
  bzw. Koordinaten eine gepufferte Bounding-Box im gewünschten CRS zu bekommen,
  die dann `wfs_to_gpkg.sh` oder Download-APIs füttert.
- **`scripts/to_web_geojson.sh`** — exportiert einen GPKG-/Vektorlayer als
  schlankes GeoJSON für Web/d3: nach EPSG:4326, generalisiert (Toleranz je nach
  Zielmaßstab, mit der metrisch-vs-Grad-Falle), Koordinaten-Präzision gesetzt,
  Attribute per `-select` ausgedünnt — optional parallel dieselben Layer als
  GeoPackage. Kapselt das Muster aus `references/aufbereiten-export.md`.

Wenn ein Skript für einen Sonderfall nicht passt, ist der direkte
`ogr2ogr`-/`curl`-Aufruf aus der jeweiligen Referenzdatei der Fallback — die
Skripte sind Bequemlichkeit, kein Zwang.

## Abgrenzung zu den anderen Skills

Dieser Skill hört auf, sobald die Daten *da* sind. Das **Aussehen** der Karte
(Signaturen, Farben, Beschriftung, Druck) macht `kartengestaltung`. Der
**Agrarantrag** selbst — Nutzungsnachweis, Feldblock-Prüfung, Öko-Regelungen —
läuft über `agrarantrag-bb-gis` (dieser Skill liefert dort höchstens die
Referenz-Geometrien). Die **Feldbegehung** mit QField als Aufnahme-Workflow ist
`feldbegehung`; hier geht es nur darum, die richtigen Layer *für* die Begehung
bereitzustellen. Die fachliche Bewertung der Daten (Düngung, Sorten, Boden)
gehört in die jeweiligen Fach-Skills.
