"""aLex web: `alex/browser.py`, which answers the page's requests in the browser without a network, in ordinary Python.

Every route of the API gets a valid request (the bodies of `test_api_fuzz.py`) twice, on two libraries alike: once through `browser.handle`
(the direct ASGI call the website uses) and once through the test client (a request as the desktop page sends it). Both must answer the same.
The same requests are sent in Pyodide itself by `test_web_pyodide.py`.
"""
from __future__ import annotations

import asyncio
import io
import json
import logging
import re
import shutil
import zipfile

import anyio.to_thread
import pytest
from fastapi.testclient import TestClient

import fixture
from alex import browser
from test_api_fuzz import BODIES, concrete


def ask(method, path, body=None, raw=None, content_type="application/json", app=None):
    """One request through `browser.handle` -> (status, {header: value}, body bytes). `body` is sent as JSON, `raw` as it is."""
    data = raw if raw is not None else b"" if body is None else json.dumps(body).encode()
    status, headers, out = asyncio.run(browser.handle(method, path, data, content_type, app=app))
    return status, {k.lower(): v for k, v in headers}, out


@pytest.fixture
def site(tmp_path, corpus):
    """The website's application over the synthetic books, laid out as in the browser: the books in the data folder's `books/`."""
    shutil.copytree(corpus[0], tmp_path / "data" / "books")
    app = browser.start(tmp_path / "data", in_place=False)
    yield app
    browser.APP = browser.LIBRARY = None


def test_reads_the_books_in_the_data_folder(site):
    """The books are found in `books/` of the data folder, and `read_books` reads them all, reporting progress and which it had to parse
    (all the first time, none from the parse cache)."""
    seen = []
    assert browser.read_books(lambda done, total: seen.append((done, total))) == {"books": 3, "parsed": ["alpha", "beta", "gamma"]}
    assert seen[-1] == (3, 3)
    browser.start(browser.LIBRARY.data_dir, in_place=False)                       # started again over the same folder:
    assert browser.read_books() == {"books": 3, "parsed": []}                   # all three come from the parse cache
    status, headers, body = ask("GET", "/api/library")
    assert status == 200 and headers["content-type"] == "application/json"
    assert sorted(b["id"] for b in json.loads(body)["books"]) == ["alpha", "beta", "gamma"]


def test_a_query_an_error_and_an_unknown_address(site):
    """The query of an address reaches the route; a request that can't be done is a 400 with a message, an unknown address a 404."""
    status, _, body = ask("GET", "/api/links/search?q=holmes&type=PER")
    assert status == 200 and any("Holmes" in r["name"] for r in json.loads(body)["rows"])
    status, _, body = ask("POST", "/api/units", raw=b"{not json")
    assert status == 400 and json.loads(body)["detail"]
    status, _, body = ask("POST", "/api/profile", {"books": ["alpha"], "id": "e:nobook:1"})
    assert status == 404 and json.loads(body)["detail"]
    assert ask("GET", "/api/nothing-here")[0] == 404


def test_a_download_comes_back_as_bytes_with_its_name(site):
    """The export zip arrives whole, with the file name the page saves it under."""
    status, headers, body = ask("POST", "/api/export", {"books": ["alpha"]})
    assert status == 200 and headers["content-type"] == "application/zip"
    assert "attachment" in headers["content-disposition"]
    assert "books/alpha/alpha.tokens" in zipfile.ZipFile(io.BytesIO(body)).namelist()


def test_routes_run_in_place_without_threads(site, monkeypatch):
    """With `run_in_place`, as in Pyodide, an ordinary route runs in the calling thread and answers as before."""
    import threading
    monkeypatch.setattr(anyio.to_thread, "run_sync", anyio.to_thread.run_sync)         # put back after the test
    browser.run_in_place()
    assert anyio.to_thread.run_sync is browser._in_place
    started = threading.active_count()
    assert ask("POST", "/api/units", {"books": ["alpha", "beta", "gamma"]})[0] == 200
    assert threading.active_count() == started


def test_a_crash_is_an_answer_not_an_exception(site):
    """A route that crashes gives the page the application's 500 message, as a server does; `handle` doesn't raise (Starlette raises the
    error again after answering, for a server's log)."""
    @site.get("/api/test-crash")
    def crash():
        """A route that always fails."""
        raise RuntimeError("can't start new thread")
    status, headers, body = ask("GET", "/api/test-crash")
    assert status == 500 and headers["content-type"] == "application/json"
    assert "RuntimeError: can't start new thread" in json.loads(body)["detail"]


def test_handle_needs_start():
    """Asking before the application is built says so."""
    browser.APP = None
    with pytest.raises(RuntimeError):
        asyncio.run(browser.handle("GET", "/api/library"))


def _comparable(headers, body, folder):
    """An answer's body in a form to compare: JSON parsed, a zip as its list of files and sizes, anything else as it is. The two libraries lie in
    different folders, so the folder (which some answers name, also as `/private/var/…` for `/var/…`) is written `FOLDER`, and a book's
    `signature` (a short hash of its folder and file times) is left out."""
    kind = headers.get("content-type", "")
    if kind.startswith("application/json"):
        text = body.decode()
        for spelling in sorted({str(folder.resolve()), str(folder), str(folder).removeprefix("/private")}, key=len, reverse=True):   # longest first
            text = re.sub(r"(?<![\w.-])" + re.escape(json.dumps(spelling)[1:-1]), "FOLDER", text)   # a whole path (not alex/data/… in a text)
        return _unsigned(json.loads(text))
    if kind == "application/zip":                    # its files and their sizes (an empty stand-in for a book's file would show)
        return sorted((i.filename, i.file_size) for i in zipfile.ZipFile(io.BytesIO(body)).infolist())
    return body


def _unsigned(value):
    """`value` without the `signature` entries of its objects, at any depth."""
    if isinstance(value, dict):
        return {k: _unsigned(v) for k, v in value.items() if k != "signature"}
    if isinstance(value, list):
        return [_unsigned(v) for v in value]
    return value


def test_every_route_answers_as_on_the_desktop(tmp_path, corpus):
    """Every route, with a valid request, answers through `handle` exactly as through the test client, on two libraries alike (each in a
    folder of its own)."""
    from alex import app as app_module
    from alex.core.library import Library
    shutil.copytree(corpus[0], tmp_path / "web" / "data" / "books")
    shutil.copytree(corpus[0], tmp_path / "desk" / "data" / "books")
    web = browser.start(tmp_path / "web" / "data", in_place=False)
    desk = TestClient(app_module.build_app(Library(data_dir=tmp_path / "desk" / "data")), base_url=fixture.LOCAL, raise_server_exceptions=False)
    differ = []
    for (method, path), body in sorted(BODIES.items()):
        url = concrete(path)
        status, headers, out = ask(method, url, body if method == "POST" else None, app=web)
        r = desk.post(url, json=body) if method == "POST" else desk.get(url)
        if status >= 500:
            differ.append(f"{method} {url}: {status} {out[:150]!r}")
        elif (status, _comparable(headers, out, tmp_path / "web")) != (r.status_code, _comparable(r.headers, r.content, tmp_path / "desk")):
            differ.append(f"{method} {url}: web {status} {out[:80]!r}, desktop {r.status_code} {r.content[:80]!r}")
    browser.APP = browser.LIBRARY = None
    assert not differ, f"{len(differ)} of {len(BODIES)} routes answer differently:\n" + "\n".join(differ[:15])


def test_a_package_still_loading_is_an_answer_that_says_so(site, caplog):
    """A route that needs scipy or scikit-learn before they are loaded (the website loads them after the start) is answered 503 with the
    header naming the package, so web/boot.mjs waits for it and asks again; a missing import of anything else is an ordinary crash."""
    @site.get("/api/test-later")
    def later():
        """A route whose import of scikit-learn fails, as in the browser before it is loaded (raised from another error, too)."""
        try:
            raise ModuleNotFoundError("No module named 'sklearn.decomposition'", name="sklearn.decomposition")
        except ModuleNotFoundError as e:
            raise RuntimeError("fitting failed") from e

    @site.get("/api/test-missing")
    def missing():
        """A route whose import of something else fails."""
        raise ModuleNotFoundError("No module named 'nothing'", name="nothing")
    with caplog.at_level(logging.ERROR, logger="alex"):
        status, headers, body = ask("GET", "/api/test-later")
    assert not caplog.records                                                   # answered and sent again: no crash report in the log
    assert status == 503 and headers[browser.LATER_HEADER] == "sklearn" and "still loading" in json.loads(body)["detail"]
    status, headers, _ = ask("GET", "/api/test-missing")
    assert status == 500 and browser.LATER_HEADER not in headers


def test_the_later_packages_are_held_while_they_load():
    """While Pyodide unpacks scipy and scikit-learn (`hold_later(True)`), importing them fails as missing, which `handle` answers 503 so the
    request waits; other imports are untouched, and once released the packages import as usual."""
    import importlib
    import sys
    name = next(n for n in ("scipy.odr", "scipy.io", "sklearn.datasets", "sklearn.svm") if n not in sys.modules)
    browser.hold_later(True)
    try:
        with pytest.raises(ModuleNotFoundError) as e:
            importlib.import_module(name)
        assert browser.needs_later(e.value) == name.split(".")[0]
        assert importlib.import_module("json.decoder")
    finally:
        browser.hold_later(False)
    assert browser._HELD not in sys.meta_path and importlib.import_module(name)


def test_the_dictionary_not_fetched_yet_is_an_answer_that_says_so(tmp_path, corpus, monkeypatch):
    """On the website the pronunciation dictionary is fetched the first time it is needed: a sound route before that is answered 503 with
    the header naming "cmudict", so web/boot.mjs fetches the file and asks again, and then it answers as usual. On the desktop
    (`dictionary_later=False`) the same missing file is the ordinary "is missing" answer."""
    from alex.core import sound
    real = sound.DICTIONARY                                                               # the file in alex/data/cmudict/
    monkeypatch.setattr(sound, "DICTIONARY", tmp_path / "fetched" / "cmudict.dict")      # not there yet
    monkeypatch.setattr(sound, "FETCHED_LATER", sound.FETCHED_LATER)                      # put back after the test
    monkeypatch.setattr(sound, "_DICT", None)
    shutil.copytree(corpus[0], tmp_path / "data" / "books")
    body = BODIES[("POST", "/api/sound/figures")]
    try:
        browser.start(tmp_path / "data", in_place=False, dictionary_later=True)
        status, headers, out = ask("POST", "/api/sound/figures", body)
        assert status == 503 and headers[browser.LATER_HEADER] == "cmudict" and "still loading" in json.loads(out)["detail"]
        sound.DICTIONARY.parent.mkdir()
        shutil.copy2(real, sound.DICTIONARY)                                              # what web/boot.mjs does: fetch it, write it there
        assert ask("POST", "/api/sound/figures", body)[0] == 200
        sound.DICTIONARY.unlink()
        monkeypatch.setattr(sound, "_DICT", None)
        browser.start(tmp_path / "data", in_place=False, dictionary_later=False)          # the desktop: a missing file is just missing
        status, headers, out = ask("POST", "/api/sound/figures", body)
        assert status == 400 and json.loads(out)["detail"] == sound.MISSING and browser.LATER_HEADER not in headers
    finally:
        browser.APP = browser.LIBRARY = None


def test_the_topic_tools_need_no_scikit_learn_to_start(site):
    """The website builds the topic tools without importing scipy or scikit-learn (they come later): the topic routes are there."""
    assert ask("GET", "/api/topics/models")[0] == 200
