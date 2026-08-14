# Banat / Rumänien

Das **Banat ist zweigeteilt**: rumänischer Teil (Kreise Timiș, Caraș-Severin,
Süd-Arad) und serbischer Teil (Vojvodina-Ostteil). Für einheitliche,
gut dokumentierte Daten über die Grenze hinweg sind die **paneuropäischen
Copernicus-Layer und OSM/Overture** oft praktischer als nationale Portale.

**CRS:** national Rumänien **EPSG:3844 (Stereo70)**; INSPIRE-Dienste 3035/4326;
Copernicus-Paneuropa 3035. Verifikationsstand August 2026.

## Amtlich Rumänien — ANCPI
- Nationales Geoportal (Frontend): `https://geoportal.gov.ro/`
- ArcGIS-REST/INSPIRE-Dienste: `https://geoportal.ancpi.ro/`
- Verwaltungseinheiten WMS (verifiziert): `https://geoportal.ancpi.ro/arcgis/rest/services/AU/AU_View/MapServer/exts/InspireView/service?REQUEST=GetCapabilities&SERVICE=WMS`
- Orthophoto INSPIRE-View (`RO.ANCPI/ORTO.COLOR.5000`): Basis
  `https://geoportal.ancpi.ro/inspireview/rest/services/OI/OI_View/MapServer/exts/InspireView/service` — GetCapabilities anhängen und testen (Pfad-Variante).
- Angebot: Ortofotoplan (Orthophotos, u. a. 1:5000), Administrative Units,
  Kataster-Bezüge, INSPIRE-Themen.
- Diensttyp: WMS (View), teils WFS. View-Dienste i. d. R. ohne Login.
- Nutzung: amtliche Orthophotos als Hintergrund für den rumänischen Banat.

## Schutzgebiete Rumänien
- Nationaler INSPIRE-WFS „Arii naturale protejate": `http://inspire.biodiversity.ro/WFS/RO_ENV_PADS/wfs?SERVICE=WFS&REQUEST=GetCapabilities` (nur http).
- GIS-Portal Umweltministerium: `https://mmediu.ro/en/portal-gis/`
- FeatureTypes u. a. `ps:ProtectedSite`, `au:AdministrativeUnit`.
- Banat-relevant: Nationalpark Semenic-Cheile Carașului, NP Cheile Nerei-Beușnița,
  Naturpark Porțile de Fier (Eisernes Tor), diverse SCI/SPA.
- **Für Naturschutz im Banat primär EEA Natura 2000** (einheitlich EU-weit, siehe
  `naturschutz-schutzgebiete.md`); nationaler WFS für national ausgewiesene Gebiete.

## OSM / Overture für den Banat
- Geofabrik-Extrakt **Rumänien** (deckt rumänischen Banat ab, nicht in
  Kreis-Subextrakte geteilt → ganz RO laden und clippen):
  `https://download.geofabrik.de/europe/romania.html`
- Geofabrik **Serbien** (serbischer Banat/Vojvodina): `https://download.geofabrik.de/europe/serbia.html`
- Overpass/QuickOSM für gezielte Features — siehe `global-offen.md`.
- Serbisches Geoportal GeoSrbija: `https://geosrbija.rs/` (nicht live geprüft).

## Paneuropäische Copernicus-Layer (decken das ganze Banat, RO + RS)
- **Copernicus DEM GLO-30** (30 m Höhe, ohne Login via AWS/OpenTopography) —
  bester aktueller Höhenlayer, siehe `global-offen.md`.
- **CORINE Land Cover 2018 / CLC+** — Landbedeckung, EPSG:3035, siehe `global-offen.md`.
- **High Resolution Layers** (Versiegelung, Tree Cover Density, Grassland,
  Water & Wetness) — je 10–100 m, EPSG:3035.
- EU-DEM v1.1 (25 m) existiert, ist aber älter — GLO-30 vorziehen.

## Meta-Suche
- EU-Katalog **`data.europa.eu`** (Geospatial-Suche → Land = Romania) bzw.
  **`opendatacat.net`** — das alte INSPIRE-Geoportal ist abgeschaltet. Verlinkte
  WMS/WFS-URL nach QGIS kopieren. Details: `datensaetze-entdecken.md`.

## Praxis
- Standard-Stack Banat (RO): ANCPI-Orthophoto ODER Copernicus-Hintergrund +
  GLO-30-Schummerung + OSM-Vektor (Overpass/Geofabrik). Natura 2000 aus EEA.
- Grenzüberschreitend (RO+RS zusammen): Copernicus + OSM/Overture, weil
  einheitlich; nationale Portale nur für Detail auf jeweiliger Seite.
