// A small harness: open the analyser's page in jsdom against a running server, drive it, and collect errors.
//
// aLex web, site mode: with ALEX_WEB_SITE set to a built site's folder (python build.py --local-pyodide), `base` is a plain file server of
// that folder and the page answers /api/ itself, as on the website: web/bridge.js hands each call to web/worker.js, which runs here in a
// Node.js worker thread (site-worker.mjs) since jsdom has no Web Workers, with Pyodide loaded from the site's own copy. `api` then goes
// through the page too. Used by tests/test_web_pyodide.py.
import path from "node:path";
import { pathToFileURL } from "node:url";
import { Worker as NodeWorker } from "node:worker_threads";
import { JSDOM, VirtualConsole } from "jsdom";

const SITE = process.env.ALEX_WEB_SITE ? path.resolve(process.env.ALEX_WEB_SITE) : null;
let current = null;                                   // the page opened last (site mode: `api` asks through it)
const PYODIDE = SITE && path.join(SITE, "pyodide") + path.sep;      // site mode: the folder of the site's Pyodide

/** Site mode: the page's Web Worker, as a Node.js worker thread running the site's web/worker.js; the start message gets the folder of the
    site's Pyodide (`PYODIDE`) in place of its web address (Node imports Pyodide from a file). Messages are copied, not handed over. */
class SiteWorker {
  constructor() {
    this.thread = new NodeWorker(new URL("./site-worker.mjs", import.meta.url),
      { workerData: { worker: pathToFileURL(path.join(SITE, "web", "worker.js")).href, pyodide: PYODIDE } });
    this.thread.unref();                              // the script ends when the test is done, whatever the worker is doing
    this.thread.on("message", data => this.onmessage && this.onmessage({ data }));
    this.thread.on("error", e => this.onerror && this.onerror(e));
  }
  /** Send a message to the worker. */
  postMessage(data) {
    this.thread.postMessage(data.start ? { start: { ...data.start, pyodide: PYODIDE } } : data);
  }
  /** Stop the worker. */
  terminate() { this.thread.terminate(); }
}

export async function openPage(base) {
  const errors = [];
  // jsdom doesn't emulate the browser's "unhandledrejection" event; the analyser marks errors it has already shown as `handled`
  process.on("unhandledRejection", reason => { if (!(reason && reason.handled)) errors.push("unhandled rejection: " + (reason && reason.stack || reason)); });
  const virtualConsole = new VirtualConsole();
  virtualConsole.on("jsdomError", e => errors.push("script error: " + (e.detail && e.detail.stack || e.message)));
  virtualConsole.on("error", (...a) => errors.push("console.error: " + a.map(String).join(" ")));
  const dom = await JSDOM.fromURL(base + "/", {
    runScripts: "dangerously", resources: "usable", pretendToBeVisual: true, virtualConsole,
    beforeParse(w) {
      w.fetch = (url, opts) => fetch(new URL(url, base), opts);        // jsdom has no fetch; use node's, against the server
      w.Element.prototype.scrollIntoView = function () {};
      w.scrollTo = () => {};
      w.confirm = () => true;
      w.URL.createObjectURL = () => "blob:test";
      w.URL.revokeObjectURL = () => {};
      if (SITE) Object.assign(w, { Worker: SiteWorker, Response, Headers });     // what web/bridge.js needs that jsdom lacks
    },
  });
  const w = dom.window;
  await waitFor(() => w.document.readyState === "complete", "page load");
  const page = {
    dom, window: w, errors, base,
    $: s => w.document.querySelector(s),
    $$: s => [...w.document.querySelectorAll(s)],
    eval: code => w.eval(code),
    /** Wait until #main has stopped loading and stopped changing. */
    async settle(what = "page", ms = 20000) {
      const t0 = Date.now();
      let last = "", stable = 0;
      await sleep(60);
      while (Date.now() - t0 < ms) {
        const main = w.document.querySelector("#main");
        const loading = main && main.querySelector(".loading");
        const sig = main ? main.innerHTML.length + ":" + main.querySelectorAll("*").length : "";
        stable = !loading && sig === last ? stable + 1 : 0;
        last = sig;
        if (stable >= 4) return;
        await sleep(60);
      }
      throw new Error(`timed out waiting for ${what} to finish loading`);
    },
    async go(hash) {
      const before = errors.length, main = () => w.document.querySelector("#main");
      const was = main() ? main().innerHTML : "";
      w.location.hash = hash;
      // wait (briefly) for the new page to start drawing: the old one is still settled, so settling at once could end before it begins
      const t0 = Date.now();
      while (Date.now() - t0 < 2000 && main() && main().innerHTML === was) await sleep(20);
      await page.settle(hash);
      return errors.slice(before);
    },
    text: () => (w.document.querySelector("#main") || {}).textContent || "",
    problems() {
      const out = [];
      for (const p of page.$$("#main .warn")) if (/Something went wrong/.test(p.textContent)) out.push(p.textContent.trim().slice(0, 300));
      const toast = page.$("#toast");
      if (toast && !toast.hidden && toast.classList.contains("err")) out.push("toast: " + toast.textContent);
      return out;
    },
    click: el => el.dispatchEvent(new w.MouseEvent("click", { bubbles: true, cancelable: true })),
    change(el, value) {
      if (value !== undefined) el.value = value;
      el.dispatchEvent(new w.Event("change", { bubbles: true }));
    },
    input(el, value) {
      el.value = value;
      el.dispatchEvent(new w.Event("input", { bubbles: true }));
    },
  };
  current = page;
  await waitFor(() => w.eval("typeof S !== 'undefined' && !!S.lib"), "library to load", SITE ? 180000 : 15000);   // site mode: Pyodide starts first
  return page;
}

export const sleep = ms => new Promise(r => setTimeout(r, ms));

export async function waitFor(fn, what, ms = 15000) {
  const t0 = Date.now();
  while (Date.now() - t0 < ms) {
    try { if (await fn()) return; } catch (e) { /* not ready yet */ }
    await sleep(40);
  }
  throw new Error("timed out waiting for " + what);
}

/** One call to the analyser's API -> its JSON (an error unless it answered 2xx). Site mode: through the page, as the page's own calls go. */
export async function api(base, path, body) {
  const init = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  const r = await (SITE ? current.window.fetch(path, init) : fetch(base + path, init));
  if (!r.ok) throw new Error(`${path}: ${r.status} ${await r.text()}`);
  return r.json();
}
