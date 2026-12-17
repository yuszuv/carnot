"""handover.py: a map handed over as layer definition files (one .qlr per legend group, the data copied beside them) and as a
collection for the QGIS plugin Resource Sharing (the style only), with a verdict whether the style may be published.

Run: python3 -m unittest tests.test_handover -v   (from the skill folder)

The tests of the groups, the collection and the verdict need no QGIS. The tests that write .qlr files or render the preview
build the mini project to stage 3 with QGIS (a minute or so), its water marked `use: private`; they skip themselves without
QGIS. Everything is in /tmp and removed at the end.

For a Ruby reader: unittest is Minitest; `setUpClass` is `before(:all)`; `configparser` reads an INI file into a Hash of
Hashes; `mock.patch.dict(os.environ, {...})` sets environment variables for the block and puts the old ones back.
"""
import configparser
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SCRIPTS = os.path.join(SKILL, "scripts")
sys.path[:0] = [SCRIPTS, HERE]
import datasources  # noqa: E402
import handover  # noqa: E402
import make_fixture  # noqa: E402
import test_scaffold  # noqa: E402
import test_tutorial  # noqa: E402  (its PIXELS snippet and the lake of the mini project)
import tokens_io  # noqa: E402
from qgis_test import QGIS_TIMEOUT, needs_qgis, run_qgis  # noqa: E402

SCRIPT = os.path.join(SCRIPTS, "handover.py")
MINI = os.path.join(HERE, "fixtures", "mini")
NAME = test_scaffold.NAME
MINI_GROUPS = [("Land", ["water", "landcover"]), ("Transport", ["roads", "streets"]), ("Sights", ["sights"]),
               ("Places", ["places"])]

# Loads every .qlr of a folder into a fresh QgsProject each → one JSON line {file: [[layer name, valid, features, source]],
# "groups": {file: [group names]}}. argv[1] is the folder
LOAD = r'''
import json, os, sys
import qgis_run
qgis_run.start()
from qgis.core import QgsLayerDefinition, QgsProject
found, groups = {}, {}
for name in sorted(os.listdir(sys.argv[1])):
    if not name.endswith(".qlr"):
        continue
    project = QgsProject()
    ok, error = QgsLayerDefinition.loadLayerDefinition(os.path.join(sys.argv[1], name), project, project.layerTreeRoot())
    assert ok, error
    found[name] = sorted([layer.name(), layer.isValid(), layer.featureCount(), layer.source()] for layer in project.mapLayers().values())
    groups[name] = [node.name() for node in project.layerTreeRoot().children()]
print(json.dumps({"layers": found, "groups": groups}))
'''


def mini_tokens():
    return tokens_io.load(os.path.join(MINI, "tokens.json"))


def mini_ds() -> dict:
    return datasources.load(os.path.join(MINI, "data-sources.yaml"))


def with_source(T, source):
    """A copy of the tokens `T` whose root extension has `source` (None: none)."""
    data = copy.deepcopy(T.data)
    meta = data["$extensions"]["de.sternprodukt"]
    meta.pop("source", None)
    if source is not None:
        meta["source"] = source
    return tokens_io.Tokens(data)


def write(path: str, text) -> None:
    test_tutorial.write(path, text)


def fake_project(tmp: str) -> str:
    """A project folder as the build leaves it, without QGIS: the tokens in design/ with their symbols, design/build/ with the
    library and two QML, models/ with the prepare model. → its folder."""
    folder = os.path.join(tmp, "project")
    os.makedirs(os.path.join(folder, "design"))
    shutil.copy(os.path.join(MINI, "tokens.json"), os.path.join(folder, "design", "tokens.json"))
    shutil.copytree(os.path.join(MINI, "symbols"), os.path.join(folder, "design", "symbols"))
    write(os.path.join(folder, "design", "build", "qgis-symbols.xml"), "<!DOCTYPE qgis_style>\n<qgis_style version=\"2\"/>\n")
    for name in ("water.qml", "water.greyscale.qml"):
        write(os.path.join(folder, "design", "build", "styles", name), "<qgis/>\n")
    shutil.copytree(os.path.join(SKILL, "assets", "models"), os.path.join(folder, "models"))
    return folder


def collection(folder: str, *more: str, env: dict = None):
    """handover.py collection on the project `folder` → the finished process."""
    return test_scaffold.run_script(SCRIPT, "collection", "--tokens", "design/tokens.json", "--build", "design/build",
                                    "--models", "models", "--out", "handover", *more, cwd=folder, env=env)


class GroupsTest(unittest.TestCase):
    def test_groups_follow_legend_groups(self):
        self.assertEqual(handover.groups(mini_tokens(), mini_ds()), MINI_GROUPS)

    def test_layer_without_group_goes_to_other(self):
        T = mini_tokens()
        del T.data["symbol"]["chapel"]["$extensions"]["de.sternprodukt"]["symbol"]["group"]
        found = handover.groups(T, mini_ds())
        self.assertEqual(found[-1], ("Other", ["sights"]), "Other comes last, after every named group")
        self.assertNotIn("Sights", [group for group, _ in found])

    def test_a_layer_of_classes_in_two_groups_goes_where_its_first_class_in_the_legend_is(self):
        ds = mini_ds()
        landcover = ds["layers"][0]
        landcover["classes"]["map"]["track"] = "track"              # a track (Transport, order 5) drawn by the landcover layer
        self.assertEqual(handover.groups(mini_tokens(), ds), MINI_GROUPS)

    def test_slug_of_a_group(self):
        self.assertEqual(handover.slug("Land use"), "land-use")
        self.assertEqual(handover.slug("Gewässer & Straßen"), "gewasser-strassen")
        self.assertEqual(handover.slug("—"), "group")


class KnockoutNoteTest(unittest.TestCase):
    def test_the_report_says_why_the_knockout_does_not_come_along(self):
        T = mini_tokens()
        self.assertEqual(handover.knockout_note(T), [])
        T.data["typography"]["place"]["$extensions"]["de.sternprodukt"]["knockout"] = True
        note = " ".join(handover.knockout_note(T))
        self.assertIn("new id when it loads a .qlr", note)
        self.assertIn("no knockout, no error", note)


class PublishVerdictTest(unittest.TestCase):
    def test_publish_no_for_protected_source(self):
        T = with_source(mini_tokens(), {"title": "A town plan", "rights": "A protected — reference only; OSM ODbL"})
        for fonts in (True, False):
            verdict, reason = handover.publish_verdict(T, fonts)
            self.assertEqual(verdict, "no")
            self.assertIn("A protected — reference only; OSM ODbL", reason)

    def test_publish_ask_without_rights(self):
        for source in (None, {"title": "A town plan"}, {"title": "A town plan", "rights": "  "}):
            with self.subTest(source=source):
                verdict, reason = handover.publish_verdict(with_source(mini_tokens(), source), True)
                self.assertEqual(verdict, "ask")
                self.assertIn("source.rights", reason)

    def test_publish_ask_while_the_font_licences_are_unknown(self):
        verdict, reason = handover.publish_verdict(with_source(mini_tokens(), {"rights": "own work, no restrictions"}), False)
        self.assertEqual(verdict, "ask")
        self.assertIn("font", reason)

    def test_publish_allowed(self):
        verdict, reason = handover.publish_verdict(with_source(mini_tokens(), {"rights": "own work, no restrictions"}), True)
        self.assertEqual(verdict, "allowed")
        self.assertIn("own work, no restrictions", reason)


class CollectionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp(prefix="kanevas-handover-")
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        self.folder = fake_project(tmp)
        self.repo = os.path.join(self.folder, "handover", "resource-sharing")

    def test_collection_layout(self):
        result = collection(self.folder, env={"KANEVAS_NO_QGIS": "1"})
        self.assertEqual(result.returncode, 0, test_scaffold.text(result))
        lines = test_scaffold.text(result).splitlines()
        metadata = configparser.ConfigParser()
        self.assertEqual(metadata.read(os.path.join(self.repo, "metadata.ini"), encoding="utf-8"), [os.path.join(self.repo, "metadata.ini")])
        self.assertEqual(metadata["general"]["collections"], "mini")             # the prefix of the tokens is the default slug
        entry = metadata["mini"]
        for key in ("name", "author", "description", "tags"):                    # required by the plugin
            self.assertTrue(entry.get(key, "").strip(), key)
        self.assertEqual(entry["qgis_minimum_version"], "4.0")
        self.assertEqual(entry["qgis_maximum_version"], "4.99")
        self.assertEqual(entry["license_file"], "LICENSE")
        self.assertNotIn("preview", entry, "no preview without the project")
        base = os.path.join(self.repo, "collections", "mini")
        self.assertEqual(sorted(os.listdir(base)), ["LICENSE", "models", "style", "svg", "symbol"])
        self.assertEqual(sorted(os.listdir(os.path.join(base, "svg"))), ["chapel.svg", "heath.svg"])
        self.assertEqual(os.listdir(os.path.join(base, "symbol")), ["qgis-symbols.xml"])
        self.assertEqual(sorted(os.listdir(os.path.join(base, "style"))), ["water.greyscale.qml", "water.qml"])
        self.assertEqual(os.listdir(os.path.join(base, "models")), ["prepare_layer.model3"])
        self.assertIn("not rendered: preview needs --project and --data-sources", lines)
        self.assertIn("publish: ask (no source.rights in the tokens: ask whoever made the style whether it may be shared)", lines)
        licence = test_scaffold.read(os.path.join(base, "LICENSE"))
        self.assertIn("DejaVu Sans", licence)
        self.assertIn("publish: ask", licence)
        report = test_scaffold.read(os.path.join(self.folder, "handover", "handover.md"))
        self.assertIn("## collection", report)
        self.assertIn("publish: ask", report)

    def test_collection_name_and_author_and_a_second_run_replaces_the_first(self):
        write(os.path.join(self.repo, "collections", "old", "svg", "stale.svg"), "<svg/>")
        result = collection(self.folder, "--name", "kieselbach", "--author", "Brunnhagen survey", env={"KANEVAS_NO_QGIS": "1"})
        self.assertEqual(result.returncode, 0, test_scaffold.text(result))
        metadata = configparser.ConfigParser()
        metadata.read(os.path.join(self.repo, "metadata.ini"), encoding="utf-8")
        self.assertEqual(metadata["general"]["collections"], "kieselbach")
        self.assertEqual(metadata["kieselbach"]["author"], "Brunnhagen survey")
        self.assertEqual(os.listdir(os.path.join(self.repo, "collections")), ["kieselbach"])

    def test_collection_without_the_built_library_is_an_error(self):
        os.remove(os.path.join(self.folder, "design", "build", "qgis-symbols.xml"))
        result = collection(self.folder, env={"KANEVAS_NO_QGIS": "1"})
        self.assertEqual(result.returncode, 1, test_scaffold.text(result))
        self.assertIn("error: design/build/qgis-symbols.xml not found: build the assets first (make stage2)",
                      test_scaffold.text(result))
        self.assertNotIn("Traceback", test_scaffold.text(result))

    def test_the_report_keeps_the_section_of_the_other_package(self):
        write(os.path.join(self.folder, "handover", "handover.md"), "# Handover\n\n## qlr\n\nlayers/land.qlr: water\n")
        result = collection(self.folder, env={"KANEVAS_NO_QGIS": "1"})
        self.assertEqual(result.returncode, 0, test_scaffold.text(result))
        report = test_scaffold.read(os.path.join(self.folder, "handover", "handover.md"))
        self.assertIn("## qlr\n\nlayers/land.qlr: water\n", report)
        self.assertIn("## collection\n", report)
        result = collection(self.folder, env={"KANEVAS_NO_QGIS": "1"})
        self.assertEqual(test_scaffold.read(os.path.join(self.folder, "handover", "handover.md")).count("## collection"), 1)


class CommandLineTest(unittest.TestCase):
    def test_qlr_without_qgis_exits_3(self):
        with tempfile.TemporaryDirectory(prefix="kanevas-handover-") as tmp:
            result = test_scaffold.run_script(SCRIPT, "qlr", "--project", f"{NAME}.qgz", "--data-sources", "data-sources.yaml",
                                              "--tokens", "design/tokens.json", "--out", "handover", cwd=tmp,
                                              env={"KANEVAS_NO_QGIS": "1"})
        self.assertEqual(result.returncode, 3, test_scaffold.text(result))
        self.assertIn("QGIS not found", test_scaffold.text(result))


@unittest.skipUnless(shutil.which("make"), "make not installed")
class MakeHandoverTest(unittest.TestCase):
    def test_make_handover_passes_what_and_public(self):
        with tempfile.TemporaryDirectory(prefix="kanevas-handover-") as tmp:
            for template, _ in test_tutorial.PRINT:
                out = os.path.join(tmp, template)
                test_scaffold.scaffold_into(out, template=template)
                self.assertRegex(test_scaffold.read(os.path.join(out, "Makefile")), r"(?m)^#   make handover ")
                for argv, flags in ((["WHAT=qlr"], f"qlr --project {NAME}.qgz --data-sources data-sources.yaml --tokens "),
                                    (["WHAT=qlr", "PUBLIC=1"], " --public"),
                                    (["WHAT=collection"], "collection --tokens "),
                                    (["WHAT=collection", "AUTHOR=Brunnhagen survey", "FONTS_LICENSED=1"],
                                     ' --author "Brunnhagen survey" --fonts-licensed')):
                    with self.subTest(template=template, argv=argv):
                        dry = subprocess.run(["make", "-n", "handover", *argv], capture_output=True, cwd=out)
                        self.assertEqual(dry.returncode, 0, test_scaffold.text(dry))
                        self.assertIn(f'"{SCRIPTS}"/handover.py ', test_scaffold.text(dry))
                        self.assertIn(flags, test_scaffold.text(dry))
                        if argv[0] == "WHAT=collection":
                            self.assertIn(f"--project {NAME}.qgz --data-sources data-sources.yaml", test_scaffold.text(dry))
                            self.assertIn("--build design/build --models models --out handover", test_scaffold.text(dry))
                for argv in ([], ["WHAT=pdf"]):
                    with self.subTest(template=template, argv=argv):
                        dry = subprocess.run(["make", "-n", "handover", *argv], capture_output=True, cwd=out)
                        self.assertNotEqual(dry.returncode, 0)
                        self.assertIn("make handover: give WHAT=", test_scaffold.text(dry))


@needs_qgis
@unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
class HandoverBuiltTest(unittest.TestCase):
    """The mini project built to stage 3, its water `use: private` (Review Focus 4)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kanevas-handover-")
        cls.addClassCleanup(shutil.rmtree, cls.tmp, ignore_errors=True)

        def private_water(out):
            path = os.path.join(out, "data-sources.yaml")
            write(path, test_scaffold.read(path).replace("  - id: water\n", "  - id: water\n    use: private\n", 1))

        cls.out = test_scaffold.prepare_mini(cls.tmp, edit=private_water)
        for stage in (1, 2, 3):
            done = test_scaffold.build(cls.out, stage)
            assert done.returncode == 0, test_scaffold.text(done)
        cls.runs = {}
        for key, more in (("qlr", ()), ("public", ("--public",))):
            result = test_scaffold.run_script(SCRIPT, "qlr", "--project", f"{NAME}.qgz", "--data-sources", "data-sources.yaml",
                                              "--tokens", "design/tokens.json", "--out", f"handover-{key}", *more, cwd=cls.out)
            cls.runs[key] = (result.returncode, test_scaffold.text(result).splitlines())
        result = collection(cls.out, "--project", f"{NAME}.qgz", "--data-sources", "data-sources.yaml")
        cls.runs["collection"] = (result.returncode, test_scaffold.text(result).splitlines())

    def load(self, folder: str) -> dict:
        code, out, err = run_qgis(LOAD, folder, timeout=QGIS_TIMEOUT)
        self.assertEqual(code, 0, err)
        return json.loads(out.strip().splitlines()[-1])

    def test_qlr_per_group_with_relative_paths(self):
        code, lines = self.runs["qlr"]
        self.assertEqual(code, 0, lines)
        layers = os.path.join(self.out, "handover-qlr", "layers")
        self.assertEqual(sorted(name for name in os.listdir(layers) if name.endswith(".qlr")),
                         ["land.qlr", "places.qlr", "sights.qlr", "transport.qlr"])
        self.assertIn("layers/land.qlr: water, landcover", lines)
        self.assertIn("layers/transport.qlr: roads, streets", lines)
        for name in os.listdir(layers):
            if name.endswith(".qlr"):
                text = test_scaffold.read(os.path.join(layers, name))
                self.assertNotIn(self.out, text, f"{name} names no absolute path")
                self.assertRegex(text, r'source="\./data/\w+\.gpkg\|layername=\w+"')
        moved = os.path.join(self.tmp, "elsewhere")                      # relative paths: the folder moves as a whole
        shutil.copytree(layers, moved)
        found = self.load(moved)
        self.assertEqual(found["groups"], {"land.qlr": ["Land"], "places.qlr": ["Places"], "sights.qlr": ["Sights"],
                                           "transport.qlr": ["Transport"]})
        land = found["layers"]["land.qlr"]
        self.assertEqual([layer[0] for layer in land], ["landcover", "water"])
        for name, valid, features, source in sum(found["layers"].values(), []):
            self.assertTrue(valid, name)
            self.assertGreater(features, 0, name)
            self.assertTrue(source.startswith(os.path.join(moved, "data") + os.sep), source)
        report = test_scaffold.read(os.path.join(self.out, "handover-qlr", "handover.md"))
        self.assertIn("## qlr", report)
        self.assertNotIn("knockout", report, "the mini map has no knockout: no note on it")
        self.assertIn("layers/land.qlr: holds layer water (private): not for people outside the project "
                      "(make handover WHAT=qlr PUBLIC=1)", lines)

    def test_public_qlr_leaves_out_private_data(self):
        code, lines = self.runs["public"]
        self.assertEqual(code, 0, lines)
        layers = os.path.join(self.out, "handover-public", "layers")
        self.assertIn("left out: layer water (private): a copy of its data is its data", lines)
        self.assertIn("layers/land.qlr: landcover", lines)
        self.assertNotIn("water.gpkg", os.listdir(os.path.join(layers, "data")))
        for name in os.listdir(layers):
            if name.endswith(".qlr"):
                self.assertNotIn("water", test_scaffold.read(os.path.join(layers, name)).replace("water (", ""), name)
        found = self.load(layers)
        self.assertEqual([layer[0] for layer in found["layers"]["land.qlr"]], ["landcover"])
        code, out, err = run_qgis("import sys\nfrom osgeo import ogr\nogr.UseExceptions()\nsource = ogr.Open(sys.argv[1])\n"
                                  "print(sorted(source.GetLayer(i).GetName() for i in range(source.GetLayerCount())))",
                                  os.path.join(layers, "data", "landcover.gpkg"))
        self.assertEqual(code, 0, err)
        self.assertEqual(out.strip().splitlines()[-1], "['landcover']", "the copy holds its own layer only, not the GeoPackage's water")

    def test_collection_preview_rendered_without_private_layers(self):
        code, lines = self.runs["collection"]
        self.assertEqual(code, 0, lines)
        self.assertIn("preview/map.png: rendered without layer water (private)", lines)
        base = os.path.join(self.out, "handover", "resource-sharing", "collections", "mini")
        metadata = configparser.ConfigParser()
        metadata.read(os.path.join(self.out, "handover", "resource-sharing", "metadata.ini"), encoding="utf-8")
        self.assertEqual(metadata["mini"]["preview"], "preview/map.png")
        self.assertEqual(sorted(os.listdir(os.path.join(base, "style"))),
                         sorted(os.listdir(os.path.join(self.out, "design", "build", "styles"))))
        lake = test_tutorial.PublicRenderTest.LAKE
        x, y = round((lake[0] - 400000) / 6000 * 945), round((5804000 - lake[1]) / 4000 * 630)
        paths = [os.path.join(self.out, "stages", "3.png"), os.path.join(base, "preview", "map.png")]
        code, out, err = run_qgis(test_tutorial.PIXELS, json.dumps([[path, x, y] for path in paths]), timeout=QGIS_TIMEOUT)
        self.assertEqual(code, 0, err)
        (build, *size), (preview, *preview_size) = json.loads(out.strip().splitlines()[-1])
        self.assertEqual(preview_size, size)
        self.assertNotEqual(build, "#ffffff", "the map shows the lake")
        self.assertEqual(preview, "#ffffff", "the preview shows the paper where the lake is")


if __name__ == "__main__":
    unittest.main()
