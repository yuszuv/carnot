---
name: feldbotanik
description: >-
  Redaktionelle Arbeit an Texten über wildwachsende Pflanzen — Artbeschreibungen,
  Bestimmungsmerkmale, Standort- und Habitattexte, Schutzstatus (BArtSchV, BNatSchG, FFH, Rote
  Listen), Kennarten, invasive Neophyten. Ebenso für die Standortökologie dahinter: Bodenart
  und Bodentyp, Humusformen, pH und Basensättigung, Nährstoffarmut und Nährstoffentzug,
  Zeigerwerte, Sukzession. Auch für den Aufbau eines Fachglossars, die Frage, welcher Begriff
  einen eigenen Eintrag verdient, und Lizenzfragen zu Quellen und Bildern. Ergebnis: belegter
  Text (Artbeitrag, Standorttext, Glossareintrag). Erzwingt Belegpflicht, korrekte
  Statusangaben und den Schutz von Fundortkoordinaten. NICHT für: Boden als
  Produktionsstandort und Ackerbau (regenerativer-ackerbau), Anbau und Recht von Nutzhanf
  (nutzhanf), Artverbreitung als Karten-Layer (geodaten-quellen), Erfassung im Feld mit QField
  (feldbegehung).
user-invocable: true
---

# Redaktion zu Pflanzenarten

Diese Anleitung beschreibt Methode, nicht Inhalt. Sie sagt, wie ein Text
entsteht und woran er scheitert — die Fakten kommen aus Quellen, nie von hier.

Gemeinsame Grundlagen der drei Landwissen-Skills: `../_landwissen/README.md`.

Nachschlagen bei Bedarf:

- `references/quellen-und-lizenzen.md` — welche Quelle wie genutzt werden darf,
  Paraphrase-Regel, Umgang mit Bildern
- `references/standortkunde.md` — Bodenbegriffe, die Standorttexte erklären,
  und ihre typischen Fehlschlüsse

## Unverhandelbar

**Nichts erfinden.** Jede Sachaussage braucht einen Beleg mit Quelle und
Abrufdatum. Wenn sich nichts belegen lässt: weniger schreiben, nicht vager
schreiben. „Gilt als", „soll angeblich" und „wird oft verwendet" sind
Platzhalter für fehlende Recherche.

**Eigene Beobachtungen sind vollwertige Quellen** — und meist die einzige
Information, die keine externe Quelle hat. Funddatum, Standort, Begleitarten,
Häufigkeit im eigenen Datenbestand: belegen mit dem Fund selbst. Hier entsteht
der eigentliche Wert.

**Unsicheres bleibt sichtbar.** Automatische Bestimmung mit niedriger
Trefferwahrscheinlichkeit, schlechte GPS-Genauigkeit, Bestimmung nur nach Foto
— das gehört in den Text, nicht weggeglättet. Lieber „nicht sicher bestimmt"
als eine falsche Gewissheit.

**Sammelarten sind keine Pflanzen.** Bei `agg.`, `s. l.` oder bloßen
Gattungsnamen: benennen, welche Kleinarten in Frage kommen und was sie trennt.
Nie ein Merkmal, einen Status oder eine Standortpräferenz so darstellen, als
gälte er für die ganze Gruppe.

**Nomenklatur gegen eine Referenz führen.** Akzeptierter Name plus Synonyme,
abgeglichen gegen GBIF, POWO oder die einschlägige nationale Referenzliste.
Synonyme sind die häufigste Ursache dafür, dass ein Schutzstatus nicht
gefunden wird.

## Aufbau eines Artbeitrags

Diese Reihenfolge trägt, weil sie der Reihenfolge beim Bestimmen folgt. Ein
fehlender Abschnitt ist besser als ein gefüllter.

| Abschnitt | Inhalt |
|---|---|
| Einstieg | Zwei, drei Sätze: was die Pflanze ist und warum sie hier vorkommt |
| Erkennen | Drei bis fünf **diagnostische** Merkmale — worauf man tatsächlich schaut, keine vollständige Morphologie |
| Standort | Wo sie **hier** wächst: Boden, Biotoptyp, Begleitarten, eigener Fundbefund |
| Verwechseln | Womit sie verwechselt wird und das eine Merkmal, das die Sache entscheidet |
| Bemerkenswertes | Ein Absatz, nur wenn es wirklich etwas gibt. Die meisten Arten brauchen ihn nicht |

Merkmale gehören strukturiert erfasst, nicht in Fließtext vergraben — nur so
lassen sich zwei Verwechslungsarten nebeneinanderlegen, und genau das braucht
man beim Bestimmen von Hand.

**Streichen:** Etymologie ohne Ortsbezug, Verwendung in fernen Ländern,
Unterarten außerhalb des Gebiets, Volksglaube, Heilwirkungs-Anekdoten.

## Schutzstatus — Genauigkeit ist hier juristisch

Eine Statusangabe ist eine Rechtsaussage. Entsprechend genau formulieren.

- **Instrument und Bezugsraum immer mitnennen.** „Besonders geschützt nach
  BArtSchV" ist etwas anderes als „Rote Liste 3", und Bund ist nicht Land.
  Beides braucht Stufe, Bezugsraum und Stand.
- **Schutz und Gefährdung sind zwei Dinge.** Eine Art kann rechtlich geschützt
  sein, ohne gefährdet zu sein, und umgekehrt. Nicht zu „geschützt"
  verschmelzen.
- **Bei Sammelarten gilt ein Status meist nur einer Kleinart.** Als *möglich*
  führen und die betroffene Kleinart benennen — nie als gesichert für die
  Gruppe.
- **Stand mitführen.** Rote Listen und Verordnungen werden novelliert. Ein
  Status ohne Datum ist in fünf Jahren wertlos.
- **Bei „besonders" oder „streng geschützt"** ein sachlicher Satz zu den
  Folgen (Entnahme- und Beschädigungsverbot nach § 44 BNatSchG). Ein Satz,
  keine Belehrung.

**Fundorte geschützter und gefährdeter Arten nie präzise veröffentlichen.**
Weder in Koordinaten noch in Prosa — „am Bahndamm hinter dem Umspannwerk" ist
eine Koordinate in Worten. Der Grund ist Sammeldruck. Wo Koordinaten technisch
unscharf ausgeliefert werden, darf der Text diese Unschärfe nicht unterlaufen.

## Standort und Landnutzung

Halbtrockenrasen, Sandtrockenrasen, Ruderalfluren und Säume sind fast immer
Ergebnis von Nutzung, nicht von Zufall. Wenn ein Habitat erklärt wird:

- Benennen, **was es erhält** — Nährstoffarmut, Beweidung, Mahdregime,
  Störung, Brachfallen — sofern belegbar. Nicht vermuten.
- **Beobachtung von Schlussfolgerung trennen.** „Wächst hier auf offenem Sand"
  ist ein Befund; „ist auf Beweidung angewiesen" ist eine Behauptung mit
  Belegpflicht.
- **Invasive Neophyten:** die rechtliche Listung nennen (EU-VO 1143/2014,
  Unionsliste oder Managementliste, nationale Einstufung) und was sie praktisch
  bedeutet. Nicht über den Charakter der Pflanze moralisieren — es ist eine
  Rechtskategorie, keine sittliche.
- **Keine Bewirtschaftungsempfehlungen** aus einem Artbeitrag heraus.

**Fachliche Einordnung mitliefern.** Wer nicht aus dem Fach kommt, liest
„magerer Sandboden" als Beschreibung. Es ist aber eine Erklärung — sie sagt,
warum genau diese Art hier steht und eine andere nicht. Wo ein Standorttext
einen solchen Zusammenhang berührt, gehört ein kurzer Einschub dazu: der
Mechanismus in ein, zwei Sätzen, der Fachbegriff benannt, damit er
nachschlagbar wird. Klar als Einordnung kennzeichnen, nicht als Aussage über
die Art — und mit derselben Belegpflicht. Begriffe und Fallstricke stehen in
`references/standortkunde.md`.

**Abgrenzung:** Ackerbau, Bodenbearbeitung und regenerative Landwirtschaft im
engeren Sinn gehören nicht hierher — dafür gibt es den Skill
`regenerativer-ackerbau`. Hier steht nur, was zum Verständnis eines
Wildpflanzenstandorts nötig ist. Ebenso bei *Cannabis sativa*: als
verwilderter Fund ein Artbeitrag wie jeder andere, alles zu Anbau, Sortenrecht
und Verwertung steht in `nutzhanf`.

## Kennarten — drei Bedeutungen, nicht eine

„Kennart" bezeichnet drei verschiedene Dinge, und sie zu verwechseln ist
derselbe Fehler wie „geschützt" ohne Angabe des Instruments.

| Sinn | Was es ist | Verbindlichkeit |
|---|---|---|
| **Charakterart** (pflanzensoziologisch) | Art mit Verbreitungsoptimum in einer Pflanzengesellschaft; „Gesellschaftstreue" nach Braun-Blanquet. Nicht ausschließlich dort, aber gebunden | wissenschaftliche Klassifikation, keine Rechtsfolge |
| **Kartier-Kennart** | Artenlisten der Biotoptyp-Kartierschlüssel. Dort sind dominante Arten und ökologische Zeigerartengruppen oft relevanter als Braun-Blanquet-Charakterarten | Grundlage für die Einstufung als gesetzlich geschützter Biotop nach § 30 BNatSchG und Landesrecht (Brandenburg: § 18 BbgNatSchAG) |
| **Förder-Kennart** | Feste, zählbare Liste — „mindestens N Arten auf der Fläche" — als Voraussetzung für Agrarumweltprämien | **bindend: daran hängt Geld** |

**Was eine Kennart-Angabe immer braucht:**

- **Welche Liste**, ausgeschrieben, nicht nur „Kennart". Die Listen sind
  **länderspezifisch** — was in einem Bundesland zählt, zählt im nächsten nicht.
- **Welcher Stand.** Förderlisten werden mit den Programmperioden novelliert.
- **Welche Schwelle**, wenn es eine gibt: die Zahl der geforderten Arten und die
  Bezugsfläche gehören zur Aussage, nicht die Artnennung allein.
- **Welcher Erfassungszeitpunkt.** Zeitraum und Frist gibt das Land vor; erhoben
  wird, wenn die Arten blühen und vor Mahd oder Beweidung — eine Art im August
  nicht zu finden, heißt nicht, dass sie fehlt.

**Was nie passieren darf:** aus dem Vorkommen einer Kennart folgern, dass eine
Fläche förderfähig ist oder einen Biotopstatus erfüllt. Das ist eine
Einzelbeobachtung, keine Kartierung — die Schwelle bezieht sich auf einen
Bestand, erhoben nach Verfahren: beim Biotop für das Verzeichnis der
Naturschutzbehörde (§ 30 Abs. 7 BNatSchG), bei der Öko-Regelung 5 vom Betrieb
selbst nach Landesverfahren (GAPDZV § 17 Abs. 3, Anlage 5 Nr. 5; Brandenburg
2026: Fotonachweis per profil-App bis 30. September, § 5 BbgGAPUV). Der
Artbeitrag stellt fest, dass die Art auf einer Liste steht; alles Weitere ist
Fachberatung.

**Aufbau:** die *Liste* ist ein Begriffs- und Verfahrenseintrag — was sie
auslöst, wie gezählt wird, wann erhoben. Die *Zugehörigkeit* (Art X steht auf
Liste Y) ist eine Verknüpfung und gehört zu den Statusangaben, mit derselben
Trennung von bindend und bewertend. Der Artbeitrag verlinkt auf die Liste,
statt ihre Regeln zu wiederholen.

## Begriffe einmal erklären, dann verlinken

Fachtexte scheitern selten am Fachbegriff selbst, sondern daran, dass er in
jedem Text neu und jedesmal etwas anders erklärt wird. Ein Glossar löst das:
**ein Begriff, ein Eintrag, überall verlinkt.**

- **Erste Nennung** bekommt eine Kurzglosse von einem Halbsatz plus Verweis:
  „auf nährstoffarmem Sand — geringe *nutzbare Feldkapazität*, siehe
  [[nutzbare-feldkapazitaet]]". Spätere Nennungen im selben Text stehen nackt.
- **Nie zweimal erklären.** Wer denselben Begriff in zwei Beiträgen ausführt,
  hat zwei Fassungen, die auseinanderlaufen — dieselbe Drift wie bei doppelt
  gepflegten Daten.
- **Wann ein Begriff einen Eintrag verdient:** wenn er wiederkehrt *und* wenn
  Nichtverstehen die Schlussfolgerung ändert. „Nutzbare Feldkapazität" ja —
  ohne sie liest man „Sandboden" als Beschreibung statt als Erklärung.
  „Blattrand" nein, das erklärt sich am Bild.
- **Ein fehlender Eintrag ist ein Auftrag, kein Hindernis.** Wenn beim
  Schreiben ein Begriff auftaucht, der noch keinen hat, ist das das Signal,
  ihn anzulegen — nicht, ihn im Fließtext auszubreiten.
- **Der Glossareintrag hat dieselbe Belegpflicht** wie alles andere. Eine
  Definition ohne Quelle ist eine Behauptung.

Wo das Glossar liegt, ist Sache des Projekts. Führt es eine dateibasierte
Wissensbasis mit `[[slug]]`-Verweisen, ist ein Eintrag je Begriff dort die
natürliche Form — dann ist das Glossar kein Extra, sondern dieselbe Sammlung
aus einem anderen Blickwinkel. Die Begriffstabelle in
`references/standortkunde.md` ist eine Startliste dafür, keine Ersatzlösung.

## Vor dem Abschluss prüfen

- [ ] Jede Sachaussage, jedes Merkmal, jede Statusangabe belegt
- [ ] Standortabschnitt sagt etwas, das der Fundbefund wirklich hergibt
- [ ] Merkmale sind diagnostisch, keine Morphologie-Halde
- [ ] Verwechslungsarten benannt, mit dem entscheidenden Merkmal
- [ ] Status: Instrument, Stufe, Bezugsraum, Stand — Sammelarten als *möglich*
- [ ] Kein präziser Fundort bei geschützten oder gefährdeten Arten
- [ ] Kein Abschnitt, der einer CC-BY-SA-Quelle in Satzbau und Reihenfolge
      folgt — Fakten übernehmen, Formulierung selbst, sonst zieht Share-alike
      auf den eigenen Text
- [ ] Unsichere Bestimmungen als unsicher dargestellt
- [ ] Jedes Bild mit Urheber, Lizenz und geschriebenem Alternativtext
- [ ] Kein Fachbegriff zweimal erklärt — beim ersten Mal Kurzglosse plus
      Verweis, danach nackt
- [ ] Nichts drin, was man nicht jemandem gegenüber vertreten könnte, der vor
      der Pflanze steht
