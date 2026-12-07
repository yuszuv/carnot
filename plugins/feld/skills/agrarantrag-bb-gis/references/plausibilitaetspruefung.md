# Plausibilitätsprüfung Nutzungsnachweis (Brandenburg)

Reihenfolge: erst `scripts/nn_check.py` für die maschinell prüfbaren Punkte laufen lassen,
dann diese fachliche Liste durchgehen. Befunde nach **Blocker** (Ablehnung/Kürzung/Sanktion)
und **Hinweis** (Optimierung) sortieren.

## A. Geometrie (Skript prüft das meiste)

| Check | Warum kritisch |
|---|---|
| Gültige Geometrien (keine Self-Intersections, Nullflächen) | Ungültige Geometrie wird abgelehnt |
| **Überlappungen** zwischen eigenen Parzellen/Teilflächen | Doppelbeantragung → Sanktion |
| **Lücken/Slivers** innerhalb der Parzelle | nicht beantragte Restflächen, Flächenverlust |
| Splitterpolygone / Mini-Stützpunktabstände | Digitalisierfehler |
| CRS = EPSG:25833, Encoding ISO-8859-1 | sonst falsche Lage/Fläche, kaputte Texte |

## B. Fläche und Feldblock

- **Feldblock-Überschreitung:** Parzelle/HNF darf den Feldblock (FLIK) nicht überragen. Die
  amtliche Fläche wird auf den Feldblock gekappt → beantragte Fläche, die darüber liegt,
  fällt weg. Mit DOP + Feldblock-WMS verschneiden (QGIS) und Überstände korrigieren.
- **Quersumme je Parzelle:** Bruttofläche ≈ Netto (HNF) + LE + Nebennutzung; NBF ist
  abzuziehen. Gegen die XLSX-Spalten und gegen `$area/10000` gegenprüfen.
- **Aktivierung (`AKTIVIEREN`/`Aktivierung DZ`):** Flächen, die aktiviert sein sollen, aber
  auf `0` stehen (oder umgekehrt), prüfen – wirkt direkt auf die Direktzahlung.
- **Differenz Geometrie ↔ Attribut `FLAECHE`:** größere Abweichung = nachträgliche
  Kantenänderung ohne Attributaktualisierung.

## C. Nutzung / Codes

- **Nutzungscode plausibel zur Fläche:** Dauergrünland-Code (451/452) auf einem Acker-
  Feldblock – oder umgekehrt – ist ein Warnsignal (Feldblock-Bodennutzungskategorie BNK
  beachten). Grünlandstatus/Dauergrünland-Werdung im Blick behalten.
- **Sorte/Anpflanzjahr** dort gesetzt, wo der Code es verlangt (Dauerkulturen, bestimmte
  Sonderkulturen).
- **Code vs. Vorjahr:** unplausible Sprünge (z. B. Dauergrünland → Acker) prüfen –
  Dauergrünland-Umwandlung ist genehmigungspflichtig.

## D. Öko-Regelungen (ÖR) und nichtproduktive Flächen

- ÖR-Code (`OER`) muss zur Nutzung passen: ÖR 1a/590-Brache auf Acker, ÖR 4/5 auf
  Dauergrünland, ÖR 6 PSM-Verzicht dokumentationspflichtig, ÖR 7 nur auf LE.
- `OEVF_TYP`/`HA_OEVF`: gewertete Fläche plausibel zur Geometrie? Mindestgrößen/Definitionen
  je ÖR einhalten (Streifenbreiten, Mindestflächen).
- GLÖZ-Bezug: `groessegloez` in der XML und die GLÖZ-Auflagen gesamtbetrieblich gegenprüfen
  (GLÖZ 1 Dauergrünland, GLÖZ 2 Moor- und Feuchtgebietskulisse, GLÖZ 5 Erosion über
  `CC-Wasser`/`CC-Wind`, GLÖZ 6 Mindestbodenbedeckung, GLÖZ 7 Fruchtwechsel, GLÖZ 9
  umweltsensibles Dauergrünland in FFH-Gebieten). Einen Pflichtanteil nichtproduktiver
  Ackerfläche verlangt GLÖZ 8 seit der Änderung durch VO (EU) 2024/1468 nicht mehr; Brache
  läuft freiwillig über ÖR 1a. Der Schutz der Landschaftselemente bleibt Teil von GLÖZ 8.
  Ausgestaltung je Jahr im Merkblatt prüfen.

## E. Bindungen / Verpflichtungen

- `BINDUNGEN` (Format `Code(Datum)`) auf **Konflikt mit dem Nutzungscode** prüfen: eine
  Grünland-AUKM/KULAP-Bindung auf einer Fläche, die jetzt Ackercode trägt, ist ein
  Verstoß-Risiko. Verpflichtungsbeginn beachten (laufende Verpflichtung darf nicht durch
  Nutzungsänderung gebrochen werden).
- Mehrfachbindungen auf Kombinierbarkeit prüfen (nicht jede Maßnahme ist kombinierbar).

## F. Schutzgebiete

- `FFH`/`SPA`: Flächen in der Schutzgebietskulisse können zusätzliche Auflagen (Mahdtermine,
  Umbruchverbot) haben – mit der Maßnahme/Bindung abgleichen.

---

## Befund-Report – empfohlenes Format

Pro Befund:

> **[BLOCKER|HINWEIS]** Parzelle `NAME`/Teilfläche `NUMMER` – *kurzes Problem*.
> Beleg: *Fläche/Geometrie/Code*. → *konkreter nächster Schritt im Agrarantrag BB / in QGIS*.

Am Ende eine kurze Gesamteinschätzung: Wie viele Blocker, geschätzter Flächen-/
Fördereffekt, was zuerst anzufassen ist. Förderentscheidende Aussagen mit dem Hinweis
versehen, gegen das aktuelle Merkblatt / die zuständige Stelle abzusichern.
