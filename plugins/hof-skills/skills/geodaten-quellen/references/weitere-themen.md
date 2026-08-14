# Weitere Fachthemen — Boden, Klima, Gewässer, historische Karten

Fachdaten jenseits der Basis. Schwerpunkt DE/Brandenburg mit globalem Fallback.
Verifikationsstand August 2026. **Verlässliche Dienst-URLs im Zweifel aus dem
Katalog ziehen** (Geoportal BB, geobasis-bb.de/geodienste, DWD-Geodienste,
services.bgr.de) statt Mapproxy-Pfade zu raten. Deutsche Bundes-/Landesdienste:
frei (dl-de/by-2-0 bzw. GeoNutzV), ohne Registrierung, sofern nicht anders vermerkt.

## Boden

### BGR — bundesweit (services.bgr.de)
- **BÜK200** (Bodenübersicht 1:200.000): WMS `https://services.bgr.de/wms/boden/buek200/?SERVICE=WMS&REQUEST=GetCapabilities`; ArcGIS-REST `https://services.bgr.de/arcgis/rest/services/boden/buek200/MapServer`
- **BÜK1000 / BÜK1000N** (nutzungsdifferenziert): `https://services.bgr.de/wms/boden/buek1000de/?SERVICE=WMS&REQUEST=GetCapabilities`
- **Bodeneigenschaften** (nutzbare Feldkapazität, Durchwurzelungstiefe, KAK, Humus …): `https://services.bgr.de/wms/boden/bodeneigenschaften/?SERVICE=WMS&REQUEST=GetCapabilities`
- **Bodengefährdungen** (Wind-/Wassererosion, Verdichtung): `https://services.bgr.de/wms/boden/bodengefaehrdungen/?SERVICE=WMS&REQUEST=GetCapabilities`
- CRS 25832/25833/4326/3857. Lizenz GeoNutzV / dl-de/by-2-0.
- Nutzung: überörtliche Standortcharakterisierung DE. Reichsbodenschätzung
  bundesweit gibt es NICHT als BGR-WMS — die liegt auf Länderebene (s. u.).

### Brandenburg — LBGR (über Geoportal/Geobroker)
- **Bodenkarten BB** (WMS-LBGR-BOKARTEN): Layer BÜK300 (`grundk_buek300`),
  Profilpunkte (`profilaufnahmepkt_buek300`), MMK (`mmk`), BK50 (`bk50`).
- **Grablöcher der Bodenschätzung** (WMS-BOGRABLOECHER): `gl_m_sch` (mit
  Schichten), `gl_o_sch` (ohne).
- **Bodenwertzahlen / Ertragspotenzial** (Acker-/Bodenzahl aus Bodenschätzung).
- Zugang: exakte GetCapabilities über Geoportal Brandenburg
  (`geoportal.brandenburg.de`, Suche „Boden") bzw. Geobroker-Produktseite; die
  Dienste laufen über den LGB-GeoServiceCenter (`maps.brandenburg.de` /
  `isk.geobasis-bb.de`). CRS 25833. dl-de/by-2-0.
- **Nutzung (Öko-Betrieb, parzellenscharf):** Bodenwertzahlen + Grablöcher sind
  die relevantesten; BÜK300/MMK für die überörtliche Einordnung. Für
  Standort-/Ertragsfragen dann an die Fach-Skills (`duengeberatung`,
  `braugerste-beratung`) übergeben — dieser Skill liefert nur die Geodaten.

### Global/EU
- **ISRIC SoilGrids 2.0** (250 m, global): WCS je Parameter, z. B.
  `https://maps.isric.org/mapserv?map=/map/phh2o.map` (pH); weitere: `soc`, `clay`,
  `sand`, `silt`, `bdod`, `cec`, `nitrogen`. Nativ Homolosine, in QGIS als **WCS**
  je Layer-URL. CC-BY 4.0, ohne Login. Gut für kontinuierliche Rasterparameter.
- **ESDAC** (JRC, European Soil Data Centre): ESDB, **LUCAS Topsoil** (Punkte:
  SOC, Textur, pH, N), Erosion (RUSLE). `esdac.jrc.ec.europa.eu`. Meist Download,
  CRS 3035. **Registrierung/Formular** für viele Datensätze nötig.

### Humus / Boden-Kohlenstoff (SOC) — Überblicksebene
Alles hier ist **überörtliche Orientierung, nicht schlagscharf.** Verbindliche
Humus-/Corg-Werte gehören aus eigenen Laborbefunden (→ `bodenprobenverfahren-aufnehmen`).
- **BGR HUMUS1000OB** (Humus im Oberboden, 1:1 Mio): WMS `https://services.bgr.de/wms/boden/humus1000ob/?SERVICE=WMS&REQUEST=GetCapabilities`. GeoNutzV, ohne Login. Grober Kontext.
- **BGR Bodeneigenschaften** (u. a. Humusgehalt, BÜK200-Kontext): `https://services.bgr.de/wms/boden/bodeneigenschaften/?SERVICE=WMS&REQUEST=GetCapabilities`.
- **Thünen BZE-LW** (nationale SOC-Inventur Acker/Grünland, 8×8-km-Raster bis 1 m): Portal `https://atlas.thuenen.de` + `openagrar.de`; meist offen mit Quellenangabe. Verwandt: „Kulisse organischer Böden" (`atlas.thuenen.de/maps/243`) für Moor/Niedermoor.
- **SoilGrids SOC** (global 250 m, Modell): WCS `https://maps.isric.org/mapserv?map=/map/soc.map`. CC-BY, ohne Login.
- **LUCAS Topsoil SOC** (EU, messwertgestützt): ESDAC (s. o.), CRS 3035, Registrierung.
- BB: kein dedizierter offener Humus-Rasterdienst bekannt — Annäherung über BÜK300/MMK + Bodenschätzung/Bodenwertzahlen (s. o.).

## Klima / Wetter — DWD

**Lizenz DWD: CC BY 4.0** (Quellenangabe „Deutscher Wetterdienst"), ohne Login.

### DWD Open Data (opendata.dwd.de)
- Klimazweig: `https://opendata.dwd.de/climate_environment/CDC/`
  - `observations_germany/climate/` — Stationsmessdaten (stündlich/täglich/monatlich)
  - `grids_germany/annual|monthly|multi_annual/` — Raster: Niederschlag,
    Lufttemperatur, Trockenheitsindex; `daily/hyras_de/` (HYRAS)
- Format Rasterklima: ESRI-ASCII-Grid (`.asc.gz`). **Tragen kein CRS im Header
  → in QGIS manuell EPSG:31467 (Gauß-Krüger 3, Bessel/Potsdam) setzen.** Die
  Projektionsdatei `https://opendata.dwd.de/climate_environment/CDC/help/gk3.prj`
  als `.prj` neben die `.asc` legen.

### DWD GeoServer (WMS/WFS)
- Wetter/Warnungen: `https://maps.dwd.de/geoserver/web/`
- Klimadaten: `https://cdc.dwd.de/geoserver/web/` (GetCapabilities-Beispiel:
  `https://cdc.dwd.de/geoserver/CDC/GRD_DEU_P30Y_SD_P1Y/ows?service=wms&version=1.3.0&request=GetCapabilities`)
- WMS meist 4326/3857. In QGIS als WMS/WFS einbinden.

### Niederschlagsradar RADOLAN / RADKLIM
- `https://opendata.dwd.de/climate_environment/CDC/grids_germany/` (1×1 km,
  polarstereografisch). **Nicht von Hand parsen** — QGIS-Plugin `radolan2map`
  (`plugins.qgis.org/plugins/radolan2map/`) wandelt in GeoTIFF/Karte.

### Workflow: Jahresniederschlag für Brandenburg-Ausschnitt
1. `.asc.gz` aus `.../grids_germany/annual/precipitation/` laden (Dateiendung
   `…17.asc.gz` = Jahressumme), entpacken.
2. In QGIS als Raster laden, CRS manuell **EPSG:31467** setzen (gk3.prj daneben).
3. `Raster → Extraktion → Clip Raster by Mask Layer` mit BB-Umring; für den
   BB-Fachkontext danach nach **EPSG:25833** reprojizieren.

## Gewässer / Wasserwirtschaft

### Brandenburg — LfU (maps.brandenburg.de)
- **Gewässernetz + Kilometrierung** (gewnet, live bestätigt):
  `https://maps.brandenburg.de/services/wms/gewnet?SERVICE=WMS&REQUEST=GetCapabilities`
  Layer u. a. `Gewaessernetz_Route`, `Kilometrierungspunkte_*`. Alle WRRL-Fließ-
  gewässer (EZG > 10 km²). WFS-Download „Gewässernetz" über Geobroker.
- **Seen/Standgewässer:** `https://maps.brandenburg.de/services/wms/seen?SERVICE=WMS&REQUEST=GetCapabilities`
- **Festgesetzte Überschwemmungsgebiete (ÜSG, HQ100):** `https://maps.brandenburg.de/services/wms/uesg?SERVICE=WMS&REQUEST=GetCapabilities`
- **Hochwasser-Gefahren-/Risikokarten (HWRM-RL, HQ10/100/200):** `https://maps.brandenburg.de/services/wms/hwrg?SERVICE=WMS&REQUEST=GetCapabilities`
- **Wasserschutzgebiete:** `https://maps.brandenburg.de/services/wms/wsg?SERVICE=WMS&REQUEST=GetCapabilities`
- CRS 25833 (breite Liste). dl-de/by-2-0, „Daten des LfU Brandenburg".

### Deutschland / EU
- **WISE** (EEA Water Information System for Europe): WRRL-Oberflächen-/Grund-
  wasserkörper, River Basin Districts. WFS/WMS/GPKG über `https://sdi.eea.europa.eu/catalogue`
  bzw. `water.europa.eu/freshwater`. CRS 3035. Bester EU-weiter WRRL-Anschluss.
- **WasserBLIcK/BfG** (`wasserblick.net`): nationale WRRL-Berichtsdaten
  (Fachportal teils zugangsbeschränkt).

### Global
- **Copernicus EU-Hydro** (River Network Database): fotointerpretiertes Flussnetz
  + EZG, `land.copernicus.eu/en/products/eu-hydro`. Download, CRS 3035,
  kostenloses Copernicus-Konto.
- **HydroSHEDS / HydroRIVERS** (`hydrosheds.org`): globales Flussnetz mit
  Abfluss/Ordnung (`HydroRIVERS`), Teileinzugsgebiete (`HydroBASINS`), Seen
  (`HydroLAKES`). Download Shapefile/GDB, CRS 4326, frei auch kommerziell.
  **Praktisch für kleinmaßstäbige Karten:** kontinentweise Dateien, für Europa
  `HydroRIVERS_v10_eu.shp` (deckt das Banat). Nach `ORD_FLOW` filtern —
  **kleinerer Wert = größerer Fluss** (z. B. `ORD_FLOW <= 3` für Hauptflüsse);
  so hat man saubere Haupt-/Nebenflüsse ohne eigenes Generalisieren. Achtung:
  HydroRIVERS hat **kein Namensfeld** — Namen ggf. aus Natural Earth oder OSM
  joinen. Wenn Namen zentral sind, gleich **Natural Earth 10m
  `rivers_lake_centerlines`** nehmen (benannt, public domain).

## Historische Karten

### Brandenburg — LGB (isk.geobasis-bb.de / Geobroker)
- Übersicht: `https://geobasis-bb.de/lgb/de/geodaten/historische-karten/`; Shop-
  Produktgruppe „Historisches" im Geobroker.
- Kartenwerke: Preußische Urmesstischblätter 1:25.000 (1822–1872), Karte des
  Deutschen Reiches / Messtischblatt 1:25.000 (1901–1945), Schmettausches
  Kartenwerk 1:50.000 (1767–1787), Deckersches Kartenwerk, DDR-TK.
- **Schmettau (WMTS, bestätigt):** `https://isk.geobasis-bb.de/mapproxy/schmettau_wmts/service?REQUEST=GetCapabilities&SERVICE=WMTS`
- Weitere `isk.geobasis-bb.de/mapproxy/…`-Dienste (z. B. `dr25` Messtischblatt,
  unbestätigt) — kanonische Liste unter `geobasis-bb.de/lgb/de/geodaten/geodienste/`
  bzw. Geoportal ziehen. CRS 25833/25832/3857. dl-de/by-2-0.

### Deutschlandweit
- Messtischblätter/TK25 historisch liegen bei den **Landesvermessungsämtern**
  (je Bundesland eigener WMS). Zentraler Nachweis: AdV-MIS
  (`advmis.geodatenzentrum.de`) und GDI-DE-Katalog. `susudata.de` als privater
  Sammelviewer (Lizenz privat/unklar — vor Weiternutzung prüfen).

### Global / georeferenzierte Alt-Karten (auch Banat)
- **Habsburger Landesaufnahmen — Arcanum/Mapire** (`mapire.eu`,
  `maps.arcanum.com`): 1. und 2. militärische Aufnahme, deckt **Banat/Rumänien/
  Wallachei** ab — die einschlägige historische Quelle fürs Banat. WMTS für
  QGIS ist **lizenzpflichtig** (Web-Viewer frei); Tile-Key bei Arcanum anfragen.
- **David Rumsey** (`davidrumsey.com`): >100.000 georeferenzierte Karten weltweit
  als XYZ/WMTS (Georeferencer). Meist CC BY-NC-SA — pro Karte prüfen. In QGIS als
  XYZ-Verbindung (Tile-URL aus dem Georeferencer-Panel).
- **Eigene Georeferenzierung:** Wenn kein Dienst existiert, Einzel-Scan mit dem
  QGIS-**Georeferencer** (Kern-Plugin, GDAL) auf Passpunkte einpassen → GeoTIFF.
