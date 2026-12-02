"""aLex web: build the website into site/, a folder that GitHub Pages (or any static file server) can serve as it is.

    python build.py                    # the Holmes corpus (corpus/holmes.zip); Pyodide from its CDN, as the published site loads it
    python build.py --local-pyodide    # Pyodide's files in the site too: for a browser without internet access, and the tests under Node.js
    python build.py --corpus fixture   # the synthetic test books (tests/fixture.py) instead; --corpus FILE.zip for another export zip
    python build.py --out DIR          # another folder than site/
    python build.py --fetch-only       # only download Pyodide and the wheels into .cache/ (what the Pyodide tests need), build nothing
    python build.py --repository O/N   # the help's MEASURES.md pointers link to docs/MEASURES.md in github.com/O/N (default: REPOSITORY)

What the site holds (docs/PLAN.md, section 3):

    index.html              the analyser's page (alex/static/index.html) with relative addresses, window.ALEX_WEB and web/bridge.js
    static/                 the page's style sheet and scripts, as they are
    web/                    bridge.js, worker.js, boot.mjs (the site's own code); alex.zip (the analyser's package);
                            wheels/ (packages Pyodide doesn't have); manifest.json (what boot.mjs loads);
                            cmudict/ (the CMU Pronouncing Dictionary, gzipped, with its LICENSE and README: fetched the first time a
                            sound figure is asked for, so it isn't in alex.zip; docs/PLAN.md, step 6)
    data/alex-data/         the analyser's data folder (/data/alex-data in the browser): the export zip unpacked as the analyser imports
                            one (books/, library.json, annotations.json), and cache/, the parse cache
    pyodide/                only with --local-pyodide: Pyodide and the packages the analyser needs
    .nojekyll               tells GitHub Pages to serve every file as it is

The parse cache is made by Pyodide under Node.js (tools/parse_cache.mjs), so Node.js is needed. Every data file is then gzipped (a
quarter of the size; static hosts don't compress unknown file types), and the browser unpacks it. The books' own files are marked `lazy` in
the manifest: the browser reads every book from the cache and fetches a book's files only for an export zip (web/boot.mjs). The build then
starts the site as a visitor's browser does and fails if any book isn't in the cache, so a site with empty books is never built.

Downloads (Pyodide's package list and files, the wheels from PyPI) are kept in .cache/, so later builds need no internet access; Pyodide's
files are checked against the checksums in its package list.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / ".cache"
PYODIDE_VERSION = "314.0.8"
CDN = f"https://cdn.jsdelivr.net/pyodide/v{PYODIDE_VERSION}/full/"
CORE = ["pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"]     # Pyodide itself
PACKAGES = ["numpy", "fastapi"]   # loaded by Pyodide at the start, with the dependencies its package list gives them
LATER = ["scipy", "scikit-learn"]  # loaded by Pyodide after the start, in the background (only topic modelling needs them; docs/PLAN.md D16)
BARE = ["networkx"]               # Pyodide's own wheel, but without its listed dependencies (matplotlib, pillow…, which aLex never uses)
PYPI = {"vaderSentiment": "3.3.2"}                          # not in Pyodide: wheels from PyPI (pure Python), installed as they are
DICTIONARY = ROOT / "alex" / "data" / "cmudict"              # CMU's dictionary and its licence (alex/core/sound.py): served beside the site
CORPUS = ROOT / "corpus" / "holmes.zip"                     # the export zip the site is built from (made by export_corpus.py)
REPOSITORY = "NLP-companions/alex-for-web"   # the site's GitHub repository (D24): the help's MEASURES.md pointers link there (D21)
TITLE = "aLex · The Sherlock Holmes stories"   # the browser tab's title (D29)
MEASURES = ROOT / "docs" / "MEASURES.md"


def download(url: str, dest: Path, sha256: str | None = None) -> Path:
    """`dest`, downloaded from `url` unless it is there already; with `sha256`, a file that doesn't match it is refused."""
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        print("  downloading", url)
        request = urllib.request.Request(url, headers={"User-Agent": "alex-web-build"})
        with urllib.request.urlopen(request, timeout=120) as r:
            data = r.read()
        tmp = dest.with_suffix(dest.suffix + ".part")
        tmp.write_bytes(data)
        tmp.replace(dest)
    if sha256 and hashlib.sha256(dest.read_bytes()).hexdigest() != sha256:
        dest.unlink()
        sys.exit(f"{dest.name} doesn't match its checksum in Pyodide's package list; removed, build again to download it anew.")
    return dest


def pyodide_lock() -> dict:
    """Pyodide's package list (pyodide-lock.json) for PYODIDE_VERSION -> {normalised name: entry}."""
    path = download(CDN + "pyodide-lock.json", CACHE / "pyodide" / PYODIDE_VERSION / "pyodide-lock.json")
    packages = json.loads(path.read_text(encoding="utf-8"))["packages"]
    return {norm(k): v for k, v in packages.items()}


def norm(name: str) -> str:
    """A package name as Pyodide's list compares them: lower case, `_` and `-` alike."""
    return name.lower().replace("_", "-")


def with_dependencies(lock: dict, names) -> list[str]:
    """`names` and everything they depend on, according to Pyodide's package list (normalised names, sorted)."""
    seen, todo = set(), [norm(n) for n in names]
    while todo:
        name = todo.pop()
        if name not in seen:
            seen.add(name)
            todo.extend(norm(d) for d in lock[name]["depends"])
    return sorted(seen)


def pypi_wheel(name: str, version: str) -> Path:
    """The wheel of a pure-Python package from PyPI, kept in .cache/wheels (downloaded with pip the first time)."""
    folder = CACHE / "wheels"
    found = sorted(folder.glob(f"{name}-{version}-*.whl"))
    if not found:
        print(f"  downloading {name} {version} from PyPI")
        subprocess.run([sys.executable, "-m", "pip", "download", "--quiet", "--no-deps", "--only-binary=:all:", f"{name}=={version}",
                        "-d", str(folder)], check=True)
        found = sorted(folder.glob(f"{name}-{version}-*.whl"))
    return found[0]


def github_anchor(heading: str) -> str:
    """The anchor GitHub gives a Markdown heading: lower case, everything but letters, digits, _, - and spaces left out, spaces as -."""
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def measures_anchors() -> dict:
    """{section number: its anchor on GitHub} for every numbered heading of docs/MEASURES.md ("12", "5.1", "1.5a"…)."""
    anchors = {}
    for line in MEASURES.read_text(encoding="utf-8").splitlines():
        m = re.match(r"#{2,4} (\d+(?:\.\d+)?[a-z]?)\.? ", line)
        if m:
            anchors[m.group(1)] = github_anchor(line.lstrip("#"))
    return anchors


def site_version(out: Path) -> str:
    """The build's version: a short hash of every file of the site the page loads (and of the Pyodide version), so it changes whenever
    any of them does. The page (index.html) and the manifest, which carry it, are left out."""
    digest = hashlib.sha256(PYODIDE_VERSION.encode())
    for p in sorted(out.rglob("*")):
        rel = p.relative_to(out).as_posix()
        if p.is_file() and rel not in ("index.html", "web/manifest.json") and not rel.startswith("pyodide/") and p.name != ".DS_Store":
            digest.update(rel.encode() + b"\0" + hashlib.sha256(p.read_bytes()).digest())
    return digest.hexdigest()[:12]


def write_page(out: Path, pyodide: str, repository: str | None = REPOSITORY, version: str | None = None):
    """index.html: the analyser's page with addresses relative to the site (on GitHub Pages it lives under /<repository>/), the website's
    style sheet (web/web.css), and the bridge loaded before the page's own scripts; the tab titled `TITLE`. `window.ALEX_WEB` tells the
    page where Pyodide is, the build's `version` (every style sheet and script is asked for with `?v=<version>`, and web/bridge.js does
    the same for the worker's files, so no cached file of an older build is used: D25) and where docs/MEASURES.md is (`measures`: its
    address in `repository`, or None, and the anchor of each section, for the help's links)."""
    html = (ROOT / "alex" / "static" / "index.html").read_text(encoding="utf-8")
    url = f"https://github.com/{repository}/blob/main/docs/MEASURES.md" if repository else None
    web = {"pyodide": pyodide, "version": version, "measures": {"url": url, "anchors": measures_anchors()}}
    changes = [('"/static/', '"static/'),
               (re.search(r"<title>[^<]*</title>", html).group(0) if "<title>" in html else "<title>", f"<title>{TITLE}</title>"),
               ('<link rel="stylesheet" href="static/app.css">', '<link rel="stylesheet" href="static/app.css">\n<link rel="stylesheet" href="web/web.css">'),
               ('<script src="static/js/core.js"></script>',
                f'<script>window.ALEX_WEB = {json.dumps(web)}; /* written by build.py: where Pyodide is (web/bridge.js), where MEASURES.md is (help.js) */</script>\n'
                '<script src="web/bridge.js"></script>\n<script src="static/js/core.js"></script>')]
    for old, new in changes:
        if old not in html:
            sys.exit(f"alex/static/index.html no longer contains {old!r}: update write_page in build.py")
        html = html.replace(old, new)
    if version:
        html = re.sub(r'((?:src|href)="(?:static|web)/[^"?]+)"', rf'\1?v={version}"', html)
    (out / "index.html").write_text(html, encoding="utf-8")


def write_package(out: Path):
    """web/alex.zip: the analyser's Python package (with its static files, which `alex.app` expects beside it), without the dictionary,
    which the browser fetches only when it is needed (`write_dictionary`)."""
    with zipfile.ZipFile(out / "web" / "alex.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted((ROOT / "alex").rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc" and not path.is_relative_to(DICTIONARY):
                z.write(path, path.relative_to(ROOT))


def write_dictionary(out: Path) -> dict:
    """web/cmudict/: CMU's dictionary gzipped (cmudict.dict.gz, the same bytes on every build), with its LICENSE and README beside it, as
    its licence asks -> the manifest's entry for it (web/boot.mjs fetches it the first time a sound figure is asked for)."""
    folder = out / "web" / "cmudict"
    folder.mkdir(parents=True)
    with open(DICTIONARY / "cmudict.dict", "rb") as src, open(folder / "cmudict.dict.gz", "wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as dst:
            shutil.copyfileobj(src, dst)
    for name in ("LICENSE", "README.md"):
        shutil.copy2(DICTIONARY / name, folder / name)
    return {"path": "web/cmudict/cmudict.dict", "gzip": True}


def write_corpus(out: Path, corpus):
    """The analyser's data folder, data/alex-data/: the export zip `corpus` unpacked as the analyser imports one (`importzip.unpack`:
    books/, library.json with your work, annotations.json), or with `corpus="fixture"` the synthetic test books (tests/fixture.py)."""
    data = out / "data" / "alex-data"
    if corpus == "fixture":
        sys.path.insert(0, str(ROOT / "tests"))
        import fixture
        fixture.build(data / "books")
        return
    from alex.core import importzip
    zip_path = Path(corpus)
    if not zip_path.is_file():
        sys.exit(f"{zip_path} not found: make it with `python export_corpus.py`, or build with --corpus fixture")
    try:
        importzip.unpack(zip_path, data)
    except ValueError as e:
        sys.exit(f"{zip_path}: {e}")


def is_data(p: Path) -> bool:
    """Whether `p` is a file of the data folder that the site ships: not a file macOS's Finder wrote while the folder was shown
    (`importzip.SYSTEM_FILES`, also once gzipped)."""
    from alex.core.importzip import SYSTEM_FILES
    return p.is_file() and p.name.removesuffix(".gz") not in SYSTEM_FILES


def data_files(out: Path, lazy: bool) -> list[dict]:
    """Every file of the data folder for the manifest: {path (relative to data/, as the analyser sees it), mtime (ms)}; a file the build
    compressed (`compress`) also {gzip: true}; a book's own file (under books/) also {lazy, book}, when `lazy` (the browser then fetches it
    only when needed, web/boot.mjs)."""
    data, books = out / "data", out / "data" / "alex-data" / "books"
    files = []
    for p in sorted(data.rglob("*")):
        if is_data(p):
            packed = p.suffix == ".gz"
            entry = {"path": p.relative_to(data).as_posix().removesuffix(".gz"), "mtime": p.stat().st_mtime * 1000}
            if packed:
                entry["gzip"] = True
            if lazy and p.is_relative_to(books):
                entry.update(lazy=True, book=book_of(p))
            files.append(entry)
    return files


def compress(out: Path):
    """Gzip every file of the data folder in place (`x` becomes `x.gz`, with the time `x` had, which the parse cache's key includes).
    The parse cache and the books are a quarter of their size compressed, and a static host such as GitHub Pages doesn't compress files of
    types it doesn't know; the browser unpacks them (web/boot.mjs). Written with no time in the gzip header, so a build is reproducible."""
    for p in sorted((out / "data").rglob("*")):
        if is_data(p) and p.suffix != ".gz":
            packed = p.with_name(p.name + ".gz")
            with packed.open("wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=9, mtime=0) as z:
                z.write(p.read_bytes())
            shutil.copystat(p, packed)
            p.unlink()


def book_of(path: Path) -> str | None:
    """The id of the book a file under books/ belongs to: the name of the `.tokens` file in its folder (as `Library` finds books)."""
    tokens = sorted(path.parent.glob("*.tokens")) + sorted(path.parent.glob("*.tokens.gz"))
    return tokens[0].name.split(".tokens")[0] if tokens else None


def run_node(mode: str, out: Path, pyodide: Path) -> dict:
    """Run tools/parse_cache.mjs (`make` or `check`) on the site -> what it reports; stops the build if it fails."""
    node = shutil.which("node")
    if node is None:
        sys.exit("Node.js is needed to make the parse cache (tools/parse_cache.mjs); install it, or build with --no-cache")
    run = subprocess.run([node, str(ROOT / "tools" / "parse_cache.mjs"), mode, str(out), str(pyodide)], capture_output=True, text=True)
    if run.returncode != 0:
        sys.exit(f"The parse cache could not be {'made' if mode == 'make' else 'checked'}: {run.stderr.strip()[-1500:]}")
    return json.loads(run.stdout.strip().splitlines()[-1])


def prepare(out: Path):
    """Empty `out` for a new build; refuse a folder that isn't empty and isn't an earlier build, finished (its manifest) or stopped halfway
    (its .nojekyll, written first), so a wrong --out never loses anything."""
    if out.exists() and any(out.iterdir()) and not ((out / "web" / "manifest.json").exists() or (out / ".nojekyll").exists()):
        sys.exit(f"{out} is not empty and is not a site built before: choose another --out")
    shutil.rmtree(out, ignore_errors=True)
    (out / "web" / "wheels").mkdir(parents=True)


def write_manifest(out: Path, wheels: list, lazy: bool, dictionary: dict, version: str | None = None) -> dict:
    """web/manifest.json: what web/boot.mjs loads (`dictionary`: where CMU's dictionary is, fetched when first needed; `version`: the
    build's, which boot.mjs compares with the page's) -> the manifest."""
    manifest = {"pyodide": PYODIDE_VERSION, "version": version, "packages": PACKAGES, "later": LATER, "wheels": wheels, "dictionary": dictionary,
                "data": data_files(out, lazy)}
    (out / "web" / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    return manifest


def fetch(lock: dict | None = None) -> tuple[list, Path, list]:
    """Download into .cache/ (unless there already) everything a build takes from the internet: Pyodide's files for the packages the site
    loads, and the wheels from PyPI -> (the manifest's wheels, the folder of Pyodide's files, their names). `python build.py --fetch-only`
    does only this, so the tests can run the analyser in Pyodide (CI does it before the tests)."""
    lock = lock or pyodide_lock()
    wheels = [{"name": lock[norm(n)]["file_name"], "from": "pyodide"} for n in BARE]
    for name, version in PYPI.items():
        wheels.append({"name": pypi_wheel(name, version).name, "from": "site"})
    local = CACHE / "pyodide" / PYODIDE_VERSION                  # Pyodide's files: for the parse cache, and the site with --local-pyodide
    files = CORE + [lock[n]["file_name"] for n in with_dependencies(lock, PACKAGES + LATER)] + [w["name"] for w in wheels if w["from"] == "pyodide"]
    shas = {e["file_name"]: e["sha256"] for e in lock.values()}
    for name in files:
        download(CDN + name, local / name, shas.get(name))
    return wheels, local, files


def build(out: Path, local_pyodide: bool = False, corpus=CORPUS, cache: bool = True, repository: str | None = REPOSITORY) -> dict:
    """Build the site into `out` -> its manifest, with `cache`: what making and checking the parse cache reported (or None).
    `corpus`: an export zip, or "fixture"; `cache=False` leaves the parse cache out (the browser then parses every book from its files);
    `repository`: the GitHub repository ("owner/name") the help's MEASURES.md pointers link to (None: they stay text)."""
    prepare(out)
    (out / ".nojekyll").write_text("", encoding="utf-8")         # first: it marks the folder as a build (`prepare`), even one stopped halfway
    lock = pyodide_lock()
    (out / "static").mkdir()                                     # made here, not by the first copy: the listing's order differs by system
    for path in sorted((ROOT / "alex" / "static").iterdir()):
        if path.name != "index.html":
            (shutil.copytree if path.is_dir() else shutil.copy2)(path, out / "static" / path.name)
    for path in sorted((ROOT / "web").iterdir()):
        if path.suffix in (".js", ".mjs", ".css"):
            shutil.copy2(path, out / "web" / path.name)
    write_package(out)
    dictionary = write_dictionary(out)
    wheels, local, files = fetch(lock)
    for w in wheels:
        if w["from"] == "site":
            shutil.copy2(CACHE / "wheels" / w["name"], out / "web" / "wheels" / w["name"])
    if local_pyodide:
        (out / "pyodide").mkdir()
        for name in files:
            shutil.copy2(local / name, out / "pyodide" / name)
    write_corpus(out, corpus)
    write_manifest(out, wheels, lazy=False, dictionary=dictionary)
    report = None
    if cache:
        made = run_node("make", out, local)
        compress(out)
        version = site_version(out)
        manifest = write_manifest(out, wheels, lazy=True, dictionary=dictionary, version=version)
        write_page(out, "pyodide/" if local_pyodide else CDN, repository, version)
        checked = run_node("check", out, local)
        report = {"books": made["books"], "make_seconds": made["seconds"], "check_seconds": checked["seconds"]}
    else:
        compress(out)
        version = site_version(out)
        manifest = write_manifest(out, wheels, lazy=False, dictionary=dictionary, version=version)
        write_page(out, "pyodide/" if local_pyodide else CDN, repository, version)
    return {**manifest, "cache": report}


def main():
    """Build the site from the command line and say what went in."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default=str(ROOT / "site"), help="the folder to build into (default: site/)")
    parser.add_argument("--corpus", default=str(CORPUS), help="the export zip to build from, or `fixture` for the test books (default: corpus/holmes.zip)")
    parser.add_argument("--local-pyodide", action="store_true", help="copy Pyodide into the site instead of loading it from its CDN")
    parser.add_argument("--repository", default=REPOSITORY, help="the GitHub repository, owner/name, that the help links to for MEASURES.md")
    parser.add_argument("--no-cache", action="store_true", help="leave the parse cache out (no Node.js needed; the browser parses every book)")
    parser.add_argument("--fetch-only", action="store_true", help="only download Pyodide and the wheels into .cache/ (for the tests), build nothing")
    args = parser.parse_args()
    if args.fetch_only:
        _, local, files = fetch()
        print(f"Pyodide {PYODIDE_VERSION} ({len(files)} files) and the wheels are in {CACHE}")
        return
    out = Path(args.out).resolve()
    manifest = build(out, args.local_pyodide, args.corpus if args.corpus == "fixture" else Path(args.corpus).resolve(), cache=not args.no_cache, repository=args.repository)
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    lazy = sum(1 for f in manifest["data"] if f.get("lazy"))
    print(f"Built {out}: {len(manifest['data'])} data files ({lazy} fetched only for an export), {size / 1e6:.1f} MB in all; "
          f"Pyodide {'in the site' if args.local_pyodide else 'from ' + CDN}")
    if manifest["cache"]:
        c = manifest["cache"]
        print(f"Parse cache: {c['books']} books, made in {c['make_seconds']} s; the site checked as a browser starts it in {c['check_seconds']} s")


if __name__ == "__main__":
    main()
