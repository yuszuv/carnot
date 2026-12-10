#!/usr/bin/env python3
"""Find the scale and projection of a map from control points — do not trust its scale bar.

Needs: Python 3, numpy, pyproj.

Give at least three well-spread points whose position on the sheet (mm from the top-left corner, measured on the
rectified image) and whose real coordinates (lon, lat) you know — stations, church towers, bridges. For each candidate
projection the script fits a similarity transform (scale, rotation, shift) and reports the scale, the rotation and the
residuals. The projection the map was drawn in is the one where the rotation is ≈ 0 and the residuals are smallest.
Transverse Mercator is scanned over central meridians; a few common national and European CRSs are added.

    python3 frame_fit.py --point "Neuruppin=103.2,192.9,12.8112,52.9293" \\
                         --point "Frankfurt (Oder)=380.9,336.1,14.5465,52.3376" \\
                         --point "Cottbus Hbf=344.8,486.0,14.3268,51.7502" [--scale 450000] [--json fit.json]

With --scale the frame at that (rounded) scale is reported too: rotation 0 in the winning projection, centred on the
points' centroid, with its residuals — the frame a map build should use. Landpartie (Dec 2026): the poster's own bar read
1:506 000, the content was 1:436 000 in a TM at 12° E (rotation 0.04°, residuals ≤ 3.8 mm).
"""
import argparse, json, math, sys

import numpy as np
from pyproj import Transformer

EXTRA = {"EPSG:25832 (UTM 32N)": "EPSG:25832", "EPSG:25833 (UTM 33N)": "EPSG:25833", "EPSG:3035 (LAEA Europe)": "EPSG:3035",
         "EPSG:3034 (LCC Europe)": "EPSG:3034", "EPSG:3857 (Web Mercator)": "EPSG:3857", "EPSG:3844 (Stereo 70)": "EPSG:3844"}


def fit(xy, uv):
    """Similarity fit sheet = s·R·(X, −Y) + t; returns scale denominator (with metres → mm), rotation°, residuals mm, params."""
    A, b = [], []
    for (X, Y), (u, v) in zip(xy, uv):
        A += [[X, -Y, 1, 0], [-Y, -X, 0, 1]]
        b += [u, v]
    (a, bb, tx, ty), *_ = np.linalg.lstsq(np.array(A), np.array(b), rcond=None)
    res = [(a * X - bb * Y + tx - u, -bb * X - a * Y + ty - v) for (X, Y), (u, v) in zip(xy, uv)]
    return 1000 / math.hypot(a, bb), math.degrees(math.atan2(bb, a)), res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--point", action="append", required=True, help='"name=u_mm,v_mm,lon,lat" (at least three)')
    ap.add_argument("--meridians", default="3:30:0.5", help="TM central meridians to scan, from:to:step (default 3:30:0.5)")
    ap.add_argument("--scale", type=float, help="report the frame at this scale denominator (rotation 0, centred)")
    ap.add_argument("--json", help="write the result here")
    a = ap.parse_args()
    pts = []
    for p in a.point:
        name, nums = p.split("=", 1)
        u, v, lon, lat = map(float, nums.split(","))
        pts.append((name, u, v, lon, lat))
    if len(pts) < 3:
        ap.error("at least three points: two fix any similarity, the third tests it")
    uv = [(u, v) for _, u, v, _, _ in pts]

    cands = {}
    lo, hi, step = map(float, a.meridians.split(":"))
    for cm in np.arange(lo, hi + 1e-9, step):
        cands[f"TM {cm:g}° E"] = f"+proj=tmerc +lat_0=0 +lon_0={cm:g} +k=1 +x_0=500000 +y_0=0 +ellps=GRS80 +units=m +no_defs"
    cands.update(EXTRA)
    rows = []
    for label, crs in cands.items():
        try:
            T = Transformer.from_crs(4326, crs, always_xy=True)
            xy = [T.transform(lon, lat) for *_, lon, lat in pts]
        except Exception:
            continue
        scale, rot, res = fit(xy, uv)
        rms = math.sqrt(sum(dx * dx + dy * dy for dx, dy in res) / len(res))
        rows.append({"projection": label, "crs": crs, "scale": round(scale), "rotation_deg": round(rot, 3),
                     "rms_mm": round(rms, 2), "max_mm": round(max(math.hypot(*r) for r in res), 2)})
    rows.sort(key=lambda r: (abs(r["rotation_deg"]) > 0.3, abs(r["rotation_deg"]), r["rms_mm"]))
    print(f"{'projection':26} {'scale':>12} {'rotation':>9} {'rms':>7} {'max':>7}")
    for r in rows[:8]:
        print(f"{r['projection']:26} 1:{r['scale']:>10,} {r['rotation_deg']:>8.2f}° {r['rms_mm']:>5.2f}mm {r['max_mm']:>5.2f}mm")
    best = rows[0]
    print(f"\n→ best: {best['projection']} at 1:{best['scale']:,} (rotation {best['rotation_deg']}°). "
          "Residuals > 3 mm or no candidate near rotation 0: check the points, or the map is not a plain projection.")

    out = {"points": [{"name": n, "sheet_mm": [u, v], "lonlat": [lon, lat]} for n, u, v, lon, lat in pts],
           "candidates": rows[:8], "best": best}
    if a.scale:
        T = Transformer.from_crs(4326, best["crs"], always_xy=True)
        xy = [T.transform(lon, lat) for *_, lon, lat in pts]
        k = 1000 / a.scale
        mx, my = np.mean([x for x, _ in xy]), np.mean([y for _, y in xy])
        mu, mv = np.mean([u for u, _ in uv]), np.mean([v for _, v in uv])
        res = [(k * (X - mx) + mu - u, -k * (Y - my) + mv - v) for (X, Y), (u, v) in zip(xy, uv)]
        print(f"\nframe at 1:{a.scale:,.0f}, rotation 0, centred on the points:")
        for (n, *_), (dx, dy) in zip(pts, res):
            print(f"  {n:28} {dx:+6.1f} / {dy:+6.1f} mm")
        out["frame"] = {"scale": a.scale, "crs": best["crs"], "centre_lonlat": list(Transformer.from_crs(best["crs"], 4326, always_xy=True).transform(mx, my)),
                        "centre_sheet_mm": [round(mu, 2), round(mv, 2)], "residuals_mm": [[round(dx, 2), round(dy, 2)] for dx, dy in res]}
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2, ensure_ascii=False)
        print(f"→ {a.json}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows pipe defaults to cp1252, which has no "→"
    main()
