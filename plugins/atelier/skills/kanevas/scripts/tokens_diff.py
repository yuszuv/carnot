#!/usr/bin/env python3
"""Read the token variables back from a saved QGIS project and list what was changed by hand, as proposals for imhof.

Needs: Python 3 and nothing else (no QGIS: a project file is XML, a .qgz a zip of one). It only reads: it never writes
tokens.json, nor any other file of the design folder; the tokens are imhof's to change, in a tailoring round.

    tokens_diff.py PROJECT.qgz|PROJECT.qgs --variables design/build/project-variables.json [--check]

build_assets.py writes project-variables.json, the variables the project should have: for each `tok_*` its token path, its value
and its unit. The project has the variables it was saved with. A change by hand in QGIS (Project properties, Variables) is a
difference between the two. The output is, per difference, one line, and then the proposals as JSON, one tailoring decision for
each variable whose value changed:

    tokens_diff: 2 changes in karte.qgz
    changed tok_role_map_water (role.map.water): #8fb8d8 → #112233
    missing tok_size_type_xs (size.type.xs): 8pt, not in the project
    extra tok_role_map_wood: #445566, in the project and not in project-variables.json
    proposals for imhof (tailoring decisions):
    [
      {"decision": "adapt", "from": "role.map.water", "to": "role.map.water", "value": "#112233", "by": "user",
       "reason": "changed in karte.qgz"}
    ]

A size is written with its unit as its token has it (0.7mm, 9pt); a colour is #rrggbb. A variable that is missing or extra has
no proposal (there is no value to take over, or no token to take it to); the line says so. Only variables named tok_* count as
extra: the project may have its own. Exit 0; with --check 1 when anything differs; 1 also on bad input (an `error:` line, no traceback).

    import tokens_diff
    changes = tokens_diff.diff(tokens_diff.read_variables("karte.qgz"), project_variables)   # [Change]
    tokens_diff.proposal(changes[0], "karte.qgz")      # the decision, or None for a missing or extra variable

The diff is keyed on the token path, not on the unit: a variable name alone loses the unit (`size.type.xs` is in pt, and
`size.a-b` and `size.a.b` have one variable name), so the Change names the token and the proposal's "from" and "to" are that
path (imhof's `build_tokens.py --check` wants a "from" for every adapt: a path under source, or the design token it changes).

For a Ruby reader: a NamedTuple is a Struct; `zipfile.ZipFile` is Zip::File; `ET.fromstring` is `Nokogiri::XML(...)`; `for x in xs:`
is `xs.each`; `sys.exit(n)` is `exit n`; `main(argv)` returns the exit code.
"""
import argparse
import json
import math
import os
import sys
import xml.etree.ElementTree as ET
import zipfile
from typing import NamedTuple

PREFIX = "tok_"                  # the variables this skill writes; others in the project are the user's own


class Change(NamedTuple):
    variable: str                # tok_role_map_water
    token: str | None            # role.map.water; None for an extra variable (no token has it)
    old: str | None              # what the tokens say ("#8fb8d8", "0.5mm"); None for an extra variable
    new: str | None              # what the project has; None for a missing variable
    kind: str                    # "changed" | "missing" | "extra"


# ---------------------------------------------------------------- reading the project

def project_xml(path: str) -> str:
    """The XML text of a project: the file itself (.qgs) or the .qgs inside the zip (.qgz). ValueError when it cannot be read."""
    try:
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as z:
                names = [n for n in z.namelist() if n.lower().endswith(".qgs")]
                if not names:
                    raise ValueError(f"{path} is a zip without a .qgs project in it")
                return z.read(names[0]).decode("utf-8")
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError, zipfile.BadZipFile) as e:
        raise ValueError(f"cannot read {path}: {e}") from e


def string_list(variables: ET.Element, name: str) -> list | None:
    """The <value> texts of the QStringList `name` in the Variables section: QGIS writes it as <name> and as <properties name="…">."""
    for child in variables:
        if child.tag == name or (child.tag == "properties" and child.get("name") == name):
            return [value.text or "" for value in child.findall("value")]
    return None


def read_variables(path: str) -> dict:
    """{name: text} of the project variables of a saved project, as texts (QGIS saves a number as its text). ValueError when
    `path` is no QGIS project or cannot be read; a project without variables has none."""
    text = project_xml(path)
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        raise ValueError(f"{path} is no QGIS project: {e}") from e
    if root.tag != "qgis":
        raise ValueError(f"{path} is no QGIS project (the root is <{root.tag}>)")
    variables = root.find("properties/Variables")                   # QGIS writes the section twice: as <Variables> and as
    if variables is None:                                           # <properties name="Variables"> (older versions only that)
        variables = root.find("properties/properties[@name='Variables']")
    if variables is None:
        return {}
    names, values = string_list(variables, "variableNames"), string_list(variables, "variableValues")
    if names is None and values is None:
        return {}
    if names is None or values is None or len(names) != len(values):
        raise ValueError(f"{path} has {len(names or [])} variable names and {len(values or [])} values")
    return dict(zip(names, values))


# ---------------------------------------------------------------- comparing

def number_text(number: float) -> str:
    """0.5 → '0.5', 8.0 → '8' (the shortest text that reads back as the same number)."""
    return str(int(number)) if float(number).is_integer() else repr(float(number))


def as_number(text) -> float | None:
    try:
        number = float(text)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def written(value, unit: str | None) -> str:
    """A value the way its token writes it: '#rrggbb', or the number with its unit ('0.5mm', '8pt'; a number without a unit stays one)."""
    return value if isinstance(value, str) else number_text(value) + (unit or "")


def same(expected, found: str) -> bool:
    """A colour is the same in either case, a size when the numbers are (0.5 and 0.50)."""
    if isinstance(expected, str):
        return expected.strip().lower() == found.strip().lower()
    number = as_number(found)
    return number is not None and math.isclose(number, expected, rel_tol=1e-9, abs_tol=1e-9)


def diff(project_vars: dict, expected: dict) -> list:
    """The Changes between what the project has ({name: text}) and what project-variables.json says ({name: {"token", "value",
    "unit"}}): the changed and missing ones in the order of `expected`, then the extra tok_* ones in the order of the project."""
    changes = []
    for name, entry in expected.items():
        unit, old = entry.get("unit"), written(entry["value"], entry.get("unit"))
        if name not in project_vars:
            changes.append(Change(name, entry["token"], old, None, "missing"))
        elif not same(entry["value"], project_vars[name]):
            found = project_vars[name]
            number = as_number(found) if not isinstance(entry["value"], str) else None
            changes.append(Change(name, entry["token"], old, written(number, unit) if number is not None else found, "changed"))
    for name, found in project_vars.items():
        if name.startswith(PREFIX) and name not in expected:
            changes.append(Change(name, None, None, found, "extra"))
    return changes


def proposal(change: Change, project_file: str) -> dict | None:
    """The tailoring decision for a changed variable: the token to adapt (`from` and `to` both its own path: the design token
    it changes, which imhof's check accepts as the source of an adapt) and the value to adapt it to; None for any other kind."""
    if change.kind != "changed":
        return None
    return {"decision": "adapt", "from": change.token, "to": change.token, "value": change.new, "by": "user",
            "reason": f"changed in {os.path.basename(project_file)}"}


# ---------------------------------------------------------------- the command

def line(change: Change) -> str:
    if change.kind == "changed":
        return f"changed {change.variable} ({change.token}): {change.old} → {change.new}"
    if change.kind == "missing":
        return f"missing {change.variable} ({change.token}): {change.old}, not in the project"
    return f"extra {change.variable}: {change.new}, in the project and not in project-variables.json"


def load_expected(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict) or not all(isinstance(e, dict) and "token" in e and "value" in e for e in data.values()):
            raise ValueError("not a project-variables.json (each variable needs a token and a value)")
        return data
    except (OSError, ValueError) as e:        # json.JSONDecodeError is a ValueError
        raise ValueError(f"cannot read {path}: {e}") from e


def main(argv: list) -> int:
    parser = argparse.ArgumentParser(description="List the changes by hand in a project's token variables as proposals for imhof.")
    parser.add_argument("project", help="the saved QGIS project, .qgz or .qgs")
    parser.add_argument("--variables", required=True, help="design/build/project-variables.json, what the project should have")
    parser.add_argument("--check", action="store_true", help="exit 1 when anything differs")
    args = parser.parse_args(argv)
    try:
        expected = load_expected(args.variables)
        changes = diff(read_variables(args.project), expected)
    except ValueError as e:
        print(f"error: {e}")
        return 1
    name = os.path.basename(args.project)
    if not changes:
        print(f"tokens_diff: no change in {name}")
        return 0
    print(f"tokens_diff: {len(changes)} change{'s' if len(changes) != 1 else ''} in {name}")
    for change in changes:
        print(line(change))
    proposals = [p for p in (proposal(c, args.project) for c in changes) if p]
    if proposals:
        print("proposals for imhof (tailoring decisions):")
        print(json.dumps(proposals, ensure_ascii=False, indent=2))
    return 1 if args.check else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
