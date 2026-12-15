---
name: bildlook
description: >-
  Bildmaterial und Illustration über alle Medien (Web, Deck, Dokument, Karte, Brief): entscheiden,
  *ob* ein Bild hilft und *welches* — Zeichnung, Foto, Schema, Diagramm oder gar nichts; einen
  einheitlichen Look für Fotos und Zeichnungen anwenden (Hausstil des Projekts oder ein
  vorgeschlagener); Bildgrößen, Ausschnitt, Rahmen, Bildunterschrift; Platzhalter setzen und
  Material nachfordern; ein Bildbriefing für zugekaufte oder beauftragte Illustration schreiben;
  Bildrechte und Quellenangabe; Dateiformate und Auflösung für Druck und Bildschirm. Ergebnis:
  Bildentscheidung, Platzhalter mit Arbeitsauftrag oder Bildbriefing. Auch bei beiläufigen
  Sätzen wie "hier fehlt noch was Visuelles", "das ist sehr textlastig", "welches Foto passt",
  "das Bild sieht komisch aus" oder "kannst du das illustrieren". NICHT für: eine Karte bauen,
  Kartenanmutung und Kartensignaturen (kanevas), Bildsprache aus einer Vorlage für eine Karte
  (imhof), Layout und Typografie ohne Bildbezug, Fotografieren im Feld (feldbegehung).
---

# Bildlook & Illustration

Eine harte Grundregel: **kein Bild ohne Aufgabe.** Ein Bild, das nur „auflockert",
macht die Seite länger, nicht besser. Weißraum ist ein zulässiges Ergebnis; eine leer
wirkende Seite ist ein Layoutproblem, kein Bildbedarf.

## Hausstil zuerst

Bevor ein Bild gewählt oder bearbeitet wird: nachsehen, ob das Projekt einen Hausstil
für Bilder hat, also Bildregister, Filter, Rahmen, Farbton für Zeichnungen, Regeln für
Icons und Emoji. Er steht oft in einem Styleguide, einem Designsystem, in Design-Tokens
oder im Stylesheet. Gibt es einen, gilt er, auch wenn er von dieser Anleitung abweicht.
Gibt es keinen: wenige Register vorschlagen (siehe Beispiel unten), vom Nutzer bestätigen
lassen und dann konsequent anwenden. Ein Look, der nur für ein Bild gilt, ist keiner.

## Erste Frage: braucht es überhaupt ein Bild?

Ja, wenn eine dieser vier Aufgaben vorliegt:

1. **Zeigen, was Worte teuer machen** — ein Gegenstand, ein Ort, ein Zustand,
   ein Vorher/Nachher.
2. **Belegen** — Foto als Nachweis, dass etwas so aussah.
3. **Strukturieren** — ein Schema erklärt eine Beziehung, die als Fließtext drei
   Absätze bräuchte.
4. **Wiedererkennen** — Zeichen und Wortmarke des Absenders in ihren festen Rollen.

Nein, in allen anderen Fällen. Insbesondere: kein Bild als Kapitelauftakt, weil ein
Kapitel anfängt. Kein Symbolbild für abstrakte Begriffe. Kein Diagramm für drei
Zahlen — drei Zahlen sind ein Satz.

## Welches Register?

| Aufgabe | Register | Warum |
|---|---|---|
| Es gibt das Ding wirklich, und wie es aussieht, ist die Aussage | **Foto** | Beleg braucht Realität |
| Nur ein Teilaspekt zählt, der Rest stört | **Zeichnung** | Zeichnen heißt weglassen |
| Beziehung, Ablauf, Aufbau | **Schema** aus Linien und Text | keine Illustration, sondern Typografie mit Strichen |
| Marke, Absender, Zeichen | das vorhandene **Zeichen** | nie neu zeichnen, nur in die Formate übersetzen, die der Hausstil vorsieht |
| Zahlen im Verhältnis | **Diagramm**, so reduziert wie möglich | Achsen sind Text, keine Deko |

Die Wahl fällt vor der Beschaffung. Wer erst Material sammelt und dann entscheidet,
nimmt, was da ist.

## Ein Look für alle Fotos

Fotos aus zehn Quellen mit zehn Weißabgleichen sehen erst dann wie eine Serie aus, wenn
sie denselben Look tragen: gleicher Rahmen, gleicher Filter, gleiche Ecken. Deshalb gilt
der Look ausnahmslos — ein einzelnes unbearbeitetes Foto zerreißt die Seite stärker als
zehn mittelmäßige. Der Look ist kein Effekt, sondern eine Vereinheitlichung.

**Ausschnitt vor Filter.** Der häufigste Fehler ist ein zu weiter Ausschnitt: das
Motiv sitzt in der Mitte, drumherum drei Meter Belangloses. Beschneiden, bis nur die
Aussage übrig ist. Zweitgrößter Fehler: alle Bilder gleich groß. Ein Aufmacher, dann
kleinere — Größe ist Rang, auch bei Bildern.

## Zeichnungen

Zeichnungen sind **echtes Material**: gezeichnet, gescannt, freigestellt, unretuschiert.
Ein Ton auf Papierweiß, keine Flächen, Schattierung nur als Schraffur, wenn der Hausstil
nichts anderes sagt.

**Nicht in SVG nachbauen.** Eine handgezeichnete Anmutung entsteht nicht aus Pfaden,
die Claude zeichnet; sie sieht immer nach Vektor aus. Wo eine Zeichnung fehlt:
Platzhalter setzen (siehe unten) und nachliefern lassen.

## Beispiel eines Hausstils: Zeitungslook und Bleistift

Zwei Register, die gut zusammengehen, wenn ein Projekt noch keinen Hausstil hat:

- **Fotos im Zeitungslook:** 2 px grauer Rahmen, 3 px weißes Passepartout, Filter
  `grayscale(30%) contrast(110%) sepia(30%)`, Ecken ohne Radius. Im Web darf der Filter beim
  Hover wegfallen, die Farbe „entwickelt sich". Große Einzelbilder höchstens mit einem
  einzigen, im ganzen Projekt gleichen Rahmenschatten.
- **Zeichnungen in Bleistift:** ein dunkles Graublau (etwa `#434462`) auf Papierweiß, keine
  Flächen, nur Schraffur.
- **Keine Icon-Sets, keine Stockfoto-Ästhetik, keine Emoji.**

Werte und Namen sind Vorschlag; der Hausstil eines Projekts geht vor.

## Schemata und Diagramme

Kein Bild, sondern Satz mit grafischen Mitteln — deshalb dieselben Regeln wie im Text:

- Nur zwei Strichstärken, keine Farbe außer einem Akzent.
- Beschriftung in der Schrift des Fließtexts, Zahlen und Achsen in der Ziffern- oder
  Monospace-Schrift des Hausstils.
- Keine Legende, wenn Direktbeschriftung geht.
- Kein 3D, keine Torten, keine Verläufe, keine Schatten.
- Ein Diagramm beantwortet **eine** Frage. Zwei Fragen sind zwei Diagramme.
- Für den Export nach PowerPoint handgebaute HTML/CSS-Diagramme als Bild rastern,
  sonst zerlegt die Konvertierung sie in Einzelformen.

## Platzhalter-Disziplin

Fehlendes Bildmaterial wird **nicht erfunden** — weder als generiertes Bild noch als
nachgezeichnetes SVG noch als „ähnliches" Stockfoto. Stattdessen ein Platzhalter, der
drei Dinge trägt:

1. **Was** darauf sein soll, in einem Satz („Blick von Südwest auf den Damm, Bewuchs
   erkennbar")
2. **Seitenverhältnis und Größe**, die das Layout wirklich braucht
3. **Wer** es liefert und bis wann

Ein guter Platzhalter ist ein Arbeitsauftrag. Ein grauer Kasten mit „Bild" ist keiner.

## Bildbriefing (für beauftragte oder zugekaufte Illustration)

Sechs Zeilen, mehr braucht es nicht:

- **Zweck** — welche der vier Aufgaben oben
- **Motiv** — konkret, mit Blickrichtung und dem, was *nicht* drauf soll
- **Register und Ton** — nach Hausstil, etwa Bleistift in einem Ton, keine Flächen;
  Understatement, keine Heldenpose, keine Firmen-Fröhlichkeit
- **Format** — Seitenverhältnis, Mindestkantenlänge in Pixeln, Freisteller ja/nein
- **Verwendung** — Web, Druck, beides; damit klärt sich Auflösung und Farbraum
- **Rechte** — Nutzungsumfang schriftlich, Namensnennung wie gewünscht

## Technisches

- **Auflösung:** Druck 300 dpi bei Endgröße, Bildschirm 2× der Anzeigebreite.
  Ein 800-px-Bild in einer 800-px-Spalte ist auf jedem heutigen Display unscharf.
- **Formate:** Fotos JPEG (Qualität 82–88) oder WebP; Zeichnungen und Freisteller
  PNG; Schemata SVG, solange sie nicht exportiert werden müssen.
- **Farbraum:** sRGB, außer die Druckerei fordert etwas anderes an.
- **Dateinamen** sprechend und klein: `damm-suedwest-2026-03.jpg`, nicht `IMG_4417`.
- **Alt-Text** beschreibt, was zu sehen ist, nicht dass es ein Bild ist.
- **Bildunterschrift** klein und vom Fließtext abgesetzt, mit Quelle und Datum. Sie ist
  der meistgelesene Text neben der Überschrift — dort steht die Aussage, nicht
  „Abbildung 3".
- **Quellenangabe** immer, auch bei eigenem Material. Fremdmaterial ohne geklärte
  Rechte kommt nicht ins Dokument, auch nicht „nur intern".

## Pro Medium

- **Web-Inhaltsseite:** ein Aufmacherbild, danach Bilder im Textfluss in
  Spaltenbreite; Galerie nur, wenn wirklich eine Serie vorliegt.
- **Deck:** ein Bild pro Folie, groß. Halbe Folie oder randlos, nie als Briefmarke
  neben Bulletpoints. Bildfolien tragen keinen zusätzlichen Fließtext.
- **Dokument/Brief:** sparsam. Ein Geschäftsbrief trägt kein Bild außer dem
  Briefkopf; eine Anlage darf eins tragen, wenn es Beleg ist.
- **Karte:** eine Karte bauen und ihre Signaturen setzen macht `kanevas`; die
  Bildsprache aus einer Vorlage für eine Karte leitet `imhof` ab. Bildlook liefert nur
  Bilder neben der Karte: Dekoration bleibt außerhalb des Kartenfelds.

## Prüfliste

- [ ] Jedes Bild hat eine der vier Aufgaben — sonst raus
- [ ] Hausstil geklärt: vorhanden und angewandt, oder vorgeschlagen und bestätigt
- [ ] Register bewusst gewählt (Foto / Zeichnung / Schema)
- [ ] Alle Fotos im selben Look, ausnahmslos
- [ ] Ausschnitt eng, Größen gestaffelt statt gleich
- [ ] Nichts erfunden: fehlendes Material als Platzhalter mit Arbeitsauftrag
- [ ] Auflösung fürs Zielmedium, sprechende Dateinamen, Alt-Text
- [ ] Bildunterschrift mit Quelle und Datum, Rechte geklärt
- [ ] Keine Deko ohne Aufgabe: keine Emoji, keine Icon-Sets, keine Verläufe, wenn der
      Hausstil sie nicht ausdrücklich vorsieht
