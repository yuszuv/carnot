# Datenmodell Nutzungsnachweis Brandenburg (Agrarantrag BB)

Referenz für die Interpretation der NN-Exporte. Inhalt:

1. Geometrie-Ebenen und ihre Beziehung
2. Attributfelder Parzellen (`*_parzellen.dbf`)
3. Attributfelder Teilflächen (`*_teilflaechen.dbf`)
4. Flächenübersicht (`*_flaechenuebersicht.xlsx`)
5. Struktur der `.nn.xml`
6. Codes: Teilflächen-ART, Öko-Regelungen (ÖR), Landschaftselemente, Bindungen
7. Häufige Nutzungscodes

---

## 1. Geometrie-Ebenen

- **Gesamtparzelle (Schlag)** = die vom Betrieb beantragte Bewirtschaftungseinheit. Trägt
  eine Hauptnutzung (`NUTZ_CODE`). Liegt innerhalb eines **Feldblocks (FLIK)**.
- **Teilfläche** = Untergliederung der Parzelle. Über `ART` typisiert:
  - `HNF` – Hauptnutzungsfläche (die beihilfefähige Nutzfläche der Parzelle)
  - `NBF` – nicht beihilfefähige Fläche (Wege, Gebäude, Gewässer … wird abgezogen)
  - `LE` – Landschaftselement (über `FLEK`, beihilfefähig wenn an HNF angrenzend/zugehörig)
  - `NN` – Nebennutzung (zusätzliche Nutzung auf Teilfläche der Parzelle)
- **Hinweispunkte** = Punkte aus der Vorabprüfung (Konflikte/Hinweise); oft leer.

Beziehung: Summe der beihilfefähigen Teilflächen (HNF + zugehörige LE) − NBF ≈ Nettofläche
der Parzelle. Die amtliche beihilfefähige Fläche entsteht durch **Verschneidung mit dem
Feldblock**; Überschreitungen werden gekappt.

---

## 2. Attributfelder Parzellen

| Feld | Bedeutung |
|---|---|
| `NUMMER` | Parzellennummer (intern, betriebseindeutig) |
| `NAME` | Parzellenname/-bezeichnung (z. B. „12/1") |
| `FLAECHE` | Bruttofläche der Parzelle (ha) |
| `AKTFLAECHE` | für Direktzahlungen aktivierte Fläche (ha) |
| `NUTZ_CODE` | Nutzungscode der Hauptnutzung (siehe §7) |
| `NUTZ_BEZ` | Klartext zum Nutzungscode |
| `OEVF_TYPEN` | ÖVF-/nichtproduktive Typen (sofern gesetzt) |
| `HA_OEVF` | Fläche in der nichtproduktiven/ÖVF-Wertung (ha) |
| `BINDUNGEN` | gesetzte Verpflichtungen, Format `Code(Datum);…` (siehe §6) |

## 3. Attributfelder Teilflächen

| Feld | Bedeutung |
|---|---|
| `NUMMER` | Teilflächennummer, Format `Parzelle.lfdNr` (z. B. `1234.01`) |
| `ART` | HNF / NBF / LE / NN (siehe oben) |
| `CONSTANT` | Präfix des Identifikators (`DEBBLI`=Feldblock, `DEBBLE`=LE) |
| `FLIK_FLEK` | Feldblock- bzw. LE-Identifikator (numerischer Teil) |
| `FLAECHE` | Fläche der Teilfläche (ha) |
| `CODE` / `CODE_BEZ` | Nutzungscode + Klartext |
| `AKTIVIEREN` | `1` = für Direktzahlungen aktiviert, `0` = nicht |
| `OEVF_TYP` | ÖVF-/nichtproduktiver Typ der Teilfläche |
| `HA_OEVF` | gewertete ÖVF-/nichtproduktive Fläche (ha) |
| `GL_NUTZUNG` | Dauergrünland-Nutzungsangabe (sofern relevant) |
| `SORTE` | Sorte (bei sortenrelevanten Kulturen) |
| `BINDUNGEN` | Verpflichtungen, Format `Code(Datum);…` |
| `FFH` / `SPA` | Lage in FFH- bzw. Vogelschutzgebiet (Schutzgebietskulisse) |
| `OER` | Öko-Regelung der HNF (ÖR-Code, siehe §6) |

> **Encoding-Hinweis:** Die DBF-Textfelder sind **ISO-8859-1/Windows-1252** kodiert. Beim
> Einlesen (QGIS-Layer-Encoding bzw. `encoding="ISO-8859-1"` in Python) entsprechend setzen,
> sonst sind Umlaute in `CODE_BEZ`/`NUTZ_BEZ` zerstört.

## 4. Flächenübersicht (XLSX)

Drei Tabellenblätter:

- **Gesamtparzellen** – u. a. `Flik`, `Parzellennummer`, `Parzellenname`, `Nettofläche (ha)`,
  `LE-Fläche (ha)`, `Nebennutzung (ha)`, `Bruttofläche (ha)`, `Nutzungscode`,
  `Aktivierung DZ`, `ÖR Code [HNF]`, `Anpflanzjahr`, `Sorte`, `Bindungen`, `CC-Wasser`,
  `CC-Wind` (Erosionsgefährdungsklassen für GLÖZ 5).
- **Landschaftselemente** – `Flek`, `Parzellennummer`, `Teilflächennummer`, `Fläche (ha)`,
  `LE-Typ`, `Aktivierung DZ`, `ÖR-Code`.
- **Nebennutzungen** – analog mit `Nutzungscode`, `Ansaat-/Anpflanzjahr`, `Sorte`, `Bindungen`.

Die XLSX ist gut für tabellarische Quersummen (Brutto = Netto + LE + NN) und zum Abgleich
gegen die Geometrie-Flächen.

## 5. Struktur der `.nn.xml`

GML-basiertes Einreichformat, Schema `NN<jahr>.xsd`. Wichtige Elemente:

- `<fa:xsd_land>` = `BB`, `<fa:antragsjahr>`, `<fa:bnrzd>` (Betriebsnummer).
- `<fa:gesamtparzelle>` mit `<fa:geometrie>` (GML-`Surface`, `srsName='EPSG:25833'`),
  `<fa:parzellenname>`, `<fa:gp_nummer>`, `<fa:flik>`.
- darunter `<fa:teilflaechen>` mit `<fa:hauptnutzungsflaeche>` (`nutzung`, `oeko` = ÖR,
  `egs`, `groesse`, `groessegloez` = GLÖZ-relevante Größe), `<fa:landschaftselement>`
  (`le_art`, `flek`), `<fa:nicht_beihilfefaehige_flaechen>` (`nbf`, `flob`).
- `<fa:bindungen>` mit `<fa:bindung>` (`kennzeichen` = Code, `verpflichtungsbeginn` = Datum).

Geometrien stehen als **HTML-escapte GML-Strings** im Text (`&lt;gml:Surface…`). Zum Parsen
erst HTML-Entities decodieren, dann die `posList` (Paare `x y` in EPSG:25833) lesen.

## 6. Codes

### Teilflächen-ART
`HNF` Hauptnutzungsfläche · `NBF` nicht beihilfefähige Fläche · `LE` Landschaftselement ·
`NN` Nebennutzung.

### Öko-Regelungen (ÖR) – Feld `OER` / „ÖR-Code"
Bundeseinheitlich (GAP-Förderperiode 2023–2027), jährlich gegen Merkblatt prüfen; die
Bedingungen der einzelnen ÖR (Mindestgrößen, Anteile, Prämien) haben sich seit 2023 mehrfach
geändert:

| ÖR | Kurz |
|---|---|
| 1 | Bereitstellung von Flächen zur Verbesserung der Biodiversität (a Brache, b Blühstreifen Acker, c Blühstreifen Dauerkultur, d Altgrasstreifen Grünland) |
| 2 | Anbau vielfältiger Kulturen (≥ 5 Hauptfruchtarten, Leguminosenanteil) |
| 3 | Beibehaltung agroforstlicher Bewirtschaftung (Agroforst) |
| 4 | Extensivierung des gesamtbetrieblichen Dauergrünlands |
| 5 | Ergebnisorientierte extensive Bewirtschaftung von Dauergrünland (Kennarten-Nachweis) |
| 6 | Bewirtschaftung von Acker-/Dauerkulturflächen ohne chemisch-synthetische PSM |
| 7 | Beibehaltung/Bewirtschaftung von Landschaftselementen |

### Landschaftselement-Typen (Beispiele aus BB-Daten)
Baumreihen (> 50 m) · Feldgehölze (50 m² – 2.000 m²) · Feuchtgebiete (< 2.000 m²) ·
Hecken oder Knicks (> 10 m). Beihilfefähig nur als Teil/angrenzend an die Parzelle, über
`FLEK` referenziert.

### Bindungen
Format `Code(Datum);Code(Datum)`, z. B. `<Code A>(01.01.2025);<Code B>(01.01.2024)`. Der Code
bezeichnet eine Verpflichtung (z. B. AUKM/KULAP-Maßnahme oder Programmbindung), das Datum
den **Verpflichtungsbeginn**. Mehrere Bindungen je Fläche möglich. Bei Prüfungen auf
Konflikt mit dem Nutzungscode achten (z. B. Grünland-Maßnahme auf Ackercode).

> Konkrete Bindungs-/AUKM-Codes (KULAP-Maßnahmen) und ihre Auflagen variieren je Programm
> und Jahr – gegen die aktuelle KULAP-/AUKM-Richtlinie bzw. das Merkblatt abgleichen.

## 7. Häufige Nutzungscodes (Auszug, BB)

| Code | Bezeichnung |
|---|---|
| 115 | Winterweizen |
| 131 | Wintergerste |
| 132 | Sommergerste |
| 156 | Winterroggen |
| 311 | Winterraps |
| 411 | Silomais |
| 422 | Luzerne |
| 425 | Klee-Luzerne-Gemisch |
| 451 | Wiesen (Dauergrünland) |
| 452 | Mähweiden / Weiden (Dauergrünland) |
| 567 | Sonnenblumen |
| 850 | Sonstige Dauerkulturen |
| 590 | Ackerland aus der Erzeugung genommen / Brache |
| 062 | Dauergrünland aus der Erzeugung genommen |

> Dies ist ein Arbeits-Auszug. Die **vollständige, jahresaktuelle Nutzungscodeliste** liegt
> im Agrarantrag BB bzw. im Merkblatt des MLEUV/der zuständigen Stelle – dort verbindlich
> nachschlagen, da Codes ergänzt/geändert werden.
