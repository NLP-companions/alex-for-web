"""aLex web: the analyser in Pyodide (Python in WebAssembly, as in the browser) answers every route as the desktop analyser does.

A site is built with the synthetic books and Pyodide in it (`build.py --local-pyodide`), started under Node.js exactly as the website starts
it (`web/boot.mjs`, by `tests/web/pyodide.mjs`), and given a valid request for every route (the bodies of `test_api_fuzz.py`). The desktop
analyser gets the same requests over a copy of the same books. The answers must be the same. Then the built site is opened as a visitor
gets it, served as plain files, in a simulated browser (jsdom, with its worker in a Node.js thread), and every page is visited (D23).

Needs Node.js and Pyodide's files in `.cache/` (made by running `python build.py --local-pyodide` once, which downloads them); skipped otherwise,
since a test run shouldn't download 40 MB. About a minute.
"""
from __future__ import annotations

import base64
import gzip
import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import fixture
from test_api_fuzz import BODIES, concrete
from test_browser import _comparable

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
REL = 1e-9                        # numbers this close are the same figure (Python 3.14 in WebAssembly, newer numpy/scipy: the last digits differ)
NUMBER = re.compile(rb"-?\d+\.\d+(?:[eE][-+]?\d+)?")      # a decimal number in text (a GEXF file)
CREATOR = re.compile(rb"<creator>NetworkX [^<]*</creator>")   # a GEXF file names the networkx version that wrote it, which differs

# Routes that answer differently in Pyodide on purpose, and why. Each must still answer with a message (a 4xx or 5xx with `detail`).
KNOWN = {}


def _gap(a, b) -> float:
    """How far apart two numbers are, relative to the larger (0 when equal)."""
    return 0.0 if a == b else abs(a - b) / max(abs(a), abs(b))


def _same(x, y, gaps) -> bool:
    """Whether two answers (parsed JSON, lists, numbers, text, bytes) are the same, numbers within `REL`; each numeric gap is added to `gaps`."""
    if isinstance(x, float) or isinstance(y, float):
        if isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool) and not isinstance(y, bool):
            if math.isnan(x) or math.isnan(y):
                return math.isnan(x) and math.isnan(y)
            gaps.append(_gap(x, y))
            return gaps[-1] <= REL
        return False
    if isinstance(x, dict) and isinstance(y, dict):
        return x.keys() == y.keys() and all(_same(x[k], y[k], gaps) for k in x)
    if isinstance(x, list) and isinstance(y, list):
        return len(x) == len(y) and all(_same(a, b, gaps) for a, b in zip(x, y))
    if isinstance(x, bytes) and isinstance(y, bytes):            # text with numbers in it: the text alike, the numbers within REL
        x, y = (CREATOR.sub(b"<creator>NetworkX</creator>", t) for t in (x, y))
        if NUMBER.sub(b"#", x) != NUMBER.sub(b"#", y):
            return False
        return all(_same(float(a), float(b), gaps) for a, b in zip(NUMBER.findall(x), NUMBER.findall(y)))
    return x == y


def _pyodide_cached() -> bool:
    """Whether a build with Pyodide in the site can be made without downloading anything."""
    import build
    return (build.CACHE / "pyodide" / build.PYODIDE_VERSION / "pyodide.asm.wasm").exists()


pytestmark = [pytest.mark.skipif(NODE is None, reason="needs Node.js"),
              pytest.mark.skipif(not _pyodide_cached(), reason="run `python build.py --local-pyodide` once to fetch Pyodide")]


def _unpacked(data: Path, dest: Path):
    """The site's data files for the desktop analyser: unpacked (the build gzips them), with the same times; without the parse cache
    (Pyodide's, made for its own folder)."""
    for packed in sorted(data.rglob("*.gz")):
        rel = packed.relative_to(data)
        if rel.parts[0] != "cache":
            target = dest / rel.with_suffix("")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(gzip.decompress(packed.read_bytes()))
            shutil.copystat(packed, target)


@pytest.fixture(scope="module")
def answered(tmp_path_factory):
    """The site built, the books copied for the desktop analyser, and Pyodide's answers -> (requests, answers, desktop folder, site)."""
    import build
    tmp = tmp_path_factory.mktemp("web")
    site = tmp / "site"
    built = build.build(site, local_pyodide=True, corpus="fixture")
    _unpacked(site / "data" / "alex-data", tmp / "desk" / "alex-data")
    requests = [(method, concrete(path), body if method == "POST" else None)
                for (method, path), body in sorted(BODIES.items())]
    (tmp / "requests.json").write_text(json.dumps(requests), encoding="utf-8")
    run = subprocess.run([NODE, str(ROOT / "tests" / "web" / "pyodide.mjs"), str(site), str(tmp / "requests.json"), str(tmp / "answers.json")],
                         capture_output=True, text=True, timeout=900)
    assert run.returncode == 0, run.stderr[-3000:]
    return requests, json.loads((tmp / "answers.json").read_text(encoding="utf-8")), tmp / "desk", site, built


def test_the_site_reads_every_book_from_its_parse_cache(answered):
    """The build made the parse cache in Pyodide and checked it; the books' own files are fetched only when needed (`lazy`), and the site
    starts in Pyodide with all three books, none parsed from its (empty) stand-in files. Every data file is shipped gzipped."""
    _, out, _, site, built = answered
    assert built["cache"]["books"] == 3
    assert len(list((site / "data" / "alex-data" / "cache").glob("*.pkl.gz"))) == 3
    assert all(f.get("gzip") and (site / "data" / (f["path"] + ".gz")).is_file() for f in built["data"])     # every data file gzipped
    books = [f for f in built["data"] if f["path"].startswith("alex-data/books/")]
    assert books and all(f.get("lazy") and f["book"] in ("alpha", "beta", "gamma") for f in books)
    assert not any(f.get("lazy") for f in built["data"] if f not in books)
    assert out["books"] == 3 and out["parsed"] == [] and len(out["answers"]) == len(answered[0])


def test_every_route_answers_in_pyodide_as_on_the_desktop(answered):
    """Each route's answer in Pyodide equals the desktop analyser's (folders written `FOLDER`, books' signatures left out), numbers to
    within `REL`; the routes in `KNOWN` answer with a message instead."""
    from alex import app as app_module
    from alex.core.library import Library
    requests, out, desk_folder, _, _ = answered
    desk = TestClient(app_module.build_app(Library(data_dir=desk_folder / "alex-data")), base_url=fixture.LOCAL, raise_server_exceptions=False)
    differ, gaps = [], []
    for (method, url, body), web in zip(requests, out["answers"]):
        r = desk.post(url, json=body) if method == "POST" else desk.get(url)
        headers = {k.lower(): v for k, v in web["headers"]}
        content = base64.b64decode(web["body"])
        if (method, url) in KNOWN:
            if not (web["status"] >= 400 and isinstance(json.loads(content).get("detail"), str)):
                differ.append(f"{method} {url} (known: {KNOWN[(method, url)]}) answered {web['status']} without a message")
        elif web["status"] >= 500:
            differ.append(f"{method} {url}: {web['status']} {content[:200]!r}")
        elif web["status"] != r.status_code or not _same(_comparable(headers, content, Path("/data")), _comparable(r.headers, r.content, desk_folder), gaps):
            differ.append(f"{method} {url}: pyodide {web['status']} {content[:100]!r}, desktop {r.status_code} {r.content[:100]!r}")
    print(f"{len(gaps)} numbers compared; the largest relative gap {max(gaps, default=0):.1e}")
    assert not differ, f"{len(differ)} of {len(requests)} routes answer differently in Pyodide:\n" + "\n".join(differ[:15])


def test_the_built_site_opens_every_page_in_a_simulated_browser(answered):
    """The built site as a visitor gets it (D23): served as plain files, its page in jsdom with web/bridge.js and web/worker.js (in a Node.js
    worker thread, tests/js/site-worker.mjs) starting Pyodide, then every page visited by tests/js/smoke.mjs as on the desktop: no errors,
    each page's text as expected, the start screen gone and the visit notice there, the dictionary fetched for the sound pages."""
    import http.server
    import threading
    js = ROOT / "tests" / "js"
    if not (js / "node_modules" / "jsdom").exists():
        pytest.skip("the browser tests need jsdom: run `npm install` in tests/js")
    site = answered[3]

    class Quiet(http.server.SimpleHTTPRequestHandler):
        """Serves the site's folder without logging each request."""
        def log_message(self, *args):
            """Say nothing."""

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        run = subprocess.run([NODE, "smoke.mjs", f"http://127.0.0.1:{server.server_port}"], cwd=js, capture_output=True, text=True,
                             timeout=600, env={**os.environ, "ALEX_WEB_SITE": str(site)})
    finally:
        server.shutdown()
    lines = [line for line in run.stdout.splitlines() if line.strip()]
    assert lines, run.stderr[-2000:]
    result = json.loads(lines[-1])
    assert result["problems"] == [] and result["errorsAtEnd"] == [] and len(result["visited"]) >= 28


def test_every_address_the_page_loads_carries_the_builds_version(answered):
    """D25: the build's version is in the manifest and the page, every style sheet and script of the page is asked for with `?v=<version>`
    (so a browser never uses a cached file of an older build), and the tab has the site's title (D29)."""
    import build
    site, built = answered[3], answered[4]
    version = built["version"]
    assert re.fullmatch(r"[0-9a-f]{12}", version) and json.loads((site / "web" / "manifest.json").read_text())["version"] == version
    html = (site / "index.html").read_text(encoding="utf-8")
    assets = re.findall(r'(?:src|href)="((?:static|web)/[^"]+)"', html)
    assert len(assets) > 20 and all(a.endswith("?v=" + version) for a in assets)
    assert f'"version": "{version}"' in html and f"<title>{build.TITLE}</title>" in html
    assert version == build.site_version(site)                     # made from the files as they are


def test_a_page_older_than_the_site_is_told_so_before_anything_loads(tmp_path):
    """D25: web/boot.mjs, given the page's version, refuses a site whose manifest has another one, at once (before Pyodide loads), with
    the site's version in `newer`; the same version, or none, goes on to load Pyodide."""
    script = tmp_path / "stale.mjs"
    script.write_text(f"""
import {{ boot }} from {json.dumps((ROOT / "web" / "boot.mjs").as_uri())};
const manifest = new TextEncoder().encode(JSON.stringify({{ version: "new123" }}));
const started = [];
const tryBoot = version => boot({{ loadPyodide: async () => {{ started.push(version); throw new Error("stop here"); }}, indexURL: "",
                                   load: async () => manifest, version }}).catch(e => ({{ message: e.message, newer: e.newer || null }}));
console.log(JSON.stringify({{ old: await tryBoot("old456"), same: await tryBoot("new123"), none: await tryBoot(null), started }}));
""", encoding="utf-8")
    run = subprocess.run([NODE, str(script)], capture_output=True, text=True, timeout=60)
    out = json.loads(run.stdout.strip().splitlines()[-1])
    assert out["old"]["newer"] == "new123" and "updated" in out["old"]["message"]
    assert out["same"] == out["none"] == {"message": "stop here", "newer": None} and out["started"] == ["new123", None]
