# Checklisten und Protokoll-Vorlagen

Strukturvorlagen für die wiederkehrenden Dokumente rund um die Braugerste. Passe sie an die
Anfrage an (Schlag, Datum, Sorte), kürze Unwichtiges und ergänze, was der Betrieb laut Profil
braucht. Als ausfüllbares Dokument ausgeben: Begehungs- und Saisonlisten als Markdown oder Word,
Messwert-Protokolle mit Zahlenspalten eher als Excel.

Kopffelder jedes Protokolls: **Datum · Schlag/Partie · Sorte · Bearbeiter** (Personen und
Funktionen aus `## 8 Rollen`).

---

## A. Feldbegehung (vegetative Phase)
- Entwicklungsstadium (BBCH), Bestandesschluss erreicht? Gleichmäßigkeit
- Bestandesdichte, Lücken, Auflauf
- Beikrautdruck (Arten, Verteilung) → Striegel, Hacke oder Herbizid nötig? (je nach
  Wirtschaftsweise)
- Krankheiten (Mehltau, Zwergrost, Netzflecken, Rhynchosporium, Ramularia), Befallsgrad
- Schädlinge (Blattläuse, Getreidehähnchen)
- Trockenstress (Einrollen, Aufhellung), Bodenfeuchte
- Nährstoffsymptome (N, K, Mg): Farbe, Wuchs
- Lager, Standfestigkeit
- Maßnahme · Termin · verantwortlich

Erfassung mit QField und Rücksync: `feldbegehung`.

## B. Erntereife (vor dem Drusch)
- Reifestadium (Korn, Halm, Knoten): Totreife erreicht?
- Kornfeuchte gemessen (%): druschfähig?
- Wetteraussicht (Regenrisiko → vorziehen?)
- Auswuchs (gekeimte Körner in der Ähre)
- Lager im Bestand?
- Dreschereinstellung: Intensität niedrig (keimschonend)
- Trocknung verfügbar, nötig? Temperatur nach Eingangsfeuchte (`ernte-lagerung.md` §3)
- Reihenfolge der Schläge (nach Feuchte und Reife)

## C. Annahme- und Qualitätsprotokoll (je Partie), als Tabelle
Spalten: Partie-ID · Schlag · Sorte · Erntedatum · Menge (t) · Feuchte (%) · Rohprotein (% TS) ·
Vollgerste > 2,5 mm (%) · Keimfähigkeit (%) · Besatz (%) · Geruch/Sinnenprüfung · Bewertung
(Brau / Grenz / Futter) · Bemerkung/Verschnitt
- Soll-Zeile mit den Grenzen aus dem Vertrag (Profil `### Braugerste`); fehlen sie, Richtwerte
  aus `qualitaetsparameter.md` (Protein 9,5–11,5 · Vollgerste ≥ 90 · Keimfähigkeit > 95 ·
  Feuchte ≤ 14,5) und als Richtwert kennzeichnen.
- Ampel je Wert hilft, Grenzpartien für den Verschnitt zu erkennen.
- Summenzeile: braufähige Menge gegen Vertragsmenge.

## D. Saison- und Anbauplan (Jahresübersicht)
Gliederung nach Phasen, je mit Maßnahme · Zeitfenster · Ziel/Begründung:
1. **Planung:** Vertragsmenge und Fläche (`anbau-agronomie.md` §0); Sorte mit dem Abnehmer
   abstimmen und Saatgut bestellen (im Öko-Anbau Öko-Z-Saatgut).
2. **Vor der Saat:** Vorfrucht und Tracht prüfen (N-Niveau!), Nmin und Grundnährstoffe,
   Düngebedarf (konventionell: Saatgabe), Saatbett.
3. **Saat:** früher Termin, Saatstärke standortangepasst, gleichmäßige Ablage.
4. **Bestandesführung:** Striegel und Hacke oder Pflanzenschutz nach Prüfpunkten, Monitoring
   Trockenstress und Krankheiten, Begehungen (Vorlage A).
5. **Abreife und Ernte:** Erntereife (Vorlage B), keimschonender Drusch, schonende Trocknung.
6. **Nach der Ernte:** Reinigung und Sortierung, Partien dokumentieren und beproben (Vorlage C),
   Einlagern und Kühlen, Keimtest nach der Nachreife.
7. **Lieferung:** Muster an den Abnehmer, Verschnittplan, Logistik, verlangte Nachweise.

> Stelle bei jedem Plan den **Bezug zum Betrieb** her (Niederschlag, Boden, Wirtschaftsweise,
> Abnehmer aus dem Profil) und markiere die qualitätskritischen Punkte: Protein über Vorfrucht und
> N-Termin, Keimfähigkeit über Trocknung und Drusch.
