# Bewertungskriterien für KI-generierten Code

Reihenfolge ist Gewichtung: Korrektheit schlägt Klarheit, Klarheit schlägt
Stil. Ein Stilhinweis, der einen Korrektheitsfehler im selben Diff verdeckt,
ist ein Schaden.

## Was KI-generierter Code typischerweise falsch macht

Diese Muster zuerst suchen — sie kommen häufiger vor als echte Logikfehler:

- **Defensives Rauschen.** `nil`-Checks, `rescue`-Blöcke und Guard Clauses für
  Fälle, die im Aufrufpfad nicht eintreten können. Wirkt gründlich, verdeckt
  aber, welche Zustände wirklich möglich sind.
- **Erfundene Abstraktion.** Eine Service-Klasse für einen Zweizeiler, ein
  Modul für einen einzigen Aufrufer. Abstraktion ohne zweiten Anwendungsfall.
- **Kommentare, die den Code nacherzählen.** `# Setzt den Namen` über
  `self.name = name`. Löschen, nicht umformulieren.
- **Inkonsistenz innerhalb eines Commits.** Zwei Methoden im selben Objekt,
  eine mit `Result`, eine mit Exception. Meist entstanden, weil in zwei
  Schritten generiert wurde.
- **Fehlende oder tautologische Specs.** Tests, die die Implementierung
  spiegeln statt Verhalten zu prüfen — `expect(subject.call).to eq(subject.call)`
  in Varianten.

## Ruby und dry-rb

Nur, wenn das Projekt funktional mit dry-rb arbeitet (Gemfile, vorhandener Code).
Dann konkret zu prüfen:

- **`Result` statt Exception** überall dort, wo der Fehlerfall erwartbar ist.
  Exceptions bleiben für das wirklich Unerwartete. Ein `Failure` als
  Kontrollfluss ist richtig, ein `raise` für einen Validierungsfehler nicht.
- **Keine halben Monaden.** Wer `Success`/`Failure` zurückgibt, muss auch beim
  Aufrufer damit umgehen — `.value!` direkt hinter dem Aufruf hebt den ganzen
  Zweck auf.
- **`Maybe` statt `nil`-Weiterreichung**, wenn Abwesenheit ein normaler Zustand
  ist.
- **dry-validation für Eingaben von außen**, dry-struct für interne Formen.
  Handgeschriebene Validierungsketten ersetzen.
- **Bei der Persistenz der Linie des Projekts folgen:** kein ActiveRecord-Stil in
  einem Sequel- oder ROM-Projekt und umgekehrt.
- **Kleine, komponierbare Methoden.** Wenn eine Methode nicht ohne „und" zu
  beschreiben ist, ist sie zwei Methoden.
- **Explizit vor implizit.** Keine Metaprogrammierung, die einen Namen
  verschwinden lässt, den man sonst greppen könnte.

## Allgemein

- **Namen, die die Absicht nennen.** `process`, `handle`, `data`, `result` als
  Methodennamen sind Platzhalter, die stehen geblieben sind.
- **Verantwortlichkeiten.** Tut das Objekt eine Sache? Wandert Zustand quer
  durch Schichten?
- **Wiederholung.** Zweimal dasselbe ist ein Hinweis, dreimal ist ein Befund.
  Nicht bei der zweiten Wiederholung schon extrahieren.
- **Komplexität.** Verschachtelte Bedingungen, lange Parameterlisten,
  Flag-Argumente, die den Methodenkörper in zwei Hälften teilen.
- **Testabdeckung.** Fehlende Specs benennen, aber nicht im Rebase
  nachschreiben — das ist ein eigener Commit.

## Vorschläge formulieren

Jeder Vorschlag braucht drei Dinge: die betroffene Stelle, den konkreten
Ersatzcode und einen Satz, warum. Ohne das Warum ist es eine Geschmacksfrage,
und Geschmacksfragen gehören ans Ende oder gar nicht in die Liste.

Einordnen:

- **muss weg** — falsch, unsicher, oder bricht eine Zusage des Codes. Claude
  ändert es.
- **sollte weg** — funktioniert, aber kostet beim nächsten Lesen Zeit. Claude
  ändert es.
- **Geschmack** — Claude ändert es nicht; ein Satz unter „Gesehen, nicht
  angefasst“, nie eine Aufzählung

Wenn in einem Commit nichts in den ersten beiden Kategorien landet: das sagen
und weitergehen. Ein sauberer Commit braucht keine erfundene Verbesserung.
