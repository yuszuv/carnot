# Rheinland-Pfalz — Loreley / Diethardt

**Wichtig:** Die Loreley und **56355 Diethardt (Rhein-Lahn-Kreis)** liegen in
**Rheinland-Pfalz**, nicht in Brandenburg. Zuständig sind LVermGeo RLP
(Geobasis) und die Naturschutzverwaltung RLP (LANIS). **RLP-Standard-CRS:
EPSG:25832 (ETRS89 / UTM Zone 32N)** — anders als Brandenburg (25833)!

Verifikationsstand August 2026. Open-Data-Dienste ohne Registrierung.

## Geobasis — LVermGeo RLP
- GeoPortal RLP (Portal/Katalog): `https://www.geoportal.rlp.de/`
- Linked Open Data / APIs: `https://www.geoportal.rlp.de/linked_open_data/`
- LVermGeo Open Data / GeoShop: `https://lvermgeo.rlp.de/geodaten-geoshop/open-data`
- Angebot: **DOP** (Orthophotos 20/40 cm), **DGM** (DGM1/DGM5/DGM25), **DTK/TK**
  (Topographische Karten), **ALKIS**/Liegenschaftskarte, DLM50, historische Karten.
- Diensttypen: WMS (Anzeige, z. B. „RP DOP 40", „RP DGM"), WFS (Vektor), Download.
- CRS: 25832 (amtlich RLP), WMS auch 4326.
- Lizenz: dl-de/by-2-0 — „© GeoBasis-DE / LVermGeo RLP".
- Konkrete Dienst-URLs über den GeoShop / die Metadaten im GeoPortal RLP
  abrufen (Frontend-Struktur ändert sich; GetCapabilities dort verlinkt).
- **DGM1 als Download per Metalink** (geprüft Dezember 2026): je Gebiet eine Datei
  `https://geobasis-rlp.de/data/dgm1/current/meta4/dgm1_tif_<Schlüssel>.meta4`,
  Schlüssel = Kreis (5 Stellen, z. B. `07141` Rhein-Lahn-Kreis), Verbandsgemeinde
  (7 Stellen) oder Gemeinde (8 Stellen, AGS); Verzeichnis `…/meta4/` listet alle.
  Darin GeoTIFF-Kacheln 1 × 1 km (`dgm1_32_<E>_<N>_1_rp_<Jahr>.tif`, je ~1,5 MB).
  Ein Kreis hat bis ~1800 Kacheln (mehrere GB): Gemeinde oder VG wählen. Laden:
  `grep -o '<url>[^<]*' datei.meta4 | sed 's/<url>//' | xargs -n1 curl -fsSO`
  (`-f`: eine fehlende Kachel bricht ab, statt als Fehlerseite gespeichert zu werden).

## Naturschutz — LANIS RLP
- OGC-Dienstübersicht: `https://geodaten.naturschutz.rlp.de/kartendienste_naturschutz/mod_ogc/`
- INSPIRE-WFS „Lanis GDI-DE": `https://geodaten.naturschutz.rlp.de/kartendienste_naturschutz/mod_ogc/wfs_getmap.php?mapfile=group_gdide&SERVICE=WFS&REQUEST=GetCapabilities&VERSION=2.0.0`
- Einzel-WMS NSG: `https://geodaten.naturschutz.rlp.de/kartendienste_naturschutz/mod_ogc/wms_getmap.php?mapfile=naturschutzgebiet&SERVICE=WMS&REQUEST=GetCapabilities&VERSION=1.3.0`
- Weitere Kategorien nach Muster `mapfile=<name>` (Landschaftsschutzgebiet, FFH,
  Vogelschutzgebiet, Naturpark, Biosphaerenreservat) — exakte Mapfile-Namen im
  Dienstverzeichnis prüfen.
- INSPIRE-WFS liefert `ps:ProtectedSite`. CRS meist 25832/4326/3857.
- Lizenz: dl-de / GeoNutzV.

### Was rund um die Loreley relevant ist
- **FFH-Gebiet und Vogelschutzgebiet (SPA) „Mittelrheintal"** — die
  naturschutzrechtlichen Kulissen am Rhein.
- **Naturpark Nassau** (rechtsrheinisch, umfasst Diethardt-Umfeld) und
  umliegende **Landschaftsschutzgebiete**.
- Das **„UNESCO-Welterbe Oberes Mittelrheintal" ist Kulturerbe, kein
  Naturschutzgebiet** — nicht in LANIS-Naturschutz. Für die Welterbe-Kulisse ggf.
  separate Quelle (GeoPortal RLP / Kulturdenkmäler) suchen; nicht mit FFH verwechseln.

## Weinbau — Einzellagen (LWK RLP)
Geprüft Dezember 2026.
- WFS (QGIS Server):
  `https://geodaten.lwk-rlp.de/cgi-bin/qgis_mapserv.fcgi?MAP=/home/qgis/projects/gg_wfslvermgeo_lokal.qgs`,
  Layer **`weinlagen_recht`** (1583 Einzellagen landesweit). Felder u. a. `wlg_nr`,
  `wlg_name`, `grosslage`, `bereich`, `anbaugebiet`, `gemeinde`, `gemarkungen`,
  `rebflaeche` (Text, auch „< 1,0“ oder „k. A.“), `datum`. Kein Hangneigungs-Feld.
  Layer `weinlagen` = dieselben Lagen je Gemarkung geteilt, älter.
- **Als GML in EPSG:25832 laden** (`SRSNAME=EPSG:25832`, Vorgabe): verlustfrei, alle
  Geometrien gültig. Die GeoJSON-Ausgabe kommt **immer in EPSG:4326 mit 6
  Nachkommastellen**, auch wenn 25832 angefordert ist; dabei werden 10 Geometrien
  ungültig (Selbstüberschneidung).
  ```bash
  ogr2ogr -f GPKG weinlagen.gpkg \
    "WFS:https://geodaten.lwk-rlp.de/cgi-bin/qgis_mapserv.fcgi?MAP=/home/qgis/projects/gg_wfslvermgeo_lokal.qgs" \
    weinlagen_recht
  ```
- Lizenz dl-de/by-2-0, Vermerk laut LWK: „©Landwirtschaftskammer RLP (Jahr des
  Datenbezugs), dl-de/by-2-0, weinlagen.lwk-rlp.de [Daten bearbeitet]“.
- Nicht im Katalog des GeoPortals RLP (Suche „Weinlage“ ohne Treffer), nur über die
  LWK (`geodaten.lwk-rlp.de`).

## Cross-Border-Hinweis
Diethardt liegt nah an der Grenze zu Hessen. Für Flächen jenseits der Landesgrenze
gilt der jeweilige Landesdienst (Hessen: HVBG/Geoportal Hessen). Bundesweite
Fallbacks (BfN für Schutzgebiete, `deutschland-bund.md` für Basis) decken beide.
- **DGM1 Hessen:** offen unter **dl-de/zero-2-0**, Download über das Downloadcenter
  `gds.hessen.de` (Pfad „3D-Daten / Digitales Geländemodell (DGM1)“).
- **Einzellagen Hessen (Rheingau):** keine offene Geometrie gefunden (Geoportal
  Hessen, Suche „Weinlage“ ohne Treffer). Ersatz: Lagen als Punkte aus Wikidata
  (`P31 = Q1800229` „Lage“, bundesweit nur 196 Objekte) oder benannte
  OSM-Rebflächen (`landuse=vineyard`), beides lückenhaft.
- Geprüft Dezember 2026.

## Praxis
- Standard-Stack Loreley: LVermGeo DOP 20 (Luftbild) + DGM1-Schummerung + DTK,
  Projekt in **25832**. Schutzgebiete FFH/SPA aus LANIS oder BfN darüber.
- Für POIs/Wege am Loreley-Felsen ist OpenStreetMap (QuickOSM „im Kartenausschnitt",
  siehe `global-offen.md`) oft schneller als amtliche Fachdaten.
