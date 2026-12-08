# Ideen

Einfälle und Befunde, die noch nicht entschieden oder gebaut sind. Jeder Eintrag hat ein Datum,
eine Überschrift und ein paar Sätze. Schreiben darf hier jeder, auch Claude, jederzeit.

Lebenslauf einer Idee: Eintrag hier → bei Gewicht in die [Landkarte](landkarte.md) → gebaut:
Eintrag im Changelog des Plugins und hier löschen → tragende Entscheidung: in
[entscheidungen.md](entscheidungen.md).

---

## 2026-12-05 wiggum schreibt auch nach `docs/ideen.md`
`wiggum` soll Einfälle auch in die `docs/ideen.md` des aktuellen Repos schreiben können, wenn das
Repo so eine Datei hat, statt nur ins Projektgedächtnis oder ins Archiv.

## 2026-12-05 Kopien im Claude-Account mit carnot abgleichen
Skills liegen teils auch als Kopie im Claude-Account, mit abweichenden Versionen. Nach dem Einzug
je Skill prüfen, welche Fassung gilt, und die Kopie im Account löschen. Für `geodaten-quellen`
und `imhof` erledigt (2026-12-06). `bildlook` und `statistik-quellen` sind eingezogen; ihre
Account-Kopien sind noch zu löschen. Offen sind die betriebsnahen Account-Skills
(`agrarantrag-bb-gis`, `duengeberatung`, `braugerste-beratung`,
`bodenprobenverfahren-aufnehmen`, `feldbegehung`). Statt neue Kopien hochzuladen, kann claude.ai `carnot` als
Marketplace einbinden (Customize → Plugins → Add marketplace); in Claude Code kommt `feld` weiter
über den GitHub-Marketplace, nicht zusätzlich über den Account, sonst triggert alles doppelt.

## 2026-12-05 `wfs_to_gpkg.sh`: `-b` filtert nur
Die Option `-b` setzt nur einen Filter und schneidet nicht auf die Box zu. Features, die die Box
nur berühren, kommen vollständig mit. Zuschneiden geht mit `-clipdst`; entscheiden, ob `-b`
filtern oder schneiden soll, und die Hilfe entsprechend schreiben.

## 2026-12-05 `wfs_to_gpkg.sh`: doppeltes `?` und kein OAPIF
Enthält die URL schon eine Query, hängt das Skript ein zweites `?` an. OGC API Features (OAPIF)
wird nicht unterstützt, obwohl neuere Dienste nur noch das anbieten.

## 2026-12-05 `-update` ohne `-overwrite`/`-append` bricht beim zweiten Lauf ab
`wfs_to_gpkg.sh` und `to_web_geojson.sh` rufen `ogr2ogr` mit `-update`, aber ohne `-overwrite`
oder `-append`. Der zweite Lauf auf dieselbe Datei bricht deshalb ab. Eine der beiden Optionen
wählen, am besten steuerbar.

## 2026-12-05 `bbox_from_place.py`: `--lon/--lat` und fehlendes pyproj
`--lon/--lat` scheitert an der Pflichtgruppe der Argumente, obwohl es eine Alternative zum
Ortsnamen sein soll. Ohne `pyproj` endet das Skript mit Exit-Code 0, statt den Fehler zu melden.

## 2026-12-05 `make_qlr.py`: WMTS fehlt, URLs werden nicht kodiert
Das Skript kennt WMTS nicht und kodiert URLs nicht, sodass Sonderzeichen die QLR-Datei brechen
können.

## 2026-12-05 `to_web_geojson.sh`: falsche Ausgabe bei `--g3035`, Absturz bei `--gpkg`
Bei `--g3035` meldet das Skript immer „(EPSG:3035)“, auch wenn nicht danach gefragt war.
`--gpkg` ohne Argument endet mit „unbound variable“ statt mit einer Fehlermeldung.

## 2026-12-05 Voraussetzungen der Skripte stimmen nicht
Genannt wird `curl`, gebraucht wird es nicht. Es fehlen `python3`, `pyproj` und `jq`. Die
Voraussetzungen in den Skript-Köpfen und im Skill gegen den tatsächlichen Code prüfen.

## 2026-12-05 INSPIRE-Geoportal: widersprüchliche Angaben, zwei CSW-Pfade
Die Angaben zum INSPIRE-Geoportal widersprechen sich zwischen den Referenzen, und es sind zwei
CSW-Pfade genannt. Klären, welcher gilt, und nur einen nennen.

## 2026-12-05 Tote oder umgezogene Dienste
Der DOP20c-WMS liefert 404, LANIS ist umgezogen, und der BfN-WFS antwortet mit 500. URLs
prüfen und nachziehen oder den Eintrag streichen.

## 2026-12-05 `banat-rumaenien.md` ohne Lizenzhinweise
Die Referenz nennt die Quellen, aber nicht deren Lizenzen. Nach der Prüfliste in
[einzug.md](einzug.md) gehören Quellen und Lizenzen in den Skill.

## 2026-12-05 Veraltete Angaben prüfen
Die Angabe zu QGIS 4.2 ist veraltet. Die Angabe zu Art. 17 (FFH-Berichtsdaten) prüfen.

## 2026-12-05 Kürzel `app:np` und `natp` prüfen
Prüfen, ob `app:np` für Nationalpark und `natp` für Naturpark steht, oder ob die Zuordnung in
der Referenz vertauscht ist.

## 2026-12-05 INSPIRE-Hinweis und LANIS sind doppelt gepflegt
Beide stehen an mehr als einer Stelle der Referenzen und können auseinanderlaufen. An einer
Stelle führen und sonst darauf verweisen.

## 2026-12-06 `imhof`: `enhance.py` hält schwache Füllungen unter Schräglicht für Papier
Unter stark gekrümmtem Licht können Füllungen, die weniger als etwa 5 % dunkler als das Papier
sind, als Papier zählen; harte Schatten und Falzfelder werden nicht geglättet (so dokumentiert).
Idee: erkennen und warnen. Wichtig, weil blasse Flächenfarben sonst unbemerkt verschwinden.

## 2026-12-06 `imhof`: `measure.py stroke` liest Linien auf schmalem Tonband zu breit
Endet das Tonband 0,5 bis 3 px hinter der Linie, ist die Linie um 0,03 bis 0,2 mm zu breit
gemessen. Idee: das erste Plateau nach der Kante als Hintergrund nehmen. Außerdem setzt
`width_is_upper_bound` eine feste Schwelle von 6 px; ein Flag nach Kontrast wäre ehrlicher.
Wichtig, weil die Messung ±0,05 mm verspricht.

## 2026-12-06 `imhof`: `steps.py` stürzt bei Werten ab, die auf 0 runden
Werte, die auf 0 runden, ohne genau 0 zu sein, lassen `ratio_system` weiter abstürzen, und die
Hairline-Formulierung wird für jede Familie geschrieben. Wichtig bei sehr feinen Linien.

## 2026-12-06 `imhof`: `build_tokens.py` kennt nur Rollen mit Alias
Eine Rolle, deren `$value` ein Farbobjekt oder ein Hex-Literal ist, wird nicht unterstützt
(Traceback statt Meldung); `T.number` hat keine Tiefengrenze bei zyklischen Zahl-Aliasen.
Wichtig, weil Handarbeit an der `tokens.json` so ohne klare Fehlermeldung scheitert.

## 2026-12-06 `imhof`: `enhance.py` zählt sehr blasse Flächen als Papier
Flächen, deren Farbe relativ weniger als ΔE 0.035 vom Papier abweicht, zählen als Papier; das liegt
nahe an der dokumentierten ~5-%-Grenze. Wichtig, weil sehr blasse Füllungen sonst unbemerkt in der
Papiermaske landen und die Messung verschieben.

## 2026-12-06 `imhof`: `enhance.py` Tintenprüfung auf rein weißem Scan
Auf einem rein weißen Scan mit nur farbigem oder Haarlinien-Druck und mehr als 55 % blasser Fläche
kann die Tintenprüfung (zählt nur L < 0.6) auf die Flächenregel zurückfallen; `paper-mask.png`
ansehen. Wichtig, weil das Papier sonst falsch bestimmt wird, ohne dass eine Meldung kommt.

## 2026-12-06 `betonplatte` einziehen, wenn die Überarbeitung entschieden ist
Zurückgestellt im zweiten Einzug: Die laufende Überarbeitung (mehrere offene Branches) wird
gerade gesondert geprüft. Für carnot muss der Skill danach verallgemeinert werden: Das Muster-
projekt in fast jeder Phase, die Stack-Profile und das Lesbarkeitsprofil beziehen sich auf
eigene Projekte; die Test-Fixture ist das Glossar eines echten Projekts, und der Testaufbau
klont ein privates Repo. Skripte dürfen nicht unter `~/.claude/skills/betonplatte/` gesucht
werden, sondern relativ zum Skill-Ordner.

## 2026-12-06 Bodenschätzung in zwei Skills erklärt
`feldbotanik/references/standortkunde.md` und `regenerativer-ackerbau/SKILL.md` erklären die
Bodenschätzung (Bodenzahl, Ackerzahl) je für sich. Das widerspricht der eigenen Regel „einen
Begriff einmal erklären, dann verlinken". An einer Stelle führen und aus der anderen verweisen.

## 2026-12-06 `statistik-quellen`: Lizenzen und Stand prüfen
Für INS TEMPO-Online und den rumänischen Zensus 2021 sind keine Nutzungsbedingungen belegt
(`references/lizenzen.md`). Die Referenzen tragen „Verifikationsstand August 2026" und eigene
„Unbestätigt"-Abschnitte (REST-Pfade, Ratelimits, Kreis-Tabellencode für Hanf); bei Gelegenheit
nachprüfen.

## 2026-12-07 Ordnerstruktur für Betriebe
Bei Jan und bei den Betrieben fehlt eine gemeinsame Ordnerstruktur. `betriebsprofil` legt nur
`betriebsprofil.md` und `steckbrief.md` in den Betriebsordner und verweist auf Unterlagen relativ
dazu. Eine Vorgabe (wo Antrag, Bodenproben, Karten, Korrespondenz liegen) würde den lesenden
Skills die Suche ersparen. Eigenes Thema, nicht Teil des Skills.

## 2026-12-07 Zulieferung über eine claude.ai-Seite
Betriebe könnten Unterlagen (Antrags-ZIP, Befunde, Fotos) über eine claude.ai-Seite mit Upload
zuliefern, statt sie per Mail zu schicken. Die Profildatei bleibt die Schnittstelle; die Seite
würde nur Unterlagen sammeln. Offen: Konten der Betriebe, Diktat nur in manchen Browsern.

## 2026-12-07 `bodenprobenverfahren-aufnehmen`: Pipeline als Eingabe oder Teil des Skills
Der Account-Skill beschreibt im Kern genau eine Pipeline mit ihren Ordnern und Skriptnamen. Beim
Einzug (TP3) entscheiden: bleibt die Pipeline Eingabe (Ablage im Betriebsprofil, Abschnitt
Ablagen und Daten) oder wird sie verallgemeinert Teil des Skills?
Entschieden 2026-12-07: Die Pipeline bleibt Eingabe, siehe [entscheidungen.md](entscheidungen.md).

## 2026-12-07 `feldbegehung`: Lizenzzeile beim Einzug ersetzen
Das Frontmatter der Account-Fassung hat eine `license`-Zeile mit Firmen- und Personennamen. Beim
Einzug durch MIT ersetzen bzw. entfernen.
Erledigt 2026-12-07: Die Zeile ist entfernt; es gilt die MIT-Lizenz des Repos.

## 2026-12-07 Skill für Klimabilanz und Nachhaltigkeitscheck
Ein Skill, der das Betriebsprofil liest (Baustein Klima und Nachhaltigkeit, Anbausystem,
Tierhaltung, Moor) und daraus eine grobe Klimabilanz oder einen Nachhaltigkeitscheck macht, etwa
THG-Werte je Tonne für Abnehmer. Das Profil selbst rechnet bewusst keine Bilanz.

## 2026-12-07 Review der Skill-Integration
Wie greifen die vorhandenen und geplanten Skills ineinander? Fehlt ein Skill, ist etwas redundant
oder schlecht gelöst? Jan, „bei Gelegenheit“. Ergebnis hierher oder in die Landkarte.

## 2026-12-07 Agent `agrar-naturschutz-berater` einziehen oder ablösen
Ein allgemeiner Fach-Agent für regenerative Landwirtschaft, Naturschutz und Förderung liegt noch
privat. Er überschneidet sich mit `regenerativer-ackerbau`, `duengeberatung`, `feldbotanik` und
`betriebsprofil`, liest aber das Profil nicht und belegt nichts. Offen: als Agent nach `feld`
(dann mit Belegpflicht und Verweis auf die Skills) oder durch die Skills ablösen. Zurückgestellt.

## 2026-12-07 `geodaten-quellen`: geprüfte Befunde aus dem privaten Daten-Agenten übernehmen
Ein privater Agent für Datenanbindung hat Befunde gesammelt, die hier fehlen: WFS der
Einzellagen RLP (LWK, `weinlagen_recht`; GeoJSON-Ausgabe immer EPSG:4326 mit 6 Nachkommastellen,
dabei werden große Geometrien ungültig, GML in EPSG:25832 ist verlustfrei), keine offenen
Einzellagen für Hessen, DGM1 RLP per Metalink je Verbandsgemeinde und DGM1 Hessen (dl-de/zero),
Overpass (406 ohne User-Agent, 502 unter Last, Ausweich-Mirrors), JSON-Suche der Mapbender-
Geoportale RLP/Hessen, InfoFer oft nicht erreichbar und ohne offene Lizenz. Vor der Übernahme
erneut prüfen und ohne Projektbezug schreiben. Nach imhof (0.7.0), eigene Version. Der Agent
selbst wird nicht eingezogen.

## 2026-12-07 WikiVoyage und MediaWiki als Quelle
Reiseinhalte aus WikiVoyage: MediaWiki-API oder Dumps, Listings aus den Vorlagen
(see/do/eat/sleep), Koordinaten aus `{{geo}}`/`{{listing}}`, Verknüpfung über Wikidata-Q-IDs,
CC BY-SA mit Namensnennung. Passt als Referenz zu `geodaten-quellen` oder als eigener Skill.

## 2026-12-08 Skill `praesentation` für Decks und Vorträge
Pitch-Decks und Vorträge für Kundentermine, Workshops und Fachtagungen, im Slides-Typ (Export
.pptx/PDF). Titel als Aussage, Beleg als Bild (Assertion-Evidence), Zahlen nur mit Quelle, sonst
`[__]`, kundenfest. Standard schlank mit Belegliste, zuschaltbar ein Ablauf mit Freigabe am
Folienplan. Das Design-System kommt aus dem Projekt. Läuft in Claude Code und auf claude.ai.
Geplant für `werkbank`; Design in `wip/specs/2026-12-08-praesentation-design.md`.
