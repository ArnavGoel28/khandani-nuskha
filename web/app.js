// Khandani Nuskha: the browser does the heavy lifting (frames, colours) so the server stays tiny.
// The page is a diary: content is laid out onto fixed pages that turn, never scroll.
const API = window.NUSKHA_API.replace(/\/$/, "");
const MAX_FRAMES = 40;           // matches the server cap
const $ = (s) => document.querySelector(s);
const video = $("#video"), book = $("#book"), cover = $("#cover");
const intro = [...$("#intro-src").children];   // first-page blocks, moved onto pages at layout time
let leaves = [cover], cur = 0, entries = [], chapterStart = {};
const live = new Set();          // recipes whose video is open in this tab, so "hear her" can play

// ---------- saved recipes: IndexedDB keeps them, frames included, on this device ----------
const db = new Promise((res, rej) => {
  const r = indexedDB.open("nuskha", 1);
  r.onupgradeneeded = () => r.result.createObjectStore("recipes", { keyPath: "id" });
  r.onsuccess = () => res(r.result);
  r.onerror = () => rej(r.error);
});
async function store(mode, fn) {
  const t = (await db).transaction("recipes", mode);
  const q = fn(t.objectStore("recipes"));
  return new Promise((res, rej) => { t.oncomplete = () => res(q.result); t.onerror = () => rej(t.error); });
}
const saveEntry = (e) => store("readwrite", (s) => s.put(e));
const loadEntries = async () => (await store("readonly", (s) => s.getAll())).sort((a, b) => a.saved - b.saved);

// ---------- the book ----------
function layout() {
  leaves.slice(1).forEach((l) => l.remove());
  leaves = [cover]; chapterStart = {};
  const chapters = [["intro", intro], ["contents", contentsBlocks()], ...entries.map((e) => [e.id, recipeBlocks(e)])];
  for (const [id, blocks] of chapters) { chapterStart[id] = leaves.length; paginate(blocks); }
  book.querySelectorAll(".toc").forEach((b) => { b.querySelector(".pg").textContent = chapterStart[b.dataset.id]; });
  leaves.forEach((l, i) => { l.style.zIndex = leaves.length - i; const f = l.querySelector(".folio"); if (f) f.textContent = `— ${i} —`; });
  Flip.clear();
  show(cur, { instant: true });          // re-laid pages snap into place; only real turns animate
}

function newPage() {
  const p = document.createElement("section");
  const i = leaves.length;    // stains are part of the page, so they travel with it when it turns
  p.className = "leaf page" + (i === 1 ? " first" : "") + (i % 3 === 1 ? " haldi" : i % 3 === 0 ? " thumb" : "");
  p.innerHTML = '<div class="content"></div><p class="folio"></p>';
  book.append(p); leaves.push(p);
  return p.firstChild;
}

// Fill a page block by block; whatever doesn't fit starts the next page. Each chapter starts a fresh page.
function paginate(blocks) {
  let c = newPage();
  for (const b of blocks) {
    c.append(b);
    if (c.scrollHeight > c.clientHeight + 1 && c.children.length > 1) {
      b.remove();
      const head = c.lastElementChild;   // never leave a heading alone at the foot of a page
      const carry = /^H[12]$/.test(head.tagName) && c.children.length > 1 ? head : null;
      c = newPage();
      if (carry) c.append(carry);
      c.append(b);
    }
  }
}

// One page: it curls over under spring physics. Several: they go over together as a fanned stack.
// opts: instant (no animation), v (page speed when a drag lets go), light (fast taps: skip the curl).
// Returns a promise that settles when the pages have landed.
function show(i, opts = {}) {
  const from = cur;
  cur = Math.max(0, Math.min(i, leaves.length - 1));
  const moving = leaves.filter((l, j) => (j < cur) !== (l.dataset.turned === "1"));
  if (cur < from) moving.reverse();                    // going back: nearest page returns first
  const items = moving.map((l) => ({ leaf: l, to: leaves.indexOf(l) < cur ? 1 : 0 }));
  items.forEach(({ leaf, to }) => { leaf.dataset.turned = to ? "1" : ""; });
  leaves.forEach((l, j) => { l.inert = j !== cur; });
  $("#prev").disabled = cur === 0;
  $("#next").disabled = cur === leaves.length - 1;
  $("#pageno").textContent = cur ? `page ${cur} of ${leaves.length - 1}` : "";
  const inRecipe = cur > chapterStart.contents;
  $("#ribbon").hidden = $("#to-contents").hidden = !inRecipe;
  const page = leaves[cur];
  setTimeout(() => page.classList.add("bloom"), 700);   // her photos come back to colour as the page opens

  if (opts.instant) { items.forEach(({ leaf, to }) => Flip.set(leaf, to)); return Promise.resolve(); }
  if (items.length > 1 || (opts.light && items.length)) {
    const total = items.length > 1 ? 0.9 : 0.5;         // under a second, however thick the diary gets
    // A long jump draws only the 6 pages that leave and the 6 that arrive; the ones between
    // change side out of sight, so the time and the work stay the same at any distance.
    const hidden = items.length > 12 ? items.splice(6, items.length - 12) : [];
    hidden.forEach(({ leaf, to }) => { Flip.set(leaf, to); leaf.style.visibility = "hidden"; });
    Music.riffle(total, items.length);
    return Flip.bundle(items, total).then(() => hidden.forEach(({ leaf }) => { leaf.style.visibility = ""; }));
  }
  if (!items.length) return Promise.resolve();
  const { leaf, to } = items[0];
  return new Promise((done) => Flip.turn(leaf, book, {
    to, v: opts.v,
    pull: opts.v !== undefined ? 0 : 0.36,             // after a drag the hand has already let go
    onStart: () => Music.flip(1), onDone: done,
  }));
}

// Taps and clicks one page at a time. Tapping faster than a curl can finish would stack up
// curling pages (heavy, and it hangs on slow phones), so quick taps get the light flat turn.
let lastStep = 0;
function step(d) {
  const now = performance.now(), fast = now - lastStep < 350 || Flip.busy();
  lastStep = now;
  show(cur + d, { light: fast });
}

const toContents = () => show(chapterStart.contents);
$("#ribbon").addEventListener("click", toContents);
$("#to-contents").addEventListener("click", toContents);
$("#prev").addEventListener("click", () => step(-1));
$("#next").addEventListener("click", () => step(1));
document.addEventListener("keydown", (e) => {
  if (e.target.matches("input, textarea, video")) return;
  if (e.key === "ArrowRight") step(1);
  if (e.key === "ArrowLeft") step(-1);
  if (e.key === "Home" && cur > 1) toContents();
});

// ---------- gestures: the page follows your finger or trackpad, then the spring takes over at your speed ----------
let drag = null;   // { dx, p, dir, leaf, samples: [[ms, dx]] }
function dragMove(dx) {
  const now = performance.now();
  drag.dx = dx;
  drag.samples.push([now, dx]);
  drag.samples = drag.samples.filter(([t]) => now - t < 100);
  if (drag.leaf === undefined) {
    if (Math.abs(dx) < 8) return;                     // not a swipe yet: could still be a click
    drag.dir = dx < 0 ? 1 : -1;
    drag.leaf = drag.dir > 0 ? (cur < leaves.length - 1 ? leaves[cur] : null) : (cur > 0 ? leaves[cur - 1] : null);
    if (drag.leaf) { book.classList.add("dragging"); Music.flip(0.5); }
  }
  if (!drag.leaf) return;                             // first or last page: nothing to turn
  drag.p = Math.min(1, Math.max(0, (drag.dir > 0 ? -dx : dx) / book.clientWidth));
  Flip.hold(drag.leaf, book, drag.dir > 0 ? drag.p : 1 - drag.p);
}
function dragEnd() {
  const d = drag; drag = null;
  book.classList.remove("dragging");
  if (d && d.leaf === undefined && d.x0 != null) {   // a tap, not a swipe: right half turns forward, left half back
    const r = book.getBoundingClientRect();
    return step(d.x0 > r.left + r.width / 2 ? 1 : -1);
  }
  if (!d || !d.leaf) return;
  const [a, b] = [d.samples[0], d.samples.at(-1)];
  const v = a && b[0] > a[0] ? ((b[1] - a[1]) / (b[0] - a[0])) * -d.dir : 0;   // px/ms in the turning direction
  const commit = d.p > 0.4 || (v > 0.3 && d.p > 0.06);                         // far enough, or flicked
  const vp = (d.dir * v * 1000) / book.clientWidth;                            // the same speed, in pages per second
  if (commit) show(cur + d.dir, { v: vp });
  else Flip.turn(d.leaf, book, { to: d.dir > 0 ? 0 : 1, v: vp, pull: 0 });    // springs back where it came from
}

book.addEventListener("pointerdown", (e) => {
  if (e.button !== 0 || e.target.closest("button, input, label, video")) return;
  drag = { dx: 0, p: 0, samples: [], x0: e.clientX };
  book.setPointerCapture(e.pointerId);
});
book.addEventListener("pointermove", (e) => drag?.x0 != null && dragMove(e.clientX - drag.x0));
book.addEventListener("pointerup", dragEnd);
book.addEventListener("pointercancel", dragEnd);

// Two-finger trackpad swipe arrives as horizontal wheel events; the page tracks it,
// and settles once the fingers (and the trackpad's momentum) stop.
let wheelT;
addEventListener("wheel", (e) => {
  if (Math.abs(e.deltaX) <= Math.abs(e.deltaY)) return;
  e.preventDefault();
  if (!drag) drag = { dx: 0, p: 0, samples: [] };
  if (drag.x0 != null) return;                        // a pointer drag is already in charge
  dragMove(drag.dx - e.deltaX);
  clearTimeout(wheelT);
  wheelT = setTimeout(dragEnd, 140);
}, { passive: false });
let resizeT;
addEventListener("resize", () => { clearTimeout(resizeT); resizeT = setTimeout(layout, 250); });

// Opening the diary is also the click browsers require before any sound can play.
let opened = false;
$("#open").addEventListener("click", () => { show(1); if (!opened) setMusic(true); opened = true; });
$("#music").addEventListener("click", () => setMusic(!Music.playing));
function setMusic(on) {
  on ? Music.start() : Music.stop();
  $("#music").setAttribute("aria-pressed", on);
  $("#music").textContent = on ? "♪ on" : "♪ off";
}
video.addEventListener("play", () => Music.duck(true));
video.addEventListener("pause", () => Music.duck(false));
$("#close-player").addEventListener("click", () => { video.pause(); $("#player").hidden = true; });

// ---------- making a recipe ----------
$("#file").addEventListener("change", (e) => e.target.files[0] && run(e.target.files[0]));

async function run(file) {
  const t0 = performance.now();
  show(chapterStart.intro);
  try {
    stage("Opening the video…");
    video.src = URL.createObjectURL(file);
    await once(video, "loadedmetadata");

    stage("Uploading straight to S3…");
    const job = await api("POST", "/jobs");
    const form = new FormData();
    Object.entries(job.upload.fields).forEach(([k, v]) => form.append(k, v));
    form.append("Content-Type", file.type || "video/mp4");
    form.append("file", file);
    const up = await fetch(job.upload.url, { method: "POST", body: form }).catch(() => null);
    if (!up || !up.ok) throw new Error("the upload didn't go through" + (up ? ` (${up.status})` : ""));

    stage("Listening to her…");
    await api("POST", `/jobs/${job.id}/transcribe`, { duration: video.duration });
    let st;
    do {
      await sleep(4000);
      st = await api("GET", `/jobs/${job.id}`);
      if (st.status === "failed") throw new Error("Transcription failed: " + (st.reason || ""));
    } while (st.status !== "ready");

    stage(`Found ${st.cues.length} andaaz moments. Looking closely…`);
    const { frames, colours, shots } = await capture(st.cues);

    stage("Writing it down…");
    const recipe = await api("POST", `/jobs/${job.id}/look`, { frames, colours });
    recipe.metrics.total_s = Math.round((performance.now() - t0) / 1000);
    live.add(job.id);
    await saveEntry({ id: job.id, saved: Date.now(), recipe, shots });
    entries = [...SAMPLES, ...await loadEntries()];
    stage("Written down. Turn the page →");
    layout();
    show(chapterStart[job.id]);
  } catch (err) {
    stage("Something went wrong: " + err.message, true);
  }
}

// Grab frames only at the moments her words point to. State cues also get a colour reading.
async function capture(cues) {
  const frames = {}, colours = {}, shots = {};
  let budget = MAX_FRAMES;
  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  for (const [i, cue] of cues.entries()) {
    const times = cue.frames.slice(0, Math.max(0, Math.min(cue.frames.length, budget)));
    budget -= times.length;
    for (const t of times) {
      video.currentTime = t;
      await once(video, "seeked");
      const w = Math.min(640, video.videoWidth), h = Math.round(w * video.videoHeight / video.videoWidth);
      canvas.width = w; canvas.height = h;
      ctx.drawImage(video, 0, 0, w, h);
      const jpg = canvas.toDataURL("image/jpeg", 0.7);
      (frames[i] ||= []).push(jpg.split(",")[1]);
      (shots[i] ||= []).push(jpg);
      if (cue.kind === "state") (colours[i] ||= []).push(centreColour(ctx, w, h));
    }
  }
  return { frames, colours, shots };
}

// Average colour of the middle of the frame: where the pan usually is.
function centreColour(ctx, w, h) {
  const { data } = ctx.getImageData(w * 0.3, h * 0.3, w * 0.4, h * 0.4);
  const sum = [0, 0, 0];
  for (let p = 0; p < data.length; p += 16) { sum[0] += data[p]; sum[1] += data[p + 1]; sum[2] += data[p + 2]; }
  const n = data.length / 16;
  return sum.map((v) => Math.round(v / n));
}

// ---------- what goes on the pages ----------
function contentsBlocks() {
  const head = html(`<h2>इस डायरी में · In this diary</h2>`);
  if (!entries.length) return [head, html(`<p class="lede">No recipes yet. Choose a cooking video on the first page to write the first one.</p>`)];
  return [head, ...entries.map((e) => {
    const b = html(`<button class="toc" data-id="${e.id}"><span>${esc(e.recipe.title || "Her recipe")}${e.sample ? ' <small class="tag">sample</small>' : ""}</span><span class="dots"></span><span class="pg"></span></button>`);
    b.addEventListener("click", () => show(chapterStart[e.id]));
    return b;
  })];
}

function recipeBlocks({ id, recipe: r, shots = {}, sample }) {
  const hearBtn = (t, label) => (live.has(id) && t != null ? `<button class="hear" data-t="${t}">▶ ${label}</button>` : "");
  const facts = r.facts || [], m = r.metrics || {}, problems = r.problems || [];
  const blocks = [
    html(`<h1>${esc(r.title || "Her recipe")}</h1>`),
    html(sample
      ? `<p class="by sample-note">sample recipe · made-up data to show how the diary works</p>`
      : `<p class="by">written down from her video · ${fmt(r.duration || 0)} of cooking</p>`),
    html(`<h2>What goes in</h2>`),
    ...(r.ingredients || []).map((g) => html(`<p class="ing"><span class="name">${esc(g.name)}</span> — <span class="amt">${esc(g.amount || "")}</span> ${badge(g)} ${hearBtn(g.t, "hear her")}</p>`)),
    html(`<h2>How she does it</h2>`),
    ...(r.steps || []).map((s, n) => {
      const f = s.cue == null ? null : facts[s.cue];
      return html(`<div class="step"><p><span class="num">${n + 1}.</span>${esc(s.text)} ${hearBtn(s.t, fmt(s.t))}</p>${f ? factHtml(f, shots[s.cue]) : ""}</div>`);
    }),
    html(`<footer class="metrics"><p>${m.frames_sent ?? "?"} frames looked at, not ${Math.round(r.duration || 0)} seconds of video ·
      ${m.calls ?? "?"} model calls · ${(m.inputTokens || 0) + (m.outputTokens || 0)} tokens · ${m.total_s ?? "?"}s start to finish</p>
      ${problems.length ? `<p class="warn">Checked and flagged: ${problems.map(esc).join("; ")}</p>` : ""}</footer>`),
  ];
  blocks.forEach((b) => b.querySelectorAll(".hear").forEach((btn) => btn.addEventListener("click", () => hear(+btn.dataset.t))));
  return blocks;
}

function factHtml(f, pics = []) {
  const prints = pics.map((src) => `<figure class="print"><img src="${src}" alt="frame from the video"></figure>`).join("");
  const tape = prints ? `<div class="tape">${prints}</div>` : "";
  if (f.kind === "amount") {
    return `${tape}<p>She said <b>${esc(f.said)}</b>. ${f.estimate ? `That's <b>${esc(f.estimate.label)}</b>` : "We couldn't see how much"}
      ${f.seen ? ` — ${esc(f.seen)}` : ""} <i>(estimated from the video, ${esc(f.confidence)} confidence)</i></p>`;
  }
  if (f.kind === "state") {
    const swatch = (f.colours || []).map((c) => `rgb(${c.map(Number).join(",")})`).join(",");
    return `${tape}${(f.colours || []).length > 1 ? `<div class="swatch" style="background:linear-gradient(90deg,${swatch})"><span>stop at this colour →</span></div>` : ""}
      <p>She said <b>${esc(f.said)}</b>${f.done_sign ? `: wait until ${esc(f.done_sign)}` : ""}.</p>`;
  }
  return `<p>She said <b>${esc(f.said)}</b>: this one is up to you.</p>`;
}

function badge(g) {
  const map = { said: ["heard", "she said it"], estimated: ["est", "estimated from the video"],
                unknown: ["?", "she didn't say: judge it yourself"], unverified: ["!", "couldn't verify this number"] };
  const [cls, title] = map[g.source] || map.unknown;
  return `<span class="badge ${cls}" title="${title}">${title}</span>`;
}

// ---------- small helpers ----------
function hear(t) {
  $("#player").hidden = false;
  video.currentTime = Math.max(0, t - 1); video.play();
  clearTimeout(hear.t); hear.t = setTimeout(() => video.pause(), 6000);
}
function stage(msg, bad) { const s = $("#stage"); s.textContent = msg; s.classList.toggle("bad", !!bad); }
async function api(method, path, body) {
  let r;
  try {
    r = await fetch(API + path, { method, headers: { "content-type": "application/json" }, body: body && JSON.stringify(body) });
  } catch {  // the browser only says "Failed to fetch": say what it means
    throw new Error("can't reach the Khandani Nuskha server. If you're running this page locally, the backend only works once it's deployed to AWS.");
  }
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || r.status);
  return j;
}
function html(s) { const t = document.createElement("template"); t.innerHTML = s.trim(); return t.content.firstElementChild; }
const once = (el, ev) => new Promise((res, rej) => { el.addEventListener(ev, res, { once: true }); el.addEventListener("error", () => rej(new Error("can't read this video")), { once: true }); });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const fmt = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// Wait for the handwriting font, or pages get measured in the wrong font and overflow.
(async () => {
  await document.fonts.ready;
  entries = [...SAMPLES, ...await loadEntries().catch(() => [])];
  layout();
})();
