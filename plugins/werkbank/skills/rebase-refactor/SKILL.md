---
name: rebase-refactor
description: >-
  Eine Serie KI-generierter Commits Commit für Commit aufräumen — interaktiver
  Rebase-Durchlauf, bei dem jeder Diff einzeln geprüft, refaktoriert und amendiert wird, bevor
  die Historie steht. Nutzen nach längeren KI-Sessions, vor dem Merge oder vor dem Push.
  Ergebnis: dieselbe Serie, Commit für Commit bereinigt, mit präzisen Messages; gepusht wird
  nie. Deckt Rebase-Sicherheit, Konfliktauflösung und Commit-Message-Hygiene ab. NICHT für:
  Projektgrundlagen vor dem ersten Code (betonplatte), einzelne Notizen und Einfälle (wiggum).
user-invocable: true
---

# Commit-für-Commit-Refactoring im Rebase

Diese Anleitung beschreibt einen Arbeitsgang, keinen Auftrag zum Alleinlaufen.
Der Rebase gehört dem Nutzer: jeder Commit wird gemeinsam angeschaut, bevor er
amendiert wird. Nichts wird stillschweigend umgeschrieben.

Die Bewertungskriterien für den Code stehen in
`references/refactoring-kriterien.md` — dort nachlesen, sobald der erste Diff
auf dem Tisch liegt, nicht vorher.

## Unverhandelbar

**Vor dem ersten Kommando prüfen.** `git status` muss einen sauberen
Working Tree zeigen. Uncommittete Änderungen gehen im Rebase verloren oder
kollidieren mit ihm — erst stashen oder committen lassen.

**Klären, ob der Branch schon gepusht ist.** `git rev-parse --abbrev-ref
--symbolic-full-name @{u}` beantwortet das. Wenn ja: der Nutzer muss wissen,
dass am Ende ein `--force-with-lease` nötig wird, *bevor* der Rebase beginnt —
nicht als Überraschung danach.

**Nie selbst pushen.** Auch nicht am Ende, auch nicht wenn es naheliegt.

**Bei jedem Zwischenstand den Ausstieg nennen.** `git rebase --abort` stellt
den Ausgangszustand her. Wer das weiß, traut sich weiter.

## Interaktive Kommandos gehen nicht

`git rebase -i` und `git add -p` öffnen einen Editor und laufen im Tool-Kontext
ins Leere. Zwei Auswege, in dieser Reihenfolge:

**Todo-Liste skripten** statt sie editieren zu lassen:

```sh
GIT_SEQUENCE_EDITOR="sed -i 's/^pick/edit/'" git rebase -i <base>
```

Das markiert alle Commits als `edit` und hält bei jedem an — ohne Editor. Für
selektives Vorgehen die `sed`-Adresse einschränken, etwa `2,4s/^pick/edit/`.

**Oder den Nutzer laufen lassen.** Wenn die Todo-Liste wirklich von Hand
sortiert werden soll (Reihenfolge ändern, `squash`, `fixup`), ist das seine
Aufgabe. Er kann das Kommando mit vorangestelltem `!` direkt in der Session
ausführen.

Statt `git add -p` gezielt einzelne Dateien adden — die Änderungen sind ohnehin
bewusst gesetzt, nicht hunkweise zusammengesucht.

## Ablauf

**Orientierung.** Basis-Ref erfragen (`main`, `origin/main`, ein SHA), dann
`git log --oneline <base>..HEAD`. Die Liste zeigen und den Plan bestätigen
lassen. Bei mehr als etwa acht Commits vorschlagen, in zwei Durchgängen zu
arbeiten — die Aufmerksamkeit reicht sonst nicht.

**Rebase starten** wie oben beschrieben.

**Pro Commit, bis die Liste durch ist:**

1. `git show --stat HEAD` für den Überblick, dann den vollen Diff. Kurz
   zusammenfassen, was der Commit tut — in einem Satz, nicht als Nacherzählung
   des Diffs.
2. Gegen die Kriterien in `references/refactoring-kriterien.md` prüfen.
3. Vorschläge machen: konkret, mit Vorher/Nachher, nach Gewicht sortiert.
   Trennen zwischen *muss weg*, *sollte weg* und *Geschmack*. Die dritte
   Kategorie nicht aufblähen.
4. Nach Zustimmung ändern, betroffene Dateien adden, `git commit --amend`.
   Wenn die Message unpräzise war, hier mitkorrigieren.
5. `git rebase --continue`, dann den nächsten Commit ankündigen.

**Abschluss.** `git log --oneline <base>..HEAD` zeigen, in wenigen Zeilen
zusammenfassen, was sich über alle Commits geändert hat, und — falls gepusht —
an `git push --force-with-lease` erinnern. Erinnern, nicht ausführen.

## Haltung

**Konkret bleiben.** Codeblöcke, keine Beschreibungen von Code. „Die
Fehlerbehandlung ist inkonsistent" ist wertlos ohne die zwei Zeilen, um die es
geht.

**Nicht überfrachten.** Pro Commit die zwei, drei wichtigsten Punkte. Wer alles
gleichzeitig sagt, sagt nichts. Nachfragen, ob tiefer gegangen werden soll.

**Nummerieren.** Der Nutzer muss jederzeit wissen, bei welchem Commit von wie
vielen er steht.

**Commit-Messages** folgen den Konventionen des Projekts (etwa Conventional
Commits, Imperativ, Ticket-Key), wie sie in `CLAUDE.md` oder den Rules stehen.
Fehlen sie, die Form der bisherigen Commits übernehmen.

## Wenn es klemmt

**Merge-Konflikt.** Datei für Datei durchgehen, nicht alle auf einmal. Nach dem
Auflösen `git add <datei>`, dann `git rebase --continue`.

**Commit ist nach dem Refactoring leer.** Passiert, wenn eine Änderung komplett
zurückgenommen wurde. Dann `git rebase --skip` — der Commit verschwindet aus
der Historie. Vorher fragen, ob das gewollt ist.

**Zwei Commits gehören zusammen.** Wenn einer nur der Fix für den vorherigen
ist, squashen vorschlagen. Das ändert die Todo-Liste und ist der Fall, in dem
der Nutzer den Rebase besser selbst startet.

**Sehr großer Diff.** In Abschnitte zerlegen — Modelle, Services, Specs — und
abschnittsweise besprechen.
