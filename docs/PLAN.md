# aLex web — plan

aLex web is a website version of the aLex BookNLP analyser (`../analyser`), hosted on GitHub Pages, that opens on a fixed
corpus: the 61 Sherlock Holmes books, with the links, tags, corrections, collections and topic models made in the desktop
analyser. It is a separate project: a copy (fork) of the analyser's code, changed for the browser. The desktop analyser is
not changed by it.

This file records what was decided, why, how the site will work, and the order of work. Update it as decisions are made.

Status (2026-12-02): **all eight steps done; the site is live at <https://nlp-companions.github.io/alex-for-web/>.** The trial (step 1,
section 7), the fork (2, section 10), the bridge (3), the corpus build (4), the website edition (5), sound (6), tests and docs (7) and
publishing (8) are described in section 8; the decisions are D1–D30 in section 1.

---

## 1. Decisions

| # | Decision | Chosen | Date |
|---|---|---|---|
| D1 | Which books | **A fixed corpus chosen by the owner.** Visitors don't upload books. | 2026-12-02 |
| D2 | Start state | **Books plus the owner's curated work** (links, tags, names, notes, corrections, collections, topic models), taken from the desktop analyser's *Export selected books (.zip)* | 2026-12-02 |
| D3 | Visitors' changes | **Allowed, kept until the page is reloaded or closed**, then lost. Nothing is stored in the browser between visits. | 2026-12-02 |
| D4 | Corpus size | **All Holmes books** from the desktop library: 61 listed there, of which 60 have an export (`houn` has none; it looks like a leftover entry beside `houndofbaskervilles`) | 2026-12-02 |
| D5 | Relation to the analyser | **Full copy (fork)**, changed freely. Fixes are carried over by hand from then on. | 2026-12-02 |
| D6 | Where | `~/Desktop/Holmes/alex-web`, its own git repo (later its own GitHub repo) | 2026-12-02 |
| D7 | Python runtime | **Pyodide from a public CDN** (jsDelivr), with a pinned version | 2026-12-02 |
| D8 | Features dropped | **Workspaces, folders (source folders, books folder, Open in Finder), Import zip.** Export as a download stays. **Sound and rhythm stays.** | 2026-12-02 |
| D9 | Devices | **Laptops and desktops only.** Mobile devices are out of scope. | 2026-12-02 |
| D10 | Approach | **The analyser's Python runs in the browser (Pyodide)**, for every page; no JavaScript rewrite, no pre-computed pages. To keep load time down, the heavy packages are loaded on demand and the parsed books are shipped with the site. | 2026-12-02 |
| D11 | The corpus zip | **Made from the desktop library by `export_corpus.py`** (the *Sherlock Holmes* collection, the analyser's own export code) and **committed in the repository** as `corpus/holmes.zip` (20 MB), so the build needs nothing outside the repository. | 2026-12-02 |
| D12 | Topic models | **None for now.** The library's two models (test models) are left out of the zip; Topics still fits new ones in the visit. | 2026-12-02 |
| D13 | Lexicons | **None.** The emotion lexicon is not shipped. | 2026-12-02 |
| D14 | How the books are shipped | **The parse cache, gzipped, plus empty stand-ins for the books' files** (right names and times). The real files are fetched only for an export. The build checks that every book comes from the cache. Every data file is gzipped by the build, since GitHub Pages doesn't compress unknown file types. | 2026-12-02 |
| D15 | How D8's features leave | **Deleted from the fork's code**: the page's parts, the routes and their tests. Only the core code the build uses (importing the corpus zip) stays. | 2026-12-02 |
| D16 | scipy and scikit-learn | **Loaded quietly right after the start**, in the background; the site is ready without them, and a Topics request waits for them if they haven't arrived yet. | 2026-12-02 |
| D17 | The visit notice (D3) | **A slim banner under the top bar on every visit, until closed**: changes last until the page is reloaded or closed; *Export selected books (.zip)* keeps them. | 2026-12-02 |
| D18 | While the site starts | **A start screen** in the analyser's design: the name, a line on what it is, a progress bar with the current step, a note that later visits are faster. | 2026-12-02 |
| D19 | The pronunciation dictionary | **CMU's data file itself** (`alex/data/cmudict/`, BSD-style licence, kept beside it with a README), read without the GPL-3.0 `cmudict` wrapper; on the website it is fetched the first time a sound figure is asked for. Chosen on the condition that the licence allows it: it does, as long as the copyright notice, conditions and disclaimer go with the data. | 2026-12-02 |
| D20 | The user guide | **Written for visitors of the site**: what the corpus is, that changes last until reload, Export to keep them, then how to use the pages. Installing, folders, workspaces, benchmarks and tests leave it (README and DOCUMENTATION.md have what a developer needs). | 2026-12-02 |
| D21 | The help's "More: MEASURES.md 12" pointers | **Links to docs/MEASURES.md in the site's GitHub repository**, at the section. The build writes each section's anchor; the repository's address is one setting filled in at step 8 (until then they stay text). | 2026-12-02 |
| D22 | DOCUMENTATION.md | **Fix what is no longer true** on the website (folders, workspaces, the terminal, the server, troubleshooting), with a short aLex web part up front. MEASURES.md and DESIGN.md stay as they are. | 2026-12-02 |
| D23 | Testing the built site | **A smoke test of the built site in jsdom**: the page with bridge.js, the worker replaced by boot.mjs run in the same process, every page visited. tests/js keep running against the local server. | 2026-12-02 |
| D24 | Where it is published | **github.com/NLP-companions/alex-for-web**, site at https://nlp-companions.github.io/alex-for-web/. Pushed while the repository is private; the owner looks it over, makes it public and turns on Pages (Source: GitHub Actions). | 2026-12-02 |
| D25 | Stale files after an update | **Versions in the addresses, plus an update check**: every file the site fetches carries the build's version; a page older than the site it finds says so on the start screen, with a Reload that gets the new one. | 2026-12-02 |
| D26 | Pyodide in CI | **Downloaded and cached in CI**, so the Pyodide and built-site tests run on every push. | 2026-12-02 |
| D27 | What the browser remembers (D3) | **Kept as it is**: how you look at things (theme, selected books, page views, focus) is remembered; changes to the books are not. | 2026-12-02 |
| D28 | The desktop analyser's address | **github.com/NLP-companions/aLex-analyser-for-bookNLP**, linked wherever the site points to the desktop analyser. | 2026-12-02 |
| D29 | The site's name | **"aLex"** for visitors (start screen, tab, guide); the title stays "The Sherlock Holmes stories". "aLex web" remains the project's name in its docs. | 2026-12-02 |
| D30 | Small screens | **A line on the start screen** on a small or touch screen: made for a laptop or desktop, may be slow or not start here. It still tries. | 2026-12-02 |

## 2. Approaches considered

GitHub Pages serves static files only, so the analysis (Python, FastAPI, about 14,600 lines and 124 routes) has to run somewhere
other than a server.

| Approach | Verdict |
|---|---|
| **A. Python in the browser (Pyodide).** The analyser's code runs unchanged in a Web Worker; the page's `api()` calls go to the worker instead of over the network. | **Chosen.** Keeps nearly every feature and the analysis code as it is, so the figures are the same as in the desktop analyser. |
| B. Pre-computed snapshot. A build script calls the routes ahead of time and publishes the answers as JSON. | Rejected. Instant and works on any device, but read-only and only for fixed book selections; concordance, Statistics and anything with free parameters can't be pre-computed. |
| Hybrid of A and B. Pre-computed pages, with Python only for the free-form tools. | Rejected once mobile devices were left out (D9). It was the answer to "any device". |
| C. Rewrite in JavaScript. | Rejected. Faster first load (no Python runtime) and faster pages, but it means porting about 13,000 lines and replacing scikit-learn, scipy and networkx by hand. The figures would drift from the desktop analyser's (rounding, sort ties, regex and Unicode differences) unless every route were checked against it. That is the scale of the original build, and every later analyser feature would have to be written twice. Reconsider only if the trial (step 1) shows unacceptable speed, and even then port only the slow parts. |
| A server elsewhere (Render, Hugging Face Spaces…) behind a Pages front end | Not considered further: not GitHub Pages only, and it costs money or sleeps when idle. |

## 3. How the site will work

```
index.html + app.css + js/*.js      the analyser's page and browser code (copied), with a boot screen
   │  api(path, body)  ──postMessage──►  worker.js (Web Worker)
   │                                       Pyodide (from jsDelivr)
   │  ◄────── JSON / bytes ───────────     └─ the alex package (copied) + its FastAPI app, called directly (ASGI, no network)
   │                                          └─ in-memory file system:
   │                                               /data/books/…     the corpus, fetched from the site
   │                                               /data/alex-data/  library.json, annotations.json, topics/, cache/…
```

1. **Boot.** The page shows a boot screen with progress ("Loading Python… Loading books… Ready") and starts the worker, which must be a
   **module worker** (`new Worker(url, {type: "module"})`): Pyodide 314 refuses classic workers. The worker loads Pyodide and the
   packages every page needs (numpy, networkx, FastAPI, pydantic, starlette from Pyodide; vaderSentiment's wheel from the site itself, copied there from PyPI by `build.py`), unpacks
   the `alex` package and fetches the corpus into its in-memory file system. networkx is installed **without its declared dependencies**:
   Pyodide's networkx pulls in matplotlib, pillow and fonttools (about 10 MB) that aLex never uses.
2. **Requests.** The page talks to the analyser only with `fetch("/api/…")` (`api()` in `js/core.js`, and one call for the library).
   On the site, `web/bridge.js`, loaded before the page's scripts, answers exactly those calls: it sends `{method, path, body}` to the
   worker and returns its answer as an ordinary `Response`, so the page's scripts stay as they are. The worker hands the request to the
   FastAPI app directly (`alex/browser.py`), as an ASGI call with no network, and sends back the status, the headers and the body. That way all 124 routes, their input checks and their error
   messages work unchanged. Downloads (CSV, GEXF, the R zip, the export zip) come back as bytes and are offered as files, as now.
3. **State per visit (D3).** The in-memory file system starts with the owner's curated state (D2). A visitor's changes are written
   there and are gone when the page is reloaded. A short notice says so and points to the export zip, which can be opened in the
   desktop analyser.
4. **Heavy packages on demand (D10).** scipy and scikit-learn (18 MB, and 4 s of import time) are needed only by Topics and a few tests. They
   are loaded the first time a request needs them, with a "Loading the topic tools…" line, not at boot. The same for the CMU dictionary
   (about 1 MB), the first time a sound figure is asked for. This needs the analyser's start-up import of scikit-learn (`app.py`) and the
   module-level `from scipy import sparse` (`core/topics/model.py`) to move inside the functions that use them.
5. **Parsed books shipped with the site (D10).** Parsing the 60 books takes 11.6 s in the browser; reading them from a parse cache takes 1.0 s.
   The build step makes the cache (`cache/*.pkl`) and publishes it. It is made by Pyodide itself (under Node.js), so that it matches the
   Python version that reads it, and the book files get fixed modification times in the browser (`FS.utime`), because the cache key includes them.

### Planned folder layout

```
alex-web/
  README.md            what it is, how to build and preview it, how it is published
  docs/PLAN.md         this file
  alex/                copy of the analyser package (fork), changed for the browser (D5)
  web/                 the site's own code: boot screen, worker.js, the api() bridge, build-time templates
  corpus/              the input: the owner's export zip (see step 4 on whether it is committed or fetched)
  build.py             makes site/: copies the page, packs alex/, unpacks the corpus, builds the parse cache
  site/                the built website (git-ignored; published by GitHub Actions)
  tests/               the analyser's pytest suite (copied) plus tests of the site in Pyodide under Node.js
  .github/workflows/   tests, and the build-and-deploy to Pages
```

## 4. What changes compared with the analyser

| Area | Change | Size |
|---|---|---|
| `core/` (the analysis) | Nearly nothing. Start-up threads that read the books early (`Thread(...).start()`, not available in Pyodide) become a plain call after boot. `core/folders.py` and the workspace and import code go (D8). The sound module reads the CMU dictionary data file (see section 6). | small |
| `api/` and `app.py` | FastAPI's sync routes normally run in a thread pool, which Pyodide doesn't have; it is patched to run them in place. The `LocalOnly` middleware, the command line, uvicorn and the browser opening go. Routes for workspaces, folders and import go (D8). | small |
| `static/js/` | `api()` talks to the worker. New boot screen and visit notice. Workspaces, folder buttons and Import are removed from Library, Settings and the [...] menu. Messages such as "Can't reach the analyser. Is it still running?" are reworded. Help texts that mention the terminal, folders or workspaces are rewritten. | medium |
| New | `web/worker.js`, the boot code, `build.py`, the GitHub Actions workflow, tests in Pyodide | medium (estimate 1,000–2,000 lines) |
| Docs | README for the site; the user guide and DOCUMENTATION.md cut down to what applies | medium |

## 5. Impact on usability

Better than the desktop analyser:

* Nothing to install: a link opens it. Easy to show to a supervisor or readers.
* Everything runs on the visitor's computer; no server sees what they do (apart from GitHub Pages and jsDelivr serving the files).

Worse than the desktop analyser:

* **First visit:** the browser fetches about 15 MB for Python and the basic packages, plus 21 MB of Holmes data (the gzipped parse cache),
  about 37 MB in all. Opening Topics the first time adds 18 MB. Ready after about 6 s of work plus the download time: about 12 s on a 50 Mbit/s line,
  about 20 s on 20 Mbit/s. Later visits come from the browser's cache: about 6 s. (Measured in the trial, section 7, and step 4; the download time
  is worked out, not measured. In the browser pane, with every file served locally: about 18 s, scipy and scikit-learn still loaded at boot.)
* **Speed:** about 1.4 times slower than the desktop analyser (median over the benchmark's requests; range 0.7–2.0). With all 60 books, 46 of 73
  requests answer in under 1 s and 62 in under 3 s; the slowest are the sound table per book (9 s), fitting a topic model (8 s) and sentiment, cadences
  and n-grams of up to five words (about 5 s each). They are slow on the desktop too (3–8 s).
* **Memory:** 410 MB with all 60 books read (406 MB measured again in step 4 with your settings, minimum mentions 1), at most 910 MB after every request (the desktop analyser: 630 MB and 1.3 GB). A browser tab can use up to
  4 GB for this, so laptops cope.
* **Changes don't last:** a reload loses them (D3). Export to keep them, for the desktop analyser.
* **One corpus:** no workspaces, no adding books (D1, D8).
* **Laptops and desktops only** (D9): the layout isn't made for phones, and phones would run short of memory.

## 6. Risks and things to check

| Risk | How it is handled |
|---|---|
| A package doesn't load in Pyodide (FastAPI with pydantic 2, vaderSentiment, scikit-learn) | **Resolved by the trial:** all of them load, and the analyser's code runs unchanged. |
| FastAPI's thread pool (sync routes, `run_in_threadpool`, `BackgroundTask`) | **Resolved by the trial:** replacing `anyio.to_thread.run_sync` with a function that runs the call in place is enough for every request the benchmark makes. Routes the benchmark doesn't call (exports with `BackgroundTask`, the changes) are tested in step 3. |
| The pickle cache across Python versions | **Resolved by the trial:** a cache made by Pyodide under Node.js reads in the browser (Python 3.14 both). `bookcache.ALLOWED` needed no change. |
| Memory or speed is too poor for 60 books | **Resolved by the trial** (section 7). Fall-backs if the corpus grows: read books when first selected instead of all at boot; port only the slowest parts to JavaScript. |
| Figures differ from the desktop analyser (Python 3.14 against 3.10, other numpy and scikit-learn versions) | Trial: all 81 answers both runs share came back the same size, which is a good sign but not proof. Step 7 compares the answers themselves, request by request. |
| Do the book files have to be shipped as well as the parse cache? | **Settled in step 4 (D14):** no. Only the files' names and times are needed (the cache key), and only the export zip reads the files themselves; the original-text download reads the cache. The site ships empty stand-ins and fetches a book's files when it is exported. |
| The CMU dictionary's Python wrapper (`cmudict`) is GPL-3.0 | **Settled in step 6 (D19):** the site ships CMU's data file (3.5 MB, 0.9 MB gzipped) under its own BSD-style licence, with that licence beside it, and reads it without the wrapper. The rest of the site stays MIT. |
| Copyright of the corpus | BookNLP output contains the full text. The Holmes stories are in the public domain (UK and EU since 2001, US since 2023), so publishing it is fine. Check again for any other book added later. |
| GitHub Pages limits | 1 GB per site, 100 MB per file, about 100 GB of traffic a month (soft limits). The corpus is split per book, so no file comes near 100 MB. |
| Stale files after an update | Browsers keep the site's files (GitHub Pages allows 10 minutes; the preview pane kept them longer), so right after a new build a visitor may get old and new files mixed. Step 8: give the files a version in their addresses (or a version check at start). |
| Pyodide's CDN changes | Pin the version (D7). Self-hosting is a fall-back that only changes one address. |

## 7. Trial results (step 1, 2026-12-02)

**Verdict: go.** The analyser's own code (commit `221a49b`, not changed at all) runs in Pyodide 314.0.8 (Python 3.14) under Node.js and in a real
browser (Chromium, a module Web Worker). Every request of the analyser's benchmark (`tests/benchmark.py`, 84 requests including topic models and
sound) succeeds with 5 and with 60 books. The only addition needed was running FastAPI's sync routes in place instead of in a thread pool.

The corpus: the 60 Holmes books that have an export, 63 MB of files (19 MB compressed), 4,383 entities at the default minimum.

| | Desktop analyser (Python 3.10) | In the browser (Pyodide) |
|---|---|---|
| Start Python, load the packages | – | 1.9 s + 0.9 s (basic) + 1.7 s (scipy, scikit-learn) |
| Import `alex`, build the app | – | 6.2 s, of which about 4 s is scikit-learn and scipy |
| Read 60 books, parsing them | 8.5 s | 11.6 s |
| Read 60 books from the parse cache | – | 1.0 s |
| Memory, all books read | 634 MB | 406 MB |
| Memory, at most (after every request) | 1,318 MB | 908 MB |
| The benchmark's requests, together | 65 s (81 requests) | 89 s (the same 81); 1.43 times slower (median) |
| Answers | | the same size as the desktop's, all 81 |

Download (worked out from the files Pyodide fetched; compressed sizes):

| Part | Size | When |
|---|---|---|
| Pyodide itself (WebAssembly, the standard library) | 6.3 MB | at boot |
| numpy, networkx, FastAPI, pydantic and their dependencies | about 8 MB | at boot (without the 10 MB of matplotlib that networkx would pull in) |
| scipy, scikit-learn | 18.4 MB | when Topics is first used |
| vaderSentiment; the CMU dictionary | 0.1 MB; 0.9 MB | at boot; when a sound figure is first asked for |
| the `alex` package | 0.5 MB | at boot |
| the Holmes data: book files, or parse cache | 19 MB each | at boot (step 4 decides whether both are needed) |

Lessons for the build: Pyodide 314 needs a module worker; networkx goes in without its dependencies; the scikit-learn import moves out of start-up.
The browser pane used for the trial has no internet access, so it was given the same Pyodide files from a local copy. Download times over the
internet will be measured on the live site (step 8).

The trial's files are in `spike/` (git-ignored, throwaway): `prep.py` copies the books, `run.mjs` runs everything under Node.js, `web/` is the browser
page (served by the `alex-web-trial` preview server), `make_web.py` prepares it, `importtime.mjs` times the imports. Raw results: `results-*.json`,
`out-60.txt`, `baseline-cpython.txt`.

## 8. Steps

Each step is done, tested and documented before the next one.

1. **Trial (throwaway, `spike/`). Done 2026-12-02: go (section 7).** One page that loads Pyodide, installs the packages, imports the analyser's `alex` unchanged, reads 5 and then
   61 Holmes books and calls a handful of routes. Measure: download size, time to ready, parse time with and without a shipped cache, time of
   the slow routes, memory. **Go or no-go** for the approach, and decides how the books and cache are shipped.
2. **Fork. Done 2026-12-02.** Copy the analyser at commit `221a49b` (2026-12-01) into `alex-web`, with its tests; the copy's pytest suite passes. Record the
   commit as the fork point. Result: 1,276 tests pass, none skipped (browser and sound tests included), in 5 minutes, with
   `../.venv/bin/python -m pytest` from this folder. What changed in the copy is in section 10.
3. **Bridge. Done 2026-12-02.** `web/worker.js`, the ASGI call in place of the network, `api()` talking to the worker, downloads as bytes. Every route answers in the
   browser on the test corpus. What was built and found:
   * `alex/browser.py` (`start`, `read_books`, `handle`): the same application as `alex.app`, one request as a direct ASGI call. Routes run in
     place of FastAPI's thread pool only in Pyodide. Starlette answers a crashing route with its 500 message and then raises the error again (for a
     server's log); `handle` keeps the answer and never raises, so the page shows the message.
   * `web/bridge.js` answers `fetch("/api/…")` from the worker, so **the page's scripts are unchanged** (`api()` included; only `fetch` is
     wrapped, and only for `/api/`). `web/worker.js` answers one request at a time; `web/boot.mjs` is the start-up, shared with the tests.
     A status line shows the start-up's progress and, if it fails, why.
   * `build.py` writes `site/`: the page with relative addresses (GitHub Pages serves a project under `/<repository>/`), the site's scripts,
     `web/alex.zip`, the wheels Pyodide lacks (vaderSentiment, cmudict (replaced in step 6), from PyPI) and the books, with a manifest of the data files and their
     modification times. networkx is installed from Pyodide's wheel without its dependencies (`unpackArchive`, no micropip needed).
     `--local-pyodide` copies Pyodide into the site, checked against the checksums in Pyodide's package list; downloads are kept in `.cache/`.
   * Tests: `test_browser.py` (ordinary Python: all 124 routes through `handle` equal the test client's answers), `test_web_pyodide.py` (all
     123 JSON routes in Pyodide under Node.js equal the desktop analyser's: 4,119 numbers, the largest relative gap 2.3e-14; the GEXF file differs
     only in the networkx version it names). Workspace activation fails in Pyodide (it starts a thread), as expected: it goes in step 5.
   * In the browser pane (Chromium, Pyodide from the site): every page of the analyser draws, no console errors, no `/api/` request reaches the
     network, the export zip downloads, and a change is gone after a reload (D3). Ready about 12 s after opening, with the 3 test books.
   * The whole suite: 1,285 tests pass, none skipped (5 minutes).
   * Seen on the way, for step 5: the Library page shows the in-browser folders (`/data/alex-data/books/…`) and the export chooser; activating a
     workspace fails (thread).
4. **Corpus build. Done 2026-12-02.** `build.py`: from the export zip to `site/` (books split per book, curated state, the parse cache). State kept
   per visit (D3). What was built and found:
   * `export_corpus.py` makes `corpus/holmes.zip` from the desktop library with the analyser's own export code, working on a copy of the library's
     state (the analyser's data folder is only read). 60 books, 20.3 MB; `houn` is left out (no files). No topic models (D12), no lexicons (D13).
   * `build.py` unpacks the zip into `site/data/alex-data/` as the analyser imports one (`Workspaces.import_zip`), so the curated work (links, tags,
     names, narrators, collections, settings) arrives exactly as the analyser reads it. `--corpus fixture` builds with the test books instead.
   * The parse cache is made by Pyodide itself under Node.js (`tools/parse_cache.mjs make`, 21 s for 60 books), since it is a pickle read by the same
     Python. Every data file is then gzipped (cache 97.5 MB to 21.9 MB; books 66.6 MB to 20.2 MB) and unpacked in the browser
     (`DecompressionStream`; a file the server already unpacked is recognised by its missing gzip header).
   * The books' files are `lazy` in the manifest: `web/boot.mjs` writes empty stand-ins with the right times and fetches the real files only for an
     export zip of those books. The build then starts the site as a visitor's browser does (`tools/parse_cache.mjs check`) and **fails if any book
     isn't read from the cache**, so a site with empty books can't be built. A visitor's start, too, fails with a message in that case.
   * Measured with the Holmes corpus and your settings (minimum mentions 1, 13,781 entities): the site's start under Node.js takes 11 s, Python's
     memory 406 MB after reading every book, 584 MB after a summary of all 60 books; the process at most 1.0 GB. `site/` is 83 MB with Pyodide in
     it (`--local-pyodide`); without, 43 MB.
   * In the browser pane: ready about 18 s after opening; Library shows the titles, authors, years, collection and narrators; Entities shows the
     links and tags; an export of *A Study in Scarlet* has every file at its full size (the real files were fetched); no `/api/` request reaches
     the network.
   * Tests: `test_web_pyodide.py` builds with `--corpus fixture` and checks the cache (3 books, none parsed at start, every data file gzipped, only
     the books' files lazy); the export zips are now compared by their files' sizes too, so an export of stand-ins would fail. The whole suite:
     1,285 tests pass.
5. **Website edition. Done 2026-12-02.** Remove workspaces, folders and import (D8). Boot screen with progress and the visit notice (D3); reworded messages; help
   texts. Heavy packages loaded on demand. The Library page's in-browser folders and export chooser. What was built and found:
   * **Deleted (D15):** `api/workspaces.py` (the workspace routes and `/api/folders/open`), `core/workspaces.py`, `core/folders.py`,
     `static/js/workspaces.js`, `tests/test_workspaces.py`; the Workspace submenu, the Library page's Workspaces section, the Open folder
     buttons, Settings → Folders, the export chooser (each book has one export; "Original text" stays), `sources` in `/api/settings`, the
     folders in `/api/library`, `refreshIfChanged` (no new books arrive), the per-workspace `localStorage` keys, `Context.switch`, and
     `alex --books/--workspace`. What the build needs of the import is `core/importzip.py` (`unpack`), tested by `tests/test_importzip.py`.
   * **Start screen (D18) and visit notice (D17)** in `web/bridge.js` with `web/web.css`, in the analyser's colours and type, both themes. The
     progress bar follows the start's steps (`boot.mjs` reports a rough share for each); a failed start says why, with a Reload button.
   * **scipy and scikit-learn after the start (D16):** the start under Node.js went from 11 s to 7 s. A request that needs them sooner is
     answered 503 with a header, waited for and sent again (`browser.needs_later`, `boot.mjs`), so nothing lists which routes need them. A
     topic fit in the browser right after the start works (5 s for three books).
   * **Wording:** the help and the pages no longer mention workspaces, folders, the terminal or installing; settings "last until you reload or
     close the page"; what is kept in the browser (the theme, the focus, the page views) says so; a crash's details are "in the browser's
     console"; "Can't reach the analyser. Is it still running?" became "The analyser in this page isn't answering … Reloading the page starts
     it again." The install messages for scikit-learn, vaderSentiment and the dictionary stay in the code but can't appear (the site ships them).
   * Still to do in step 7: the user guide (`docs/guide.md`) and the rest of DOCUMENTATION.md still describe the desktop analyser.
6. **Sound. Done 2026-12-02.** The CMU dictionary data without the GPL wrapper (D19), fetched when first needed. What was built and found:
   * **The licence.** The data (`cmudict.dict`) is © 1993–2015 Carnegie Mellon University under a BSD-style licence: redistribution with or
     without changes is allowed if the copyright notice, the conditions and the disclaimer go with it (for a binary form, in its
     documentation); CMU also asks that its origin be acknowledged. Only the Python wrapper's code is GPL-3.0.
   * **The data** is in `alex/data/cmudict/`: `cmudict.dict` and `LICENSE` unchanged from cmusphinx/cmudict at commit `7479086` (the same
     data as the wrapper's 1.1.3 wheel), and a README with the source, the commit, the checksums and the licence notes. `pyproject.toml`
     lists the licence file and ships the data with the package; the `sound` extra is gone. `tests/test_sound.py` checks the checksums.
   * **The code.** `core/sound.py` reads the file itself (`DICTIONARY`; the same parse as before: variants as `word(2)`, comments after
     `#`). Without the file it says so (`MISSING`), which only a local run can show. On the website `browser.start` sets
     `sound.FETCHED_LATER`, so the dictionary counts as available before it is there; reading it then raises `FileNotFoundError`, which
     `browser.handle` answers 503 with `x-alex-web-needs: cmudict`, and `boot.mjs` fetches the file, writes it where `DICTIONARY` points
     and sends the request again, as it does for scipy (D16).
   * **The build** leaves the data out of `web/alex.zip` and writes `web/cmudict/` (the file gzipped, 0.9 MB, with `LICENSE` and the
     README beside it); the manifest's `dictionary` says where. The `cmudict` wheel is no longer shipped.
   * **Found on the way: a race with the later packages.** A request arriving while Pyodide was still unpacking scipy could import a
     half-unpacked package and crash ("dynamic module does not define module export function") instead of being answered "still loading".
     `browser.hold_later` now makes every import of scipy and scikit-learn fail as missing until the load has finished.
   * **Checked:** in Pyodide under Node.js every sound route answers as on the desktop (the dictionary is fetched by the first one); in the
     browser pane the Holmes site fetches `web/cmudict/cmudict.dict.gz` once, the first time Sound and rhythm is opened, and shows the
     figures for all 60 books.
7. **Tests and docs. Done 2026-12-02.** The site's routes tested in Pyodide under Node.js; the browser tests (`tests/js`) adapted; README and docs for the site.
   What was built and found (D20–D23):
   * **The user guide** (`docs/guide.md`) is written for visitors: what the corpus is and the work that comes with it, that changes last
     until reload and the export keeps them, the start and the first visit, laptops not phones, speed. Installing, folders, workspaces,
     the benchmark, the tests and the file list left it; the page-by-page part stayed, with its workspace wording fixed.
   * **Help links (D21):** `build.py` writes each numbered heading of MEASURES.md with the anchor GitHub gives it into `window.ALEX_WEB`,
     and `help.js` (`measuresLinks`) turns "More: MEASURES.md 5.1, 6" into links when the repository is known (`REPOSITORY` in build.py,
     or `--repository`); until then they stay text. `test_help.py` checks every pointer names a real section.
   * **DOCUMENTATION.md (D22):** an aLex web part up front; the workspace and folder wording, the Settings and menu rows, the troubleshooting
     (now for the website first) and the test rows corrected. MEASURES.md and DESIGN.md unchanged.
   * **The built site in a simulated browser (D23):** `tests/js/harness.mjs` has a site mode (`ALEX_WEB_SITE`): the built site served as
     plain files, the page's Web Worker stood in for by `tests/js/site-worker.mjs`, which runs the site's own `web/worker.js` in a Node.js
     worker thread with Pyodide from the site's folder. `test_web_pyodide.py` runs `smoke.mjs` that way: all 41 pages, no errors, the start
     screen gone, the visit notice shown, the dictionary fetched (about 25 s). In CI these tests are skipped (no Pyodide in `.cache/`); step 8
     decides whether CI downloads it.
   * **Found on the way: Finder's files.** With `site/` open in macOS's Finder, Finder wrote `.DS_Store` into the folders while the build
     emptied them, so the corpus wouldn't unpack ("not empty") and one was shipped as a data file. `importzip.unpack` now treats a folder
     holding only such files as empty, the build leaves them out of the data (`build.is_data`), and a build stopped halfway is recognised
     by its `.nojekyll` (written first), so the next build may replace it.
8. **Publish. Done 2026-12-02: live at <https://nlp-companions.github.io/alex-for-web/>.** GitHub repo, Actions workflow that builds and deploys to Pages, the full 60-book measurement on the live site.
   What was built and found (D24–D30):
   * **Versions (D25):** `build.site_version` hashes the site's files; every address the page loads carries `?v=<version>`, the worker's
     too; `boot.mjs` stops a page older than the site, and the start screen offers a Reload into the new version. Checked in the browser
     pane with a manifest of another version.
   * **Workflows:** `tests.yml` fetches Pyodide (`build.py --fetch-only`, cached) so every test runs in CI (D26); `deploy.yml` builds with
     Pyodide from the CDN and publishes to Pages after the tests pass on main. The deploy's build was tried locally: 43 MB, 60 books from
     the cache.
   * **Name, links, small screens (D28–D30):** the tab is "aLex · The Sherlock Holmes stories", the start screen says "aLex"; the help
     links to MEASURES.md in the repository; the guide and README link the desktop analyser; a small or touch screen gets a line on the
     start screen.
   * **First push 2026-12-02:** commit `297f4c9` (190 files, everything up to here) to `main` of the private repository; the full suite
     passed before it. Still to do: the owner's look, making it public and turning Pages on (Source: GitHub Actions), a deploy (Actions →
     deploy → Run workflow), then the measurement on the live site.
   * **First deploy failed** (on GitHub's Linux runner): the build copied `alex/static/` in the file system's order, and there `app.css`
     came before `js/`, so `site/static/` didn't exist yet. The build now makes the folder first and copies in sorted order, so the Mac
     takes the same order as Linux.
   * **The live site, measured 2026-12-02** in the browser pane on this Mac (Chromium), all 60 books selected:
     * GitHub Pages serves every file with `cache-control: max-age=600`; it gzips the page and scripts itself, and the data files arrive
       as the build gzipped them. The live manifest has the build's version, 422 data files, 360 of them fetched only for an export.
     * **Ready** 9.5 s after opening on the first visit, 8.1 s on the next (from the browser's cache). Most of it is Python starting and
       reading the parse cache, not the download.
     * **Pages** (time until the page stops changing, over 60 books, the first time each is opened): Library 2.5 s, Entities 0.4 s,
       Holmes's page (linked across all 60 books, 22,278 mentions) 4.8 s, Network 3.8 s, Who speaks 2.3 s, How they speak 2.1 s, Word list
       1.9 s, N-grams 2.4 s, Stylometry 3.1 s, Sound and rhythm figures 10.2 s (the dictionary fetched, every book tallied), Sentiment
       6.4 s, Entity Links 1.8 s, Settings 2.4 s; the rest (Compare, Described as, Speech verbs, Conversations, Quotes, Concordance,
       Keywords, Topics, Style, Cadences, Runs, Arcs, Over the book, Statistics, Read, Narrators) under 0.5 s, most of them because they wait
       for a choice. 29 pages, no errors.
     * **Export** of *A Study in Scarlet*: a 1.3 MB zip in 0.9 s, with the book's real files fetched from Pages.

## 9. Open questions

The others were settled in steps 6–8 (D19, D24–D30).

* Which browsers to test: current Chrome, Firefox and Safari on desktop are proposed.

## 10. The source analyser

Forked from `../analyser` (repository `sapphophonic/alex-booknlp-analyser`), branch `main`, commit
`221a49b2ecef508654dd73dfba7279e4feefc8c9` ("Add disclaimer regarding AI-generated code and usage risks"), 2026-12-01. The copy was taken with
`git archive 221a49b`, so it holds exactly the committed files (no `alex-data/`, no caches). `tests/js/node_modules` (not in git) was copied from the
analyser's working folder.

What was changed in the copy itself (step 2, 2026-12-02):

* `README.md` is this project's; the analyser's is kept as `docs/ANALYSER-README.md`. The two `.gitignore` files are merged.
* `pyproject.toml`: the distribution is called `alex-web`, so installing it never replaces the analyser; the Python package is still `alex`, so the
  code is unchanged. The tests put this folder first on the path (`pythonpath = [".", "tests"]`).
* `tests/test_fork.py` (new): fails if the tests import an installed analyser's `alex` instead of this copy's.

### Carried over from the analyser since the fork

When a fix in the analyser should reach the site, carry it over by hand and add a row here, so it is clear which analyser changes the site has.

| Date | Analyser commit | What | Notes |
|---|---|---|---|
| | | (none yet) | |
