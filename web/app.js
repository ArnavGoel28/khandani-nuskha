// Khandani Nuskha: the browser does the heavy lifting (frames, colours) so the server stays tiny.
// The page is a diary: content is laid out onto fixed pages that turn, never scroll.
const API = window.NUSKHA_API.replace(/\/$/, "");
const MAX_FRAMES = 40;           // matches the server cap
const FRAME_BYTES = 3_600_000;   // cue frames; the finale candidates add about 0.3 MB
const FINALE_FRAMES = 8;
const PART_S = 100, OVERLAP_S = 2, LAST_EXTRA_S = 10;   // matches the server: sound goes up in parts   // all frames together, as base64: well under Lambda's 6 MB request limit
const $ = (s) => document.querySelector(s);
const video = $("#video"), book = $("#book"), cover = $("#cover");
const intro = [...$("#intro-src").children];   // first-page blocks, moved onto pages at layout time
let leaves = [cover], cur = 0, entries = [], chapterStart = {};
const live = new Set();          // recipes whose video is open in this tab, so "hear her" can play
// Dadi-ji tells each step, in one of 6 poses: random per step, but the same one each time the page is drawn.
const dadi = (key) => {
  let h = 0;
  for (const c of key) h = (h * 31 + c.charCodeAt(0)) | 0;
  const k = (Math.abs(h) % 6) + 1;            // pose 2 holds a book with writing on it: never mirrored
  return `<img class="dadi${k === 2 ? " keep" : ""}" src="dadi/dadi${k}.webp" alt="" width="229" height="300">`;
};
const seen = {};                 // recipe id -> steps already on the page; a new one writes itself in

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
// Out of this diary, and off the server too (it would go there by itself within a month anyway).
async function removeEntry(id) {
  await store("readwrite", (s) => s.delete(id));
  live.delete(id);
  if (Auth.signedIn) api("DELETE", `/jobs/${id}`).catch(() => {});   // a week on, the server no longer knows it was yours
  entries = [...SAMPLES, ...await loadEntries()];
  layout();
}
// The same video file, whatever it is called: its size and the first megabyte.
async function fingerprint(file) {
  const hash = await crypto.subtle.digest("SHA-256", await file.slice(0, 1 << 20).arrayBuffer());
  return `${file.size}:${[...new Uint8Array(hash)].slice(0, 8).map((b) => b.toString(16).padStart(2, "0")).join("")}`;
}

// ---------- the book ----------
function layout() {
  // A recipe still being written gets new pages; keep the reader on the step they were reading.
  const anchor = leaves[cur]?.querySelector("[data-anchor]")?.dataset.anchor;
  leaves.slice(1).forEach((l) => l.remove());
  leaves = [cover]; chapterStart = {};
  const chapters = [["intro", intro], ["contents", contentsBlocks()], ...entries.map((e) => [e.id, recipeBlocks(e)])];
  for (const [id, blocks] of chapters) { chapterStart[id] = leaves.length; paginate(blocks); }
  const kept = anchor ? leaves.findIndex((l) => l.querySelector(`[data-anchor="${CSS.escape(anchor)}"]`)) : -1;
  if (kept > 0) cur = kept;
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
let replacing = null;              // the recipe a new video is about to replace, chosen in the index
$("#file").addEventListener("change", (e) => { const r = replacing; replacing = null; e.target.files[0] && run(e.target.files[0], r); });
$("#file").addEventListener("cancel", () => { replacing = null; });

async function run(file, replaceId = null) {
  const t0 = performance.now();
  show(chapterStart.intro);
  $("#file").value = "";                               // choosing the same file again still works
  try {
    if (!Auth.signedIn) throw new Error("sign in first");
    const fp = await fingerprint(file);
    const same = entries.find((e) => e.video === fp && !e.sample);
    const old = entries.find((e) => e.id === replaceId) || same;
    if (same && !replaceId && !confirm(`"${same.recipe.title}" is already in your diary from this video.\nWrite it again and replace it?`))
      return stage("Your diary is as it was.");
    stage("Opening the video…");
    video.src = URL.createObjectURL(file);
    await once(video, "loadedmetadata");
    frameReader = null;
    const frames = openFrames(file).catch((err) => { console.warn("no WebCodecs for this video", err); return null; });
    // The server checks the real length too; this just saves uploading a video it would refuse.
    const left = await api("GET", "/me");
    if (video.duration > left.max_video_minutes * 60) throw new Error(`videos can be at most ${left.max_video_minutes} minutes`);
    if (!left.videos_left || video.duration > left.minutes_left * 60 + 59)
      throw new Error("you've reached today's limit. Try again tomorrow.");

    stage("Taking out the sound…");
    const sounds = await soundParts(file);
    const n = sounds.length;
    stage("Sending only the sound…");
    const job = await api("POST", "/jobs", { parts: n });
    await Promise.all(job.uploads.map(async (u, k) => {
      const form = new FormData();
      Object.entries(u.fields).forEach(([f, v]) => form.append(f, v));
      form.append("Content-Type", "audio/wav");
      form.append("file", sounds[k]);
      const up = await fetch(u.url, { method: "POST", body: form }).catch(() => null);
      if (!up || !up.ok) throw new Error("the upload didn't go through" + (up ? ` (${up.status})` : ""));
    }));

    stage("Listening…");
    await api("POST", `/jobs/${job.id}/transcribe`);
    live.add(job.id);
    frameReader = await frames;
    const finale = await onVideo(() => finaleCandidates(video.duration));
    // A replacement takes the old recipe's place in the index; the old one goes once the new one is whole.
    const entry = { id: job.id, saved: old ? old.saved - 1 : Date.now(), video: fp, recipe: null, shots: {}, stepPics: {}, finalShot: null };

    // Parts are transcribed side by side; each part's moments are photographed and measured as it lands.
    let looked = 0;
    const part = async (k) => {
      let st;
      do {
        await sleep(2500);
        st = await api("GET", `/jobs/${job.id}/parts/${k}`);
        if (st.status === "failed") throw new Error("Transcription failed: " + (st.reason || ""));
      } while (st.status !== "ready");
      const { frames, colours, shots } = await onVideo(() => capture(st.cues, Math.ceil(MAX_FRAMES / n)));
      Object.assign(entry.shots, shots);
      await api("POST", `/jobs/${job.id}/parts/${k}/look`, { frames, colours });
      stage(`Looked closely at ${++looked} of ${n} parts of the video…`);
    };
    await Promise.all([...Array(n).keys()].map(part));

    // Then the whole recipe is written in one go, so every step knows what came before it.
    // Steps show the moment each one is whole, while the rest is still being written.
    stage("Dadi-ji is writing it down…");
    let final = null;
    const writing = api("POST", `/jobs/${job.id}/write`, { finale: finale.map((j) => j.split(",")[1]) })
      .then((r) => { final = r; });
    const shown = async (r) => {
      entry.recipe = r;
      await onVideo(() => stepPhotos(entry));
      await saveEntry(entry);
      const first = !entries.some((e) => e.id === job.id);
      entries = [...SAMPLES, ...await loadEntries()];
      layout();
      if (first) show(chapterStart[job.id]);
    };
    let steps = -1, ings = -1;
    while (!final) {
      await Promise.race([writing, sleep(700)]);
      const r = final || await api("GET", `/jobs/${job.id}/draft`);
      if (r.title && (final || r.steps.length !== steps || r.ingredients.length !== ings)) {
        steps = r.steps.length; ings = r.ingredients.length;
        if (!final) await shown(r);
      }
    }
    final.metrics.total_s = Math.round((performance.now() - t0) / 1000);
    await shown(final);
    if (old) await removeEntry(old.id);
    stage("Written down. Turn the page →");
    refreshQuota();
  } catch (err) {
    stage("Something went wrong: " + err.message, true);
  }
}

// Grab frames only at the moments her words point to. State cues also get a colour reading.
async function capture(cues, budget = MAX_FRAMES) {
  const frames = {}, colours = {}, shots = {}, wanted = [];
  for (const [i, cue] of cues.entries()) {
    const times = cue.frames.slice(0, Math.max(0, Math.min(cue.frames.length, budget)));
    budget -= times.length;
    for (const t of times) wanted.push([i, cue, t]);
  }
  // 512 px is plenty to judge a ladle or a colour, and Nova charges for images by size
  const got = await grab(wanted.map((w) => w[2]), 512, 0.65, true);
  let bytes = 0;
  wanted.forEach(([i, cue], n) => {
    const b64 = got[n].jpg.split(",")[1];
    if (bytes + b64.length > FRAME_BYTES) return;
    bytes += b64.length;
    (frames[i] ||= []).push(b64);
    (shots[cue.start] ||= []).push(got[n].jpg);       // keyed by time: cue numbers restart in every part
    if (cue.kind === "state") (colours[i] ||= []).push(got[n].colour);
  });
  return { frames, colours, shots };
}

// The video never leaves this device: Transcribe only needs the sound, as 16 kHz mono WAV
// (about 1.9 MB a minute, a tenth of a 720p video). The server checks this exact format.
async function soundParts(file) {
  let decoded;
  try { decoded = await new AudioContext().decodeAudioData(await file.arrayBuffer()); }
  catch { throw new Error("couldn't read the sound in this video"); }
  const off = new OfflineAudioContext(1, Math.ceil(decoded.duration * 16000), 16000);
  const src = off.createBufferSource();
  src.buffer = decoded; src.connect(off.destination); src.start();
  const pcm = (await off.startRendering()).getChannelData(0);
  // ~100 s parts, each heard 2 s past its end so no word is cut; the last part takes up to 10 s more.
  const n = Math.max(1, Math.ceil((pcm.length / 16000 - LAST_EXTRA_S) / PART_S));
  return [...Array(n).keys()].map((k) =>
    wav(pcm.subarray(k * PART_S * 16000, k === n - 1 ? pcm.length : ((k + 1) * PART_S + OVERLAP_S) * 16000)));
}

function wav(pcm) {
  const v = new DataView(new ArrayBuffer(44 + pcm.length * 2));
  const tag = (at, s) => [...s].forEach((c, i) => v.setUint8(at + i, c.charCodeAt(0)));
  tag(0, "RIFF"); v.setUint32(4, 36 + pcm.length * 2, true); tag(8, "WAVEfmt ");
  v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);      // PCM, mono
  v.setUint32(24, 16000, true); v.setUint32(28, 32000, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
  tag(36, "data"); v.setUint32(40, pcm.length * 2, true);
  pcm.forEach((x, i) => v.setInt16(44 + i * 2, Math.max(-1, Math.min(1, x)) * 0x7fff, true));
  return new Blob([v], { type: "audio/wav" });
}

// One <video> element: parts finish in any order, so their seeks take turns.
let videoBusy = Promise.resolve();
function onVideo(fn) { const p = videoBusy.then(fn); videoBusy = p.catch(() => {}); return p; }

// A hidden tab doesn't draw new video frames: every photo would be the same old frame. Wait until it's seen.
async function whileVisible() {
  if (!document.hidden) return;
  const was = $("#stage").textContent;
  stage("Paused: the photos come from your video on this page, so keep this tab open.");
  await new Promise((r) => document.addEventListener("visibilitychange", function back() {
    if (!document.hidden) { document.removeEventListener("visibilitychange", back); r(); }
  }));
  stage(was);
}

// Photos from the video, at most `width` px wide, with the middle's colour when asked.
// WebCodecs decodes them straight from the file, so it works in a background tab too;
// the <video> player is the fallback (a hidden tab stops drawing its frames, so that one waits).
let frameReader = null;
async function grab(times, width, quality, colour = false) {
  times = times.map((t) => Math.max(0, Math.min(t, video.duration - 0.1)));
  if (frameReader) {
    try { return await frameReader(times, width, quality, colour); }
    catch (err) { console.warn("decoding the video failed; using the player", err); frameReader = null; }
  }
  const out = [];
  for (const t of times) {
    await whileVisible();
    video.currentTime = t;
    await once(video, "seeked");
    out.push(toJpeg(video, video.videoWidth, video.videoHeight, 0, width, quality, colour));
  }
  return out;
}
const still = async (t, width, quality) => (await grab([t], width, quality))[0].jpg;

function toJpeg(src, sw, sh, turn, width, quality, colour) {
  const side = turn % 180 !== 0;                     // phone videos are often stored sideways
  const ow = side ? sh : sw, oh = side ? sw : sh;
  const w = Math.min(width, ow), h = Math.round(w * oh / ow);
  const c = document.createElement("canvas");
  c.width = w; c.height = h;
  const ctx = c.getContext("2d", { willReadFrequently: colour });
  ctx.translate(w / 2, h / 2); ctx.rotate(turn * Math.PI / 180);
  const dw = side ? h : w, dh = side ? w : h;
  ctx.drawImage(src, -dw / 2, -dh / 2, dw, dh);
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  return { jpg: c.toDataURL("image/jpeg", quality), colour: colour ? centreColour(ctx, w, h) : null };
}

// Reads the MP4 once; returns grab's decoder, or null when this browser or video can't use WebCodecs.
async function openFrames(file) {
  if (!("VideoDecoder" in window)) return null;
  const { createFile, MultiBufferStream, Endianness } = await import("./vendor/mp4box/mp4box.all.js");
  const mp4 = createFile();
  // Samples are handed out as the file is fed in, so extraction is switched on as soon as the header is read.
  const all = [];
  let info;
  mp4.onReady = (i) => {
    info = i;
    const v = i.videoTracks[0];
    if (!v) return;
    mp4.onSamples = (_id, _u, got) => { all.push(...got); };
    mp4.setExtractionOptions(v.id, null, { nbSamples: v.nb_samples });
    mp4.start();
  };
  const buf = await file.arrayBuffer();
  buf.fileStart = 0;
  mp4.appendBuffer(buf);
  mp4.flush();
  const track = info?.videoTracks[0];
  if (!track) return null;
  const entry = mp4.getTrackById(track.id).mdia.minf.stbl.stsd.entries[0];
  const box = entry.avcC || entry.hvcC || entry.vpcC || entry.av1C;
  let description;
  if (box) {
    const s = new MultiBufferStream();
    s.endianness = Endianness.BIG_ENDIAN;
    box.write(s);
    description = new Uint8Array(s.buffer, 8);       // without the box's own 8-byte header
  }
  const config = { codec: track.codec, codedWidth: track.video.width, codedHeight: track.video.height, description };
  if (!(await VideoDecoder.isConfigSupported(config)).supported) return null;
  if (all.length < track.nb_samples) throw new Error(`read ${all.length} of ${track.nb_samples} frames`);
  const samples = all;
  const m = track.matrix || [];
  const turn = ((Math.round(Math.atan2(m[1] || 0, m[0] || 1) * 180 / Math.PI / 90) * 90) + 360) % 360;
  const index = new Map(samples.map((s, i) => [s, i]));
  const byTime = [...samples].sort((a, b) => a.cts - b.cts);
  const us = (s) => Math.round(s.cts * 1e6 / s.timescale);

  return async (times, width, quality, colour) => {
    // For each time: the frame on screen then, and the key frame its decoding has to start from.
    const plan = times.map((t) => {
      let target = byTime[0];
      for (const s of byTime) { if (s.cts / s.timescale <= t) target = s; else break; }
      let k = index.get(target);
      while (k > 0 && !samples[k].is_sync) k--;
      return { target, k };
    });
    const groups = new Map();                        // times sharing a key frame are decoded together
    plan.forEach((p, n) => { if (!groups.has(p.k)) groups.set(p.k, []); groups.get(p.k).push(n); });
    const out = [];
    for (const [k, ns] of groups) {
      const want = new Set(ns.map((n) => us(plan[n].target))), got = new Map();
      let failed = null;
      const dec = new VideoDecoder({
        output: (f) => { if (want.has(f.timestamp) && !got.has(f.timestamp)) got.set(f.timestamp, f); else f.close(); },
        error: (e) => { failed = e; },
      });
      dec.configure(config);
      const end = Math.max(...ns.map((n) => index.get(plan[n].target)));
      for (let i = k; i <= end; i++)
        dec.decode(new EncodedVideoChunk({ type: samples[i].is_sync ? "key" : "delta", timestamp: us(samples[i]), data: samples[i].data }));
      await dec.flush().catch((e) => { failed ||= e; });
      if (dec.state !== "closed") dec.close();
      try {
        if (failed) throw failed;
        for (const n of ns) {
          const f = got.get(us(plan[n].target));
          if (!f) throw new Error("a frame didn't come out of the decoder");
          out[n] = toJpeg(f, f.displayWidth, f.displayHeight, turn, width, quality, colour);
        }
      } finally { got.forEach((f) => f.close()); }
    }
    return out;
  };
}

// Candidates for the finished dish: spread over the last 30% of the video. Nova picks one.
const finaleCandidates = async (duration) =>
  (await grab([...Array(FINALE_FRAMES).keys()].map((k) => duration * (0.7 + 0.29 * k / (FINALE_FRAMES - 1))), 384, 0.6)).map((x) => x.jpg);

// A photo for every step, taken in the browser from the video itself: no upload, no model, no cost.
// Only steps that don't have one yet: a recipe gets new steps as each part is written.
async function stepPhotos(entry) {
  const r = entry.recipe;
  const todo = (r.steps || []).filter((s) => s.t != null && !entry.stepPics[s.t]);
  const pics = await grab(todo.map((s) => s.t + 2), 480, 0.7);
  todo.forEach((s, n) => { entry.stepPics[s.t] = pics[n].jpg; });
  if (r.finale != null && !entry.finalShot) {
    const t = video.duration * (0.7 + 0.29 * r.finale / (FINALE_FRAMES - 1));
    entry.finalShot = await still(t, 960, 0.8);    // the picked frame again, big enough for the closing page
  }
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
    const title = e.recipe.title || "Her recipe";
    const b = html(`<button class="toc" data-id="${e.id}"${e.sample ? "" : ' aria-haspopup="menu"'}><span>${esc(title)}${e.sample ? ' <small class="tag">sample</small>' : ""}</span><span class="dots"></span><span class="pg"></span></button>`);
    b.addEventListener("click", () => { if (!b.dataset.pressed) show(chapterStart[e.id]); delete b.dataset.pressed; });
    if (!e.sample) {
      b.addEventListener("contextmenu", (ev) => { ev.preventDefault(); recipeMenu(e, ev.clientX, ev.clientY, b); });
      let hold;                        // a long press on a phone: iPhones never send contextmenu
      b.addEventListener("touchstart", (ev) => {
        const t = ev.touches[0];
        hold = setTimeout(() => { b.dataset.pressed = "1"; recipeMenu(e, t.clientX, t.clientY, b); }, 550);
      }, { passive: true });
      ["touchend", "touchmove", "touchcancel"].forEach((k) => b.addEventListener(k, () => clearTimeout(hold), { passive: true }));
    }
    return b;
  })];
}

// Right-click or long press on one of your recipes in the index: rename it, write it again from a new video, or remove it.
function recipeMenu(e, x, y, from) {
  document.querySelector(".recipe-menu")?.remove();
  const title = e.recipe.title || "Her recipe";
  const m = html(`<div class="recipe-menu" role="menu" aria-label="${esc(title)}">
    <form class="rename"><input aria-label="Recipe name" value="${esc(title)}" maxlength="80"><button>Save</button></form>
    <button role="menuitem" class="redo">Write it again from a new video</button>
    <button role="menuitem" class="drop">Remove from the diary</button></div>`);
  document.body.append(m);              // not inside the page: a turning page would carry it off
  m.style.left = Math.min(x, innerWidth - m.offsetWidth - 8) + "px";
  m.style.top = Math.min(y, innerHeight - m.offsetHeight - 8) + "px";
  const close = () => { m.remove(); removeEventListener("pointerdown", outside, true); from.focus(); };
  const outside = (ev) => { if (!m.contains(ev.target)) close(); };
  addEventListener("pointerdown", outside, true);
  m.addEventListener("keydown", (ev) => { if (ev.key === "Escape") close(); });
  m.querySelector(".rename").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const name = m.querySelector("input").value.trim();
    close();
    if (!name || name === title) return;
    e.recipe.title = name;
    await saveEntry(e);
    entries = [...SAMPLES, ...await loadEntries()];
    layout();
  });
  m.querySelector(".redo").addEventListener("click", () => { close(); replacing = e.id; $("#file").click(); });
  m.querySelector(".drop").addEventListener("click", () => {
    close();
    if (confirm(`Remove "${title}" from your diary? This can't be undone.`)) removeEntry(e.id);
  });
  m.querySelector("input").focus();
}

function recipeBlocks({ id, recipe: r, shots = {}, stepPics = {}, stepShots = [], finalShot, sample }) {
  const hearBtn = (t, label) => (live.has(id) && t != null ? `<button class="hear" data-t="${t}">▶ ${label}</button>` : "");
  const facts = r.facts || [], m = r.metrics || {}, problems = r.problems || [];
  const writing = !!r.writing;                 // Nova is still writing the rest
  const stepBlocks = () => {
    const out = [], had = (seen[id] ||= new Set()), steps = r.steps || [];
    // Each measured moment sits under a step: the one Nova named, else the step just before it in the video.
    const factOf = new Map();
    steps.forEach((s, n) => { if (s.cue != null && facts[s.cue]) factOf.set(n, facts[s.cue]); });
    const placed = new Set(factOf.values());
    facts.forEach((f) => {
      if (placed.has(f) || f.t == null) return;
      const n = steps.findLastIndex((s) => s.t != null && s.t <= f.t + 1);
      if (n >= 0 && !factOf.has(n)) factOf.set(n, f);
    });
    steps.forEach((s, n) => {
      const f = factOf.get(n) || null;
      const cuePics = f ? shots[f.t] || shots[s.cue] || [] : [];   // older diaries keyed them by cue number
      const pic = stepPics[s.t] || stepShots[n];
      const photo = !cuePics.length && pic                 // the cue's own frames already show this step
        ? `<figure class="print side"><img src="${pic}" alt="step ${n + 1} in the video"></figure>` : "";
      const key = `${n}:${s.text}`, isNew = live.has(id) && !had.has(key);
      had.add(key);
      out.push(html(`<div class="step${isNew ? " fresh" : ""}${n % 2 ? " alt" : ""}" data-anchor="${id}:s:${n}">${photo}<div class="tell">${dadi(`${id}:${n}`)}<p class="bubble"><span class="num">${n + 1}.</span>${esc(s.text)} ${hearBtn(s.t, fmt(s.t))}</p></div>${f ? factHtml(f, cuePics) : ""}</div>`));
    });
    if (writing) out.push(html(`<div class="tell${(r.steps || []).length % 2 ? " alt" : ""}">${dadi(`${id}:writing`)}<p class="bubble writing">dadi-ji is writing the next step</p></div>`));
    return out;
  };
  const blocks = [
    html(`<h1>${esc(r.title || "Her recipe")}</h1>`),
    html(sample
      ? `<p class="by sample-note">sample recipe · made-up data to show how the diary works</p>`
      : `<p class="by">written down from the video · ${fmt(r.duration || 0)} of cooking</p>`),
    html(`<h2>What goes in</h2>`),
    ...(r.ingredients || []).map((g) => html(`<p class="ing" data-anchor="${id}:i:${esc(g.name)}"><span class="name">${esc(g.name)}</span> — <span class="amt">${esc(g.amount || "")}</span> ${badge(g)} ${hearBtn(g.t, "hear her")}</p>`)),
    html(`<h2>How it's done</h2>`),
    ...stepBlocks(),
    ...(finalShot ? [html(`<div class="ready"><h2>Your ${esc(r.title || "dish")} is ready</h2>
      <p>It should look like this:</p>
      <figure class="print final"><img src="${finalShot}" alt="the finished ${esc(r.title || "dish")} in the video"></figure></div>`)] : []),
    ...writing ? [] : [html(`<footer class="metrics"><p>${m.frames_sent ?? "?"} frames looked at, not ${Math.round(r.duration || 0)} seconds of video ·
      ${m.calls ?? "?"} model calls · ${(m.inputTokens || 0) + (m.outputTokens || 0)} tokens · ${m.total_s ?? "?"}s start to finish</p>
      ${problems.length ? `<p class="warn">Checked and flagged: ${problems.map(esc).join("; ")}</p>` : ""}</footer>`)],
  ];
  blocks.forEach((b) => b.querySelectorAll(".hear").forEach((btn) => btn.addEventListener("click", () => hear(+btn.dataset.t))));
  return blocks;
}

function factHtml(f, pics = []) {
  const prints = pics.map((src) => `<figure class="print"><img src="${src}" alt="frame from the video"></figure>`).join("");
  const tape = prints ? `<div class="tape">${prints}</div>` : "";
  if (f.kind === "amount") {
    if (f.caption) return `${tape}<p>The cook said <b>${esc(f.said)}</b>. The video shows <b>${esc(f.caption)}</b>.</p>`;
    return `${tape}<p>The cook said <b>${esc(f.said)}</b>. ${f.estimate ? `That's <b>${esc(f.estimate.label)}</b>` : "We couldn't see how much"}
      ${f.seen ? ` — ${esc(f.seen)}` : ""} <i>(estimated from the video, ${esc(f.confidence)} confidence)</i></p>`;
  }
  if (f.kind === "state") {
    const swatch = (f.colours || []).map((c) => `rgb(${c.map(Number).join(",")})`).join(",");
    return `${tape}${(f.colours || []).length > 1 ? `<div class="swatch" style="background:linear-gradient(90deg,${swatch})"><span>stop at this colour →</span></div>` : ""}
      <p>The cook said <b>${esc(f.said)}</b>${f.done_sign ? `: wait until ${esc(f.done_sign)}` : ""}.</p>`;
  }
  return `<p>The cook said <b>${esc(f.said)}</b>: this one is up to you.</p>`;
}

function badge(g) {
  const map = { said: ["heard", "said in the video"], shown: ["heard", "shown in the video"], estimated: ["est", "estimated from the video"],
                unknown: ["?", "not said: judge it yourself"], unverified: ["!", "couldn't verify this number"] };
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
  const headers = { "content-type": "application/json" };
  const token = await Auth.token();
  if (token) headers.authorization = `Bearer ${token}`;
  let r;
  try {
    r = await fetch(API + path, { method, headers, body: body && JSON.stringify(body) });
  } catch {  // the browser only says "Failed to fetch": say what it means
    throw new Error("can't reach the Khandani Nuskha server. Check your connection and try again.");
  }
  const j = await r.json().catch(() => ({}));
  if (r.status === 401) { Auth.forget(); showAuth(); }
  if (!r.ok) throw new Error(j.error || `the server said ${r.status}`);
  return j;
}
function html(s) { const t = document.createElement("template"); t.innerHTML = s.trim(); return t.content.firstElementChild; }
const once = (el, ev) => new Promise((res, rej) => { el.addEventListener(ev, res, { once: true }); el.addEventListener("error", () => rej(new Error("can't read this video")), { once: true }); });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const fmt = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// ---------- signing in (only needed to make a recipe) ----------
let pendingEmail = "";
function showAuth(state = Auth.signedIn ? "in" : "out") {
  $("#signin").hidden = state !== "out";
  $("#verify").hidden = state !== "verify";
  $("#maker").hidden = state !== "in";
  $("#who").textContent = Auth.email;
  $("#verify-email").textContent = pendingEmail;
  if (state === "in") refreshQuota();
  if (leaves.length > 1) layout();                     // the first page changed height: lay the diary out again
}
async function refreshQuota() {
  try {
    const q = await api("GET", "/me");
    $("#quota").textContent = q.videos_left
      ? `Today you can make ${q.videos_left} more recipe${q.videos_left > 1 ? "s" : ""}, up to ${q.minutes_left} minutes of video (${q.max_video_minutes} min per video).`
      : "You've made today's recipes. Come back tomorrow.";
  } catch { $("#quota").textContent = ""; }
}
async function busy(form, fn) {
  const buttons = form.querySelectorAll("button");
  buttons.forEach((b) => (b.disabled = true));
  stage("");
  try { await fn(); } catch (e) {
    if (e.type === "UserNotConfirmedException") { pendingEmail = $("#email").value.trim(); showAuth("verify"); stage("Confirm your email first: we sent you a code."); }
    else stage(e.message, true);
  } finally { buttons.forEach((b) => (b.disabled = false)); }
}
const creds = () => {
  const email = $("#email").value.trim(), password = $("#password").value;
  if (!/^\S+@\S+\.\S+$/.test(email)) throw new Error("Type your email address.");
  if (password.length < 8) throw new Error("Use a password of at least 8 characters.");
  return [email, password];
};
$("#signin").addEventListener("submit", (e) => {
  e.preventDefault();
  busy(e.target, async () => { await Auth.signIn(...creds()); $("#password").value = ""; showAuth("in"); });
});
$("#signup").addEventListener("click", () => busy($("#signin"), async () => {
  const [email, password] = creds();
  await Auth.signUp(email, password);
  pendingEmail = email;
  showAuth("verify");
}));
$("#verify").addEventListener("submit", (e) => {
  e.preventDefault();
  busy(e.target, async () => {
    await Auth.confirm(pendingEmail, $("#code").value);
    $("#code").value = "";
    if ($("#password").value) { await Auth.signIn(pendingEmail, $("#password").value); $("#password").value = ""; showAuth("in"); }
    else { $("#email").value = pendingEmail; showAuth("out"); stage("Email confirmed. Sign in now."); }
  });
});
$("#resend").addEventListener("click", () => busy($("#verify"), async () => { await Auth.resend(pendingEmail); stage("Sent again. Check your inbox (and spam)."); }));
$("#signout").addEventListener("click", async () => { await Auth.signOut(); showAuth("out"); stage("Signed out."); });

// Wait for the handwriting font, or pages get measured in the wrong font and overflow.
(async () => {
  await document.fonts.ready;
  entries = [...SAMPLES, ...await loadEntries().catch(() => [])];
  showAuth();
  layout();
})();
