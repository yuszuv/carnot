# Changelog

Was sich wann geändert hat. Das *Warum* steht in [docs/entscheidungen.md](../../docs/entscheidungen.md).
Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach
[SemVer](https://semver.org/lang/de/) und gelten für das Plugin `feld`.

Faustregel: Jede Änderung, die bei Nutzern ankommen soll, hebt die Version in
`plugins/feld/.claude-plugin/plugin.json` und bekommt hier einen Eintrag.

## [0.2.0] - 2026-12-05

Bis 2026-12-05 hieß das Plugin `hof-skills`, und der Stand vom 2026-08-14 wurde ohne Versionssprung als 0.1.0 ausgeliefert.

### Changed
- Plugin heißt `feld` statt `hof-skills`.
- Skripte von `geodaten-quellen` sind ausführbar.
- Die Description von `geodaten-quellen` ist gekürzt.
- `BLUEPRINT.md` wurde zu `docs/landkarte.md`; `ANLEITUNG.md` und die ZIP-/Release-Anleitung sind entfallen.

## [0.1.0] - 2026-08-07

Erste Version. Am 2026-08-14 wurde nachgelegt, ohne die Version zu heben; beides steht hier.

### Added
- Marketplace `carnot` mit Plugin `hof-skills`.
- Skill `geodaten-quellen`: Quellen für Bund, Brandenburg, Rheinland-Pfalz/Loreley,
  Banat/Rumänien, global offene Daten, Naturschutz/Schutzgebiete, weitere Themen;
  Aufbereitung/Export, QGIS/QField-Integration.
- Skripte: `bbox_from_place.py`, `make_qlr.py`, `wfs_to_gpkg.sh`, `to_web_geojson.sh`.
- (2026-08-14) Referenzen `verkehr-bahn`, `arten-biodiversitaet`, `datensaetze-entdecken`
  (INSPIRE-Discovery); Humus/Boden-Kohlenstoff in `weitere-themen`.
- (2026-08-14) `BLUEPRINT.md` (Skill-Landkarte), `ANLEITUNG.md` (Anleitung für das Team), `LICENSE` (MIT).

### Fixed
- (2026-08-14) INSPIRE-Angaben in `geodaten-quellen`.
