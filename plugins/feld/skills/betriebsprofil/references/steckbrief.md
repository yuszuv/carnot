# Steckbrief

Aufbau von `steckbrief.md`. Der Steckbrief zeigt allen Beteiligten, wo der Betrieb steht und was
als Nächstes zu tun ist. Er ist kein Auszug des Profils: Quelle bleibt `betriebsprofil.md`, der
Steckbrief wird daraus erzeugt.

Er spricht Landwirte an. Landwirtschaftliche Fachsprache ist richtig (GV, Nmin, Ackerzahl, ÖR,
Stoffstrombilanz). Nichts IT-Internes: keine Dateinamen, Pfade, Ordner, Datenbankschemata,
Koordinatensysteme, Skillnamen und keine Marker wie `[offen]` oder `(?)`.

## Aufbau

```markdown
# Steckbrief <Name des Betriebs>

Stand: JJJJ-MM-TT, nach Runde <Nummer>

## Der Betrieb

<höchstens fünf Zeilen: Lage und Standort; Wirtschaftsweise, Betriebszweige und Flächen;
Fruchtfolge oder Schwerpunkt; Ziel; Ansprechpartner mit Funktion>

## Geklärt

- <Thema>: <ein Satz, was feststeht>

## Nächste Schritte

- <Schritt> → <Nutzen>
```

## So entsteht er aus dem Profil

1. **Der Betrieb:** aus den Abschnitten 1, 2, 3 und 8, in ganzen Sätzen, höchstens fünf Zeilen.
2. **Geklärt:** je Abschnitt oder Baustein mit bestätigtem Inhalt eine Zeile. Zusammenfassen,
   nicht abschreiben.
3. **Nächste Schritte:** Jede Lücke im Profil wird ein Schritt.
   - Lücken sind Felder mit `[offen]` oder `(?)`, Bausteine unter „noch offen“ im Kopf und ein
     fehlender Antrags-ZIP des laufenden Jahres. Fehlt der ZIP, heißt der Schritt
     „Antragsdaten des aktuellen Jahres zuliefern“.
   - Jeder Schritt sagt, was konkret zu tun ist und, wenn bekannt, wer es tut. Hinter dem Pfeil
     steht der Nutzen: was danach in der Beratung möglich ist, in Worten des Betriebs.
   - Ein Widerspruch wird ein Klärungsschritt mit beiden Angaben:
     „Ackerfläche klären: 450 ha laut Flächenübersicht, 480 ha laut Anbauleiter → …“.
   - Zusammengehöriges wird ein Schritt (alle Fragen zum Mist, alle Fragen zur Klimabilanz).
   - Reihenfolge: zuerst Lücken, die eine Beratung ausbremsen (Felder, deren Leser gerade
     gebraucht wird, etwa Erträge und Flächen für die Düngung), dann nach Nutzen.
   - Noch nicht erfragte Bausteine werden ein Schritt „In der nächsten Runde (etwa 20 Minuten):
     <Themen> → <Nutzen>“.

## Wann

Am Ende jeder Runde wird der Steckbrief vollständig neu erzeugt und überschreibt den alten. Ein PDF
nur auf Wunsch.

## Beispiel (erfundener Betrieb)

Passt zum Auszug in `profil-vorlage.md`.

```markdown
# Steckbrief Agrar Lindenhaag GmbH

Stand: 2026-12-03, nach Runde 2

## Der Betrieb

Marktfruchtbetrieb im Landkreis Beispielkreis, 610 mm Niederschlag, sandige Lehme mit Ackerzahlen
von 35 bis 68. Konventionell, 820 ha Acker, keine Tiere. Fruchtfolge Raps – Weizen – Gerste,
Zuckerrüben auf den besseren Schlägen. Ziel: Qualitätsweizen für die Mühle halten, die ab 2027
THG-Werte je Tonne verlangt. Ansprechpartnerin ist die Betriebsleiterin, Maren Vogt.

## Geklärt

- Betrieb und Ziele: Wirtschaftsweise, Flächen, Betriebszweige und Ziele stehen.
- Standort und Böden: Niederschlag, Bodenarten und Spanne der Ackerzahlen sind bekannt;
  Trockenphasen fallen in Mai und Juni.
- Anbausystem: Fruchtfolge, Mulchsaat und mineralische Düngung stehen.
- Klima: PV auf der Halle (120 kWp), bisher keine Klimabilanz.

## Nächste Schritte

- Antragsdaten des aktuellen Jahres zuliefern → Schläge, Kulturen und Flächen müssen nicht
  abgetippt werden, und die Ackerzahlen lassen sich je Schlag statt geschätzt angeben.
- Saldo der Stoffstrombilanz 2025 beim Steuerberater anfragen (Maren Vogt) → zeigt, ob beim
  Stickstoff Spielraum ist, und ist der erste Baustein für die THG-Werte der Mühle.
- Dieselverbrauch 2025 aus den Tankbelegen überschlagen → zweiter Baustein der THG-Werte je
  Tonne Weizen.
- Klären, ob es eine Humusbilanz gibt → zeigt, ob Fruchtfolge und Strohabfuhr den Humus halten.
- In der nächsten Runde (etwa 20 Minuten): Absatzwege und Naturschutz auf dem Betrieb → zeigt,
  wo regionale Partner und Förderung für Blühstreifen oder Hecken infrage kommen.
- Nächstgelegene Wetterstation festlegen → Niederschlag und Spätfröste lassen sich für jedes
  Jahr nachschlagen.
```
