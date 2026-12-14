# Welt — Zahlen je Land

Kennzahlen je Staat weltweit (Einwohner, Fläche, Agrarzahlen), etwa für eine
Weltkarte mit Rand-Tafel. Join über ISO 3166 → `join-an-geometrie.md`, Abschnitt
„Welt — ISO 3166“; Geometrie, Hauptstädte und Flaggen → geodaten-quellen
`references/welt.md`. Verifikationsstand Dezember 2026.

**Ein Stichjahr für alle Länder.** Eine Tafel mischt sonst Jahre, ohne dass es
jemand merkt. Jahr und Quelle in die Quellenzeile.

## Weltbank (World Development Indicators)
- **API v2, ohne Key:**
  `https://api.worldbank.org/v2/country/all/indicator/SP.POP.TOTL?format=json&date=2024&per_page=300`
  liefert ein JSON-Array `[Seiteninfo, Werte]`; je Wert `countryiso3code`, `date`,
  `value`. `per_page=300` holt alle Länder und Aggregate auf einer Seite (266
  Zeilen).
- **Aggregate filtern** (Regionen, Einkommensgruppen, teils mit leerem
  `countryiso3code`): nur Codes aus der Länderliste behalten, siehe
  `join-an-geometrie.md`. 217 Länder, darunter Kosovo als `XKX`; Taiwan fehlt.
- **Indikatoren:** Einwohner `SP.POP.TOTL`; Fläche gesamt `AG.SRF.TOTL.K2`, Landfläche
  `AG.LND.TOTL.K2` (beide km², Quelle FAO). Einwohner 2024 und 2025 lückenlos; Fläche
  2024 fehlt bei 4 Ländern.
- `mrnev=1` statt `date` holt je Land den jüngsten Wert, aber **aus verschiedenen
  Jahren** (Fläche: 213 × 2024, 2 × 2023, 1 × 2021). Für eine Tafel lieber ein festes
  Jahr und Lücken von Hand füllen.
- Mehrere Länder: `/v2/country/DEU;FRA/indicator/…`.
- **Lizenz CC BY 4.0** (WDI-Datensatz im Data Catalog), Quelle „World Bank, World
  Development Indicators, <Indikator>, Abruf <Datum>“.

## UN World Population Prospects (WPP 2024)
- Neueste Revision 2024, die nächste ist für Juli 2027 angekündigt. Schätzungen
  1950–2023, ab 2024 Projektionen bis 2100.
- **Bulk-CSV:**
  `https://population.un.org/wpp/assets/Excel%20Files/1_Indicator%20(Standard)/CSV_FILES/WPP2024_Demographic_Indicators_Medium.csv.gz`
  (16,5 MB). Spalten u. a. `ISO3_code`, `LocID` (M49), `Location`, `LocTypeName`,
  `Time`, `TPopulation1July`, `PopDensity`. **Einwohner in Tausend.** Länder:
  `LocTypeName = 'Country/Area'` (237, mit Taiwan `TWN` und Kosovo `XKX`).
- Die **Daten-API verlangt einen Token** (401 ohne): Bulk-CSV oder Weltbank nehmen.

## FAOSTAT
- Agrarzahlen weltweit: Anbauflächen, Erträge, Tierbestände, Landnutzung.
- **Bulk-Downloads ohne Login**, Liste mit Datum und Größe:
  `https://bulks-faostat.fao.org/production/datasets_E.json`. Beispiele:
  `Production_Crops_Livestock_E_All_Data_(Normalized).zip` (QCL, 33 MB),
  `Inputs_LandUse_E_All_Data_(Normalized).zip` (RL, 2,9 MB).
- Die API unter `faostatservices.fao.org` verlangt einen Token (401 ohne).
- Spalten `Area Code`, `Area Code (M49)`, `Area`, `Item`, `Element`, `Year`, `Unit`,
  `Value`, `Flag`. **Kein ISO-Code**, nur M49 → `join-an-geometrie.md`. Falle China:
  `China` (M49 `159`) schließt Taiwan, Hongkong und Macao ein, `China; mainland`
  (`156`) ist `CHN`. Untergegangene Staaten (Tschechoslowakei, Serbien und Montenegro,
  Sudan alt) stehen als eigene Zeilen.
- **Lizenz CC BY 4.0** mit den Zusatzbedingungen der FAO-Datenbanken.

## Our World in Data
- Bereinigte Reihen als CSV: `https://ourworldindata.org/grapher/<slug>.csv`
  (z. B. `population`), Spalten `Entity`, `Code`, `Year`, Wert; Metadaten unter
  `<slug>.metadata.json` (`citationShort` nennt die Ursprungsquellen).
- `Code` ist ISO alpha-3; Aggregate tragen `OWID_…` oder keinen Code, Kosovo
  `OWID_KOS`.
- OWID-eigene Aufbereitung CC BY 4.0; die Ursprungsquelle der Reihe mit nennen und
  deren Lizenz beachten.

## Eurostat außerhalb der EU
Zahlen zu Ländern außerhalb EU/EFTA/Kandidaten nur nicht kommerziell →
`lizenzen.md`. Für Weltkarten Weltbank oder UN WPP nehmen.

## Kochrezept Rand-Tafel (Land, Hauptstadt, Fläche, Einwohner, Flagge)
1. **Länder:** Natural Earth `ne_10m_admin_0_countries_deu`, Felder `NAME_DE`,
   `ADM0_A3`, `ISO_A3_EH`, `ISO_A2_EH` (geodaten-quellen `references/welt.md`, „Länder und
   Grenzen“).
2. **Hauptstadt:** `ne_10m_populated_places` mit `ADM0CAP = 1`, über `ADM0_A3` an die
   Länder (ebenda).
3. **Fläche und Einwohner:** Weltbank `AG.SRF.TOTL.K2` und `SP.POP.TOTL`, **ein Jahr
   für alle**, Aggregate gefiltert.
4. **Flagge:** Wikidata `P41` über `P298` (ISO alpha-3) oder flag-icons über
   `ISO_A2_EH` in Kleinbuchstaben (geodaten-quellen `references/welt.md`, „Flaggen“).
5. **Join über `ISO_A3_EH`**; die Fehltreffer aus `join-an-geometrie.md` (Kosovo,
   Kanalinseln, Flächen ohne Zahl) von Hand.
6. **Ergebnis:** eine Tabelle (CSV oder GPKG) mit Quellenzeile, etwa „Grenzen:
   Natural Earth; Zahlen: World Bank WDI 2024, CC BY 4.0; Flaggen: Wikimedia
   Commons“.

## Früherer Stand (Stichjahr)
- Weltbank mit `date=JJJJ` (Einwohner 2008 für alle 217 Länder vorhanden); UN WPP mit
  `Time = JJJJ`, Schätzungen ab 1950.
- Länder und Grenzen des Stichjahrs (CShapes) → geodaten-quellen `references/welt.md`,
  „Früherer Stand (Stichjahr)“. Dort fehlen ISO-Codes; die Zuordnung über `gwcode`
  steht ebenda.
- Staaten, die es im Stichjahr gab und heute nicht (oder umgekehrt), joinen nicht
  über heutige ISO-Codes: Weltbank und WPP führen nur heutige Länder
  rückwirkend. Solche Zeilen von Hand füllen.

## Unbestätigt
- Lizenz von UN WPP: laut Sekundärangaben CC BY 3.0 IGO; auf den Seiten der
  Population Division nicht gefunden. Vor einer Veröffentlichung nachsehen.
