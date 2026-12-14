---
name: statistik-quellen
description: >-
  Findet amtliche und historische Statistik-/Regionaldaten (Tabellen, Zeitreihen)
  und bringt sie über den Gebietsschlüssel an Geometrie — Karten/Analysen je
  Land/Kreis/Gemeinde. Deutschland: destatis GENESIS (API), Regionalstatistik.de
  (Kreis/Gemeinde), Landesämter, Zensus 2022, Agrarstatistik (Anbauflächen,
  Landwirtschaftszählung, BLE-Nutzhanf), historische Jahrbücher/histat.
  EU: Eurostat (NUTS/LAU) + GISCO. Welt: Weltbank, UN WPP, FAOSTAT über ISO-Codes
  an Natural Earth. Rumänien: INS TEMPO, Zensus (SIRUTA). Join via
  AGS/Regionalschlüssel/NUTS/SIRUTA an VG250/GISCO (aus geodaten-quellen). Auch bei
  „Einwohner/Betriebe/Anbaufläche je Kreis/Gemeinde", „Zeitreihe seit …", „als
  Choroplethenkarte je Kreis", „Nutzhanf-Anbau". Achtet auf Geheimhaltung,
  Gebietsstände, Schlüsselformate. NICHT für: Geometrie/Karten-Layer
  (geodaten-quellen), Kartengestaltung (kartengestaltung), Genealogie/
  Ortsbevölkerung mit Personenbezug (banat-recherche).
---

# Statistik-Quellen — amtliche & historische Regionaldaten

## Wozu dieser Skill

Er findet **Zahlen** (Kennzahlen, Zeitreihen) aus der amtlichen und historischen
Statistik und bringt sie so aufbereitet zurück, dass man sie **an Geometrie
joinen** und daraus eine Karte oder Analyse machen kann — Einwohner, Betriebe,
Anbauflächen, Wirtschaft, Demografie je Bund/Land/Kreis/Gemeinde (bzw. NUTS/
județ/localitate im Ausland).

## Kernprinzip: Tabelle + Schlüssel + Geometrie

Der ganze Skill dreht sich um eine Kette:

> **Statistik-Tabelle** (Kennzahl **+ Gebietsschlüssel**) → **Join** an
> **Geometrie** (Verwaltungsgrenzen) → Karte/Analyse.

Arbeitsteilung mit den anderen Skills:
- **Dieser Skill** liefert die *Zahl* und den *Gebietsschlüssel* (AGS/Regional-
  schlüssel/NUTS/SIRUTA) und weiß, wie man beides verbindet.
- **`geodaten-quellen`** liefert die *Geometrie* (VG250 für DE, GISCO-NUTS für EU,
  UAT-Grenzen für RO, Natural Earth für die Welt).
- **`kartengestaltung`** macht das *Aussehen* (Choroplethen, Klassen, Legende).

Der Join selbst gehört hierher (`references/join-an-geometrie.md`), weil
Schlüsselformate und Fallstricke reine Statistik-Themen sind.

## Ehrlichkeit vor Vollständigkeit

Amtliche Statistik hat harte Grenzen, die der Skill dem Nutzer **sofort** sagen
soll, statt eine Zahl zu suggerieren, die es frei nicht gibt:

- **Statistische Geheimhaltung:** bei wenigen Einheiten (z. B. wenige Betriebe je
  Kreis) werden Werte gesperrt (`.` / `-` / `x`). Kleinräumige Fachdaten fehlen oft.
- **Räumliche/zeitliche Tiefe:** Regionalstatistik.de beginnt ~1995 (Gemeinde erst
  ab 2008); historische Kreisreihen sind die Ausnahme. Nutzhanf gibt es amtlich
  **nur Bund/Land (BLE), nicht Kreis**.
- **Gebietsstände & Schlüsselwechsel:** Gebietsreformen ändern AGS/NUTS — Statistik-
  Jahr und Geometrie-Stand müssen zusammenpassen.
- **Aggregate ≠ Personen:** Ethnie/Konfession je Ort historisch → das ist der
  Kultur-/Genealogie-Fall, gehört zu `banat-recherche`, nicht hierher.

## Arbeitsablauf

1. **Frage klären:** welche Kennzahl, welche Gebietsebene (Land/Kreis/Gemeinde/
   NUTS/localitate), welcher Zeitraum, Zeitpunkt oder Reihe?
2. **Quelle wählen** (Region → Referenzdatei): DE → `references/deutschland.md`;
   EU/RO/RS → `references/eu-international.md`; Welt → `references/welt.md`.
3. **Verfügbarkeit ehrlich prüfen** (Tiefe, Geheimhaltung, Zeitraum) — ggf. gleich
   sagen, wenn die gewünschte Auflösung amtlich nicht existiert.
4. **Tabelle holen** (Web-Export CSV/Excel oder API) — Schlüsselspalte als **Text**.
5. **An Geometrie joinen** nach `references/join-an-geometrie.md` (AGS/NUTS/SIRUTA).
6. **Belegen:** Quelle, Tabellencode, Stichjahr, Gebietsstand und Lizenz
   (`references/lizenzen.md`); gesperrte Werte als NoData kennzeichnen, nicht als 0.

## Referenzdateien

| Datei | Wann lesen |
|---|---|
| `references/deutschland.md` | DE: destatis GENESIS-Online (API), Regionalstatistik.de (Kreis/Gemeinde), Landesämter (RLP, Berlin-BB), Zensus 2022, Agrarstatistik (Bodennutzung 41241, Landwirtschaftszählung, BLE-Nutzhanf), historische Statistik (histat, Jahrbücher). Inkl. Nutzhanf-Kochrezept. |
| `references/eu-international.md` | EU: Eurostat (NUTS/LAU, REST-API, GISCO-Grenzen). Rumänien: INS TEMPO-Online, Zensus 2021, SIRUTA + RO-Geometrie. Serbien (RZS) kurz. |
| `references/welt.md` | Welt: Zahlen je Land (Weltbank-API, UN WPP, FAOSTAT, Our World in Data), Kochrezept Rand-Tafel (Land, Hauptstadt, Fläche, Einwohner, Flagge), Stichjahr. |
| `references/join-an-geometrie.md` | Der Join: Struktur von AGS/Regionalschlüssel(RS)/NUTS/SIRUTA/ISO 3166, Join-Workflow in QGIS an VG250/GISCO, Fallstricke (führende Nullen, AGS↔ARS, Gebietsreformen, Geheimhaltung, Namens-Joins vermeiden), CRS. |
| `references/lizenzen.md` | Lizenz und Quellenangabe je Quelle (dl-de/by-2-0, Eurostat, GISCO nur nicht kommerziell, histat, Rumänien, Serbien, GADM, Welt). Vor jeder Veröffentlichung. |

## Abgrenzung

- **Geometrie/Karten-Layer** (Verwaltungsgrenzen, Orthophotos, WMS/WFS) →
  `geodaten-quellen`. Dieser Skill nennt VG250/GISCO nur als *Join-Ziel*.
- **Aussehen** der Karte → `kartengestaltung`.
- **Ortsbevölkerung mit Personen-/Kulturbezug, Ethnie/Konfession historisch,
  Ahnenforschung** → `banat-recherche`. Hier geht es um *aggregierte amtliche
  Kennzahlen* zur Analyse/Kartierung.
- Fachliche Bewertung der Zahlen → die jeweiligen Fach-Skills.
