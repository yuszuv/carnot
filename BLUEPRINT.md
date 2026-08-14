# Skill-Landkarte (Blueprint) — carnot

Stand: August 2026. Zweck: festhalten, **welche Skills es geben soll**, wo ihre
Grenzen verlaufen, wann sie triggern und wie sie zusammenspielen — damit wir
iterativ bauen, ohne dass sich Scopes vermischen oder Trigger sich in die Quere
kommen. Kein Bau-Dokument, sondern die Landkarte davor.

---

## Leitprinzip: nach Scope trennen, nicht nach Thema

Ein großer Allzweck-Skill triggert schlecht und lädt jedes Mal viel Kontext.
Mehrere **fokussierte** Skills komponieren besser — Claude nutzt sie automatisch
zusammen. Deshalb trennen wir.

**Der Trennschnitt-Test** — eine Frage entscheidet, wohin eine Anfrage gehört:

> *Gleiche **Quellen-Familie** und gleiche **Art von Ergebnis**?* → gleicher Skill.

- Ergebnis = **räumlicher Layer** (Quellen: WMS/WFS/OSM/Downloads) → `geodaten-quellen`
- Ergebnis = **Tabelle/Kennzahl** (Quellen: Statistikportale/APIs) → `statistik-quellen`
- Ergebnis = **Personen-/Archivdatensatz** (Quellen: Kirchenbücher, OSB, Archive) → `banat-recherche`
- Ergebnis = **fertiges Dokument aus vielen Quellen** → **Projekt** (orchestriert Skills), kein eigener Daten-Skill

---

## Die Landkarte auf einen Blick

| Skill / Projekt | Ergebnis-Typ | Kernquellen | Status |
|---|---|---|---|
| **geodaten-quellen** | räumliche Layer (GeoPackage/GeoJSON, QGIS/QField) | BKG, LGB/Geobroker, DWD, BfN, EEA, OSM, Copernicus, GTFS/CFR … | vorhanden, wird **erweitert** |
| **statistik-quellen** | Tabellen/Zeitreihen (+ Join an Geometrie) | Regionalstatistik.de, GENESIS/destatis, Agrarstrukturerhebung, hist. Statistik | **neu** |
| **banat-recherche** | Kultur-/Geschichts-/Personen-/Ortsdaten | Matricula, Ortssippenbücher, DVHH/banaterra, Staatsarchive, hist. Volkszählungen | **neu** |
| **(Projekt) rumänien-reiseführer** | fertiger Reiseführer | nutzt alle obigen + Web-Recherche + Gestaltung | Projekt, **kein** Skill |

---

## Routing-Spickzettel (wenn Anfrage … → …)

- „Luftbild/Höhe/Grenze/Schutzgebiet/OSM/Bahn als Layer für …" → **geodaten-quellen**
- „Wo finde ich in INSPIRE den Datensatz zu …" → **geodaten-quellen** (Discovery)
- „Verbreitung von Art X (Wildbiene, Bär …)" → **geodaten-quellen** (Arten/Biodiversität)
- „Anbaufläche/Einwohner/Betriebe pro Kreis, Zeitreihe, historisch" → **statistik-quellen**
- „Nutzhanf-Anbaufläche 90er im Rhein-Lahn-Kreis" → **statistik-quellen** (+ ggf. hist. Landnutzung aus geodaten-quellen)
- „Kirchenbuch/Vorfahren/Ortssippenbuch/Familie aus dem Banat" → **banat-recherche**
- „Mach mir einen Reiseführer/Kapitel über …" → **Projekt**, das die Skills zieht

---

## Die Skills im Detail

### 1. geodaten-quellen (bestehend → erweitern)

- **Scope:** freie Geodaten finden, beschaffen, aufbereiten, in QGIS/QField/Web einbinden.
- **NICHT:** Kartengestaltung (→ kartengestaltung), Agrarantrag (→ agrarantrag-bb-gis), fachliche Datenbewertung, reine Statistik-Tabellen (→ statistik-quellen), Genealogie (→ banat-recherche).
- **Geplante Erweiterungen (3 Referenzen):**
  1. **Katalog-/INSPIRE-Discovery** — wie man im INSPIRE-Heuhaufen die Nadeln findet: INSPIRE-Geoportal-Filter, nationale CSW-Kataloge (GDI-DE, geoportal.brandenburg.de, RLP), „Priority Datasets", Metadaten lesen/Qualität bewerten, Dienst-URL nach QGIS holen.
  2. **Arten/Biodiversität** — Vorkommens- und Verbreitungsdaten: GBIF (Punkte), IUCN Range, EU-Art.-17-Raster, LCIE, iNaturalist. Deckt **Mohn-Wildbiene** und den **Bären**. (Achtung: schutzsensible Arten teils unscharf verortet.)
  3. **BB-Fachdaten vertiefen** — Naturschutz *über Schutzgebietsflächen hinaus* (Biotopkartierung, FFH-Monitoring), **Humus/Boden-Kohlenstoff** (Boden-C, LBGR/BGR, ggf. Fernerkundung), Klima/DWD ist bereits drin.
- **Deine Beispiele, die hier landen:** INSPIRE-Suche, Wildbiene, BB naturschutz-/humus-/klimafachlich, OSM, Verkehr/Bahn (schon vorhanden).

### 2. statistik-quellen (neu)

- **Scope:** amtliche & historische **Statistik/Regionaldaten** als Tabellen/Zeitreihen finden und nach QGIS/Analyse bringen — inkl. **Join an Geometrie** über Amtliche Gemeindeschlüssel (AGS), Kreise/Gemeinden aus VG250.
- **Kernquellen:** Regionalstatistik.de (GENESIS-Regional), destatis GENESIS-Online (API), Agrarstrukturerhebung/Landwirtschaftszählung, Statistische Jahrbücher (historisch), für RO: INS Tempo-Online; historische Bestände via Arcanum.
- **NICHT:** die Kartengestaltung (→ kartengestaltung); die Geometrie selbst (→ geodaten-quellen liefert VG250/Kreise); fachliche Interpretation.
- **Deine Beispiele:** **Nutzhanf-Anbau 90er Rhein-Lahn-Kreis** (Anbaufläche ha/Kreis/Jahr), Bevölkerungszahlen als Kennwerte.
- **Bridge:** liefert Tabelle + AGS → geodaten-quellen die Geometrie → kartengestaltung das Aussehen. Musterfall für Komposition.
- **Start-Option:** wenn du das selten brauchst, erst als *Referenz* in geodaten-quellen; bei wachsendem Bedarf eigener Skill. Empfehlung: eigener Skill, weil Quellen/Werkzeuge (GENESIS-API, AGS-Joins) klar anders sind.

### 3. banat-recherche (neu)

- **Scope:** **Kultur**, Geschichte, Bevölkerung und **Genealogie** des Banats — *alle* Volksgruppen (Donauschwaben, Rumänen, Ungarn, Serben, Bulgaren, Roma, Juden …), nicht nur die Donauschwaben. Quellen finden, erschließen, einordnen.
- **Kernquellen:** Matricula-Online (Kirchenbücher), **Ortssippen-/Familienbücher** (AKdFF, Donauschwaben-OSB), DVHH.org, banaterra, FamilySearch, rumänische Staatsarchive (Arhivele Naționale, Kreisarchiv Timiș), historische **Volkszählungen** (ungarische Zensus 1869–1910 via Arcanum), Adressbücher, Auswanderer-/Ansiedlungslisten.
- **NICHT:** Karten/Layer (→ geodaten-quellen liefert historische Karten/Mapire); statistische Aggregatzahlen ohne Personenbezug (→ statistik-quellen); fachliche Bewertung.
- **Ethik-Leitplanke (mit Jan geklärt, in den Skill einbauen):** keine erfundenen „Fakten" (Primär- vs. Sekundärquelle trennen, Unsicherheit kennzeichnen); Nutzung nur zu **Forschungszwecken**, **DSGVO-konform** (lebende Personen aussparen/anonymisieren, Sperrfristen); **alle Volksgruppen gleichwertig** behandeln, sensibler Umgang mit Vertreibung/Verfolgung; Quellen-Nutzungsrechte (Matricula/Arcanum/Archive) respektieren.

### (Projekt) rumänien-reiseführer

- **Kein Daten-Skill**, sondern ein **Projekt/Ablauf**, der komponiert: geodaten-quellen (Karten, Bahn/GTFS), banat-recherche (Geschichte), statistik-quellen (Kontextzahlen), kartengestaltung + bildlook (Darstellung), plus Web-Recherche und Schreiben. Dein CFR-/Bahn-Strang hängt hier schon dran.
- Höchstens später ein schlanker **Format/Struktur-Skill** fürs Reiseführer-Layout (Aufbau, Ton, Kapitelraster) — das wäre ein *Schreib*-Skill, kein Daten-Skill.

---

## Abgrenzung zu deinen bestehenden Hof-Skills

- **kartengestaltung** — das *Aussehen* jeder Karte. Alle Daten-Skills liefern zu, gestalten nicht.
- **agrarantrag-bb-gis** — Antrag/NN/Feldblock-Prüfung. geodaten-quellen liefert dort höchstens Referenz-Geometrien.
- **feldbegehung** — Aufnahme im Feld mit QField. geodaten-quellen stellt die Layer *für* die Begehung bereit.
- **duengeberatung / braugerste-beratung** — fachliche Bewertung/Empfehlung. Daten-Skills liefern Zahlen/Layer, bewerten nicht.
- **bodenprobenverfahren-aufnehmen** — die Bodenproben-Pipeline (Parser/Ablage). Humus/Boden-*Quellen* sind geodaten-quellen; die *Verarbeitung eigener Laborbefunde* bleibt dort.
- **bildlook** — Bild/Illustration. Reiseführer-Projekt zieht es bei Bedarf.

---

## Komposition — wie sie zusammenspielen (Beispiele)

- **Nutzhanf-Karte:** statistik-quellen (ha/Kreis/Jahr) → geodaten-quellen (Kreis-Geometrie) → kartengestaltung (Choroplethen-Look).
- **Wildbienen-/Bären-Karte:** geodaten-quellen (GBIF-Punkte + Habitat) → kartengestaltung.
- **Reiseführer-Kapitel „Banat":** banat-recherche (Geschichte/Orte) + geodaten-quellen (Karte, Bahn) + statistik-quellen (Bevölkerung damals/heute) + bildlook (Illustration) → Schreiben.

Getrennte Skills = **keine** Zersplitterung: genau diese Zusammenarbeit ist der Gewinn.

---

## Trigger-Disziplin (damit nichts falsch anspringt)

- Jede Beschreibung nennt **Ergebnis-Typ + Kernquellen** und eine klare **NICHT-für**-Liste mit Verweis auf den zuständigen Nachbar-Skill.
- Reibungspunkte, auf die zu achten ist:
  - „Bevölkerung im Banat" → Aggregatzahl (statistik) vs. konkrete Familie (donauschwaben). Beschreibung muss das trennen.
  - „Humus" → Geodaten-*Quelle* (geodaten-quellen) vs. eigene Laborbefunde (bodenprobenverfahren) vs. Düngeempfehlung (duengeberatung).
  - „historische Karte" → geodaten-quellen; „historisches Kirchenbuch" → donauschwaben.
- 1024-Zeichen-Limit der `description` beachten (Cowork-Upload) — knapp und keyword-dicht halten.

---

## Umsetzungs-Reihenfolge (Vorschlag)

1. **geodaten-quellen erweitern** (INSPIRE-Discovery, Arten/Biodiversität, BB-Fachdaten). Größter Sofortnutzen, kleinstes Risiko, deckt mehrere deiner Beispiele auf einmal.
2. **statistik-quellen** neu — schaltet Nutzhanf-90er & Kennzahlen frei; baut die Join-Brücke.
3. **banat-recherche** neu — eigener, sensibler Scope; braucht Ethik-Leitplanken und sorgfältige Quellenliste.
4. **Reiseführer** als Projekt aufsetzen, sobald 1–3 stehen (nutzt sie + CFR-Strang).

---

## Rahmenbedingungen fürs Bauen (aus Erfahrung)

- **web_fetch-URL-Längenlimit** → Overpass-GET scheitert; POST-Weg nur per CLI. Für Discovery-Referenzen relevant.
- Bauweise wie gehabt: recherchieren → Referenzen/Skripte schreiben → mit Subagenten qualitativ testen → als ZIP hochladen; Git (carnot) = Source of Truth.

---

## Offene Entscheidungen (für die Abstimmung)

1. **Ein Plugin oder mehrere?** Empfehlung: alles unter **einem** Plugin `hof-skills` als getrennte Skills (`skills/<name>/`) — KISS, ein Marketplace. Alternativ pro Domäne ein Plugin.
2. **statistik** eigener Skill oder erst Referenz in geodaten-quellen? Empfehlung: eigener Skill.
3. **Naming** ok? `statistik-quellen`, `banat-recherche` — oder anders (z. B. `regionaldaten`, `banat-genealogie`)?
4. **Genealogie-Ethik** — welche Leitplanken sind dir wichtig (DSGVO/lebende Personen, Quellenkritik, Umgang mit Vertreibungsgeschichte)?
5. **Reihenfolge** wie oben, oder anders priorisieren?
