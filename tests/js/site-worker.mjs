// aLex web: runs the built site's own web/worker.js in a Node.js worker thread, for the harness's site mode (harness.mjs, ALEX_WEB_SITE).
// jsdom has no Web Workers, so the page's `new Worker(…)` gets a stand-in (`SiteWorker` in harness.mjs) that starts this file; here the
// worker's globals are given what a browser gives a module worker: `onmessage` (set by worker.js) receives the page's messages, and
// `postMessage` answers it. Pyodide is the site's own copy, given as a folder (Node imports Pyodide from a file, not a web address), so
// `fetch` reads the files under that folder from disk; everything else is Node's own.
import { readFile } from "node:fs/promises";
import { parentPort, workerData } from "node:worker_threads";

const nodeFetch = globalThis.fetch;
/** fetch, except that an address under the Pyodide folder (`workerData.pyodide`, which the worker resolves against the site's address)
    is read from that folder. */
globalThis.fetch = async (input, init) => {
  const url = new URL(String(input instanceof Request ? input.url : input));
  const file = decodeURIComponent(url.pathname);
  if (!file.startsWith(workerData.pyodide)) return nodeFetch(input, init);
  try { return new Response(await readFile(file)); } catch (e) { return new Response(null, { status: 404, statusText: e.code }); }
};

let handler = null;                                   // what worker.js set as its onmessage
Object.defineProperty(globalThis, "onmessage", { get: () => handler, set: fn => { handler = fn; }, configurable: true });
globalThis.postMessage = (data, transfer) => parentPort.postMessage(data, transfer);
parentPort.on("message", data => { if (handler) handler({ data }); });
await import(workerData.worker);
