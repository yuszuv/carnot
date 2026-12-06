# Brandenburg — GeoBasis-BB / LGB

Alle Geobasis-Dienste der LGB sind Open Data, **entgeltfrei und ohne
Registrierung**, Lizenz durchgängig **dl-de/by-2-0** („© GeoBasis-DE/LGB (Jahr)
dl-de/by-2-0"). Technischer Host der OGC-Dienste: **`isk.geobasis-bb.de`**.

**Brandenburg-Standard-CRS: EPSG:25833 (ETRS89 / UTM Zone 33N).** Projekt-CRS
darauf setzen. Verifikationsstand August 2026.

## Zentrale Portale
- **Geobroker** (Bezugsquelle, jede Produktseite hat „Online-Abruf" mit der
  exakten Dienst-URL): `https://geobroker.geobasis-bb.de`
- **Geoportal Brandenburg** (Metadaten/Katalog, INSPIRE-Atom-Downloads, CSW):
  `https://geoportal.brandenburg.de`
- **Brandenburgviewer** (Web-Viewer, gute Layer-Übersicht): `https://bb-viewer.geobasis-bb.de`

Wenn eine konkrete Dienst-URL unten als „im Geobroker prüfen" markiert ist:
Produkt im Geobroker suchen → „Online-Abruf" liefert die verbindliche URL.

## Orthophotos — DOP20c (20 cm Farbe)
- WMS: `https://isk.geobasis-bb.de/ows/dop20c_wms?REQUEST=GetCapabilities&VERSION=1.3.0&SERVICE=WMS`
- MapProxy-Variante: `https://isk.geobasis-bb.de/mapproxy/dop20c/service/wms?REQUEST=GetCapabilities&SERVICE=WMS`
- Layer: `bebb_dop20c` (Brandenburg-Berlin DOP 20 cm)
- CRS: 25833 (Standard), 25832 u. a.
- Nutzung: das Standard-Luftbild für BB. Für Feld: Ausschnitt als Basemap rastern.
- Bildflug-Aktualität: `https://isk.geobasis-bb.de/ows/aktualitaeten_wms?REQUEST=GetCapabilities&SERVICE=WMS`

## Höhe — DGM1 / DOM (aus Laserscan, 1 m)
- DGM-WMS (Schummerung/Darstellung): `https://isk.geobasis-bb.de/ows/dgm_wms?REQUEST=GetCapabilities&SERVICE=WMS` — Layer u. a. `bb_dgm_dgm1`
- DGM-WCS (Höhenraster 1 m, Download): `https://isk.geobasis-bb.de/ows/dgm_wcs?REQUEST=GetCapabilities&SERVICE=WCS`
- MapProxy-WMS: `https://isk.geobasis-bb.de/mapproxy/dgm/service/wms?SERVICE=WMS&REQUEST=GetCapabilities`
- DOM (Oberflächenmodell) als eigenes Produkt → Geobroker.
- CRS: 25833. Nutzung: Reliefanalyse, Abflusswege, Mikrorelief auf Schlägen.

## Topographische Basiskarte
- WebAtlasDE BB (WMS): `https://isk.geobasis-bb.de/mapproxy/webatlasde/service/wms?SERVICE=WMS&REQUEST=GetCapabilities`
- Kombi DOP+WebAtlas+Sentinel: `https://isk.geobasis-bb.de/mapproxy/dop20c_webatlasde_sentinel/service/wms?REQUEST=GetCapabilities&SERVICE=WMS`
- Blattschnitte: `https://isk.geobasis-bb.de/ows/blattschnitte_wms?REQUEST=GetCapabilities&SERVICE=WMS`

## ALKIS / Flurstücke (Liegenschaften)
- INSPIRE-WFS Flurstücke (Cadastral Parcels): `https://inspire.brandenburg.de/services/cp_alkis_wfs?REQUEST=GetCapabilities&SERVICE=WFS` — **im Geobroker/Geoportal gegenprüfen** (Produkt „INSPIRE BB Flurstücke/Grundstücke ALKIS").
- „WFS ALKIS Vereinfacht Brandenburg" — Produkt im Geobroker, URL unter Online-Abruf.
- Viewer/Auskunft: `https://lika.geobasis-bb.de`
- FeatureTypes: `cp:CadastralParcel` (INSPIRE); vereinfacht: Flurstücke/Nutzung/Gebäude
- CRS: 25833. **Wichtig: keine Eigentümerangaben in Open Data.**

## Feldblöcke / Digitales Feldblockkataster (DFBK)
- Produkt „Digitales Feldblock Kataster" im Geobroker → Online-Abruf (WFS/Download).
- Inhalt: Feldblöcke (FLIK) und Landschaftselemente (FLEK/LE) — Referenzgeometrien für Flächenanträge.
- CRS: 25833.
- **Hinweis:** Für den Agrarantrag selbst (ELAN-BB, Nutzungsnachweis, Prüfung)
  ist `agrarantrag-bb-gis` zuständig. Dieser Skill liefert hier nur die
  Referenz-Geometrien.

## Encoding-Fallstrick (ISO-8859-1)
Viele Brandenburger Altdienste und besonders die **Agrarantrag-NN-Shapefiles /
`.nn.xml` (ELAN-BB) sind ISO-8859-1 (Latin-1)** codiert, nicht UTF-8. Ohne
Korrektur werden Umlaute zu „Ã¤/Ã¶".
- Shapefile: Encoding beim Laden manuell auf `ISO-8859-1` (Latin1), oder `.cpg`-Datei anlegen.
- WFS/GML: QGIS liest das im XML deklarierte Encoding meist korrekt; bei
  Altdiensten Layer-Encoding manuell setzen. Header `<?xml … encoding=…?>` prüfen.

## CRS-Fallstrick 25833 vs. 5650
- **EPSG:25833** = ETRS89/UTM33, Ostwert 6-stellig (z. B. 412345). Das ist der Standard.
- **EPSG:5650** (früher „35833") = UTM33 mit **führender Zonenkennzahl**, Ostwert
  8-stellig (33412345). Nicht verwechseln — sonst 33.000.000 m Versatz nach Osten.

## Praxis
- Standard-Stack BB: DOP20c (Luftbild) + DGM1-Schummerung + WebAtlasDE (Beschriftung),
  Projekt in 25833.
- Feldblöcke + ALKIS als WFS ziehen und mit `wfs_to_gpkg.sh` als GPKG clippen,
  wenn sie mit aufs Feld sollen.
