// aLex web: make the site's parse cache in Pyodide, and check it, under Node.js. Run by build.py.
//
//   node tools/parse_cache.mjs make  SITE PYODIDE    start the site with the books' own files (eager), read every book, and write the parse
//                                                    cache Pyodide made into SITE/data/alex-data/cache/
//   node tools/parse_cache.mjs check SITE PYODIDE    start the site as a visitor's browser does (stand-ins for the books' files); fails if any
//                                                    book isn't in the cache
//
// SITE: the site being built (its web/manifest.json says what to load). PYODIDE: a folder with Pyodide's files (build.py keeps them in
// .cache/pyodide/<version>/). The cache must be made by Pyodide itself: it is a pickle, read by the same Python that wrote it.
// Prints one line of JSON: {books, parsed, seconds}.

import { mkdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { pathToFileURL } from "node:url";

const [mode, site, pyodide] = process.argv.slice(2).map((a, i) => i ? path.resolve(a) : a);
if (!["make", "check"].includes(mode) || !site || !pyodide) {
  console.error("usage: node tools/parse_cache.mjs make|check SITE PYODIDE");
  process.exit(2);
}
const { boot } = await import(pathToFileURL(path.join(site, "web", "boot.mjs")));
const { loadPyodide } = await import(pathToFileURL(path.join(pyodide, "pyodide.mjs")));

/** The bytes of a file of the site (a path relative to it) or of a full path. */
const load = async p => new Uint8Array(await readFile(path.isAbsolute(p) ? p : path.join(site, p)));

const started = performance.now();
try {
  const analyser = await boot({ loadPyodide, indexURL: pyodide + path.sep, load, eager: mode === "make" });
  if (mode === "make") {
    const cache = "/data/alex-data/cache";
    const out = path.join(site, "data", "alex-data", "cache");
    await mkdir(out, { recursive: true });
    for (const name of analyser.py.FS.readdir(cache).filter(n => n.endsWith(".pkl")))
      await writeFile(path.join(out, name), analyser.py.FS.readFile(`${cache}/${name}`));
  }
  console.log(JSON.stringify({ books: analyser.books, parsed: analyser.parsed, seconds: +((performance.now() - started) / 1000).toFixed(1) }));
  process.exit(0);
} catch (e) {
  console.error(String(e && e.message || e).slice(0, 2000));
  process.exit(1);
}
