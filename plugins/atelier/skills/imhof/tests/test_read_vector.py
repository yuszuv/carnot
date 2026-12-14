"""Tests for read_vector.py: fills, strokes and type from SVG maps and vector PDF.

Run: python3 -m unittest discover -s tests

The SVG and the PDF are written by the tests themselves (a minimal PDF with hand-computed xref offsets), so the
expected values are known.

For a Ruby reader: `skipUnless` skips a test class when the condition is false (like `skip unless defined?(Gem)`);
`subprocess.run` is `Open3.capture3`.
"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "read_vector.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import read_vector  # noqa: E402
HAS_PDFPLUMBER = importlib.util.find_spec("pdfplumber") is not None


def minimal_pdf(content: bytes, resources: bytes = b"") -> bytes:
    """A one-page PDF, 200 x 100 pt, with Helvetica as /F1; `resources` adds entries to the resource dictionary."""
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 100] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> "
        + resources + b" >> >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += str(number).encode() + b" 0 obj\n" + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 " + str(len(objects) + 1).encode() + b"\n0000000000 65535 f \n"
    for offset in offsets:
        out += ("%010d 00000 n \n" % offset).encode()
    out += (b"trailer\n<< /Size " + str(len(objects) + 1).encode() + b" /Root 1 0 R >>\nstartxref\n"
            + str(xref).encode() + b"\n%%EOF\n")
    return bytes(out)


def run_script(path: str, out: str, *args):
    result = subprocess.run([sys.executable, SCRIPT, path, "--out", out, *args], capture_output=True)
    return result


def read(path: str, tmp: str, *args) -> dict:
    out = os.path.join(tmp, "out")
    result = run_script(path, out, *args)
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
    with open(os.path.join(out, "vector.json"), encoding="utf-8") as f:
        return json.load(f)


def write(tmp: str, name: str, data, mode="w") -> str:
    path = os.path.join(tmp, name)
    with open(path, mode, **({"encoding": "utf-8"} if mode == "w" else {})) as f:
        f.write(data)
    return path


SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="100mm" viewBox="0 0 1000 500">
<style>.w{fill:#AAD3DF}</style>
<rect id="water-1" class="w" x="0" y="0" width="10" height="10"/>
<g transform="scale(2)" stroke="#3C3955" stroke-width="0.5">
  <path id="road-1" d="M0 0 L10 10" fill="none"/>
  <path d="M0 0 L5 5" style="fill:none"/>
</g>
<text id="label-1" x="5" y="5" style="font-family:'Source Sans 3', sans-serif;font-size:30px" fill="#000">Kieselbach</text>
</svg>"""


class SvgTest(unittest.TestCase):
    def test_svg_classes_inheritance_and_transform(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.svg", SVG), tmp)
        self.assertEqual(data["kind"], "svg")
        self.assertEqual(data["units"], "mm")
        self.assertAlmostEqual(data["mm_per_unit"], 0.2)
        fill = next(f for f in data["fills"] if f["hex"] == "#aad3df")
        self.assertIn("water-1", fill["examples"])
        stroke = next(s for s in data["strokes"] if s["hex"] == "#3c3955")
        self.assertAlmostEqual(stroke["width_mm"], 0.2, places=2)     # 0.5 x 2 x 0.2
        self.assertEqual(stroke["count"], 2)
        self.assertIn("road-1", stroke["examples"])
        self.assertIn("path#2", stroke["examples"])                   # no id: path#n counts the paths

    def test_svg_type_is_read_with_family_and_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.svg", SVG), tmp)
        entry = data["type"][0]
        self.assertEqual(entry["family"], "Source Sans 3")
        self.assertEqual(entry["hex"], "#000000")
        self.assertIn("label-1", entry["examples"])
        self.assertAlmostEqual(entry["size_pt"], 30 * 0.2 / 25.4 * 72, places=1)   # 30 px x 0.2 mm/px

    def test_svg_without_physical_size_reports_user_units(self):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
               '<path d="M0 0L1 1" stroke="#112233" stroke-width="2" fill="none"/></svg>')
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.svg", svg), tmp)
        self.assertEqual(data["units"], "user")
        self.assertIsNone(data["mm_per_unit"])
        self.assertIsNone(data["strokes"][0]["width_mm"])
        self.assertEqual(data["strokes"][0]["width_user"], 2.0)
        self.assertTrue(any("--sheet-mm" in note for note in data["notes"]))

    def test_sheet_mm_gives_the_scale(self):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 50">'
               '<path d="M0 0L1 1" stroke="#112233" stroke-width="2" fill="none"/></svg>')
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.svg", svg), tmp, "--sheet-mm", "200x100")
        self.assertEqual(data["units"], "mm")
        self.assertAlmostEqual(data["mm_per_unit"], 2.0)
        self.assertAlmostEqual(data["strokes"][0]["width_mm"], 4.0)

    def test_non_uniform_scale_gives_a_note(self):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm" viewBox="0 0 100 100">'
               '<g transform="scale(2 1)"><path d="M0 0L1 1" stroke="#112233" stroke-width="1"/></g></svg>')
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.svg", svg), tmp)
        self.assertTrue(any("non-uniform" in note for note in data["notes"]))

    def test_stroke_width_with_a_unit_is_converted(self):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm">'      # no viewBox: 1 unit = 1 px
               '<path d="M0 0L1 1" style="stroke:#112233;stroke-width:0.35mm"/></svg>')
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.svg", svg), tmp)
        self.assertEqual(data["units"], "mm")
        self.assertAlmostEqual(data["strokes"][0]["width_mm"], 0.35, places=2)
        css = svg.replace('<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm">',
                          '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm" viewBox="0 0 100 100">')
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.svg", css), tmp)
        self.assertAlmostEqual(data["strokes"][0]["width_mm"], 1.32, places=2)     # 0.35 mm = 1.32 px = 1.32 units

    def test_stroke_width_in_percent_gives_a_note(self):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm" viewBox="0 0 100 100">'
               '<path d="M0 0L1 1" stroke="#112233" stroke-width="50%"/></svg>')
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.svg", svg), tmp)
        self.assertEqual(data["strokes"], [])
        self.assertTrue(any("stroke width not read" in note for note in data["notes"]))

    def test_references_count_elements_inside_defs_too(self):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm" viewBox="0 0 100 100">'
               '<defs><clipPath id="c"><path d="M0 0L9 9"/></clipPath></defs>'
               '<path d="M0 0L1 1" stroke="#112233"/></svg>')
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.svg", svg), tmp)
        self.assertEqual(data["strokes"][0]["examples"], ["path#2"])

    def test_pixel_size_with_viewbox_is_no_physical_size(self):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="800px" height="800px" viewBox="0 0 100 100">'
               '<path d="M0 0L1 1" stroke="#112233" stroke-width="2"/></svg>')
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.svg", svg), tmp)
        self.assertEqual(data["units"], "user")
        self.assertIsNone(data["width_mm"])
        self.assertTrue(any("--sheet-mm" in note for note in data["notes"]))

    def test_width_without_viewbox_is_a_defined_size(self):
        svg = '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="50mm"><path d="M0 0L1 1" stroke="#112233"/></svg>'
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.svg", svg), tmp)
        self.assertEqual(data["units"], "mm")
        self.assertAlmostEqual(data["mm_per_unit"], 25.4 / 96)
        self.assertEqual(data["width_mm"], 100.0)

    def test_pixel_size_without_viewbox_is_scaled_by_sheet_mm(self):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="800" height="400">'
               '<path d="M0 0L1 1" stroke="#112233" stroke-width="2"/></svg>')
        with tempfile.TemporaryDirectory() as tmp:
            path = write(tmp, "map.svg", svg)
            data = read(path, tmp, "--sheet-mm", "200x100")
            bare = read(path, tmp)
        self.assertEqual(data["units"], "mm")
        self.assertAlmostEqual(data["mm_per_unit"], 0.25)
        self.assertAlmostEqual(data["strokes"][0]["width_mm"], 0.5)
        self.assertFalse(any("ignored" in note for note in data["notes"]))
        self.assertEqual(bare["units"], "user")
        self.assertTrue(any("give --sheet-mm" in note for note in bare["notes"]))

    def test_height_is_derived_from_the_viewbox_aspect(self):
        svg = '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" viewBox="0 0 200 100"><path d="M0 0L1 1" stroke="#112233"/></svg>'
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.svg", svg), tmp)
        self.assertEqual(data["height_mm"], 50.0)

    def test_sheet_mm_without_anything_to_relate_it_to_is_named_as_ignored(self):
        svg = '<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0L1 1" stroke="#112233"/></svg>'
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.svg", svg), tmp, "--sheet-mm", "200x100")
        self.assertEqual(data["units"], "user")
        self.assertTrue(any("--sheet-mm ignored" in note for note in data["notes"]))
        self.assertFalse(any("give --sheet-mm" in note for note in data["notes"]))

    def test_markdown_tables_are_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            read(write(tmp, "map.svg", SVG), tmp)
            with open(os.path.join(tmp, "out", "vector.md"), encoding="utf-8") as f:
                text = f.read()
        self.assertIn("#aad3df", text)
        self.assertIn("Source Sans 3", text)


USE_SVG = """<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
     width="100mm" height="100mm" viewBox="0 0 100 100">
<defs><symbol id="well"><circle r="2" fill="#aa0000" stroke="#123456" stroke-width="1"/></symbol></defs>
<use id="well-north" href="#well" x="10" y="10"/>
<use xlink:href="#well" x="20" y="20" transform="scale(2)"/>
<use href="#nowhere"/>
</svg>"""


class SvgUseTest(unittest.TestCase):
    def test_use_instances_of_a_symbol_are_followed(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.svg", USE_SVG), tmp)
        fill = next(f for f in data["fills"] if f["hex"] == "#aa0000")
        self.assertEqual(fill["count"], 2)
        self.assertEqual(fill["examples"], ["well-north", "use#2"])      # the use's id, else use#n
        strokes = {s["width_mm"]: s for s in data["strokes"] if s["hex"] == "#123456"}
        self.assertEqual(sorted(strokes), [1.0, 2.0])                    # the use's transform scales the width
        self.assertEqual(strokes[2.0]["examples"], ["use#2"])

    def test_unresolvable_use_gives_a_note(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.svg", USE_SVG), tmp)
        self.assertTrue(any("<use>" in n and "#nowhere" in n for n in data["notes"]), data["notes"])

    def test_use_inherits_its_style_and_a_recursive_use_stops(self):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm" viewBox="0 0 100 100">'
               '<defs><g id="loop"><rect width="1" height="1"/><use href="#loop"/></g></defs>'
               '<use href="#loop" fill="#00aa00"/></svg>')
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.svg", svg), tmp)
        fill = next(f for f in data["fills"] if f["hex"] == "#00aa00")
        self.assertEqual(fill["count"], 1)
        self.assertTrue(any("recursive" in n for n in data["notes"]), data["notes"])

    def test_symbol_viewbox_scales_to_the_use_size(self):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm" viewBox="0 0 100 100">'
               '<symbol id="s" viewBox="0 0 10 10"><path d="M0 0L1 1" stroke="#112233" stroke-width="1"/></symbol>'
               '<use href="#s" width="20" height="20"/></svg>')
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.svg", svg), tmp)
        self.assertAlmostEqual(data["strokes"][0]["width_mm"], 2.0)

    def test_use_multiplies_symbol_opacity(self):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm" viewBox="0 0 100 100">'
               '<symbol id="s" opacity="0.5"><rect id="in-symbol" width="1" height="1" fill="#228b22"/></symbol>'
               '<use id="u1" href="#s"/>'
               '<use id="u2" href="#s" opacity="0.5"/>'
               '<g opacity="0.5"><use id="u3" href="#s" fill-opacity="0.5"/></g></svg>')
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.svg", svg), tmp)
        opacities = sorted(f["opacity"] for f in data["fills"])
        # the symbol's 0.5 alone, times the use's 0.5, times a group's 0.5 and the fill-opacity's 0.5
        self.assertEqual(opacities, [0.125, 0.25, 0.5])
        self.assertTrue(any("opacity" in n for n in data["notes"]), data["notes"])

    def test_use_xy_with_units(self):
        def offset(x, y):
            return read_vector.use_offset(ET.fromstring(f'<use x="{x}" y="{y}"/>'))
        self.assertEqual(offset("10", "20"), (10.0, 20.0))
        self.assertEqual(offset("96px", "0"), (96.0, 0.0))
        mm = 96 / 25.4                                        # CSS: 1 mm = 96/25.4 user units, as for stroke-width
        x, y = offset("10mm", "2.54cm")
        self.assertAlmostEqual(x, 10 * mm)
        self.assertAlmostEqual(y, 96.0)
        self.assertEqual(offset("50%", ""), (0.0, 0.0))         # not plain lengths: no offset, as before
        self.assertEqual(read_vector.use_offset(ET.fromstring("<use/>")), (0.0, 0.0))

    def test_use_with_unit_offsets_is_still_read(self):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm" viewBox="0 0 100 100">'
               '<symbol id="s"><circle r="2" fill="#aa0000"/></symbol><use href="#s" x="10mm" y="5mm"/></svg>')
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.svg", svg), tmp)
        self.assertEqual(data["fills"][0]["count"], 1)


class SvgOpacityTest(unittest.TestCase):
    def test_fill_opacity_is_recorded(self):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm" viewBox="0 0 100 100">'
               '<rect id="forest" width="10" height="10" fill="#228b22" fill-opacity="0.3"/>'
               '<rect id="field" width="10" height="10" fill="#228b22"/>'
               '<g opacity="0.5"><rect id="meadow" width="10" height="10" style="fill:#228b22;fill-opacity:50%"/></g>'
               '</svg>')
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.svg", svg), tmp)
        by_example = {f["examples"][0]: f for f in data["fills"]}
        self.assertAlmostEqual(by_example["forest"]["opacity"], 0.3)
        self.assertAlmostEqual(by_example["field"]["opacity"], 1.0)
        self.assertAlmostEqual(by_example["meadow"]["opacity"], 0.25)     # group opacity times fill-opacity
        self.assertTrue(any("opacity" in n for n in data["notes"]), data["notes"])


@unittest.skipUnless(HAS_PDFPLUMBER, "needs pdfplumber (make deps-vector)")
class PdfTest(unittest.TestCase):
    ONE_SPOT = (b"/ColorSpace << /CS0 [/Separation /PANTONE#20185#20C /DeviceCMYK "
                b"<< /FunctionType 2 /Domain [0 1] /C0 [0 0 0 0] /C1 [0 0.9 0.76 0] /N 1 >>] >>")

    def test_pdf_cmyk_fill_and_font(self):
        content = b"0 0 1 0 k 10 10 100 50 re f\n0.5 w 1 0 0 RG 0 0 m 100 0 l S\nBT /F1 9 Tf 20 70 Td (Ab) Tj ET"
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.pdf", minimal_pdf(content), "wb"), tmp)
        self.assertEqual(data["kind"], "pdf")
        self.assertEqual(data["units"], "mm")
        fill = next(f for f in data["fills"] if f["cmyk"] == [0, 0, 1, 0])
        self.assertTrue(fill["examples"][0].startswith("p1:rect#"))
        stroke = data["strokes"][0]
        self.assertAlmostEqual(stroke["width_mm"], 0.176, places=2)
        self.assertEqual(stroke["cmyk"], None)         # 1 0 0 RG is RGB: red
        self.assertEqual(stroke["hex"], "#ff0000")
        entry = data["type"][0]
        self.assertEqual(entry["family"], "Helvetica")
        self.assertEqual(entry["size_pt"], 9.0)

    def test_pdf_transparency_gives_a_note(self):
        content = b"/GS0 gs 0 0 1 0 k 10 10 100 50 re f"
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.pdf", minimal_pdf(content, b"/ExtGState << /GS0 << /ca 0.3 >> >>"), "wb"),
                        tmp)
        self.assertTrue(any("transparency" in n and "0.3" in n for n in data["notes"]), data["notes"])
        self.assertIsNone(data["fills"][0]["opacity"])                   # not read per object

    def test_pdf_spot_colour_named(self):
        resources = (b"/ColorSpace << /CS0 [/Separation /PANTONE#20185#20C /DeviceCMYK "
                     b"<< /FunctionType 2 /Domain [0 1] /C0 [0 0 0 0] /C1 [0 0.9 0.76 0] /N 1 >>] >>")
        content = b"/CS0 cs 0.5 scn 10 10 100 50 re f"
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.pdf", minimal_pdf(content, resources), "wb"), tmp)
        self.assertEqual(data["spot_colours"][0]["name"], "PANTONE 185 C")
        self.assertEqual(data["spot_colours"][0]["alternate_cmyk"], [0, 0.9, 0.76, 0])
        fill = next(f for f in data["fills"] if f.get("tint") == 0.5)
        self.assertEqual(fill["spot"], "PANTONE 185 C")

    def test_pdf_tint_with_two_separations_has_no_spot(self):
        resources = (b"/ColorSpace << /CS0 [/Separation /Red /DeviceCMYK "
                     b"<< /FunctionType 2 /Domain [0 1] /C0 [0 0 0 0] /C1 [0 1 1 0] /N 1 >>] "
                     b"/CS1 [/Separation /Blue /DeviceCMYK "
                     b"<< /FunctionType 2 /Domain [0 1] /C0 [0 0 0 0] /C1 [1 1 0 0] /N 1 >>] >>")
        content = b"/CS0 cs 0.5 scn 10 10 100 50 re f"
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.pdf", minimal_pdf(content, resources), "wb"), tmp)
        self.assertEqual(len(data["spot_colours"]), 2)
        fill = next(f for f in data["fills"] if f.get("tint") == 0.5)
        self.assertIsNone(fill["spot"])
        self.assertTrue(any("tint without a known separation" in note for note in data["notes"]))

    def test_pdf_one_component_colour_without_separation_is_grey(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.pdf", minimal_pdf(b"0.5 g 10 10 100 50 re f"), "wb"), tmp)
        self.assertEqual(data["fills"][0]["hex"], "#808080")
        self.assertNotIn("spot", data["fills"][0])

    def test_pdf_spot_tint_on_characters_uses_the_colour_space(self):
        content = b"/CS0 cs 0.5 scn BT /F1 9 Tf 20 70 Td (Ab) Tj ET 0.5 g BT /F1 9 Tf 20 40 Td (C) Tj ET"
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.pdf", minimal_pdf(content, self.ONE_SPOT), "wb"), tmp)
        spot = next(t for t in data["type"] if t.get("spot"))
        self.assertEqual((spot["spot"], spot["tint"], spot["count"]), ("PANTONE 185 C", 0.5, 2))
        grey = next(t for t in data["type"] if not t.get("spot"))
        self.assertEqual(grey["hex"], "#808080")

    def test_pdf_gray_rect_and_line_beside_a_separation_stay_grey(self):
        content = (b"/CS0 cs 0.5 scn 10 10 100 50 re f\n0 g 20 20 30 30 re f\n0 G 1 w 0 0 m 100 0 l S")
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.pdf", minimal_pdf(content, self.ONE_SPOT), "wb"), tmp)
        self.assertEqual(len(data["fills"]), 2)
        black = next(f for f in data["fills"] if f["hex"] == "#000000")
        self.assertNotIn("spot", black)
        self.assertEqual(data["strokes"][0]["hex"], "#000000")
        self.assertNotIn("spot", data["strokes"][0])
        self.assertFalse(any("misread" in note for note in data["notes"]))

    def test_pdf_all_separation_is_not_the_one_separation(self):
        resources = (b"/ColorSpace << /CS0 [/Separation /PANTONE#20185#20C /DeviceCMYK "
                     b"<< /FunctionType 2 /Domain [0 1] /C0 [0 0 0 0] /C1 [0 0.9 0.76 0] /N 1 >>] "
                     b"/CS1 [/Separation /All /DeviceCMYK "
                     b"<< /FunctionType 2 /Domain [0 1] /C0 [0 0 0 0] /C1 [1 1 1 1] /N 1 >>] >>")
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.pdf", minimal_pdf(b"/CS0 cs 0.5 scn 10 10 100 50 re f", resources), "wb"), tmp)
        self.assertEqual(data["fills"][0]["spot"], "PANTONE 185 C")

    def test_pdf_tint_transform_with_c0_and_n_is_noted_and_followed(self):
        resources = (b"/ColorSpace << /CS0 [/Separation /Gold /DeviceCMYK "
                     b"<< /FunctionType 2 /Domain [0 1] /C0 [0 0 0 0.2] /C1 [0 0 1 0.2] /N 2 >>] >>")
        with tempfile.TemporaryDirectory() as tmp:
            data = read(write(tmp, "map.pdf", minimal_pdf(b"/CS0 cs 0.5 scn 10 10 100 50 re f", resources), "wb"), tmp)
        self.assertTrue(any("C0 other than 0 or N other than 1" in note for note in data["notes"]))
        self.assertEqual(data["fills"][0]["hex"], "#cccc99")   # C0 + 0.5^2 (C1 - C0) = 0 0 0.25 0.2

    def test_paint_path_patch_does_not_leak(self):
        spec = importlib.util.spec_from_file_location("read_vector_under_test", SCRIPT)
        read_vector = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(read_vector)
        from pdfminer.converter import PDFLayoutAnalyzer
        original = PDFLayoutAnalyzer.paint_path
        with tempfile.TemporaryDirectory() as tmp:
            path = write(tmp, "map.pdf", minimal_pdf(b"0 g 10 10 5 5 re f"), "wb")
            read_vector.read_pdf(path, 1, read_vector.Collector())
        self.assertIs(PDFLayoutAnalyzer.paint_path, original)

    def test_broken_pdf_exits_2_with_one_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_script(write(tmp, "map.pdf", "this is not a pdf"), os.path.join(tmp, "out"))
        self.assertEqual(result.returncode, 2)
        self.assertEqual(len(result.stderr.decode("utf-8", "replace").strip().splitlines()), 1)


class PdfWithoutLibraryTest(unittest.TestCase):
    def test_pdf_without_pdfplumber_exits_2(self):
        code = ("import sys, runpy; sys.modules['pdfplumber'] = None; "
                "sys.argv = [%r, %r, '--out', %r]; runpy.run_path(%r, run_name='__main__')")
        with tempfile.TemporaryDirectory() as tmp:
            path = write(tmp, "map.pdf", minimal_pdf(b"0 g 1 1 5 5 re f"), "wb")
            result = subprocess.run(
                [sys.executable, "-I", "-c", code % (SCRIPT, path, os.path.join(tmp, "out"), SCRIPT)],
                capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("PDF needs pdfplumber (make deps-vector)", result.stderr.decode("utf-8", "replace"))


if __name__ == "__main__":
    unittest.main()
