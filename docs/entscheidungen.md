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
