# Deutschland — Bund (BKG, basemap.de, Kataloge)

Bundesweite Basisdaten. Für Detailschärfe auf Landesebene ergänzend die
Landesreferenz lesen (`brandenburg.md`, `rheinland-pfalz-loreley.md`).
Alle hier genannten Dienste sind **offen und ohne Registrierung**.

Verifikationsstand August 2026. GetCapabilities im Zweifel abrufen.

## BKG / Geodatenzentrum (sgx.geodatenzentrum.de)

### TopPlusOpen — topographische Basiskarte, weltweit, DE amtlich
- WMS: `https://sgx.geodatenzentrum.de/wms_topplus_open?SERVICE=WMS&REQUEST=GetCapabilities`
- WMTS: `https://sgx.geodatenzentrum.de/wmts_topplus_open/1.0.0/WMTSCapabilities.xml`
- Layer: `web` (Farbe), `web_grau`, `web_light`, `web_scale`
- CRS: WMS 25832/25833/3857/4326; WMTS-TileMatrixSets `WEBMERCATOR` (3857) und `EU_EPSG_25832_TOPPLUS` (25832)
- Lizenz: dl-de/by-2-0 — „© GeoBasis-DE / BKG"
- Nutzung: idealer neutraler Hintergrund, auch als XYZ/WMTS in QField-Basemap rasterbar.

### Verwaltungsgebiete VG250 / VG5000 — Grenzen Staat…Gemeinde
- WFS: `https://sgx.geodatenzentrum.de/wfs_vg250?REQUEST=GetCapabilities&SERVICE=WFS`
- WFS mit Einwohnern: `https://sgx.geodatenzentrum.de/wfs_vg250-ew?REQUEST=GetCapabilities&SERVICE=WFS`
- WMS: `https://sgx.geodatenzentrum.de/wms_vg250?request=GetCapabilities`
- Download (Open Data, Shape/GPKG/Atom): Produktseiten unter `https://gdz.bkg.bund.de/`
- FeatureTypes: `vg250_sta` (Staat), `vg250_lan` (Länder), `vg250_rbz`, `vg250_krs` (Kreise), `vg250_vwg`, `vg250_gem` (Gemeinden). VG5000 analog `vg5000_*`.
- CRS: 25832 (Standard), 4326, 3857
- Lizenz: dl-de/by-2-0
- Nutzung: sauberste amtliche Grenzen für DE. Für eine einzelne Gemeinde/Kreis per WFS ziehen und clippen.

### DGM200 — Höhenmodell bundesweit (grob, 200 m)
- WMS (Darstellung/Schummerung): `https://sgx.geodatenzentrum.de/wms_dgm200?request=GetCapabilities&service=wms`
- WCS (Höhenraster-Download): `https://sgx.geodatenzentrum.de/wcs_dgm200_inspire?REQUEST=GetCapabilities&SERVICE=WCS&VERSION=1.0.0`
- Lizenz: dl-de/by-2-0
- Für feine Höhe (1–5 m) → Landesdienste (BB: LGB DGM1; RLP: LVermGeo DGM) oder Copernicus GLO-30 (`global-offen.md`).

## basemap.de (moderne Bund-Länder-Basiskarte, löst WebAtlasDE ab)

### Web Raster (WMTS/WMS)
- WMTS: `https://sgx.geodatenzentrum.de/wmts_basemapde/1.0.0/WMTSCapabilities.xml`
- WMS: `https://sgx.geodatenzentrum.de/wms_basemapde?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetCapabilities`
- REST-Tile-Muster: `.../wmts_basemapde/tile/1.0.0/de_basemapde_web_raster_farbe/default/GLOBAL_WEBMERCATOR/{z}/{y}/{x}.png`
- Layer: `de_basemapde_web_raster_farbe`, `de_basemapde_web_raster_grau`
- CRS: `GLOBAL_WEBMERCATOR` (3857); WMS auch 25832
- **Lizenz: CC BY 4.0** (nicht dl-de!) — „© GeoBasis-DE / BKG (Jahr) CC BY 4.0"

### Web Vektor (Vector Tiles)
- Style Farbe: `https://sgx.geodatenzentrum.de/gdz_basemapde_vektor/styles/bm_web_col.json`
- Style Grau: `.../styles/bm_web_gry.json`; Relief: `.../styles/bm_web_top.json`
- In QGIS: Data Source Manager → „Vector Tiles" → „New Generic Connection", Style-URL eintragen.
- CRS: 3857. Lizenz: CC BY 4.0.
- Nutzung: schärfster freier Vektor-Hintergrund für DE; im Feld vorab rastern.

## Kataloge — wenn kein Dienst bekannt ist

### geoportal.de / Geodatenkatalog (GDI-DE)
- Portal: `https://www.geoportal.de`
- Katalog/CSW: `https://gdk.gdi-de.org/geonetwork/` (CSW-Endpoint z. B. `.../geonetwork/srv/ger/csw`)
- Zweck: Metadaten-Suche über Bund- und Länderdienste. Treffer verlinken die
  echten WMS/WFS/Atom-URLs. Erster Anlaufpunkt, wenn unklar ist, wer einen
  Layer anbietet.

### INSPIRE-Geoportal EU (auch für DE-Themen)
- `https://inspire-geoportal.ec.europa.eu/` — siehe `global-offen.md`.

## Praxisnotizen
- Für einen deutschlandweiten neutralen Hintergrund: TopPlusOpen (grau) oder
  basemap.de grau. Für „hübsch/aktuell": basemap.de Vektor.
- Grenzen immer aus VG250 (amtlich) statt Natural Earth, sobald es um DE geht.
- Bund liefert oft 25832; Brandenburg-Projekte laufen in 25833 — QGIS
  reprojiziert on-the-fly, fürs Digitalisieren aber im Projekt-CRS bleiben
  (siehe `qgis-qfield-integration.md`).
