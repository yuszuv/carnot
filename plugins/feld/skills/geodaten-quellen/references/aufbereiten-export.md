# Aufbereiten & Ausgeben

Beschaffte Rohdaten sind selten direkt die gewünschte Ausgabe. Hier geht es
darum, sie in **genau das Format und CRS zu bringen, das der Nutzer nennt** —
typisch: schlankes GeoJSON für eine Web-/d3-Karte und/oder ein GeoPackage fürs
QGIS-Projekt. Die Einbindungsvorgabe des Nutzers ist bindend; wenn keine genannt
ist, GeoJSON (Web) bzw. GPKG (QGIS/Feld) als Default.

## Die vier Schritte

1. **Generalisieren für den Zielmaßstab.** Für kleine Maßstäbe (Web-Übersicht,
   ~1:2,5 Mio) müssen Geometrien vereinfacht werden — sonst riesige Dateien und
   zappelnde Linien. Faustregel Toleranz ≈ 300–500 m für 1:2,5 Mio.
2. **Topologie sauber halten.** Linien vorher per `dissolve`/merge auf `ref`/
   `name` zusammenfassen, damit sie nicht in Einzelsegmente zerhackt sind.
   Geometrien validieren.
3. **Attribute ausdünnen.** Nur die gebrauchten Felder, kurze ASCII-Namen. Das
   spart Größe und macht die Web-Nutzung einfach.
4. **Exportieren** ins Zielformat/-CRS mit gesetzter Koordinaten-Präzision und
   Größen-Budget (Ziel z. B. < 2 MB je Layer).

## Schritt 0 — `quelle.gpkg` erst beschaffen

Das Export-Muster unten beginnt bei einer fertigen `quelle.gpkg` mit den Layern
`bahn`/`strassen`/`gewaesser`. Fast immer ist das **Beschaffen dieser Layer der
eigentliche erste Teil der Aufgabe.** Für Verkehr/Gewässer ist OSM die
naheliegende Quelle — hier zwei Wege, plus der wichtige Sonderfall Flüsse.

### Weg A — Overpass (präzise, saubere Attribute)
Am besten, wenn man gezielt bestimmte Objekte mit ihren Tags will. Query in
Overpass Turbo (`overpass-turbo.eu`) mit `{{bbox}}` oder einem `area`, als
GeoJSON exportieren, dann ins GPKG mit Attribut-Mapping. Aufruf aus der Shell
(POST, User-Agent, jq nach GeoJSON): `global-offen.md`.

```sh
# Beispiel-Query (Bahn im Ausschnitt), in Overpass Turbo -> Export GeoJSON:
#   [out:json][timeout:120];
#   ( way["railway"="rail"]({{bbox}}); );
#   out geom;

# GeoJSON -> quelle.gpkg, Layer 'bahn', Tags auf Zielattribute mappen:
ogr2ogr -f GPKG quelle.gpkg bahn_overpass.geojson -nln bahn -dialect sqlite -sql "
  SELECT geometry AS geom,
         name,
         CASE WHEN usage='main' THEN 1 ELSE 2 END          AS rang,
         CASE WHEN electrified IN ('contact_line','yes','rail') THEN 1 ELSE 0 END AS elektr
  FROM bahn_overpass"
```
(Ob `usage`/`electrified` als Spalten auftauchen, hängt vom GeoJSON-Export ab;
Overpass Turbo schreibt alle Tags als Properties, dann klappt das Mapping.)

### Weg B — Geofabrik-PBF (Bulk, ganze Region)
Für größere Gebiete den Länderauszug ziehen (`download.geofabrik.de`, z. B.
`romania-latest.osm.pbf` fürs Banat). GDAL liest `.osm.pbf` mit den Layern
`points`/`lines`/`multipolygons`. Damit Tags wie `ref`/`electrified` als Felder
erscheinen, eine `osmconf.ini` referenzieren (GDAL bringt eine mit; Pfad je nach
Installation, Arch: `/usr/share/gdal/osmconf.ini` — Kopie anlegen und bei
`[lines] attributes=` die gewünschten Tags ergänzen):

```sh
export OSM_CONFIG_FILE=./osmconf.ini   # angepasste Kopie mit ref,usage,electrified,waterway

# Straßen (Autobahn/Europastraße) -> Layer 'strassen'
ogr2ogr -f GPKG quelle.gpkg romania-latest.osm.pbf -nln strassen -dialect sqlite -sql "
  SELECT geometry AS geom, ref,
         CASE WHEN highway='motorway' THEN 'a' ELSE 'e' END AS klasse,
         CASE WHEN construction IS NOT NULL THEN 'bau' ELSE '' END AS status
  FROM lines WHERE highway IN ('motorway','trunk') OR ref LIKE 'E%'"

# Bahn -> Layer 'bahn' (an bestehende GPKG anhängen)
ogr2ogr -f GPKG -update quelle.gpkg romania-latest.osm.pbf -nln bahn -dialect sqlite -sql "
  SELECT geometry AS geom, name,
         CASE WHEN usage='main' THEN 1 ELSE 2 END AS rang,
         CASE WHEN electrified IN ('contact_line','yes','rail') THEN 1 ELSE 0 END AS elektr
  FROM lines WHERE railway='rail'"
```

### Sonderfall Gewässer — OSM ist hier oft die falsche Wahl
Für kleinmaßstäbige Karten (1:2,5 Mio) sind OSM-`waterway`-Segmente zu
kleinteilig und zerhackt. Besser **schon generalisierte, benannte Hauptflüsse**:
- **Natural Earth 10m** `rivers_lake_centerlines` (`global-offen.md`) — benannte
  Flüsse, public domain, direkt brauchbar.
- **HydroRIVERS** (`weitere-themen.md`) — nach `ORD_FLOW`/`ORD_STRA` filtern für
  Haupt-/Nebenflüsse, Attribute inklusive.

Hauptstrom = `rang 1`, große Nebenflüsse = `rang 2` (im Beispiel Banat: Donau;
Theiß, Mieresch/Mureș, Temesch/Timiș …). Beispiel aus Natural Earth ins GPKG:

```sh
# Beispiel Banat: Donau als Hauptstrom, für andere Gebiete den Namen tauschen
ogr2ogr -f GPKG -update quelle.gpkg ne_10m_rivers_lake_centerlines.shp -nln gewaesser \
  -dialect sqlite -sql "
  SELECT geometry AS geom, name,
         CASE WHEN name LIKE '%Danube%' OR name LIKE '%Donau%' THEN 1 ELSE 2 END AS rang
  FROM ne_10m_rivers_lake_centerlines
  WHERE name IS NOT NULL"
```

Danach steht `quelle.gpkg` mit `bahn`/`strassen`/`gewaesser` — und das
Export-Muster unten greift.

## Die -simplify-Einheiten-Falle (wichtig)

`ogr2ogr -simplify` und QGIS „Vereinfachen" interpretieren die Toleranz in den
**Einheiten des Quell-Layers** (die Vereinfachung passiert vor der Umprojektion):
- Quell-CRS geographisch (EPSG:4326, z. B. OSM/Natural Earth) → Toleranz in
  **Grad** (0,004° ≈ 400 m auf mittlerer Breite).
- Quell-CRS metrisch (25832/25833/3035/3857) → Toleranz in **Metern** (400).

Also: erst wissen, in welchem CRS die **Quelle** liegt, dann die Toleranz passend
wählen. Wer 0,004 wählt, aber eine metrische Quelle hat, vereinfacht praktisch
nichts (0,004 m); wer 400 wählt, aber eine 4326-Quelle hat, kollabiert alles
(400° ist sinnlos groß).

**Sicherster Weg bei Unsicherheit:** in einem metrischen CRS vereinfachen (dort
ist die Toleranz greifbar „in Metern") und *danach* nach 4326 exportieren — dann
gibt es keine Einheiten-Verwirrung:
```sh
ogr2ogr -f GPKG tmp_simpl.gpkg quelle.gpkg bahn -t_srs EPSG:3035 -simplify 400
ogr2ogr -f GeoJSON -t_srs EPSG:4326 -lco COORDINATE_PRECISION=4 -lco RFC7946=YES \
  -select "name,rang,elektr" bahn.geojson tmp_simpl.gpkg bahn
```

## Kanonisches Export-Muster (GeoJSON für Web/d3)

Ziel: GeoJSON (RFC 7946), **EPSG:4326, ohne Z** (d3 projiziert selbst),
generalisiert, 4 Nachkommastellen, nur die gebrauchten Attribute.

**Toleranz an die Quelle anpassen (siehe Falle oben):** Die Beispiele setzen
`-simplify 0.004`, weil die typische Web-Quelle (OSM, Natural Earth) in **4326**
vorliegt — 0,004° ≈ 400 m. Liegt `quelle.gpkg` dagegen in einem **metrischen**
CRS, stattdessen `-simplify 400` verwenden (oder den sicheren Zwei-Schritt-Weg
von oben nehmen).

```sh
# Bahn: name, rang (1=Magistrale,2=weiter), elektr (0/1)
ogr2ogr -f GeoJSON -t_srs EPSG:4326 \
  -simplify 0.004 -lco COORDINATE_PRECISION=4 \
  -select "name,rang,elektr" \
  bahn.geojson quelle.gpkg bahn

# Straßen: ref (A1,E60), klasse (a=Autobahn,e=Europastraße), status (leer/bau)
ogr2ogr -f GeoJSON -t_srs EPSG:4326 \
  -simplify 0.004 -lco COORDINATE_PRECISION=4 \
  -select "ref,klasse,status" \
  strassen.geojson quelle.gpkg strassen

# Gewässer: name, rang (1=Hauptstrom, im Beispiel Donau; 2=große Nebenflüsse)
ogr2ogr -f GeoJSON -t_srs EPSG:4326 \
  -simplify 0.004 -lco COORDINATE_PRECISION=4 \
  -select "name,rang" \
  gewaesser.geojson quelle.gpkg gewaesser
```

Bei **metrischem Quell-CRS** stattdessen `-simplify 400` (Meter). `-lco
RFC7946=YES` erzwingt zusätzlich strikt RFC-7946-konformes GeoJSON (4326, keine
Fremd-CRS-Header). Für „kein Z" bei 3D-Quellen `-dim XY` ergänzen.

`scripts/to_web_geojson.sh` kapselt genau dieses Muster (inkl. Einheiten-Falle,
optionalem parallelem GPKG-Export und Größen-Check).

## dissolve/merge vor dem Export

Wenn Linien in Segmente zerfallen (typisch bei OSM/WFS), vorher zusammenfassen —
sonst wird `-simplify` je Segment angewandt und Knoten bleiben:

```sh
# nach 'ref' (bzw. 'name') auflösen, dann exportieren
ogr2ogr -f GPKG merged.gpkg quelle.gpkg -dialect sqlite \
  -sql "SELECT ST_LineMerge(ST_Union(geom)) AS geom, ref
        FROM strassen GROUP BY ref"
```

In QGIS: `Vektor → Geometrie-Werkzeuge → Vereinfachen` (Toleranz 400 m) und
`Vektor → Geoverarbeitung → Auflösen` (Feld `ref`/`name`).

## Parallel dasselbe als GeoPackage (fürs QGIS-Paket)

Für QGIS/QField die Layer zusätzlich als eine GPKG, im Original-CRS oder 3035 —
GPKG darf ruhig ungenerelisiert/voll sein, weil QGIS damit umgeht:

```sh
ogr2ogr -f GPKG paket.gpkg quelle.gpkg bahn -nln bahn
ogr2ogr -f GPKG -update paket.gpkg quelle.gpkg strassen -nln strassen
ogr2ogr -f GPKG -update paket.gpkg quelle.gpkg gewaesser -nln gewaesser
# optional nach 3035 umprojizieren: -t_srs EPSG:3035
```

## GUI-Weg (QGIS)

Rechtsklick auf den Layer → „Exportieren → Objekte speichern als…":
Format GeoJSON, KBS EPSG:4326, unter „Layer-Optionen" `COORDINATE_PRECISION=4`
(und ggf. `RFC7946=YES`). Vorher `Vektor → Geometrie-Werkzeuge → Vereinfachen`
(Toleranz 400 m im metrischen CRS) und ggf. „Auflösen".

## Attribut-/Layer-Konventionen für Web

- Feldnamen **kurz, ASCII, klein** (`name`, `rang`, `ref`, `klasse`, `ew`).
- Kategorien als kleine Codes (`rang` 1/2, `klasse` a/e, `elektr` 0/1) statt
  langer Klartext-Strings — spart Größe, einfacher in d3-Styles.
- Ränge/Klassen so wählen, dass die Web-Karte darüber filtern/stylen kann
  (z. B. `rang=1` dick, `rang=2` dünn).

## Größen-Budget prüfen

Nach dem Export Dateigröße checken; Ziel z. B. < 2 MB je Layer. Wenn zu groß:
Toleranz erhöhen, Attribute weiter kürzen, Präzision auf 3–4 Stellen, oder
kleinere Ränge weglassen. Bei zu grob wirkenden Linien Toleranz senken.
