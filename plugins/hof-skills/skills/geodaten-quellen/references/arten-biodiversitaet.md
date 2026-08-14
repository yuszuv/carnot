# Arten & Biodiversität — Verbreitungsdaten

Für „Verbreitung von Art X" — Punkte (Einzelnachweise), Areal-Polygone oder
amtliches 10-km-Raster. Verifikationsstand August 2026. **Meist EPSG:4326**
(EU-Fachraster 3035).

**Erst entscheiden, was gebraucht wird:**
- *Wo genau gesehen?* → GBIF (Punkte), iNaturalist/Observation.org (fließen in GBIF).
- *Wo kommt sie grundsätzlich vor (Areal)?* → IUCN-Range, LCIE, EU-Art.17-Raster.
- *Welche Art in welchem Schutzgebiet?* → Natura-2000-Standarddatenbögen.

## GBIF — das Arbeitspferd (Einzelnachweise, Punkte)
- Portal `gbif.org` · API `https://api.gbif.org/v1` · Karten-API `https://api.gbif.org/v2/map`
- **Workflow:** erst `taxonKey` holen, dann Occurrences.
  - `GET https://api.gbif.org/v1/species/match?name=Ursus%20arctos` → usageKey `2433433`
  - `GET .../species/match?name=Osmia%20bicornis` → genusKey `1337664` (Gattung Osmia)
  - `GET .../occurrence/search?taxonKey=2433433&gadmGid=ROU&hasCoordinate=true&limit=0` (count)
- **Filter, die man fast immer will:** `hasCoordinate=true`, `hasGeospatialIssue=false`,
  `year=2000,2026`, `basisOfRecord=HUMAN_OBSERVATION`. Region über
  `gadmGid=` (z. B. `DEU.11_1` = Rheinland-Pfalz, `ROU` = Rumänien) oder
  `geometry=POLYGON((...))` (WKT, Rechtssinn beachten, sonst „reversed" → ganze Welt).
- **Wichtig:** `country=RO` (publizierte Landangabe) ≠ `gadmGid=ROU` (Punkt-in-Polygon).
  Für Layer immer `hasCoordinate=true`.
- **Format/CRS:** Download = Darwin Core Archive / „Simple CSV", lon/lat EPSG:4326.
- **Lizenz:** je Datensatz CC0/CC-BY/CC-BY-NC (im Download gelistet, mit DOI-Zitat).
- **Zugang:** Suche/API frei; voller zitierfähiger Download braucht kostenloses GBIF-Konto
  (Portal → Filter → Download; oder async `POST .../occurrence/download/request`,
  bequem via `rgbif`/`pygbif`). Kleine Mengen per Paging (`limit`≤300, `offset`) ohne Login.
- **Nach QGIS:** CSV als „Getrennte Texte" (X=`decimalLongitude`, Y=`decimalLatitude`,
  4326); oder GBIF-Density-Kacheln als **XYZ-Layer**:
  `https://api.gbif.org/v2/map/occurrence/density/{z}/{x}/{y}@1x.png?taxonKey=…&srs=EPSG:3857&style=classic.poly`

## IUCN Red List — Areal-Polygone (grob, global)
- `iucnredlist.org` → Spatial Data Download (Gruppen, z. B. „Mammals"). Shapefile, 4326,
  Attribut `binomial`/`presence`/`category`.
- **Lizenz: nicht-kommerziell, kein Reposting ohne IUCN-Erlaubnis.** Kostenloses Konto + Zweckangabe.
- Nutzung: grobe „wo überhaupt"-Kulisse (z. B. Bären-Areal) hinter GBIF-Punkte. Für
  Wildbienen meist nicht bewertet → GBIF nehmen.

## EU FFH Art. 17 — amtliches 10-km-Verbreitungsraster
- EEA-Datahub „Article 17 … datasets", darin „Distribution of species (Shapefile)".
  10-km-EEA-Referenzgitter, **EPSG:3035**. Frei mit Quellenangabe, ohne Login.
- Periode 2013–2018 abgeschlossen; 2019–2024 wird reportet (teils noch nicht offen).
- Nach QGIS: Shapefile, filtern nach `speciesname` + `country` (DE/RO). Das offizielle
  Behörden-Verbreitungsbild — nur Anhang-Arten (Bär ja, Wildbienen i. d. R. nein).

## LCIE — Großraubtiere Europa (Bär/Wolf/Luchs, 10 km)
- Dryad: 2017–2022/23 `doi:10.5061/dryad.3xsj3txrc` (älter: `…pc866t1p3`). Shapefile auf
  EEA-10-km-Gitter (3035), Kategorien permanent/sporadic. Meist CC0 (prüfen), Report zitieren.
- **Für „Braunbär in Rumänien" die sauberste kontinentale Kulisse** (experten-abgestimmt).

## Natura 2000 — welche Art in welchem Gebiet
- EEA Natura-2000-Datensatz (Gebietsgeometrien + `SPECIES`-Tabelle mit `SITECODE`).
  Join `SITECODE` → „alle FFH-Gebiete mit Ursus arctos in RO". Ergänzung, keine Punktverortung.

## Citizen Science & Fachportale
- **iNaturalist** (`api.inaturalist.org/v1`, Export `quality_grade=research`) und
  **Observation.org** — große, aktuelle Punktmengen; fließen in GBIF. Meist über **GBIF**
  ziehen (gebündelt, mit DOI/Lizenz) statt zwei Portale separat.
- **FloraWeb/BfN** (`floraweb.de`, Relaunch 2025): Pflanzen-Verbreitungskarten (Raster),
  Overlay als **WMS** über BfN-Geodienst. Nur Pflanzen.
- **LANIS RLP / LfU Brandenburg:** amtliche Arten-/Biotopdaten — aber **punktgenaue
  Artnachweise sind aus Artenschutzgründen oft gesperrt oder auf MTB/Raster aggregiert.**
  Für frei ladbare Punkte bleibt GBIF die Hauptquelle.

## Wildbienen speziell (Osmia)
- GBIF ist die beste freie Quelle: Gattung Osmia `taxonKey=1337664`, `gadmGid=DEU.11_1`
  (RLP), `hasCoordinate=true`. Kein garantiert offener RLP-Wildbienen-Kataster-WFS bekannt
  → im Zweifel GBIF + Anfrage bei der Landesfachstelle.

## Schutzsensible Verortung — Pflicht bei Veröffentlichung
- Sensible Arten (Greifvögel, Orchideen, Großraubtiere, seltene Wildbienen) werden von
  Lieferanten **generalisiert** — erkennbar an GBIF-Feldern `coordinateUncertaintyInMeters`
  (Radius), `dataGeneralizations`, `informationWithheld` bzw. iNat `geoprivacy=obscured`.
- Für Analysen `coordinateUncertaintyInMeters` filtern (z. B. < 1000 m). **Exakte
  Koordinaten nie in offene Web-Karten (d3/Leaflet) übernehmen** — auf 1–10-km-Zelle
  oder Gebietsebene aggregieren. Amtliche Sperren sind Absicht, keine Datenlücke.

## Kochrezepte
**Osmia in RLP:** genusKey 1337664 → `search?taxonKey=1337664&gadmGid=DEU.11_1&hasCoordinate=true&hasGeospatialIssue=false` → Download (DOI) → CSV in QGIS (4326) → `coordinateUncertaintyInMeters<1000` filtern.

**Ursus arctos in Rumänien:** Kulisse = LCIE-Raster (Dryad) + Art.17-Distribution RO (EEA, 3035); grob = IUCN-Polygon. Aktuelle Punkte = GBIF `taxonKey=2433433&gadmGid=ROU&hasCoordinate=true`. Stapel in QGIS (3035): IUCN/LCIE-Fläche → Art.17-Raster → GBIF-Punkte. Generalisierte Punkte nicht als exakte Wechsel-/Bauorte deuten.
