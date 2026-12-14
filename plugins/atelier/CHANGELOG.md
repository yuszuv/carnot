# Changelog

Was sich wann geändert hat. Das *Warum* steht in [docs/entscheidungen.md](../../docs/entscheidungen.md).
Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach
[SemVer](https://semver.org/lang/de/) und gelten für das Plugin `atelier`.

Faustregel: Jede Änderung, die bei Nutzern ankommen soll, hebt die Version in
`plugins/atelier/.claude-plugin/plugin.json` und bekommt hier einen Eintrag.

## [Unreleased]

### Added
- Das Plugin `atelier` für die Gestaltung von Karten und Bildern. `imhof` und `bildlook` sind aus
  `feld` hierher umgezogen, unverändert bis auf die Installationshinweise im imhof-README. Die
  Version setzt die Nummerierung fort, unter der `imhof` zuletzt in `feld` erschien (0.7.1).

### Changed
- imhof: Der Daten-zuerst-Weg erlaubt jetzt ausdrücklich höchstens 7 Flächenklassen **plus** eine
  sichtbare Sammelklasse; SKILL.md, `references/sources.md` und der clc-Grader sagen es gleich.
- imhof: Die Quellenzeile aus `source.rights` steht jetzt auch im Claude-Design-Briefing und in den
  Figma-Hinweisen der Übergabe (mit derselben Regel wie im Kickoff: entfällt ohne Quellenzeile).
- imhof: Für die Variantenbilder nennt die Anleitung jetzt einen Renderer (rsvg-convert, cairosvg,
  Inkscape, sonst Pillow) und die Falle mit ungequoteten Schriftnamen wie `Source Sans 3`.

### Fixed
- imhof `restore_colors.py`: CMYK-Ziele mit C, M und Y zugleich (Braun, Oliv, Pantone-Umrechnungen)
  laufen jetzt durch dieselbe naive Umrechnung wie die gemessenen Farben. Vorher sah ein
  ungebleichter Druck gebleicht aus und jede richtige Referenz galt als Ausreißer.
- imhof `read_vector.py`: Symbolinstanzen und Klone (`<use>` in SVG) werden jetzt verfolgt und unter
  der `id` der Instanz bzw. `use#n` gezählt; bisher fehlte alles, was über `<use>` gezeichnet war,
  ohne Hinweis. Ein `<use>` ohne Ziel bekommt eine Notiz.
- imhof `read_vector.py`: `opacity`, `fill-opacity` und `stroke-opacity` stehen jetzt als `opacity`
  im Eintrag (eine 30-%-Fläche ist ein eigener Eintrag mit Notiz). Transparenz in einem PDF
  (ExtGState `ca`/`CA`) wird als Notiz gemeldet.
- imhof `glare.py`/`inventory.py`: Ausgefressenes Papier eines Scans oder hellen Fotos (248–255)
  gilt nicht mehr als Glanz, wenn es wie Papier über das Blatt verteilt ist; nur eine kompakte
  ausgefressene Fläche ist Glanz. Vorher riet `inventory.py` bei jedem solchen Scan zu Fotos aus
  anderen Winkeln, und `mosaic.py --deglare` erklärte den Großteil des Blatts für unzuverlässig.
- imhof `rectify.py`: Liegt das Blatt quer zu `--mm` (Seitenverhältnis ≈ H/B), sagt die
  Meldung jetzt, `--mm` auf HxB zu tauschen oder `--rotate 90` zu nehmen; der Weg über
  `--corners` hätte das Blatt sonst stumm um etwa das Doppelte verzerrt.
- imhof `mosaic.py --deglare`: Wird kein Foto registriert, sagt die Zusammenfassung jetzt
  „nothing fused: only the base“, `registration.json` nennt `fused_photos: 1`, und das Skript
  endet mit Exit-Code 3. Vorher meldete es eine Fusion, die nur aus der Vorlage bestand.
- imhof `build_tokens.py --check`: Ein `map`-Objekt ohne `geometry` (ältere Dateien mit nur
  `map.scale`) ist jetzt eine Warnung statt eines Fehlers; `scale` und `projection` sind als
  Schlüssel dokumentiert. Ein unbekannter `geometry`-Wert bleibt ein Fehler.
- imhof: `clipped` heißt in `restore.md` und `tokens-format.md` jetzt richtig „eine Deckung über
  100 % nach dem Teilen durch ihren Faktor, gekappt“ statt „aus dem sRGB-Gamut gefallen“. Das
  Ablaufdiagramm im imhof-README führt „Bild ohne Karte“ wie die Tabelle in SKILL.md gestrichelt
  über Stufe 1.
