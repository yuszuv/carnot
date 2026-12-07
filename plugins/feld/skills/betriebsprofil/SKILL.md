---
name: betriebsprofil
description: >-
  Betriebsprofil eines landwirtschaftlichen Betriebs anlegen und pflegen — Betriebsspezifika in
  Gesprächsrunden mit dem Betrieb erheben: Lage, Standort und Böden, Anbausystem, Struktur,
  Analytik, Förderung und Bindungen, Ablagen, Rollen, je nach Betrieb auch Tierhaltung,
  Grünland und Moor, Kulturen im Fokus, Vermarktung, Klima und Nachhaltigkeit, Naturschutz.
  Konventionell und ökologisch gleichermaßen; liest Unterlagen und den Antrags-Export vor. Nutzen
  bei „Betriebsprofil anlegen“, „neuer Betrieb“, „Profil aktualisieren“, „Betriebssteckbrief“, „was
  fehlt noch über den Betrieb“. Ergebnis: Profil (Eingabe für betriebsnahe Beratungs-Skills) und
  Steckbrief (Stand und nächste Schritte) im Betriebsordner. NICHT für: Düngeempfehlung
  (duengeberatung), Agrarantrag und NN-Prüfung (agrarantrag-bb-gis), Fachtexte zu Ackerbau oder
  Hanf (regenerativer-ackerbau, nutzhanf), Geodaten beschaffen (geodaten-quellen), Statistik
  (statistik-quellen).
user-invocable: true
---

# Betriebsprofil

Was einen Betrieb ausmacht (Böden, Fruchtfolge, Abnehmer, Ablagen, wer entscheidet), steht im
Profil und nicht in den Beratungs-Skills. Die lesen es als Eingabe. Dieser Skill erhebt das
Profil im Gespräch, Runde für Runde, und hält es aktuell. Zweites Ergebnis ist der Steckbrief:
Stand und nächste Schritte für alle Beteiligten.

Zwei Dateien legen die Form fest. Lies beide, bevor du etwas schreibst:

- `references/profil-vorlage.md`: Abschnitte, Felder, Marker, Kopf des Profils. Überschriften
  wörtlich übernehmen; lesende Skills suchen danach.
- `references/steckbrief.md`: Aufbau des Steckbriefs und wie er aus dem Profil entsteht.

## Wo das Profil liegt

Das Profil liegt als `betriebsprofil.md` im Arbeitsordner des Betriebs (dem Ordner, in dem Claude
Code gestartet wird). Ein lesender Skill liest es dort; fehlt es, fragt er nach dem Ort oder
bietet `betriebsprofil` an.

Der Steckbrief liegt daneben als `steckbrief.md`. Unterlagen (Antrags-ZIP, Befunde) bleiben, wo
sie sind; das Profil nennt ihren Pfad relativ zum Betriebsordner. Ist unklar, ob der aktuelle
Ordner der Betriebsordner ist, frag nach.

## Neu oder vorhanden

- **Kein `betriebsprofil.md`:** neuer Betrieb, beginne mit Runde 0.
- **Profil vorhanden:** Lies es und zeig deinem Gegenüber in wenigen Zeilen Stand und Lücken
  (aus Kopf und Steckbrief). Frag mit einer Sammelfrage, ob sich etwas geändert hat und ob es
  Neues zu den Klärungsschritten im Steckbrief gibt. Dann:
  - **Sind noch Abschnitte nicht erfragt oder nur vorbefüllt oder Bausteine „noch offen“**
    (Zustände siehe Vorlage), geht es mit der nächsten Runde weiter. `[offen]` aus früheren
    Runden wird nicht einzeln neu gefragt.
  - **Sind alle Runden durch** (Aktualisierung), mit einem Zeitbudget, in dieser Reihenfolge:
    1. was als geändert genannt wird, und Angaben, die davon abhängen;
    2. die Nächsten Schritte des Steckbriefs in ihrer Reihenfolge, so weit die Zeit reicht;
    3. Abschnitte, deren `Stand` älter als ein Jahr ist: Werte zeigen und bestätigen lassen.

  Ein Abschnitt, dessen Werte dabei gezeigt und bestätigt werden oder in dem sich etwas ändert,
  auch nur eine abhängige Angabe, bekommt einen neuen `Stand`; veraltete Angaben im selben
  Abschnitt („kommt mit dem Antrag 2026“) werden dabei mitgezogen. Abschnitte, die nicht
  angefasst werden, bleiben, wie sie sind, samt ihrem `Stand`. Geänderte Werte ersetzen die
  alten; steht der alte Wert für etwas, das sich geändert hat (Pacht ausgelaufen), nenn die
  Änderung in einem Satz hinter dem Wert.

  **Neue Unterlagen** (oft der Antrags-Export, um den der Steckbrief gebeten hat): lies sie wie
  in Runde 0. Sie füllen Leeres und `[offen]`; zeig die neuen Werte, dann gilt der Abschnitt als
  bestätigt. Widerspricht eine Unterlage einem bestätigten Wert, gilt die Regel für
  Widersprüche; nichts still überschreiben.

## Runden

**Runde 0, Unterlagen.** Frag, was da ist: Flächenübersicht oder Flächenverzeichnis, Befunde der
Bodenuntersuchung, Antrags-Export als ZIP, frühere Notizen oder eine Betriebsdatei, Fotos von
Zetteln oder Plänen. Lies alles und füll die Vorlage vor, mit Quelle; vorbefüllte Abschnitte sind
„vorbefüllt, nicht bestätigt“. Belegt eine Unterlage die Bedingung eines Bausteins, wird auch er
vorbefüllt (siehe Vorlage). Eine vorhandene Betriebsdatei ist Unterlage; ihre Gliederung muss
nicht zur Vorlage passen. Mehrere Unterlagen zum selben Betrieb gegeneinander lesen: Was eine
Unterlage aus einer anderen übernommen hat, steht mit der ursprünglichen Quelle im Profil. Auch Runde 0 endet mit Schreiben (siehe unten).

**Runde 1, Betrieb und Ziele.** Abschnitt 1 und 8, dazu die Betriebszweige. Dann frag die
Bedingung „Gilt, wenn …“ jedes Bausteins kurz ab und trag das Ergebnis im Kopf ein. Ein geltender
Baustein bekommt seinen Abschnitt, erfragt wird er in seiner eigenen Runde.

**Weitere Runden** mit einem Zeitbudget von 15–30 Minuten, das du vorab nennst. Bündle
Abschnitte, die zusammengehören, etwa:

- 2 Standort und Böden mit 3 Anbausystem,
- 4 Struktur mit 5 Analytik und 7 Ablagen und Daten,
- 6 Förderung und Bindungen mit Naturschutz,
- die übrigen Bausteine, sobald sie dran sind.

**In jeder Runde:**

1. Zeig das Vorbefüllte des Bündels auf einmal und lass es bestätigen oder korrigieren.
2. Frag die übrigen Felder der Vorlage im Gespräch ab, Thema für Thema; die Teile eines Feldes
   zusammen in einer Frage. Frag nur, was in der Vorlage steht; was kein Skill liest, gehört
   nicht ins Profil.
3. „Weiß ich nicht“ wird `[offen]`. Nicht nachbohren, weiter.

**Am Ende jeder Runde**, auch bei Abbruch:

1. Profil schreiben: bestätigte oder geänderte Abschnitte mit neuem `Stand`, Kopf
   aktualisieren (`Zuletzt bearbeitet`, Runde in `Runden`, Bausteine).
2. Steckbrief nach `references/steckbrief.md` vollständig neu erzeugen.
3. In zwei, drei Zeilen sagen, was offen ist und was die nächste Runde wäre.

So setzt die nächste Sitzung dort an, wo diese aufgehört hat.

## Antrags-Export (ZIP)

Der Shapefile-Export aus dem Antragsprogramm spart das Abtippen von Schlägen und Kulturen.

- Ansehen, ohne ihn zu verändern: `ogrinfo -so` je Layer zeigt Attributnamen und Zahl der
  Objekte. Umlaute prüfen; ältere Exporte sind oft ISO-8859-1 (`--config SHAPE_ENCODING`).
- Summen ableiten: Fläche je Nutzungscode, Kulturen des Antragsjahrs mit ha, beantragte ÖR und
  Bindungen, wenn der Export sie enthält, Betriebsnummer. Für Summen je Code braucht `ogrinfo`
  `-dialect SQLite`. Die Fläche aus dem Attribut ist die beantragte; aus der Geometrie nur zur
  Kontrolle rechnen, oder, wenn kein Flächenattribut da ist, mit `— abgeleitet aus Geometrie`.
  Einheit prüfen (ha, a, m²).
- Codes, deren Bedeutung nicht im Export steht oder dir nicht sicher bekannt ist, nicht raten:
  Summe des Codes mit `(?)` eintragen und spätestens in Runde 1 nachfragen. Eine Deutung aus
  einer Unterlage des Betriebs (Notiz, Legende) genügt, mit Quelle. Ist `agrarantrag-bb-gis` installiert, darf
  sein Datenmodell beim Deuten helfen.
- Den ZIP unter `## 7 Ablagen und Daten` mit Antragsjahr und relativem Pfad eintragen.
- Fehlt der Export des zuletzt gestellten Antrags: im Steckbrief der Schritt „Antragsdaten des
  aktuellen Jahres zuliefern“.

## Werte eintragen

- Marker und Format nach der Vorlage: `[offen]`, `(?)` mit Grund, Einheiten, Quelle.
- **Widerspruch** zwischen Unterlage und mündlicher Angabe: frag einmal nach, oft weiß es
  jemand am Tisch. Bleibt er offen: beide Werte mit Quelle, `(?)`, und im Steckbrief ein
  Klärungsschritt. Nicht selbst entscheiden, nicht mitteln.
- **Werte gegeneinander prüfen**, bevor du schreibst, ohne zu beraten: Teilflächen gegen die LF;
  Fläche × Ertragsniveau gegen Vertrags- oder Liefermengen; Fruchtfolge gegen die Kulturen des
  Antragsjahrs; Feldfutter und Grünland gegen den Tierbestand; Ertragsniveau gegen Ackerzahl und
  Niederschlag. Passt etwas nicht zusammen, wird es `(?)` mit `— abgeleitet aus …`, wie ein
  Widerspruch. Ein Nutzen im Steckbrief verspricht nur, was die Werte hergeben.
- Keine Wirtschaftsweise annehmen. Konventionell und ökologisch sind gleichrangig; frag Dünge-
  und Pflanzenschutzstrategie neutral ab.

## Gegenüber

Dein Gegenüber im Gespräch ist meist die Beraterin oder der Berater des Betriebs; duze es. Oft
sitzt jemand aus dem Betrieb mit am Tisch.
Fachbegriffe sind willkommen. Vorbefülltes zeigst du gebündelt je Abschnitt, nicht Feld für Feld.
Der Steckbrief dagegen spricht den Betrieb an: Fachsprache der Landwirtschaft, nichts IT-Internes.

## Privates

- Personen mit Name und Funktion ja; private Kontaktdaten (Mobilnummer, private Mail, Anschrift
  von Personen) nein, auch wenn sie in Unterlagen stehen.
- Profil und Steckbrief gehören in den Betriebsordner, nie in ein öffentliches Repo. Lesende
  Skills nennen Namen nur, wo es nötig ist.

## Grenzen

- Keine Daten je Schlag im Profil; es sagt nur, wo sie liegen.
- Keine Bilanzen rechnen (Humus, Nährstoffe, THG); das Profil hält fest, was vorliegt.
- Keine Beratung: Düngeempfehlung, Antragsprüfung oder Fachtexte machen die lesenden Skills.
- Keine Ordnerstruktur anlegen; außer den beiden Dateien und, auf Wunsch, einem PDF des
  Steckbriefs schreibt der Skill nichts.

## Häufige Fehler

| Fehler | Richtig |
|---|---|
| Profil erst am Ende aller Runden schreiben | nach jeder Runde schreiben, Runde im Kopf eintragen |
| eigene Gliederung, YAML-Kopf | Vorlage wörtlich, Kopf nach Vorlage |
| ein Abschnitt je Runde, Feld für Feld wie ein Formular | Abschnitte bündeln, Zeitbudget, Vorbefülltes gebündelt bestätigen |
| Felder abfragen, die kein Skill liest | nur Felder der Vorlage |
| offene Punkte als Liste im Profil | `[offen]` am Feld; der Steckbrief macht daraus Schritte mit Nutzen |
| nur ein Datum für das ganze Profil | `Stand` je Abschnitt, neu nur, wenn bestätigt oder geändert |
| bei der Aktualisierung alle `[offen]` abfragen und alles bestätigen lassen | Geändertes, dann die Nächsten Schritte, dann über ein Jahr Altes |
| Werte nur sammeln; der Steckbrief verspricht, was die Zahlen nicht hergeben | Werte gegeneinander prüfen; Unstimmiges wird `(?)` und ein Klärungsschritt |
