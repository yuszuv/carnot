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
import zipfile
from unittest import mock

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

# Loads every .qlr of a folder into a fresh QgsProject each → one JSON line {"layers": {file: [[layer name, valid, features,
# source]]}, "groups": {file: [group names]}, "order": {file: [layer names of its group, top first]}, "styles": {file:
# {layer name: [named styles]}}}. argv[1] is the folder
LOAD = r'''
import json, os, sys
import qgis_run
qgis_run.start()
from qgis.core import QgsLayerDefinition, QgsProject
found, groups, order, styles = {}, {}, {}, {}
for name in sorted(os.listdir(sys.argv[1])):
    if not name.endswith(".qlr"):
        continue
    project = QgsProject()
    ok, error = QgsLayerDefinition.loadLayerDefinition(os.path.join(sys.argv[1], name), project, project.layerTreeRoot())
    assert ok, error
    found[name] = sorted([layer.name(), layer.isValid(), layer.featureCount(), layer.source()] for layer in project.mapLayers().values())
    groups[name] = [node.name() for node in project.layerTreeRoot().children()]
    order[name] = [node.name() for node in project.layerTreeRoot().children()[0].children()]
    styles[name] = {layer.name(): sorted(layer.styleManager().styles()) for layer in project.mapLayers().values()}
print(json.dumps({"layers": found, "groups": groups, "order": order, "styles": styles}))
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


def absolute_paths(folder: str, *roots: str) -> list:
    """[(file, root)] for every file below `folder` whose bytes name one of `roots` (absolute paths of this machine)."""
    found = []
    for relative, data in test_scaffold.tree(folder).items():
        found += [(relative, root) for root in roots if root and len(root) > 1 and root.encode("utf-8") in data]
    return found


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

    def test_a_third_group_with_the_same_slug_gets_3(self):
        taken = set()
        self.assertEqual([handover.unique(handover.slug(group), taken) for group in ("Land use", "Land-use", "land use", "Water")],
                         ["land-use", "land-use-2", "land-use-3", "water"])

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

    def test_protected_counts_as_a_word_only(self):
        for rights in ("unprotected", "not protected", "Non-protected scan, own work", "Unprotected; OSM ODbL"):
            with self.subTest(rights=rights):
                verdict, _ = handover.publish_verdict(with_source(mini_tokens(), {"rights": rights}), True)
                self.assertEqual(verdict, "allowed")
        for rights in ("Protected", "A protected — reference only; B not protected", "protected, reference only"):
            with self.subTest(rights=rights):
                verdict, _ = handover.publish_verdict(with_source(mini_tokens(), {"rights": rights}), True)
                self.assertEqual(verdict, "no", "one protected source is enough")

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

    def test_the_repository_names_no_path_of_this_machine(self):
        result = collection(self.folder, env={"KANEVAS_NO_QGIS": "1"})
        self.assertEqual(result.returncode, 0, test_scaffold.text(result))
        self.assertEqual(absolute_paths(self.repo, self.folder, os.path.expanduser("~"), tempfile.gettempdir()), [])
        self.assertIn("file:///", test_scaffold.read(os.path.join(self.repo, "README.md")))
        report = test_scaffold.read(os.path.join(self.folder, "handover", "handover.md"))
        self.assertIn(f"file://{self.repo}", report, "the concrete URL is in handover.md, outside the repository")

    def test_a_failing_run_leaves_the_previous_repository_as_it_was(self):
        result = collection(self.folder, env={"KANEVAS_NO_QGIS": "1"})
        self.assertEqual(result.returncode, 0, test_scaffold.text(result))
        before = test_scaffold.tree(self.repo)
        # checked before anything is written: a data-sources.yaml that cannot be read
        result = collection(self.folder, "--project", f"{NAME}.qgz", "--data-sources", "missing.yaml", env={"KANEVAS_NO_QGIS": "1"})
        self.assertEqual(result.returncode, 1, test_scaffold.text(result))
        self.assertIn("error: preview/map.png: cannot read missing.yaml", test_scaffold.text(result))
        self.assertEqual(test_scaffold.tree(self.repo), before)
        # failing halfway: the preview fails after the files are copied
        def broken(project, limited, png, log):
            write(png, b"half a picture")
            log("error: preview/map.png: not rendered: the renderer gave up")
            return False
        lines = []
        with mock.patch.object(handover, "preview_layers", return_value=[]), mock.patch.object(handover, "render_preview", broken):
            code = handover.collection(os.path.join(self.folder, "design", "tokens.json"), os.path.join(self.folder, "design", "build"),
                                       os.path.join(self.folder, "models"), os.path.join(self.folder, "handover"),
                                       project=os.path.join(self.folder, f"{NAME}.qgz"), data_sources="data-sources.yaml",
                                       log=lines.append)
        self.assertEqual(code, 1, lines)
        self.assertEqual(test_scaffold.tree(self.repo), before)
        self.assertEqual(sorted(os.listdir(os.path.join(self.folder, "handover"))), ["handover.md", "resource-sharing"],
                         "no half-built folder is left beside it")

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


def qgs(*layers: str) -> str:
    """The text of a project file (.qgs) with the given <maplayer> elements."""
    return f'<!DOCTYPE qgis>\n<qgis version="4.4.0"><projectlayers>{"".join(layers)}</projectlayers></qgis>\n'


def maplayer(name: str, *, source: str = None, provider: str = "ogr", svg: str = None, fill: str = None, labels: str = None,
             labelled: bool = True, glyph: str = None) -> str:
    """A <maplayer> as QGIS writes it, short: its data source, an SvgMarker named `svg`, an SVGFill named `fill`, a FontMarker of
    the font `glyph`, a label of the font family `labels` (on when `labelled`)."""
    symbols = ""
    if glyph is not None:
        symbols += (f'<symbol name="2"><layer class="FontMarker"><Option type="Map"><Option name="chr" value="P"/>'
                    f'<Option name="font" value="{glyph}"/></Option></layer></symbol>')
    if svg is not None:
        symbols += f'<symbol name="0"><layer class="SvgMarker"><Option type="Map"><Option name="name" value="{svg}"/></Option></layer></symbol>'
    if fill is not None:
        symbols += f'<symbol name="1"><layer class="SVGFill"><Option type="Map"><Option name="svgFile" value="{fill}"/></Option></layer></symbol>'
    text = f'<labeling type="simple"><settings><text-style fontFamily="{labels}"/></settings></labeling>' if labels else ""
    source = f"./mini.gpkg|layername={name}" if source is None else source
    return (f'<maplayer labelsEnabled="{int(bool(labels) and labelled)}" type="vector"><id>{name}_1234</id>'
            f'<datasource>{source}</datasource><layername>{name}</layername><provider encoding="UTF-8">{provider}</provider>'
            f"<renderer-v2><symbols>{symbols}</symbols></renderer-v2>{text}</maplayer>")


def write_project(folder: str, *layers: str, name: str = "map.qgz") -> str:
    """A project file in `folder` (a .qgz holds the .qgs in a zip) → its path."""
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name)
    if name.endswith(".qgz"):
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("map.qgs", qgs(*layers).encode("utf-8"))
    else:
        write(path, qgs(*layers))
    return path


def qfield(folder: str, *more: str, env: dict = None):
    """handover.py qfield on the project `folder`/map.qgz → the finished process."""
    return test_scaffold.run_script(SCRIPT, "qfield", "--project", "map.qgz", "--out", "handover", *more, cwd=folder, env=env)


class QFieldFindingsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="kanevas-handover-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def findings(self, *layers: str, name: str = "map.qgz") -> list:
        return handover.qfield_findings(write_project(self.tmp, *layers, name=name))

    def test_qfield_flags_file_svg(self):
        found = self.findings(maplayer("water", svg="symbols/pond.svg"), maplayer("sights", svg="base64:PHN2Zz48L3N2Zz4="),
                              maplayer("landcover", fill="/usr/share/svg/hatch.svg"))
        self.assertEqual(found, ["svg not embedded: water/pond.svg", "svg not embedded: landcover/hatch.svg"])

    def test_an_svg_named_by_two_styles_of_a_layer_is_one_finding(self):
        layer = maplayer("water", svg="symbols/pond.svg")
        renderer = layer[layer.index("<renderer-v2>"):layer.index("</renderer-v2>") + len("</renderer-v2>")]
        styled = layer.replace("</maplayer>", f'<map-layer-style-manager><map-layer-style name="greyscale"><qgis>{renderer}</qgis>'
                                              "</map-layer-style></map-layer-style-manager></maplayer>")
        self.assertEqual(self.findings(styled), ["svg not embedded: water/pond.svg"])

    def test_layer_paths_must_be_relative_and_inside_the_project_folder(self):
        found = self.findings(maplayer("inside", source="./data/mini.gpkg|layername=inside"),
                              maplayer("beside", source="../shared/mini.gpkg|layername=beside"),
                              maplayer("absolute", source="/srv/data/mini.gpkg|layername=absolute"),
                              maplayer("windows", source="C:\\data\\mini.gpkg|layername=windows"),
                              maplayer("back", source="./data/../../up.gpkg"),
                              maplayer("tiles", source="type=xyz&amp;url=https://tile.example/{z}/{x}/{y}.png", provider="wms"),
                              maplayer("remote", source="/vsicurl/https://example.org/a.gpkg|layername=remote"),
                              maplayer("url", source="file:///srv/data/mini.gpkg|layername=url"),
                              maplayer("zipped", source="/vsizip//srv/data/mini.zip/mini.gpkg"),
                              maplayer("zipdrive", source="/vsizip/C:/data/mini.zip"),
                              maplayer("zipinside", source="/vsizip/data/mini.zip"))
        self.assertEqual(found, ["path outside the project: beside", "path outside the project: absolute",
                                 "path outside the project: windows", "path outside the project: back",
                                 "path outside the project: url", "path outside the project: zipped",
                                 "path outside the project: zipdrive"])

    def test_the_prefixes_of_gdal_name_the_file_behind_them(self):
        for source, outside in (("/vsizip//srv/a.zip", True), ("/vsizip/C:/a.zip", True), ("/vsizip/data/a.zip", False),
                                ("/vsizip/../a.zip", True), ("/vsicurl/https://example.org/a.gpkg", False), ("file:///srv/a.gpkg", True),
                                ("FILE:///C:/a.gpkg", True), ("./a.gpkg|layername=a", False)):
            with self.subTest(source=source):
                self.assertEqual(handover.leaves_the_project(source), outside)

    def test_the_font_of_a_glyph_symbol_is_needed_whatever_the_labels_do(self):
        found = self.findings(maplayer("sights", glyph="Symbola"), maplayer("places", glyph="Sans Serif"),
                              maplayer("streets", labels="DejaVu Sans", labelled=False))
        self.assertEqual(found, ["fonts to install on the device: Symbola"], "Sans Serif is no font to install")

    def test_an_option_without_a_name_names_no_svg(self):
        layer = maplayer("water", svg="x.svg").replace('<Option name="name" value="x.svg"/>', '<Option value="x.svg"/>')
        self.assertEqual(self.findings(layer), [])

    def test_fonts_of_the_labels_that_are_on_are_listed_once_for_the_device(self):
        found = self.findings(maplayer("places", labels="Br\u00fcnn Sans"), maplayer("streets", labels="DejaVu Sans"),
                              maplayer("water", labels="Br\u00fcnn Sans"), maplayer("sights", labels="Off Sans", labelled=False))
        self.assertEqual(found, ["fonts to install on the device: Br\u00fcnn Sans, DejaVu Sans"])

    def test_a_plain_qgs_is_read_too(self):
        self.assertEqual(self.findings(maplayer("water", svg="pond.svg"), name="map.qgs"), ["svg not embedded: water/pond.svg"])

    def test_a_project_that_cannot_be_read_is_a_value_error(self):
        write(os.path.join(self.tmp, "broken.qgs"), "<qgis><oops>")
        write(os.path.join(self.tmp, "notazip.qgz"), "no zip")
        for name in ("broken.qgs", "notazip.qgz", "missing.qgz"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                handover.qfield_findings(os.path.join(self.tmp, name))


class QFieldCommandTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="kanevas-handover-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        write_project(self.tmp, maplayer("water", svg="symbols/pond.svg", labels="DejaVu Sans"))

    def read(self, *path: str) -> str:
        return test_scaffold.read(os.path.join(self.tmp, *path))

    def test_qfield_readme_points_to_feldbegehung(self):
        result = qfield(self.tmp, env={"KANEVAS_NO_QGIS": "1"})
        self.assertEqual(result.returncode, 0, test_scaffold.text(result))
        lines = test_scaffold.text(result).splitlines()
        self.assertIn("svg not embedded: water/pond.svg", lines)
        self.assertIn("fonts to install on the device: DejaVu Sans", lines)
        readme = self.read("handover", "qfield", "README.md")
        self.assertIn("feldbegehung (feld plugin), section 1 *Vorbereitung am Schreibtisch*: *Basiskarte offline und klein*, "
                      "*Packen und auf dem Desktop \u00f6ffnen*", readme)
        self.assertNotIn("Packen und Basiskarte", readme)
        self.assertIn("Fix the findings", readme)
        self.assertIn("Install the fonts named above", readme)
        self.assertIn("QFieldSync", readme)
        self.assertIn("cable", readme)
        self.assertIn("svg not embedded: water/pond.svg", readme)
        self.assertNotIn(self.tmp, readme, "no path of this machine in what is handed over")
        report = self.read("handover", "handover.md")
        self.assertIn("## qfield", report)
        self.assertIn("svg not embedded: water/pond.svg", report)
        self.assertIn("feldbegehung", report)

    def test_a_project_without_findings_says_so(self):
        write_project(self.tmp, maplayer("water", svg="base64:PHN2Zz48L3N2Zz4="))
        result = qfield(self.tmp, env={"KANEVAS_NO_QGIS": "1"})
        self.assertEqual(result.returncode, 0, test_scaffold.text(result))
        self.assertIn("no findings", test_scaffold.text(result).splitlines())
        readme = self.read("handover", "qfield", "README.md")
        self.assertIn("No findings", readme)
        self.assertNotIn("Fix the findings", readme)
        self.assertNotIn("Install the fonts", readme)

    def test_a_layer_in_the_shared_data_folder_gets_advice_that_fixes_it(self):
        """The layout SKILL.md recommends, `file: ../data/prepared/<id>.gpkg`, flags every layer; building again would not move
        it. QFieldSync copies a file layer into the package (its action Copy), or the data goes into the product folder."""
        write_project(self.tmp, maplayer("water", source="../data/prepared/water.gpkg|layername=water", svg="base64:PHN2Zz48L3N2Zz4="))
        self.assertEqual(qfield(self.tmp, env={"KANEVAS_NO_QGIS": "1"}).returncode, 0)
        readme = self.read("handover", "qfield", "README.md")
        self.assertIn("path outside the project: water", readme)
        self.assertNotIn("a path: build the project again", readme)
        self.assertIn("a layer outside the project folder: QFieldSync copies its file into the package when the layer's action in "
                      "the QFieldSync layer settings is *Copy*", readme)
        self.assertIn("check that action, or copy the data into the product folder, point `file:` in data-sources.yaml at it and build the project "
                      "again", readme)
        self.assertNotIn("an SVG", readme, "advice only for the findings there are")

    def test_the_readme_asks_for_the_fonts_only_when_there_are_some(self):
        write_project(self.tmp, maplayer("water", svg="symbols/pond.svg"))
        self.assertEqual(qfield(self.tmp, env={"KANEVAS_NO_QGIS": "1"}).returncode, 0)
        readme = self.read("handover", "qfield", "README.md")
        self.assertIn("Fix the findings", readme)
        self.assertNotIn("Install the fonts", readme)

    def test_qfield_keeps_the_other_sections_and_replaces_its_own(self):
        write(os.path.join(self.tmp, "handover", "handover.md"), "# Handover\n\n## qlr\n\nlayers/land.qlr: water\n")
        for _ in range(2):
            self.assertEqual(qfield(self.tmp).returncode, 0)
        report = self.read("handover", "handover.md")
        self.assertIn("layers/land.qlr: water", report)
        self.assertEqual(report.count("## qfield"), 1)
        self.assertLess(report.index("## qlr"), report.index("## qfield"))

    def test_an_unreadable_project_is_an_error_and_leaves_the_older_output(self):
        self.assertEqual(qfield(self.tmp).returncode, 0)
        before = test_scaffold.tree(os.path.join(self.tmp, "handover"))
        write(os.path.join(self.tmp, "map.qgz"), "no zip")
        result = qfield(self.tmp)
        self.assertEqual(result.returncode, 1, test_scaffold.text(result))
        self.assertIn("error: cannot read map.qgz", test_scaffold.text(result))
        self.assertEqual(test_scaffold.tree(os.path.join(self.tmp, "handover")), before)

    def test_the_folders_take_the_mode_the_umask_gives_not_the_staging_mode(self):
        old = os.umask(0o022)
        self.addCleanup(os.umask, old)
        self.assertEqual(handover.staging_mode(), 0o755)
        self.assertEqual(qfield(self.tmp).returncode, 0)            # the child process inherits the umask
        self.assertEqual(os.stat(os.path.join(self.tmp, "handover", "qfield")).st_mode & 0o777, 0o755)
        folder = fake_project(os.path.join(self.tmp, "styled"))
        self.assertEqual(collection(folder, env={"KANEVAS_NO_QGIS": "1"}).returncode, 0)
        self.assertEqual(os.stat(os.path.join(folder, "handover", "resource-sharing")).st_mode & 0o777, 0o755)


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
                                    (["WHAT=qfield"], f"qfield --project {NAME}.qgz --out handover"),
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
        # a run whose data copy fails, into the output of the first run: the sights point at a file that is not there
        broken = test_scaffold.read(os.path.join(cls.out, "data-sources.yaml"))
        head, sights, rest = broken.partition("  - id: sights\n")
        write(os.path.join(cls.out, "broken.yaml"), head + sights + rest.replace("file: mini.gpkg", "file: missing.gpkg", 1))
        cls.before = test_scaffold.tree(os.path.join(cls.out, "handover-qlr"))
        result = test_scaffold.run_script(SCRIPT, "qlr", "--project", f"{NAME}.qgz", "--data-sources", "broken.yaml",
                                          "--tokens", "design/tokens.json", "--out", "handover-qlr", cwd=cls.out)
        cls.runs["broken"] = (result.returncode, test_scaffold.text(result).splitlines())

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
        # the order the map draws, top first: data-sources.yaml lists bottom first, so each group is its layers reversed; in
        # Transport that is the reverse of the legend order the lines use (roads, streets)
        self.assertEqual(found["order"], {"land.qlr": ["water", "landcover"], "transport.qlr": ["streets", "roads"],
                                          "sights.qlr": ["sights"], "places.qlr": ["places"]})
        for name, styles in found["styles"].items():
            for layer, named in styles.items():
                self.assertEqual(named, ["default", "greyscale"], f"{name}: {layer}")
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
                self.assertNotIn("water", test_scaffold.read(os.path.join(layers, name)), name)
        found = self.load(layers)
        self.assertEqual([layer[0] for layer in found["layers"]["land.qlr"]], ["landcover"])
        code, out, err = run_qgis("import sys\nfrom osgeo import ogr\nogr.UseExceptions()\nsource = ogr.Open(sys.argv[1])\n"
                                  "print(sorted(source.GetLayer(i).GetName() for i in range(source.GetLayerCount())))",
                                  os.path.join(layers, "data", "landcover.gpkg"))
        self.assertEqual(code, 0, err)
        self.assertEqual(out.strip().splitlines()[-1], "['landcover']", "the copy holds its own layer only, not the GeoPackage's water")

    def test_a_failing_qlr_run_leaves_the_previous_layers_as_they_were(self):
        code, lines = self.runs["broken"]
        self.assertEqual(code, 1, lines)
        self.assertTrue([line for line in lines if line.startswith("error: layer sights: cannot copy its data:")], lines)
        self.assertEqual(test_scaffold.tree(os.path.join(self.out, "handover-qlr")), self.before)
        self.assertEqual(sorted(os.listdir(os.path.join(self.out, "handover-qlr"))), ["handover.md", "layers"])

    def test_the_collection_names_no_path_of_this_machine(self):
        repository = os.path.join(self.out, "handover", "resource-sharing")
        self.assertEqual(absolute_paths(repository, self.tmp, os.path.expanduser("~"), tempfile.gettempdir()), [])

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


@needs_qgis
@unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
class QFieldBuiltTest(unittest.TestCase):
    """The mini project as kanevas builds it: after stage 2 its labels are off, after stage 3 they are on."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kanevas-handover-")
        cls.addClassCleanup(shutil.rmtree, cls.tmp, ignore_errors=True)
        cls.out = test_scaffold.prepare_mini(cls.tmp)
        cls.project = os.path.join(cls.out, f"{NAME}.qgz")

    def build(self, stage: int) -> None:
        done = test_scaffold.build(self.out, stage)
        self.assertEqual(done.returncode, 0, test_scaffold.text(done))

    def test_qfield_clean_project_has_no_findings(self):
        self.build(2)
        self.assertEqual(handover.qfield_findings(self.project), [])

    def test_a_built_project_names_the_fonts_its_labels_need(self):
        self.build(3)
        self.assertEqual(handover.qfield_findings(self.project), ["fonts to install on the device: DejaVu Sans"])


if __name__ == "__main__":
    unittest.main()
