# Changelog

Was sich wann geändert hat. Das *Warum* steht in [docs/entscheidungen.md](../../docs/entscheidungen.md).
Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach
[SemVer](https://semver.org/lang/de/) und gelten für das Plugin `atelier`.

Faustregel: Jede Änderung, die bei Nutzern ankommen soll, hebt die Version in
`plugins/atelier/.claude-plugin/plugin.json` und bekommt hier einen Eintrag.

## [Unreleased]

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
