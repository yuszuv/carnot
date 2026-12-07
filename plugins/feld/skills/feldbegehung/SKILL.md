---
name: feldbegehung
description: >-
  Feldbegehung und mobile Datenerfassung mit QField 4, von der Kampagnenplanung bis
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

Die Zahlen zu Feldern, Punkten pro Tag und Fotos sind Erfahrungswerte aus der Praxis, keine
Messwerte: ein Ausgangspunkt, den Gelände und Team verschieben. Technische Angaben sind belegt
(Kürzel in Klammern, siehe [Quellen](#quellen)).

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

- **5–8 Felder**, mehr schafft niemand bei 20 Punkten am Tag.
- Jedes Feld ist entweder eine **Auswahl** oder ein **Foto** oder ein **Freitext**.
  Auswahl schlägt Freitext immer, wenn die Werte vorher bekannt sind — Freitext ist
  nicht auswertbar und wird abends nicht mehr gelesen.
- Genau **ein** Freitextfeld („Notiz"). Wer zwei hat, füllt keins.
- **Restkategorie einbauen** („sonstiges", „unklar"). Ohne sie erfindet man draußen
  Kategorien oder lässt das Pflichtfeld leer stehen und bricht ab.
- **Verortungs-Sicherheit als eigenes Feld** (1–5). Die ehrlichste Angabe der ganzen
  Aufnahme und die einzige, die man später nicht rekonstruieren kann.
- Selbstfüllende Felder (*Vorgabewert*): Datum `now()`; Erfasser `@cloud_username` mit
  QFieldCloud, sonst eine globale Variable je Gerät (QField: *Einstellungen ▸ Variablen*),
  nicht `@user_full_name`, das am Telefon nicht verlässlich ist; die GNSS-Genauigkeit
  `@position_horizontal_accuracy` neben der eigenen Sicherheit. Niemand tippt draußen ein
  Datum (QF-Doku).

Widgets und Codelisten in QGIS (*Layereigenschaften ▸ Attributformular*, QGIS-HB, QF-Doku):

- **Auswahl als Value Map** mit kurzem gespeichertem Wert und lesbarer Anzeige;
  die Reihenfolge nach Häufigkeit im Feld, nicht alphabetisch, die Restkategorie zuletzt.
  Kurze Listen zeigt QField als Schaltflächen (Schwelle im Reiter *QField*).
- **Pflichtfelder** (Restriktion *Nicht Null*, *Beschränkung erzwingen*) nur dort, wo eine
  leere Angabe die Aufnahme wertlos macht (Kategorie, Sicherheit); sonst bricht man draußen
  ab, statt zu speichern.
- **Formular im Drag-and-drop-Designer** ordnen: was an jedem Punkt ausgefüllt wird, oben;
  Foto und Notiz zuletzt.
- **Foto-Feld** als Widget *Anhang* mit relativem Pfad im Projektordner, sonst finden sich
  die Bilder nach dem Rücksync nicht.

**Kontext mitnehmen, gesperrt.** Genau ein schreibbarer Erfassungslayer; alles
andere reist als Kontext, gesperrt unter *Layereigenschaften ▸ QField ▸ Befugnisse*
(Hinzufügen, Löschen, Attribute und Geometrie deaktivieren). Die alte Eigenschaft
`QFieldSync/is_geometry_locked` ist seit QFieldSync 4.15 abgelöst (QF-Doku, QFS-Code).
Sinnvoller Kontext ist das, was die Orientierung trägt und die Frage beantwortet „bin ich
richtig hier": amtliche Bezugsflächen, eigene Gebietsgrenzen, Wege, Ortsnamen, ggf. eine
historische Karte.

**Basiskarte offline und klein.** In den QFieldSync-Projekteinstellungen den
*Interessensbereich* auf das Arbeitsgebiet plus einen Kilometer Puffer setzen. Ohne ihn
nimmt QFieldSync den Kartenausschnitt, der beim Packen gerade zu sehen ist; weit
herausgezoomt wird das Paket unhandlich. Größe treiben auch Kachelgröße und maximaler
Zoom-Level (QF-Doku, QFS-Code). Zwei Kacheltypen sind die Regel: **Luftbild** (was ist
da) und **Strichkarte/Feldblöcke** (wie heißt es). Ein Umschalter, nicht fünf Layer:
QFieldSync rendert genau eine Basiskarte, aus einer Rasterebene oder einem Kartenthema;
die zweite reist als eigene Rasterdatei mit der Aktion *Kopieren*.

**Mischmodi aus.** Erfahrungswert, in der QField-Doku nicht belegt: auf dem Telefon
ruckelt das Verschieben damit spürbar. Reicht das nicht, in QField die Darstellungsqualität
der Karte senken (QF-Doku).

**Packen und auf dem Desktop öffnen.** Das gepackte Projekt einmal selbst öffnen,
einen Testpunkt setzen, alle Felder ausfüllen, wieder löschen. Fehler im Formular
zeigen sich in 30 Sekunden — oder erst 60 km entfernt.

Beschrieben ist der Kabel-Weg mit QFieldSync. Mit QFieldCloud übernimmt die Cloud Packen
und Sync; Interessensbereich und Basiskarte aus QFieldSync gelten dort nicht, Offline-Layer
vorher am Desktop anlegen (QF-Doku).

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
Bleistift (Kugelschreiber versagen bei Nässe und Kälte). Zollstock oder
Maßband für Größenangaben im Bild. Warnweste, wenn es an Verkehrswege geht.

Sinnvoll: externer GNSS-Empfänger, wenn es auf besser als 3 m ankommt; Korrekturdaten
per NTRIP bezieht QField seit 4.2 selbst (QF-Rel). Sonst reicht das Telefon. Ersatzgerät
oder wenigstens die Bereitschaft, notfalls auf Papier weiterzumachen.

## 4 · Draußen

**Verortung.** Erst stehen bleiben, GPS setzen lassen, dann erfassen. Das Telefon
liefert unter freiem Himmel typisch um 5 m (GPSGOV), unter belaubtem Kronendach eher
7–12 m (Tomaštík 2017), schlechter auch an Hauswänden und in Einschnitten (GPSGOV). Bei
schlechter Lage nicht die Koordinate erzwingen, sondern **den Punkt versetzt setzen und
die Sicherheit herabstufen** — oder ihn an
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

1. **Zurücksynchronisieren** (QFieldSync → *Von QField synchronisieren*). Danach das
   Feldpaket **nicht** weiterverwenden — der nächste Ausflug bekommt ein frisch
   gepacktes; ein schon synchronisiertes Paket weist QFieldSync ab (QF-Doku, QFS-Code).
2. **Konflikte vermeiden.** Der Kabel-Sync spielt die Feldänderungen ohne Konfliktprüfung
   auf die Quelle; was am Desktop zwischenzeitlich an denselben Objekten geändert wurde,
   wird überschrieben. QFieldCloud entscheidet standardmäßig nach *Last Wins*, auf Wunsch
   manuell (QF-Doku, QFS-Code). Regel: **Feldaufnahme gewinnt bei Beobachtungen,
   Desktop gewinnt bei Stammdaten** — darum Stammdaten im Paket sperren und den
   Erfassungslayer am Desktop bis zum Rücksync nicht anfassen.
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
| Kontextlayer schreibbar | Grenze mit dem Daumen verschoben | Befugnisse sperren |
| Basiskarte zu groß gepackt | Paket unhandlich, Speicher voll | Interessensbereich + 1 km |
| Sync erst nach Tagen | Konflikte, Gedächtnis weg | am selben Abend |
| Punkt trotz schlechtem GPS erzwungen | falsche Koordinate, gleiche Sicherheit | versetzen + herabstufen |

## Prüfliste

**Vor der Fahrt**
- [ ] Zweck in einem Satz, Schema eingefroren, Restkategorie vorhanden
- [ ] Testpunkt am Desktop gesetzt und gelöscht
- [ ] Erfassungslayer schreibbar, Kontext gesperrt
- [ ] Basiskarte offline, Interessensbereich gesetzt, Mischmodi aus
- [ ] Gerät voll, Powerbank, Feldbuch, Bleistift
- [ ] Zutritt geklärt, Route nach Fahrweg sortiert

**Am Abend**
- [ ] zurücksynchronisiert, Konflikte aufgelöst
- [ ] Fotos vollständig und zugeordnet
- [ ] Plausibilität gerechnet
- [ ] offene Punkte notiert
- [ ] Protokoll geschrieben

## Quellen

Geprüft gegen QField 4.4 „Euphrates“, QGIS 4.4 und QFieldSync 4.24.2, abgerufen im Dezember
2026. Menünamen ändern sich mit den Versionen; vor Weitergabe gegen die laufende Version prüfen.

| Kürzel | Quelle | Stand |
|---|---|---|
| QF-Rel | OPENGIS.ch: QField-Releases, github.com/opengisch/QField/releases (4.4.0 „Euphrates“; 4.2 „Coral Sea“ mit NTRIP in der App, qfield.org/blog, 09.06.2026) | 06.12.2026 |
| QGIS-RM | QGIS-Release-Plan, qgis.org/resources/roadmap (4.0 am 06.03.2026, 4.4 am 20.11.2026, nächste LTR) | Dezember 2026 |
| QF-Doku | QField-Dokumentation, docs.qfield.org: QFieldSync for Cable Packaging; Attributes Form; Expression Variables; Variables; QFieldCloud Jobs (Konflikte); Settings | abgerufen Dezember 2026 |
| QFS-Code | QFieldSync und libqfieldsync, github.com/opengisch/qfieldsync, …/libqfieldsync: `package_dialog.py` (Interessensbereich, sonst Kartenausschnitt), `layer.py` (Befugnisse, Altlast `is_geometry_locked`), `synchronize_dialog.py` (QgsOfflineEditing); deutsche Oberfläche aus Plugin 4.24.2 | 05.12.2026 |
| QGIS-HB | QGIS-Benutzerhandbuch, docs.qgis.org/latest/de: Eigenschaften von Vektorlayern, Attributformular | Handbuch 3.44 |
| GPSGOV | GPS.gov: GPS Accuracy (Smartphones typisch 4,9 m unter freiem Himmel, nach van Diggelen/Enge, ION GNSS+ 2015) | Seite seit Februar 2025 nicht aktualisiert |
| Tomaštík 2017 | J. Tomaštík jr. u. a.: Horizontal accuracy and applicability of smartphone GNSS positioning in forests. Forestry 90 (2), 187–198 | 2017 |
