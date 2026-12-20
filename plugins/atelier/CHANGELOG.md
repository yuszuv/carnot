# Changelog

Was sich wann geändert hat. Das *Warum* steht in [docs/entscheidungen.md](../../docs/entscheidungen.md).
Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach
[SemVer](https://semver.org/lang/de/) und gelten für das Plugin `atelier`.

Faustregel: Jede Änderung, die bei Nutzern ankommen soll, hebt die Version in
`plugins/atelier/.claude-plugin/plugin.json` und bekommt hier einen Eintrag.

## [Unreleased]

## [0.12.0] - 2026-12-20

### Added
- **kanevas, Stadtplan:** Die Karte auf Seite 1 wächst um ihre Mitte, im selben Maßstab, auf den Kartenkasten
  (267 × 180 mm auf A4 quer); `project.extent` ist das Mindestgebiet, `FILL_PAGE = False` in `build_project.py` schaltet
  das Wachsen ab. Stufe 1 schreibt `extent grown to the map box …`.
- **kanevas, Stadtplan, Abdeckung:** Endet die Datenabdeckung innerhalb des Rahmens, steht eine Zeile im Log und in
  `export.log`, die den Rahmen und die Seiten mit ihren Millimetern nennt (`data ends inside the frame [xmin, ymin, xmax,
  ymax]: left … mm, …: fetch and prepare for the frame`); nie ein Stopp.
- **kanevas, Stadtplan, unbeschriftete Namen:** Stufe 4 nennt die Verzeichnisnamen, die die Karte nicht beschriftet
  (`not labelled on the map: <Name> (<Layer>), …`), ebenfalls als Logzeile ohne Stopp. `add_index` hält seine Quellen in
  der Layout-Notiz `kanevas/index` fest.
- **kanevas, Tutorial:** `make tutorial PUBLIC=1` setzt das Verzeichnis des Stadtplans aus den Layern mit `use: any`
  neu; Seite 2 (`stage-4_2.png`) steht damit im öffentlichen Tutorial (Kapitel 4b), ohne Namen privater Layer. Ein
  `make tutorial` ohne `PUBLIC=1` kopiert eine spätere Seite (`stages/4_2.png`), wenn ein Kapitel sie verlinkt; mit
  `PUBLIC=1` fällt eine spätere Seite in `tutorial/img/` weg, die kein Kapitel mehr verlinkt
  (`stage-4_2.png: removed, no chapter links it`), damit keine Kopie mit privaten Layern liegen bleibt. Hat das Layout
  die Notiz `kanevas/index` nicht (gebaut vor 0.12), gibt es mit `PUBLIC=1`, einem Layer mit `use` ungleich `any` und
  einem Kapitel, das Seite 2 verlinkt, für Seite 2 `error: stage-4_2.png: not rendered: the index has no record, build
  stage 4 again` und Exit 1; Seite 1 wird gerendert.

### Changed
- **Verhalten geändert:** `grid_index.grid_for` rundet eine halbe Zelle auf (`math.floor(x + 0.5)`), nicht mehr zur
  geraden Zahl wie Pythons `round`: Ist eine Kante der Karte genau 2,5, 4,5, 6,5, … Zellen lang, bekommt sie eine
  Spalte oder Zeile mehr. Der volle Kartenkasten des Stadtplans auf A4 quer hat damit 7 × 5 statt
  7 × 4 Zellen (180 mm in Zellen von 40 mm), gewachsen wie aus einem Rahmen von `make frame SHEET=267x180`. Die Blätter
  der Atlas-Vorlage bleiben, wie sie waren (A4 quer 6 × 3, A4 hoch 4 × 6).
- Die Tutorial-Kapitel bleiben englisch; schreibt jemand in einer anderen Sprache, sagt Claude das und antwortet in
  dessen Sprache.
- Das Eval `town-plan-from-mini` erwartet das gewachsene Gitter (7 × 5) und die genannten Befunde (neuer Prüfer 07).

### Fixed
- Der Wortlaut zu `SHEET` in *sheet-inset* stimmt: `SHEET` von `make frame` ist der Kartenrahmen, nicht das Blatt
  (Makefile, README, `references/tools.md`, Hilfetext von `frame_gate.py --sheet`). Gestoppt wird bei einem Rahmen größer
  als 287 × 200 mm auf A4 quer.

### Noch nicht
- Das Tutorial bleibt **ungeprüft** (siehe 0.11).

### Für bestehende Projekte
Ein Stadtplan aus 0.11 baut weiter wie bisher. Er läuft mit den Skripten des kanevas, der ihn angelegt hat
(`SKILL_SCRIPTS` in `build_project.py`, `KANEVAS_SCRIPTS` im Makefile); was 0.12 in den Skripten ändert (Gitter, Notiz
`kanevas/index`, öffentliches Tutorial), bekommt er erst, wenn beide auf die Skripte von 0.12 zeigen (README des
Projekts, *When kanevas moves*).

- **Wachsen, Abdeckung, unbeschriftete Namen** stehen im Projektcode. `build_project.py` aus `templates/town-plan/` lässt
  sich nicht einfach kopieren: Die Vorlage hat Platzhalter (`{{name}}`, `{{format}}`, `{{skill_scripts}}` …), und die
  eigenen Konstanten gingen verloren. Entweder das Projekt in einem neuen Ordner anlegen (`scaffold.py --template
  town-plan`) und die eigenen Konstanten hinübertragen, oder aus der Vorlage `FILL_PAGE`, `map_box_mm`, `grown_extent`,
  `frame_gaps_mm`, `data_extent`, `plain`, `extent_text` und die neuen Zeilen von `stage1` und `stage4` übernehmen.
  Ohne die neue Stufe 4 gibt es keine Zeile `not labelled on the map: …`.
- **Seite 2 im öffentlichen Tutorial:** Kapitel 4b aus 0.11 verlinkt `stage-4_2.png` nicht; ohne den Link gibt es weder
  Seite 2 noch eine Fehlerzeile. Wer sie will, kopiert aus `04b-grid-and-index.md` der Vorlage den Bildlink und die
  Füllstelle darunter ins Kapitel des Projekts, stellt die Skripte auf 0.12 und baut `make stage4`, das die Notiz
  `kanevas/index` schreibt. Mit Link, aber ohne neue Stufe 4 meldet `make tutorial PUBLIC=1`
  `error: stage-4_2.png: not rendered: the index has no record, build stage 4 again`.
- **Gitter:** Mit den Skripten von 0.12 kann das Gitter beim nächsten Bau eine Spalte oder Zeile mehr haben (siehe
  *Changed*); die Felder im Verzeichnis ändern sich dann mit.

## [0.11.0] - 2026-12-17

### Added
- **kanevas, zwei neue Vorlagen** (Abwandlungen von *sheet-inset*, mit eigenem `build_project.py`):
  - *town-plan* (Stadtplan mit Verzeichnis): ein Gitter aus Buchstaben und Zahlen (Layout-Items, kein
    `QgsLayoutItemMapGrid`) und ein Straßenverzeichnis nach DIN 5007-1 (Umlaute und Diakritika ohne Gewicht, `ß` als
    `ss`), das über so viele Seiten fließt wie nötig. Ein Name, der breiter ist als eine Spalte, ist ein Fehler mit
    Fehlbedarf in mm; nie wird abgeschnitten. Gitter und Verzeichnis liegen in `grid_index.py`.
  - *atlas* (Atlasserie): drei Layouts, nämlich Übersicht mit Blattschnitt und Seitenzahlen, die Blätter mit den
    Nummern der Nachbarblätter an den Rändern und das Register (Name, Seite, Feld). Der Export schreibt drei PDFs und
    mit `pdfunite` zusätzlich eine zusammengefügte; ohne `pdfunite` steht `not checked: pdfunite missing`.
- **kanevas, Daten:**
  - `make fetch` und `make prepare` (`run_steps.py`, `LAYER=<id>` für einen Layer) führen die Schritte aus
    `data-sources.yaml` aus. `prepare` ist Shell-Text oder ein Processing-Modell; das Modell
    `models/prepare_layer.model3` (umprojizieren, zuschneiden, filtern, vereinfachen) liegt in jedem neuen Projekt, ein
    Modell ersetzt den Layer erst nach Erfolg, und nach jedem Schritt läuft die Mindestzahl.
  - Der optionale Layer-Schlüssel `use` (`any`, `private`, `non-commercial`) macht Nutzungsgrenzen maschinenlesbar.
- **kanevas, Tutorial:** `make tutorial` schreibt je Druckprojekt ein Kapitel je Bauschritt mit seinem Bild, dazu
  Handarbeit, Modelle und Weitergabe (`tutorial.py`). Mit `--public` werden die Bilder ohne Layer mit `use` ungleich
  `any` neu gerendert (samt Legendeneintrag und Gutschrift); ohne QGIS steht `not rendered without QGIS`. Das Tutorial
  ist englisch und trägt in jedem Kapitel den Vermerk *Unchecked* (siehe *Noch nicht*).
- **kanevas, Weitergabe** (`handover.py`, `make handover`): je Legendengruppe eine `.qlr` mit den Daten daneben, eine
  Sammlung für das QGIS-Plugin Resource Sharing mit dem Urteil `publish: allowed`, `ask` oder `no` (Rechte der Quelle,
  Schriftlizenz) und eine Prüfung auf QField, die zu `feldbegehung` weiterführt. Mit `--public` fehlt ein Layer mit
  `use` ungleich `any` im Paket und wird genannt.
- **kanevas, Windows:** `find_qgis_python` findet QGIS und seine Python auch unter Windows (OSGeo4W, `python-qgis(-ltr).bat`,
  `Program Files\QGIS *`), ohne dass `KANEVAS_QGIS_PYTHON` gesetzt sein muss. Getestet wird nur mit gefälschtem
  Dateisystem auf Linux, nicht auf einem Windows-Rechner.
- **kanevas, Belege der Webkarte** (`web_evidence.py`, `make evidence`): Screenshots in Chromium (headless) bei
  kleinstem, mittlerem und größtem Zoom, mit Prüfung auf ein gezeichnetes Bild, und `evidence/evidence.md`. Der Viewer
  hat dafür `hash: true`. Chromium läuft mit `HOME` und den XDG-Ordnern in einem Wegwerfprofil.
- **kanevas, tippecanoe:** Ist `tippecanoe` installiert, baut `build_tiles.py` die Kacheln damit (`--engine
  auto|gdal|tippecanoe`, Standard `auto`), mit `-r1`, damit bei kleinen Zoomstufen kein Punkt wegfällt.
  `TIPPECANOE_FLAGS` im Projekt ist die Stelle für `--drop-*`; ohne sie ist eine zu große Kachel ein Fehler.
- **kanevas, Halo je Medium und Knockout im Druck:** `role.text.halo` nennt in `$extensions["de.sternprodukt"].media`
  die Medien `print` und `screen` (fehlt es, gilt beides, also das Verhalten von 0.10). QGIS ist `print`, MapLibre
  `screen`. Ein Typografie-Token mit `knockout: true` stellt seine Beschriftung in QGIS frei (Textmaske von 0,4 mm
  über Selective Masking) gegen Linien, Schraffuren, Muster und SVG-Füllungen; Vollflächen und der eigene Layer der
  Beschriftung werden nie maskiert. Die Masken stehen in der QML, die Layer in `<name>.qgz` haben dafür feste IDs
  (`<id>_<uuid5>`).
- **imhof:** `build_tokens.py --check` prüft `media` (nicht leere Liste ohne Doppel aus `print` und `screen`) und
  `knockout` (bool); `references/tokens-format.md` beschreibt beide Felder. `references/probe.md` kennt Stadtplan und Atlas
  und sagt, wie ein Befund zu Halo und Knockout aussieht.
- Neues Eval `town-plan-from-mini` für kanevas.

### Changed
- **Verhalten geändert:** Text am Kartenrand hat nie einen Halo: Legende, Maßstabsleiste, Gutschrift, Gitter-Beschriftung,
  Verzeichnis und Seitenzahl. Ein Halo im Kartenrand, den 0.10 gebaut hat, verschwindet beim nächsten Bau.
- `data-sources.yaml` kennt `use` je Layer (siehe oben) und für `prepare` auch ein Modell.
- Der Testbogen prüft jede Produktseite eines mehrseitigen Layouts (Schriften eingebettet, Seiten gezählt), nicht nur
  die erste.
- Die Kartenregel (`map-style.md`) schreibt `scaffold.py` zusätzlich in den Kartenordner, wenn die Tokens in einem
  Ordner `design/` liegen; eine vorhandene Datei bleibt (`kept … (exists)`).
- kanevas startet die Kinder von QGIS mit `TMPDIR`, `TMP` und `TEMP` im Wegwerfprofil des Laufs, damit auch Qts
  Temp-Ordner mit ihm verschwinden. Das Profil wird auch bei SIGTERM und SIGHUP entfernt.
- Die `qgis_process`-Läufe der Modelle nehmen ihre Parameter über stdin und ein Wegwerfprofil; ein Shell-Schritt läuft
  mit `bash -e` und hält beim ersten Fehler.
- imhof: Die Vorlage `data-sources.yaml` der Übergabe beschreibt `use` und das Modell für `prepare`.

### Fixed
- Fehler beim Schreiben (`frame_gate.py`, `greyscale_report.py`, `andruck.py`, `run_steps.py` und weitere) kommen als
  Fehlerzeile mit Exit 1, nicht als Traceback; ein Commit ohne Betreff stoppt den Andruckordner nicht mehr.
- Ein `fetch` oder `prepare` aus einer Zahl oder einer Liste fällt in der Prüfung auf; ein Modellparameter, der wie
  die Ausgabe des Modells heißt oder von YAML als Datum gelesen wird, wird abgelehnt.
- Ein QField-Layer außerhalb des Projektordners wird mit Anleitung gemeldet, `file://`- und `/vsi`-Pfade werden dabei
  erkannt.

### Noch nicht
- Die Vorlagen *Weltkarte mit Rand-Tafel* und *schematisch* entstehen in den Probeläufen (#6).
- Das Tutorial ist **ungeprüft**: Seine QGIS-Menüpfade (4.4, englische Oberfläche) sind noch nicht nachgeklickt, jedes
  Kapitel sagt es. Der Vermerk fällt, wenn jemand sie durchgegangen ist. Es ist englisch.
- Das öffentliche Tutorial eines Stadtplans zeigt nur Seite 1; Seite 2 würde das Verzeichnis privater Layer zeigen.
  Die Kapitel 4 und 5 fragen deshalb nach Elementen von Seite 2, die das Bild nicht zeigt.
- Windows ist nur mit gefälschtem Dateisystem getestet, nicht auf einem Windows-Rechner.

### Für bestehende Projekte
Projekte aus 0.10 bauen weiter. Sie bekommen Modell, Tutorial und die Targets `fetch`, `prepare`, `tutorial`,
`handover` und `evidence` nur bei einem neuen Gerüst; wer sie in einem bestehenden Projekt will, kopiert `models/` und
die Makefile-Targets aus dem Skill. Ein Halo im Kartenrand verschwindet beim nächsten Bau. Ein Knockout braucht die
neuen Layer-IDs und wirkt erst nach einem Neubau; in `meine-<name>.qgz` gilt er, solange die Layer ihre IDs behalten:
Ein Stil, der in ein anderes Projekt geladen wird (auch eine `.qlr`), bekommt von QGIS neue IDs, und die Masken zeigen
ins Leere (kein Knockout, kein Fehler).

## [0.10.0] - 2026-12-15

### Added
- **kanevas (neu):** ein Skill, der aus einer imhof-`tokens.json` (Format 1.0) und Daten eine Karte baut. Der
  Arbeitstitel war `kartengestaltung`; die Entscheidung zum Namen steht in `docs/entscheidungen.md`.
  - Bau: `build_assets.py` (QGIS-Stilbibliothek, Layerstile mit Feldvertrag, sichtbarer Sammelklasse und
    Graustufenzwilling, Palette, Projektvariablen, MapLibre-Stil und Sprite, Typst-Tokens, Schriftenliste),
    `qgis_run.py` (QGIS und seine Python finden, Start in einem Wegwerfprofil) und `scaffold.py` (Projektordner aus
    einer Vorlage, mit `data-sources.yaml` und der Kartenregel `map-style.md`).
  - Zwei Produktvorlagen: *sheet-inset* (Druckblatt mit Nebenkarte in fünf Bauschritten, auch als Atlasreihe mit
    Blattraster und Seitenzahlen) und *web-map* (PMTiles, Glyphen, Sprite, ein kleiner lokaler Server mit
    Bereichsanfragen und ein Viewer).
  - Prüfungen: Mindestzahlen je Datenschritt (`check_floors.py`), Rahmen aus Passpunkten (`frame_gate.py`), Testblatt
    mit Kontrollbalken, Strichproben und Graustufenseite, im PDF gemessen (`testsheet.py`), Symbolprüfung in einem
    frischen Profil (`check_symbols.py`), Graustufenbericht auf den echten Daten (`greyscale_report.py`) und ein
    Andruckordner, der Commits nebeneinander rendert und die Änderungen rot zeigt (`andruck.py`).
  - Handarbeit bleibt Handarbeit: Der Bau schreibt `<name>.qgz`, der Nutzer arbeitet in `meine-<name>.qgz`, das kein
    Skript schreibt. Farben und Breiten sind Projektvariablen (`tok_…`); `tokens_diff.py` macht aus Änderungen von
    Hand Vorschläge für den Stil.
  - Referenzen (`workflow.md`, `build-rules.md`, `tools.md`, `probe.md`, `qgis-goodies.md`, `windows.md`) und zwei
    Evals (`sheet-from-mini`, `legacy-tokens`).
  - Die Legendenzeile einer reinen Beschriftungsklasse zeigt das Schriftmuster `Aa` im Label-Stil und daneben den
    Klassennamen, keinen Datenwert.
  - `build_glyphs.py` legt die Lizenzdatei der Schrift neben die Glyphen, je Kopie benannt; findet sich keine,
    steht eine Zeile `not checked: licence of …` im Bericht.
  - `KANEVAS_SCRIPTS` überschreibt den Skillpfad, der in ein Projekt gebacken wurde. Nach einem Plugin-Update zeigt
    der gebackene Pfad sonst auf eine alte Version; die Makefiles setzen den Tokens-Pfad in Anführungszeichen.
  - `scaffold.py --format` und `--scale` für die Probe, wenn der Brief Format oder Maßstab offen lässt.
- imhof: `pattern`-Ebenen und `special`-Symbole kommen jetzt auch in die QGIS-Stilbibliothek, und
  `maplibre-sizes.json` hält die MapLibre-Größen aus der Zoomregel.
- imhof Stufe 6b (Probe): Vor der Übergabe baut kanevas ein kleines Stück echter Daten, je Produkt; Befunde zum Stil
  gehen als Rückfrage zurück in die Zuschnittsrunden (`references/probe.md`). Ohne kanevas bleibt es bei Specimens und
  Showcase.
- imhof Übergabe: eine kurze Übergabe an kanevas (`assets/handover/kanevas-kickoff.md`) für ein Produkt, das kanevas
  baut; die lange Fassung für Claude Code bleibt für alles andere.
- Gemeinsame Module: `tokens_io.py`, `map_assets.py` und `colorspace.py` liegen byte-gleich in imhof und kanevas, ebenso
  die beiden Vorlagen; der Test im Repo-Wurzelordner (`tests/test_shared_copies.py`) prüft das, `make test` ruft ihn auf.

### Changed
- **Verhalten geändert:** Eine `pattern`-Ebene in einem Punktsymbol ist jetzt ein Fehler in `build_tokens.py --check`
  (vorher wurde sie als Kreis gezeichnet). Bestehende Dateien im Format 1.0 können dadurch rot werden; die Ebene
  gehört in ein Flächensymbol, in ein Punktsymbol gehören Marker.
- **Verhalten geändert:** Das Tor von Stufe 0 in kanevas lehnt ein Symbol von gebrochener Gestalt ab, wie es `--check`
  in imhof tut; beide nutzen dieselbe Formprüfung.
- imhof: `build_tokens.py` liest und schreibt über `tokens_io.py` und `map_assets.py` (Umbau, keine neue Funktion).
- kanevas: npx holt nur noch festgelegte Versionen (`@maplibre/maplibre-gl-style-spec@27.4.0`,
  `fontnik@0.7.7`), und der Skill fragt vor dem ersten Abruf nach, wie vor `make vendor`.
- kanevas: Die Halo-Rolle (`role.text.halo`) wirkt als Puffer auf jedem Text, im Druck wie am Bildschirm; die Texte
  sagen jetzt, was der Code tut.

### Fixed
- imhof, Rückstand aus 0.9: SVG-Werte werden nach dem Einsetzen der Parameter geprüft; ein nicht geschlossener
  Fence wird gemeldet; leere oder unbegrenzte Spezialzeichnungen werden als Platzhalter gezeichnet; ein Punktsymbol
  mit Ebenen, die keine Marker sind, wird gemeldet; die Sätze zur Migration und zur Ausnahme der Quellenzeile sind
  enger gefasst.
- kanevas: Die Hauptkarte folgt dem Thema `print`, ein altes PDF bleibt bei abgelehnten Exporten nicht in `export/`
  liegen; der Server der Webkarte ignoriert übergroße Bereiche und lehnt fremde Hosts und Punktdateien ab; Daten- und
  Bildpfade bleiben im Checkout, Commits werden mit dem Filter `data` entpackt; `pmtiles.js` kommt mit seiner
  Lizenz; QGIS-Starts unter Last bekommen mehr Zeit.

### Noch nicht
- Übergabepakete (`.qlr`, QGIS Resource Sharing, QField) und das Tutorial je Bauschritt kommen mit 0.11 (#11), ebenso
  der Halo je Medium und das Knockout im Druck.
- Die Vorlagen *Stadtplan mit Register*, *Weltkarte mit Seitenleiste* und *Schema*, Processing-Modelle und die
  automatische Suche nach QGIS unter Windows.

### Für bestehende Projekte
Bestehende Projekte bauen weiter mit ihrer Kopie von `build_tokens.py`. Wer aus 0.10.0 kopiert, braucht zusätzlich
`tokens_io.py`, `map_assets.py` und `colorspace.py` in `tools/`. Der Umstieg auf kanevas geht über `scaffold.py` in
einem neuen Ordner und dann über das Übernehmen der Daten. Ein Kompatibilitätspfad im Code entfällt.

## [0.9.0] - 2026-12-14

### Added
- imhof Format 1.0: `formatVersion` in `$extensions["de.sternprodukt"]` (bekannt ist genau `"1.0"`),
  Pflichtfelder je Symbol (`group`, `order`), Vertragsfelder (`widthMeaning`, `tailoring.brief.products`,
  `content`, `print`, `screen.zoom`, Regeln unter `$extensions`) und zwei neue Ebenen: `pattern` für
  Flächenmuster und `form: special` mit eigener SVG-Zeichnung und Größe. Beschrieben in
  `references/tokens-format.md`, Abschnitt *Changes from 0.x*.
- imhof `build_tokens.py --check` prüft die neuen Felder: Produkte, Inhaltsklassen, Druck, Zoomregel,
  das Ebenenschema (Art und Pflichtschlüssel einer Ebene, mit Pfad in der Meldung) und die Graustufen
  (Tönung mit Bedeutung höchstens Luma 0,88, berührende Flächen mindestens 0,05 auseinander, Linienklassen
  nur als Hinweis). `report.md` nennt das Format unter der Überschrift.
- imhof `build_specimens.py`: eine Karte je Legendengruppe (`D01_<Gruppe>` …) mit Kapitelpräfix für
  alle Karten, Muster-Ebenen und Spezialsymbole in den Karten, jede `preview.html` höchstens 256 KB (große
  Gruppenkarten kommen in Teilen), `--readme` füllt Tabellen zwischen `<!-- gen:NAME -->`-Markern,
  `--single-page` setzt die Fußzeile mit der Quellenzeile aus `source.rights`.
  SVG-Kacheln und -Symbole werden über eine Allowlist auf dem geparsten Baum eingebettet.
- imhof `frame_fit.py --world`: Weltprojektionen (auch Winkel-Tripel ohne Umkehrung in PROJ: das Zentrum
  kommt in Projektionsmetern, `centre_lonlat` ist `null`) und Passpunkte aus einer CSV (auch mit BOM).
- imhof `measure.py` mit drei Messmodi: `width` (ein Profil quer über einen Strich, Integral und
  Halbwertsbreite), `streets` (Straßenbreiten über die Mittellinie, ohne Kreuzungen und Enden) und `ruler`
  (Pixel je Millimeter aus der Teilung eines fotografierten Lineals).
- imhof Workflow: SKILL.md und die Referenzen schreiben Format 1.0 mit und führen durch die Migration
  (*Migrating a project*); die Quellenzeile für offene Daten, je Produkt eigene Felder, Maßstabsleiste,
  Rechte und Design-System-Ordner sind festgelegt; neben jedem Rohformat liegt eine `.txt`-Zwillingsdatei.
- imhof Eval `evals/format-migration`: eine erfundene 0.x-Datei wird nach *Migrating a project* auf
  Format 1.0 gebracht.

### Changed
- **Migration von 0.8:**
  - `build_specimens.py --size-family` ist jetzt standardmäßig `dimensions` (vorher `printsize`), damit der
    Schlüssel nicht mit `printSize`, der pt-Größe einer Schriftrolle, verwechselt wird. Wer den alten
    Schlüssel braucht, übergibt `--size-family printsize`.
  - Die Karten tragen Kapitelpräfixe: aus `Palette`, `Roles`, `LineSymbols`, `AreaSymbols`, `PointSymbols`,
    `TypeRoles`, `Legend` und `SourceReference` werden `B0_Palette`, `B1_Roles`, `C0_TypeRoles`,
    `D01_<Gruppe>` …, `E0_Legend` und `F0_SourceReference`. Ein neuer Lauf in einem bestehenden
    Design-System-Ordner entfernt die alten Karten, die das Skript geschrieben hat; handgeschriebene
    bleiben mit einem Hinweis.
  - Eine Datei ohne `formatVersion` läuft weiter als 0.x: jede neue 1.0-Pflicht ist dann eine Warnung mit
    dem Zusatz „(required from format 1.0)“, kein Fehler, und `--check` endet mit Exit 0. Mit `formatVersion`
    `"1.0"` sind dieselben Lücken Fehler; jeder andere Wert ist ein Fehler. Schritt für Schritt:
    `references/tokens-format.md`, *Changes from 0.x* und *Migrating a project*.
- imhof: Eine Strichstärke auf einer schmalen Tönung wird gegen das Plateau jeder Seite gemessen; ein
  Satz Kennzahlen (`evidence.limits`) hält die Grenzen der Restaurierung fest, `restore.md` nennt sie.
- imhof: `make package` lässt Fotos außerhalb von `evals/*/files/` aus dem Paket.
- imhof: Glanz-Fusion und Restaurierung rechnen OKLab einmal je Stichprobe statt mehrfach.

### Fixed
- imhof `measure.py`: Linien auf schmalen Tönungsbändern von 3 px und mehr werden jetzt genauer gemessen
  (Abweichung von +0,06 bis +0,09 mm auf etwa −0,015 mm); ein Band, das nur 2 px nach der Kante endet,
  wird kaum besser. Die Obergrenzen-Marke richtet sich nach dem Kontrast und der Querschnittsform statt
  nach der Breite allein, Stufen nahe null bleiben erhalten, und verwischte Kanten gelten nicht mehr als
  Hintergrund (Plateau aus vier Stichproben).
- imhof `build_specimens.py`: Ebenen, die nicht zeichenbar sind, bleiben aus den Karten weg statt sie zu
  brechen; ein Spezialsymbol wird im Seitenverhältnis seiner Zeichnung gezeichnet, die Größe gilt für die
  längere Seite; Symbole behalten ihre Deckkraft.
- imhof `--readme`: Marker in Codeblöcken und im Fließtext werden ignoriert, ein nicht geschlossener Marker
  lässt die Datei unberührt (Meldung mit dem Marker, Exit 1); Text des Nutzers geht nicht verloren.
- imhof `read_vector.py`: Versätze mit Einheiten und die Deckkraft von Symbolen werden übernommen.
- imhof: Attributwerte einer Kachel-SVG mit CSS-Escapes oder Aufrufen außer `url(#…)` werden verworfen;
  eine Symbolgruppe, die kein Text ist, bricht `--check` nicht mehr ab; ein `formatVersion` als Zahl
  wird benannt.
- imhof: Eine Meldung einer 0.x-Prüfung verweist auf *Changes from 0.x*; eine Quelle ohne Beschreibung
  steht im README als „source not described yet“.

## [0.8.0] - 2026-12-14

### Added
- Das Plugin `atelier` für die Gestaltung von Karten und Bildern. `imhof` und `bildlook` sind aus
  `feld` hierher umgezogen. Die Version setzt die Nummerierung fort, unter der `imhof` zuletzt in
  `feld` erschien (0.7.1).
- imhof: Ein Workflow mit einem Weg je Quellenart (Foto, Scan, Vektor-SVG/-PDF, Katalog und
  Textbriefing, Daten zuerst); SKILL.md schaltet am Anfang danach um und überspringt, was die Quelle
  nicht braucht.
- imhof `read_vector.py`: liest Farben, Strichstärken und Schrift aus SVG und, mit dem optionalen
  `pdfplumber`, aus Vektor-PDF. Farben bleiben im Farbraum der Datei (auch CMYK und Sonderfarben),
  `<use>`-Instanzen werden verfolgt, Deckkraft wird festgehalten.
- imhof Stufe 1b `restore_colors.py`: stellt verblasste Farben aus Referenzen im Bild wieder her
  (Tintenmodell mit Papierton). Die restaurierten Werte stehen nur unter `restored.palette.*`,
  `source.palette` bleibt unberührt. Empfohlen wird nur bei Median ≤ 0,03 und Maximum ≤ 0,06 ΔE_OK
  und mindestens zwei starken Referenzen je angepasster Druckfarbe.
- imhof Glanz-Fusion: `inventory.py`/`glare.py` erkennen Reflexe, `mosaic.py --deglare` fügt
  mehrere Fotos desselben Blatts ohne Glanz zusammen (`glare-left.png` zeigt, was übrig bleibt).
- imhof `rectify.py`: Rückfall, wenn die Ecken nicht automatisch gefunden werden (Exit-Code 3,
  manuelle `--corners`, Hinweis zur Ausrichtung des Blatts).
- imhof Zuschnitt neu: die Runden heißen 1–10, eine Katalogrunde kommt dazu, Bilder stehen vor
  visuellen Fragen, Annahmen werden je Legendengruppe bestätigt. Neu: `references/catalogue.md` und
  `references/glossary.md`.
- imhof `compare_variants.py`: legt Varianten desselben Ausschnitts nebeneinander, Unterschiede rot.
- imhof Prüfstand: `make synthetic` läuft in drei Durchgängen (normal, Glanz, verblasst) gegen die
  bekannte Wahrheit; `bench.sh` findet die Fotos über `IMHOF_PRUEFSTAND`. Neue Eval-Szenarien für
  Vektorquelle, Textbriefing, verblasste Fotos.
- imhof `build_tokens.py --check` prüft `restored.*` und `map.geometry`.

### Changed
- imhof: Die Quellenzeile aus `source.rights` wird wörtlich in jede Ausgabe übernommen, auch ins
  Claude-Design-Briefing und in die Figma-Hinweise der Übergabe (entfällt ohne Quellenzeile).
- imhof: Der Daten-zuerst-Weg erlaubt jetzt ausdrücklich höchstens 7 Flächenklassen **plus** eine
  sichtbare Sammelklasse; SKILL.md, `references/sources.md` und der clc-Grader sagen es gleich.
- imhof: Für die Variantenbilder nennt die Anleitung jetzt einen Renderer (rsvg-convert, cairosvg,
  Inkscape, sonst Pillow) und die Falle mit ungequoteten Schriftnamen wie `Source Sans 3`.
- imhof: `clipped` heißt in `restore.md` und `tokens-format.md` jetzt richtig „eine Deckung über
  100 % nach dem Teilen durch ihren Faktor, gekappt“ statt „aus dem sRGB-Gamut gefallen“. Das
  Ablaufdiagramm im imhof-README führt „Bild ohne Karte“ wie die Tabelle in SKILL.md gestrichelt
  über Stufe 1.
- imhof `build_tokens.py --check`: Ein `map`-Objekt ohne `geometry` (ältere Dateien mit nur
  `map.scale`) ist eine Warnung statt eines Fehlers; `scale` und `projection` sind als Schlüssel
  dokumentiert. Ein unbekannter `geometry`-Wert bleibt ein Fehler.

### Fixed
- imhof `restore_colors.py`: CMYK-Ziele mit C, M und Y zugleich (Braun, Oliv, Pantone-Umrechnungen)
  laufen durch dieselbe naive Umrechnung wie die gemessenen Farben. Vorher sah ein ungebleichter
  Druck gebleicht aus und jede richtige Referenz galt als Ausreißer.
- imhof `read_vector.py`: Symbolinstanzen und Klone (`<use>`) werden verfolgt und unter der `id` der
  Instanz bzw. `use#n` gezählt; bisher fehlte alles, was über `<use>` gezeichnet war, ohne Hinweis.
  Ein `<use>` ohne Ziel bekommt eine Notiz. `opacity`, `fill-opacity` und `stroke-opacity` stehen
  als `opacity` im Eintrag; Transparenz in einem PDF wird als Notiz gemeldet.
- imhof `glare.py`/`inventory.py`: Ausgefressenes Papier eines Scans oder hellen Fotos (248–255)
  gilt nicht mehr als Glanz, wenn es wie Papier über das Blatt verteilt ist; nur eine kompakte
  ausgefressene Fläche ist Glanz. Vorher riet `inventory.py` bei jedem solchen Scan zu Fotos aus
  anderen Winkeln, und `mosaic.py --deglare` erklärte den Großteil des Blatts für unzuverlässig.
- imhof `rectify.py`: Liegt das Blatt quer zu `--mm` (Seitenverhältnis ≈ H/B), sagt die Meldung,
  `--mm` auf HxB zu tauschen oder `--rotate 90` zu nehmen; der Weg über `--corners` hätte das Blatt
  sonst stumm um etwa das Doppelte verzerrt.
- imhof `mosaic.py --deglare`: Wird kein Foto registriert, sagt die Zusammenfassung „nothing fused:
  only the base“, `registration.json` nennt `fused_photos: 1`, und das Skript endet mit Exit-Code 3.
  Vorher meldete es eine Fusion, die nur aus der Vorlage bestand.
