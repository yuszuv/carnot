# Landkarte

Zweck: festhalten, **welche Skills es geben soll**, wo ihre Grenzen verlaufen, wann sie
triggern und wie sie zusammenspielen, damit sich Scopes nicht vermischen und Trigger sich nicht
in die Quere kommen. Kein Bau-Dokument, sondern die Landkarte davor.

Wer wann hier schreibt: bei einer neuen Idee mit Gewicht oder bei einem Statuswechsel
(`geplant` → `vorhanden`). Lose Einfälle stehen zuerst in [ideen.md](ideen.md).

---

## Leitprinzip: nach Scope trennen, nicht nach Thema

Ein großer Allzweck-Skill triggert schlecht und lädt jedes Mal viel Kontext. Mehrere
**fokussierte** Skills komponieren besser; Claude nutzt sie automatisch zusammen. Deshalb
trennen wir.

**Der Trennschnitt-Test** — eine Frage entscheidet, wohin eine Anfrage gehört:

> *Gleiche **Quellen-Familie** und gleiche **Art von Ergebnis**?* → gleicher Skill.

- Ergebnis = **räumlicher Layer** (Quellen: WMS/WFS/OSM/Downloads) → `geodaten-quellen`
- Ergebnis = **Tabelle/Kennzahl** (Quellen: Statistikportale/APIs) → `statistik-quellen`
- Ergebnis = **Personen-/Archivdatensatz** (Quellen: Kirchenbücher, Ortssippenbücher, Archive) → `banat-recherche`
- Ergebnis = **fertiges Dokument aus vielen Quellen** → **Projekt**, das Skills orchestriert, kein eigener Daten-Skill

---

## Plugins

Die Plugins sind nach Publikum getrennt: Wer Landwirtschaft und Karten macht, bekommt keine
Entwickler-Skills mit.

- **`feld`**: Fach. Geodaten, Karten, Statistik, Agrar, Botanik, Recherche.
- **`atelier`**: Gestaltung von Karten und Bildern (imhof, kanevas, bildlook).
- **`werkbank`**: Arbeitsweise (Notizen, Commit-Serien aufräumen, Projektgrundlagen).

---

## Die Landkarte auf einen Blick

Status: `vorhanden` = liegt in carnot, `vorhanden (0.10)` = liegt in carnot und kam mit `atelier` 0.10.0 dazu,
`geplant` = steht auf der Liste und zieht per [Prüfliste](einzug.md) ein. `Projekt` = ein Ablauf, der Skills zieht, kein Skill.

| Skill / Projekt | Plugin | Status | Ergebnis-Typ und Kernquellen |
|---|---|---|---|
| **geodaten-quellen** | feld | vorhanden | räumliche Layer (GeoPackage/GeoJSON, QGIS/QField); BKG, LGB/Geobroker, DWD, BfN, EEA, OSM, Copernicus, GTFS/CFR, Natural Earth, Flaggen, CShapes, GEBCO … |
| **statistik-quellen** | feld | vorhanden | Tabellen/Zeitreihen, Join an Geometrie über den Gebietsschlüssel; Regionalstatistik.de, GENESIS, Agrarstatistik, historische Jahrbücher, INS Tempo (RO), Weltbank, UN WPP, FAOSTAT |
| **banat-recherche** | feld | geplant | Kultur-, Geschichts-, Personen- und Ortsdaten; Matricula, Ortssippenbücher, DVHH/banaterra, Staatsarchive, historische Volkszählungen |
| **kanevas** | atelier | vorhanden (0.10) | aus einer imhof-`tokens.json` (Format 1.0) und Daten eine Karte bauen: QGIS-Projekt mit Drucklayout, PDF und Testblatt oder MapLibre-Webkarte mit PMTiles; dazu Probedruck in Farbe und Grau, Symbolprüfung, Graustufenbericht und Andruckordner; Handarbeit in QGIS kommt als Vorschlag für den Stil zurück; die Legende zeigt für eine reine Beschriftungsklasse das Schriftmuster `Aa` statt eines Datenwerts; seit 0.11 dazu die Vorlagen Stadtplan mit Verzeichnis und Atlasserie, `make fetch`/`prepare` mit Processing-Modell, ein Tutorial (ungeprüft), Weitergabe als `.qlr`, Resource-Sharing-Sammlung und QField-Prüfung, Belege der Webkarte, tippecanoe, Halo je Medium und Knockout im Druck; seit 0.12 füllt der Stadtplan Seite 1 und meldet Abdeckung und unbeschriftete Namen |
| **imhof** | atelier | vorhanden | aus einer Kartenquelle ein eigenes Stilsystem (Design-Tokens) ableiten, getrennt von `kanevas`; Quellenarten: Fotos, Scans, Vektor-SVG/-PDF, QGIS-/MapLibre-Stile, Kataloge, Textbriefing, offene Daten; verblasste Farben werden aus Referenzen im Bild restauriert; Format 1.0 mit Graustufenprüfung, Weltprojektionen für den Ausschnitt; seit 0.10 eine Probe auf echten Daten mit kanevas (Stufe 6b) und eine kurze Übergabe an kanevas |
| **bildlook** | atelier | vorhanden | Bildmaterial und Illustration: ob ein Bild hilft und welches, Look, Format, Bildbriefing |
| **agrarantrag-bb-gis** | feld | vorhanden | Agrarantrag in Brandenburg mit GIS (Nutzungsnachweis, Feldblöcke, Landschaftselemente); betriebsspezifische Angaben kommen aus dem Betriebsprofil |
| **feldbegehung** | feld | vorhanden | Begehung vorbereiten und Daten mobil mit QField erfassen, vom Erfassungsschema bis zum Rücksync; liest das Betriebsprofil, wenn die Begehung auf einem Betrieb ist |
| **duengeberatung** | feld | vorhanden | Düngeberatung für landwirtschaftliche Betriebe, ökologisch und konventionell, Schwerpunkt leichte Böden und Brandenburger Landesrecht; Betriebsdaten kommen aus dem Betriebsprofil |
| **braugerste-beratung** | feld | vorhanden | Anbau, Qualität, Ernte und Lagerung von Braugerste, Schwerpunkt Öko-Anbau auf leichten Böden; Betriebsdaten und Abnehmer kommen aus dem Betriebsprofil |
| **bodenprobenverfahren-aufnehmen** | feld | vorhanden | ein neues Boden- oder Pflanzenanalyse-Verfahren in eine Bodenproben-Pipeline aufnehmen; Ablage und Betriebsdaten kommen aus dem Betriebsprofil |
| **betriebsprofil** | feld | vorhanden | Betriebsprofil und Steckbrief eines Betriebs, im Gespräch in Runden erhoben; das Profil im Betriebsordner ist die Eingabe der betriebsnahen Skills |
| **feldbotanik** | feld | vorhanden | redaktionelle Arbeit an Texten über wildwachsende Pflanzen, mit Belegpflicht und Statusangaben |
| **regenerativer-ackerbau** | feld | vorhanden | redaktionelle und fachliche Arbeit zu Ackerbau, Boden und regenerativer Landwirtschaft, mit Evidenzstufen |
| **nutzhanf** | feld | vorhanden | redaktionelle und fachliche Arbeit zu Nutzhanf als Kulturpflanze, ohne Konsum- und Heilaussagen |
| **betonplatte** | werkbank | geplant | Projektgrundlagen klären, bevor der erste Code-Prompt kommt; zurückgestellt, bis die offene Überarbeitung in hausrat entschieden ist |
| **wiggum** | werkbank | vorhanden | einen Einfall oder eine Notiz wortgetreu festhalten, bevor er verlorengeht |
| **rebase-refactor** | werkbank | vorhanden | eine Serie KI-generierter Commits Commit für Commit aufräumen |
| **praesentation** | werkbank | geplant | Pitch-Decks und Vorträge im Slides-Typ: Titel als Aussage, Beleg als Bild, Zahlen nur mit Quelle, kundenfest; Design-System des Projekts ist Eingabe |
| **(Projekt) rumänien-reiseführer** | — | Projekt | fertiger Reiseführer; nutzt mehrere Skills, **kein** Skill |

---

## Routing-Spickzettel (wenn Anfrage … → …)

- „Luftbild/Höhe/Grenze/Schutzgebiet/OSM/Bahn als Layer für …" → **geodaten-quellen**
- „Wo finde ich den Datensatz zu … (Katalog, INSPIRE-Nachfolge)" → **geodaten-quellen** (Discovery)
- „Verbreitung von Art X (Wildbiene, Bär …)" → **geodaten-quellen** (Arten/Biodiversität)
- „Anbaufläche/Einwohner/Betriebe pro Kreis, Zeitreihe, historisch" → **statistik-quellen**
- „Nutzhanf-Anbaufläche in den 90ern im Rhein-Lahn-Kreis" → **statistik-quellen** (+ ggf. historische Landnutzung aus geodaten-quellen)
- „Kirchenbuch/Ortssippenbuch/Familienforschung im Banat" → **banat-recherche**
- „Mach diese Karte im Stil von …" → **kanevas**; „Leite aus dieser Karte einen Stil ab" → **imhof**
- „Schreib einen Artbeitrag / Standorttext zu …" → **feldbotanik**; „Was bringt Direktsaat für den Humus?" → **regenerativer-ackerbau**; „Welche Hanfsorte darf ich anbauen?" → **nutzhanf**
- „Braucht diese Seite ein Bild?", „Schreib ein Bildbriefing" → **bildlook**; „Übernimm die Bildsprache dieser Vorlage für eine Karte" → **imhof**
- „Leg ein Profil für Betrieb X an", „Was fehlt noch über den Betrieb?", „Mach den Steckbrief neu" → **betriebsprofil**
- „Was fahren wir auf den Roggen?", „Dürfen wir den Kompost noch ausbringen?" → **duengeberatung**; „Das Protein der Gerste war zu hoch" → **braugerste-beratung**
- „Stimmt mein NN?", „Die Parzelle ragt über den Feldblock" → **agrarantrag-bb-gis**
- „Ich fahr morgen raus", „QField synct nicht" → **feldbegehung**
- „Die neuen Bodenproben sind da", „Der Parser findet die Werte nicht" → **bodenprobenverfahren-aufnehmen**
- „Merk dir: …" → **wiggum**; „Räum die Commits auf dem Branch auf" → **rebase-refactor**
- „Mach mir einen Reiseführer/ein Kapitel über …" → **Projekt**, das die Skills zieht

---

## Die Skills im Detail

### geodaten-quellen (vorhanden)

- **Scope:** freie Geodaten finden, beschaffen, aufbereiten, in QGIS/QField/Web einbinden.
- **NICHT:** Kartengestaltung (→ kanevas), Agrarantrag (→ agrarantrag-bb-gis), fachliche Datenbewertung, reine Statistik-Tabellen (→ statistik-quellen), Feldaufnahme mit QField (→ feldbegehung), Genealogie (→ banat-recherche).
- **Schwerpunkte:** Brandenburg, Rheinland-Pfalz (Loreley/Diethardt), Banat/Rumänien, global offene Daten; Katalog-/INSPIRE-Discovery, Arten/Biodiversität, Naturschutz, Humus/Boden-Kohlenstoff, Verkehr/Bahn.

### statistik-quellen (vorhanden)

- **Scope:** amtliche und historische **Statistik/Regionaldaten** als Tabellen/Zeitreihen finden und nach QGIS/Analyse bringen, inklusive **Join an Geometrie** über den Amtlichen Gemeindeschlüssel (AGS); Kreise und Gemeinden liefert `geodaten-quellen` (VG250).
- **NICHT:** Kartengestaltung (→ kanevas); die Geometrie selbst (→ geodaten-quellen); fachliche Interpretation.
- **Beispiel:** Nutzhanf-Anbau der 90er im Rhein-Lahn-Kreis (Anbaufläche ha/Kreis/Jahr).
- **Eigener Skill statt Referenz in geodaten-quellen**, weil Quellen und Werkzeuge (GENESIS-API, AGS-Joins) klar anders sind.

### banat-recherche (geplant)

- **Scope:** **Kultur**, Geschichte, Bevölkerung und **Genealogie** des Banats für *alle* Volksgruppen (Donauschwaben, Rumänen, Ungarn, Serben, Bulgaren, Roma, Juden …). Quellen finden, erschließen, einordnen.
- **NICHT:** Karten/Layer (→ geodaten-quellen liefert historische Karten); statistische Aggregatzahlen ohne Personenbezug (→ statistik-quellen); fachliche Bewertung.
- **Leitplanken, die in den Skill gehören:**
  - keine erfundenen „Fakten": Primär- und Sekundärquelle trennen, Unsicherheit kennzeichnen;
  - Nutzung nur zu Forschungszwecken, DSGVO-konform: lebende Personen aussparen oder anonymisieren, Sperrfristen beachten;
  - alle Volksgruppen gleichwertig behandeln, sensibler Umgang mit Vertreibung und Verfolgung;
  - Nutzungsrechte der Quellen (Matricula, Arcanum, Archive) respektieren.

### kanevas und imhof (vorhanden)

Zwei Skills, so trennt sie auch die Description von `imhof`:

- **kanevas:** eine Karte in einem **vorhandenen** Stil *bauen*: aus `tokens.json` und Daten ein QGIS-Projekt mit Drucklayout und PDF oder eine MapLibre-Webkarte, mit Prüfungen (Probedruck, Symbolprüfung, Graustufen). Alle Daten-Skills liefern zu, gestalten nicht. Der Name kommt über *canevas* von lateinisch *cannabis*: die Leinwand aus Hanf, auf der das Bild entsteht.
- **imhof:** aus einer Kartenquelle ein **neues** Stilsystem ableiten: eine `tokens.json` mit Herkunft je Wert, im Gespräch mit dem Nutzer zugeschnitten; daraus QGIS-Stilbibliothek, MapLibre-Farben, Typst-Tokens und ein Design-System-Artifact, dazu eine Übergabe an Claude Code, Claude Design oder Figma. Skripte (Python) messen Farben und Strichstärken aus Fotos und Scans und lesen sie aus Vektor-SVG/-PDF; verblasste Farben restauriert der Skill aus Referenzen im Bild, ohne die gemessenen Werte zu überschreiben. Der Name erinnert an den Kartographen Eduard Imhof; was der Skill tut, steht in seiner Description.

### feldbotanik, regenerativer-ackerbau, nutzhanf (vorhanden)

Drei Schreib-Skills mit einer Methode (Belegpflicht, Befund und Schluss trennen, jede Aussage
mit Geltungsbereich); das gemeinsame Dach steht in `plugins/feld/skills/_landwissen/README.md`.

- **Grenze feldbotanik / regenerativer-ackerbau:** der Zweck der Fläche. Sandtrockenrasen als
  Standort einer Art → feldbotanik; derselbe Sand unter Roggen → regenerativer-ackerbau.
- **nutzhanf:** Hanf als Kulturpflanze (Recht, Anbau, Verwertung); verwilderter Hanf ist ein
  Artbeitrag (feldbotanik), Anbauflächen als Zahl liefert statistik-quellen.
- **NICHT:** Düngeempfehlung für einen Betrieb (→ duengeberatung), eigene Laborbefunde
  (→ bodenprobenverfahren-aufnehmen), Layer (→ geodaten-quellen).

### (Projekt) rumänien-reiseführer

- **Kein Daten-Skill**, sondern ein Projekt/Ablauf, der komponiert: geodaten-quellen (Karten, Bahn/GTFS), banat-recherche (Geschichte), statistik-quellen (Kontextzahlen), kanevas und bildlook (Darstellung), dazu Web-Recherche und Schreiben.
- Höchstens später ein schlanker Format-Skill fürs Reiseführer-Layout (Aufbau, Ton, Kapitelraster). Das wäre ein *Schreib*-Skill, kein Daten-Skill.

---

## Betriebsnahe Skills

`agrarantrag-bb-gis`, `duengeberatung`, `braugerste-beratung` und `bodenprobenverfahren-aufnehmen`
arbeiten mit den Daten eines konkreten Betriebs; `feldbegehung` liest das Profil, wenn die Begehung
auf einem Betrieb stattfindet. In carnot stehen sie nur in allgemeiner Form:
Betriebsspezifika (Flächen, Böden, Abnehmer, Ablageorte) sind **Eingaben** und kommen aus dem
Betriebsprofil (`betriebsprofil`), nicht aus dem Skill. Die Begründung steht in
[entscheidungen.md](entscheidungen.md).

Das Profil liegt als `betriebsprofil.md` im Arbeitsordner des Betriebs, dem Ordner, in dem Claude
Code gestartet wird; daneben der Steckbrief `steckbrief.md`. Es hat feste Abschnitte (Kern 1–8 und
Bausteine), je Abschnitt mit Stand und Quelle. Ein lesender Skill nennt in einem Abschnitt
`## Betriebsprofil` die Abschnitte, die er liest, und schreibt das Profil nicht selbst; fehlt das
Profil, fragt er nach dem Ort oder bietet `betriebsprofil` an. Welcher Skill welches Feld liest,
steht in `plugins/feld/skills/betriebsprofil/references/profil-vorlage.md`.

Abgrenzung der Nachbarn:

- **betriebsprofil:** erhebt und pflegt die Betriebsdaten, berät nicht. Düngeempfehlung, Antrag und Fachtexte machen die lesenden Skills.
- **agrarantrag-bb-gis:** Antrag, Nutzungsnachweis, Feldblock-Prüfung. geodaten-quellen liefert dort höchstens Referenz-Geometrien.
- **feldbegehung:** Aufnahme im Feld mit QField. geodaten-quellen stellt die Layer *für* die Begehung bereit.
- **duengeberatung / braugerste-beratung:** fachliche Bewertung und Empfehlung. Daten-Skills liefern Zahlen und Layer, bewerten nicht.
- **bodenprobenverfahren-aufnehmen:** die Verarbeitung eigener Laborbefunde. Humus-/Boden-*Quellen* sind geodaten-quellen; Düngeempfehlungen sind duengeberatung.
- **bildlook:** Bild und Illustration. Das Reiseführer-Projekt zieht es bei Bedarf.

---

## Komposition: wie die Skills zusammenspielen

- **Nutzhanf-Karte:** statistik-quellen (ha/Kreis/Jahr) → geodaten-quellen (Kreis-Geometrie) → kanevas (Choroplethen-Look).
- **Wildbienen-/Bären-Karte:** geodaten-quellen (GBIF-Punkte + Habitat) → kanevas.
- **Beratung eines Betriebs:** betriebsprofil (Profil und Steckbrief) → duengeberatung, braugerste-beratung, nutzhanf oder agrarantrag-bb-gis lesen das Profil.
- **Reiseführer-Kapitel „Banat":** banat-recherche (Geschichte/Orte) + geodaten-quellen (Karte, Bahn) + statistik-quellen (Bevölkerung damals/heute) + bildlook (Illustration) → Schreiben.

Getrennte Skills sind **keine** Zersplitterung: genau diese Zusammenarbeit ist der Gewinn.

---

## Trigger-Disziplin

- Jede Description nennt **Ergebnis-Typ und Kernquellen** und eine klare **NICHT-für**-Liste mit Verweis auf den zuständigen Nachbar-Skill. Verwiesen wird nur auf Skills, die es in carnot gibt oder die hier als geplant stehen.
- Reibungspunkte, auf die zu achten ist:
  - „Bevölkerung im Banat": Aggregatzahl (statistik-quellen) oder konkrete Familie (banat-recherche). Die Descriptions müssen das trennen.
  - „Humus": Geodaten-*Quelle* (geodaten-quellen), eigene Laborbefunde (bodenprobenverfahren-aufnehmen) oder Düngeempfehlung (duengeberatung).
  - „historische Karte" → geodaten-quellen; „historisches Kirchenbuch" → banat-recherche.
- Die `description` darf höchstens 1024 Bytes lang sein (Grenze der Agent-Skills-Spezifikation). Knapp und keyword-dicht halten.
