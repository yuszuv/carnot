# Changelog

Was sich wann geändert hat. Das *Warum* steht in [docs/entscheidungen.md](../../docs/entscheidungen.md).
Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach
[SemVer](https://semver.org/lang/de/) und gelten für das Plugin `werkbank`.

Faustregel: Jede Änderung, die bei Nutzern ankommen soll, hebt die Version in
`plugins/werkbank/.claude-plugin/plugin.json` und bekommt hier einen Eintrag.

## [0.2.0] - 2026-12-07

### Changed
- Skill `rebase-refactor`: Claude entscheidet je Commit selbst (*muss weg* und *sollte weg*
  ändert es, *Geschmack* nicht), hält jeden Stand mit dem Prüfbefehl grün, legt vorher eine
  Sicherung an und fragt nur bei echten Stopps. Am Ende steht eine Übersicht je Commit zum
  Abnicken. Wie Diffs gezeigt werden, steht im Skill selbst.
- Skill `rebase-refactor`: eigener Weg für isolierte Worktree-Sessions, die
  `GIT_SEQUENCE_EDITOR=… git rebase -i` verweigern (Cherry-Pick auf einen neuen Branch).

## [0.1.0] - 2026-12-06

### Added
- Plugin `werkbank` für Skills zur Arbeitsweise.
- Skill `wiggum`: hält einen Einfall oder ein TODO wortgetreu fest, mit Projektbezug im
  Gedächtnis des Projekts, sonst im Archiv `~/.claude/wiggum-archiv/`.
- Skill `rebase-refactor`: räumt eine Serie KI-generierter Commits Commit für Commit im
  Rebase auf, mit Kriterien für KI-typische Muster; die Ruby- und dry-rb-Regeln gelten nur in
  Projekten, die sie nutzen.
