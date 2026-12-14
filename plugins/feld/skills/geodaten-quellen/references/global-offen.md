# Global & offen (Basis, Ausland, Lückenfüller)

Weltweit nutzbare freie Quellen. Für Detailschärfe in DE/BB/RLP/RO immer zuerst
die Landesreferenz prüfen; diese hier sind für Übersicht, Ausland und wo
amtliche Daten fehlen. **Meist EPSG:4326** (Copernicus-Paneuropa 3035).
Verifikationsstand August 2026.

## Natural Earth — Weltbasiskarte (klein­maßstäbig)
- Länder, Städte, Küsten, Flüsse, Meerestiefen in 1:10m, 1:50m, 1:110m; CRS 4326.
- **Lizenz: Public Domain** (keine Namensnennung nötig). Nicht für lokale Detailkarten.
- Details, Maßstäbe, Sichten eines Staats, deutsche Namen → `welt.md`.

## OpenStreetMap

### Geofabrik — fertige Länder-/Regionsauszüge
- Portal: `https://download.geofabrik.de/`
- Beispiele: `europe/germany/brandenburg.html`, `europe/germany/rheinland-pfalz.html`,
  `europe/romania.html`, `europe/serbia.html`
- Format: `.osm.pbf` (kompakt), `.shp.zip` (Themen-Shapefiles, direkt in QGIS)
- CRS: 4326. **Lizenz: ODbL** — „© OpenStreetMap contributors", Share-Alike.
- Nutzung: großer Datenbestand (Straßen, Gebäude, POIs, Landnutzung, Gewässer)
  für eine Region; danach selbst clippen.

### Overpass / Overpass Turbo — gezielte Feature-Abfragen
Geprüft Dezember 2026. Andere Referenzen verweisen für den Aufruf hierher.
- Web-IDE: `https://overpass-turbo.eu/`; Export als GeoJSON → direkt in QGIS.
- API: `https://overpass-api.de/api/interpreter`. Aus der Shell **immer als POST**
  (Query im Body, lange GET-URLs reißen Längenlimits) und **mit User-Agent**: ohne
  antwortet der Server mit **406**.
  ```bash
  curl -s --retry 4 --retry-delay 15 -A 'mein-projekt/1.0' \
    -X POST --data-binary @abfrage.overpassql \
    https://overpass-api.de/api/interpreter -o s.json
  jq -e .elements s.json > /dev/null &&     # bricht ab, wenn kein JSON kam
  jq '{type:"FeatureCollection",features:[.elements[]
      |{type:"Feature",properties:.tags,
        geometry:{type:"Point",coordinates:[(.lon//.center.lon),(.lat//.center.lat)]}}]}' \
    s.json > s.geojson
  ```
  Das `jq` macht Punkte; Wege und Relationen mit `out center;` abfragen, dann trägt
  der Punkt ihren Mittelpunkt. Linien und Flächen über Overpass Turbo oder QuickOSM.
- **Unter Last** antwortet der Server mit 502, 504 oder 429; `--retry` wartet und
  wiederholt. Sonst einen Mirror aus dem OSM-Wiki (Seite „Overpass API“), etwa
  `https://maps.vk.com/osm/tools/overpass/api/interpreter`. Mirror-Antworten prüfen:
  `overpass.private.coffee` gab im Test Status 200 mit einer HTML-Fehlerseite statt
  JSON; das `jq -e` oben fängt das ab. Früher genannte Mirrors, die nicht mehr im
  Wiki stehen, nicht verwenden.
- Ausschnitt: in Overpass Turbo Query mit `{{bbox}}`-Platzhalter, Kartenausschnitt
  zoomen, ausführen. Beispiel (Aussichtspunkte im Ausschnitt):
  ```
  [out:json][timeout:60];
  ( node["tourism"="viewpoint"]({{bbox}}); );
  out center;
  ```
  Umkreis (1 km um Loreley-Felsen ~50.139N 7.729E), auch für die Shell:
  ```
  [out:json];
  node(around:1000, 50.1390, 7.7290)["tourism"];
  out;
  ```
- CRS 4326. Lizenz ODbL.

### QuickOSM (QGIS-Plugin)
- QGIS → Erweiterungen → „QuickOSM". Key/Value-Maske („amenity = restaurant" in
  Region oder „im Kartenausschnitt/Canvas Extent"). Ergebnis als Vektor-Layer.
- Schnellster Weg zu thematisch gefilterten OSM-Layern für einen lokalen Ausschnitt.

## Wikidata SPARQL — Objekte mit Koordinaten + Attributen
- GUI: `https://query.wikidata.org/` · Endpoint: `https://query.wikidata.org/sparql`
- Export als GeoJSON (Download-Menü) → in QGIS. CRS 4326. **Lizenz: CC0.**
- Umkreis (10 km um Loreley):
  ```sparql
  SELECT ?item ?itemLabel ?coord WHERE {
    SERVICE wikibase:around {
      ?item wdt:P625 ?coord.
      bd:serviceParam wikibase:center "Point(7.729 50.139)"^^geo:wktLiteral.
      bd:serviceParam wikibase:radius "10".
    }
    SERVICE wikibase:label { bd:serviceParam wikibase:language "de,en". }
  }
  ```
- In einer Verwaltungseinheit (rekursiv über P131*):
  ```sparql
  SELECT ?item ?itemLabel ?coord WHERE {
    ?item wdt:P131* wd:Q167518 ; wdt:P625 ?coord .   # QID der Einheit prüfen!
    SERVICE wikibase:label { bd:serviceParam wikibase:language "ro,de,en". }
  }
  ```

## GeoNames — weltweite Ortsnamen
- Portal: `https://www.geonames.org/` · Bulk: `https://download.geonames.org/export/dump/` (z. B. `RO.zip`, `DE.zip`)
- Format: Tab-CSV → in QGIS „Getrennte Texte", Lon/Lat als Punkte. CRS 4326.
- Lizenz: CC BY 4.0. Download ohne Login; API mit kostenlosem Benutzernamen.

## Copernicus / ESA (Höhe, Landbedeckung, Satellit)

### Copernicus DEM GLO-30 (30 m, global, aktuell)
- AWS Open Data (kein Login): `https://copernicus-dem-30m.s3.amazonaws.com/readme.html`,
  Registry `https://registry.opendata.aws/copernicus-dem/`
- Copernicus Data Space: `https://dataspace.copernicus.eu/` (Collection „COP-DEM", Login)
- Format: Cloud-Optimized GeoTIFF (COG) über HTTPS/`/vsis3/`. CRS 4326 (EGM2008-Höhen).
- Nutzung: bester freier Höhenlayer fürs Ausland (Banat) und als DE-Fallback.
- **FABDEM** (`data.bris.ac.uk`) ist ein GLO-30-Derivat, aus dem Bäume/Gebäude
  herausgerechnet sind → echtes „bare earth"-DGM, ideal für Hydrologie/Abflusswege.
  Frei für nicht-kommerzielle Nutzung (Lizenz prüfen).

### CORINE Land Cover / High Resolution Layers
- Portal: `https://land.copernicus.eu/en/products` · EEA-Datahub `https://www.eea.europa.eu/en/datahub`
- CLC: 44 Klassen, Referenzjahre bis 2018 (+ CLC+ Backbone). HRL: Versiegelung,
  Tree Cover, Grassland, Water & Wetness.
- Format: Vektor (GDB/GPKG) + Raster (GeoTIFF), teils WMS. CRS 3035.
- Lizenz: Copernicus (frei, Namensnennung). Download meist mit kostenlosem Login.
- Amtliche CLC-Legende (`.qml`/`.clr`) mitladen, dann stimmen Farben/Klassennamen.

### ESA WorldCover 10 m — feinste globale Landbedeckung
- Portal: `https://esa-worldcover.org` · als Cloud-Optimized-GeoTIFF / STAC.
- 11 Klassen, 10 m, weltweit (2020/2021). CRS 4326. Frei mit Namensnennung.
- Nutzung: wenn CORINE (100 m, 2018) zu grob ist — z. B. Acker/Wald/Siedlung fein
  trennen. In QGIS per STAC-Browser-Plugin oder Direktdownload. Deckt Banat/Loreley.

### Sentinel-2 (optisch, 10 m)
- Copernicus Data Space Ecosystem: `https://dataspace.copernicus.eu/` (Login).
  Der alte SciHub ist abgeschaltet. Sentinel Hub für WMS/WMTS-Streaming.

## OpenTopography — DEM-Ausschnitte auf Abruf
- Portal (Rechteck ziehen): `https://portal.opentopography.org/raster`
- Global-DEM-API: `https://portal.opentopography.org/API/globaldem`
  (`?demtype=COP30&south=&north=&west=&east=&outputFormat=GTiff&API_Key=…`)
- Datensätze: SRTM GL1/GL3, Copernicus GLO-30/90, NASADEM, ALOS. Ausgabe GeoTIFF, 4326.
- **API-Key nötig** (kostenlos, Rate-Limit 50–250 Calls/Tag). Schnellster Weg zu
  einem sauberen DEM-Ausschnitt für einen Ort.

## Overture Maps — moderne OSM+-Basis
- AWS: `s3://overturemaps-us-west-2/release/<datum>/` · Doku: `https://docs.overturemaps.org/`
- CLI: `pip install overturemaps` → `overturemaps download --bbox=… -f geojson --type=place`
- Themen: places, buildings, transportation, addresses, base, divisions.
- Format: GeoParquet (QGIS ab GDAL ≥ 3.8). CRS 4326. Lizenz CC BY / ODbL.
- **Release-Datum in der URL aktuell halten** (nur ~60 Tage vorgehalten).

## Katalog-/Datensatzsuche (INSPIRE & Co.)
- **Das INSPIRE-Geoportal der EU (`inspire-geoportal.ec.europa.eu`) ist seit
  ~Juli 2026 abgeschaltet.** Nachfolge: **`data.europa.eu`** (Geospatial-/
  High-Value-Datasets-Suche) und **`opendatacat.net`** (OGC API Records).
- Ausführlich — Kataloge (DE/BB/RLP/RO), QGIS-MetaSearch, Bewertungsheuristik und
  das Kochrezept „vage Frage → geladener Layer": siehe `datensaetze-entdecken.md`.

## Lizenz-Kurzreferenz
| Quelle | Lizenz | Login |
|---|---|---|
| Natural Earth | Public Domain | nein |
| Geofabrik / Overpass / QuickOSM | ODbL | nein |
| Wikidata | CC0 | nein |
| GeoNames | CC BY 4.0 | API: ja |
| Copernicus DEM GLO-30 | Copernicus (frei) | AWS: nein |
| CORINE / HRL | Copernicus (frei) | Download: ja |
| OpenTopography | je Datensatz | API-Key: ja |
| Overture | CC BY / ODbL | nein |
