// aLex web: the Web Worker that runs the analyser (Python in the browser, Pyodide), so the page itself never waits on it.
// A module worker: Pyodide refuses classic ones. web/bridge.js starts it and talks to it:
//
//   page -> worker   {start: {pyodide, base, version}}             once: Pyodide's address, the site's own, and the page's build
//   worker -> page   {progress: {text, fraction}} …, then {ready: {books}}, {failed: message} or {stale: the site's version}
//                    (fraction: 0–1 of the start, or none; stale: the page is older than the site, docs/PLAN.md D25)
//   page -> worker   {id, method, path, body, contentType}         one request (body: a Uint8Array or null)
//   worker -> page   {id, status, headers, body} or {id, error}    its answer (the body's bytes are handed over, not copied)
//
// Requests are answered one at a time, in the order they came: the analyser's routes expect that, as they would a server's thread pool.
// The worker is started as worker.js?v=<version> (web/bridge.js), and boot.mjs is imported with the same version, so a browser never
// pairs it with a cached boot.mjs of an older build.

const booting = import("./boot.mjs" + new URL(import.meta.url).search);   // not awaited here: onmessage must be set before the first message

let site = null;                  // what boot() returned, once the analyser is ready
let failure = "The analyser hasn't been started.";   // why there is no `site`
let ready = null;                 // the start, under way or done
let chain = Promise.resolve();    // the requests, one after another

/** The bytes of a file of the site (a path relative to the site's root, asked for with `?v=<version>`, so no cached file of an older build
    is used) or of a full URL (Pyodide's, whose addresses carry its own version). */
async function fetchBytes(base, path, version) {
  const url = new URL(path, base);
  if (version && !/^[a-z][a-z0-9+.-]*:/i.test(path)) url.searchParams.set("v", version);
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${path}: ${r.status} ${r.statusText}`);
  return new Uint8Array(await r.arrayBuffer());
}

/** Load Pyodide from `config.pyodide` and start the analyser; tell the page how it goes. */
async function start(config) {
  try {
    const { boot } = await booting;
    const { loadPyodide } = await import(config.pyodide + "pyodide.mjs");
    site = await boot({ loadPyodide, indexURL: config.pyodide, load: path => fetchBytes(config.base, path, config.version),
                        status: (text, fraction) => postMessage({ progress: { text, fraction } }), version: config.version });
    postMessage({ ready: { books: site.books } });
  } catch (e) {
    failure = "The analyser couldn't start: " + String(e && e.message || e);
    postMessage(e && e.newer ? { stale: e.newer } : { failed: failure });
  }
}

/** Answer one request (after the ones before it, and once the analyser is ready); if it couldn't start, the answer says why. */
function answer(request) {
  const { id, method, path, body, contentType } = request;
  chain = chain.then(async () => {
    try {
      await ready;
      if (!site) throw new Error(failure);
      const r = await site.handle(method, path, body, contentType);
      postMessage({ id, status: r.status, headers: r.headers, body: r.body }, [r.body.buffer]);
    } catch (e) {
      postMessage({ id, error: String(e && e.message || e) });
    }
  });
}

onmessage = ({ data }) => {
  if (data.start) ready = start(data.start);           // requests sent meanwhile wait for it (answer awaits `ready`)
  else answer(data);
};
