# Naturschutz — Schutzgebiete

Für jede Schutzgebiets-Anfrage. Schwerpunkt sind die **Schutzgebiets-Kulissen**
(Flächen), nicht das Arten-/Biotop-Detailkataster. Verifikationsstand August 2026.

## Kategorien in Kürze (damit klar ist, was man zieht)
- **NSG** — Naturschutzgebiet (§23 BNatSchG), strengster Flächenschutz.
- **LSG** — Landschaftsschutzgebiet (§26), großflächiger, milderer Schutz.
- **Nationalpark** (§24), **Biosphärenreservat** (§25, mit Zonierung),
  **Naturpark** (§27), **Nationales Naturmonument**.
- **FFH-Gebiet** (Fauna-Flora-Habitat, EU-Habitat-Richtlinie) und
  **SPA/Vogelschutzgebiet** (EU-Vogelschutz-Richtlinie) bilden zusammen das
  **Natura-2000**-Netz.
- **Erhaltungszielverordnung (EZV)** / Bewirtschaftungserlasse — die
  rechtlichen Vorgaben zu FFH-Gebieten (in BB als eigene Layer verfügbar).

„Bürokratie-Gedöns" in erträglichem Maß: Für den Alltag reicht meist NSG + LSG +
FFH + SPA + Naturpark. Zonierungen/EZV nur ziehen, wenn konkret gebraucht.

## Deutschland gesamt — BfN (erste Wahl, alle Kategorien in einem Dienst)
- WMS: `https://geodienste.bfn.de/ogc/wms/schutzgebiet?SERVICE=WMS&REQUEST=GetCapabilities`
- WFS: `https://geodienste.bfn.de/ogc/wfs/schutzgebiet?SERVICE=WFS&REQUEST=GetCapabilities`
- Layer/FeatureTypes: `Naturschutzgebiete`, `Landschaftsschutzgebiete`,
  `Naturparke`, `Nationalparke`, `Biosphaerenreservate` (+ `_Zonierung`),
  `Nationale_Naturmonumente`, `Vogelschutzgebiete`, `Fauna_Flora_Habitat_Gebiete`
- CRS: nativ 25832; auch 25831/25833, 4326, 4258, 3857, 3035 u. a.
- Lizenz: GeoNutzV / Open Data (Quellenangabe). Hinweis: „nicht für Planungszwecke".
- Nutzung: beste bundesweite Ein-Punkt-Quelle. Für DE immer zuerst hier schauen.

## Brandenburg — LfU/MLUK (landesscharf, mit Zonierung)
- WFS: `https://inspire.brandenburg.de/services/schutzg_wfs?SERVICE=WFS&REQUEST=GetCapabilities`
  (Titel „WFS Schutzgebiete BB / WFS-LFU-SCHUTZG")
- Auch als Shape-Download über Geobroker (`geobroker.geobasis-bb.de`, Produkt
  „Schutzgebiete NSG/LSG/…"); INSPIRE-harmonisierter WFS „WFS-LfU-PS-SCHUTZG" existiert.
- FeatureTypes (deegree `app:`): `app:nsg`(+`_mz`), `app:lsg`(+`_mz`),
  `app:natp`(+`_mz`), `app:br`(+`_mz`), `app:np`(+`_mz`) [Naturpark],
  `app:ffh`, `app:spa`, `app:ezv` [Erhaltungsziel-VO], `app:be`(+`_mz`) [Bewirtschaftungserlass]
- CRS: DefaultCRS **25833**; auch 25832, 4326, 3857
- Lizenz: dl-de/by-2-0.
- Nutzung: wenn rechtsverbindliche Landesgeometrie inkl. Zonierung nötig ist
  (statt BfN-Generalisierung).

### Brandenburg — Fachdaten über Schutzgebietsflächen hinaus (LfU)
Wenn nicht die Kulisse, sondern die *fachliche* Ebene gebraucht wird:
- **Biotopkartierung / §30-Biotope / FFH-LRT (BBK):** WMS `https://inspire.brandenburg.de/services/bbk_wms?SERVICE=WMS&REQUEST=GetCapabilities`, WFS `.../bbk_wfs?...`; Download-ZIP `https://data.geobasis-bb.de/geofachdaten/Natur_und_Landschaft/Biotope_und_Lebensraumtypen/biotope_lrt.zip` (Layer `BK_FFH_f/_l/_p`). Attribute u. a. `FK_BIOTYP`, `FK_BBGNAT` (§30-Status), `FK_FFHLRT`, `FK_FFHGES` (LRT-Erhaltungszustand). CRS 25833, dl-de/by-2-0. Stand laufend fortgeführt — Bearbeitungsstand prüfen.
- **Kompensations-/Ökokonto-Flächen (EKIS):** WFS `https://maps.brandenburg.de/services/wfs/ekis?SERVICE=WFS&REQUEST=GetCapabilities`, WMS `.../wms/ekis?...`. Eingriffe (Punkte) + Kompensationsflächen (Polygone) mit Maßnahmen-Sachdaten. 25833, dl-de/by-2-0.
- **Arten (Fauna):** WFS-LFU-ARTEN (Artenkataster) — nur **MTB-genau** (Messtischblatt), sensible Arten gesperrt; exakte URL über Geoportal/MetaVer „Online-Abruf". Grobkulisse, kein parzellenscharfer Nachweis.
- Bundesweit: BfN FFH-LRT-Verbreitung als INSPIRE-WMS je LRT-Gruppe (`geodienste.bfn.de/ogc/wms/INSPIRE_HB_DE_FFH_LRT_*_distribution`), Raster/aggregiert, „nicht für Planungszwecke".

## Rheinland-Pfalz (Loreley) — LANIS
- INSPIRE-WFS: `https://geodaten.naturschutz.rlp.de/kartendienste_naturschutz/mod_ogc/wfs_getmap.php?mapfile=group_gdide&SERVICE=WFS&REQUEST=GetCapabilities&VERSION=2.0.0`
- Einzel-WMS NSG: `.../mod_ogc/wms_getmap.php?mapfile=naturschutzgebiet&SERVICE=WMS&REQUEST=GetCapabilities&VERSION=1.3.0`
- weitere Kategorien nach Muster `mapfile=<name>`; Details in `rheinland-pfalz-loreley.md`.
- Loreley-relevant: FFH + SPA „Mittelrheintal", Naturpark Nassau, umliegende LSG.

## Europa — EEA Natura 2000 (einheitlich EU-weit)
- WMS: `https://bio.discomap.eea.europa.eu/arcgis/services/ProtectedSites/Natura2000Sites/MapServer/WMSServer?request=GetCapabilities&service=WMS`
- Katalog + Vektor-Download (Shapefile/GDB/GPKG, jährliche Version): `https://sdi.eea.europa.eu/catalogue` (Datensatz „Natura 2000 (vector)")
- Viewer: `https://natura2000.eea.europa.eu`
- WMS-Layer: `0` = Habitats+Birds gesamt, `1` = Birds/SPA, `2` = Habitats/SCI/SAC
- CRS: WMS CRS:84/4326/3857; Vektor-Download meist 3035.
- Lizenz: EEA-Bedingungen, frei mit Quellenangabe (nationale Datenhoheit bei
  Mitgliedstaaten).
- Nutzung: **ein Datensatz für alle EU-Länder** — ideal fürs Banat (RO) und
  grenzüberschreitend. Für DE genügt aber meist BfN.

## Global — Protected Planet / WDPA (Vorsicht Lizenz!)
- Portal: `https://www.protectedplanet.net` · API: `https://api.protectedplanet.net` (Token nötig)
- Inhalt: WDPA/WD-OECM, alle IUCN-Kategorien weltweit; Attribute WDPAID, NAME,
  DESIG, IUCN_CAT, STATUS. CRS 4326.
- **Lizenz-Fallstrick:** frei nur **nicht-kommerziell**, **keine
  Weiterverteilung** der Rohdaten, kommerzielle Nutzung nur mit schriftlicher
  Genehmigung UNEP-WCMC. Pflichtzitat „UNEP-WCMC and IUCN (Jahr) Protected
  Planet: WDPA, Cambridge, UK".
- Nutzung: **nur globaler Notnagel** außerhalb Europas. In Europa immer EEA/BfN
  vorziehen. Vor Weitergabe/Publikation Bedingungen prüfen.

## Wahl-Leitfaden
1. Deutschland, alle Kategorien schnell → **BfN**.
2. BB/RLP rechtsverbindlich, mit Zonierung → **Länder-WFS**.
3. Europa/Ausland, Natura 2000 einheitlich → **EEA**.
4. Weltweit außerhalb EU → **WDPA** (Lizenz beachten) oder nationaler Dienst
   (RO: `banat-rumaenien.md`).

Beschaffen: WFS mit `scripts/wfs_to_gpkg.sh` auf den Ausschnitt clippen; für den
Feldeinsatz als GPKG-Snapshot mitnehmen (siehe `qgis-qfield-integration.md`).
