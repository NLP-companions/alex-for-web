// aLex web: start the analyser in Python in the browser (Pyodide). Used by the Web Worker (web/worker.js), by build.py to make and check
// the parse cache (tools/parse_cache.mjs) and by the tests under Node.js (tests/web/pyodide.mjs), so all of them run the same start-up.
//
// What is loaded comes from the site's manifest (web/manifest.json, written by build.py): the Pyodide packages (`packages` at the start,
// `later` after it, in the background: scipy and scikit-learn, which only topic modelling needs, docs/PLAN.md D16), the CMU Pronouncing
// Dictionary (`dictionary`, fetched the first time a sound figure needs it), the wheels installed as
// they are (networkx without the dependencies Pyodide gives it; vaderSentiment, which Pyodide doesn't have), the analyser's
// code (web/alex.zip) and the data folder's files, each with the modification time it had when the site was built (the parse cache's
// key includes those times).
//
// A book's own files are marked `lazy`: the parse cache holds everything the pages need, so at the start each is written as an empty
// stand-in with the right name and time, and its real bytes are fetched only when something needs them (an export zip of the book).
// That saves the download of every book's files, and their room in memory. Data files are gzipped by the build (`gzip` in the manifest)
// and unpacked here as they arrive.

const DATA = "/data/";            // the data folder's parent in Pyodide's in-memory file system; the analyser's data folder is /data/alex-data
const LIB = "/lib";               // where the analyser's package is unpacked
const PARALLEL = 6;               // how many files are fetched at once

/** Run `work(item)` for every item, at most `limit` at a time. */
async function inBatches(items, limit, work) {
  let next = 0;
  const worker = async () => { while (next < items.length) await work(items[next++]); };     // each takes the next item until none is left
  await Promise.all(Array.from({ length: Math.min(limit, items.length) }, worker));
}

/** The bytes of a data file of the manifest (its `path` under data/), unpacked if the build gzipped it. */
const dataFile = (f, load) => siteFile(load, "data/" + f.path, f.gzip);

/** The bytes of the site's file `path`, unpacked if the build gzipped it (`gzip`: it is stored as `<path>.gz`). A server that sends the
    file with `Content-Encoding: gzip` has the browser unpack it already, so the gzip header is checked first (a gzip file starts 1f 8b). */
async function siteFile(load, path, gzip) {
  const bytes = await load(path + (gzip ? ".gz" : ""));
  if (!gzip || bytes[0] !== 0x1f || bytes[1] !== 0x8b) return bytes;
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

/** Start the analyser -> {py, handle(method, path, body, contentType), fetchBooks(ids), books, parsed, later (a promise: the later packages)}.
    `loadPyodide`: Pyodide's loader; `indexURL`: where Pyodide's files are (a URL, or a folder under Node.js);
    `load(path)`: the bytes (Uint8Array) of a file of the site, `path` relative to the site's root, or a full URL / path;
    `status(text, fraction)`: told what is happening, and how far the start is (0–1, a rough share of the time it takes), for the start screen;
    `eager`: fetch the books' own files too, and allow books to be parsed from them (to make the parse cache: tools/parse_cache.mjs);
    `version`: the build the page belongs to (window.ALEX_WEB.version): a site of another build fails at once with an error whose `newer`
    is the site's version (docs/PLAN.md D25), since its files wouldn't fit the page.
    Without `eager`, a start in which any book isn't in the parse cache fails, since it would be read from an empty stand-in. */
export async function boot({ loadPyodide, indexURL, load, status = () => {}, eager = false, version = null }) {
  const manifest = JSON.parse(new TextDecoder().decode(await load("web/manifest.json")));
  if (version && manifest.version && manifest.version !== version)
    throw Object.assign(new Error("the site was updated since this page was loaded"), { newer: manifest.version });
  status("Starting Python…", 0.02);
  const py = await loadPyodide({ indexURL });
  status("Loading the analysis packages…", 0.2);
  await py.loadPackage(manifest.packages, { messageCallback: () => {} });
  await inBatches(manifest.wheels, PARALLEL, async w =>
    py.unpackArchive((await load(w.from === "pyodide" ? indexURL + w.name : "web/wheels/" + w.name)).buffer, "wheel"));
  status("Loading the analyser…", 0.4);
  py.unpackArchive((await load("web/alex.zip")).buffer, "zip", { extractDir: LIB });

  const fetched = new Set();      // the lazy files whose real bytes are in place
  /** Write one data file into the file system, with its time: its real bytes, or (lazy, not yet wanted) an empty stand-in. */
  async function put(f, real) {
    const path = DATA + f.path;
    py.FS.mkdirTree(path.slice(0, path.lastIndexOf("/")));
    py.FS.writeFile(path, real ? await dataFile(f, load) : new Uint8Array(0));
    py.FS.utime(path, f.mtime, f.mtime);
    if (real && f.lazy) fetched.add(f.path);
  }
  status("Loading the books…", 0.45);
  let done = 0;
  await inBatches(manifest.data, PARALLEL, async f => {
    await put(f, eager || !f.lazy);
    if (++done % 20 === 0) status(`Loading the books… (${done} of ${manifest.data.length} files)`, 0.45 + 0.3 * done / manifest.data.length);
  });

  status("Starting the analyser…", 0.75);
  py.runPython(`import sys\nif ${JSON.stringify(LIB)} not in sys.path: sys.path.insert(0, ${JSON.stringify(LIB)})`);
  const browser = py.pyimport("alex.browser");
  browser.start(DATA + "alex-data");
  const read = browser.read_books((n, total) => status(`Reading the books… (${n} of ${total})`, 0.85 + 0.15 * n / total));
  const { books, parsed } = read.toJs({ dict_converter: Object.fromEntries });
  read.destroy();
  if (parsed.length && !eager)
    throw new Error(`the parse cache doesn't fit ${parsed.length} of the books (${parsed.slice(0, 5).join(", ")}${parsed.length > 5 ? "…" : ""}): build the site again`);
  status("Ready.", 1);

  // scipy and scikit-learn, after the start; a request that needs them sooner is answered 503 with `LATER_HEADER` and waits for them
  // (held until all are unpacked: importing a half-unpacked package fails in odd ways, alex.browser.hold_later)
  let later = Promise.resolve();
  if ((manifest.later || []).length) {
    browser.hold_later(true);
    later = py.loadPackage(manifest.later, { messageCallback: () => {} }).finally(() => browser.hold_later(false));
  }
  later.catch(() => {});                                     // a failure shows when a request needs them (it is sent again and fails)
  const LATER_HEADER = browser.LATER_HEADER;
  let dictionary = null;                                     // the dictionary's fetch, once started
  /** Fetch the pronunciation dictionary (once) and put it where the analyser reads it (alex.core.sound.DICTIONARY). */
  function fetchDictionary() {
    if (!dictionary) {
      dictionary = (async () => {
        const target = py.runPython("import alex.core.sound as s\nstr(s.DICTIONARY)");
        py.FS.mkdirTree(target.slice(0, target.lastIndexOf("/")));
        py.FS.writeFile(target, await siteFile(load, manifest.dictionary.path, manifest.dictionary.gzip));
      })();
      dictionary.catch(() => { dictionary = null; });       // a failed fetch is tried again by the next request that needs it
    }
    return dictionary;
  }
  /** What to wait for, by what an answer says is still to come. */
  const awaited = { scipy: () => later, sklearn: () => later, cmudict: fetchDictionary };

  /** Put the real files of the books `ids` in place of their stand-ins (an export zip copies them). Unknown ids are left to the analyser. */
  async function fetchBooks(ids) {
    const wanted = new Set(Array.isArray(ids) ? ids : []);
    await inBatches(manifest.data.filter(f => f.lazy && wanted.has(f.book) && !fetched.has(f.path)), PARALLEL, f => put(f, true));
  }

  /** One request to the analyser -> {status, headers: [[name, value]…], body: Uint8Array}. `body`: a Uint8Array, or null.
      An export zip needs the books' own files, so they are fetched first. */
  async function handle(method, path, body, contentType) {
    if (path === "/api/export" && body) {
      let asked = null;
      try { asked = JSON.parse(new TextDecoder().decode(body)).books; } catch (e) { /* not JSON: the analyser says so */ }
      await fetchBooks(asked);
    }
    let r = await ask(method, path, body, contentType);
    for (let tries = 0; tries < 3; tries++) {                         // a request may need the packages and then the dictionary
      const need = r.headers.find(([name]) => name.toLowerCase() === LATER_HEADER);
      if (!need || !awaited[need[1]]) break;
      await awaited[need[1]]().catch(() => {});                       // a failure shows in the answer to the request sent again
      r = await ask(method, path, body, contentType);                // once more, now that it is there
    }
    return r;
  }

  /** One request to the analyser's `handle` -> {status, headers, body}. */
  async function ask(method, path, body, contentType) {
    const answer = await browser.handle(method, path, body ? py.toPy(body) : null, contentType || "");
    const [code, headers, bytes] = answer.toJs();
    answer.destroy();
    return { status: code, headers, body: bytes };
  }
  return { py, handle, fetchBooks, books, parsed, later };
}
