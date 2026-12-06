# Reading the scripts as a Ruby developer

The scripts are Python because OpenCV, scikit-image and PyQGIS live there. They keep to plain idioms
(no nested comprehensions, no metaclasses, no stacked decorators, type hints on functions). What
still looks foreign is numpy. The closest Ruby relative is Numo::NArray.

| Python | Ruby | note |
|---|---|---|
| `d = {"a": 1}` · `d["a"]` · `d.get("a", 0)` | `h = {"a" => 1}` · `h["a"]` · `h.fetch("a", 0)` | dict = Hash |
| `for x in xs:` | `xs.each do \|x\|` | |
| `for i, x in enumerate(xs):` | `xs.each_with_index do \|x, i\|` | |
| `[f(x) for x in xs]` | `xs.map { \|x\| f(x) }` | used only one level deep |
| `max(xs, key=lambda x: x.size)` | `xs.max_by(&:size)` | |
| `xs.sort(key=..., reverse=True)` | `xs.sort_by!{…}.reverse!` | |
| `f"{x:.2f}"` | `format("%.2f", x)` / `"#{x}"` | f-string |
| `with open(p) as f:` | `File.open(p) do \|f\|` | closes the file at the end |
| `def f(x: str) -> int:` | `def f(x)` | annotations only, nothing is enforced |
| `dict.fromkeys(xs)` → list | `xs.uniq` | order-preserving de-duplication |

## numpy

An image is an array of shape `(height, width, 3)`: rows first, then columns, then R, G, B.

| numpy | meaning |
|---|---|
| `rgb[y, x]` | one pixel (row y, column x) |
| `rgb[y:y + h, x:x + w]` | a crop — a view, not a copy |
| `lab[..., 0]` | the first channel of every pixel (`...` = all leading axes) |
| `w[..., None]` | adds an axis of length 1, so a `(h, w)` weight multiplies a `(h, w, 3)` image channel by channel |
| `mask = L > 0.9` | a boolean array of the same shape — one true/false per pixel |
| `rgb[mask]` | all pixels where the mask is true, as a list of colours `(n, 3)` |
| `winner[mask] = i` | set those pixels only |
| `a @ M.T` | matrix product (every colour times a 3×3 matrix) |
| `np.median(px, axis=0)` | median per channel over all pixels |
| `np.linalg.norm(a - b, axis=-1)` | Euclidean distance per pixel — ΔE in OKLab |
| `np.ogrid[:H, :W]` | row and column index arrays, to build masks like a circle |
| `np.quantile(v, 0.97)` | the value below which 97 % of v lie |

OpenCV (`cv2`) functions take and return such arrays; `cv2.findHomography`, `cv2.warpPerspective`
and `cv2.SIFT_create` do the geometry, the rest is numpy.
