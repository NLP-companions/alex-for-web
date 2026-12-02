# aLex web

A website version of [aLex, the BookNLP analyser](https://github.com/NLP-companions/aLex-analyser-for-bookNLP), on GitHub Pages: **<https://nlp-companions.github.io/alex-for-web/>**.
It opens on a fixed corpus (the Sherlock Holmes canon, with the owner's links, tags and corrections) and runs the analyser's own Python
code in the visitor's browser (Pyodide), so nothing has to be installed. Laptops and desktops only. Visitors see it as "aLex"; the
[user guide](docs/guide.md) is written for them.

**Status:** live since 2026-12-02. The analyser's page runs in the browser with no server, on the 60 Holmes books with the owner's
curated work; every route answers as the desktop analyser's does. On the live site it is ready about 9 seconds after opening (8 on a
later visit), and most pages answer within a few seconds over all 60 books. The design, the decisions, the measurements and
the order of work are in [docs/PLAN.md](docs/PLAN.md).

## How it works

The analyser's page (`alex/static`, unchanged) asks for everything with `fetch("/api/…")`. On the website `web/bridge.js`, loaded before
the page's own scripts, answers those calls from a Web Worker (`web/worker.js`). The worker starts Python in the browser (Pyodide), loads the
analyser's package and the books (`web/boot.mjs`), and passes each request to the analyser's own FastAPI application as a direct call,
without a network (`alex/browser.py`). Changes made during a visit live in the worker's memory and are gone after a reload. scipy and
scikit-learn, which only Topics needs, load in the background after the start; the pronunciation dictionary, which only Sound and rhythm
needs, is fetched the first time a sound figure is asked for.

The books arrive already read: the site ships the analyser's parse cache, made by Pyodide when the site is built, and empty stand-ins for
the books' own files. A book's real files are fetched only when a visitor exports it. Every data file is gzipped by the build and unpacked
in the browser.

## The corpus

`corpus/holmes.zip` is the analyser's own export (*Export selected books (.zip)*) of the *Sherlock Holmes* collection: the books with their
links, tags, names, narrators, collections and settings. It is kept in the repository. To make it again from the desktop library:

```bash
../.venv/bin/python export_corpus.py
```

That reads `../analyser/alex-data` without changing it (`--data`, `--collection` and `--out` choose otherwise).

## Build and preview

```bash
../.venv/bin/python build.py
```

That writes the website into `site/`: the page, the site's scripts, the analyser's package (`web/alex.zip`), the corpus and its parse cache.
The build needs Node.js, since the parse cache is made by Pyodide itself. It then starts the site as a browser does and stops if any book
isn't read from the cache. `--corpus fixture` builds with the synthetic test books instead. Pyodide is loaded from its CDN, as on the
published site. With `--local-pyodide` Pyodide's files are copied into the site too (40 MB). That's for a browser
without internet access, and for the tests that run the analyser in Pyodide. Downloads are kept in `.cache/`, so later builds work offline.
`--repository OWNER/NAME` makes the help's "More: MEASURES.md …" pointers links to that GitHub repository's docs/MEASURES.md
(`REPOSITORY` in build.py is the default, set when the site is published).

To look at it, serve `site/` with any static file server, for example:

```bash
../.venv/bin/python -m http.server 8794 --directory site
```

Then open <http://127.0.0.1:8794/>. The start takes about 18 seconds: Python and the packages load, then the books are read from the cache.

## Publishing

The site is published at <https://nlp-companions.github.io/alex-for-web/> from github.com/NLP-companions/alex-for-web. A push to `main`
runs the tests (`.github/workflows/tests.yml`, Pyodide tests included); when they pass, `.github/workflows/deploy.yml` builds the site and
publishes it on GitHub Pages (Settings → Pages → Source: *GitHub Actions*). Each build has a version in every address the page loads, so
visitors never mix old and new files; a page cached from before an update says so and reloads into the new one.

## A fork of the analyser

This project began as a copy of the analyser at commit `221a49b` (2026-12-01) and is changed freely from there. The desktop analyser in
`../analyser` is not changed by it. Fixes are carried over by hand and logged in [docs/PLAN.md](docs/PLAN.md), section 10.

What came from the analyser: `alex/` (the package), `tests/`, `pyproject.toml` (renamed `alex-web`), `LICENSE`,
`.github/workflows/tests.yml`, and the docs. Step 7 brought them up to date for the website: the [user guide](docs/guide.md) is written for
visitors of the site; the [technical documentation](docs/DOCUMENTATION.md) says what differs on the website; [how the numbers are
made](docs/MEASURES.md) and the [design language](docs/DESIGN.md) are unchanged, since the analysis and the design are the same. The
analyser's own README is kept as [docs/ANALYSER-README.md](docs/ANALYSER-README.md).

## Folders

```
alex/        the analyser's package (forked); alex/browser.py is the website's way in; alex/data/cmudict/ the pronunciation dictionary
web/         the website's own browser code: bridge.js (with the start screen and notice), worker.js, boot.mjs, web.css
build.py     builds the website into site/ (git-ignored)
export_corpus.py, corpus/holmes.zip    the corpus: the zip the site is built from, and the script that makes it
tools/       parse_cache.mjs: makes and checks the parse cache in Pyodide (run by build.py)
tests/       the analyser's tests, plus the website's: test_fork.py, test_browser.py, test_web_pyodide.py (with tests/web/pyodide.mjs)
docs/        PLAN.md (this project) and the documents inherited from the analyser
spike/       the step 1 trial (git-ignored, throwaway)
.cache/      Pyodide and wheels downloaded by build.py (git-ignored)
```

## Licences and credits

aLex web is under the MIT licence ([LICENSE](LICENSE)), except the pronunciation data. The sound and rhythm figures use the **Carnegie
Mellon University Pronouncing Dictionary** (CMUdict), © 1993–2015 Carnegie Mellon University, with thanks. Its data file is in
[alex/data/cmudict/](alex/data/cmudict/) under its own BSD-style licence ([alex/data/cmudict/LICENSE](alex/data/cmudict/LICENSE)), which the
website also serves beside the file; the README there says where it comes from. The site reads the file itself and doesn't use the GPL-3.0
`cmudict` Python package. The Sherlock Holmes stories are in the public domain.

## Tests

From this folder, with the Holmes environment (`~/Desktop/Holmes/.venv`):

```bash
../.venv/bin/python -m pytest -q
```

- **Browser tests:** they need `tests/js/node_modules` (`npm install --prefix tests/js`).
- **Pyodide tests:** `test_web_pyodide.py` runs every route in Pyodide under Node.js and compares the answers with the desktop analyser's,
  then opens the built site in a simulated browser (jsdom, with the site's own worker in a Node.js thread) and visits every page. It
  needs Node.js and Pyodide's files in `.cache/`, so run `../.venv/bin/python build.py --local-pyodide` once. Without them it is skipped.
- **The guard:** the analyser is installed in the same environment, and both packages are called `alex`. `pyproject.toml` puts this folder
  first on the path, and `tests/test_fork.py` fails if the tests ever pick up the analyser's code instead.
