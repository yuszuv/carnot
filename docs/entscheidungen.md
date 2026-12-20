# Entscheidungen

Warum carnot so ist, wie es ist. Neue Einträge unten anhängen, alte nicht umschreiben:
Wird etwas revidiert, kommt ein neuer Eintrag, der auf den alten verweist.
Was sich geändert hat, steht im Changelog des jeweiligen Plugins (zum Beispiel [feld](../plugins/feld/CHANGELOG.md)); was geplant ist, in der [Landkarte](landkarte.md); lose Einfälle in [ideen.md](ideen.md).

Vorlage:

```markdown
## JJJJ-MM-TT Titel
Entscheidung: …
Warum: …
Verworfen: …
```

Einträge mit *nachgetragen* wurden am 2026-12-05 aus Repo und Blueprint rekonstruiert,
das Datum ist das des Commits, in dem die Entscheidung sichtbar wird.

---

## 2026-08-07 carnot ist ein persönlicher Plugin-Marketplace, Git ist die Quelle
*nachgetragen*
Entscheidung: Skills leben in diesem Repo; was in Claude (Desktop/Cowork) hochgeladen ist, ist nur ein Deployment.
Warum: ein Ort mit Historie für mehrere Rechner und fürs Team; die In-App-Kopie hat keine Versionierung.
Verworfen: Skills nur in der App pflegen.

## 2026-08-07 Gerüst englisch, Skill-Inhalte deutsch
*nachgetragen*
Entscheidung: README, Manifeste und Struktur auf Englisch, Skill-Texte und Team-Anleitung auf Deutsch.
Warum: Deutsch ist die Arbeitssprache der Domäne; das Gerüst folgt der Claude-Code-Konvention.

## 2026-08-07 Ein Plugin `hof-skills` für alle Skills
*nachgetragen; im Blueprint noch als „offene Entscheidung 1“ geführt, im Repo so umgesetzt*
Entscheidung: alle Skills als Ordner unter `plugins/hof-skills/skills/<name>/`.
Warum: KISS, ein Marketplace, ein Install; die Trennung läuft über Skill-Scopes, nicht über Plugins.
Verworfen: ein Plugin pro Domäne.
Ersetzt durch: 2026-12-05 Mehrere Plugins nach Publikum.

## 2026-08-14 Skills nach Scope trennen, nicht nach Thema
*nachgetragen, aus BLUEPRINT.md „Leitprinzip“*
Entscheidung: gleiche Quellen-Familie und gleiche Art von Ergebnis → gleicher Skill, sonst getrennt.
Warum: ein großer Allzweck-Skill triggert schlecht und lädt jedes Mal viel Kontext; fokussierte Skills komponieren besser.
Verworfen: ein Allzweck-Skill pro Themengebiet.

## 2026-08-14 MIT-Lizenz für Code und Texte des Repos
*nachgetragen*
Entscheidung: MIT; die verlinkten Geodaten behalten ihre eigenen Lizenzen, die in den `references/` stehen.

## 2026-12-05 Changelog und Entscheidungslog statt Projektprozess
Entscheidung: `CHANGELOG.md` (was) plus diese Datei (warum), Planung bleibt in `BLUEPRINT.md`.
Warum: carnot ist eine Skill-Sammlung, kein Produkt; ein voller Projektprozess (Betonplatte, ADR-Ordner, Issues) wäre mehr Verwaltung als Inhalt.
Verworfen: Betonplatte-Phasen; ein ADR pro Datei unter `docs/adr/`. Wird diese Datei zu lang, kann sie später in einzelne ADRs aufgeteilt werden.

## 2026-12-05 Neustart mit überschriebener History
Entscheidung: Die History wird neu aufgebaut und `main` ersetzt (Force-Push nach ausdrücklichem OK). Der erste Commit ist der Stand vom 2026-08-14 ohne die privaten Angaben, danach folgt der Umbau in einzelnen Commits. Der alte Stand bleibt als Bundle lokal außerhalb des Repos.
Warum: die alte History enthielt Angaben, die nicht öffentlich sein sollen; das Repo war öffentlich, ohne Forks und Stars, mit zwei Commits.
Verworfen: altes Repo umbenennen und privat stellen, neues ohne History (umkehrbar, aber mehr Aufwand); weiterführen und nur aufräumen (Privates bliebe in der History).

## 2026-12-05 Mehrere Plugins nach Publikum
Entscheidung: `feld` (Fach: Geodaten, Karten, Statistik, Agrar, Botanik) und `werkbank` (Arbeitsweise); `werkbank` wird erst mit dem ersten Skill angelegt. Je Plugin ein Changelog, die Version steht nur in `plugin.json`.
Warum: Wer Landwirtschaft macht, soll keine Entwickler-Skills bekommen; mehr Skills im selben Plugin heißt mehr Fehlauslöser. Die Version nur an einer Stelle kann nicht auseinanderlaufen.
Verworfen: ein Plugin mit allen Skills.
Ersetzt: 2026-08-07 Ein Plugin `hof-skills` für alle Skills. Der Wurzel-Changelog geht in `plugins/feld/CHANGELOG.md` auf.

## 2026-12-05 Ideen in einer Datei
Entscheidung: Ideen und Befunde stehen in `docs/ideen.md`, je Eintrag Datum, Überschrift und ein paar Sätze.
Warum: liegt im Clone, funktioniert offline und ohne Werkzeug; Claude kann selbst Einträge schreiben.
Verworfen: GitHub Issues mit Label.

## 2026-12-05 carnot ist die öffentliche Sammlung, hausrat bleibt privat
Entscheidung: carnot sammelt Jans Skills öffentlich als Referenz und zum Übernehmen (Ordner kopieren oder klonen). Privates, etwa Server-Skills, bleibt in hausrat. hausrat bindet carnot als Marketplace ein, damit es auf jedem Rechner mit den dotfiles verfügbar ist.
Warum: Skills lagen verstreut mit abweichenden Versionen; ein Ort mit Historie, öffentlich lesbar, ohne dass Privates mitkommt.
Verworfen: alles in hausrat lassen.

## 2026-12-05 Betriebsnahe Skills anonymisiert, das Profil ist Eingabe
Entscheidung: Skills, die mit den Daten eines Betriebs arbeiten, ziehen nur in allgemeiner Form ein. Betriebsspezifika (Flächen, Böden, Abnehmer, Ablageorte) kommen aus einem Betriebsprofil, das ein eigener Skill (`betriebsprofil`) erhebt.
Warum: Namen und Daten von Betrieben und Kunden gehören nicht in ein öffentliches Repo; als Eingabe bleiben die Skills für andere Betriebe nutzbar.
Verworfen: die Skills mit Betriebsdaten veröffentlichen; die Skills ganz privat lassen.

## 2026-12-06 Kein Prüfskript, keine Sperrliste
Entscheidung: Privates prüft Claude beim Einzug von Hand; vor dem Push sucht Claude direkt nach den Begriffen, die Jan nennt. Die Begriffe stehen nirgends.
Warum: KISS; eine Sperrliste, ein Export und ein Skript für eine Handvoll Begriffe sind mehr Maschinerie als Nutzen.
Verworfen: Sperrliste außerhalb des Repos mit `scripts/check_skill.rb` (vorübergehend gebaut, vor dem ersten Push wieder entfernt).

## 2026-12-06 Landkarte ersetzt BLUEPRINT.md
Entscheidung: Die Planung steht in `docs/landkarte.md`, die Änderungen in je einem Changelog pro Plugin; `BLUEPRINT.md` und der Wurzel-Changelog sind mit dem Neustart entfallen.
Warum: eine Planungsdatei und ein Changelog je Plugin laufen nicht auseinander; der Wurzel-Changelog passte nicht mehr zu mehreren Plugins.

## 2026-12-06 imhof bleibt englisch
Entscheidung: Der Skill `imhof` bleibt englisch (Dateien, Bezeichner, Prosa). Er spricht mit dem Nutzer in dessen Sprache, so steht es in seinen Konventionen. Das ist eine Ausnahme von 2026-08-07 „Gerüst englisch, Skill-Inhalte deutsch“ und gilt für den Skilltext; die carnot-Doku zu ihm (Landkarte, Changelog, Ideen) bleibt deutsch.
Warum: rund 1 MB Text und Code, durchgängig englisch; eine Übersetzung wäre ein eigenes Projekt mit eigenem Fehlerrisiko.
Verworfen: den Skill ins Deutsche übersetzen.

## 2026-12-06 Kartenbau-Skill heißt imhof
Entscheidung: Der Skill, der aus einer Kartenquelle ein Stilsystem ableitet, heißt `imhof`, nach dem Schweizer Kartographen Eduard Imhof. Er löst den Arbeitstitel `distill-map-style` ab; den Namen hat der Repo-Inhaber gewählt.
Warum: Der Zweck steht in der Description (Ergebnis-Typ, Quellen, „NICHT für“), nicht im Namen; ein kurzer, merkbarer Name ist leichter zu tippen und zu erinnern als ein Satz im Bezeichner.
Verworfen: der beschreibende Name `distill-map-style`.

## 2026-12-06 bildlook ohne Marke, der Hausstil ist Eingabe
Entscheidung: `bildlook` zieht verallgemeinert ein. Der Hausstil des jeweiligen Projekts (Bildregister, Filter, Rahmen, Ton) gilt; fehlt einer, schlägt der Skill einen vor. Zeitungs- und Bleistift-Look stehen als Beispiel ohne Markennamen im Skill.
Warum: Etwa ein Drittel der Account-Fassung war das Markenhandbuch eines Betriebs; die übrigen Regeln (kein Bild ohne Aufgabe, Platzhalter, Briefing, Technik) taugen für jedes Projekt.
Verworfen: den Skill mit Marke veröffentlichen; ihn privat lassen.

## 2026-12-06 Geteilter Ordner `_landwissen` im Plugin
Entscheidung: `feldbotanik`, `regenerativer-ackerbau` und `nutzhanf` ziehen mit ihrem gemeinsamen Ordner `plugins/feld/skills/_landwissen/` (ohne `SKILL.md`) ein und verweisen über Geschwisterpfade auf die Referenzen der anderen. Die Grundregeln stehen trotzdem in jedem Skill selbst.
Warum: Die drei teilen eine Methode und Nachschlagewerke (Lizenzen, Standortkunde, Evidenzstufen); einmal pflegen statt dreimal. Einzeln kopiert bleibt jeder Skill brauchbar, nur die Verweise fehlen (einzug.md Punkt 1).
Verworfen: die Referenzen in jeden Skill kopieren (drei Fassungen, die auseinanderlaufen).

## 2026-12-07 Betriebsprofil als Markdown im Betriebsordner
Entscheidung: `betriebsprofil` schreibt `betriebsprofil.md` und `steckbrief.md` in den Arbeitsordner des Betriebs, den Ordner, in dem Claude Code gestartet wird. Das Profil ist Markdown mit festen Abschnitten: ein Kern für jeden Betrieb und Bausteine, die nur gelten, wenn ihre Bedingung zutrifft. Je Abschnitt stehen Stand und Quelle, unsichere Werte sind mit `(?)` markiert, fehlende mit `[offen]`. Ein Feld kommt nur hinein, wenn ein Skill es liest; die Vorlage nennt je Feld Leser und Zweck. Konventionell und ökologisch sind gleichrangig. Erhoben wird im Gespräch, in Runden; nach jeder Runde werden Profil und Steckbrief geschrieben.
Warum: KISS. Ein kopierbarer Skill ohne Skripte, die Feldliste an einer Stelle, kein Pfad und keine Variable im Skill. Die Datei ist auch die Schnittstelle für eine spätere Eingabe über eine Webseite.
Verworfen: Feldlisten in den lesenden Skills, die `betriebsprofil` einsammelt (fragil, geht erst nach dem Einzug der Leser); YAML oder JSON mit Schema und Prüfskripten (Maschinerie); eine claude.ai-Seite oder ein selbst gehostetes Formular als Eingabe (Konten, Betrieb, DSGVO; für Zulieferung später denkbar).

## 2026-12-07 Betriebsnahe Skills lesen das Profil über einen festen Abschnitt
Entscheidung: `duengeberatung`, `braugerste-beratung`, `agrarantrag-bb-gis`,
`bodenprobenverfahren-aufnehmen` und `feldbegehung` haben je einen Abschnitt `## Betriebsprofil`
mit einer Tabelle „Abschnitt | Was du daraus brauchst“ und denselben Regeln: fehlt das Profil,
nach dem Ort fragen oder `betriebsprofil` anbieten; `[offen]` nachfragen, `(?)` mit Vorbehalt;
das Profil nicht selbst schreiben, sondern eine Aktualisierung vorschlagen. Betriebsdaten,
Personen, Abnehmer, Labore und Ablageorte stehen in keinem Skill mehr; feste Adressaten werden
durch den Abschnitt `## 8 Rollen` ersetzt.
Warum: Umsetzung von 2026-12-05 „Betriebsnahe Skills anonymisiert, das Profil ist Eingabe“. Die
Regeln stehen in jedem Skill selbst, damit er einzeln kopiert funktioniert (einzug.md Punkt 1).
Verworfen: eine gemeinsame Lese-Anleitung in `betriebsprofil`, auf die die Skills verweisen.

## 2026-12-07 duengeberatung nutzt die Evidenzstufen A/B/C
Entscheidung: `duengeberatung` kennzeichnet Wirkungsaussagen mit den Stufen A/B/C aus
`regenerativer-ackerbau` statt mit eigenen Symbolen; die Legende steht knapp im Skill, die
ausführliche Fassung bleibt in `regenerativer-ackerbau/references/evidenzstufen.md`.
Warum: Zwei Systeme für dieselbe Frage in einem Plugin widersprechen sich (Fachreview
2026-12-07).
Verworfen: eine Zuordnungstabelle zwischen beiden Systemen.

## 2026-12-07 duengeberatung und braugerste-beratung für jede Wirtschaftsweise
Entscheidung: Beide Skills lesen die Wirtschaftsweise aus dem Profil. Öko-Recht und
Verbandsregeln gelten nur für Öko-Betriebe; für konventionelle Betriebe gibt es einen knappen,
belegten Teil zu Mineraldüngung bzw. zu N-Düngung und Pflanzenschutz der Braugerste, Mittel nur
mit Verweis auf die aktuelle Zulassung. Fachlicher Schwerpunkt bleiben leichte Böden und, bei
`duengeberatung`, Brandenburger Landesrecht; der Standort selbst kommt aus dem Profil.
Warum: Das Profil behandelt konventionell und ökologisch gleichrangig (2026-12-07 „Betriebsprofil
als Markdown im Betriebsordner“); ein Skill, der nur einen Betriebstyp kennt, passt nicht dazu.
Verworfen: die Skills als reine Öko-Skills belassen und das in der Description sagen.

## 2026-12-07 bodenprobenverfahren-aufnehmen beschreibt die Bauart, die Pipeline ist Eingabe
Entscheidung: Der Skill beschreibt die Rollen einer Bodenproben-Pipeline (Parser je Anbieter,
Geometrie-Join, Parameterwörterbuch, Manifest, Quellenexport, Validierung …), ihre
Entscheidungsregeln und Fallen. Wo eine konkrete Pipeline liegt und wie ihre Skripte heißen,
steht im Profil (`## 7 Ablagen und Daten`) und in ihrer LIESMICH; die Liste der
Registrierungsstellen gehört dorthin. Ohne Pipeline dient die Rollentabelle als Bauplan.
Parametercodes in den Beispielen tragen Methodenpräfixe, keine Anbieterkürzel.
Warum: Die Account-Fassung beschrieb genau eine Pipeline eines Betriebs mit Ordnern,
Skriptnamen und Laboren; der Code ist nicht öffentlich. Die Regeln taugen für jede Pipeline
dieser Bauart.
Verworfen: die Pipeline als Code in den Skill holen; den Skill privat lassen.

## 2026-12-13 Plugin atelier für Gestaltung
Entscheidung: Ein drittes Plugin `atelier` für die Gestaltung von Karten und Bildern. `imhof` und `bildlook` ziehen aus `feld` um, `kanevas` entsteht dort. `geodaten-quellen` und `statistik-quellen` bleiben in `feld`. „imhof 1.0“ heißt `atelier 1.0.0`. Die Version startet bei 0.7.1 und setzt damit die Nummerierung fort, unter der `imhof` zuletzt in `feld` erschien.
Warum: Das Publikum ist ein anderes. Wer Karten und Bilder gestaltet, braucht nicht Feldbegehung, Düngeberatung und Agrarantrag, und wer Landwirtschaft macht, nicht die Stilableitung. Die Daten-Skills brauchen Gestalter nur selten, `imhof` und `bildlook` brauchen sie beim Gestalten immer.
Verworfen: alles in `feld` lassen (das Plugin wächst mit jedem Gestaltungs-Skill weiter); `geodaten-quellen` und `statistik-quellen` mitnehmen (sie bedienen auch die Agrar-Skills).
Ergänzt: 2026-12-05 Mehrere Plugins nach Publikum. Dort stehen `feld` und `werkbank`, jetzt kommt `atelier` dazu.

## 2026-12-14 Der Karten-Bau-Skill heißt kanevas
Entscheidung: Der Skill, der aus einem Stil (`tokens.json` von `imhof`) und Daten eine Karte baut, heißt `kanevas`; der Arbeitstitel war `kartengestaltung`. Die internen Specs behalten ihn als historischen Namen; Code, Skill-Texte und Issues sagen ab 0.10 `kanevas`. Die Description nennt die deutschen Trigger („mach diese Karte im Stil von …“) wörtlich.
Warum: Kanevas/canvas kommt über altfranzösisch *canevas* von lateinisch *cannabis* (Leinwand aus Hanf); im atelier ist er der Grund, auf dem das Bild entsteht. Wie bei `imhof` steht der Zweck in der Description, nicht im Namen.
Verworfen: `perthes` (Kartografen-Linie wie `imhof`), `steckling`, `blaettchen`, `kartenbau`; der beschreibende Arbeitstitel `kartengestaltung`.
Ergänzt: 2026-12-06 Kartenbau-Skill heißt imhof.

## 2026-12-14 0.10 geteilt (Weg A)
Entscheidung: `atelier 0.10` ist der Kern von `kanevas` (Skill, Produktvorlagen für Druckblatt und Webkarte, Anbindung an `imhof`, Abgrenzung von `bildlook`). Die weltweiten Quellen für `geodaten-quellen` gehen als eigener Strang in `feld` (Issue #10), alles Übrige (weitere Goodies, übrige Vorlagen, Tutorial) in 0.11 (Issue #11). Der Fahrplan steht öffentlich in Issue #1 mit Unter-Issues.
Warum: 0.10 war etwa das Zwei- bis Dreifache von 0.9 (17 Tasks); in einem Stück wäre das Final-Review zu groß geworden. Die weltweiten Quellen sind nur für einen Probelauf mit einer Weltkarte wichtig, nicht für den Code des Kerns; die späteren Goodies und das Tutorial bauen auf einem stabilen Kern auf.
Verworfen: ein großer 0.10-Plan mit allem in Wellen (35 bis 40 Tasks, Final-Review zu groß); ein Release mit zwei Plänen nacheinander auf einem Branch (dieselbe Review-Last am Ende).

## 2026-12-16 Vorlagen-Schnitt in 0.11: Stadtplan und Atlas jetzt, Weltkarte und Schema aus den Probeläufen
Entscheidung: `atelier 0.11` bringt die Vorlagen *Stadtplan mit Verzeichnis* (`town-plan`) und *Atlasserie* (`atlas`). Beide sind Abwandlungen von `sheet-inset`: Ihr `build_project.py` ist eine Kopie mit eigener Stufe 4, denn Projektcode darf sich unterscheiden. Was sie teilen (Gitter, Namensverzeichnis und seine Sortierung nach DIN 5007-1), liegt einmal in `grid_index.py`. *Weltkarte mit Rand-Tafel* und *schematisch* entstehen in den Probeläufen (Weltkarte, Peutinger; Issue #6) und gehen von dort in die Vorlagen ein.
Warum: Stadtplan und Atlas lassen sich an synthetischen Daten prüfen und bauen auf dem Druckblatt auf. Weltkarte und Schema brauchen Projektion, Rand-Tafel und Zeichnung, die erst ein echter Lauf zeigt; eine Vorlage ohne diesen Lauf wäre geraten.
Verworfen: alle vier Vorlagen in 0.11 (zwei davon wären ungeprüft).
Ergänzt: 2026-12-14 0.10 geteilt (Weg A).

## 2026-12-16 Das Tutorial erscheint ungeprüft
Entscheidung: Das Tutorial je Bauschritt wird in 0.11 mit dem Vermerk *Unchecked* in jedem Kapitel veröffentlicht; die QGIS-Menüpfade (4.4, englische Oberfläche) sind nicht nachgeklickt. Jan klickt später nach, etwa im Probelauf Weltkarte; danach fällt der Vermerk. Das Tutorial ist englisch wie die Skill-Texte.
Warum: Das Nachklicken braucht einen echten Lauf mit der Oberfläche und hält den Rest des Releases nicht auf. Ein Hinweis in jedem Kapitel ist ehrlicher als ein geprüft wirkender Text, den niemand durchgegangen ist.
Verworfen: das Tutorial bis nach dem Nachklicken zurückhalten (0.11 würde auf einen Probelauf warten).

## 2026-12-16 Halo je Medium und Knockout im Druck
Entscheidung: Die Rolle `role.text.halo` nennt in `$extensions["de.sternprodukt"].media` ihre Medien, `print`, `screen` oder beide (fehlt die Angabe, gelten beide, also das Verhalten von 0.10). QGIS-Ausgaben sind `print`, MapLibre ist `screen`. Im Druck stellt ein Typografie-Token mit `knockout: true` seine Beschriftung gegen Linien, Schraffuren, Muster und SVG-Füllungen frei (Textmaske von 0,4 mm), Vollflächen und der eigene Layer der Beschriftung bleiben unmaskiert. Die Masken stehen in der QML; dafür tragen die Layer in `<name>.qgz` feste IDs (`<id>_<uuid5>`). Text am Kartenrand (Legende, Maßstabsleiste, Gutschrift, Gitter, Verzeichnis, Seitenzahl) hat nie einen Halo.
Warum: Ein Halo ist am Bildschirm ein Mittel der Lesbarkeit, im Druck ein Rand um jede Schrift, der Muster und Linien als weißen Hof zerschneidet; der Knockout trifft nur, was geschnitten gehört. Eine Vollfläche zu maskieren ergäbe ein Loch im Wald, also wieder einen Halo. Feste IDs lassen die Maske ein Neuladen der QML in `meine-<name>.qgz` überstehen; ein Spike hat gezeigt, dass QGIS 4.4 kurze IDs erneuert, deshalb `<id>_<uuid5>`. Grenze: Lädt man einen Stil oder eine `.qlr` in ein fremdes Projekt, vergibt QGIS neue IDs, und die Masken zeigen ins Leere (kein Knockout, kein Fehler); der Skill sagt es und nennt den Weg von Hand.
Verworfen: ein Halo für alle Medien (0.10); Masken im Projektbau statt in der QML (sie gingen beim Neuladen der QML verloren); ein größerer Halo als Mittel gegen Schrift auf Linien; Knockout in MapLibre (nicht nötig, `screen` hat den Halo).
Ergänzt: 2026-12-14 0.10 geteilt (Weg A).

## 2026-12-17 Stadtplan füllt Seite 1; Tutorial bleibt englisch
Entscheidung: Beim Stadtplan ist `project.extent` das Mindestgebiet. Die Karte auf Seite 1 wächst um ihre Mitte, im selben Maßstab, auf den Kartenkasten (267 × 180 mm auf A4 quer, nach Rand und Gitterbeschriftung); `FILL_PAGE = False` schaltet das ab. `grid_for` rundet dafür eine halbe Zelle auf: Der volle Kasten auf A4 quer bekommt 7 × 5 Zellen von 38,1 × 36 mm, näher am Quadrat als 7 × 4 von 38,1 × 45 mm. Endet die Datenabdeckung innerhalb des Rahmens, steht das als Logzeile (`data ends inside the frame …`), nie als Stopp; ebenso die Verzeichnisnamen, die die Karte nicht beschriftet (`not labelled on the map: …`). Das öffentliche Tutorial des Stadtplans zeigt Seite 2 wieder, mit einem Verzeichnis, das aus den Layern mit `use: any` neu gesetzt ist. Die Tutorial-Kapitel bleiben englisch; schreibt jemand in einer anderen Sprache, sagt Claude das und antwortet in der Sprache des Nutzers.
Warum: Eine Karte, die nur ihren Extent füllt, ließ auf Seite 1 einen weißen Rand und verschenkte Fläche; wer den Extent knapp wählt, will mindestens dieses Gebiet, nicht genau dieses. Dass Daten im gewachsenen Rahmen enden, ist ein Befund für den Menschen, kein Grund, den Bau zu stoppen. Seite 2 fehlte im öffentlichen Tutorial, weil ihr Verzeichnis die Namen privater Layer zeigte; ein aus den öffentlichen Layern neu gesetztes Verzeichnis zeigt sie nicht. Ein englisches Kapitel ist eine Quelle, die Skill-Texte, Code und Logzeilen teilen; die Antwort in der Sprache des Nutzers deckt, was ihm fehlt.
Verworfen: die Karte mittig auf der Seite lassen und den Rand weiß (Fläche bleibt ungenutzt); Seite 2 im öffentlichen Tutorial weglassen wie in 0.11 (Kapitel 4b ohne Bild der Rückseite); die Verzeichniseinträge privater Layer nach Namen löschen (falsch, wenn ein Name in zwei Layern steht: sein Eintrag sammelt die Felder beider); Claude übersetzt die Kapitel beim Schreiben (zwei Fassungen, die auseinanderlaufen, und ein Kapitel, das nicht mehr dem Skill gleicht); ein deutscher Vorlagensatz für das Tutorial (pflegte jede Änderung doppelt).
Ergänzt: 2026-12-16 Vorlagen-Schnitt in 0.11: Stadtplan und Atlas jetzt, Weltkarte und Schema aus den Probeläufen; 2026-12-16 Das Tutorial erscheint ungeprüft.
