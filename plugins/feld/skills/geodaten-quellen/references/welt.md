# Welt — Länder, Meere, Flaggen, frühere Grenzen

Für Welt- und Kontinentkarten und ihre Rand-Tafeln (Flagge, Hauptstadt je Land).
Detail innerhalb eines Landes → die Landesreferenzen; Zahlen je Land (Fläche,
Einwohner) → statistik-quellen `references/welt.md`. **CRS 4326.**
Verifikationsstand Dezember 2026.

Standard ist der **Stand heute**. Wer den Stand eines Stichjahrs braucht (etwa um
eine gedruckte Karte nachzubauen), nimmt zusätzlich den Abschnitt „Früherer Stand“.

## Natural Earth richtig benutzen
- Letzte Release **5.1.2 vom 13. Mai 2022**, seither keine
  (`https://github.com/nvkelso/natural-earth-vector/releases`). Grenz- und
  Namensänderungen nach 2022 fehlen.
- Download je Thema:
  `https://naciscdn.org/naturalearth/<10m|50m|110m>/<cultural|physical>/<name>.zip`
  (Shapefile im ZIP; QGIS und GDAL lesen es direkt über `/vsizip/`). Das
  Komplett-GeoPackage `…/packages/natural_earth_vector.gpkg.zip` hat 446 MB: nur
  laden, wenn viele Themen gebraucht werden.
- **Maßstab je Format:** 110m für Weltübersicht und Web, 50m für Karten bis etwa
  A2, 10m für Wandkarten und als Quelle zum Generalisieren.
- Felder der Länder: `NAME_DE` (deutscher Name), `ADM0_A3` (Natural-Earth-Code,
  immer gefüllt), `ISO_A3_EH` und `ISO_A2_EH` (ISO mit Ausnahmen gefüllt, der
  Schlüssel für Joins), `ISO_A3` (lückenhaft, für Joins ungeeignet). Wert `-99`
  heißt „kein Code“. Join mit Zahlen: statistik-quellen
  `references/join-an-geometrie.md`, Abschnitt „Welt — ISO 3166“.

## Länder und Grenzen
- **Sicht eines Staats:** Natural Earth zieht strittige Grenzen so, wie ein
  bestimmter Staat sie anerkennt. Für deutsche Karten
  `ne_10m_admin_0_countries_deu.zip` (4,9 MB, 250 Flächen): Somaliland und
  Nordzypern sind dort Teil Somalias bzw. Zyperns, Kosovo und Westsahara eigene
  Flächen. 31 Sichten gibt es, alle nur in **10m**; 50m und 110m haben keine.
- **Kleiner Maßstab mit deutscher Sicht:** die 10m-Sicht laden und generalisieren,
  z. B. mit `scripts/to_web_geojson.sh -i /vsizip/ne_10m_admin_0_countries_deu.zip
  -l ne_10m_admin_0_countries_deu -o laender.geojson -s "NAME_DE,ADM0_A3,ISO_A3_EH,ISO_A2_EH"
  -t 0.05 -p 3` (ergibt etwa 1,1 MB). `ogr2ogr -simplify` vereinfacht jede Fläche
  für sich; an Nachbargrenzen können schmale Lücken entstehen. Für saubere
  gemeinsame Grenzen topologisch generalisieren (mapshaper oder GRASS
  `v.generalize`).
- `FCLASS_DE` ist nur gesetzt, wo die deutsche Sicht vom Standard abweicht (z. B.
  Kosovo `Admin-0 country`).
- **Hauptstädte:** `ne_10m_populated_places.zip` (2,8 MB, 7342 Punkte). Filter
  `ADM0CAP = 1` (200 Punkte, 196 Länder); `CAPIN` sagt, welche Rolle die Stadt
  hat. Mehrere Hauptstädte je Land (Bolivien, Côte d'Ivoire, Südafrika) von Hand
  entscheiden; Amsterdam hat `ADM0CAP = 1`, Den Haag `FEATURECLA = 'Admin-0
  capital alt'`. Felder `NAME_DE`, `ADM0_A3`, `POP_MAX`.
- **Verwaltungsebenen weltweit:** geoBoundaries (`https://www.geoboundaries.org/`),
  API `https://www.geoboundaries.org/api/current/gbOpen/<ISO3>/<ADM0…ADM5>/`
  liefert JSON mit `gjDownloadURL`, `simplifiedGeometryGeoJSON`,
  `boundaryLicense`, `boundarySource`. **Lizenz je Datensatz**, gemischt: meist CC BY,
  ODbL oder Public Domain, einzelne CC BY-SA, Datenlizenz Deutschland oder
  „Other“. Sie steht in `boundaryLicense` und muss zur Karte passen. Statt GADM,
  das nur nicht kommerziell genutzt werden darf.

## Meere und Relief
- **Natural-Earth-Bathymetrie:** Tiefenstufen als Flächen,
  `ne_10m_bathymetry_L_0` (0 m) bis `ne_10m_bathymetry_A_10000` (10 000 m),
  Zwischenstufen `K_200`, `J_1000`, `I_2000` … ; alle zusammen
  `10m/physical/ne_10m_bathymetry_all.zip` (15,6 MB). Gut für eine politische
  Weltkarte mit gestuftem Meer.
- **GEBCO_2026 Grid:** globales Raster (Land und Meer, 15 Bogensekunden).
  Gemeinfrei, Quelle muss genannt werden
  (`https://www.gebco.net/data-products/gridded-bathymetry/terms-of-use`).
  Download 4 GB (nicht für den Ausschnitt laden), dafür WMS
  `https://wms.gebco.net/mapserv?` mit `GEBCO_LATEST` und
  `GEBCO_LATEST_SUB_ICE_TOPO` (bei der Prüfung im Dezember 2026 zeitweise nicht
  erreichbar: später erneut versuchen).
- Höhen an Land in höherer Auflösung (Copernicus DEM): `global-offen.md`.

## Flaggen
- **Wikidata:** `P41` (Flaggenbild) am Land, `P298` (ISO 3166-1 alpha-3). Die
  aktuelle Flagge ist der Wert mit dem besten Rang (`wdt:P41`). Abfrage auf
  `https://query.wikidata.org/sparql` (POST, mit eigenem User-Agent):
  ```sparql
  SELECT ?iso3 ?flagge WHERE {
    VALUES ?iso3 { "DEU" "FRA" "LBY" }
    ?land wdt:P298 ?iso3 ;
          wdt:P41 ?flagge .
  }
  ```
  `?flagge` ist eine `Special:FilePath/<Datei>`-URL und liefert direkt das SVG.
  Für alle Länder den `VALUES`-Block weglassen.
- **Lizenz je Datei** über die Commons-API prüfen:
  `https://commons.wikimedia.org/w/api.php?action=query&titles=File:Flag%20of%20Germany.svg&prop=imageinfo&iiprop=extmetadata&iiextmetadatafilter=LicenseShortName&format=json`.
  Nationalflaggen sind meist gemeinfrei (Stichprobe DEU, LBY, MEX: „Public
  domain“); Flaggen mit Wappen einzeln prüfen.
- **flag-icons** (`https://github.com/lipis/flag-icons`, MIT, v7.8.0): ein
  einheitlicher SVG-Satz für den heutigen Stand, Dateien nach ISO-alpha-2 in
  `flags/4x3/` und `flags/1x1/` (z. B. `de.svg`, Kosovo `xk.svg`). Bequemer als
  Wikidata, wenn alle Flaggen gleich groß sein sollen. Dateinamen sind klein
  geschrieben, `ISO_A2_EH` groß (`DE`): vor dem Join umwandeln. `ISO_A2_EH = -99`
  (in `_deu` sechs Kleinstflächen wie Bir Tawil oder Akrotiri) hat keine Flagge.

## Früherer Stand (Stichjahr)
- **Grenzen: CShapes 2.0** (`https://icr.ethz.ch/data/cshapes/`), Staaten der
  Welt 1886–2019 (Europa ab 1816) mit Hauptstadt. **Lizenz CC BY-NC-SA 4.0:
  nicht für kommerzielle Karten.** Dateien `CShapes-2.0.zip` (13 MB),
  `CShapes-2.0.geojson` (26 MB), `CShapes-2.0.csv` (44 MB, Geometrie als WKT).
  Spalten `cntry_name`, `area`, `capname`, `caplong`, `caplat`, `gwcode`,
  `gwsdate`, `gwedate` (Datumsfelder). Stand eines Jahres (bis 2019), für 2008
  180 Staaten:
  ```bash
  ogr2ogr -f GPKG cshapes_2008.gpkg /vsizip/CShapes-2.0.zip \
    --config SHAPE_ENCODING CP1252 -nlt PROMOTE_TO_MULTI \
    -where "gwsdate <= '2008-07-01' AND gwedate >= '2008-07-01'"
  ```
  Als `-where` oder mit `-dialect sqlite`; in `-sql` mit dem Standard-Dialekt
  bricht OGR mit „Type mismatch“ ab. Die DBF ist CP1252 ohne `.cpg`
  („Léopoldville“), daher `SHAPE_ENCODING`.
- **Kein ISO-Feld**, nur `gwcode` (Gleditsch-Ward). Zuordnung zu ISO über die
  Tabelle des R-Pakets countrycode (GPL-3):
  `https://raw.githubusercontent.com/vincentarelbundock/countrycode/main/dictionary/codelist_without_cldr.csv`,
  Spalten `gwn` → `iso3c`, dazu `country.name.de`. Ohne ISO bleiben dort u. a.
  678 (Jemen, von Hand `YEM`), 347 (Kosovo, `XKX` bzw. Natural Earth `KOS`) und
  untergegangene Staaten (DDR 265, Jugoslawien 345, Tschechoslowakei 315).
- **Flaggen des Stichjahrs:** Wikidata `P41` mit den Qualifikatoren `P580`
  (Beginn) und `P582` (Ende):
  ```sparql
  SELECT ?iso3 ?flagge WHERE {
    ?land wdt:P298 ?iso3 ;
          p:P41 ?st .
    ?st ps:P41 ?flagge ;
        pq:P580 ?von .
    OPTIONAL { ?st pq:P582 ?bis }
    FILTER(?von <= "2008-07-01"^^xsd:dateTime &&
           (!BOUND(?bis) || ?bis > "2008-07-01"^^xsd:dateTime))
  }
  ```
  Ergibt für 2008 bei Libyen die grüne Flagge (1977–2011). Länder ohne
  `P580` fallen heraus: dort die heutige Flagge nehmen und prüfen.
- Zahlen des Stichjahrs: statistik-quellen `references/welt.md`.

## Lizenzen
| Quelle | Lizenz | Login |
|---|---|---|
| Natural Earth | Public Domain | nein |
| GEBCO Grid | Public Domain, Quelle nennen | nein |
| geoBoundaries gbOpen | je Datensatz (`boundaryLicense`) | nein |
| Wikimedia Commons (Flaggen) | je Datei, meist Public Domain | nein |
| flag-icons | MIT | nein |
| CShapes 2.0 | **CC BY-NC-SA 4.0** | nein |
| countrycode-Tabelle | GPL-3 | nein |

## Unbestätigt
- Ob alle 31 Natural-Earth-Sichten dieselben Felder haben wie `_deu` (geprüft nur
  `_deu`).
- geoBoundaries CGAZ (zusammengesetzte Weltdatei) ist auf
  `https://www.geoboundaries.org/globalDownloads.html` verlinkt, Inhalt und Lizenz
  nicht geprüft.
