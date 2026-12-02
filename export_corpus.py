"""aLex web: make the website's corpus, corpus/holmes.zip, from the desktop analyser's library.

    python export_corpus.py                                   # the "Sherlock Holmes" collection of ../analyser/alex-data
    python export_corpus.py --data FOLDER --collection NAME --out corpus/other.zip

The zip is the analyser's own export (alex/core/export.py, the same as Library -> Export selected books): the books of the collection that
have files, with your links, tags, names, plural groups, corrections, collections and settings cut down to them. build.py turns it into the
site's data folder. Run it again whenever your work on the books changes, then build.

The analyser's data folder is only read: its library.json and annotations.json are copied into a temporary folder and the export is made from
there, so nothing (not even the parse cache) is written into it. Topic models and reference files are left out (none are copied; docs/PLAN.md
D11), and the export never holds word lexicons.
"""
from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def export_collection(data: Path, collection: str, out: Path) -> dict:
    """Write the export zip of `collection` (its books that have files) from the analyser data folder `data` to `out` -> the manifest,
    with `left_out`: the collection's books that have no files."""
    from alex.core import export
    from alex.core.library import Library
    with tempfile.TemporaryDirectory(prefix="alex-web-export-") as tmp:
        copy = Path(tmp) / "data"
        copy.mkdir()
        for name in ("library.json", "annotations.json"):
            if (data / name).exists():
                shutil.copy2(data / name, copy / name)
        if not (copy / "library.json").exists():
            sys.exit(f"{data} has no library.json: is it the analyser's data folder?")
        lib = Library(data_dir=copy)
        found = set(lib.found())
        wanted = next((c["books"] for c in lib.state["collections"].values() if c["name"] == collection), None)
        if wanted is None:
            sys.exit(f"No collection called {collection!r}; there are: {', '.join(c['name'] for c in lib.state['collections'].values())}")
        books = sorted(b for b in wanted if b in found)
        out.parent.mkdir(parents=True, exist_ok=True)
        manifest = export.write_zip(lib, books, out)
    return {**manifest, "left_out": sorted(set(wanted) - found)}


def main():
    """Make the zip from the command line and say what went in."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", default=str(ROOT.parent / "analyser" / "alex-data"), help="the analyser's data folder (default: ../analyser/alex-data)")
    parser.add_argument("--collection", default="Sherlock Holmes", help="the collection to export (default: Sherlock Holmes)")
    parser.add_argument("--out", default=str(ROOT / "corpus" / "holmes.zip"), help="the zip to write (default: corpus/holmes.zip)")
    args = parser.parse_args()
    out = Path(args.out).resolve()
    manifest = export_collection(Path(args.data).expanduser().resolve(), args.collection, out)
    print(f"Wrote {out}: {len(manifest['books'])} books, {out.stat().st_size / 1e6:.1f} MB")
    if manifest["left_out"]:
        print("Left out (in the collection, but no files found):", ", ".join(manifest["left_out"]))


if __name__ == "__main__":
    main()
