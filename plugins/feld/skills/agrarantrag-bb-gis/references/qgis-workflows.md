# QGIS-Workflows für den Brandenburger Nutzungsnachweis

## 1. NN-Export laden (richtig!)

Die zwei häufigsten Importfehler sind falsches Encoding (zerstörte Umlaute) und falsches/
fehlendes CRS (verschobene Lage, falsche Flächen).

1. *Layer ▸ Layer hinzufügen ▸ Vektorlayer hinzufügen* → `*_parzellen.shp`,
   `*_teilflaechen.shp`, `*_hinweispunkte.shp` wählen.
2. **Encoding** im Dialog auf **`ISO-8859-1`** (alternativ `System`/`Windows-1252`) setzen,
   bevor du auf *Hinzufügen* klickst.
3. Erscheint der CRS-Auswahldialog: **EPSG:25833** (ETRS89/UTM 33N) wählen. Fehlt eine
   `.prj`, dem Layer das CRS manuell zuweisen: *Layer ▸ Layer-CRS festlegen*.
4. **Projekt-CRS** unten rechts ebenfalls auf **EPSG:25833** stellen, damit `$area` planar
   in m² rechnet.

Tipp: Encoding lässt sich nachträglich unter *Layereigenschaften ▸ Quelle ▸ Datenquellen-
Encoding* ändern.

## 2. `.nn.xml` öffnen

Die `.nn.xml` ist kein Standard-GML, das QGIS direkt sauber liest (escapte GML-Strings in
Textknoten). Praktikable Wege:

- **Bevorzugt:** mit den mitgelieferten Shapefiles arbeiten – sie enthalten dieselbe
  Geometrie attributiert.
- Wenn nur die XML vorliegt: mit `scripts/nn_check.py` bzw. einem kleinen Python-Skript
  (HTML-Entities decodieren → `posList` je `gml:Surface` parsen, `EPSG:25833`) in ein
  GeoPackage/Shapefile wandeln und dann laden.

## 3. Hintergrund: DOP und Feldblöcke (Brandenburg)

Zur Lagekontrolle ein aktuelles Luftbild (DOP) und die amtliche Feldblockkulisse als
WMS einbinden – *Layer ▸ Layer hinzufügen ▸ WMS/WMTS-Layer*, *Neu* → GetCapabilities-URL.

Quellen (jeweils aktuelle GetCapabilities-URL im **Geoportal Brandenburg**
[geoportal.brandenburg.de] bzw. beim **GeoBasis-BB Geobroker** prüfen):

- **DOP20** (digitale Orthophotos) – GeoBasis-BB.
- **Feldblöcke / Referenzparzellen (InVeKoS)** – Fachdienst des Agrarbereichs (MLEUV/LELF).
  Damit prüfst du, ob deine Parzelle den Feldblock einhält.

> URLs ändern sich; nicht raten, sondern im Geoportal/Geobroker die aktuelle Capabilities-
> URL kopieren. Für Offline-Nutzung kannst du den sichtbaren DOP-Ausschnitt als XYZ/MBTiles
> cachen (siehe QField-Referenz).

## 4. Flächen messen und gegen die Attribute prüfen

- Schnell: Messwerkzeug *Strecke/Fläche messen* – Ellipsoid auf „Keines/planimetrisch"
  stellen, da UTM bereits projiziert.
- Belastbar: **Feldrechner** auf dem Teilflächen-Layer, neues Feld `ha_geom`:

  ```
  round($area / 10000, 4)
  ```

  Dann `ha_geom` gegen `FLAECHE` vergleichen. Abweichungen > ~1 m² deuten auf
  Geometrie-/Rundungsprobleme oder nachträgliche Kantenänderungen hin.

## 5. Digitalisieren / Korrigieren

- *Bearbeitung umschalten* (Stift), *Knoten-Werkzeug* für Eckpunkte.
- **Snapping** aktivieren (*Projekt ▸ Snapping-Optionen*) und am Feldblock/an Nachbarparzellen
  einrasten, um Lücken und Überlappungen zu vermeiden.
- **Topologische Bearbeitung** und *Überlappungen vermeiden* einschalten, wenn aneinander
  grenzende Parzellen gemeinsam bearbeitet werden.
- Geänderte Flächen nicht in QGIS „abgeben" – die maßgebliche Geometrie pflegst du im
  **Agrarantrag BB** ein. QGIS dient zur Analyse/Vorbereitung; übertrage Erkenntnisse dort.

## 6. Geometrieprüfung in QGIS

- *Vektor ▸ Geometrie-Werkzeuge ▸ Geometrien prüfen* (Self-Intersections, Stützpunkt-
  dichte, Mindestfläche, Lücken/Überlappungen zwischen Features).
- *Vektor ▸ Geoverarbeitung ▸ Überschneidung/Differenz*, um eigene Teilflächen gegen den
  Feldblock zu verschneiden und Überschreitungen sichtbar zu machen.

Für eine schnelle Gesamtprüfung lieber zuerst `scripts/nn_check.py` laufen lassen und die
Treffer dann in QGIS gezielt ansteuern (über die Teilflächennummer).

## 7. Beschriften und Layout/Export

- Beschriftung mit `NAME` (Parzelle) bzw. `NUMMER` + `CODE_BEZ` (Teilfläche); ÖR-Flächen
  über `OER` einfärben (kategorisierte Darstellung).
- *Projekt ▸ Neues Drucklayout* für Schlagkarten: Maßstab z. B. 1:2.500, DOP als Hintergrund,
  Nordpfeil, Maßstabsleiste, Legende. Export als PDF für Feldordner/Belegführung.
