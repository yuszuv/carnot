# carnot — Team-Anleitung (einfach gehalten)

Diese Anleitung ist für **alle** im Team gedacht — auch wenn du mit Git & Co.
nichts am Hut hast. Ganz oben steht, was jede/r wissen muss; weiter unten wird's
technischer (nur für die, die Skills *ändern* wollen).

Kurz: `carnot` ist unsere kleine Skill-Sammlung für Claude. Der erste Skill darin,
**`geodaten-quellen`**, hilft beim Finden und Beschaffen von Geodaten (Luftbilder,
Höhen, Grenzen, Schutzgebiete …) für QGIS/QField.

---

## Für alle: den Skill benutzen

Wenn der Skill in deinem Claude aktiv ist, musst du **nichts Besonderes** tun —
stell deine Frage ganz normal, Claude nutzt ihn von selbst. Beispiel:

> „gibt's frei zugängliche daten zur bärenverbreitung in rumänien, die ich in qgis nutzen kann?"

Prüfen, ob er aktiv ist: **Customize → Skills** — dort sollte `geodaten-quellen`
in der Liste stehen und eingeschaltet sein. Wenn ja: fertig. Wenn nein: einmal
einrichten (nächster Abschnitt).

---

## Einmal einrichten (den Skill in dein Claude holen)

Nimm den Weg, der zu dir passt:

### A) Einfach — für alle (Cowork-App, kein Git nötig)

1. Lade die fertige Datei **`geodaten-quellen.zip`** herunter:
   `[TODO: Link eintragen — z. B. GitHub-Release https://github.com/yuszuv/carnot/releases]`
2. In Claude: **Customize → Skills → Hinzufügen → „Skill hochladen"**.
3. Die `geodaten-quellen.zip` auswählen.
4. Danach in der Liste `geodaten-quellen` einschalten. Fertig.

> Wichtig: Bitte die **fertige ZIP** aus dem Release nehmen — nicht den grünen
> „Code → Download ZIP"-Knopf auf GitHub (der packt das ganze Repo falsch ein).

### B) Für Technik-affine (Claude Code, Terminal)

```
/plugin marketplace add yuszuv/carnot
/plugin install hof-skills@carnot
```

(Das ist **kein** Chat-Befehl in der Cowork-Eingabe, sondern läuft in der
Claude-Code-Terminal-Sitzung.)

---

## Etwas ist falsch / fehlt? (für alle, ganz ohne Technik)

Einfach melden — du kannst nichts kaputt machen:

- kurz an **`[TODO: Technik-Kontakt / Maintainer eintragen]`** schreiben, **oder**
- ein „Issue" auf GitHub aufmachen: `[TODO: https://github.com/yuszuv/carnot/issues]`

Schreib in normalen Worten, was du erwartet hast und was rauskam. Das reicht.

---

## Für Technik-affine: Skill ändern

Quelle der Wahrheit ist das **Git-Repo**, nicht die hochgeladene Kopie in Claude.

1. Repo holen: `git clone git@github.com:yuszuv/carnot.git`
2. Branch anlegen, Änderungen machen (Dateien unter
   `plugins/hof-skills/skills/geodaten-quellen/`).
3. Pull Request aufmachen → jemand schaut drüber → mergen.

Die Skill-Dateien kann man auch **in Claude direkt ansehen/bearbeiten**
(Customize → Skills → Skill anklicken, dann „Edit with Claude"). Aber: solche
In-App-Änderungen dann bitte **zurück ins Repo** bringen, sonst driften die
Versionen auseinander.

---

## Aktualisieren (der eine Ablauf, den man sich merken muss)

Nach einer Änderung im Repo:

1. Neue ZIP bauen (aus dem `skills/`-Ordner heraus, damit der Ordner die Wurzel
   ist):
   ```sh
   cd plugins/hof-skills/skills
   zip -r geodaten-quellen.zip geodaten-quellen
   ```
2. Diese `geodaten-quellen.zip` als neuen **Release** ablegen (damit die
   Nicht-Techies sie einfach runterladen können).
3. Alle aktualisieren:
   - **Cowork-Leute:** neue ZIP über *Skill hochladen* neu einspielen.
   - **Claude-Code-Leute:** `/plugin marketplace update carnot` und
     `/plugin update hof-skills@carnot`.

---

## Spielregeln (kurz)

- **Git = Wahrheit.** Änderungen gehören ins Repo, nicht nur in die App.
- **Sicherheit:** Der Skill enthält kleine Skripte (`scripts/`), die Daten aus
  **öffentlichen** Quellen laden (OpenStreetMap/Overpass, Nominatim, amtliche
  WFS-Dienste). Nichts Geheimes — und bitte auch nie Passwörter/Zugangsschlüssel
  in die Dateien schreiben.
- **Fremde Skills** immer erst anschauen, bevor man sie einschaltet.

---

## Wer macht was

- **Maintainer / Technik-Kontakt:** `[TODO: Name eintragen]`
- **Team:** `[TODO: Namen eintragen]`

Fragen? → Technik-Kontakt oben. 🙂
