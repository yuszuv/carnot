# EU, Rumänien & Serbien — Statistik

Regionaldaten fürs Ausland; Join an Geometrie → `join-an-geometrie.md`.
Verifikationsstand August 2026.

## Eurostat — EU-Regionaldaten (NUTS/LAU)
- **Was:** Bevölkerung, Demografie, BIP/BRP, Arbeitsmarkt, Landwirtschaft, Bildung …
  auf **NUTS 0–3** (teils LAU/Gemeinde).
- **Web:** Datenbrowser `https://ec.europa.eu/eurostat/databrowser/`.
- **REST-API (frei, KEIN Key):** Basis
  `https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/<CODE>?format=JSON&…`
  Beispiel (getestet): `.../data/demo_r_pjangrp3?format=JSON&geo=RO42&time=2023&sex=T&age=TOTAL`
  (RO42 = Region Vest). SDMX-2.1 unter `.../sdmx/2.1/data/<CODE>`. Bulk/TOC unter
  `ec.europa.eu/eurostat/data/bulkdownload`. Bequem: R `eurostat`, Python `eurostat`/`pandasdmx`.
- **Schlüssel:** Dimension `geo` = **NUTS-Code** (`RO`=Land, `RO42`=NUTS-2,
  `RO424`=Kreis Timiș NUTS-3). LAU = NUTS-3 + nationaler Gemeindecode.
- **Zeitraum/Version:** viele Reihen ab ~2000; **NUTS wird revidiert** (2016/2021/2024)
  — Tabellen- und Geometrie-Version müssen zusammenpassen.
- **Geometrie (GISCO):** NUTS-Grenzen
  `https://ec.europa.eu/eurostat/web/gisco/geodata/statistical-units/territorial-units-statistics`
  (Jahr wählen; GeoPackage/SHP/GeoJSON/TopoJSON; Maßstab 01M–60M; CRS 3035/4326/3857).
  LAU/Länder analog; Distribution-API `https://gisco-services.ec.europa.eu/distribution/v2`.
  Join: GISCO-Attribut `NUTS_ID` ↔ Eurostat-`geo`. Web/d3 → 4326; flächentreu → 3035.

## Rumänien — INS TEMPO-Online
- **Was:** zentrale Zeitreihen-DB des INS (Bevölkerung, Demografie, Landwirtschaft,
  Wirtschaft …), ab **1990**.
- **Portal:** `http://statistici.insse.ro:8077/tempo-online/` (EN wählbar).
- **API:** **keine offizielle REST-API.** Zugriff = interaktive Matrixauswahl +
  Export (CSV/XLS). Inoffizielle Endpunkte (`:8077/tempo-ins/matrix/<CODE>`, `/pivot`)
  nutzen Community-Tools (R `rTempo`, `gov2-ro/tempo-ins-dump`) — **unbestätigt**, können
  sich ändern.
- **Schlüssel:** Tabellen = **Matrixcodes** (z. B. `POP107D` Bevölkerung/localitate,
  `AGR*` Landwirtschaft). Ortsschlüssel = **SIRUTA** (6-stellig); Exporte enthalten oft
  nur den Ortsnamen → über SIRUTA-Nomenklator nachschlüsseln.
- **Tiefe:** macroregiune → regiune (≈NUTS-2) → **județ** (≈NUTS-3) → **localitate (UAT)**.
- **Banat/Timiș:** Matrix → Filter `Județ = Timiș` (bzw. localitate) → Export; oder
  EU-harmonisiert Eurostat NUTS-3 `RO424`.
- **SIRUTA-Nomenklator:** INS `insse.ro` (Nomenclatoare/SIRUTA); offen
  `https://data.gov.ro/dataset/siruta` (Cod SIRUTA, Ortsname, Mediu, Cod județ, ~3.222 UAT).

## Rumänien — Zensus (RPL 2011/2021)
- **Portal:** `https://www.recensamantromania.ro/rezultate-rpl-2021/` (endgültige
  Ergebnisse `/rezultate-definitive/`, ethno-kulturell `/…-caracteristici-etno-culturale-…/`).
  Bevölkerung, **Ethnie/Muttersprache/Religion**, Bildung, Wohnen bis **localitate**.
  Tabellen XLS/CSV/PDF, kein API. Schlüssel **SIRUTA**.
- **Caveat:** Kategorie **„nedeclarat"** (nicht deklariert) 2021 erheblich → Anteile
  auf die *deklarierende* Grundgesamtheit beziehen, nicht auf die Gesamtbevölkerung,
  sonst werden Minderheiten unterschätzt.
- Hinweis: Ethnie/Religion je Ort mit Personen-/Kulturbezug historisch → eher
  `banat-recherche` (Manuilă 1930 etc.); hier der *aggregierte* aktuelle Zensus.

## Rumänien — Verwaltungsgeometrie (für den Join)
- **geo-spatial.org** (Community, aus ANCPI-Public-Data, **mit SIRUTA-Attribut** —
  bestes Join-Ziel): Județe/UAT-Polygone unter
  `https://geo-spatial.org/descarcare/date/administrative-boundaries/`.
- **ANCPI-Geoportal** `https://geoportal.gov.ro/` (offiziell, Limite administrative);
  **GISCO** (EU-harmonisiert); **GADM** `https://gadm.org/` (schnell, aber ohne
  SIRUTA → Join nur über Namen, fehleranfällig; nur nicht kommerziell). Aktueller als
  geo-spatial.org (Stand 2022): ANCPI-Verwaltungseinheiten auf data.gov.ro
  (`unitati-administrativ-teritoriale-api`, CC BY 4.0). Lizenzen → `lizenzen.md`.

## Serbien (kurz) — RZS
- Statistisches Amt `https://www.stat.gov.rs/en-us/`; Dissemination-DB (Export)
  `https://data.stat.gov.rs/`. Bevölkerung (Zensus 2022), Wirtschaft, Landwirtschaft
  für **Vojvodina/serbischen Banat** (okrug/opština). GIS-/Raumeinheiten-Register
  `…/oblasti/registar-prostornih-jedinica-i-gis/` (NSTJ = serb. NUTS-Pendant). Keine
  bestätigte offene REST-API; Zugang über Portalexport. Gemeindeschlüssel an das
  RZS-GIS-Register joinen (GISCO deckt RS nur grob).

## Unbestätigt
INS-Tempo JSON-Endpunkte (`:8077/tempo-ins/matrix|pivot`, nur Community); Serbien
REST-API (nicht belegt).
