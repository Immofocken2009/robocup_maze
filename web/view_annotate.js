"use strict";
// Datei: view_annotate.js – Ansicht „Einzeichnen“: Wand- und Kantenlinien in Kamerabilder zeichnen

// --- Reine Hilfsfunktionen (Referenzbild 320 x 240) -------------------------------------

const AN_W = 320, AN_H = 240;
const AN_TAGS = [
  ["kein_wandfuss", "kein Wandfuß sichtbar"],
  ["offener_raum", "offener Raum"],
  ["unscharf", "unscharf"],
  ["dunkel", "dunkel"],
];
const AN_MAX_WALL_POINTS = 8;

function anClamp(v, lo, hi) { return Math.min(hi, Math.max(lo, v)); }

// Bildschirmpunkt (relativ zum Canvas, CSS-Pixel) -> Referenzkoordinate, auf 0,1 gerundet
function anToRef(px, py, cssW) {
  const s = cssW / AN_W;
  return [Math.round(anClamp(px / s, 0, AN_W) * 10) / 10, Math.round(anClamp(py / s, 0, AN_H) * 10) / 10];
}

function anDistPointSeg(px, py, ax, ay, bx, by) {
  const dx = bx - ax, dy = by - ay;
  const len2 = dx * dx + dy * dy;
  const t = len2 === 0 ? 0 : anClamp(((px - ax) * dx + (py - ay) * dy) / len2, 0, 1);
  return Math.hypot(px - (ax + t * dx), py - (ay + t * dy));
}

function anEmpty() { return { walls: [], edges: [], seams: [], tags: [] }; }

function anClone(a) { return JSON.parse(JSON.stringify(a)); }

function anNonEmpty(a) { return a.walls.length + a.edges.length + a.seams.length + a.tags.length > 0; }

const anIsNum = (v) => typeof v === "number" && isFinite(v);
const anIsPt = (p) => Array.isArray(p) && p.length >= 2 && anIsNum(p[0]) && anIsNum(p[1]);

// Antwort des Pi (oder {}) in eine saubere Einzeichnung umwandeln
function anNormalize(d) {
  const a = anEmpty();
  if (!d || typeof d !== "object") return a;
  if (Array.isArray(d.walls)) {
    for (const w of d.walls) if (Array.isArray(w) && w.length >= 2 && w.every(anIsPt)) a.walls.push(w.map((p) => [p[0], p[1]]));
  }
  if (Array.isArray(d.edges)) {
    for (const e of d.edges) {
      if (!(e && anIsNum(e.x) && anIsNum(e.y0) && anIsNum(e.y1))) continue;
      const k = { x: e.x, y0: e.y0, y1: e.y1 };
      if (anIsNum(e.x1) && e.x1 !== e.x) k.x1 = e.x1;
      a.edges.push(k);
    }
  }
  if (Array.isArray(d.seams)) {
    for (const s of d.seams) if (Array.isArray(s) && s.length >= 2 && anIsPt(s[0]) && anIsPt(s[1])) a.seams.push([[s[0][0], s[0][1]], [s[1][0], s[1][1]]]);
  }
  if (Array.isArray(d.tags)) a.tags = AN_TAGS.map((t) => t[0]).filter((t) => d.tags.includes(t));
  return a;
}

// Kante aus zwei Klicks, auch schräg: (x, y0) oben, (x1, y1) unten; x1 fehlt bei senkrechten Kanten; null wenn zu kurz
function anEdgeFromClicks(p, q, minLen = 2) {
  if (Math.hypot(q[0] - p[0], q[1] - p[1]) < minLen) return null;
  const [a, b] = p[1] <= q[1] ? [p, q] : [q, p];
  const e = { x: a[0], y0: a[1], y1: b[1] };
  if (b[0] !== a[0]) e.x1 = b[0];
  return e;
}
const anEdgeEnd = (e) => (e.x1 === undefined ? e.x : e.x1);

// Nächstes gezeichnetes Element zum Punkt (x, y) in Referenzkoordinaten, höchstens tol entfernt
function anHit(a, x, y, tol) {
  let best = null;
  const consider = (kind, index, d) => { if (d <= tol && (!best || d < best.d)) best = { kind, index, d }; };
  a.walls.forEach((w, i) => {
    for (let k = 0; k + 1 < w.length; k++) consider("walls", i, anDistPointSeg(x, y, w[k][0], w[k][1], w[k + 1][0], w[k + 1][1]));
  });
  a.edges.forEach((e, i) => consider("edges", i, anDistPointSeg(x, y, e.x, e.y0, anEdgeEnd(e), e.y1)));
  a.seams.forEach((s, i) => consider("seams", i, anDistPointSeg(x, y, s[0][0], s[0][1], s[1][0], s[1][1])));
  return best;
}

// --- Ansicht ------------------------------------------------------------------------------

const annotate = {
  map: { resize() { annotate.resize(); } },   // app.js ruft resize() beim Anzeigen und bei Größenänderung auf
  runs: null,
  run: null,
  frames: [],
  byI: new Map(),
  cur: -1,
  filter: "all",
  tool: "wall",
  ann: anEmpty(),
  history: [],           // Schnappschüsse für Rückgängig (nur für das aktuelle Bild)
  draft: null,           // {tool, pts}: laufende Linie
  loaded: false,         // Einzeichnung des aktuellen Bildes ist geladen (vorher nicht bearbeitbar)
  dirty: false,
  cache: {},             // Einzeichnungen nach Schlüssel, damit Zurückblättern vor dem Speichern stimmt
  failed: new Map(),     // fehlgeschlagene Speicherungen, werden nicht verworfen
  chain: Promise.resolve(),
  pending: 0,
  saveTimer: null,
  tok: 0,                // Zähler gegen veraltete Antworten beim schnellen Blättern
  lastDir: 1,
  pre: null,             // vorgeladenes nächstes Bild {key, img}
  img: null,
  cssW: 0,
  cssH: 0,
  cursor: null,          // Mausposition in Referenzkoordinaten
  down: null,            // laufender Zeigerdruck {x, y (CSS), id}
  lastDown: null,        // {t, x, y} für Doppelklick
  skipUp: false,
  drawQueued: false,
  colors: null,
  els: {},

  // --- Aufbau ---

  el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  },

  button(id, label, onClick) {
    const b = this.el("button", "", label);
    b.type = "button";
    b.id = id;
    b.addEventListener("click", () => { onClick(); b.blur(); });
    return b;
  },

  init() {
    const root = $("an-root");
    const E = this.els;
    const row = () => this.el("div", "an-row");

    // Zeile 1: Lauf, Filter, Fortschritt, Export
    const r1 = row();
    E.run = this.el("select");
    E.run.id = "an-run";
    E.run.addEventListener("change", () => { this.openRun(E.run.value); E.run.blur(); });
    const runLabel = this.el("label", "inline", "Lauf");
    runLabel.append(E.run);
    E.filter = this.el("select");
    E.filter.id = "an-filter";
    for (const [v, t] of [["all", "alle"], ["open", "noch offen"]]) E.filter.append(new Option(t, v));
    E.filter.addEventListener("change", () => { this.filter = E.filter.value; E.filter.blur(); });
    const filterLabel = this.el("label", "inline", "Blättern durch");
    filterLabel.append(E.filter);
    E.progress = this.el("span", "an-progress", "–");
    E.progress.id = "an-progress";
    E.export = this.el("a", "an-export", "Export herunterladen");
    E.export.id = "an-export";
    E.export.href = "/api/annot/export";
    E.export.download = "";
    r1.append(runLabel, filterLabel, E.progress, E.export);

    // Zeile 2: Werkzeuge
    const r2 = row();
    r2.setAttribute("role", "group");
    r2.setAttribute("aria-label", "Werkzeuge");
    E.tools = {};
    for (const [id, label, css] of [["wall", "Wandfuß", "--an-wall"], ["edge", "Kante", "--an-edge"],
                                    ["seam", "Naht", "--an-seam"], ["erase", "Radieren", "--muted"]]) {
      const b = this.button(`an-tool-${id}`, label, () => this.setTool(id));
      b.classList.add("an-tool");
      b.style.setProperty("--an-c", `var(${css})`);
      E.tools[id] = b;
      r2.append(b);
    }
    E.finish = this.button("an-finish", "Fertig", () => this.finishDraft());
    E.undo = this.button("an-undo", "Rückgängig", () => this.undo());
    E.discard = this.button("an-discard", "Verwerfen", () => this.discard());
    r2.append(E.finish, E.undo, E.discard);

    // Zeile 3: Markierungen
    const r3 = row();
    r3.setAttribute("role", "group");
    r3.setAttribute("aria-label", "Markierungen");
    E.tags = {};
    for (const [tag, label] of AN_TAGS) {
      const l = this.el("label", "check");
      const c = document.createElement("input");
      c.type = "checkbox";
      c.id = `an-tag-${tag}`;
      c.addEventListener("change", () => { this.toggleTag(tag, c.checked); c.blur(); });
      l.append(c, " " + label);
      E.tags[tag] = c;
      r3.append(l);
    }

    // Bild
    const wrap = this.el("div", "an-wrap");
    E.wrap = wrap;
    E.canvas = this.el("canvas");
    E.canvas.id = "an-canvas";
    E.canvas.setAttribute("aria-label", "Kamerabild zum Einzeichnen");
    this.ctx = E.canvas.getContext("2d");
    wrap.append(E.canvas);
    this.bindCanvas(E.canvas);

    // Navigation und Status
    const r4 = row();
    r4.style.marginTop = ".8rem";
    E.prev = this.button("an-prev", "Zurück", () => this.nav(-1));
    E.next = this.button("an-next", "Weiter", () => this.nav(1));
    E.nextOpen = this.button("an-next-open", "Nächstes ohne Einzeichnung", () => this.nextOpen());
    E.nextOpen.classList.add("primary");
    E.status = this.el("span", "an-status muted small");
    E.status.id = "an-status";
    E.status.setAttribute("aria-live", "polite");
    E.retry = this.button("an-retry", "Erneut speichern", () => this.retryFailed());
    E.retry.hidden = true;
    r4.append(E.prev, E.next, E.nextOpen, E.status, E.retry);

    E.info = this.el("p", "an-info small");
    E.info.id = "an-info";
    E.help = this.el("p", "an-help muted small",
      "Tasten: 1 Wandfuß, 2 Kante (auch schräg), 3 Naht, 4 Radieren · Enter oder Doppelklick beendet den Wandfuß, " +
      "Esc bricht ab · Strg+Z rückgängig · ←/→ oder A/D blättern · N nächstes ohne Einzeichnung. " +
      "Kante und Naht: zwei Klicks oder ziehen, die Linie darf schräg liegen.");

    root.replaceChildren(r1, r2, r3, wrap, r4, E.info, E.help);

    document.addEventListener("keydown", (e) => this.onKey(e));
    window.addEventListener("beforeunload", (e) => {
      if (this.dirty || this.pending > 0 || this.failed.size > 0) { e.preventDefault(); e.returnValue = ""; }
    });
    window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { this.colors = null; this.request(); });
    this.ui();
  },

  shown() {
    this.resize();
    if (this.runs === null) this.loadRuns();
    else this.flush();
  },

  // --- Laden ---

  async loadRuns() {
    this.status("Lade Läufe …");
    try {
      const d = await netApi("/api/annot/runs");
      this.runs = d.runs || [];
      this.els.run.replaceChildren(...this.runs.map((r) => new Option(`${r.name} (${r.labelled}/${r.frames})`, r.name)));
      if (this.runs.length === 0) { this.status("Keine Läufe vorhanden"); return; }
      let name = this.runs[0].name;
      try {
        const saved = localStorage.getItem("an-run");
        if (saved && this.runs.some((r) => r.name === saved)) name = saved;
      } catch (_) { /* ohne Speicher geht es auch */ }
      this.els.run.value = name;
      this.status("");
      await this.openRun(name);
    } catch (e) {
      this.runs = null;     // beim nächsten Anzeigen erneut versuchen
      this.status(e.message, true);
    }
  },

  async openRun(name) {
    this.flush();
    const my = ++this.tok;
    this.loaded = false;
    this.run = name;
    this.frames = [];
    this.byI = new Map();
    this.cur = -1;
    this.pre = null;
    try { localStorage.setItem("an-run", name); } catch (_) { /* egal */ }
    this.status("Lade Bilder …");
    this.ui();
    try {
      const d = await netApi(`/api/annot/frames?run=${encodeURIComponent(name)}`);
      if (my !== this.tok) return;
      this.frames = d.frames || [];
      for (const f of this.frames) { f.done = Boolean(f.done); this.byI.set(f.i, f); }
      this.status("");
      if (this.frames.length === 0) { this.status("Der Lauf hat keine Bilder"); this.ui(); this.request(); return; }
      let first = this.frames.findIndex((f) => !f.done);
      if (first < 0) first = 0;
      this.show(first);
    } catch (e) {
      if (my === this.tok) { this.status(e.message, true); this.ui(); }
    }
  },

  key(i) { return `${this.run}#${i}`; },

  imgUrl(i) { return `/api/annot/image?run=${encodeURIComponent(this.run)}&i=${i}&w=960`; },

  // Bild an Position idx im Bildfeld anzeigen (Einzeichnung des vorigen Bildes ist vorher gesichert)
  async show(idx) {
    const my = ++this.tok;
    this.cur = idx;
    const f = this.frames[idx];
    const key = this.key(f.i);
    this.loaded = false;
    this.ann = anEmpty();
    this.history = [];
    this.draft = null;
    this.down = null;
    this.cursor = null;
    if (this.pre && this.pre.key === key) this.img = this.pre.img;
    else { this.img = new Image(); this.img.src = this.imgUrl(f.i); }
    this.pre = null;
    const img = this.img;
    img.onload = () => { if (my === this.tok) this.request(); };
    img.onerror = () => { if (my === this.tok) this.status("Bild konnte nicht geladen werden", true); };
    this.ui();
    this.request();
    this.preloadNext();
    if (Object.hasOwn(this.cache, key)) {
      this.ann = anClone(this.cache[key]);
    } else {
      try {
        const d = await netApi(`/api/annot/item?run=${encodeURIComponent(this.run)}&i=${f.i}`);
        if (my !== this.tok) return;
        this.ann = anNormalize(d);
      } catch (e) {
        if (my === this.tok) { this.status("Einzeichnung nicht geladen: " + e.message, true); this.ui(); }
        return;
      }
    }
    if (my !== this.tok) return;
    this.loaded = true;
    this.updateStatusText();
    this.ui();
    this.request();
  },

  preloadNext() {
    const j = this.stepIndex(this.lastDir);
    if (j < 0) { this.pre = null; return; }
    const f = this.frames[j];
    const img = new Image();
    img.src = this.imgUrl(f.i);
    this.pre = { key: this.key(f.i), img };
  },

  // --- Navigation ---

  // nächster Index in Richtung dir, der zum Filter passt; -1 wenn keiner
  stepIndex(dir) {
    for (let j = this.cur + dir; j >= 0 && j < this.frames.length; j += dir) {
      if (this.filter === "all" || !this.frames[j].done) return j;
    }
    return -1;
  },

  nav(dir) {
    if (this.cur < 0) return;
    const j = this.stepIndex(dir);
    if (j < 0) { this.status(dir > 0 ? "Kein weiteres Bild" : "Kein früheres Bild"); return; }
    this.lastDir = dir;
    this.flush();
    this.show(j);
  },

  nextOpen() {
    const n = this.frames.length;
    if (this.cur < 0) return;
    for (let k = 1; k < n; k++) {
      const j = (this.cur + k) % n;
      if (!this.frames[j].done) {
        this.lastDir = 1;
        this.flush();
        this.show(j);
        return;
      }
    }
    this.status("Alle Bilder sind eingezeichnet");
  },

  // --- Bearbeiten ---

  editable() { return this.loaded && this.cur >= 0; },

  setTool(t) {
    this.tool = t;
    this.draft = null;
    this.ui();
    this.request();
  },

  // vor jeder Änderung aufrufen: sichert den Zustand für Rückgängig
  snapshot() {
    this.history.push(anClone(this.ann));
    if (this.history.length > 100) this.history.shift();
  },

  // nach jeder Änderung: Zustand merken, Speichern mit Verzögerung anstoßen
  touch() {
    const f = this.frames[this.cur];
    f.done = anNonEmpty(this.ann);
    this.cache[this.key(f.i)] = anClone(this.ann);
    this.dirty = true;
    clearTimeout(this.saveTimer);
    this.saveTimer = setTimeout(() => this.flush(), 700);
    this.updateStatusText();
    this.ui();
    this.request();
  },

  toggleTag(tag, on) {
    if (!this.editable()) return;
    this.snapshot();
    const set = new Set(this.ann.tags);
    if (on) set.add(tag); else set.delete(tag);
    this.ann.tags = AN_TAGS.map((t) => t[0]).filter((t) => set.has(t));
    this.touch();
  },

  undo() {
    if (!this.editable()) return;
    if (this.draft) {
      // erst die laufende Linie zurücknehmen
      if (this.draft.pts.length > 1) this.draft.pts.pop(); else this.draft = null;
      this.ui();
      this.request();
      return;
    }
    if (this.history.length === 0) return;
    this.ann = this.history.pop();
    this.touch();
  },

  discard() {
    if (!this.editable() || (!anNonEmpty(this.ann) && !this.draft)) return;
    this.draft = null;
    if (anNonEmpty(this.ann)) {
      this.snapshot();
      this.ann = anEmpty();
      this.touch();
    } else { this.ui(); this.request(); }
  },

  finishDraft() {
    const d = this.draft;
    if (!d || d.tool !== "wall") return;
    this.draft = null;
    if (d.pts.length >= 2) {
      this.snapshot();
      this.ann.walls.push(d.pts);
      this.touch();
    } else { this.ui(); this.request(); }
  },

  addEdgeOrSeam(tool, p, q) {
    if (tool === "edge") {
      const e = anEdgeFromClicks(p, q);
      if (!e) { this.status("Kante zu kurz, verworfen"); return; }
      this.snapshot();
      this.ann.edges.push(e);
    } else {
      if (Math.hypot(q[0] - p[0], q[1] - p[1]) < 2) { this.status("Naht zu kurz, verworfen"); return; }
      this.snapshot();
      this.ann.seams.push([p, q]);
    }
    this.touch();
  },

  // --- Zeiger ---

  bindCanvas(c) {
    c.addEventListener("pointerdown", (e) => this.onDown(e));
    c.addEventListener("pointermove", (e) => this.onMove(e));
    c.addEventListener("pointerup", (e) => this.onUp(e));
    c.addEventListener("pointercancel", () => { this.down = null; });
    c.addEventListener("pointerleave", () => { if (!this.down) { this.cursor = null; this.request(); } });
    c.addEventListener("contextmenu", (e) => e.preventDefault());
  },

  // Position des Ereignisses: [CSS-x, CSS-y] im Canvas
  local(e) {
    const r = this.els.canvas.getBoundingClientRect();
    return [(e.clientX - r.left) * (this.cssW / r.width), (e.clientY - r.top) * (this.cssH / r.height)];
  },

  onDown(e) {
    if (e.button !== undefined && e.button !== 0) return;
    if (!this.editable()) return;
    e.preventDefault();
    const [lx, ly] = this.local(e);
    const p = anToRef(lx, ly, this.cssW);
    this.cursor = p;
    this.down = { x: lx, y: ly, id: e.pointerId };
    try { this.els.canvas.setPointerCapture(e.pointerId); } catch (_) { /* nicht kritisch */ }
    const t = this.tool;
    if (t === "erase") {
      const hit = anHit(this.ann, p[0], p[1], 14 * AN_W / this.cssW);
      if (hit) {
        this.snapshot();
        this.ann[hit.kind].splice(hit.index, 1);
        this.touch();
      }
    } else if (t === "wall") {
      const now = performance.now();
      const ld = this.lastDown;
      this.lastDown = { t: now, x: lx, y: ly };
      if (this.draft && ld && now - ld.t < 350 && Math.hypot(lx - ld.x, ly - ld.y) < 8) {
        this.finishDraft();      // Doppelklick: der zweite Klick fügt keinen Punkt hinzu
        this.skipUp = true;
        return;
      }
      if (!this.draft) this.draft = { tool: "wall", pts: [] };
      this.draft.pts.push(p);
      if (this.draft.pts.length >= AN_MAX_WALL_POINTS) this.finishDraft();
    } else {
      if (this.draft) {
        const start = this.draft.pts[0];
        const d = this.draft;
        this.draft = null;
        this.skipUp = true;
        this.addEdgeOrSeam(d.tool, start, p);
      } else {
        this.draft = { tool: t, pts: [p] };
      }
    }
    this.ui();
    this.request();
  },

  onMove(e) {
    const [lx, ly] = this.local(e);
    this.cursor = anToRef(lx, ly, this.cssW);
    if (this.draft || this.tool === "erase") this.request();
  },

  onUp(e) {
    const dn = this.down;
    this.down = null;
    if (this.skipUp) { this.skipUp = false; return; }
    if (!dn || !this.draft || this.draft.tool === "wall") return;
    // Ziehen: weit genug vom Start losgelassen = zweiter Punkt
    const [lx, ly] = this.local(e);
    if (Math.hypot(lx - dn.x, ly - dn.y) > 14) {
      const d = this.draft;
      this.draft = null;
      this.addEdgeOrSeam(d.tool, d.pts[0], anToRef(lx, ly, this.cssW));
      this.ui();
      this.request();
    }
  },

  // --- Tastatur ---

  onKey(e) {
    if ($("view-ann").hidden) return;
    const t = e.target;
    if (t && /^(INPUT|SELECT|TEXTAREA)$/.test(t.tagName)) return;
    const k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
    if ((e.ctrlKey || e.metaKey) && k === "z") { e.preventDefault(); this.undo(); return; }
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (k === "ArrowLeft" || k === "a") { e.preventDefault(); this.nav(-1); }
    else if (k === "ArrowRight" || k === "d") { e.preventDefault(); this.nav(1); }
    else if (k === "n") { e.preventDefault(); this.nextOpen(); }
    else if (k === "1") this.setTool("wall");
    else if (k === "2") this.setTool("edge");
    else if (k === "3") this.setTool("seam");
    else if (k === "4") this.setTool("erase");
    else if (k === "Enter" && this.draft) { e.preventDefault(); this.finishDraft(); }
    else if (k === "Escape" && this.draft) { this.draft = null; this.ui(); this.request(); }
    else if (k === "Backspace" && this.draft) { e.preventDefault(); this.undo(); }
  },

  // --- Speichern ---

  // Aktuelles Bild sofort an den Pi schicken, falls geändert (blockiert nicht)
  flush() {
    clearTimeout(this.saveTimer);
    if (!this.dirty || this.cur < 0) return;
    const f = this.frames[this.cur];
    this.dirty = false;
    this.queueSave(this.key(f.i), this.run, f.i, anClone(this.ann));
  },

  queueSave(key, run, i, annotation) {
    this.pending++;
    this.updateStatusText();
    // Speichern nacheinander, damit der letzte Stand gewinnt
    this.chain = this.chain.then(async () => {
      try {
        await netApi("/api/annot/item", { run, i, annotation });
        this.failed.delete(key);
      } catch (e) {
        this.failed.set(key, { run, i, annotation, error: e.message });
      } finally {
        this.pending--;
        this.updateStatusText();
      }
    });
  },

  retryFailed() {
    const items = [...this.failed.entries()];
    this.failed.clear();
    for (const [key, it] of items) this.queueSave(key, it.run, it.i, it.annotation);
  },

  updateStatusText() {
    if (this.failed.size > 0) {
      const first = this.failed.values().next().value;
      this.status(`Nicht gespeichert: ${first.error}`, true);
    } else if (this.pending > 0 || this.dirty) {
      this.status("speichert …");
    } else if (this.loaded) {
      this.status("gespeichert");
    }
    this.els.retry.hidden = this.failed.size === 0;
  },

  status(text, err = false) {
    this.els.status.textContent = text;
    this.els.status.classList.toggle("an-err", err);
    this.els.status.classList.toggle("muted", !err);
  },

  // --- Oberfläche ---

  ui() {
    const E = this.els;
    const ok = this.editable();
    for (const [id, b] of Object.entries(E.tools)) {
      b.setAttribute("aria-pressed", String(id === this.tool));
      b.disabled = !ok;
    }
    E.finish.hidden = !(this.draft && this.draft.tool === "wall");
    E.finish.disabled = !(this.draft && this.draft.pts.length >= 2);
    E.undo.disabled = !ok || (this.history.length === 0 && !this.draft);
    E.discard.disabled = !ok || (!anNonEmpty(this.ann) && !this.draft);
    for (const [tag, c] of Object.entries(E.tags)) {
      c.checked = this.ann.tags.includes(tag);
      c.disabled = !ok;
    }
    E.prev.disabled = this.cur < 0;
    E.next.disabled = this.cur < 0;
    E.nextOpen.disabled = this.cur < 0;
    E.canvas.className = this.tool === "erase" ? "an-erase" : "an-cross";
    const n = this.frames.length;
    const done = this.frames.reduce((s, f) => s + (f.done ? 1 : 0), 0);
    E.progress.textContent = n ? `${done} von ${n} eingezeichnet` : "–";
    if (this.cur >= 0) {
      const f = this.frames[this.cur];
      const parts = [`Lauf ${this.run}`, `Bild ${f.i} (${this.cur + 1} von ${n})`];
      if (f.ct !== undefined && f.ct !== null) parts.push(`Zeit ${typeof f.ct === "number" ? f.ct.toFixed(2) : f.ct}`);
      if (f.action) parts.push(`Aktion ${f.action}`);
      E.info.textContent = parts.join(" · ");
    } else {
      E.info.textContent = "";
    }
  },

  // --- Zeichnen ---

  resize() {
    const E = this.els;
    if (!E.wrap) return;
    const availW = E.wrap.clientWidth;
    if (availW === 0) return;       // Ansicht gerade versteckt
    const availH = Math.max(240, window.innerHeight - 300);
    const w = Math.floor(Math.max(240, Math.min(availW, availH * 4 / 3)));
    const h = Math.round(w * 3 / 4);
    const dpr = window.devicePixelRatio || 1;
    this.cssW = w;
    this.cssH = h;
    E.canvas.width = Math.round(w * dpr);
    E.canvas.height = Math.round(h * dpr);
    E.canvas.style.width = w + "px";
    E.canvas.style.height = h + "px";
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.request();
  },

  request() {
    if (this.drawQueued) return;
    this.drawQueued = true;
    requestAnimationFrame(() => { this.drawQueued = false; this.draw(); });
  },

  readColors() {
    const css = getComputedStyle(document.documentElement);
    const v = (n) => css.getPropertyValue(n).trim();
    this.colors = { wall: v("--an-wall"), edge: v("--an-edge"), seam: v("--an-seam"), bg: v("--unknown"), ink: v("--muted") };
  },

  // Linie mit dunklem Saum, damit sie auf hellen und dunklen Bildern lesbar bleibt
  stroke(c, pts, color, width, dash) {
    c.lineJoin = "round";
    c.lineCap = "round";
    c.beginPath();
    c.moveTo(pts[0][0], pts[0][1]);
    for (let k = 1; k < pts.length; k++) c.lineTo(pts[k][0], pts[k][1]);
    c.setLineDash(dash || []);
    c.strokeStyle = "rgba(0,0,0,0.6)";
    c.lineWidth = width + 2.5;
    c.stroke();
    c.strokeStyle = color;
    c.lineWidth = width;
    c.stroke();
    c.setLineDash([]);
  },

  dots(c, pts, color) {
    for (const [x, y] of pts) {
      c.beginPath();
      c.arc(x, y, 3.2, 0, Math.PI * 2);
      c.fillStyle = color;
      c.fill();
      c.strokeStyle = "rgba(0,0,0,0.6)";
      c.lineWidth = 1;
      c.stroke();
    }
  },

  draw() {
    const c = this.ctx, W = this.cssW, H = this.cssH;
    if (!c || W === 0) return;
    if (!this.colors) this.readColors();
    const col = this.colors;
    c.clearRect(0, 0, W, H);
    const img = this.img;
    if (this.cur >= 0 && img && img.complete && img.naturalWidth > 0) {
      c.drawImage(img, 0, 0, W, H);
    } else {
      c.fillStyle = col.bg;
      c.fillRect(0, 0, W, H);
      c.fillStyle = col.ink;
      c.font = "14px system-ui, sans-serif";
      c.textAlign = "center";
      c.fillText(this.cur >= 0 ? "Lade Bild …" : "Kein Bild", W / 2, H / 2);
    }
    if (this.cur < 0) return;
    const s = W / AN_W;
    const P = (p) => [p[0] * s, p[1] * s];
    const hot = this.tool === "erase" && this.cursor && this.editable()
      ? anHit(this.ann, this.cursor[0], this.cursor[1], 14 * AN_W / W) : null;
    const isHot = (kind, i) => hot && hot.kind === kind && hot.index === i;

    this.ann.walls.forEach((w, i) => {
      const pts = w.map(P);
      this.stroke(c, pts, isHot("walls", i) ? "#ffffff" : col.wall, isHot("walls", i) ? 4 : 2.5);
      this.dots(c, pts, col.wall);
    });
    this.ann.edges.forEach((e, i) => {
      const pts = [P([e.x, e.y0]), P([anEdgeEnd(e), e.y1])];
      this.stroke(c, pts, isHot("edges", i) ? "#ffffff" : col.edge, isHot("edges", i) ? 4 : 2.5);
      this.dots(c, pts, col.edge);
    });
    this.ann.seams.forEach((sm, i) => {
      const pts = sm.map(P);
      this.stroke(c, pts, isHot("seams", i) ? "#ffffff" : col.seam, isHot("seams", i) ? 4 : 2.5);
      this.dots(c, pts, col.seam);
    });

    const d = this.draft;
    if (d) {
      const color = d.tool === "wall" ? col.wall : d.tool === "edge" ? col.edge : col.seam;
      const pts = d.pts.map(P);
      this.dots(c, pts, color);
      if (this.cursor) {
        this.stroke(c, [...pts, P(this.cursor)], color, 2, [6, 4]);
      } else if (pts.length > 1) {
        this.stroke(c, pts, color, 2, [6, 4]);
      }
    }
  },
};
