# QField-Workflows für die Feldbegehung

Ziel: ein QGIS-Projekt mit den NN-Daten so vorbereiten, dass man es offline auf dem Handy/
Tablet (QField) dabei hat, im Feld Flächen prüft, GPS-Punkte und Belegfotos erfasst und die
Ergebnisse zurück in QGIS / in den Agrarantrag BB überträgt.

Diese Datei behandelt den Antragsbezug. Für die Begehung allgemein (Erfassungsschema einfrieren,
Fotodisziplin, Tourenplanung, Rücksync am selben Abend) gilt der Skill `feldbegehung`.

## 1. QGIS-Projekt für QField vorbereiten

1. NN-Layer wie in `qgis-workflows.md` laden (Encoding ISO-8859-1, CRS 25833).
2. **Plugin „QFieldSync"** installieren (*Erweiterungen ▸ Plugins verwalten*).
3. Sinnvolle Darstellung setzen: Teilflächen nach `CODE_BEZ` oder `OER` kategorisiert,
   Beschriftung `NUMMER`. So erkennst du Flächen im Feld sofort.
4. **Wertelisten (Value Maps)** für Erfassungsfelder anlegen (*Layereigenschaften ▸
   Attributformular*), z. B. für einen Status `geprüft / Abweichung / Schadfläche` und für
   Nutzungscodes – das macht die Eingabe im Feld schnell und fehlerarm.
5. **Snapping** aktivieren, damit im Feld gezeichnete Geometrien an Parzellen einrasten.

## 2. Offline-Basemap (kein Netz auf dem Acker)

QField braucht die Karte lokal. Den DOP-Hintergrund als Raster mitnehmen:

- *Verarbeitung ▸ Werkzeugkiste ▸ „Raster generieren (XYZ/MBTiles)"* bzw.
  *QFieldSync ▸ Basemap erzeugen* für den Bearbeitungsbereich → **MBTiles**.
- Sinnvolle Zoomstufen (z. B. bis ~1:1.000) und nur den Ausschnitt der Flächen plus Puffer wählen, sonst
  wird die Datei groß.

## 3. Projekt packen und übertragen

- *QFieldSync ▸ Projekt für QField packen* → Modus **„Cloud"** (QFieldCloud) oder
  **„Kabel/Ordner"** (Export in einen Ordner, dann auf das Gerät kopieren).
- Lege fest, welche Layer **offline-editierbar** sind (deine Erfassungs-/Notizlayer) und
  welche nur Referenz sind (Parzellen, DOP) – Referenzlayer schreibgeschützt lassen.

## 4. Im Feld (QField)

- **GPS-Punkt erfassen:** neues Punkt-Feature, Standort über internes/externes GPS. Für
  belastbare Einmessung ein externes RTK-/SBAS-GNSS koppeln (Bluetooth), QField nutzt die
  NMEA-Position automatisch.
- **Geometrie prüfen/aufnehmen:** Grenze ablaufen oder Eckpunkte stehend einmessen; Flächen
  per „Aufzeichnen" digitalisieren.
- **Belegfotos:** Foto-Attribut am Feature – QField speichert das Bild verknüpft; mit
  aktiviertem Geotagging als Nachweis für das **Flächenmonitoring (Satellitenüberwachung)**
  nutzbar, wenn das Amt einen Vor-Ort-Beleg verlangt.
- Notizen/Status über die vorbereiteten Wertelisten setzen.

## 5. Zurücksynchronisieren

- *QFieldSync ▸ Vom QField synchronisieren* (bzw. QFieldCloud-Sync). Die im Feld erfassten
  Punkte, Fotos und Geometrieänderungen kommen in dein QGIS-Projekt zurück.
- Befunde dann **im Agrarantrag BB** umsetzen (Parzellengrenze korrigieren, Nutzungscode
  ändern, NBF abgrenzen). QField/QGIS liefern die belastbare Vor-Ort-Evidenz, die amtliche
  Geometrie wird im Antragsprogramm gepflegt.

## 6. Typische Einsätze

- Kontrolle, ob die beantragte Parzelle der tatsächlichen Bewirtschaftung entspricht
  (Grenzverlauf, neue Hindernisse, NBF wie Mieten/Wege).
- Einmessen von ÖR-1-Elementen (Brache/Blühstreifen/Altgrasstreifen) und Pufferstreifen.
- Dokumentation von Schad-/Auswinterungsflächen mit Foto + GPS für die Meldung.
- Vorbereitung auf eine Vor-Ort-Kontrolle / Reaktion auf eine Monitoring-Ampel (gelb/rot).
