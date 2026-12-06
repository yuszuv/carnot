# Ideen

Einfälle und Befunde, die noch nicht entschieden oder gebaut sind. Jeder Eintrag hat ein Datum,
eine Überschrift und ein paar Sätze. Schreiben darf hier jeder, auch Claude, jederzeit.

Lebenslauf einer Idee: Eintrag hier → bei Gewicht in die [Landkarte](landkarte.md) → gebaut:
Eintrag im Changelog des Plugins und hier löschen → tragende Entscheidung: in
[entscheidungen.md](entscheidungen.md).

---

## 2026-12-05 Skill `betriebsprofil`
Ein Skill mit einem Fragebogen in Runden und einem Steckbrief als zweitem Ergebnis. Er liefert
die Eingaben, die die betriebsnahen Skills brauchen, damit deren Betriebsspezifika nicht im Skill
stehen. Ein vorhandener Aufnahmebogen für Naturschutzchecks dient als Inspiration; seine Inhalte
kommen nicht ins Repo. Teilprojekt 2 des Neustarts.

## 2026-12-05 Kartenbau-Skill einziehen
Der Skill für den Kartenbau (vermutlich `distill-map-style`) zieht nach dem Neustart ein, getrennt
von `kartengestaltung`. Teilprojekt 3.

## 2026-12-05 wiggum schreibt auch nach `docs/ideen.md`
`wiggum` soll Einfälle auch in die `docs/ideen.md` des aktuellen Repos schreiben können, wenn das
Repo so eine Datei hat, statt nur ins Projektgedächtnis oder ins Archiv.

## 2026-12-05 Kopien im Claude-Account mit carnot abgleichen
Skills liegen teils auch als Kopie im Claude-Account, mit abweichenden Versionen. Nach dem Einzug
je Skill prüfen, welche Fassung gilt, und die Kopien angleichen. Für `geodaten-quellen` siehe den Eintrag vom 2026-12-06.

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

## 2026-12-06 `geodaten-quellen` doppelt: Plugin und Claude-Account
Seit `feld@carnot` installiert ist, gibt es den Skill zweimal: `feld:geodaten-quellen` (Stand 0.2.0)
und `anthropic-skills:geodaten-quellen` (Kopie im Claude-Account). Beide triggern auf dieselben
Anfragen. Die beiden Fassungen sollen zusammengeführt werden: Der Account-Kopie fehlen die
Referenzen zu Arten, Datensatzsuche und Bahn, sie weicht aber auch in `SKILL.md`,
`banat-rumaenien.md`, `global-offen.md`, `naturschutz-schutzgebiete.md` und `weitere-themen.md`
ab und hat dort eigene Änderungen, die in carnot fehlen können. Erst zusammenführen, dann die
Account-Kopie durch den carnot-Stand ersetzen.
