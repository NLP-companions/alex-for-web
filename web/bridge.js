/* aLex web: connects the analyser's page to the analyser running in a Web Worker (web/worker.js), since the website has no server.

   The page (alex/static/js, the same files as the desktop analyser's) asks for everything with fetch("/api/…"). This script, loaded before
   the page's own, answers exactly those calls from the worker and leaves every other fetch alone; the answers are ordinary Response objects,
   so the page reads them as it reads a server's. Requests made while the analyser is still starting wait for it.

   It also draws the website's own parts of the page (styled by web/web.css): the start screen, which covers the page while the analyser
   starts, with a progress bar and the current step, and says why if it can't start (docs/PLAN.md D18); and the visit notice under the top
   bar, on every visit until closed, since changes last only until the page is reloaded (D3, D17).

   Set by build.py in index.html: window.ALEX_WEB = {pyodide: where Pyodide's files are (a full URL, or relative to the site), version: the
   build's version, which every file the worker fetches carries in its address, measures: for help.js}. A page older than the site it
   finds (cached from before an update) says so instead of starting, with a Reload that fetches the new page (docs/PLAN.md D25). */
(function () {
  "use strict";
  const config = window.ALEX_WEB || {};
  const base = new URL(".", document.baseURI).href;                          // the site's root (on GitHub Pages, /<repository>/)
  const version = config.version || "";
  const worker = new Worker(new URL("web/worker.js" + (version ? "?v=" + version : ""), base), { type: "module" });
  const waiting = new Map();                                                  // request id -> {resolve, reject}
  let nextId = 1;
  const SITE = {                                                              // what the start screen and the notice say
    name: "aLex",
    title: "The Sherlock Holmes stories",
    lede: "Arthur Conan Doyle's sixty Sherlock Holmes stories and novels, read by BookNLP, to explore with aLex. It all runs here in your " +
          "browser: nothing to install, and nothing you do is sent anywhere.",
    note: "The first visit downloads about 40 MB. Later visits start sooner: your browser keeps what it downloaded.",
    small: "aLex is made for a laptop or desktop computer. On this device it may be slow, or not start at all.",
    stale: "aLex was updated since this page was loaded. Reload to start the new version.",
    visit: "Changes you make here (links, tags, corrections, settings) last until you reload or close the page. ",
    keep: "Export selected books (.zip)",
    kept: " on the Library page keeps them.",
  };

  /* An element: `tag` with attributes `attrs` (a "class", "text" for its text, the rest as attributes) and the children `kids`. */
  function el(tag, attrs, ...kids) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (k === "class") node.className = v;
      else if (k === "text") node.textContent = v;
      else node.setAttribute(k, v);
    }
    node.append(...kids);
    return node;
  }

  /* The start screen, covering the page until the analyser is ready: {screen, bar, step}. */
  const boot = (() => {
    const bar = el("div"), step = el("p", { class: "step", role: "status", "aria-live": "polite", text: "Starting…" });
    const screen = el("div", { id: "webBoot", "aria-busy": "true" },
      el("div", { class: "card" },
        el("p", { class: "name", text: SITE.name }),
        el("h1", { text: SITE.title }),
        el("p", { class: "lede", text: SITE.lede }),
        el("div", { class: "bar", role: "progressbar", "aria-label": "Starting the analyser", "aria-valuemin": "0", "aria-valuemax": "100" }, bar),
        step,
        smallScreen() ? el("p", { class: "note small-screen", text: SITE.small }) : "",
        el("p", { class: "note", text: SITE.note })));
    document.body.append(screen);
    return { screen, bar, step };
  })();

  /* Whether this is a small or touch-only screen, where the site may struggle (docs/PLAN.md D30). */
  function smallScreen() {
    return !!(window.matchMedia && window.matchMedia("(max-width: 760px), (pointer: coarse) and (not (pointer: fine))").matches);
  }

  /* Show how far the start is: `text`, the step under way, and `fraction` (0–1) of the whole, if known. */
  function showProgress(text, fraction) {
    boot.step.textContent = text;
    if (typeof fraction === "number") {
      const percent = Math.round(Math.max(0, Math.min(1, fraction)) * 100);
      boot.bar.style.width = percent + "%";
      boot.bar.parentNode.setAttribute("aria-valuenow", String(percent));
    }
  }

  /* The analyser is ready: fade the start screen out (then remove it) and show the visit notice. */
  function showReady() {
    showProgress("Ready.", 1);
    boot.screen.removeAttribute("aria-busy");
    boot.screen.classList.add("done");
    setTimeout(() => boot.screen.remove(), 400);
    showVisitNotice();
  }

  /* The analyser couldn't start: say why on the start screen, with a button to try again (the screen stays). */
  function showFailed(text) {
    boot.screen.classList.add("failed");
    boot.screen.removeAttribute("aria-busy");
    showProgress(text);
    if (!boot.screen.querySelector(".again")) {
      const again = el("button", { class: "btn again", text: "Reload the page" });
      again.onclick = () => location.reload();
      boot.step.after(again);
    }
  }

  /* The page is older than the site (an update came since it was cached): say so, with a Reload that asks for the page under the site's
     version (`?v=`), an address no cache holds, so the new page comes. */
  function showStale(newer) {
    showFailed(SITE.stale);
    boot.screen.querySelector(".again").onclick = () => {
      const url = new URL(location.href);
      url.searchParams.set("v", newer);
      location.replace(url.href);
    };
  }

  /* The visit notice, under the top bar: changes last until the page is reloaded; the export keeps them. Closed with ×, for this visit. */
  function showVisitNotice() {
    const link = el("a", { href: "#/books", text: SITE.keep });
    const close = el("button", { "aria-label": "Close this notice", title: "Close", text: "×" });
    const notice = el("div", { id: "webVisit", role: "note" }, el("p", {}, SITE.visit, link, SITE.kept), close);
    close.onclick = () => notice.remove();
    const header = document.querySelector("header.top");
    if (header) header.after(notice);
    else document.body.prepend(notice);
  }

  worker.onmessage = ({ data }) => {
    if (data.progress) showProgress(data.progress.text, data.progress.fraction);
    else if (data.ready) showReady();
    else if (data.failed) showFailed(data.failed);
    else if (data.stale) showStale(data.stale);
    else if (data.id && waiting.has(data.id)) {
      const { resolve, reject } = waiting.get(data.id);
      waiting.delete(data.id);
      if (data.error) reject(new TypeError(data.error));                     // as fetch does when there is no answer at all
      else resolve(new Response([101, 204, 205, 304].includes(data.status) ? null : data.body, { status: data.status, headers: data.headers }));
    }
  };
  worker.onerror = e => showFailed("The analyser couldn't start: " + (e.message || "the worker failed to load."));
  worker.postMessage({ start: { pyodide: new URL(config.pyodide || "pyodide/", base).href, base, version } });

  const realFetch = window.fetch.bind(window);

  /* The address a fetch is for, as a path on this site ("/api/…"), or null when it is for anything else. */
  function apiPath(input) {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    if (url.startsWith("/api/")) return url;
    const full = new URL(url, base);
    return full.origin === location.origin && full.pathname.startsWith("/api/") ? full.pathname + full.search : null;
  }

  /* fetch, with calls to the analyser (/api/…) answered by the worker. */
  window.fetch = async function (input, init) {
    const path = apiPath(input);
    if (path === null) return realFetch(input, init);
    init = init || {};
    const headers = new Headers(init.headers || {});
    const body = init.body == null ? null : new Uint8Array(await new Response(init.body).arrayBuffer());
    const id = nextId++;
    return new Promise((resolve, reject) => {
      waiting.set(id, { resolve, reject });
      worker.postMessage({ id, method: init.method || "GET", path, body, contentType: headers.get("content-type") || "" }, body ? [body.buffer] : []);
    });
  };
})();
