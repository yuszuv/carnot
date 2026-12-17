#!/usr/bin/env python3
"""Build a proof folder: render several commits of a map project and show, between neighbours, what changed in red.

Needs: QGIS's Python (for Qt's QImage and numpy); `andruck.py` run with another Python runs itself again with QGIS's, and says
so with exit 3 when there is none. git and a build command of the project. Optional (E5): pdftoppm, for --pdf.

    andruck.py --commits A B C --build "<command>" --png export/map.png [--share data/prepared] --out mappe/
    andruck.py --commits A B C --build "<command>" --pdf export/map.pdf [--dpi 100] --out mappe/

Run it from inside the repository (its top is where the paths start). --share, --png and --pdf are paths inside it (relative, no `..`):
anything else is refused, and so is an image that is a link out of the checkout. The commits unpack with tarfile's "data" filter, so a link
that points out of the tree is an error line (a link inside it unpacks as it is); that needs Python 3.12 or 3.11.4 or newer, and the
filter is sound from 3.11.13, 3.12.11 and 3.13.4 on (fixes of mid-2025, CVE-2025-4517 among them). For each commit, in order:

  1. `git archive <commit>` is unpacked into a temporary folder: no `git worktree`, the repository's checkout and its
     worktree list stay as they are (E4). What the commit does not hold, because it is ignored (the prepared data), comes in
     with --share: that folder of the repository is linked into the checkout as a symlink (copied on Windows). It is the real
     folder: a build that writes into it changes the repository's data. A commit that holds files in it is refused (an error line
     that says to share the ignored folder, data/prepared rather than data).
  2. --build runs there, with the checkout as its working directory, in a shell; it must exit 0 (a failure stops andruck with
     the build's log, exit 1). The temporary folder is removed afterwards, also after a failure.
  3. --png is the image the build writes; --pdf the PDF it writes, whose first page is rastered with pdftoppm (at --dpi,
     default 100) so the folder shows the print PDF itself and not only QGIS's picture of the map.

Between neighbours (the second commit against the first, the third against the second) a pixel differs when one of its channels
differs by more than 5 % (13 of 255 or more; antialiasing noise stays below). The changed pixels are laid red over a faded copy of
the later image. Images of two sizes cannot be compared: the pair is shown without a diff.

The folder: <n>-<commit>.png per commit, diff-<n>-<m>.png per pair, index.html (per pair the earlier image, the later one, the
diff, the numbers and the commit line; one file with relative images, no script, no external address) and report.json (the same
numbers: changed pixels, their share of the sheet, the bounding box x/y/width/height).

Exit 0; 1 on bad input, a failed build or a file that cannot be written (`error: cannot write <file>: …`; always an `error:`
line, no traceback); 3 without QGIS, or with --pdf and no pdftoppm (use --png then, with the PNG your build writes).

    import andruck
    andruck.diff_images("a.png", "b.png", "diff.png")   # {"changed": 48, "total": 1200, "bbox": {"x": 10, ...}} or None (sizes differ)
    andruck.share("data/prepared", "/tmp/x/data/prepared")   # a symlink, a copy on Windows

For a Ruby reader: `with … as f:` is a block that closes the file; `subprocess.run(..., check=True)` raises when the command
fails (`system(cmd) or raise`); a numpy array is a matrix that `a != b` compares in one go (no `each`), `a.max(axis=2)` is the
largest of the channels per pixel; `html.escape` is `CGI.escapeHTML`; `sys.exit(n)` is `exit n`; `main(argv)` returns the exit code.
"""
import argparse
import contextlib
import html
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from typing import NamedTuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qgis_run  # noqa: E402  (stdlib only)

if __name__ == "__main__":                       # first: numpy and PyQGIS may not be in this Python
    sys.stdout.reconfigure(encoding="utf-8")
    _code = qgis_run.rerun_with_qgis(__file__, sys.argv[1:])
    if _code is not None:
        sys.exit(_code)

THRESHOLD = 0.05 * 255          # a channel must differ by more than this (12.75, so 13 or more)
FADE = 0.35                     # the later image under the red diff keeps this much of its colour, the rest is paper white
NO_SUBJECT = "(no subject)"     # shown for a commit whose message is empty
PDFTOPPM_MISSING = "andruck: --pdf needs pdftoppm (poppler), which is not installed; use --png with the PNG your build writes"


@contextlib.contextmanager
def writing(path: str):
    """`with writing(path):` turns an OSError of the block (no permission, a folder in the way, a full disk) into a
    ValueError `cannot write <path>: <what the system says>`, which main() prints as an error line."""
    try:
        yield
    except OSError as error:
        raise ValueError(f"cannot write {path}: {error.strerror or error}") from None


class Commit(NamedTuple):
    full: str
    short: str
    subject: str


# ---------------------------------------------------------------- git

def git(root: str, *args: str) -> str:
    """The stdout of `git -C root args`. ValueError with git's message when it fails."""
    result = subprocess.run(["git", "-C", root, *args], capture_output=True)
    if result.returncode:
        raise ValueError(result.stderr.decode("utf-8", "replace").strip() or f"git {args[0]} failed")
    return result.stdout.decode("utf-8", "replace").strip()


def repo_root() -> str:
    try:
        return git(".", "rev-parse", "--show-toplevel")
    except FileNotFoundError as e:
        raise ValueError("git not found") from e
    except ValueError as e:
        raise ValueError("not a git repository") from e


def resolve(root: str, rev: str) -> Commit:
    """The commit `rev` names (a hash, a branch, HEAD~2). ValueError 'no commit <rev>'."""
    try:
        full = git(root, "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}")
    except ValueError as e:
        raise ValueError(f"no commit {rev}") from e
    short, _, subject = git(root, "log", "-1", "--format=%h%n%s", full).partition("\n")     # git() strips: no subject leaves no second line
    return Commit(full, short, subject or NO_SUBJECT)


def checkout(root: str, commit: Commit, dest: str) -> None:
    """`git archive <commit> | tar -x` into `dest` (the tar side is Python's tarfile, so no tar command is needed).

    Extracted with the "data" filter: nothing lands outside `dest`, and a link that points out of it (`ln -s /etc/passwd x`) or
    a device file is refused. A link inside the tree, with a relative target, unpacks as it is. ValueError 'cannot unpack' for what
    the filter or the archive refuses, and when this Python has no extraction filters (3.12, and 3.11.4 or newer). The filter had
    ways around it until 3.11.13, 3.12.11 and 3.13.4 (CVE-2025-4517 and others, mid-2025); the input is the user's own repository,
    so an older Python with filters still runs."""
    if not hasattr(tarfile, "data_filter"):
        raise ValueError("cannot unpack the commits safely: this Python has no tarfile extraction filters (3.12, or 3.11.4 or newer)")
    os.makedirs(dest, exist_ok=True)
    try:
        with subprocess.Popen(["git", "-C", root, "archive", "--format=tar", commit.full], stdout=subprocess.PIPE, stderr=subprocess.PIPE) as git_archive:
            with tarfile.open(fileobj=git_archive.stdout, mode="r|") as tar:
                tar.extractall(dest, filter="data")
            git_archive.stdout.read()                   # the padding after the archive, so git can end
            error = git_archive.stderr.read().decode("utf-8", "replace").strip()
    except tarfile.TarError as e:
        raise ValueError(f"cannot unpack {commit.short}: {e}") from e
    if git_archive.returncode:
        raise ValueError(f"git archive {commit.short} failed: {error}")


def safe_path(base: str, relative: str, what: str, resolve: bool = True) -> str:
    """`relative` joined to `base`, when it stays inside `base`; else ValueError naming `what` (the option it came from).

    Refused: an absolute path, a drive, a `..` component, and the folder itself. With `resolve` (a path in the checkout, which
    the build and the unpacked commit can fill with links) the real path must lie under the real `base` too."""
    parts = [part for part in relative.replace("\\", "/").split("/") if part not in ("", ".")]
    if not parts or ".." in parts or os.path.isabs(relative) or os.path.splitdrive(relative)[0] or relative.startswith(("/", "\\")):
        raise ValueError(f"{what} {relative} must stay inside the repository (no .., not absolute)")
    path = os.path.join(base, *parts)
    if resolve and os.path.commonpath([os.path.realpath(base), os.path.realpath(path)]) != os.path.realpath(base):
        raise ValueError(f"{what} {relative} leads outside the checkout")
    return path


def share(source: str, dest: str, platform: str = sys.platform) -> None:
    """Make the folder `source` appear at `dest` (the folders above it are made): a symlink, a copy on Windows, where a symlink
    needs a privilege. FileNotFoundError when `source` is not there."""
    if not os.path.exists(source):
        raise FileNotFoundError(f"shared folder {source} not found")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if platform == "win32":
        shutil.copytree(source, dest)
    else:
        os.symlink(os.path.abspath(source), dest, target_is_directory=True)


# ---------------------------------------------------------------- building

def build(command: str, cwd: str) -> None:
    """Run the build command in a shell in `cwd`. subprocess.CalledProcessError (its .output is the log) when it exits non-zero.

    The build does not inherit KANEVAS_REEXEC (set when andruck ran itself again in QGIS's Python): a kanevas script the build
    starts must be free to do the same."""
    env = {k: v for k, v in os.environ.items() if k != qgis_run.REEXEC}
    subprocess.run(command, shell=True, cwd=cwd, check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)


def rasterise(pdf: str, png: str, dpi: int) -> None:
    """The first page of `pdf` as `png`, with pdftoppm. ValueError with its message when it fails."""
    tool = qgis_run.tool("pdftoppm")
    result = subprocess.run([tool, "-png", "-r", str(dpi), "-f", "1", "-l", "1", "-singlefile", pdf, os.path.splitext(png)[0]],
                            capture_output=True)
    if result.returncode or not os.path.isfile(png):
        raise ValueError(f"pdftoppm failed on {pdf}: {result.stderr.decode('utf-8', 'replace').strip()}")


# ---------------------------------------------------------------- the diff (Qt's QImage, numpy)

def load_rgba(path: str):
    """The image as a numpy array (height, width, 4) of bytes R, G, B, A. ValueError when Qt cannot read it."""
    import numpy
    from qgis.PyQt.QtGui import QImage
    image = QImage(path)
    if image.isNull():
        raise ValueError(f"cannot read the image {path}")
    image = image.convertToFormat(QImage.Format.Format_RGBA8888)
    raw = numpy.frombuffer(image.constBits().asarray(image.sizeInBytes()), dtype=numpy.uint8)
    return raw.reshape(image.height(), image.bytesPerLine())[:, :image.width() * 4].reshape(image.height(), image.width(), 4).copy()


def image_size(path: str) -> tuple:
    """(width, height) of the image."""
    height, width, _ = load_rgba(path).shape
    return width, height


def diff_images(before: str, after: str, out_png: str) -> dict | None:
    """Compare two images, write the red diff to `out_png` and return {"changed": pixels, "total": pixels, "bbox": {"x", "y",
    "width", "height"} | None}. None, and no file, when the images differ in size. A pixel changed when one of its four channels
    differs by more than 5 %. ValueError when an image cannot be read or the diff cannot be written."""
    import numpy
    from qgis.PyQt.QtGui import QImage
    a, b = load_rgba(before), load_rgba(after)
    if a.shape != b.shape:
        return None
    height, width, _ = a.shape
    changed = numpy.abs(a.astype(numpy.int16) - b.astype(numpy.int16)).max(axis=2) > THRESHOLD
    shown = (b[:, :, :3] * FADE + 255 * (1 - FADE)).astype(numpy.uint8)
    shown[changed] = (255, 0, 0)
    pixels = numpy.dstack([shown, numpy.full((height, width), 255, dtype=numpy.uint8)])
    image = QImage(pixels.tobytes(), width, height, width * 4, QImage.Format.Format_RGBA8888).copy()
    if not image.save(out_png):
        raise ValueError(f"cannot write {out_png}")
    count = int(changed.sum())
    box = None
    if count:
        rows, columns = numpy.where(changed.any(axis=1))[0], numpy.where(changed.any(axis=0))[0]
        box = {"x": int(columns[0]), "y": int(rows[0]), "width": int(columns[-1] - columns[0] + 1), "height": int(rows[-1] - rows[0] + 1)}
    return {"changed": count, "total": width * height, "bbox": box}


# ---------------------------------------------------------------- the folder

CSS = """body{font:14px/1.4 sans-serif;margin:1.5em;color:#222}h1{font-size:1.4em}h2{font-size:1.1em;margin-top:2em}
.row{display:flex;gap:1em;align-items:flex-start}figure{margin:0;flex:1}img{max-width:100%;border:1px solid #ccc}
figcaption{font-size:12px;color:#555}code{background:#eee;padding:0 .2em}.numbers{margin:.3em 0}"""


def commit_line(commit: dict) -> str:
    return f"<code>{html.escape(commit['short'])}</code> {html.escape(commit['subject'])}"


def figure(image: str, caption: str) -> str:
    return f'<figure><img src="{html.escape(image)}" alt="{html.escape(caption)}"><figcaption>{html.escape(caption)}</figcaption></figure>'


def numbers_text(pair: dict) -> str:
    if pair["changed"] is None:
        return "The sheets differ in size: no diff."
    if not pair["changed"]:
        return "Identical."
    box = pair["bbox"]
    return (f"{pair['changed']} of {pair['total']} pixels differ ({pair['share'] * 100:.2f} % of the sheet), "
            f"box {box['width']}x{box['height']}+{box['x']}+{box['y']}.")


def index_html(report: dict) -> str:
    """The page: per pair the earlier image, the later one and the diff, with the numbers and the commit line. One file."""
    commits = report["commits"]
    parts = ["<!DOCTYPE html>", '<html lang="en"><head><meta charset="utf-8"><title>Andruck</title>', f"<style>{CSS}</style></head><body>",
             "<h1>Andruck</h1>", "<ol>" + "".join(f"<li>{commit_line(c)}</li>" for c in commits) + "</ol>"]
    if len(commits) == 1:
        parts.append(f'<div class="row">{figure(commits[0]["image"], commits[0]["short"])}</div>')
    for number, pair in enumerate(report["pairs"]):
        before, after = commits[number], commits[number + 1]
        parts.append(f"<h2>{html.escape(before['short'])} → {html.escape(after['short'])}</h2>")
        parts.append(f'<p class="commits">{commit_line(before)} → {commit_line(after)}</p>')
        parts.append(f'<p class="numbers">{html.escape(numbers_text(pair))}</p>')
        figures = [figure(before["image"], before["short"]), figure(after["image"], after["short"])]
        if pair["image"]:
            figures.append(figure(pair["image"], "diff"))
        parts.append('<div class="row">' + "".join(figures) + "</div>")
    parts.append("</body></html>")
    return "\n".join(parts) + "\n"


def pair_line(before: Commit, after: Commit, pair: dict, sizes: tuple) -> str:
    if pair["changed"] is None:
        return f"{before.short} → {after.short}: sizes differ ({sizes[0][0]}x{sizes[0][1]}, {sizes[1][0]}x{sizes[1][1]}), no diff"
    if not pair["changed"]:
        return f"{before.short} → {after.short}: identical"
    box = pair["bbox"]
    return (f"{before.short} → {after.short}: {pair['changed']} of {pair['total']} px differ ({pair['share'] * 100:.2f} %), "
            f"box {box['width']}x{box['height']}+{box['x']}+{box['y']}")


# ---------------------------------------------------------------- the command

def render_commit(root: str, commit: Commit, number: int, args, out: str) -> str:
    """Check out and build one commit, put its image into `out` as <number>-<commit>.png → that file name.
    The temporary folder is gone when this returns, or raises."""
    name = f"{number}-{commit.short}.png"
    work = tempfile.mkdtemp(prefix="andruck-")
    try:
        checkout(root, commit, work)
        for folder in args.share:
            dest = safe_path(work, folder, "--share")
            if os.path.lexists(dest):                   # the commit holds files there: no link can go in its place
                shown = folder.replace("\\", "/").rstrip("/")
                raise ValueError(f"commit {commit.short} holds files in {shown}/, so it cannot be shared: give --share the folder "
                                 f"git ignores (data/prepared rather than data)")
            share(safe_path(root, folder, "--share", resolve=False), dest)
        try:
            build(args.build, work)
        except subprocess.CalledProcessError as e:
            log = (e.output or b"").decode("utf-8", "replace").rstrip()
            raise BuildFailed(f"the build failed for {commit.short} (exit {e.returncode})", log) from e
        built = safe_path(work, args.pdf or args.png, "--pdf" if args.pdf else "--png")
        if not os.path.isfile(built):
            raise ValueError(f"the build of {commit.short} wrote no {args.pdf or args.png}")
        if args.pdf:
            rasterise(built, os.path.join(out, name), args.dpi)
        else:
            with writing(os.path.join(out, name)):
                shutil.copyfile(built, os.path.join(out, name))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return name


class BuildFailed(Exception):
    """A build that exited non-zero: args are the error line and the build's log."""


def main(argv: list) -> int:
    parser = argparse.ArgumentParser(description="Render commits of a map project and show the red diff between neighbours.")
    parser.add_argument("--commits", nargs="+", required=True, metavar="COMMIT", help="the commits to render, in the order of the pairs")
    parser.add_argument("--build", required=True, help="the command that builds the map in a checkout (a shell command line)")
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--png", help="the image the build writes, relative to the checkout")
    what.add_argument("--pdf", help="the PDF the build writes; its first page is rastered with pdftoppm")
    parser.add_argument("--dpi", type=int, default=100, help="resolution of the PDF raster (default 100)")
    parser.add_argument("--share", action="append", default=[], metavar="FOLDER", help="a folder of the repository (ignored data) to link into each checkout")
    parser.add_argument("--out", required=True, help="the proof folder")
    args = parser.parse_args(argv)
    if args.pdf and not qgis_run.tool("pdftoppm"):
        print(PDFTOPPM_MISSING)
        return qgis_run.NO_QGIS_EXIT
    try:
        root = repo_root()
        commits = [resolve(root, rev) for rev in args.commits]
        for folder in args.share:
            if not os.path.exists(safe_path(root, folder, "--share", resolve=False)):
                raise ValueError(f"shared folder {folder} not found in {root}")
        safe_path(root, args.pdf or args.png, "--pdf" if args.pdf else "--png", resolve=False)
        with writing(args.out):
            os.makedirs(args.out, exist_ok=True)
        report = {"mode": "pdf" if args.pdf else "png", "output": args.pdf or args.png, "commits": [], "pairs": []}
        for number, commit in enumerate(commits, 1):
            name = render_commit(root, commit, number, args, args.out)
            size = image_size(os.path.join(args.out, name))
            report["commits"].append({"commit": commit.full, "short": commit.short, "subject": commit.subject, "image": name, "size": list(size)})
            print(f"built {commit.short} {commit.subject} ({size[0]}x{size[1]})")
        for number, (before, after) in enumerate(zip(commits, commits[1:]), 1):
            name = f"diff-{number}-{number + 1}.png"
            result = diff_images(os.path.join(args.out, report["commits"][number - 1]["image"]),
                                 os.path.join(args.out, report["commits"][number]["image"]), os.path.join(args.out, name))
            pair = {"before": before.short, "after": after.short, "image": name if result else None,
                    "changed": result and result["changed"], "total": result and result["total"],
                    "share": result and round(result["changed"] / result["total"], 6), "bbox": result and result["bbox"]}
            report["pairs"].append(pair)
            print(pair_line(before, after, pair, (report["commits"][number - 1]["size"], report["commits"][number]["size"])))
        report_json, index = os.path.join(args.out, "report.json"), os.path.join(args.out, "index.html")
        with writing(report_json), open(report_json, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
            f.write("\n")
        with writing(index), open(index, "w", encoding="utf-8") as f:
            f.write(index_html(report))
    except BuildFailed as e:
        print(f"error: {e.args[0]}")
        if e.args[1]:
            print(e.args[1])
        return 1
    except (ValueError, OSError) as e:
        print(f"error: {e}")
        return 1
    count, pairs = len(commits), len(report["pairs"])
    print(f"wrote {os.path.join(args.out, 'index.html')} and report.json ({count} commit{'s' if count != 1 else ''}, {pairs} pair{'s' if pairs != 1 else ''})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
