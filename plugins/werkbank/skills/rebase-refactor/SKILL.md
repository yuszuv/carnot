---
name: rebase-refactor
description: >-
  Eine Serie KI-generierter Commits Commit für Commit aufräumen — Rebase-Durchlauf, in dem
  Claude jeden Diff prüft, selbst refaktoriert und amendiert und jeden Stand grün hält. Nutzen
  nach längeren KI-Sessions, vor dem Merge, auch nach dem ersten Push. Ergebnis: dieselbe Serie,
  Commit für Commit bereinigt, mit präzisen Messages und einer Übersicht je Commit zum
  Abnicken; gepusht wird nie. Deckt Rebase-Sicherheit, Konfliktauflösung, isolierte Sessions
  und Commit-Message-Hygiene ab. NICHT für: Projektgrundlagen vor dem ersten Code (betonplatte),
  einzelne Notizen und Einfälle (wiggum).
user-invocable: true
---

# Commit-für-Commit-Refactoring im Rebase

Claude entscheidet selbst und läuft die Commits ohne Zwischenfragen durch. Der
Nutzer behält den Überblick über die Übersicht am Ende: Er nickt sie ab oder
korrigiert, und Claude macht einen zweiten Durchgang. Nichts wird still
umgeschrieben; jede Änderung steht in der Übersicht und lässt sich über die
Sicherung zurückholen.

Die Bewertungskriterien für den Code stehen in
`references/refactoring-kriterien.md` — dort nachlesen, sobald der erste Diff
auf dem Tisch liegt, nicht vorher. Wie Claude Diffs zeigt, steht unter
„Diffs zeigen“.

## Unverhandelbar

**Vor dem ersten Kommando prüfen.** `git status` muss einen sauberen
Working Tree zeigen. Sonst ist das ein Stopp: erst committen oder stashen
lassen.

**Sicherung anlegen.** `git branch <branch>-vor-refactor` vor dem Start. Über
sie laufen `git range-diff` in der Übersicht und jeder Weg zurück.

**Prüfbefehl kennen.** Aus der `CLAUDE.md` des Projekts („Fertig heißt …“) oder
aus seinem Stop-Hook. Der Stop-Hook schweigt während eines Rebase, also prüft
der Skill selbst. Gibt es keinen Prüfbefehl, ist das ein Stopp.

**Gepusht?** `git rev-parse --abbrev-ref --symbolic-full-name @{u}`. Wenn ja,
zu Beginn in einem Satz sagen, dass am Ende ein `git push --force-with-lease`
nötig wird, den der Nutzer macht. Das ist eine Ansage, keine Frage.

**Nie selbst pushen.** Auch nicht am Ende.

**Ausstieg nennen.** `git rebase --abort` stellt den Ausgangszustand her, die
Sicherung jeden späteren.

## Entscheiden statt fragen

Je Commit übernimmt Claude, was nach den Kriterien *muss weg* und *sollte weg*
ist, und amendet. *Geschmack* und alles, was über den Commit hinausgeht, ändert
Claude nicht, sondern führt es unter „Gesehen, nicht angefasst“ (siehe
Abschluss).

Ein Commit, der nur den Fehler seines Vorgängers behebt, wird per `fixup`
hineingefaltet. Das plant Claude vor dem Start aus `git log` und schreibt es in
die Todo-Liste.

**Echte Stopps**, nur dann fragt Claude nach:
- Der Working Tree ist nicht sauber, oder es gibt keinen Prüfbefehl.
- Ein Commit würde nach dem Refactoring leer.
- Eine Änderung würde Verhalten ändern: Tests müssten angepasst werden, eine
  öffentliche Schnittstelle oder eine Ausgabe ändert sich.
- Ein Konflikt, dessen richtige Auflösung nicht eindeutig ist.
- Der Prüfbefehl ist rot, und die Ursache liegt nicht im eigenen Refactoring.

Bei einem Stopp: Lage in drei Sätzen, Diff (siehe „Diffs zeigen“), Empfehlung.

## Interaktive Kommandos gehen nicht

`git rebase -i` und `git add -p` öffnen einen Editor und laufen im Tool-Kontext
ins Leere. Die Todo-Liste wird deshalb geskriptet:

```sh
GIT_SEQUENCE_EDITOR="sed -i 's/^pick/edit/'" git rebase -i <base>
```

Das markiert alle Commits als `edit` und hält bei jedem an, ohne Editor.
Fixups gehen genauso, die Fixup-Zeile vor der allgemeinen, etwa
`sed -i -e '5s/^pick/fixup/' -e 's/^pick/edit/'`; eine neue Reihenfolge
schreibt ein kleines Skript als `GIT_SEQUENCE_EDITOR`.

Statt `git add -p` gezielt einzelne Dateien adden.

## Isolierte Sessions

Eine Session, die mit `claude --worktree` gestartet oder per `EnterWorktree` in
einen Worktree gewechselt ist, verweigert git-Befehle in Formen, die Claude
Code nicht prüfen kann: zusammengesetzte Befehle (`cd … && git …`,
`git … | head`), `git -c …` und `GIT_SEQUENCE_EDITOR=… git rebase -i`. Abschalten
lässt sich das nicht. Dann, in dieser Reihenfolge:

1. **Cherry-Pick auf einen neuen Branch**, nur einfache git-Befehle:
   `git switch -c <branch>-refactor <base>`, dann je Commit
   `git cherry-pick <sha>`, refaktorieren, prüfen,
   `git commit --amend --no-edit` (neue Message: `-F <datei>`).
   Fixups: `git cherry-pick -n <sha>` und `git commit --amend --no-edit`. Am Ende zeigt
   die Übersicht `git range-diff <base>..<branch> <base>..<branch>-refactor`;
   den alten Branch setzt der Nutzer nach dem OK um.
2. **Oder der Nutzer startet den Rebase** im eigenen Terminal, Claude arbeitet
   die angehaltenen Commits ab.

Besser ist es, Worktrees mit `git worktree add` anzulegen und Claude darin zu
starten; dann gibt es die Sperre nicht.

## Ablauf

**Orientierung.** Basis aus dem Upstream oder `main`; nur wenn das unklar ist,
fragen. `git log --oneline <base>..HEAD` zeigen, mit den geplanten Fixups. Bei
mehr als etwa acht Commits in zwei Durchgängen arbeiten, ohne zu fragen.

**Pro Commit, bis die Liste durch ist:**

1. `git show --stat HEAD`, dann den vollen Diff. In einem Satz festhalten, was
   der Commit tut.
2. Gegen die Kriterien prüfen und entscheiden (siehe oben).
3. Ändern, betroffene Dateien einzeln adden, Prüfbefehl laufen lassen. Erst
   grün, dann `git commit --amend --no-edit`; eine unpräzise Message hier
   mitkorrigieren, mit `-F <datei>` statt `--no-edit`.
4. Jede Entscheidung mit Diff, Warum und Relevanz für die Übersicht notieren,
   auch knappe Fälle und Zwischenstände, die rot waren.
5. `git rebase --continue`; eine Zeile „Commit n von m“.

## Abschluss: die Übersicht

Die Übersicht ist das Ergebnis des Skills. Sie ist so gebaut, dass der Nutzer
jede Entscheidung prüfen kann, ohne selbst Diffs zu lesen. Alle Diffs wie
unter „Diffs zeigen“.

1. **Kritische Punkte**, immer zuerst, auch wenn sie gelöst sind: Stopps und
   ihre Auflösung, Konflikte, Zwischenstände, die rot waren, knappe
   Entscheidungen, alles, was Verhalten berühren könnte. Je Punkt Diff, Warum
   und was der Nutzer prüfen sollte. Gab es keine, steht das da.
2. **Je Commit:** Nummer, alte und neue Message, dann die Entscheidungen.
   Tragende mit Diff, Warum und Relevanz (*muss weg* / *sollte weg*);
   Kleinkram in einer Zeile. Ein sauberer Commit bekommt „nichts geändert“.
3. **Gesehen, nicht angefasst:** Code Smells und Muster mit ihrem Fachnamen
   (Fowler, *Refactoring*, 2. Aufl.: Duplicated Code, Feature Envy, Primitive
   Obsession, Long Parameter List …; dazu die dry-rb-Punkte der Kriterien),
   Themen, die sich über mehrere Commits ziehen, fehlende Tests, *Geschmack*.
   Je Eintrag Ort, kurzer Diff oder Skizze und Vorschlag. Der Nutzer wählt aus,
   was als eigener Commit oder im zweiten Durchgang umgesetzt wird.
4. **Nachweis:** `git log --oneline <base>..HEAD`, Prüfbefehl grün auf jedem
   Stand, und der Befehl `git range-diff <base>..<branch>-vor-refactor <base>..HEAD`
   zum Nachsehen.
5. **Nächster Schritt:** abnicken oder korrigieren. Bei gepushtem Branch:
   `git push --force-with-lease` durch den Nutzer. Die Sicherung löscht
   Claude erst nach dem OK und nennt das in einer Zeile.

## Diffs zeigen

Jede Änderung in einem Stopp oder in der Übersicht steht als Diff da, nicht als
Vorher/Nachher-Blöcke:

````markdown
`lib/foo.rb:42`
```diff
-  return nil unless user
-  user.name
+  user&.name
```
Warum: Der Guard wiederholt, was `&.` sagt. Relevanz: sollte weg (Lesbarkeit).
````

- Ein `diff`-Block je Änderung, davor eine Zeile mit `datei:zeile`.
- Höchstens etwa 15 Zeilen, nur so viel Kontext wie nötig. Bei längeren
  Änderungen den aussagekräftigen Teil zeigen und den Rest in einem Satz nennen.
- Darunter ein Satz Warum und die Relevanz (*muss weg*, *sollte weg*,
  *Geschmack*, oder was sich für den Leser ändert).
- Hat das Projekt eine eigene Regel zum Zeigen von Diffs, gilt sie.

## Haltung

**Konkret bleiben.** Diffs, keine Beschreibungen von Code. „Die
Fehlerbehandlung ist inkonsistent“ ist wertlos ohne die zwei Zeilen, um die es
geht.

**Nicht überfrachten.** Je Commit die zwei, drei wichtigsten Entscheidungen
ausführlich; der Rest in einer Zeile. Was der Nutzer genauer sehen will, fragt
er nach („zeig Nr. 4 ausführlich“).

**Nummerieren.** Der Nutzer muss jederzeit wissen, bei welchem Commit von wie
vielen Claude steht.

**Commit-Messages** folgen den Konventionen des Projekts (etwa Conventional
Commits, Imperativ, Ticket-Key), wie sie in `CLAUDE.md` oder den Rules stehen.
Fehlen sie, die Form der bisherigen Commits übernehmen.

## Wenn es klemmt

**Merge-Konflikt.** Datei für Datei. Eindeutige Auflösungen macht Claude
selbst und führt sie unter „Kritische Punkte“; unklare sind ein Stopp. Nach
dem Auflösen `git add <datei>`, dann `git rebase --continue`.

**Commit ist nach dem Refactoring leer.** Stopp: fragen, ob er wegfallen soll.
Am `edit`-Halt ist er schon angewendet, also `git reset --hard HEAD~1`, dann
`git rebase --continue`. `git rebase --skip` hilft nur, wenn ein Pick selbst
leer ist oder im Konflikt hängt.

**Sehr großer Diff.** In Abschnitte zerlegen — Modelle, Services, Specs — und
abschnittsweise entscheiden; die Übersicht folgt denselben Abschnitten.
