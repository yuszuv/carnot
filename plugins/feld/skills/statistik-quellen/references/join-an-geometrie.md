# Join: Statistik-Tabelle an Geometrie (QGIS)

Der Kern des Skills: eine Kennzahl-Tabelle über den **Gebietsschlüssel** an
Verwaltungsgrenzen hängen. Geometrie kommt aus `geodaten-quellen` (DE: VG250; EU:
GISCO-NUTS; RO: geo-spatial.org UAT). Verifikationsstand August 2026.

## Schlüsselsysteme

### Deutschland — AGS & Regionalschlüssel (RS/ARS)
- **AGS (8-stellig):** `LL R KK GGG` — 1–2 Land, 3 Reg.-Bez. (0 falls keiner), 4–5
  Kreis, 6–8 Gemeinde. Kurzformen: Land 2, **Kreis 5** (`LLRKK`), Gemeinde 8.
- **RS/ARS (12-stellig):** wie AGS, aber mit **4-stelligem Gemeindeverbandsschlüssel**
  (Stellen 6–9) eingeschoben: `LL R KK VVVV GGG`.
- **Umrechnung:** `AGS = RS ohne Stellen 6–9` → praktisch `AGS = RS[0:5] + RS[9:12]`.
- **VG250-Attribute** (BKG, aus geodaten-quellen): jede Ebene trägt **`AGS`** und
  **`ARS`** (=12-stelliger RS) plus `GEN` (Name). Kreise `vg250_krs` (AGS 5),
  Gemeinden `vg250_gem` (AGS 8). Referenz/Prüfung: destatis **GV-ISys**.

### EU — NUTS / LAU
- `geo`-Code: `RO`=Land, `RO42`=NUTS-2, `RO424`=NUTS-3 (Kreis Timiș). LAU = NUTS-3 +
  nationaler Gemeindecode. GISCO-Attribut **`NUTS_ID`**. NUTS-Version (2016/2021/2024)
  zwischen Tabelle und Geometrie gleich halten.

### Rumänien — SIRUTA
- 6-stelliger, hierarchischer Ortsschlüssel (județ → UAT → localitate). Join-Ziel:
  geo-spatial.org-UAT (hat SIRUTA-Attribut). Exporte enthalten oft nur den Ortsnamen
  → über SIRUTA-Nomenklator (`data.gov.ro/dataset/siruta`) nachschlüsseln.

## Join-Workflow in QGIS
1. **Geometrie laden** (VG250 `vg250_krs`/`vg250_gem`; bzw. GISCO-NUTS; bzw. UAT).
2. **Tabelle laden:** Layer → „Getrennte Texte / Add Delimited Text". **Schlüsselspalte
   als Text** einlesen (nicht Zahl!). Falls nötig CSVT-Sidecar oder Feld als `String`.
3. **Layer-Eigenschaften → Verknüpfungen (Joins):** Ziel-Feld = Geometrie-Schlüssel
   (`AGS`/`NUTS_ID`/`SIRUTA`), Join-Feld = Schlüsselspalte der Tabelle. Ebenen/Stellen
   müssen passen (Kreis 5↔5, Gemeinde 8↔8).
4. **Materialisieren:** per „Speichern als" (GeoPackage) oder Feldrechner/virtuelles
   Feld festschreiben; für Web/d3 als GeoJSON (4326) exportieren (→ geodaten-quellen
   `aufbereiten-export.md`), fürs QGIS-Paket als GPKG.
5. **Stilisieren** (Choropleth, Klassen, Legende) → `kartengestaltung`.

## Fallstricke (die den Join lautlos zerstören)
- **Führende Nullen:** Schlüssel als Zahl importiert → `01…`/`07141` verlieren die
  Null. Immer Text; ggf. `lpad(feld,8,'0')` bzw. `lpad(...,5,'0')`.
- **AGS vs. ARS verwechselt:** unterschiedliche Länge/Stellen → 0 Treffer. Passendes
  Feld wählen oder mit `substr()` den AGS aus dem RS ableiten.
- **Gebietsreformen / Schlüsselwechsel:** AGS/NUTS ändern sich bei Fusionen/Reformen.
  **Statistik-Jahr und Geometrie-Gebietsstand müssen zusammenpassen** (VG250 gibt es in
  Jahresständen; GV-ISys dokumentiert Umschlüsselungen). Sonst leere/falsche Zuordnung.
- **Geheimhaltung:** gesperrte Werte (`.`/`-`/`x`) beim Import als **NoData** behandeln,
  **nicht als 0** — sonst falsche Karten.
- **Namens-Joins vermeiden:** Diakritika (ș/ț/ă/î), Präfixe („Municipiul/Comuna"),
  Dubletten → immer über Code (AGS/NUTS/SIRUTA), nie über den Ortsnamen.
- **Kreisfreie Städte (DE):** auf Kreisebene ist die Stadt selbst der 5-stellige Kreis;
  Gemeinde-Position endet auf `000`.
- **CRS:** Analyse/flächentreue Karte EPSG:3035 (EU) bzw. 25832/25833 (DE) / 3844 (RO);
  Web/d3 EPSG:4326.

## Mini-Rezept „Kennzahl je Kreis als Karte"
1. regionalstatistik.de-Tabelle (z. B. `12411` Bevölkerung, Kreise) als CSV, AGS als Text.
2. VG250 `vg250_krs` laden (geodaten-quellen), CRS 25832.
3. Join `AGS` ↔ CSV-AGS (5-stellig).
4. Als GPKG festschreiben → kartengestaltung (Choropleth) bzw. GeoJSON für d3.
