---
name: bodenprobenverfahren-aufnehmen
description: >-
  Nimmt ein neues Boden- oder Pflanzenanalyse-Verfahren in eine Bodenproben-Pipeline auf, die
  Laborbefunde je Anbieter parst, an die Probenpunkte bindet und als geprüftes Paket exportiert;
  ohne Pipeline ein Bauplan dafür. Nutzen, wenn neue Laborbefunde da sind, ein Anbieter oder
  Verfahren dazukommt, ein Parser gebaut oder erweitert wird oder Parametercodes zu vergeben
  sind. Auch bei „hier sind noch Analysen von …“, „wie füge ich ein neues Laborformat hinzu“,
  „die neuen Bodenproben sind da“, „der Parser findet die Werte nicht“, „wo trage ich das
  Verfahren ein“ oder „warum sind meine PDFs aus dem Export verschwunden“. Ergebnis: Parser,
  Parametercodes und Registrierung des Verfahrens, geprüfter Export. NICHT für: Messwerte
  bewerten und Düngeempfehlung (duengeberatung), Fachtexte über Bodenanalysen
  (regenerativer-ackerbau), Boden-Geodaten beschaffen (geodaten-quellen), Karten gestalten
  (kartengestaltung), Agrarantrag (agrarantrag-bb-gis), Betriebsprofil erheben (betriebsprofil).
user-invocable: true
---

# Neues Probenverfahren in eine Bodenproben-Pipeline aufnehmen

Eine Bodenproben-Pipeline dieser Bauart liest Laborbefunde aus Quellordnern, je Anbieter mit
einem eigenen Parser, bindet die Proben an die Geometrie der Probenpunkte, erzeugt daraus ein
Importpaket und prüft es. Ein weiteres Verfahren aufzunehmen ist überschaubar, wenn man weiß,
wo überall etwas einzutragen ist. Genau das steht hier: Rollen, Regeln und Fallen. Wo die
Pipeline liegt und wie ihre Skripte heißen, steht im Betriebsprofil und in der LIESMICH der
Pipeline; Datei- und Variablennamen hier sind Beispiele.

## Betriebsprofil

Das Profil liegt als `betriebsprofil.md` im Arbeitsordner des Betriebs (dem Ordner, in dem
Claude Code gestartet wird) und wird mit dem Skill `betriebsprofil` erhoben. Lies daraus:

| Abschnitt | Was du daraus brauchst |
|---|---|
| `## 2 Standort und Böden` | Bodenarten mit System (Bodenschätzung oder Bodenartengruppe des Labors), Heterogenität: erklärt Unterschiede zwischen Punkten eines Schlags |
| `## 3 Anbausystem` | Schläge: Zahl und Größe, für den Abgleich mit den Befunden |
| `## 5 Analytik` | Labore, Untersuchungsumfang, Extraktionsmethoden, Bezugsform und Einheit, Gehaltsklassen, Bodenartengruppen-Systematik, Probenahme mit Nummernkreis der Probenpunkte, bisherige Verfahren der Bodenprobe |
| `## 7 Ablagen und Daten` | Bodenproben: Ablage der Befunde, Verarbeitung, Exporte (dort steht die Pipeline); Probenpunkte als Geodaten; GIS und Datenbank mit Koordinatensystem; Schlagnummern-Schema (Teilstücke, interne Nummer ↔ Name); Cloud-Ablage und ihre Eigenheiten |

- **Fehlt das Profil:** nach dem Ort fragen oder anbieten, es mit `betriebsprofil` zu erheben.
  Ohne Ablageort und Nummernkreis nicht raten.
- **Marker:** `[offen]` heißt unbekannt: Ist es öffentlich prüfbar (Recht, Gebietskulissen,
  Förderbedingungen), prüf es selbst; sonst frag nach, statt anzunehmen. Ein Abschnitt „noch nicht
  erfragt“ zählt wie `[offen]`. `(?)` heißt unsicher: verwenden und den Vorbehalt in der Antwort
  nennen. Bei „vorbefüllt, nicht bestätigt“ lass nur die Angaben bestätigen, an denen deine Antwort
  hängt, in derselben gebündelten Nachfrage; ein Vermerk `— bestätigt …` hinter einem einzelnen
  Wert gilt vor dem Status des Abschnitts.
- **Das Profil nicht selbst schreiben.** Nach Aufnahme eines neuen Verfahrens vorschlagen,
  `## 5 Analytik` mit `betriebsprofil` zu aktualisieren: „Bisherige Verfahren der Bodenprobe“,
  Labor, Methoden. Ändern sich Ablage oder Skripte, auch `## 7 Ablagen und Daten`.

## Voraussetzungen

Python 3; poppler mit `pdftotext` (Paket je nach System `poppler` oder `poppler-utils`);
pdfplumber für spaltenlastige Befunde; geopandas (mit GDAL bzw. pyogrio) für Geometrie-Join und
räumliche Prüfung, die Probenpunkte liegen meist als GeoPackage vor; `pandas` bzw. `openpyxl`
für Tabellenexporte der Labore.

---

## Zuerst: die Entscheidungsregeln

Diese Regeln sind wichtiger als der Ablauf. Sie sind teuer erkauft und werden nicht neu
verhandelt.

**Die geometrische Lage schlägt die Laborbezeichnung.**
Sagt der Befund „Schlag 12“, liegt die Koordinate aber in 12/2, gilt 12/2 (Nummern hier und
unten sind Beispiele). Das Labor schreibt ab, was auf dem Begleitschein stand; die Koordinate
kommt vom GPS des Probenehmers. Die Abweichung wird nicht stillschweigend übernommen, sondern
als Flag festgehalten.

**Ein geratener Wert ist schlimmer als eine fehlende Zeile.**
Wo zwei Quellen sich widersprechen und nichts entscheidet, welche stimmt, fliegt der Datensatz
raus, nachvollziehbar in eine Ausschlussliste (etwa `ausgeschlossen.csv`) mit beiden
Quellpfaden und dem Grund. Nicht in einen der beiden Werte zwingen.

**Nichts wird stillschweigend geglättet.**
Jede Korrektur, jede vereinheitlichte Schreibweise, jede abgeleitete Schlagnummer bekommt ein
Flag in der Probentabelle (etwa `flag_*`) und einen Eintrag in der Flag-Liste (etwa
`flags.csv`). Wer später eine Zahl hinterfragt, muss sehen, ob daran gedreht wurde.

**Parametercodes tragen das Verfahren.**
Kalium ist nicht gleich Kalium. `VDLUFA_K_CAL` (CAL-Auszug; VDLUFA MB I), `ALBRECHT_K_SAT`
(Sättigung in Prozent der KAK; Kopittke/Menzies 2007), `HANEY_K_PPM` (H3A-Auszug; Haney 2010)
und `MEHLICH3_K_PPM` (Mehlich 1984) messen Verschiedenes. Nie
einen Code ohne Präfix vergeben. Das Präfix steht für das Verfahren, nicht bloß für den
Methodennamen: Messen zwei Anbieter „nach Albrecht“, aber mit verschiedenem Auszug oder
verschiedener KAK-Bestimmung, bekommen sie verschiedene Präfixe.

**Absolute Gehalte sind über Verfahren hinweg ein Scheinvergleich, Sättigungen nur bedingt.**
Dieselbe Probe ergibt mit Doppellactat, CAL, Bray, Olsen und Mehlich-3 verschiedene
Phosphorwerte, teils um das Zwei- bis Dreifache (Neyroud/Lischer 2003; Shwiekh 2015; Culman
2020; Verfahren: VDLUFA MB I, Bray/Kurtz 1945, Olsen 1954, Mehlich 1984). Prozentuale
Kationenbelegungen sind Verhältniszahlen und verschieben sich zwischen Auszügen weniger
(Culman 2020), vergleichbar aber nur bei gleicher KAK-Bestimmung: KAKpot (gepuffert, pH 8,1),
KAKeff (beim Boden-pH) und Summe der Kationen sind verschiedene Nenner, auf sauren Böden weit
auseinander (GD NRW 2023). Auf kalkhaltigen Böden löst der Auszug Ca und Mg aus Carbonaten,
Ca-Sättigung und Summen-KAK fallen zu hoch aus (MB Manitoba): dort keine Sättigungen
vergleichen. Auch der pH gilt nur in derselben Messlösung: in Wasser liegt er im Mittel rund
0,5 Einheiten über CaCl₂, je nach Boden 0 bis gut 1; einen festen Umrechnungsfaktor gibt es
nicht (Ryti 1965).

**Benannt wird nach dem Anbieter, nicht nach der Methode.**
Der Anbieter bestimmt Dateiformat und Extraktion. Messen mehrere Anbieter nach derselben
Methode, wäre ein Parser mit Methodennamen mehrdeutig. Deshalb: Quellordner
`<verfahren>-<anbieter>`, Parser je Anbieter (etwa `parse_<anbieter>.py`).

---

## Die Rollen einer Pipeline dieser Bauart

| Rolle | Was sie tut |
|---|---|
| Parser je Anbieter | liest die Befunde eines Anbieters, schreibt Long-Format-Dateien (Kampagne, Probenahme, Messwert, ggf. Empfehlung, Statistik) |
| Geometrie-Join | hängt Proben über die Punktnummer an die Probenpunkte (Referenz-Geodaten) |
| Namensnormalisierung | vereinheitlicht Proben- und Schlagbezeichnungen, flaggt jede Änderung |
| räumliche Prüfung | prüft Lage gegen Schlag; hier entstehen die Flags „Labor sagt X, Koordinate sagt Y“ |
| Parameterwörterbuch | zerlegt Codes in Präfix, Element, Messart; setzt Klartext, Einheit, Gruppe, Sortierung |
| Manifest / Verfahrensliste | führt Verfahren, Bezeichnungen, Quelldateien und Kampagnen ins Paket |
| Quellenexport | kopiert Belege ins Paket und schreibt die Quellbezüge in die Probentabelle |
| Nebenbestand-Regeln | entscheidet für Ordner außerhalb der Verfahren: verzeichnen, kopieren oder als bereits einbezogen überspringen |
| Validierung | prüft das fertige Paket, u. a. ob die Codes zum Verfahren der Probe passen |

**Ohne Pipeline:** Die Tabelle ist der Bauplan. Anfangen mit LIESMICH, einem Parser, dem
Geometrie-Join, Manifest und Validierung; die übrigen Rollen kommen mit dem zweiten Verfahren.
Die Regeln oben gelten vom ersten Parser an.

---

## Ablauf

### 1. Quelldaten sichten, bevor irgendetwas geschrieben wird

```bash
find <quellordner> -type f | head -30
pdftotext -layout "<eine Datei>" - | head -80
```

Vorher beantworten:

- Trägt eine Datei eine Probe oder mehrere? (Beides kommt vor.)
- Steht der Schlag im Befund, im Dateinamen, im Ordnernamen, oder in mehreren davon mit
  unterschiedlichem Ergebnis?
- Gibt es eine Punktnummer im Nummernkreis der Probenpunkte (Profil, `## 5 Analytik`)? Über
  sie wird die Geometrie angeschlossen.
- Liegt dieselbe Laborprobe in mehreren Dateien? (Sehr häufig: Einzelbefund plus
  Vergleichsdatei.)
- Gibt es einen CSV- oder XLSX-Rohexport des Labors? Dann ist der die Quelle, nicht das PDF;
  das PDF ist nur seine gedruckte Fassung.

**Alle Varianten kartieren, nicht nur die erste Datei.** Ein Skript über alle Befunde, das
Kopfzeilen und Beschriftungen zählt, findet die Ausreißer, bevor sie als Parsefehler auftauchen.

### 2. Ordner benennen

Kleingeschrieben, Schema `<verfahren>-<anbieter>`:

```
vdlufa-labor-a/    albrecht-labor-b/    haney-labor-c/
```

Weicht ein bestehender Ordner ab, die Abweichung in der LIESMICH begründen, statt für das neue
Verfahren eine weitere Ausnahme zu erfinden.

### 3. Parser schreiben

Vorlage ist der vorhandene Parser mit der ähnlichsten Quellform: Einzel-PDFs, Sammel-PDFs oder
Tabellenexporte. Welcher das ist, steht in der LIESMICH der Pipeline.

Aufbau eines Parsers (Namen als Beispiel, die Spalten wie bei den bestehenden):

```python
VERFAHREN = "<verfahren>-<anbieter>"
LABOR = "..."

# Ausgabedateien
kampagne_<anbieter>.csv
probenahme_<anbieter>.csv
messwert_<anbieter>.csv       # Long-Format: eine Zeile je Probe und Parameter
empfehlung_<anbieter>.csv     # falls das Labor welche gibt
stats_<anbieter>.json
```

Der Docstring ist Teil der Arbeit, nicht Beiwerk. Hinein gehört: was das Verfahren misst, warum
es ein eigenes Präfix bekommt, welche Eigenheiten die Quelldateien haben und was an den Zahlen
**nicht** mit anderen Verfahren vergleichbar ist.

**PDF-Extraktion.** `pdftotext -layout` reicht für viele Formate. Es liefert aber nur Text mit
Leerzeichen-Auffüllung; die Spaltenzugehörigkeit muss aus Zeichenpositionen erschlossen werden,
und genau daran gehen dreispaltige Tabellen kaputt. Für spaltenlastige Befunde ist
**pdfplumber** die bessere Wahl: echte x/y-Koordinaten je Wort und Tabellen als Zellgitter
(poppler; pdfplumber). OCR
ist unnötig, solange die Befunde eine Textebene haben; Erkennung wäre schlechter als das
Original.

Bei mehrspaltigen Tabellen nicht die Kopfposition als Grenze nehmen, sondern die **Mitte
zwischen zwei Spaltenköpfen**. Die erste Spalte beginnt links von ihrem eigenen Kopf.

### 4. Parametercodes vergeben

Nicht einzeln erfinden, dem Schema folgen:

```
<PRÄFIX>_<ELEMENT>_<MESSART>      ALBRECHT_CA_SAT, MEHLICH3_P_PPM
<PRÄFIX>_<EIGENSCHAFT>            HANEY_BODENATMUNG
```

Das Parameterwörterbuch setzt daraus Klartext, Einheit, Gruppe und Sortierung zusammen. Dort
ergänzen: das neue Präfix, unbekannte Elemente, unbekannte Messarten und, was sich nicht
zerlegen lässt, als Sonderfall.

**Vergleichsgruppe nur setzen, wo ein Vergleich fachlich trägt.** Gruppen mit nur einem
Mitglied entfernen (oder automatisch entfernen lassen): Sie versprechen Vergleichbarkeit, wo es
nichts zu vergleichen gibt.

Bezugsform und Einheit vom Befund übernehmen und im Code oder Wörterbuch festhalten: Element
oder Oxid (P₂O₅ = P × 2,291, K₂O = K × 1,205; LfULG Tab. 22), mg/100 g oder mg/kg (× 10).
Umrechnen nur mit Flag.

Anzeigetexte tragen echte Umlaute; Codes und Gruppenschlüssel bleiben ASCII, damit sie in URLs,
SQL und Dateinamen unproblematisch sind.

### 5. Die Registrierungsstellen

**Das ist die Stelle, die man garantiert vergisst.** Ohne diese Einträge läuft alles durch,
aber das Verfahren taucht im Paket nicht auf, oder seine PDFs werden beim nächsten Lauf
gelöscht.

Die Liste der Stellen gehört in die LIESMICH der Pipeline, mit Datei und Variable. Fehlt sie
dort, ist sie das Erste, was du anlegst. In einer Pipeline dieser Bauart sind es typisch:

| Rolle | Was eintragen |
|---|---|
| Manifest / Verfahrensliste | Bezeichnung des Verfahrens, seine Ausgabedateien, Kampagnenliste |
| räumliche Prüfung | die neue Probenahme-Datei in die Dateiliste |
| Quellenexport | den Verfahrensordner; bei Sammelbefunden und Rohexporten auch deren Kennzeichnung |
| Nebenbestand-Regeln | den Quellordner als bereits einbezogen, sonst wird er doppelt kopiert |
| Parameterwörterbuch | Präfix → Verfahren, Bezeichnung, Labor |
| Validierung | die Zuordnung Präfix → Verfahren, damit geprüft wird, dass die Codes zur Probe passen |

### 6. Laufen lassen

Die Reihenfolge zählt: Parser, Geometrie-Join, Namensnormalisierung, räumliche Prüfung,
Parameterwörterbuch, Manifest, Quellenexport, Nebenbestand, Validierung.

Vor dem ersten Lauf klären, **welcher Schritt in seine Eingaben zurückschreibt**. Meist ist es
der Quellenexport: Er trägt die Quellbezüge in die Probentabelle ein und ist deshalb nach einem
Abbruch nicht einfach wiederholbar. Dann bei Fehlern erst das Manifest neu laufen lassen, danach
den Quellenexport einmal vollständig. Steht das nicht in der LIESMICH, dort nachtragen.

Beispielaufruf eines Parsers (Namen und Optionen nach der LIESMICH):

```bash
python3 <pipeline>/parse_<anbieter>.py --root <befundordner> --gpkg <probenpunkte.gpkg> --out <arbeitsordner>
```

### 7. Aufräumen und dokumentieren

Nach einer Umbenennung bleiben Dateien mit alten Namen liegen. Alles im Belegordner des
Pakets, das nicht im Quellenverzeichnis steht, ist verwaist und kann weg: Das
Quellenverzeichnis ist die Wahrheit über diesen Ordner.

LIESMICH nachziehen: die der Pipeline (Skriptliste, Registrierungsstellen, Zahlen), die des
Pakets (Verfahrenstabelle) und die des Belegordners (Dokumentarten).

---

## Aufbau des Pakets (Beispiel)

```
export/
├── schlaege.csv          gehört BEIDEN Namensräumen: die Brücke
├── boden/
│   ├── proben.csv  messwerte.csv  empfehlungen.csv  flags.csv
│   └── quellen/          Belege + quellen.csv als Verzeichnis
├── pflanzen/
│   ├── proben.csv  messwerte.csv  flags.csv  ausgeschlossen.csv
│   └── quellen/          Belege + quellen.csv
└── weiteres/             Nebenbestand, nur verzeichnet oder kopiert
```

**Boden und Pflanze sind getrennt**, weil die Messungen nichts miteinander zu tun haben: das
eine misst, was im Boden verfügbar ist, das andere, was die Pflanze aufgenommen hat. Kein
Parametercode kommt in beiden vor. Verbunden werden sie über den Schlag, deshalb liegt die
Schlagtabelle oben.

**Ein neues Bodenverfahren gehört nach `boden/`**, ein Pflanzenverfahren nach `pflanzen/`.
Nichts Fremdes in den Belegordner legen: Er wird bei jedem Lauf vollständig aus der
Probentabelle neu aufgebaut, alles andere gilt als verwaist und verschwindet. Das ist die
übliche Antwort auf „warum sind meine PDFs verschwunden“.

**Wann ein eigenes Quellenverzeichnis nötig ist:** sobald Datei und Probe nicht eins zu eins
stehen: ein Sammelbefund über viele Proben, ein PDF mit zwei Proben, eine Probe in vier Dateien.
Vorher zählen, nicht annehmen: wie viele Quelldateien, wie viele Proben, wie viele
Mehrfachbezüge.

---

## Häufige Fallen

**Schlagnummern.** Agrarantrag und Schlagkartei führen oft Teilstücke (`12/1`, `12/2`),
Befunde nennen meist nur den Schlag (`12`). Beim Abgleich auf die Grundnummer vergleichen und
die Teilstücke als eigene Spalte mitgeben. Das Teilstück wird mal mit Komma, mal mit
Schrägstrich geschrieben; ein `,0` oder `/0` meint den ganzen Schlag, ein Teilstück 0 gibt es
nicht.

Führt der Antrag zu jedem Schlag eine interne Nummer *und* einen Namen (Beispiel: `nummer`
3021 heißt `name` 302/1), sieht das ohne die Zuordnungstabelle wie ein Widerspruch aus. Das
Schema steht im Profil unter `## 7 Ablagen und Daten`.

**Kulturangaben.** Felder wie „Kultivierung name“ enthalten auch Flurnamen
(„<Flurname> W.Roggen“) und Behandlungsvermerke („Roggen unbehandelt“). Die saubere Kultur
steht meist in einem eigenen Feld.

**Datumsangaben.** Laborexporte enthalten falsche Jahreszahlen. Korrekturen gehören in eine
eigene Tabelle im Parser (etwa ein Dict `DATUM_KORREKTUR`) mit Begründung und
Bestätigungsdatum, nicht in eine stille Zuweisung.

**Beprobungsgeometrie.** Viele Proben sind keine Punkte, sondern Beprobungsstrecken. Dann
Geometrietyp, Linie und Länge mitführen (etwa `geom_typ`, `geom_linie_wkt`, `geom_laenge_m`)
und den Punkt als Mittelpunkt kennzeichnen, nicht als Punkt ausgeben und die Linie
verschweigen.

**Zeitreihen über Jahre** werden nach der **Geometrie** gruppiert, nicht nach der
Laborbezeichnung des Schlags. Sonst zerfällt eine Reihe in mehrere, nur weil das Labor mal
„12“ und mal „12/1“ geschrieben hat.

**Cloud-synchronisierte Ordner.** Welche Cloud-Ablage der Betrieb nutzt, steht im Profil. Bei
manchen Sync-Clients lassen sich vorhandene Verzeichnisse nicht umbenennen, neu angelegte
schon. Ausweg: neuen Ordner anlegen, Inhalt kopieren, Prüfsummen vergleichen, erst dann das
Original löschen. Große Kopiervorgänge laufen lange; Skripte so bauen, dass ein zweiter Lauf
vorhandene Dateien überspringt.

---

## Checkliste vor dem Abschluss

- [ ] Alle Quelldateien kartiert, nicht nur die erste
- [ ] Parser läuft ohne Parsefehler über den ganzen Bestand
- [ ] Stichprobe: mindestens ein Befund Wert für Wert gegen das PDF geprüft
- [ ] Parametercodes tragen das Verfahrenspräfix; Bezugsform und Einheit festgehalten
- [ ] Vergleichsgruppen nur dort, wo der Vergleich trägt
- [ ] Alle Registrierungsstellen eingetragen, ihre Liste steht in der LIESMICH
- [ ] Jede Probe hat einen Beleg, jede Quelldatei einen Bezug
- [ ] Keine Quelldatei liegt doppelt im Paket
- [ ] Widersprüche geflaggt oder dokumentiert ausgeschlossen
- [ ] Validierung läuft vollständig durch
- [ ] LIESMICH-Dateien mit den neuen Zahlen aktualisiert
- [ ] Aktualisierung von `## 5 Analytik` im Betriebsprofil vorgeschlagen

## Quellen

Kürzel in Klammern verweisen auf [references/quellen.md](references/quellen.md). Belegt sind
die bodenkundlich-analytischen Aussagen; die Pipeline-Regeln sind Erfahrungswissen.
