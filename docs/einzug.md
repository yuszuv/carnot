# Einzug eines Skills

Jeder Skill, der nach carnot kommt, besteht diese Checkliste. `geodaten-quellen` war der erste.

1. **Eigenständig:** Alles, was der Skill braucht, liegt in seinem Ordner. Verweise auf
   Gemeinsames (wie `_landwissen`) sind Zusatz, keine Voraussetzung.
2. **Quellen und Lizenzen** der genannten Daten und Texte stehen im Skill.
3. **Nichts Privates:** keine Namen von Personen, Betrieben oder Kunden, keine E-Mail-Adressen,
   keine Betriebsdaten, keine Verweise auf frühere Arbeitgeber, Kunden oder Betriebe,
   **keine lokalen Pfade, allenfalls als Variable**.
   Betriebsspezifika werden Eingaben (Skill `betriebsprofil`).
4. **Description** höchstens 1024 Bytes, mit Ergebnis-Typ und „NICHT für“-Verweisen nur auf
   Skills, die es in carnot gibt oder die als geplant in der [Landkarte](landkarte.md) stehen.
5. **Skripte** sind ausführbar und nennen ihre Voraussetzungen. Bibliotheksmodule ohne Shebang
   (die nur importiert werden) sind ausgenommen.
6. **Version** des Plugins in `plugins/<plugin>/.claude-plugin/plugin.json` gehoben und
   Eintrag in `plugins/<plugin>/CHANGELOG.md` geschrieben. Die Version steht nur in
   `plugin.json`.

Was die Prüfung findet und nicht in diese Liste gehört, kommt in [ideen.md](ideen.md).

## Von Hand prüfen

Die Prüfung ist reine Handarbeit, ohne Skript:

- **Frontmatter:** `SKILL.md` beginnt mit einem Frontmatter, das `name` und `description` enthält.
- **Description-Länge** in Bytes (nicht Zeichen, Umlaute zählen doppelt):
  `ruby -ryaml -e 'puts YAML.safe_load(File.read(ARGV[0])[/\A---\n(.*?)\n---/m, 1])["description"].bytesize' plugins/<plugin>/skills/<skill>/SKILL.md`
- **Ausführbare Skripte:** `find plugins/<plugin>/skills/<skill>/scripts -type f ! -perm -u+x` listet Skripte ohne Ausführrecht; die Liste muss leer sein (Ausnahme: Bibliotheksmodule ohne Shebang).

## Privates

Beim Einzug liest Claude jeden Text des Skills von Hand, also `SKILL.md`, `references/` und
`scripts/`. Vor einem Push sucht Claude außerdem direkt im Repo nach den Begriffen, die Jan im
Chat nennt (frühere Arbeitgeber, Kunden, Betriebe, Personen). Diese Begriffe stehen
nirgends, weder im Repo noch sonstwo.
