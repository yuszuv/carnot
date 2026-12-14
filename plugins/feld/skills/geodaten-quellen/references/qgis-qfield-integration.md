# QGIS 4 & QField 4 — Anbindung und Offline

Wie die beschafften Daten in QGIS reinkommen und offline aufs Feldgerät.
Stand Dezember 2026.

## Versionsstand
- **QGIS 4.4** (November 2026) ist der **erste 4.x-LTR** und bis zur 4.6
  (März 2027) zugleich die aktuelle Version. Im LTR-Repo bleibt so lange
  **3.44**. **4.2 bekommt keine Punkt-Releases mehr**: Wechsel auf 4.4
  empfehlen. Die Anleitungen hier gelten für alle 4.x; seit 4.0 läuft QGIS auf
  Qt6, Hauptrisiko bleiben Qt5-only-Plugins. Für die reine Datenanbindung
  (Data Source Manager, WMS/WFS/OAPIF/XYZ) arbeitet 4.x wie 3.x.
- **QField 4.4 „Euphrates"** (Dezember 2026): QGIS-Engine, GeoPackage nativ,
  QFieldSync, NTRIP/RTK, BLE-GNSS. Offline nur dateibasierte Layer
  (GeoPackage/GeoTIFF); Online-Dienste (WMS/WFS) müssen vorher paketiert werden.
- **GDAL 3.13** (`ogr2ogr`, `gdal_translate`).

## Daten in QGIS anbinden (Data Source Manager)
- **WMS/WMTS:** Tab „WMS/WMTS" → neue Verbindung → GetCapabilities-URL (ohne
  `?REQUEST=…`-Query, nur Basis-URL) → Layer wählen. CRS im Layer/Projekt setzen.
- **WFS / OGC API Features:** seit QGIS 4.0 ein gemeinsamer Tab „WFS / OGC API
  Features", selber Provider. Basis-URL eintragen, FeatureType wählen. Bei
  großen Layern „nur Ausschnitt laden" / BBox-Filter nutzen.
- **XYZ / Vector Tiles:** Tab „XYZ Tiles" bzw. „Vector Tiles" → URL-Muster bzw.
  Style-JSON (z. B. basemap.de Vektor).
- **Lokale Dateien:** GeoPackage/GeoTIFF/PBF per „Vektor"/„Raster" oder Drag&Drop.

## `.qlr` vs. `.gpkg` — was wofür
- **`.qlr` (Layerdefinition, XML):** speichert **Verweis auf die Quelle +
  Symbologie**, nicht die Daten. Ideal, um eine fertige **Online-Dienst­-
  verbindung** (WMS/XYZ/WFS) inkl. Style weiterzugeben — Empfänger zieht sie ins
  Projekt und ist verbunden. Für lokale Dateien nur sinnvoll, wenn der Pfad beim
  Empfänger identisch ist (sonst „broken layer"). **Offline im Feld nutzlos**,
  wenn sie auf einen Online-Dienst zeigt.
  Erzeugen: `scripts/make_qlr.py`, oder in QGIS Rechtsklick Layer → „Exportieren
  → Als Layerdefinitionsdatei speichern".
- **`.gpkg` (GeoPackage):** ein SQLite-File mit **mehreren Vektor-/Rasterlayern
  + Stilen**, editierbar, offline, QField-nativ. **Das Zielformat für Weitergabe
  und Feldeinsatz.** Stile in der Tabelle `layer_styles` mitspeichern (Layer →
  „Stil speichern → In Datenbank (GeoPackage)").

## Beschaffen mit ogr2ogr (Kern der aktiven Beschaffung)
```bash
# Shapefile → GeoPackage (Layer benennen)
ogr2ogr -f GPKG output.gpkg input.shp -nln schlaege

# Weiteren Layer an bestehende GPKG anhängen
ogr2ogr -f GPKG -update output.gpkg feldbloecke.shp -nln feldbloecke

# WFS-FeatureType als Offline-Snapshot in GPKG
ogr2ogr -f GPKG wfs_snapshot.gpkg "WFS:https://server/wfs?..." typename

# Auf Bounding-Box clippen (Reihenfolge: xmin ymin xmax ymax, im Daten-CRS)
ogr2ogr -f GPKG -spat 400000 5800000 410000 5810000 clip.gpkg input.gpkg layer

# An Polygon-Maske (z. B. Betriebsgrenze) clippen
ogr2ogr -f GPKG clip.gpkg input.gpkg -clipsrc maske.gpkg -clipsrclayer betriebsgrenze

# Umprojizieren (z. B. nach 25833 für Brandenburg)
ogr2ogr -f GPKG -t_srs EPSG:25833 out.gpkg in.gpkg
```
`scripts/wfs_to_gpkg.sh` kapselt WFS→clip→reproject→GPKG in einem Aufruf.

## Offline auf QField bringen (QFieldSync)
Zwei Wege:
- **Kabel/Ordner:** QFieldSync → „Package for QField" erzeugt einen Ordner mit
  Projekt + lokalen Kopien → per USB/Ordner aufs Gerät → nach der Begehung
  zurückkopieren und synchronisieren.
- **QFieldCloud:** Projekt pushen, Gerät synct online; Konfliktauflösung serverseitig.

**Layer-Aktion beim Packen (entscheidend für externe Dienste):**
- „Directly access data source" — nur für Online-Layer, **im Feld ohne Netz
  NICHT verfügbar**. Vermeiden für Begehungen ohne Empfang.
- „Offline editing / Copy" — Arbeitskopie ins Paket (für editierbare Vektorlayer).
- „Remove" — Layer raus (typisch, wenn er nur in eine Basemap eingeflossen ist).

**Rasterhintergründe (WMS/XYZ) offline:** vorab als Basemap rastern —
QFieldSync „Basemap" als „Single Layer" oder „Map Theme" (mehrere Layer in EIN
Raster gebacken, Ursprungslayer danach entfernbar → spart Speicher/Akku). BBox
auf das Begehungsgebiet begrenzen.

## Empfohlener Offline-Workflow (Zusammenfassung)
1. **Vektor** (WFS/OAPIF): mit `wfs_to_gpkg.sh` auf BBox als GPKG-Snapshot ziehen,
   Stil in `layer_styles` speichern, editierbar ins Paket.
2. **Raster-Hintergrund** (WMS/WMTS/XYZ): Begehungs-BBox als Basemap-Raster
   (GeoTIFF/MBTiles) rastern.
3. **Ausschnitt klein halten** (BBox/Clip) → Dateigröße und Akku.
4. Alles als **eine `.gpkg`** + Projekt via QFieldSync aufs Coral-Sea-Gerät.
5. Reine Büro-/Online-Layer zusätzlich als `.qlr` weitergeben, wenn gewünscht.

## CRS-Merkregeln
- Brandenburg: **25833**. Rheinland-Pfalz: **25832**. Bund/basemap oft 25832 oder
  3857. Copernicus-Paneuropa: 3035. Global/OSM/Wikidata: 4326. Rumänien national: 3844.
- Projekt-CRS = das der Hauptarbeitsdaten; fürs Digitalisieren/Messen im
  metrischen UTM-CRS bleiben, nicht in 4326/3857.
- Brandenburg-Falle: **25833 ≠ 5650** (5650 hat führende Zonenkennzahl, 8-stelliger
  Ostwert → 33 Mio m Versatz).
