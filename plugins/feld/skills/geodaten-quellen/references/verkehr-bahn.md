# Verkehr & Bahn (Strecken, Bahnhöfe, Haltestellen, Liniennetze, GTFS)

Geodaten zu Schiene und ÖPNV. Für Detailschärfe zuerst OSM (dichtestes,
aktuellstes Netz), amtliche/Betreiber-Quellen ergänzend. **Meist EPSG:4326.**
Verifikationsstand August 2026.

## OpenStreetMap — das Rückgrat für Verkehrsgeometrie
- **Gleise (Linien):** `railway=rail` (Haupt-/Nebenbahn), zusätzlich
  `railway=light_rail|tram|subway|narrow_gauge`. `usage=main|branch`,
  `electrified=*`, `gauge=*`, `maxspeed=*` als Attribute.
- **Bahnhöfe/Halte (Punkte):** `railway=station` (Bahnhof), `railway=halt`
  (Haltepunkt), `public_transport=station`. Namen in `name`, lokal `name:de` etc.
- **Linien/Relationen:** `route=train|subway|tram|bus` und
  `type=route_master` — die eigentliche Linienführung inkl. Reihenfolge der Halte.
  Aus Relationen wird die *Linie*, aus `railway=rail` die *Infrastruktur*.

### Wege, an die OSM-Daten zu kommen
- **Geofabrik-Shapefiles** (fertig, ohne pbf-Verarbeitung): pro Land, Themen-Shapes
  `gis_osm_railways_free_1.shp` (Gleise) und `gis_osm_transport_free_1.shp`
  (Bahnhöfe/Halte/Stops). Download `…-latest-free.shp.zip`, dann clippen:
  ```bash
  ogr2ogr -f GeoJSON gleise.geojson gis_osm_railways_free_1.shp \
    -spat <W> <S> <E> <N> -where "fclass IN ('rail')" -t_srs EPSG:4326
  ```
- **Overpass** für gezielte, kleine Auszüge (Bahnhöfe eines Korridors). Aufruf
  als POST mit User-Agent, Umwandlung nach GeoJSON und Mirrors: `global-offen.md`.
  Query-Muster (Bahnhöfe nach Namen, `out center;` für Wege/Relationen):
  ```
  [out:json][timeout:90];
  ( node["railway"="station"]["name"="Sighișoara"]; … );
  out center;
  ```
- **QuickOSM** (QGIS-Plugin) für dasselbe im Canvas-Ausschnitt ohne Kommandozeile.
- Lizenz überall **ODbL** — „© OpenStreetMap contributors", Namensnennung Pflicht.

## GTFS — Fahrplan mit Geometrie (Halte, Linien, Zeiten)
- **Was:** GTFS-Feeds enthalten `stops.txt` (Haltepunkte mit lat/lon),
  `shapes.txt` (Linienverläufe), `routes/trips/stop_times` (Fahrplan).
- **Woher:** Mobility Database `https://mobilitydatabase.org/`, Transitland
  `https://www.transit.land/` (Feed-Registry, weltweit). National oft über
  offene Daten der Verkehrsverbünde/Ministerien.
- **In QGIS:** `stops.txt` als „Getrennte Texte" (Lon/Lat → Punkte, 4326);
  `shapes.txt` per `shape_id` zu Linien aggregieren (Processing „Punkte zu Pfad").
- Nutzung: Haltestellennetz und Liniengeometrie, wenn OSM-Relationen lückig sind.

## Nationale Bahn-/Fahrplanportale
- **Rumänien (CFR/InfoFer):** Fahrplan `mersultrenurilor.infofer.ro`, Buchung
  `bilete.cfrcalatori.ro`, Tarife/Angebote `cfrcalatori.ro`. **Achtung:** die
  InfoFer-Routenseiten sind **client-gerendert** — reiner HTML-Abruf liefert nur
  eine Hülle; Zeiten dort nur über die JS-App/Buchungsmaschine (Browser) oder die
  Live-Zugabfrage per Zugnummer, als Datei über den offenen Fahrplan (nächster Punkt).
  Netz-Geometrie kommt aus OSM/Geofabrik, nicht von hier.
  Nationales CRS **EPSG:3844 (Stereo70)**.
- **Rumänien, offener Fahrplan:** Informatică Feroviară (InfoFer) stellt den
  Jahresfahrplan je Bahnunternehmen als XML auf `data.gov.ro` (Suche „mers tren“;
  CFR Călători: Datensatz `mers-tren-sntfc-cfr-calatori-s-a`, eine Datei je
  Fahrplanjahr seit 2013/14, 2026/27 gilt 13.12.2026–11.12.2027). Lizenz
  **OGL-ROU-1.0** (ein Datensatz CC BY 4.0). Inhalt: Züge mit Trassen aus
  Abschnitten (`ElementTrasa`: Stationscodes und -namen, `OraP`/`OraS` in Sekunden
  ab Mitternacht, `Km` in Metern), **keine Koordinaten** — Halte über den Namen an
  OSM-Bahnhöfe binden. Geprüft Dezember 2026.
- **Deutschland (DB):** Reiseauskunft `int.bahn.de` (client-gerendert);
  Infrastruktur/Betriebsstellen offen bei **DB InfraGO / geo.deutschebahn.com**
  und im **Datenraum Mobilität / mobilithek.info** (u. a. GTFS-DE).
- **Muster überall:** *Fahrplan-Zeiten* = Portal/GTFS; *Netz-Geometrie* =
  OSM/Geofabrik oder amtliche Infrastrukturdaten. Nicht verwechseln.

## Wikidata — Bahnhöfe mit Attributen (CC0)
Sauberer, lizenzfreier Weg zu Bahnhofspunkten inkl. Eröffnungsjahr, Betreiber,
Codes. SPARQL (`query.wikidata.org`), Umkreis- oder Verwaltungs-Filter wie in
`global-offen.md`; Export als GeoJSON.

## Praxis-Stack „Bahnkorridor"
1. **Infrastruktur:** Geofabrik `gis_osm_railways` → auf Korridor-BBox clippen.
2. **Bahnhöfe:** Overpass (POST, nach Namen) **oder** `gis_osm_transport`.
3. **Linie/Reihenfolge:** OSM `route=train`-Relation oder GTFS `shapes.txt`.
4. **Zeiten/Preise:** nationales Portal / Buchungsmaschine (Browser) — kein Geo.
5. **Ablage:** GeoPackage (mehrere Layer), Web-Export als schlankes GeoJSON.

Ist exakte Geometrie (noch) nicht greifbar, ist eine **schematische Linie über
gesicherte Bahnhofs-Stützpunkte** zulässig. Wie sie zu kennzeichnen und später zu
ersetzen ist, steht unter „Laufzeit & Grenzen“ in `SKILL.md`.

## Abgrenzung
Diese Referenz liefert *Verkehrs-Geodaten*. Das **Aussehen** (Bahnsignatur mit
Casing + Sprossen, Beschriftung) macht `kartengestaltung`. Fahrplan-/Tarif-**Fakten**
sind keine Geodaten und gehören in die Fachrecherche, nicht hierher.
