# Datensätze entdecken — Kataloge & INSPIRE

Wenn *nicht* schon klar ist, welcher Dienst gebraucht wird: hier findet man die
(oft versteckten) Datensätze. Verifikationsstand August 2026.

## Denkmodell: drei Ebenen
1. **Katalog (Metadaten)** — beschreibt Datensätze (CSW / OGC API Records). Hier *suchen*.
2. **Dienst (Zugriff)** — die echte WMS/WFS/WCS/OAPIF/ATOM-URL. Hierhin *führt* ein Treffer.
3. **Datensatz/Layer** — was am Ende in QGIS liegt.

Die Kunst ist der Sprung 1→2: im Metadatensatz die Ressourcen-/Verweis-URL finden,
`GetCapabilities` anhängen/prüfen, in QGIS als Verbindung anlegen.

## EU-Ebene — INSPIRE nach der Abschaltung
> **Wichtig:** Das **INSPIRE-Geoportal der EU (`inspire-geoportal.ec.europa.eu`)
> ist seit ~1. Juli 2026 abgeschaltet.** Nachfolge für Discovery:
- **European Data Portal** `https://data.europa.eu`
  - Geospatial-Vorfilter: `https://data.europa.eu/data/datasets?source_type=geospatial`
  - **High-Value-Datasets** (Nachfolger der „Priority Data Sets", die gepflegten/
    dienstfähigen): `https://data.europa.eu/en/hvd-dashboard` bzw. `?is_hvd=true`
  - API `https://data.europa.eu/api/hub/search/`, SPARQL `.../data/sparql`
  - Facetten Land/Thema/Format/Lizenz; im Datensatz unter **„Distributions"** stehen die
    Zugriffs-URLs (WMS/WFS/OAPIF/ATOM/GeoTIFF/GPKG).
- **OpenDataCat** `https://opendatacat.net/` — GeoNetwork-Community-Katalog, hat viele
  nationale INSPIRE-Records geharvestet; bietet einen **OGC API Records**-Endpoint →
  direkt in QGIS MetaSearch einbindbar (näher am alten Geoportal-Gefühl).

**Grenzen von INSPIRE (und Umgang):** Metadaten ≠ Daten (viele „View only" oder tote
Dienste → immer `GetCapabilities` testen); uneinheitliche Titel (mehrsprachig +
Synonyme suchen, über INSPIRE-Thema statt nur Freitext); harmonisierte WFS haben
sperrige GML-Schemata (`cp:CadastralParcel`, `ps:ProtectedSite`) — für nutzbare Rohdaten
oft besser direkt zum **nationalen Fachdienst**. Faustregel: EU-Katalog zum *Entdecken
wer etwas hat*, dann runter auf die Landesebene für den brauchbaren Dienst.

## Deutschland — GDI-DE
- Portal `https://www.geoportal.de` · Geodatenkatalog `https://gdk.gdi-de.org`
- CSW (für MetaSearch/QGIS): `https://gdk.gdi-de.org/gdi-de/srv/ger/csw` (geprüft Dezember 2026)
- Nischen finden: Zuständige Behörde raten und per **Organisation** filtern, statt nur
  Freitext. Beispiele: „Streuobst"→Landesumweltamt (Thema *Land use/Habitats*);
  „historische Landnutzung/Uraufnahme"→Landesvermessung (*Land cover*); „Altlasten"→
  Landesumweltamt (*Restriction zones*, oft nur WMS/auf Anfrage).

## Brandenburg
- **MetaVer** `https://metaver.de` (suchen) · Geoportal `https://geoportal.brandenburg.de`
  (CSW GDI-BB: `https://geoportal.brandenburg.de/csw-gdi-bb/service`, testen) ·
  **Geobroker** `https://geobroker.geobasis-bb.de` (Produkt → „Online-Abruf" = exakte URL).
- CRS 25833 (≠ 5650!). Altdienste teils ISO-8859-1.

## Rheinland-Pfalz
- Portal `https://www.geoportal.rlp.de` — zentrale Suche, optional räumlicher Filter;
  Ergebnisse nach Diensttyp gruppiert; auf externen Katalog (DE/EU) umschaltbar.
- QGIS-Plugin **„GeoPortal.rlp Metadata Search"** (`plugins.qgis.org/plugins/gprlp_metadata_search/`).
  Naturschutz separat über LANIS. CRS 25832.
- **JSON-Suche aus der Shell** (Mapbender, gilt auch für das Geoportal Hessen,
  `www.geoportal.hessen.de`; geprüft Dezember 2026):
  ```bash
  curl -s 'https://www.geoportal.rlp.de/mapbender/php/mod_callMetadata.php?searchText=Naturschutzgebiet&outputFormat=json&resultTarget=web&searchResources=wfs' \
    | jq -r '.wfs.md.nresults, (.wfs.srv[].title)'
  ```
  Je Aufruf **ein** Ressourcentyp: `searchResources=wfs`, `wms` oder `dataset`; das
  Ergebnis liegt unter demselben Schlüssel (`.dataset.srv[]` mit `title`,
  `license_id`, `mdLink`). Kein Treffer heißt nur: nicht in diesem Katalog (die
  Einzellagen der LWK etwa fehlen dort, siehe `rheinland-pfalz-loreley.md`).

## Rumänien / Ausland
- Über die EU-Ebene: in `data.europa.eu` Geospatial-Suche → Land = Romania (ohne
  Sprachkenntnis an nationale Records). Nationale Dienste: ANCPI (`geoportal.ancpi.ro`,
  ArcGIS-REST/InspireView), Schutzgebiete `inspire.biodiversity.ro`. CRS 3844/3035.
  Fürs Banat grenzübergreifend oft Copernicus + OSM praktischer (siehe `banat-rumaenien.md`).

## Werkzeug: MetaSearch (QGIS-Kern-Plugin)
- Spricht **CSW 2.0.2** und **OGC API Records**. Aktivieren → *Web ▸ MetaSearch*.
- Tab **Services** → „Add default services", oder **New** → Name + **Basis-URL** (bei CSW
  nur die Basis-URL, nicht die volle GetCapabilities). Kataloge eintragen: GDK-DE,
  GDI-BB, OpenDataCat.
- Tab **Search** → Stichwort + „Set map extent" (räumlich) → Treffer → **„Add to QGIS"**
  legt die WMS/WFS/WCS-Verbindung an (wenn der Record eine Dienst-URL trägt; sonst URL
  aus Metadaten kopieren und manuell verbinden).

## 60-Sekunden-Bewertung eines Treffers
Reihenfolge: **1. lebt der Dienst?** (`GetCapabilities` im Browser → kommt XML?) →
**2. Lizenz** (dl-de/by-2-0, CC BY, GeoNutzV vs. „auf Anfrage") → **3. Auflösung/Maßstab**
(Layername, `MinScaleDenominator`). Nebenbei: CRS passend (25832/25833/3844)?
Download vorhanden (WFS/ATOM/WCS) oder nur View (WMS)? Anbieter plausibel?

## Kochrezept: von der vagen Frage zum Layer
1. **Ebene wählen:** Fachthema + konkrete Region → Landesebene zuerst (nicht EU).
2. **Katalog suchen** (räumlich filtern); kein Treffer → externen Katalog/Behörde-Filter.
3. **Treffer bewerten** (60-Sek-Heuristik).
4. **Dienst-URL holen** (aus Detailansicht; `GetCapabilities` anhängen; Browser-Check).
5. **In QGIS laden** (Data Source Manager ▸ WFS/WMS; Projekt-CRS setzen).
6. **Nichts gefunden?** Fallback: `data.europa.eu` (HVD) → OpenDataCat via MetaSearch →
   **QuickOSM** (z. B. `landuse=orchard`) als pragmatischer Ersatz.
7. **Ausland (Banat):** Schritt 1 kippt — gleich EU-Katalog/Copernicus/OSM, weil
   grenzübergreifend einheitlicher; nationale Dienste nur für Detail.
