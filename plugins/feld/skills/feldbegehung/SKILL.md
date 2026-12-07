---
name: feldbegehung
description: >-
  Feldbegehung und mobile Datenerfassung mit QField (Coral Sea), von der Kampagnenplanung bis
  zum Rücksync: Begehung vorbereiten, Erfassungsschema und Codelisten festlegen, Projekt packen
  (QFieldSync), Offline-Basiskarten und Ausschnitt, GPS-Genauigkeit und Verortung, Foto- und
  Notizdisziplin, Tourenplanung, Datensicherung, Rücksync und Konflikte,
  Plausibilität der Feldaufnahme, Begehungsprotokoll. Ergebnis: Erfassungsschema, gepacktes
  Projekt, Prüfliste oder Begehungsprotokoll. Liest bei Begehungen auf einem Betrieb das
  Betriebsprofil. Auch bei beiläufigem „ich fahr morgen raus“, „was nehm ich mit“, „die
  Punkte vom Handy sind komisch“, „QField synct nicht“ oder „wie dokumentier ich das“. NICHT für: Aussehen der Karte (kartengestaltung), Layer
  beschaffen (geodaten-quellen), Flächenkontrolle für den Agrarantrag (agrarantrag-bb-gis),
  fachliche Bewertung der Daten (duengeberatung, feldbotanik, regenerativer-ackerbau),
  Betriebsdaten erheben (betriebsprofil).
user-invocable: true
---

# Feldbegehung

Eine Begehung ist teuer: Anfahrt, Tageslicht, Wetter, und das Gelände sieht in zwei
Wochen anders aus. Der Ertrag hängt fast vollständig an der Vorbereitung. **Was am
Schreibtisch nicht entschieden ist, wird draußen falsch entschieden** — mit
nassen Fingern, gegen die Sonne, mit 12 % Akku.

Leitsatz: **Erfassen, nicht bewerten.** Draußen wird beobachtet und protokolliert;
die Interpretation passiert zu Hause, wo man Quellen und Ruhe hat. Ein Feld
„Einschätzung" verführt zur Vorfestlegung, ein Feld „Beobachtung" plus Foto nicht.

Dieser Skill plant und führt die Aufnahme. Wie die Karte aussieht: `kartengestaltung`.
Ob das Aufgenommene fachlich stimmt, entscheidet der jeweilige Fach-Skill oder der
Fachverstand des Auftraggebers, nicht dieser hier.

## Betriebsprofil

Geht die Begehung auf die Flächen eines landwirtschaftlichen Betriebs, steht vieles, was die
Vorbereitung braucht, schon im Betriebsprofil: `betriebsprofil.md` im Arbeitsordner des
Betriebs (dem Ordner, in dem Claude Code gestartet wird), erhoben mit dem Skill
`betriebsprofil`. Lies vor der Planung diese Abschnitte, soweit es sie gibt:

| Abschnitt | Was du daraus brauchst |
|---|---|
| `## 2 Standort und Böden` | Heterogenität (Kuppen, Senken, Wechsel im Schlag): wo sich Aufnahmepunkte lohnen |
| `## 3 Anbausystem` | Schläge (Zahl, Größe) fürs Zeitbudget; Problem-Beikräuter und Krankheiten als Kategorien der Codeliste |
| `## 5 Analytik` | Probenahme: Raster oder Schlag, Nummernkreis der Probenpunkte |
| `## 7 Ablagen und Daten` | vorhandene QGIS- und QField-Projekte, Probenpunkte als Geodaten, Schlagnummern-Schema, GIS und Koordinatensystem, Cloud-Ablage |
| `## 8 Rollen` | wen man vorher anruft, wer mitgeht, an wen das Protokoll geht |
| `## Baustein: Naturschutz` | Biotope und Arten, auf die man achten muss (Brutzeiten, Nassstellen); Motivation und Interessen des Betriebs: was er erfasst sehen will |

Fehlt das Profil, frag nach dem Ort oder biete `betriebsprofil` an; für eine Begehung ohne
Betriebsbezug brauchst du es nicht. `[offen]` heißt unbekannt: Ist es öffentlich prüfbar (Recht, Gebietskulissen,
Förderbedingungen), prüf es selbst; sonst frag nach, statt anzunehmen. Ein Abschnitt „noch nicht
erfragt“ zählt wie `[offen]`. `(?)` heißt unsicher: verwenden und den Vorbehalt in der Antwort
nennen. Bei „vorbefüllt, nicht bestätigt“ lass nur die Angaben bestätigen, an denen deine Antwort
hängt, in derselben gebündelten Nachfrage; ein Vermerk `— bestätigt …` hinter einem einzelnen
Wert gilt vor dem Status des Abschnitts. Das Profil schreibst du nicht. Zeigt die Begehung, dass etwas darin nicht mehr
stimmt (Schläge, Heterogenität, Biotope), nimm es als offenen Punkt ins Protokoll und schlag eine
Aktualisierung mit `betriebsprofil` vor.

## 1 · Vorbereitung am Schreibtisch

**Zweck in einem Satz aufschreiben.** „Ich will wissen, ob die Trasse zwischen X
und Y im Gelände noch erkennbar ist." Alles, was diesen Satz nicht bedient, kommt
nicht ins Formular. Zwei Zwecke = zwei Kampagnen.

**Erfassungsschema festlegen — und einfrieren.** Ein Schema, das man draußen ändern
will, ist ein Schema, das schon falsch ist. Regeln:

- **5–8 Felder**, mehr schafft niemand bei 30 Punkten am Tag.
- Jedes Feld ist entweder eine **Auswahl** oder ein **Foto** oder ein **Freitext**.
  Auswahl schlägt Freitext immer, wenn die Werte vorher bekannt sind — Freitext ist
  nicht auswertbar und wird abends nicht mehr gelesen.
- Genau **ein** Freitextfeld („Notiz"). Wer zwei hat, füllt keins.
- **Restkategorie einbauen** („sonstiges", „unklar"). Ohne sie erfindet man draußen
  Kategorien oder lässt das Pflichtfeld leer stehen und bricht ab.
- **Verortungs-Sicherheit als eigenes Feld** (1–5). Die ehrlichste Angabe der ganzen
  Aufnahme und die einzige, die man später nicht rekonstruieren kann.
- Selbstfüllende Felder: Datum `now()`, Erfasser `@user_full_name`. Niemand tippt
  draußen ein Datum.

Widgets und Codelisten in QGIS (*Layereigenschaften ▸ Attributformular*):

- **Auswahl als Werteliste** (Value Map) mit kurzem gespeichertem Wert und lesbarer Anzeige;
  die Reihenfolge nach Häufigkeit im Feld, nicht alphabetisch, die Restkategorie zuletzt.
- **Pflichtfelder** nur dort, wo eine leere Angabe die Aufnahme wertlos macht (Kategorie,
  Sicherheit); sonst bricht man draußen ab, statt zu speichern.
- **Formular per Drag-and-Drop** ordnen: was an jedem Punkt ausgefüllt wird, oben; Foto und
  Notiz zuletzt.
- **Foto-Feld** als Anhang mit relativem Pfad im Projektordner, sonst finden sich die Bilder
  nach dem Rücksync nicht.

**Kontext mitnehmen, gesperrt.** Genau ein schreibbarer Erfassungslayer; alles
andere reist als Kontext mit `QFieldSync/is_geometry_locked`. Sinnvoller Kontext ist
das, was die Orientierung trägt und die Frage beantwortet „bin ich richtig hier":
amtliche Bezugsflächen, eigene Gebietsgrenzen, Wege, Ortsnamen, ggf. eine historische
Karte.

**Basiskarte offline und klein.** Vor dem Packen den Ausschnitt auf das Arbeitsgebiet
plus einen Kilometer Puffer begrenzen — QFieldSync rendert sonst die volle Ausdehnung
und das Paket wird unhandlich. Zwei Kacheltypen sind die Regel: **Luftbild** (was ist
da) und **Strichkarte/Feldblöcke** (wie heißt es). Ein Umschalter, nicht fünf Layer.

**Mischmodi aus.** Sie erzwingen einen Zwischenpuffer pro Layer; auf dem Telefon ist
das der Unterschied zwischen flüssigem und ruckelndem Verschieben.

**Packen und auf dem Desktop öffnen.** Das gepackte Projekt einmal selbst öffnen,
einen Testpunkt setzen, alle Felder ausfüllen, wieder löschen. Fehler im Formular
zeigen sich in 30 Sekunden — oder erst 60 km entfernt.

## 2 · Tourenplanung

- **Reihenfolge nach Fahrweg, nicht nach Nummer.** Die Punkte in der Reihenfolge
  ablaufen, in der man sie erreicht; die Nummerierung ist Sache der Auswertung.
- **Lichtrichtung mitdenken.** Für Fotos von Bauwerken und Geländekanten den
  Vormittag oder den späten Nachmittag wählen; mittags ist alles flach.
- **Zutritt klären.** Betretungsrecht, Bewirtschafter informieren, Jagdzeiten,
  Brutzeiten. Ein Anruf vorher spart eine Rückfahrt.
- **Zeitbudget realistisch:** 15–25 Punkte pro Tag bei kurzen Wegen, 8–12 bei
  Fußwegen im Gelände. Wer 40 plant, dokumentiert die letzten 20 schlecht.
- **Abbruchkriterium vorher festlegen** (Zeit, Akku, Licht) und daran halten.
  Schlechte Daten sind teurer als fehlende.

## 3 · Ausrüstung

Pflicht: geladenes Gerät, **Powerbank**, Kabel. Ein Feldbuch aus Papier und ein
Bleistift (Kugelschreiber versagen bei Nässe und Kälte). Zollstock oder Maßband für
Größenangaben im Bild. Warnweste, wenn es an Verkehrswege geht.

Sinnvoll: externer GNSS-Empfänger, wenn es auf besser als 3 m ankommt; sonst reicht
das Telefon. Ersatzgerät oder wenigstens die Bereitschaft, notfalls auf Papier
weiterzumachen.

## 4 · Draußen

**Verortung.** Erst stehen bleiben, GPS setzen lassen, dann erfassen. Das Telefon
liefert 3–10 m unter freiem Himmel, deutlich schlechter unter Kronendach, an
Hauswänden und in Einschnitten. Bei schlechter Lage nicht die Koordinate erzwingen,
sondern **den Punkt versetzt setzen und die Sicherheit herabstufen** — oder ihn an
ein sichtbares Objekt in der Basiskarte snappen (Wegekreuz, Gebäudeecke) und das in
der Notiz vermerken.

**Fotodisziplin** — das Foto ist die Rückversicherung gegen jede spätere Rückfrage:

1. **Übersicht** (wo bin ich, Umgebung erkennbar),
2. **Objekt** (worum geht es),
3. **Detail** nur wenn nötig (Beschriftung, Schaden, Struktur).

Immer mit Größenreferenz, wenn Maße eine Rolle spielen. Blickrichtung in der Notiz
festhalten, wenn sie nicht offensichtlich ist. Lieber ein Foto zu viel als eine
Rückfahrt.

**Notizen im Telegrammstil, aber vollständig.** „Damm ca. 1,5 m, Schotter sichtbar,
Bewuchs Robinie, Richtung NO" schlägt „gut erkennbar" um Längen. Keine Abkürzungen
erfinden, die man in drei Wochen nicht mehr auflöst.

**Fundorte schützen.** Wer seltene oder störungsempfindliche Arten aufnimmt (Brutplätze,
geschützte Pflanzen), behält die genauen Koordinaten in der eigenen Aufnahme. In Protokolle,
geteilte Projekte und alles, was den Betrieb verlässt, kommt die Lage nur grob (Schlag oder
Bereich).

**Nichts überspringen, um später nachzutragen.** Ein leeres Feld bleibt leer.
Wenn eine Angabe nicht bestimmbar ist, gehört „unklar" hinein — das ist eine
Information, kein Fehler.

**Zwischenstand sichern.** Nach jedem Abschnitt kurz prüfen, ob die Punkte da sind,
und wenn Netz vorhanden ist, zwischensynchronisieren. Ein verlorenes Gerät ist
ärgerlich, ein verlorener Tag ist teuer.

## 5 · Rücksync und Nachbereitung — noch am selben Tag

**Am selben Abend**, solange das Gedächtnis die Lücken füllen kann:

1. **Zurücksynchronisieren** (QFieldSync → *Aus QField synchronisieren*). Danach das
   Feldpaket **nicht** weiterverwenden — der nächste Ausflug bekommt ein frisch
   gepacktes.
2. **Konflikte auflösen.** Sie entstehen, wenn dieselbe Datenquelle zwischenzeitlich
   am Desktop geändert wurde. Regel: **Feldaufnahme gewinnt bei Beobachtungen,
   Desktop gewinnt bei Stammdaten.**
3. **Fotos prüfen.** Sind alle Anhänge mitgekommen, liegen sie relativ im
   Projektordner, ist jedes Foto einem Punkt zugeordnet? Verwaiste Bilder jetzt
   zuordnen, nicht später.
4. **Plausibilität rechnen:**
   - Punkte außerhalb des Arbeitsgebiets → falsche Verortung oder Testpunkt
   - Dubletten innerhalb weniger Meter mit gleicher Kategorie
   - Pflichtfelder leer (dürfte nicht vorkommen — wenn doch, war das Schema falsch)
   - Zeitstempel außerhalb der Tourzeit
   - Sicherheit 1–2 gehäuft an einer Stelle → dort war die Aufnahme schwierig,
     ggf. Nachbegehung notieren
5. **Offene Punkte notieren**, solange sie präsent sind: was war unklar, wo muss man
   nochmal hin, wen muss man fragen.

## 6 · Begehungsprotokoll

Eine Seite pro Kampagne, im Hausstil des Projekts, wenn es einen gibt (Bilder und Look:
`bildlook`):

- Datum, Wetter, beteiligte Personen, Gebiet
- Zweck in einem Satz
- Zahl der Aufnahmen, Verteilung nach Kategorie
- Übersichtskarte mit den Punkten (→ `kartengestaltung`)
- Auffälligkeiten und offene Punkte
- Quellen und Gerät (welches GNSS, welche Basiskarte, welcher Stand)

Das Protokoll ist der Teil, der in drei Jahren noch gelesen wird. Die Punktdatei
allein erklärt sich nicht selbst.

## Häufige Fehler

| Fehler | Folge | Gegenmittel |
|---|---|---|
| Schema draußen erweitert | halbe Daten in neuem Feld | Schema einfrieren, Restkategorie |
| Alles Freitext | nicht auswertbar | Auswahllisten, ein Notizfeld |
| Kein Sicherheitsfeld | Genauigkeit nicht rekonstruierbar | Range 1–5, Pflicht |
| Fotos ohne Übersicht | Punkt später nicht wiederzufinden | immer drei Bilder |
| Kontextlayer schreibbar | Grenze mit dem Daumen verschoben | Geometrie sperren |
| Basiskarte zu groß gepackt | Paket unhandlich, Speicher voll | Ausschnitt + 1 km |
| Sync erst nach Tagen | Konflikte, Gedächtnis weg | am selben Abend |
| Punkt trotz schlechtem GPS erzwungen | falsche Koordinate, gleiche Sicherheit | versetzen + herabstufen |

## Prüfliste

**Vor der Fahrt**
- [ ] Zweck in einem Satz, Schema eingefroren, Restkategorie vorhanden
- [ ] Testpunkt am Desktop gesetzt und gelöscht
- [ ] Erfassungslayer schreibbar, Kontext gesperrt
- [ ] Basiskarte offline, Ausschnitt begrenzt, Mischmodi aus
- [ ] Gerät voll, Powerbank, Feldbuch, Bleistift
- [ ] Zutritt geklärt, Route nach Fahrweg sortiert

**Am Abend**
- [ ] zurücksynchronisiert, Konflikte aufgelöst
- [ ] Fotos vollständig und zugeordnet
- [ ] Plausibilität gerechnet
- [ ] offene Punkte notiert
- [ ] Protokoll geschrieben
