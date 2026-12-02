"""aLex web: `core/importzip.py`, which unpacks an export zip into a data folder (the website's build does it with its corpus).
These are the import tests of the analyser's workspaces, kept for what the website still does (docs/PLAN.md, D15)."""
from __future__ import annotations

import json
import zipfile

import pytest

from alex.core import export, importzip
from alex.core.library import Library
from test_export import make_work


def make_zip(lib, books, dest):
    """An export zip of `books` at `dest` (with some work in the library, see test_export.make_work)."""
    make_work(lib)
    export.write_zip(lib, books, dest)
    return dest


def rewrite(src, dst, change):
    """Copy a zip, letting `change(name, data) -> data or None` alter or drop members, and add nothing else."""
    with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst, "w") as b:
        for n in a.namelist():
            data = change(n, a.read(n))
            if data is not None:
                b.writestr(n, data)
    return dst


def test_an_export_becomes_a_data_folder_with_its_own_books_and_state(lib, tmp_path):
    """The books go into `books/` (always read; no other source), the owner's work beside them, exactly as the zip has it."""
    manifest = importzip.unpack(make_zip(lib, ["alpha", "beta"], tmp_path / "out.zip"), tmp_path / "site")
    assert sorted(manifest["books"]) == ["alpha", "beta"]
    new = Library(data_dir=tmp_path / "site")
    assert new.state["sources"] == [] and sorted(new.found()) == ["alpha", "beta"]
    assert new.state["persons"] == export.scoped_state(lib, {"alpha", "beta"})["persons"]       # the state is the zip's, not merged with anything
    assert new.state["settings"] == lib.state["settings"] and "pinned" not in new.state["books"]["alpha"]
    assert set(new.ann["books"]) == {"alpha"} and new.ann["books"]["alpha"]["narrator"] == lib.ann["books"]["alpha"]["narrator"]
    assert new.book("alpha").n_tokens == lib.book("alpha").n_tokens
    assert not list(tmp_path.glob("*.importing"))


def test_topic_models_and_references_come_along(lib, tmp_path):
    (lib.data_dir / "topics").mkdir()
    (lib.data_dir / "references").mkdir()
    (lib.data_dir / "topics" / "mine.json").write_text(json.dumps({"books": ["alpha"]}))
    (lib.data_dir / "references" / "words.json").write_text(json.dumps({"name": "Words"}))
    importzip.unpack(make_zip(lib, ["alpha"], tmp_path / "out.zip"), tmp_path / "site")
    assert (tmp_path / "site" / "topics" / "mine.json").exists() and (tmp_path / "site" / "references" / "words.json").exists()


def test_an_empty_folder_may_be_used_but_not_one_with_files(lib, tmp_path):
    zip_path = make_zip(lib, ["alpha"], tmp_path / "out.zip")
    (tmp_path / "empty").mkdir()
    importzip.unpack(zip_path, tmp_path / "empty")
    assert (tmp_path / "empty" / "library.json").exists()
    with pytest.raises(ValueError):
        importzip.unpack(zip_path, tmp_path / "empty")                         # it has files now: never overwritten


def test_a_folder_holding_only_finders_files_counts_as_empty(lib, tmp_path):
    """macOS's Finder writes .DS_Store into a folder it shows, even one a build has just emptied: that folder is still used."""
    zip_path = make_zip(lib, ["alpha"], tmp_path / "out.zip")
    (tmp_path / "shown").mkdir()
    (tmp_path / "shown" / ".DS_Store").write_bytes(b"\0\0\0\1Bud1")
    importzip.unpack(zip_path, tmp_path / "shown")
    assert (tmp_path / "shown" / "library.json").exists() and not (tmp_path / "shown" / ".DS_Store").exists()


@pytest.mark.parametrize("what, make", [
    ("not a zip", lambda src, dst: (dst.write_bytes(b"hello"), dst)[1]),
    ("no manifest", lambda src, dst: rewrite(src, dst, lambda n, d: None if n == "manifest.json" else d)),
    ("no state", lambda src, dst: rewrite(src, dst, lambda n, d: None if n == "state/library.json" else d)),
    ("other format", lambda src, dst: rewrite(src, dst, lambda n, d: json.dumps({**json.loads(d), "format": 99}).encode() if n == "manifest.json" else d)),
    ("a book without its tokens", lambda src, dst: rewrite(src, dst, lambda n, d: None if n.endswith("alpha.tokens") else d)),
    ("damaged state", lambda src, dst: rewrite(src, dst, lambda n, d: b"{nope" if n == "state/library.json" else d)),
    ("no books", lambda src, dst: rewrite(src, dst, lambda n, d: json.dumps({"format": export.FORMAT, "books": {}}).encode() if n == "manifest.json" else d)),
])
def test_a_zip_that_is_not_a_usable_export_is_refused_and_leaves_nothing(what, make, lib, tmp_path):
    bad = make(make_zip(lib, ["alpha"], tmp_path / "good.zip"), tmp_path / "bad.zip")
    with pytest.raises(ValueError):
        importzip.unpack(bad, tmp_path / "site")
    assert not (tmp_path / "site").exists() and not list(tmp_path.glob("*.importing"))


def test_only_the_known_files_of_a_zip_are_unpacked(lib, tmp_path):
    """Only the files of export.py's layout are taken out of the zip, and none whose name climbs out of the folder (`..`) or uses a
    backslash (a separator on Windows, where it would do the same)."""
    good = make_zip(lib, ["alpha"], tmp_path / "good.zip")
    sneaky = tmp_path / "sneaky.zip"
    with zipfile.ZipFile(good) as a, zipfile.ZipFile(sneaky, "w") as b:
        for n in a.namelist():
            b.writestr(n, a.read(n))
        for n in ("../evil.txt", "books/../evil2.txt", "/abs.txt", "notes.txt", "books/alpha/sub/deep.txt",
                  "books/alpha/../../escaped.txt", "books/alpha/..\\..\\escaped2.txt", "books/../escaped3.txt"):
            b.writestr(n, "x")
    folder = tmp_path / "out" / "site"
    importzip.unpack(sneaky, folder)
    assert (folder / "books" / "alpha" / "alpha.tokens").exists()
    assert sorted(p.name for p in folder.iterdir()) == ["annotations.json", "books", "library.json"]
    assert not list(tmp_path.rglob("evil*")) and not list(tmp_path.rglob("*escaped*"))
