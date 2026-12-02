// aLex web: send requests to the analyser in Pyodide under Node.js, started exactly as the website starts it (the site's web/boot.mjs).
//
//   node tests/web/pyodide.mjs SITE REQUESTS.json ANSWERS.json
//
// SITE: a site built with `python build.py --local-pyodide` (Pyodide's files must be in it). REQUESTS.json: [[method, path, body or null], …];
// each body is sent as JSON, in that order. ANSWERS.json gets [{status, headers, body (base64)}, …] in the same order, and {boot: seconds}.
// Run by tests/test_web_pyodide.py, which compares the answers with the desktop analyser's. With ALEX_WEB_TRACE=1 each request is named on
// stderr before it is sent (to find one that brings Pyodide down).

import { readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { pathToFileURL } from "node:url";

const [site, requestsFile, answersFile] = process.argv.slice(2).map(p => path.resolve(p));
const { boot } = await import(pathToFileURL(path.join(site, "web", "boot.mjs")));
const { loadPyodide } = await import(pathToFileURL(path.join(site, "pyodide", "pyodide.mjs")));

/** The bytes of a file of the site (a path relative to it) or of a full path. */
const load = async p => new Uint8Array(await readFile(path.isAbsolute(p) ? p : path.join(site, p)));

const started = performance.now();
const analyser = await boot({ loadPyodide, indexURL: path.join(site, "pyodide") + path.sep, load });
const bootSeconds = (performance.now() - started) / 1000;
const answers = [];
for (const [method, url, body] of JSON.parse(await readFile(requestsFile, "utf8"))) {
  if (process.env.ALEX_WEB_TRACE) console.error("->", method, url);
  const r = await analyser.handle(method, url, body == null ? null : new TextEncoder().encode(JSON.stringify(body)), "application/json");
  answers.push({ status: r.status, headers: r.headers, body: Buffer.from(r.body).toString("base64") });
}
await writeFile(answersFile, JSON.stringify({ boot: bootSeconds, books: analyser.books, parsed: analyser.parsed, answers }));
process.exit(0);
