# Steckbrief

Aufbau von `steckbrief.md`. Der Steckbrief zeigt allen Beteiligten, wo der Betrieb steht und was
als Nächstes zu tun ist. Er ist kein Auszug des Profils: Quelle bleibt `betriebsprofil.md`, der
Steckbrief wird daraus erzeugt.

Er spricht Landwirte an. Landwirtschaftliche Fachsprache ist richtig (GV, Nmin, Ackerzahl, ÖR,
Nährstoffbilanz). Nichts IT-Internes: keine Dateinamen, Pfade, Ordner, Datenbankschemata,
Koordinatensysteme, Skillnamen und keine Marker wie `[offen]` oder `(?)`.

## Aufbau

```markdown
# Steckbrief <Name des Betriebs>

Stand: JJJJ-MM-TT, nach Runde <Nummer> | nach der Aktualisierung

## Der Betrieb

<höchstens fünf kurze Sätze: Lage und Standort; Wirtschaftsweise, Betriebszweige und Flächen;
Fruchtfolge oder Schwerpunkt; Ziel; Ansprechpartner mit Funktion>

## Geklärt

- <Thema>: <ein Satz, was feststeht>

## Nächste Schritte

- <Schritt> → <Nutzen>
```

## So entsteht er aus dem Profil

1. **Der Betrieb:** aus den Abschnitten 1, 2, 3 und 8, höchstens fünf kurze Sätze.
2. **Geklärt:** je bestätigtem Abschnitt oder Baustein eine Zeile (Zustände siehe
   `profil-vorlage.md`). Vorbefülltes, aber nicht Bestätigtes steht hier nicht. Zusammenfassen,
   nicht abschreiben.
3. **Nächste Schritte:** Jede Lücke im Profil wird ein Schritt.
   - Lücken sind Felder mit `[offen]` oder `(?)`, Bausteine unter „noch offen“ im Kopf und ein
     fehlender Export des zuletzt gestellten Antrags. Für ihn heißt der Schritt
     „Antragsdaten des aktuellen Jahres zuliefern“.
   - Jeder Schritt sagt, was konkret zu tun ist und, wenn bekannt, wer es tut. Hinter dem Pfeil
     steht der Nutzen: was danach in der Beratung möglich ist, in Worten des Betriebs.
   - Ein Widerspruch, eine Unstimmigkeit zwischen Werten oder ein unklarer Code wird immer ein
     eigener Klärungsschritt mit beiden Angaben, auch in einem nur vorbefüllten Abschnitt:
     „Ackerfläche klären: 450 ha laut Flächenübersicht, 480 ha laut Anbauleiter → …“.
   - Der Nutzen verspricht nur, was die Werte hergeben: Reichen 60 ha bei 31 dt/ha nicht für
     200 t Vertragsmenge, ist das ein Klärungsschritt, kein „die 200 t werden erreicht“.
   - Zusammengehöriges wird ein Schritt (alle Fragen zum Mist, alle Fragen zur Klimabilanz).
   - Reihenfolge: zuerst, was an einer Frist oder der Jahreszeit hängt (Antragsfrist, Aussaat,
     Probenahme, Liefervertrag), dann Lücken, die eine Beratung ausbremsen (Felder, deren Leser gerade
     gebraucht wird, etwa Erträge und Flächen für die Düngung), dann nach Nutzen.
   - Abschnitte, die noch nicht erfragt oder nur vorbefüllt sind, Kern wie Bausteine, werden
     kein Schritt je Feld. Die nächste Runde wird ein Schritt: „In der nächsten Runde (etwa
     20 Minuten): <Themen> → <Nutzen>“; Unterlagen, die dafür bereitliegen sollten, gehören in
     diesen Schritt. Die Runden danach kommen in die letzte Zeile.
   - Höchstens sieben Schritte. Was danach kommt, steht in einer letzten Zeile
     „Außerdem offen: <Themen>“, nach Themen gebündelt, nicht Feld für Feld.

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
- Rollen: Die Betriebsleiterin entscheidet und ist Ansprechpartnerin; Antworten kurz und mit
  Handlungsschritten.

## Nächste Schritte

- Antragsdaten des aktuellen Jahres zuliefern → Schläge, Kulturen und Flächen müssen nicht
  abgetippt werden, und die Ackerfläche lässt sich mit dem Antrag abgleichen.
- In der nächsten Runde (etwa 20 Minuten): Klima und Nachhaltigkeit mit dem Weizen für die
  Mühle; dafür die Nährstoffbilanz 2025 vom Erzeugerring, die Tankbelege 2025 und, falls es
  eine gibt, die Humusbilanz bereitlegen (Maren Vogt) → zeigt, welche Zahlen für die THG-Werte
  der Mühle schon da sind und welche fehlen.
- Kurz klären, ob es außer der Mühle weitere Absatzwege gibt und ob Flächen unter
  Naturschutzauflagen liegen → zeigt, ob regionale Partner oder Förderung für Blühstreifen und
  Hecken ein Thema werden.
- Ø der Ackerzahl aus dem Flächenverzeichnis nachrechnen statt schätzen → Ertragserwartung und
  Vergleich mit der Region stehen auf einer gerechneten Zahl.
- Nächstgelegene Wetterstation festlegen → Niederschlag und Spätfröste lassen sich für jedes
  Jahr nachschlagen.

Außerdem offen: Runden zu Struktur, Analytik und Ablagen sowie zu Förderung und Bindungen.
```
