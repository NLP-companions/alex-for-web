"""aLex web: unpack an export zip (export.py) into a data folder, as the website's build does with its corpus (build.py).

The desktop analyser makes a *workspace* from an export zip; the website has no workspaces (docs/PLAN.md, D8 and D15), so only the
unpacking is kept: the books go into the folder's `books/`, which the library always reads, and the owner's work (library.json,
annotations.json, topic models, reference files) beside them, exactly as the analyser reads them. Nothing is merged with anything.

`unpack` raises `ValueError` for a zip that can't be used (not a zip, not one of ours, another format, an incomplete book, no books);
the folder is then left as it was.
"""
from __future__ import annotations

import json
import re
import shutil
import zipfile
from pathlib import Path

from . import export
from .library import write_json

# the only files taken from a zip (anything else in it is ignored): export.py's layout
IMPORTED = re.compile(r"books/[^/]+/[^/]+|topics/[^/]+\.json|references/[^/]+\.json")
SYSTEM_FILES = {".DS_Store"}     # what macOS's Finder writes into a folder it shows: a folder holding only these counts as empty


def unpack(zip_path, folder) -> dict:
    """Unpack the export zip at `zip_path` into the data folder `folder`, which must not exist or be empty -> the zip's manifest.
    The folder is built beside itself (`<folder>.importing`) and moved into place only when complete, so a bad zip leaves nothing behind.
    Files of `SYSTEM_FILES` in the folder don't count (they are removed)."""
    folder = Path(folder)
    if folder.exists() and any(p.name not in SYSTEM_FILES for p in folder.iterdir()):
        raise ValueError(f"{folder} is not empty.")
    try:
        z = zipfile.ZipFile(zip_path)
    except (zipfile.BadZipFile, OSError):
        raise ValueError("That isn't a zip file.") from None
    with z:
        manifest = _manifest(z)
        building = folder.with_name(folder.name + ".importing")
        shutil.rmtree(building, ignore_errors=True)
        try:
            for member in z.namelist():
                if IMPORTED.fullmatch(member) and ".." not in member.split("/") and "\\" not in member:    # stream each file out
                    target = building / member
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with z.open(member) as src, open(target, "wb") as dst:
                        shutil.copyfileobj(src, dst)
            state = _json(z, "state/library.json")
            state["sources"] = []                                  # the books folder is always read; there are no other folders
            write_json(building / "library.json", state)
            if "state/annotations.json" in z.namelist():
                write_json(building / "annotations.json", _json(z, "state/annotations.json"))
            if folder.exists():
                for p in folder.iterdir():                         # only system files (checked above)
                    p.unlink()
                folder.rmdir()                                     # make way for the finished folder
            folder.parent.mkdir(parents=True, exist_ok=True)
            building.rename(folder)
        except BaseException:
            shutil.rmtree(building, ignore_errors=True)
            raise
    return manifest


def _manifest(z: zipfile.ZipFile) -> dict:
    """The manifest of an export zip, checked: it must be one of ours, of a format this version reads, with books that are complete."""
    try:
        manifest = json.loads(z.read("manifest.json"))
        books = manifest["books"]
        z.getinfo("state/library.json")
    except (KeyError, ValueError, TypeError):
        raise ValueError("That isn't an export from the analyser (manifest.json or state/library.json is missing or unreadable).") from None
    if manifest.get("format") != export.FORMAT:
        raise ValueError(f"That export has format {manifest.get('format')}; this version of the analyser reads format {export.FORMAT}.")
    names = set(z.namelist())
    for bid in books:
        if not all(f"books/{bid}/{bid}.{ext}" in names for ext in ("tokens", "entities")):
            raise ValueError(f"The book “{bid}” in that export is incomplete (its .tokens or .entities file is missing).")
    if not books:
        raise ValueError("That export holds no books.")
    return manifest


def _json(z, member) -> dict:
    """A JSON object from a zip member, or a `ValueError` naming it."""
    try:
        data = json.loads(z.read(member))
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise ValueError(f"{member} in that export can't be read.")
    return data
