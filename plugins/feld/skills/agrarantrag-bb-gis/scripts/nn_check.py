#!/usr/bin/env python3
"""
nn_check.py – Plausibilitätsprüfung für Nutzungsnachweis-Exporte des
Agrarantrag Brandenburg (data-experts). Liest den Export-Ordner mit den
Shapefiles (*_parzellen, *_teilflaechen) und gibt einen lesbaren Prüfbericht aus.

Geprüft wird Geometrie- und Flächenplausibilität (siehe references/plausibilitaetspruefung.md):
  - CRS-/Encoding-Hinweise (erwartet EPSG:25833, ISO-8859-1)
  - ungültige Geometrien
  - Überlappungen zwischen eigenen Parzellen
  - Differenz Geometriefläche <-> Attributfläche (FLAECHE)
  - Quersumme HNF-Teilflächen je Parzelle vs. Parzellenfläche

Bewusst abhängigkeitsarm: nur pyshp + shapely.
    pip install pyshp shapely        # oder: pacman -S python-shapely

Aufruf:
    python nn_check.py /pfad/zum/nn-export-ordner
"""
import sys
import os
import glob

try:
    import shapefile  # pyshp
    from shapely.geometry import shape
    from shapely.strtree import STRtree
    from shapely.validation import explain_validity
except ImportError as e:
    sys.exit(f"Fehlende Abhängigkeit: {e}. Bitte `pip install pyshp shapely` ausführen.")

ENCODING = "ISO-8859-1"           # data-experts-Shapefiles
EXPECT_EPSG = "25833"             # ETRS89 / UTM 33N
AREA_TOL_M2 = 1.0                 # Toleranz Geometrie vs. Attributfläche (m²)


def find_layer(folder, suffix):
    hits = glob.glob(os.path.join(folder, f"*_{suffix}.shp"))
    return hits[0] if hits else None


def check_prj(shp_path, warnings):
    prj = shp_path[:-4] + ".prj"
    if not os.path.exists(prj):
        warnings.append(f"Keine .prj zu {os.path.basename(shp_path)} – CRS unbekannt, EPSG:25833 manuell setzen.")
        return
    txt = open(prj, encoding="utf-8", errors="ignore").read()
    norm = txt.lower().replace("_", " ")   # ESRI-WKT schreibt ETRS_1989_UTM_Zone_33N
    if EXPECT_EPSG not in txt and "utm zone 33n" not in norm:
        warnings.append(f"{os.path.basename(shp_path)}: CRS scheint nicht EPSG:25833 zu sein – prüfen!")


def load(shp_path):
    """Liefert Liste (record_dict, shapely_geom)."""
    r = shapefile.Reader(shp_path, encoding=ENCODING)
    fields = [f[0] for f in r.fields[1:]]
    out = []
    for sr in r.iterShapeRecords():
        rec = dict(zip(fields, list(sr.record)))
        geom = None
        try:
            if sr.shape.shapeType != 0 and sr.shape.points:
                geom = shape(sr.shape.__geo_interface__)
        except Exception:
            geom = None
        out.append((rec, geom))
    return fields, out


def hdr(title):
    print("\n" + title)
    print("-" * len(title))


def main():
    if len(sys.argv) < 2:
        sys.exit("Aufruf: python nn_check.py /pfad/zum/nn-export-ordner")
    folder = sys.argv[1]
    if not os.path.isdir(folder):
        sys.exit(f"Ordner nicht gefunden: {folder}")

    warnings, blockers = [], []
    parz_shp = find_layer(folder, "parzellen")
    tf_shp = find_layer(folder, "teilflaechen")
    if not parz_shp:
        sys.exit("Keine *_parzellen.shp im Ordner gefunden.")

    print("=" * 60)
    print(" Nutzungsnachweis-Prüfung (Agrarantrag BB)")
    print(" Ordner:", folder)
    print("=" * 60)

    check_prj(parz_shp, warnings)
    if tf_shp:
        check_prj(tf_shp, warnings)

    _, parz = load(parz_shp)

    # --- Überblick ---
    hdr("Überblick")
    total = sum(g.area for _, g in parz if g) / 10000
    print(f"Parzellen: {len(parz)}   Gesamtfläche (Geometrie): {total:,.4f} ha")
    if tf_shp:
        _, tf = load(tf_shp)
        arts = {}
        for rec, _ in tf:
            arts[rec.get("ART", "?")] = arts.get(rec.get("ART", "?"), 0) + 1
        print(f"Teilflächen: {len(tf)}   ART-Verteilung: {arts}")
    else:
        tf = []
        warnings.append("Keine *_teilflaechen.shp gefunden – Quersummen-Prüfung übersprungen.")

    # --- Ungültige Geometrien ---
    hdr("Geometrie-Gültigkeit")
    invalid = 0
    for rec, g in parz:
        if g is None:
            blockers.append(f"Parzelle {rec.get('NAME', rec.get('NUMMER'))}: keine/leere Geometrie.")
            continue
        if not g.is_valid:
            invalid += 1
            blockers.append(f"Parzelle {rec.get('NAME', rec.get('NUMMER'))}: ungültig – {explain_validity(g)}")
    print("Ungültige Parzellengeometrien:", invalid)

    # --- Überlappungen zwischen Parzellen ---
    hdr("Überlappungen zwischen Parzellen")
    geoms = [(rec, g) for rec, g in parz if g and g.is_valid]
    tree = STRtree([g for _, g in geoms])
    seen = set()
    overlaps = 0
    for i, (rec_i, g_i) in enumerate(geoms):
        for j in tree.query(g_i):
            if j <= i:
                continue
            rec_j, g_j = geoms[j]
            if g_i.intersects(g_j):
                inter = g_i.intersection(g_j)
                a = getattr(inter, "area", 0)
                if a > 0.5:  # > 0,5 m² echte Überlappung (Slivers ignorieren)
                    overlaps += 1
                    key = tuple(sorted((i, j)))
                    if key not in seen:
                        seen.add(key)
                        blockers.append(
                            f"Überlappung {rec_i.get('NAME', rec_i.get('NUMMER'))} <-> "
                            f"{rec_j.get('NAME', rec_j.get('NUMMER'))}: {a:,.1f} m²")
    print("Überlappungspaare (> 0,5 m²):", len(seen))

    # --- Fläche Geometrie vs. Attribut ---
    hdr("Geometriefläche vs. Attribut FLAECHE")
    diffs = 0
    for rec, g in parz:
        if g is None or "FLAECHE" not in rec or rec["FLAECHE"] in (None, ""):
            continue
        try:
            attr_m2 = float(rec["FLAECHE"]) * 10000
        except (TypeError, ValueError):
            continue
        d = abs(g.area - attr_m2)
        if d > AREA_TOL_M2:
            diffs += 1
            warnings.append(
                f"Parzelle {rec.get('NAME', rec.get('NUMMER'))}: Geometrie {g.area/10000:.4f} ha "
                f"vs. Attribut {float(rec['FLAECHE']):.4f} ha (Δ {d:,.1f} m²)")
    print(f"Parzellen mit Flächendifferenz > {AREA_TOL_M2:.0f} m²:", diffs)

    # --- Quersumme HNF-Teilflächen je Parzelle ---
    if tf:
        hdr("Quersumme: Σ HNF-Teilflächen je Parzelle vs. Parzellenfläche")
        # Teilflächennummer "1234.01" -> Parzellennummer 1234
        hnf_sum = {}
        for rec, g in tf:
            if rec.get("ART") != "HNF":
                continue
            num = str(rec.get("NUMMER", ""))
            pid = num.split(".")[0]
            ha = None
            try:
                ha = float(rec.get("FLAECHE"))
            except (TypeError, ValueError):
                ha = g.area / 10000 if g else 0
            hnf_sum[pid] = hnf_sum.get(pid, 0) + (ha or 0)
        mism = 0
        for rec, g in parz:
            pid = str(rec.get("NUMMER"))
            if pid not in hnf_sum:
                continue
            try:
                pf = float(rec.get("FLAECHE"))
            except (TypeError, ValueError):
                continue
            d = abs(pf - hnf_sum[pid])
            # NBF/LE/NN erklären Differenzen; nur grobe Ausreißer melden (> 0,01 ha)
            if d > 0.01:
                mism += 1
                warnings.append(
                    f"Parzelle {rec.get('NAME', pid)}: Σ HNF {hnf_sum[pid]:.4f} ha vs. "
                    f"Parzelle {pf:.4f} ha (Δ {d:.4f} ha – durch NBF/LE/NN erklärbar? sonst prüfen)")
        print("Parzellen mit auffälliger Quersumme (Δ > 0,01 ha):", mism)

    # --- Bericht ---
    print("\n" + "=" * 60)
    print(f" ERGEBNIS: {len(blockers)} Blocker, {len(warnings)} Hinweise")
    print("=" * 60)
    if blockers:
        hdr("BLOCKER (Ablehnung/Kürzung/Sanktion möglich)")
        for b in blockers:
            print("  •", b)
    if warnings:
        hdr("HINWEISE (prüfen/optimieren)")
        for w in warnings:
            print("  •", w)
    if not blockers and not warnings:
        print("\nKeine maschinell erkennbaren Auffälligkeiten. Fachliche Liste in "
              "references/plausibilitaetspruefung.md trotzdem durchgehen.")


if __name__ == "__main__":
    main()
