"""The sprite of a web map: the images (patterns and special symbols) of a tokens.json, as sprite.png and sprite.json at pixel ratio 1 and 2.

Needs: Python 3, numpy. The sprite is rastered by QGIS's QtSvg when this Python has PyQGIS, else by the optional command
`rsvg-convert` (qgis_run.tool); with neither there is no sprite (sprite_files returns None).

    import sprite
    sprite.sprite_files(T)       # {"sprite.png": bytes, "sprite.json": text, "sprite@2x.png": …, "sprite@2x.json": …}, {} when there
                                 # is nothing to draw, None without a rasteriser; build_assets.write_files(out, files) writes them
    sprite.check_names(T)        # ValueError when two images would get one name
    sprite.names(T)              # [(image name, "symbol.heath"), …] in the order of the sprite

An image is named after its symbol: the path without the leading `symbol`, joined by -; a second pattern layer of one symbol gets
-2, -3 … Two images with one name (`symbol.a-b` and `symbol.a.b`, or a symbol named like a second pattern layer) would share one
picture without a word, so check_names refuses them with both named; the style build runs it with or without a rasteriser.

The screen zoom rule helpers (zoom_rule, px_per_mm, warn) live here because the sprite's pixels are in them and web_style needs
the sprite's names: web_style imports this file, never the other way round.

For a Ruby reader: a dict is a Hash, a list an Array, `for x in xs:` is `xs.each do |x|`, an f-string f"{x}" is "#{x}",
`x or y` is `x || y`, `yield` makes a lazy Enumerator, and `def f(x: str) -> int:` only annotates types (nothing is enforced).
"""
import importlib.util
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import map_assets  # noqa: E402
import qgis_run  # noqa: E402
import tokens_io  # noqa: E402
from tokens_io import ext, groups_with  # noqa: E402

CSS_PX_PER_MM = 96 / 25.4                    # a CSS pixel is 1/96 inch: the size of a mm without a zoom rule
SPRITE_GAP = 1                               # px between two images of the sprite at pixel ratio 1


def zoom_rule(T: tokens_io.Tokens):
    """screen.zoom of the tokens (check_screen has passed it), or None."""
    screen = ext(T.data).get("screen")
    zoom = screen.get("zoom") if isinstance(screen, dict) else None
    return zoom if isinstance(zoom, dict) else None


def px_per_mm(T: tokens_io.Tokens) -> float:
    """The px of one mm at the reference zoom: screen.zoom.pxPerMm, or CSS_PX_PER_MM without a zoom rule."""
    zoom = zoom_rule(T)
    return zoom["pxPerMm"] if zoom else CSS_PX_PER_MM


def warn(T: tokens_io.Tokens, text: str) -> None:
    """A warning, once."""
    if text not in T.warnings:
        T.warnings.append(text)


def sprite_name(path: tuple, index: int = 0) -> str:
    """The name of a symbol's image in the sprite: its path without the leading `symbol`, joined by -; a second pattern
    layer of one symbol gets -2, -3 …"""
    parts = path[1:] if path[0] == "symbol" and len(path) > 1 else path
    return "-".join(parts) + (f"-{index + 1}" if index else "")


def wanted(T: tokens_io.Tokens):
    """(name, path, index, symbol, layer) of every image the symbols of tokens.json call for, in the order of the symbols: a special
    symbol (`layer` is None) and each pattern layer of a symbol (`index` counts them from 0)."""
    for path, group in groups_with(T.data, "symbol"):
        symbol = ext(group)["symbol"]
        if not isinstance(symbol, dict):
            continue
        if symbol.get("form") == "special":
            yield sprite_name(path), path, 0, symbol, None
            continue
        index = 0
        for layer in map_assets.expand_casing(T, symbol.get("layers") if isinstance(symbol.get("layers"), list) else []):
            if not isinstance(layer, dict) or layer.get("kind") != "pattern" or tokens_io.missing_keys(layer):
                continue
            yield sprite_name(path, index), path, index, symbol, layer
            index += 1


def names(T: tokens_io.Tokens) -> list:
    """[(image name, whose)] of the sprite, in order: whose is `symbol.heath`, or `symbol.heath (its pattern 2)`."""
    return [(name, ".".join(path) + (f" (its pattern {index + 1})" if index else "")) for name, path, index, _, _ in wanted(T)]


def check_names(T: tokens_io.Tokens) -> None:
    """ValueError when two images get one name: the style would draw both with the first one's picture."""
    seen = {}
    for name, where in names(T):
        if name in seen:
            raise ValueError(f"sprite name {name!r} is made by {seen[name]} and {where}: rename one of them")
        seen[name] = where


class Image:
    """One image of the sprite at pixel ratio 1: its name, its size in px and the SVG nodes (inside `box`) that draw it."""

    def __init__(self, name: str, width: int, height: int, drawing: str):
        self.name, self.width, self.height, self.drawing = name, width, height, drawing


def placed(node, prefix: str, x: float, y: float, width: float, height: float) -> str:
    """The drawing `node` (map_assets.read_drawing) scaled to fit width × height px and put at x, y: the markup of a group.
    What the <svg> root itself carries (a fill for all) stays on an inner group; ids get `prefix`, so images do not collide."""
    name, attributes, children = node
    min_x, min_y, box_w, box_h = map_assets.view_box(attributes)
    scale = min(width / box_w, height / box_h)
    shift_x, shift_y = x + (width - box_w * scale) / 2 - min_x * scale, y + (height - box_h * scale) / 2 - min_y * scale
    rest = {key: value for key, value in attributes.items() if key not in ("viewBox", "width", "height", "transform", "xmlns")}
    inner = map_assets.node_markup(("g", rest, children), map_assets.node_ids(node), prefix)
    return f'<g transform="translate({shift_x:.4f} {shift_y:.4f}) scale({scale:.6f})">{inner}</g>'


def read_node(T, where: str, relative, colours: dict):
    """The drawing of a tile or special file with the colours put in, or None (a warning names what is left out)."""
    node = map_assets.read_drawing(os.path.join(T.base_dir, relative), colours) if isinstance(relative, str) and relative else None
    if node is None:
        warn(T, f"{where}: drawing {relative} not readable — not in the sprite")
    return node


def sprite_images(T: tokens_io.Tokens) -> list:
    """The Images of the sprite, in the order of the symbols of tokens.json: every pattern (one cell: `spacing` mm square, its
    mark in the middle, the ground left out, the ground is a fill of the style) and every special symbol, in px of the
    screen zoom rule (pxPerMm). A cell is a whole number of px, so the repeat is exact; its mm are scaled to it."""
    ppm = px_per_mm(T)
    images = []
    for name, path, _, symbol, layer in wanted(T):
        where = ".".join(path)
        if layer is None:
            colour, outline = (tokens_io.colour_of(T, symbol.get(key)) for key in ("color", "outline"))
            relative = tokens_io.special_file(symbol, path[-1], T.base_dir)
            node = read_node(T, where, relative, {"fill": colour or "#000000", "outline": outline or colour or "#000000"}) if relative else None
            if node is None:
                continue
            box_w, box_h = map_assets.view_box(node[1])[2:]
            longer = max(1, round(T.number(symbol["size"] if "size" in symbol else 5) * ppm))
            width, height = (longer, max(1, round(longer * box_h / box_w))) if box_w >= box_h else (max(1, round(longer * box_w / box_h)), longer)
            images.append(Image(name, width, height, placed(node, f"i{len(images)}", 0, 0, width, height)))
            continue
        colour = tokens_io.colour_of(T, layer["color"])
        node = read_node(T, where, layer.get("tile"), {"fill": colour, "outline": colour})
        if node is None:
            continue
        if tokens_io.is_number(layer.get("angle")) and layer["angle"] % 360:
            warn(T, f"pattern {name}: angle {layer['angle']} is not drawn on the web (a sprite cell repeats square)")
        spacing, mark = T.number(layer["spacing"]), T.number(layer["size"])
        cell = max(1, round(spacing * ppm))
        mark_w = mark * cell / spacing                                           # the mark's width in px, as the cell is scaled
        box_w, box_h = map_assets.view_box(node[1])[2:]
        mark_h = mark_w * box_h / box_w
        images.append(Image(name, cell, cell, placed(node, f"i{len(images)}", (cell - mark_w) / 2, (cell - mark_h) / 2, mark_w, mark_h)))
    return images


def sprite_layout(images: list, ratio: int) -> tuple:
    """(index, atlas width, atlas height): {name: {width, height, x, y, pixelRatio}} for sprite.json at `ratio`, one image under
    the other, the sizes in px at that ratio."""
    index, y = {}, 0
    for image in images:
        index[image.name] = {"height": image.height * ratio, "pixelRatio": ratio, "width": image.width * ratio,
                             "x": 0, "y": y * ratio}
        y += image.height + SPRITE_GAP
    return index, max(image.width for image in images) * ratio, max(0, y - SPRITE_GAP) * ratio


def atlas_svg(images: list, ratio: int) -> str:
    """One SVG for the whole sprite at `ratio`: each image in its own clipped group, the drawing in px of ratio 1 and the
    whole scaled by width and height (the viewBox is ratio 1)."""
    width = max(image.width for image in images)
    height = sum(image.height for image in images) + SPRITE_GAP * (len(images) - 1)
    clips, groups, y = [], [], 0
    for number, image in enumerate(images):
        clips.append(f'<clipPath id="clip{number}"><rect x="0" y="{y}" width="{image.width}" height="{image.height}"/></clipPath>')
        groups.append(f'<g clip-path="url(#clip{number})"><g transform="translate(0 {y})">{image.drawing}</g></g>')
        y += image.height + SPRITE_GAP
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width * ratio}" height="{height * ratio}" '
            f'viewBox="0 0 {width} {height}"><defs>{"".join(clips)}</defs>{"".join(groups)}</svg>')   # a clipPath outside defs is drawn by QtSvg


def rasteriser():
    """'qtsvg' when this Python has PyQGIS (QGIS's QtSvg), else 'rsvg' when rsvg-convert is found, else None."""
    if qgis_run.qgis_available() and importlib.util.find_spec("qgis") is not None:
        return "qtsvg"
    return "rsvg" if qgis_run.tool("rsvg-convert") else None


def render_png(svg: str, width: int, height: int, how: str) -> bytes:
    """The PNG (transparent ground, no timestamp or text chunk: the same bytes every run) of an SVG at width × height px."""
    if how == "rsvg":
        result = subprocess.run([qgis_run.tool("rsvg-convert"), "-f", "png", "-w", str(width), "-h", str(height)],
                                input=svg.encode("utf-8"), capture_output=True)
        if result.returncode != 0:
            raise ValueError(f"rsvg-convert failed: {result.stderr.decode('utf-8', 'replace').strip()}")
        return result.stdout
    qgis_run.start()
    from qgis.PyQt.QtCore import QBuffer, QByteArray, QIODevice
    from qgis.PyQt.QtCore import Qt
    from qgis.PyQt.QtGui import QImage, QPainter
    from qgis.PyQt.QtSvg import QSvgRenderer
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    if not renderer.isValid():
        raise ValueError("QtSvg cannot read the sprite drawing")
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter)
    painter.end()
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(buffer.data())


def sprite_files(T: tokens_io.Tokens):
    """{file name: bytes or text} of the sprite at pixel ratio 1 and 2, in the order sprite.png, sprite.json, sprite@2x.png,
    sprite@2x.json; {} when tokens.json has no pattern and no special symbol; None without a rasteriser (rasteriser()).
    A drawing that cannot be read is left out with a warning in T.warnings. ValueError when two images get one name (check_names,
    run first, also without a rasteriser) or the rasteriser fails."""
    check_names(T)
    how = rasteriser()
    if how is None:
        return None
    images = sprite_images(T)
    if not images:
        return {}
    files = {}
    for ratio, suffix in ((1, ""), (2, "@2x")):
        index, width, height = sprite_layout(images, ratio)
        files[f"sprite{suffix}.png"] = render_png(atlas_svg(images, ratio), width, height, how)
        files[f"sprite{suffix}.json"] = json.dumps(index, indent=2, ensure_ascii=False) + "\n"
    return files
