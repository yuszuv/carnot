# Profilvorlage

Aufbau von `betriebsprofil.md`. Die Überschriften der Abschnitte sind fest und werden wörtlich
übernommen: Lesende Skills suchen ihre Angaben über diese Überschriften. Ein Feld steht hier nur,
weil ein Skill es für die Arbeit an einem Betrieb braucht; die Spalte „Leser“ nennt ihn, „Wozu“ sagt, wofür.

## Regeln für das Profil

- **Kern** (Abschnitte 1–8) gibt es in jedem Profil. **Bausteine** nur, wenn ihre Bedingung
  „Gilt, wenn …“ zutrifft; Runde 1 klärt das. Alle Abschnitte stehen in der Reihenfolge dieser
  Vorlage.
- Unter jeder Abschnittsüberschrift stehen zwei Zeilen, bei Bausteinen drei:

  ```
  Stand: JJJJ-MM-TT
  Quelle: <woher die Angaben stammen, z. B. „Flächenübersicht 2025“, „Angabe Anbauleiter“>
  Gilt, wenn: <Bedingung, nur bei Bausteinen>
  ```

- **Jeder Abschnitt ist in einem von drei Zuständen.** Die Zeilen `Stand` und `Quelle` zeigen,
  in welchem:

  | Zustand | Stand | Quelle | Felder |
  |---|---|---|---|
  | noch nicht erfragt | `–` | `noch nicht erfragt` | keine Feldzeilen |
  | vorbefüllt | Datum der Vorbefüllung | `<Unterlage oder Angabe> — vorbefüllt, nicht bestätigt` | was schon bekannt ist, Rest `[offen]` |
  | bestätigt | Datum der Bestätigung | Unterlagen und Gesprächspartner | alle Felder, Unbekanntes `[offen]` |

  Vorbefüllt ist ein Abschnitt, sobald etwas darin steht, das nicht im Gespräch zu diesem
  Abschnitt bestätigt wurde: aus Unterlagen, aus Nebenbemerkungen beim Sichten, aus Runde 1.
  Bestätigt ist ein Abschnitt, wenn seine Werte im Gespräch gezeigt und bestätigt (gezeigt und
  ohne Einwand zählt) oder geändert wurden; erst dann bekommt er einen neuen `Stand`. Ändert sich
  bei einer Aktualisierung ein Wert, auch ein abhängiger, gilt der Abschnitt als geändert. Eine bloße Sammelfrage („hat sich etwas
  geändert?“) setzt keinen neuen `Stand`. Wer einen Abschnitt nicht anfasst, lässt seinen
  `Stand`. Lautet die Antwort auf „stimmt das Vorbefüllte?“ „weiß ich nicht“, bleibt er
  vorbefüllt.
- Je Feld eine Zeile `- <Feld>: <Wert>`, der Feldname kurz nach dieser Vorlage. Verbindlich für
  lesende Skills sind die Überschriften, nicht der genaue Feldname. Ein Feld mit mehreren Teilen
  (Flächen, Lage) darf je Teil eine Zeile bekommen: `- Ackerfläche: 460 ha`. Die Teile hinter
  dem Doppelpunkt eines Feldnamens sagen, was dazugehört; sie werden zusammen erfragt.
- Mehrere gleichartige Einträge (Erträge je Kultur, Tierarten) dürfen eine kleine Tabelle sein.
  Hat ein einzelner Wert eine andere Quelle als der Abschnitt, steht sie hinter dem Wert:
  `— Quelle: …`. Selbst gerechnete Werte bekommen `— abgeleitet aus …`. Ist in einem
  vorbefüllten Abschnitt ein einzelner Wert schon im Gespräch bestätigt, steht dahinter
  `— bestätigt <wer>, <Datum>`; lesende Skills nehmen ihn als bestätigt.
- Jede Angabe steht einmal, dort, wo diese Vorlage sie führt. Ein anderer Abschnitt verweist
  darauf: `siehe 3 Anbausystem`. Ändert sich eine Angabe, werden Angaben, die davon abhängen
  (LF, Viehbesatz, „nie untersucht“), mitgeprüft.
- **Marker:**
  - `[offen]`: nicht bekannt, noch zu klären.
  - `(?)`: unsicher, geschätzt oder widersprüchlich. Dahinter steht, warum. Bei einem
    Widerspruch stehen beide Angaben mit Quelle da, keine wird stillschweigend gewählt:
    `- Ackerfläche: 480 ha (?) — Angabe Anbauleiter; Flächenübersicht 2025: 450 ha`
  - Trifft ein Feld nicht zu, steht der Wert da („keine“, „entfällt“), nicht `[offen]`.
- Einheiten immer mitschreiben: ha, mm, dt/ha mit Feuchtebasis (Getreide bei 86 % TS),
  Feldfutter und Grünland dt TM/ha, Hanfstroh t/ha, Protein in % der TS, kg N/ha,
  Wirtschaftsdünger kg/t Frischmasse mit TS-Gehalt, t oder m³ je Jahr, Diesel l/ha. GV nur mit
  dem Schlüssel, nach dem sie gerechnet sind.
- Pfade sind relativ zum Betriebsordner (`Antrag/2026/antrag_2026.zip`), nie absolut.
- Personen mit Name und Funktion, keine privaten Kontaktdaten (Telefon, private Mail,
  Anschrift von Personen).
- Daten je Schlag gehören nicht ins Profil; sie bleiben in ihren Quellen (Antrags-ZIP,
  Ackerschlagkartei, Datenbank). Das Profil nennt nur, wo sie liegen.

## Kopf des Profils

```
# Betriebsprofil <Name des Betriebs>

Angelegt: JJJJ-MM-TT · Zuletzt bearbeitet: JJJJ-MM-TT
Runden: <Datum> <Runde> (<Abschnitte>); …
Bausteine: <zutreffende> · gilt nicht: <…> · noch offen: <…>
Privat: Dieses Profil gehört in den Betriebsordner und nie in ein öffentliches Repo.
```

„Runden“ ist das Gedächtnis zwischen den Sitzungen: Die nächste Sitzung sieht dort, was schon
gefragt wurde. Eine spätere Sitzung an einem fertigen Profil heißt „Aktualisierung“:
`2027-03-15 Aktualisierung (1 Betrieb und Ziele, 3 Anbausystem)`.

„Bausteine“ sagt, ob ein Baustein gilt, nicht, ob er schon erfragt ist: „gilt nicht“ heißt
geklärt und trifft nicht zu, „noch offen“ heißt, ob er gilt, ist noch nicht geklärt. Ein
geltender Baustein bekommt seinen Abschnitt sofort, zunächst im Zustand „noch nicht erfragt“.
Belegt schon eine Unterlage in Runde 0 seine Bedingung (Tierbestand, Moorflächen, ein
Abnehmervertrag), gilt er und wird vorbefüllt, mit der Quelle hinter `Gilt, wenn:`; Runde 1
bestätigt das. Alle anderen Bausteine sind nach Runde 0 „noch offen“.

## Kern

### `## 1 Betrieb und Ziele`

| Feld | Leser | Wozu |
|---|---|---|
| Name und Rechtsform | alle | Kopf von Ausarbeitungen |
| Lage: Ort, Gemeinde, Landkreis, Bundesland | duengeberatung, braugerste-beratung, agrarantrag-bb-gis, geodaten-quellen, statistik-quellen | Landesrecht und Förderkulisse; Landesportale für Geodaten; Gebietsschlüssel für Regionalstatistik |
| Betriebsnummer | agrarantrag-bb-gis | Abgleich mit dem Antragsexport |
| Wirtschaftsweise: konventionell, in Umstellung (seit), ökologisch (seit); Verband, Kontrollstelle; ganzer Betrieb oder Teil; Standards und Programme (z. B. QS, Nachhaltigkeitszertifizierung für Raps) | duengeberatung, braugerste-beratung, nutzhanf, regenerativer-ackerbau | zulässige Dünge- und Pflanzenschutzmittel, Verbandsregeln, Vergleichswerte |
| Betriebszweige | alle betriebsnahen | bestimmt die Bausteine |
| Flächen: LF gesamt, Acker, Dauergrünland, Dauerkulturen, Landschaftselemente (ha) | duengeberatung, agrarantrag-bb-gis, statistik-quellen | Bezugsgrößen, Abgleich mit dem Antrag, Vergleich mit der Region |
| Ziele, etwa zu Ertrag und Wirtschaftlichkeit, Boden und Humus, Wasser, Klimaschutz und Anpassung, Biodiversität, Arbeitswirtschaft, Fruchtfolge | duengeberatung, braugerste-beratung, regenerativer-ackerbau, nutzhanf | Abwägungen in Empfehlungen an den Zielen des Betriebs ausrichten |
| Zeithorizont und Hofnachfolge: was soll der Betrieb in 20 Jahren sein? | duengeberatung, regenerativer-ackerbau | lohnt sich eine langfristige Maßnahme (Humusaufbau, Kalkung, Agroforst)? |
| Konkrete Vorhaben und Wünsche an die Beratung (z. B. Bodentexturkarte, neue Kultur) | duengeberatung, geodaten-quellen, nutzhanf | Arbeitsaufträge erkennen |

### `## 2 Standort und Böden`

| Feld | Leser | Wozu |
|---|---|---|
| Jahresniederschlag (mm), Verteilung, Trockenphasen; Wasserhaltefähigkeit (nFK) oder Grundwasseranschluss | duengeberatung, braugerste-beratung, nutzhanf, regenerativer-ackerbau | Wasser als begrenzender Faktor: Ertragserwartung, N-Mineralisierung, Sortenwahl |
| Klimabesonderheiten: Spätfrost, Hitze, Wind- und Wassererosion; genutzte Wetterstation | braugerste-beratung, nutzhanf, regenerativer-ackerbau, geodaten-quellen | Anbaurisiken; Klimadaten der passenden Station |
| Bodenarten mit System (Bodenschätzung oder Bodenartengruppe des Labors), vorherrschend und Spanne; Kürzel genau abschreiben (Bodenschätzung: SL stark lehmiger Sand, sL sandiger Lehm) | duengeberatung, bodenprobenverfahren-aufnehmen, regenerativer-ackerbau | Gehaltsklassen und Kalkbedarf hängen an der Bodenartengruppe; aus der Bodenschätzung ist die Zuordnung eine Näherung |
| Ackerzahlen und Grünlandzahlen: Spanne, Ø | duengeberatung, braugerste-beratung, statistik-quellen | Ertragspotenzial, Vergleich mit der Region |
| Heterogenität: Kuppen, Senken, Wechsel im Schlag | duengeberatung, bodenprobenverfahren-aufnehmen, feldbegehung | Teilflächen, Probenahme, Begehung |
| Humusgehalte: Spanne | duengeberatung, regenerativer-ackerbau | Abschläge in der Düngebedarfsermittlung bei hohem Humusgehalt, Humusziele |
| Besondere Standorte: Moor- und Anmoorböden, Auen, Hanglagen, Staunässe, Grundwassernähe | duengeberatung, regenerativer-ackerbau, geodaten-quellen | Sonderregeln und Bodenkarten; Moor im Detail im Baustein Grünland und Moor |

### `## 3 Anbausystem`

| Feld | Leser | Wozu |
|---|---|---|
| Fruchtfolge: Glieder, Anteil Feldfutter und Leguminosen | duengeberatung, braugerste-beratung, nutzhanf, regenerativer-ackerbau | Vorfruchtwirkung, N-Nachlieferung, Stellung einer neuen Kultur |
| Kulturen des letzten Antragsjahrs mit Fläche (ha), dazu die schon bestellten Winterungen fürs nächste Jahr | duengeberatung, agrarantrag-bb-gis, statistik-quellen | Düngebedarf je Kultur; Abgleich mit dem Antrag |
| Stroh: Abfuhr oder Verbleib, je Kultur | regenerativer-ackerbau, duengeberatung | Humusbilanz, N-Festlegung, Einstreu |
| Feldfutter: Art, Standjahre, Schnitte, Etablierung (Blanksaat oder Untersaat); Nutzung (eigene Tiere, Verkauf, Mulch, Biogas) | duengeberatung, regenerativer-ackerbau | N-Bindung, N-Rücklieferung, Vorfruchtwert, Umbruchtermin |
| Zwischenfrüchte und Untersaaten: Umfang (ha), Arten, Saat- und Umbruchzeit | duengeberatung, regenerativer-ackerbau | N-Konservierung, Humus, Förderauflagen |
| Stilllegung, Brache und Blühflächen (ha), auch über Öko-Regelungen | duengeberatung, agrarantrag-bb-gis | Fläche ohne Düngebedarf; Abgleich mit dem Antrag |
| Bodenbearbeitung: Pflug, Mulchsaat, Direktsaat, Strip-Till; Tiefe | regenerativer-ackerbau, duengeberatung, nutzhanf | Mineralisierung, Humus, Beikraut, Saatbett |
| Düngestrategie: mineralisch, organisch oder beides; eingesetzte Dünger (Wirtschaftsdünger, Kompost, Gärrest mit Herkunft, Klärschlamm, Zukaufdünger); Kalkung | duengeberatung, braugerste-beratung | welche Maßnahmen überhaupt infrage kommen |
| Zukauf von Düngern: bisher, Budget | duengeberatung | Empfehlungen im Rahmen des Möglichen |
| Übliche Düngung je Kultur: Dünger, Menge (kg N, P₂O₅, K₂O je ha), Termine; betriebsübliche Gaben, keine Schlagdaten | duengeberatung, braugerste-beratung | Düngung der Vorjahre anrechnen, Qualität erklären (Protein), Dünger-N für THG-Werte |
| Pflanzenschutz: Mittel (chemisch-synthetisch, nur im Ökolandbau zulässige, keine); Verfahren (Schadschwellen, Prognose, mechanisch); Saatgutbehandlung; bekannte Herbizidresistenzen | duengeberatung, braugerste-beratung, nutzhanf | Bestandesführung, zulässige Mittel, Abstandsauflagen |
| Bewässerung: ja oder nein, Fläche (ha) | duengeberatung, braugerste-beratung, nutzhanf | Ertragserwartung, N-Ausnutzung |
| Ertragsniveaus je Kultur: Ø der letzten fünf Jahre, Jahre nennen (dt/ha mit Feuchtebasis; Feldfutter dt TM/ha; Hanf: Stroh t/ha, geröstet oder nicht, Samen dt/ha); Ertrag in Trockenjahren | duengeberatung, braugerste-beratung, nutzhanf | Ertragsniveau der Düngebedarfsermittlung, Nährstoffentzug |
| Problem-Beikräuter, -Ungräser und Krankheiten | duengeberatung, braugerste-beratung, regenerativer-ackerbau, feldbegehung | Fruchtfolge und Bearbeitung; Erfassung bei der Begehung |
| Schläge: Zahl, Größe Ø (ha) | duengeberatung, feldbegehung, bodenprobenverfahren-aufnehmen | Aufwand für Probenahme und Begehung, Teilflächen |

### `## 4 Struktur`

| Feld | Leser | Wozu |
|---|---|---|
| Eigentum und Pacht (Anteile; Laufzeiten, wo sie eine Maßnahme betreffen) | duengeberatung, regenerativer-ackerbau | lohnt sich eine langfristige Maßnahme auf Pachtfläche? |
| Arbeitskräfte: fest, Saison | duengeberatung, regenerativer-ackerbau, nutzhanf | arbeitswirtschaftliche Machbarkeit |
| Technik: Bodenbearbeitung, Saat, Pflege, Düngerausbringung (Streuer, Arbeitsbreite; Mist- und Kalkstreuer eigen oder vom Lohnunternehmer), Ernte; Lager und Trocknung | duengeberatung, braugerste-beratung, nutzhanf | Ausbringtechnik bestimmt die Düngerform; Hanf braucht Erntetechnik; Braugerste braucht Lagerung |
| Lohnunternehmer: welche Arbeiten | duengeberatung, nutzhanf | was ohne eigene Technik geht |
| Kooperationen: Maschinenring, Betriebsgemeinschaft, Futter-Mist-Kooperation | duengeberatung, regenerativer-ackerbau | zusätzliche Nährstoffquellen und Technik |

### `## 5 Analytik`

| Feld | Leser | Wozu |
|---|---|---|
| Labor(e) für Boden, Pflanze, Wirtschaftsdünger | duengeberatung, bodenprobenverfahren-aufnehmen | Befunde richtig lesen und zuordnen |
| Untersuchungsumfang und Turnus: Grundnährstoffe, pH (in CaCl₂ oder H₂O), Humus (Methode), Nmin, Spurennährstoffe | duengeberatung, bodenprobenverfahren-aufnehmen, braugerste-beratung | was vorliegt und was fehlt; Nmin für die Schlagwahl |
| Extraktionsmethoden (z. B. CAL, DL, CaCl₂, Mehlich-3) | duengeberatung, bodenprobenverfahren-aufnehmen | Werte sind nur mit Methode vergleichbar, Gehaltsklassen hängen davon ab |
| Bezugsform und Einheit: Element (P, K, Mg) oder Oxid (P₂O₅, K₂O, MgO); mg/100 g oder mg/kg | duengeberatung, bodenprobenverfahren-aufnehmen | Verwechslungen vermeiden: Faktor 2,29 (P), 1,20 (K), 1,66 (Mg), 10 (Einheit) |
| Gehaltsklassen: amtliche (VDLUFA, A–E) oder Stufen des Labors | duengeberatung, bodenprobenverfahren-aufnehmen | Einstufungen vergleichbar machen |
| Versorgungslage grob: pH-Spanne; Anteil der Schläge in Gehaltsklasse A oder B bei P, K, Mg | duengeberatung, regenerativer-ackerbau | Ausgangspunkt jeder Düngefrage, ohne Schlagdaten |
| Weitere Bodendiagnosen: KAK und Basensättigung, Spatendiagnose | regenerativer-ackerbau, duengeberatung | einordnen, was der Betrieb schon misst |
| Bodenartengruppen-Systematik des Labors | duengeberatung, bodenprobenverfahren-aufnehmen | Einstufung in Gehaltsklassen |
| Pflanzen- und Pflanzensaftanalysen (Anbieter, Umfang) | duengeberatung | ergänzende Diagnose |
| Probenahme: Raster oder Schlag, Tiefe, Nummernkreis der Probenpunkte | bodenprobenverfahren-aufnehmen, feldbegehung, duengeberatung | Befunde Punkten zuordnen, Folgebeprobung |
| Bisherige Verfahren der Bodenprobe (Zahl, Jahre, Anbieter) | bodenprobenverfahren-aufnehmen | Bestand kennen, bevor ein neues Verfahren aufgenommen wird |

### `## 6 Förderung und Bindungen`

| Feld | Leser | Wozu |
|---|---|---|
| Öko-Regelungen (ÖR), beantragt: Nummer und Fläche (ha) | agrarantrag-bb-gis, duengeberatung | Auflagen, z. B. Verzicht auf Dünger oder Pflanzenschutz |
| Agrarumwelt- und Klimamaßnahmen (AUKM), Öko-Förderung, Landesprogramme | agrarantrag-bb-gis, duengeberatung | Auflagen und Fristen |
| Rote und gelbe Gebiete (nitratbelastet, eutrophiert): Stand der Landesverordnung, Flächenanteil | duengeberatung, agrarantrag-bb-gis | verschärfte Regeln der Düngeverordnung |
| Schutzgebiete: FFH, Vogelschutz, NSG, LSG, Wasserschutz (ungefährer Umfang) | agrarantrag-bb-gis, duengeberatung, geodaten-quellen, feldbotanik | Auflagen; Gebietskulisse als Layer |
| Konditionalität: Besonderheiten nach GLÖZ, etwa Dauergrünland (GLÖZ 1), Moor- und Feuchtgebietskulisse (GLÖZ 2), Erosionskulisse (GLÖZ 5), umweltsensibles Dauergrünland in FFH-Gebieten (GLÖZ 9) | agrarantrag-bb-gis, duengeberatung | Umbruch-, Pflug- und Bearbeitungsauflagen |
| Gewässer: Randstreifen, Hangneigung an Gewässern | duengeberatung, agrarantrag-bb-gis | Abstandsregeln beim Düngen und im Pflanzenschutz |
| Landschaftselemente (Art, Zahl) | agrarantrag-bb-gis, feldbotanik | Antrag und Naturschutz |
| Agroforst: vorhanden, geplant | agrarantrag-bb-gis, regenerativer-ackerbau | Förderung und Flächennutzung |

### `## 7 Ablagen und Daten`

| Feld | Leser | Wozu |
|---|---|---|
| Antrags-ZIP je Antragsjahr (Pfad, Jahr) | agrarantrag-bb-gis, geodaten-quellen | Schläge und Nutzungen ohne Abtippen |
| Bodenproben: Ablage der Befunde, Verarbeitung, Exporte | bodenprobenverfahren-aufnehmen, duengeberatung | Befunde finden |
| Probenpunkte als Geodaten | bodenprobenverfahren-aufnehmen, feldbegehung | Punkte im Feld wiederfinden |
| GIS und Datenbank: System, Schemata bzw. Ebenen, Inhalte, Koordinatensystem | geodaten-quellen, bodenprobenverfahren-aufnehmen, feldbegehung, agrarantrag-bb-gis | neue Layer passend einbinden |
| QGIS- und QField-Projekte | feldbegehung, geodaten-quellen | Erfassung im Feld |
| Schlagnummern-Schema: Teilstücke, interne Nummer ↔ Name ↔ Feldblock | bodenprobenverfahren-aufnehmen, duengeberatung, agrarantrag-bb-gis, feldbegehung | Angaben aus verschiedenen Quellen demselben Schlag zuordnen |
| Ackerschlagkartei, Düngebedarfsermittlung und Düngedokumentation: Werkzeug, wer sie führt, wo sie liegen | duengeberatung | Erträge, Vorfrucht und Düngung der Vorjahre je Schlag |
| Cloud-Ablage und ihre Eigenheiten (Sync, Freigaben) | bodenprobenverfahren-aufnehmen, feldbegehung | Dateien zuverlässig austauschen |

### `## 8 Rollen`

| Feld | Leser | Wozu |
|---|---|---|
| Personen: Name und Funktion | alle | wen eine Ausarbeitung anspricht |
| Wer entscheidet was | duengeberatung, braugerste-beratung | Empfehlungen an die richtige Person richten |
| Gegenüber in der Beratung | duengeberatung, braugerste-beratung | Anrede, Detailtiefe |
| Wer stellt den Antrag (auch externe Hilfe) | agrarantrag-bb-gis | an wen Antragsfragen gehen |
| Erwartung an Antworten: Form, Länge, Kosten, Handlungsschritte | duengeberatung, braugerste-beratung, nutzhanf, regenerativer-ackerbau | Ausarbeitungen passend zuschneiden |
| Berater des Betriebs (Name, Funktion) | alle | Absender |

## Bausteine

### `## Baustein: Tierhaltung und Wirtschaftsdünger`

Gilt, wenn: Tiere auf dem Betrieb gehalten werden, fremde Tiere auf seinen Flächen weiden
(Pensionsvieh, Schäfer) oder Wirtschaftsdünger von außen kommt (Kooperation, Gärrest).

| Feld | Leser | Wozu |
|---|---|---|
| Tierbestand je Kategorie (z. B. Mutterkühe, Kälber, Jungrinder nach Alter): Durchschnittsbestand; GV nur abgeleitet, mit Schlüssel | duengeberatung, regenerativer-ackerbau | N-Anfall je Tierkategorie, Viehbesatz |
| Haltung: Stall, Einstreu; Weidetage und Weideanteil | duengeberatung | Anteil des N, der auf der Weide anfällt |
| Wirtschaftsdünger: Art (Festmist, Gülle, Jauche, Gärrest), Anfall (t oder m³ je Jahr) | duengeberatung | Nährstoffmenge, die verteilt werden kann |
| Lagerung je Art: Stall oder Tiefstreu (Monate), Platte oder Behälter (Größe, Monate), Feldrandmiete (Dauer) | duengeberatung | Lagerkapazität und Ausbringzeiten nach Düngerecht; eine Feldrandmiete ist Zwischenlagerung und zählt in der Regel nicht als Lagerkapazität |
| Analysen: Nährstoffgehalte je t Frischmasse mit TS-Gehalt, Datum; sonst Richtwerte | duengeberatung | Gehalte statt Annahmen |
| Kompostierung, Aufbereitung | duengeberatung, regenerativer-ackerbau | Wirkung auf Humus und N-Verfügbarkeit |
| Aufnahme und Abgabe von Wirtschaftsdünger: Menge, Partner | duengeberatung | Obergrenzen für N aus organischen Düngern (Düngerecht) und im Ökolandbau aus Wirtschaftsdünger (EU-Öko-Recht); Meldepflichten |

### `## Baustein: Grünland und Moor`

Gilt, wenn: der Betrieb Dauergrünland oder Moor- und Anmoorböden bewirtschaftet.

| Feld | Leser | Wozu |
|---|---|---|
| Grünland nach Nutzung: Wiese, Weide, Mähweide (ha); Schnitte; Nutzungstermine; Weidesystem und Besatzstärke | duengeberatung, feldbotanik | Entzug, Düngebedarf, Artenzusammensetzung |
| Ertragsniveau Grünland: dt TM/ha, Rohprotein, Leguminosenanteil der Narbe | duengeberatung | Düngebedarf Grünland |
| Feuchtgrünland, späte Nutzung, Auflagen; Schutzstatus (GLÖZ 9, gesetzlich geschützte Biotope) | duengeberatung, feldbotanik, agrarantrag-bb-gis | Bindungen und Naturschutz |
| Bestand: Kennarten, Bestandszusammensetzung, vorhandene Kennartenerfassung | feldbotanik, agrarantrag-bb-gis, duengeberatung | ÖR für Kennarten, Futterwert |
| Moor: Umfang (ha), Moortyp, Torfmächtigkeit, wenn bekannt | duengeberatung, regenerativer-ackerbau, geodaten-quellen | N-Nachlieferung aus Torfzehrung, Moorkulisse |
| Wasserstand: wer steuert (Stau, Wasser- und Bodenverband), typische Flurabstände im Sommer und im Winter und Frühjahr | duengeberatung, regenerativer-ackerbau | Torfzehrung, Befahrbarkeit, Klimawirkung |

### `## Baustein: Kulturen im Fokus`

Gilt, wenn: zu einer Kultur gezielt beraten wird, etwa weil sie neu ist, schwierig läuft oder ein
Abnehmer Qualität vorgibt.

Je Kultur ein Unterabschnitt `### <Kultur>` mit diesen Feldern:

| Feld | Leser | Wozu |
|---|---|---|
| Fläche (ha), Stellung in der Fruchtfolge | duengeberatung, nutzhanf, braugerste-beratung | Vorfrucht, Bedarf |
| Sorte(n) | nutzhanf, braugerste-beratung | Sortenrecht, Qualität |
| Nutzungsrichtung | nutzhanf, braugerste-beratung | Anbauziel und Erntetermin |
| Abnehmer oder Verarbeiter: Name, Entfernung, Vertrag | nutzhanf, braugerste-beratung | Anforderungen und Logistik |
| Saattermin und Saatstärke | braugerste-beratung, nutzhanf | Bestandesführung und Qualität |
| Anforderungen des Abnehmers: Qualität, Sortenvorgabe, Liefer- bzw. Vertragsmenge | braugerste-beratung, nutzhanf, duengeberatung | Düngung und Bestandesführung auf das Qualitätsziel ausrichten |
| Ernte, Aufbereitung, Lagerung (Trocknung, Röste) | braugerste-beratung, nutzhanf | Qualität bis zur Abgabe halten |
| Rechtliches | nutzhanf | Anzeige- und Meldepflichten |
| Erfahrungen: Jahre, Erträge und Qualitäten je Jahr, Probleme | braugerste-beratung, nutzhanf, duengeberatung | aus dem Bisherigen lernen |

Beispiele, welche Angaben dort zählen (ohne Werte):

- **Hanf:** Sorte aus dem EU-Sortenkatalog; zertifiziertes Saatgut, Etiketten aufbewahrt;
  Saatstärke; Nutzung (Faser, Schäben, Samen, Doppelnutzung); Anzeige des Anbaus und
  THC-Probenahme; Erntezeitpunkt zur Blüte; Ernte- und Rösteverfahren, Feuchte beim Pressen und
  im Lager; Verarbeiter und Entfernung zum Hof.
- **Braugerste:** Saattermin und Saatstärke; Proteinrahmen und Zielwert des Abnehmers (% der
  TS); Vollgerstenanteil, Keimfähigkeit, Kornfeuchte, Besatz; Zu- und Abschläge; Sortenvorgabe;
  Reinigung und Sortierung, Lagerung und Trocknung; Vertragsmenge.

### `## Baustein: Vermarktung und Region`

Gilt, wenn: Absatzwege die Beratung bestimmen, etwa bei Vertragsanbau, Direktvermarktung,
regionaler Verarbeitung oder Nachweisen, die Abnehmer verlangen.

| Feld | Leser | Wozu |
|---|---|---|
| Absatzwege je Produkt: Handel, Erzeugergemeinschaft, Vertrag, Direktvermarktung | braugerste-beratung, nutzhanf | Qualitätsziel und Preisrisiko |
| Regionale Verarbeiter und Partner, Entfernung | nutzhanf, braugerste-beratung, statistik-quellen | regionale Wertschöpfung, Transport; Vergleich mit der Region |
| Nachweise, die Abnehmer verlangen: THG-Werte je Tonne, Zertifikate, Rückverfolgbarkeit | braugerste-beratung, nutzhanf, duengeberatung | welche Daten der Betrieb liefern muss |

### `## Baustein: Klima und Nachhaltigkeit`

Gilt, wenn: der Betrieb Klima- oder Nachhaltigkeitsziele hat, Moorböden bewirtschaftet oder
Abnehmer oder Programme Klimadaten verlangen.

Das Profil hält fest, was vorliegt; es rechnet keine Bilanz.

| Feld | Leser | Wozu |
|---|---|---|
| Moor: Wiedervernässung, Paludikultur: Stand, Bereitschaft, Bedingungen (Wasserstand selbst im Baustein Grünland und Moor) | regenerativer-ackerbau, duengeberatung | größter Klimahebel auf Moorstandorten |
| Humus- oder C-Bilanz: vorhanden, gerechnet oder gemessen (Methode, Beprobungstiefe), Ergebnis grob | regenerativer-ackerbau, duengeberatung | Humusaufbau belegen, Fruchtfolge bewerten |
| Nährstoffbilanz (z. B. Hoftor- oder Feld-Stall-Bilanz): Art, Jahr, N-Saldo (kg N/ha) | duengeberatung | N-Überschuss als Klima- und Wasserthema |
| Energie: Diesel grob (l/ha), eigene PV, Biogas (Mineraldünger-N: siehe übliche Düngung in 3 Anbausystem) | regenerativer-ackerbau; ein späterer Skill für Klimabilanz | Bearbeitungsintensität; Grundlage einer Bilanz |
| Vorhandene Klimabilanz: Werkzeug, Jahr, Ergebnis grob | braugerste-beratung, nutzhanf, duengeberatung | THG-Werte für Abnehmer |
| Zertifikate und Programme: Humuszertifikate, Carbon Farming, Klimaprogramme der Abnehmer | regenerativer-ackerbau | Bindungen und Nachweispflichten |

### `## Baustein: Naturschutz`

Gilt, wenn: Schutzgüter auf dem Betrieb bekannt sind, Flächen in Schutzgebieten mit Auflagen
liegen, Vertragsnaturschutz läuft oder der Betrieb Naturschutz als Ziel nennt.

Lage von Arten nur grob (Schlag oder Bereich), nie als Fundortkoordinaten.

| Feld | Leser | Wozu |
|---|---|---|
| Biotope: geschützte Biotope, Kleingewässer, Hecken, Nassstellen | feldbotanik, feldbegehung, agrarantrag-bb-gis | Erfassung, Auflagen, Landschaftselemente |
| Arten und Auflagen daraus (Brutvögel, Ackerwildkräuter, Amphibien) | feldbotanik, feldbegehung, duengeberatung | Termine und Bewirtschaftung anpassen |
| Vorhandene Maßnahmen: Blühstreifen, Lerchenfenster, späte Mahd | feldbotanik, agrarantrag-bb-gis, duengeberatung | Antrag und Düngeplanung |
| Motivation und Interessen | feldbotanik, feldbegehung | Vorschläge, die der Betrieb mitträgt |

## Beispiel (erfundener Betrieb)

Ein Auszug aus einem erfundenen Profil: Kopf, ein Kernabschnitt, ein Baustein.

```markdown
# Betriebsprofil Agrar Lindenhaag GmbH

Angelegt: 2026-11-20 · Zuletzt bearbeitet: 2026-12-03
Runden: 2026-11-20 Runde 0 (Unterlagen), Runde 1 (1 Betrieb und Ziele, 8 Rollen); 2026-12-03 Runde 2 (2 Standort und Böden, 3 Anbausystem)
Bausteine: Kulturen im Fokus, Klima und Nachhaltigkeit · gilt nicht: Tierhaltung und Wirtschaftsdünger, Grünland und Moor · noch offen: Vermarktung und Region, Naturschutz
Privat: Dieses Profil gehört in den Betriebsordner und nie in ein öffentliches Repo.

## 2 Standort und Böden

Stand: 2026-12-03
Quelle: Angabe Betriebsleiterin; Bodenschätzung laut Flächenverzeichnis 2026

- Jahresniederschlag: 610 mm, Trockenphasen im Mai und Juni
- Klimabesonderheiten: Spätfrost in den Senken; Wetterstation [offen]
- Bodenarten (Bodenschätzung): sL und L, an den Hängen lS
- Ackerzahlen: 35–68, Ø 52 (?) — Ø geschätzt, nicht gerechnet
- Heterogenität: deutlich an den Hängen, sonst gering
- Besondere Standorte: keine

## Baustein: Klima und Nachhaltigkeit

Stand: 2026-11-20
Quelle: Angabe Betriebsleiterin in Runde 1 — vorbefüllt, nicht bestätigt
Gilt, wenn: Abnehmer des Weizens verlangt ab 2027 THG-Werte je Tonne.

- Humus- oder C-Bilanz: [offen]
- Nährstoffbilanz: Hoftorbilanz 2025, N-Saldo [offen] — liegt beim Erzeugerring
- Energie: Diesel [offen]; PV auf der Halle, 120 kWp
- Vorhandene Klimabilanz: keine
- Zertifikate und Programme: keine
```
