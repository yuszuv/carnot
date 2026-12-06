# Deutschland — amtliche & historische Statistik

Tabellen/Zeitreihen finden und exportieren; Join an Geometrie → `join-an-geometrie.md`.
Verifikationsstand August 2026. **Kernbefund:** fast alles läuft über *eine*
API-Technik (GENESIS-Webservice) — destatis, regionalstatistik.de, Landesämter,
Zensus sind technisch gleich.

## destatis GENESIS-Online — `genesis.destatis.de`
- **Was:** bundesweite amtliche Statistik (Bevölkerung, Wirtschaft, Landwirtschaft …),
  räumlich meist **Bund + Länder** (tiefer → regionalstatistik.de).
- **Web:** `https://www-genesis.destatis.de/datenbank/online` · Direktsprung per
  Tabellencode `…/datenbank/online/statistic/12411/table/12411-0015`.
- **REST-API:** Basis `https://www-genesis.destatis.de/genesisWS/rest/2020/`
  (Methoden z. B. `helloworld/whoami`, `data/tablefile`). Doku „GENESIS-Webservices
  Einführung" (V5.1). **Seit 27.11.2025 nur noch POST** (SOAP + GET abgeschaltet).
- **Zugang:** Web-Abruf kleiner Tabellen frei; **API braucht kostenlosen Account**
  (username/password bzw. Token). Zellen-/Ratelimits je Kontotyp (Doku).
- **Tabellencode-Logik:** 5-stellige Statistiknummer (1…=Bevölkerung, 4…=Land-/
  Forstwirtschaft, 5…=Gewerbe, 6…=Handel, 7…=Finanzen) + „-" + 4-stellige Nr.
  Beispiele: `12411` Bevölkerungsfortschreibung, `41241` Anbau auf dem Ackerland.
  Codes sind bund-/länderübergreifend gleich → derselbe Code an mehreren Instanzen.
- **Format/Schlüssel:** CSV (flat/ffcsv), xlsx, JSON, XML; Regionalschlüssel als Merkmal.
- Bequem: R-Paket `restatis`, Python-Clients.

## Regionalstatistik.de (Regionaldatenbank Deutschland) — Standard für Kreis/Gemeinde
- **Web:** `https://www.regionalstatistik.de/genesis/online` · REST analog
  `https://www.regionalstatistik.de/genesisWS/rest/2020/` (per `whoami` bestätigen).
- **Zugang:** Web-Abruf frei; **API-Nutzung seit 19.05.2025 nur nach kostenloser
  Registrierung**; POST-Umstellung wie destatis.
- **Tiefe/Zeitraum:** Bund/Land/**Kreis/Gemeinde**; jährlich **ab 1995**,
  **Gemeindeebene erst ab Berichtsjahr 2008**. Vor 1995 → historische Quellen (unten).
- **Schlüssel:** **AGS** (Kreis 5-stellig, Gemeinde 8-stellig) in eigener Spalte =
  Join-Feld. Gleiche Tabellencodes wie GENESIS-Bund, nur regional tiefer.

## Statistische Landesämter
- **Rheinland-Pfalz** (`statistik.rlp.de`): Regionalportal **„Meine Heimat"**
  (`meine-heimat-statistik.de`, Beta) — alle Gemeinden/VG/Kreise, viele Jahre, aber
  historische Jahre fast nur Gesamtbevölkerung; Statistische Berichte (Reihe C =
  Landwirtschaft) als PDF für tiefere/ältere Fachdaten.
- **Berlin-Brandenburg** (`statistik-berlin-brandenburg.de`): StatIS-BBB **deaktiviert**,
  neues Datenportal im Aufbau → bis dahin BB-Kreis/Gemeindedaten über
  **regionalstatistik.de** (identischer Pool).
- Faustregel: lange Landesreihen → Landesinstanz; bundesweiter Kreisvergleich →
  regionalstatistik.de (harmonisiert).

## Zensus 2011 & 2022 — `ergebnisse.zensus2022.de`
- Bevölkerung/Haushalte/**Gebäude & Wohnungen** bis Gemeinde **und Gitter (10 km/1 km/
  100 m)**. Web-Datenbank + API (gleiche GENESIS-Technik), alle Tabellen frei.
- **Gemeindetabellen** → Join per AGS an VG250. **Gitterdaten** (CSV, Zell-ID im
  INSPIRE-Gitter, EPSG:3035) → **nicht** über AGS, sondern über den BKG-„GeoGitter"-
  Layer (separat, via geodaten-quellen).

## Agrarstatistik & Nutzhanf
- **Bodennutzungshaupterhebung (BNHE):** jährlich (Vollerhebung 2010/2016/2020/2023),
  Anbauflächen aller Kulturen. **Landwirtschaftszählung (LZ) 2010/2020:** dezennale
  Totalerhebung (Betriebsstruktur, Bodennutzung, Ökolandbau).
- **Anbaufläche je Kreis/Jahr:** regionalstatistik.de, Statistik **41241** („Anbau
  auf dem Ackerland"); Betriebe/Fläche `41120/41141`. Gemeindeebene bei Agrar meist
  nicht (Geheimhaltung).
- **Nutzhanf — wichtig:** zuständig ist die **BLE** (`ble.de` → Nutzhanf), aber nur
  für THC-Kontrolle; sie publiziert Fläche/Betriebe jährlich **nur Bund + Bundesland**
  (z. B. 2024: 7.116 ha/623 Betriebe; RLP 69 ha/14 Betriebe). Anbau erst **ab 1996**
  erlaubt. In destatis/regionalstatistik taucht Hanf nur in **„(sonstige)
  Handelsgewächse"** aggregiert auf — **keine eigene Kreis-Position**, und bei wenigen
  Betrieben greift Geheimhaltung. Konsolidierte Bundes-Zeitreihe: Branchen-Sekundär-
  quelle „ELEMENTE – Zahlenwerk Industriehanf" (als Sekundär kennzeichnen).

## Historische amtliche Statistik
- **histat** (`histat.safe-frankfurt.de`; bis 2021 bei GESIS, `histat.gesis.org` löst
  nicht mehr auf): >250.000 historische Zeitreihen, teils Excel/CSV. Kostenlose
  Registrierung, Nutzung für Forschung und Lehre, Weitergabe nur mit Erlaubnis
  (Bedingungen → `lizenzen.md`).
- **Statistische Jahrbücher / „Statistik des Deutschen Reichs":** digitalisiert über
  `statistischebibliothek.de`, `digizeitschriften.de`. Einstieg: Clio-Guide
  „Historisch-statistische Daten".
- **Realismus:** historisch meist Reich/Länder/Regierungsbezirke; **Kreisebene selten**
  (am ehesten Bevölkerung/Fläche). Historische Gebietsstände passen oft nicht auf
  heutiges VG250 (Kreisgrenzen vor Reformen).

## Gemeindeverzeichnis (Schlüssel-Referenz)
- **GV-ISys** (destatis): `…/Regionales/Gemeindeverzeichnis/` — Referenzliste aller
  Gemeinden mit **AGS und ARS**, Downloads, dokumentiert Umschlüsselungen. Zum
  Prüfen/Aktualisieren der Schlüssel (Details → `join-an-geometrie.md`).

## Kochrezept „Nutzhanf-Anbaufläche im Rhein-Lahn-Kreis in den 1990ern"
Ehrliche Ansage zuerst: **ein exakter Kreiswert für die 90er ist amtlich frei fast
sicher nicht verfügbar** (Geheimhaltung; Hanf nur in „Handelsgewächse"; BLE nur
Land/Bund; regionalstatistik ab 1995). So weit es geht:
1. **Bund/Land-Rahmen von der BLE** (verlässlichste Hanf-Reihe; vor 1996 = 0; für die
   90er BLE direkt anfragen oder Sekundär-Zeitreihe nutzen).
2. **Kreisebene versuchen:** regionalstatistik.de `41241`, Region Rhein-Lahn-Kreis
   (**AGS 07141**), Merkmal „Handelsgewächse" — Erwartung: keine Hanf-Einzelzeile
   oder gesperrt; zeitlich erst ab 1995.
3. **Landesamt RLP** (Statistische Berichte Reihe C) als PDF prüfen.
4. **Historisch/gedruckt:** Statistische Jahrbücher RLP der 90er / Kreisjahrbücher.
5. **Belastbarer Kreiswert nur per Sonderauswertung** (formlose Anfrage BLE +
   Statistisches Landesamt RLP).
6. Kartografisch: Wert (mind. Land) per **AGS `07141` an VG250** (`vg250_krs`), Schlüssel
   als Text, Gebietsstand des Jahres beachten.
**Bottom line:** „Bund/Land ja, Kreis praktisch nein" — dem Nutzer sofort sagen.

## Unbestätigt (vor Nutzung testen)
Exakte REST-Pfade von regionalstatistik.de/Zensus (per `whoami`); konkrete
Zellen-Ratelimits; exakter Kreis-Tabellencode für „Handelsgewächse/Hanf".
