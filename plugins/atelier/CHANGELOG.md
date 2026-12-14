# Changelog

Was sich wann geändert hat. Das *Warum* steht in [docs/entscheidungen.md](../../docs/entscheidungen.md).
Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach
[SemVer](https://semver.org/lang/de/) und gelten für das Plugin `atelier`.

Faustregel: Jede Änderung, die bei Nutzern ankommen soll, hebt die Version in
`plugins/atelier/.claude-plugin/plugin.json` und bekommt hier einen Eintrag.

## [Unreleased]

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
