"""aLex web: the analyser inside the browser, answering the page's requests without a network.

The website has no server. Its page asks for `/api/…` as on the desktop; `web/bridge.js` hands each request to a Web Worker
(`web/worker.js`), which runs Python in the browser (Pyodide) and this module in it:

* `start(data_dir)` builds the same FastAPI application as `alex.app.build_app`, over a data folder in the worker's in-memory file system;
* `read_books()` reads every book once, as `alex.app` does in a thread on the desktop (Pyodide has no threads);
* `handle(method, path, body, content_type)` passes one request to the application as a direct ASGI call and returns its answer.

Pyodide can't start threads, and FastAPI runs every ordinary (`def`) route in a thread pool. `run_in_place()` makes that pool call the
route directly instead; `start` does it when running in Pyodide. Everything else here also works in ordinary Python, which the tests use.

scipy and scikit-learn (only topic modelling needs them) are loaded after the start, in the background (docs/PLAN.md D16), so the topic
tools are built without checking for them; the CMU Pronouncing Dictionary (only sound and rhythm needs it) is fetched when first needed
(step 6). A request that needs one of them before it has arrived is answered 503 with the header `LATER_HEADER` naming it ("scipy",
"sklearn" or "cmudict"); web/boot.mjs then waits for the packages, or fetches the dictionary, and sends the request again.
While Pyodide is still unpacking the packages, part of their files can already be there, and importing them then fails in odd ways
("dynamic module does not define module export function"); so `hold_later(True)` makes every import of them fail as missing until
`hold_later(False)` says they are all in place.
"""
from __future__ import annotations

import asyncio
import json
import logging
import sys
from pathlib import Path

HOST = b"127.0.0.1:8766"         # the address the page's requests are given: the one `localonly.py` accepts
LATER = ("scipy", "sklearn")     # packages loaded after the start (their import names)
LATER_HEADER = "x-alex-web-needs"   # the header of an answer that says a request needs one of them
log = logging.getLogger("alex")

APP = None                       # the application `start` built (one per worker)
LIBRARY = None                   # its library


def in_browser() -> bool:
    """True when running in Pyodide (WebAssembly in a browser or Node.js)."""
    return sys.platform == "emscripten"


async def _in_place(func, *args, abandon_on_cancel=False, cancellable=None, limiter=None):
    """Stands in for `anyio.to_thread.run_sync`: run `func(*args)` now, in this thread (the keyword arguments are those of the original)."""
    return func(*args)


class _Held:
    """An import hook (first on `sys.meta_path`) that makes an import of a package of `LATER` fail as missing while it is held: Pyodide is
    still loading it, and a half-unpacked package can't be imported cleanly."""

    def find_spec(self, name, path=None, target=None):
        """Refuse a package of `LATER` (or a module in one); for anything else, leave the search to the other finders."""
        if name.split(".")[0] in LATER:
            raise ModuleNotFoundError(f"No module named {name!r} (still loading)", name=name)
        return None


_HELD = _Held()


def hold_later(held: bool):
    """With `held` true, imports of the packages of `LATER` fail as missing (`ModuleNotFoundError`, answered 503 by `handle`) until it is
    called again with false: web/boot.mjs holds them while Pyodide loads them."""
    if _HELD in sys.meta_path:
        sys.meta_path.remove(_HELD)
    if held:
        sys.meta_path.insert(0, _HELD)


def run_in_place():
    """Make FastAPI's thread pool run each route directly (`anyio.to_thread.run_sync` is what Starlette's `run_in_threadpool` calls)."""
    import anyio.to_thread
    anyio.to_thread.run_sync = _in_place


def start(data_dir, in_place=None, dictionary_later=None):
    """Build the application over the data folder `data_dir` (its `books/` holds the books) -> the FastAPI app, also kept in `APP`.
    `in_place`: run routes without threads; `dictionary_later`: the pronunciation dictionary is fetched when first needed (both default:
    when in Pyodide)."""
    global APP, LIBRARY
    if in_place if in_place is not None else in_browser():
        run_in_place()
    from alex.core import sound
    sound.FETCHED_LATER = dictionary_later if dictionary_later is not None else in_browser()
    from alex import app as app_module
    from alex.core import topics
    from alex.core.library import Library
    LIBRARY = Library(data_dir=Path(data_dir))
    APP = app_module.build_app(LIBRARY, topics_module=topics)           # scikit-learn may not be there yet: see LATER
    if not any(isinstance(f, _QuietLater) for f in log.filters):
        log.addFilter(_QuietLater())
    return APP


class _QuietLater(logging.Filter):
    """Leaves out of the log the crash report of a request that only needed a package of `LATER` (the application logs every crash; this
    one is answered 503, waited for and sent again, so it isn't an error worth a traceback in the browser's console)."""

    def filter(self, record):
        """False for a record whose exception is a missing package of `LATER`."""
        return not (record.exc_info and needs_later(record.exc_info[1]))


def read_books(progress=None) -> dict:
    """Read every book now (from the parse cache when there is one), so the first page doesn't wait -> {"books": how many there are,
    "parsed": the ids of those that weren't in the cache and were parsed from their files}. `progress(done, total)` is called after each book.

    The website ships each book's parse cache with empty stand-ins for its files (web/boot.mjs), so on the website `parsed` must be empty:
    a book parsed from a stand-in would be empty."""
    before = set(_cache_files())
    LIBRARY.warm(progress)
    made = set(_cache_files()) - before
    return {"books": len(LIBRARY.found()), "parsed": sorted(name.rsplit("-", 1)[0] for name in made)}


def _cache_files() -> list[str]:
    """The names of the parse cache's files (`<book>-<hash>.pkl`), without `.pkl`."""
    folder = LIBRARY.cache_dir
    return [p.stem for p in folder.glob("*.pkl")] if folder.is_dir() else []


async def handle(method: str, path: str, body: bytes = b"", content_type: str = "application/json", app=None):
    """One request to the application, as a direct ASGI call -> (status, [[header, value], …], body bytes).

    `path` may carry a query (`/api/links/search?q=holmes`). The request is addressed to `HOST` and carries no `Origin`, as a request from
    the analyser's own page does, so `localonly.py` lets it through. A route that raises is answered by the application's own error
    handlers (400 or 500 with a `detail` message), as on the desktop; `handle` itself never raises for a route's error. A route that needs
    a package of `LATER` before it is loaded is answered 503 with the header `LATER_HEADER` naming the package."""
    app = app or APP
    if app is None:
        raise RuntimeError("start() must be called before handle()")
    body = bytes(body or b"")
    route, _, query = path.partition("?")
    headers = [(b"host", HOST), (b"content-length", str(len(body)).encode())]
    if content_type:
        headers.append((b"content-type", content_type.encode("latin-1")))
    scope = {"type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"}, "http_version": "1.1", "method": method.upper(),
             "scheme": "http", "path": route, "raw_path": route.encode(), "query_string": query.encode(), "root_path": "",
             "headers": headers, "client": ("127.0.0.1", 0), "server": ("127.0.0.1", 8766)}
    sent = False

    async def receive():
        """The request body, in one piece; after it, wait as a connection that stays open does (nothing here ever disconnects)."""
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        await asyncio.Event().wait()

    answer = {"status": 500, "headers": [], "body": bytearray()}

    async def send(message):
        """Collect the response: its status and headers, then the body (possibly in several parts)."""
        if message["type"] == "http.response.start":
            answer["status"] = message["status"]
            answer["headers"] = [[k.decode("latin-1"), v.decode("latin-1")] for k, v in message.get("headers", [])]
        elif message["type"] == "http.response.body":
            answer["body"] += message.get("body", b"")

    try:
        await app(scope, receive, send)
    except Exception as e:  # noqa: BLE001 - a crash in a route must become an answer, not break the page's request
        # Starlette answers a crash with the application's 500 message and then raises the error again, for a server to log; the answer
        # it sent is kept. Should nothing have been sent, the crash is answered here in the same form.
        missing = needs_later(e)
        if missing:
            detail = f"This needs {missing}, which is still loading."               # never shown: the browser waits and asks again
            return 503, [["content-type", "application/json"], [LATER_HEADER, missing]], json.dumps({"detail": detail}).encode()
        log.error("Error in %s %s: %s: %s", method, route, type(e).__name__, e)
        if not answer["headers"]:
            detail = f"Something went wrong ({type(e).__name__}: {e})."
            answer.update(status=500, headers=[["content-type", "application/json"]], body=bytearray(json.dumps({"detail": detail}).encode()))
    return answer["status"], answer["headers"], bytes(answer["body"])


def needs_later(error: BaseException) -> str | None:
    """What `error` (or an error it came from) shows is still to come: a package of `LATER` whose import failed, or "cmudict" for the
    pronunciation dictionary's file not fetched yet; None for any other error."""
    from alex.core import sound
    while error is not None:
        if isinstance(error, ModuleNotFoundError) and (error.name or "").split(".")[0] in LATER:
            return error.name.split(".")[0]
        if isinstance(error, FileNotFoundError) and sound.FETCHED_LATER and str(error.filename) == str(sound.DICTIONARY):
            return "cmudict"
        error = error.__cause__ or error.__context__
    return None
