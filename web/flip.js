// Physics page turn. While a page moves it is drawn as a chain of thin vertical strips, each a
// child of the one before, so their small rotations add up into a curl that rolls across the page.
// A damped spring moves the page; for button turns the spring's anchor is pulled across like a
// hand at the page edge (slow lift, quick middle, soft landing).
window.Flip = (() => {
  const ZETA = 0.82;                          // damping ratio: settles with ~1% overshoot
  const active = new Map();                   // leaf -> state
  const reduce = matchMedia("(prefers-reduced-motion: reduce)");
  const clamp01 = (x) => Math.max(0, Math.min(1, x));
  const smooth = (x) => { x = clamp01(x); return x * x * (3 - 2 * x); };
  let raf = 0;
  // a phone-sized page curls smoothly with fewer strips, and each strip is a full copy of the page to draw
  const detail = () => (innerWidth < 600 ? 12 : 28);

  // n strips: 28 makes the curl a smooth cylinder; pages fluttering past mid-jump get fewer (cheaper, unseen)
  function build(st, n) {
    const { leaf, book } = st;
    const W = leaf.offsetWidth, H = leaf.offsetHeight, w = W / n;
    const under = document.createElement("div");       // shadow the curl throws on the page beneath
    under.className = "under";
    const root = document.createElement("div");
    root.className = n < detail() ? "rig quick" : "rig";
    under.style.zIndex = root.style.zIndex = leaf.style.zIndex;
    const backClass = leaf.classList.contains("cover") ? "endpaper" : "paper-back";
    const strips = [];
    let parent = root;
    for (let i = 0; i < n; i++) {
      const s = document.createElement("div");
      s.className = "strip";
      s.style.left = `${i ? w : 0}px`;
      s.style.width = `${w + 0.75}px`;                 // a hair of overlap hides the seams
      const front = document.createElement("div");
      front.className = "face";
      const clone = leaf.cloneNode(true);
      clone.removeAttribute("id");
      clone.querySelectorAll("[id]").forEach((e) => e.removeAttribute("id"));
      clone.classList.remove("turned");
      clone.inert = true;
      Object.assign(clone.style, { left: `${-i * w}px`, width: `${W}px`, height: `${H}px`, right: "auto", bottom: "auto", transform: "none", visibility: "visible" });
      const back = document.createElement("div");
      back.className = `face back ${backClass}`;
      back.style.backgroundPosition = `${-(n - 1 - i) * w}px 0`;   // the back is mirrored
      back.style.backgroundSize = `${W}px ${H}px`;
      s.frontShade = shade(); s.backShade = shade();   // kept by reference: the next strip nests inside this one
      front.append(clone, s.frontShade);
      back.append(s.backShade);
      s.append(front, back);
      parent.append(s);
      parent = s;
      strips.push(s);
    }
    book.append(under, root);
    leaf.style.visibility = "hidden";
    Object.assign(st, { root, under, strips, W });
  }
  function shade() { const d = document.createElement("div"); d.className = "shade"; return d; }
  function teardown(st) { st.root?.remove(); st.under?.remove(); st.leaf.style.visibility = ""; }

  // A turned page rolls: a fold line travels from the free edge to the spine. Paper on the spine
  // side of it still lies flat; paper past it has gone over onto its back and lies on top; in
  // between, the sheet curls through a cylinder whose width (b) loosens when the page moves fast.
  function pose(st) {
    const p = clamp01(st.p), n = st.strips.length;
    const b = 0.26 + 0.16 * Math.min(1, Math.abs(st.v) / 3);   // curl width, as a fraction of the page
    const fold = 1 + b / 2 - p * (1 + b);                       // where the curl is centred, 1 = free edge
    let prev = 0;
    st.strips.forEach((s, i) => {
      const th = 180 * smooth(((i + 0.5) / n - fold + b / 2) / b);
      s.style.transform = `rotateY(${(prev - th).toFixed(2)}deg)`;
      const c = Math.cos((th * Math.PI) / 180);       // light from the reader: the curl darkens as it turns away
      s.frontShade.style.opacity = (0.55 * (1 - Math.max(0, c)) ** 1.5).toFixed(3);
      s.backShade.style.opacity = (0.5 * (1 - Math.max(0, -c)) ** 1.5).toFixed(3);
      prev = th;
    });
    st.under.style.transform = `translateX(${(Math.max(0, fold) * st.W).toFixed(1)}px)`;
    st.under.style.opacity = (0.8 * Math.sin(Math.PI * p)).toFixed(3);
    st.root.style.opacity = (1 - smooth((p - 0.86) / 0.14)).toFixed(3);   // fully over: it leaves the book
  }

  function tick(now) {
    raf = 0;
    for (const [leaf, st] of active) {
      if (st.held) { pose(st); continue; }
      if (now < st.startAt) continue;
      if (!st.started) {
        st.started = true; st.last = now;
        if (!st.root) build(st, st.n);                 // built only when its turn starts: a jump never stalls
        st.onStart?.();
      }
      const dt = Math.min(0.1, (now - st.last) / 1000);   // real time even when frames drop, so pages land on schedule
      st.last = now;
      const u = st.pull > 0 ? smooth((now - st.startAt) / (st.pull * 1000)) : 1;
      const anchor = st.from + (st.to - st.from) * u;  // the "hand" moving across
      const steps = Math.ceil(dt / 0.004);
      for (let k = 0; k < steps; k++) {                // semi-implicit Euler, substepped for stability
        const h = dt / steps;
        st.v += (-st.k * (st.p - anchor) - st.c * st.v) * h;
        st.p += st.v * h;
      }
      pose(st);
      // done once what's left can't be seen: a page gone over has faded out; one coming back lies flat
      const gone = st.to === 1 ? st.p > 0.985 : st.p < 0.01 && Math.abs(st.v) < 0.15;
      if (u === 1 && gone) finish(leaf, st);
    }
    if (active.size) raf = requestAnimationFrame(tick);
  }
  const kick = () => { if (!raf) raf = requestAnimationFrame(tick); };

  function finish(leaf, st) { teardown(st); active.delete(leaf); land(leaf, st.to); st.onDone?.(); }
  function land(leaf, to) { leaf.classList.toggle("turned", to > 0.5); }


  // ---------- many pages at once: they go over together as one loose, fanned stack ----------
  // Each page stays a single flat layer (cheap at any tap speed); the slight lag between
  // neighbours is what fans the stack open.
  const fanning = new Map();                  // leaf -> { a0, a1, start, dur, done }
  let fanRaf = 0;
  const easeInOut = (x) => { x = clamp01(x); return x * x * x * (x * (x * 6 - 15) + 10); };   // smootherstep
  const angleOf = (leaf) => {
    const st = active.get(leaf);
    if (st) { const a = -178 * clamp01(st.p); teardown(st); active.delete(leaf); return a; }   // take over a curl mid-way
    const f = fanning.get(leaf);
    if (f) return f.now;
    return leaf.classList.contains("turned") ? -178 : 0;
  };
  function fanTick(now) {
    fanRaf = 0;
    for (const [leaf, f] of fanning) {
      const u = easeInOut((now - f.start) / f.dur);
      f.now = f.a0 + (f.a1 - f.a0) * u;
      leaf.style.transform = `rotateY(${f.now.toFixed(2)}deg)`;
      if (u >= 1) { fanning.delete(leaf); leaf.style.transform = ""; land(leaf, f.a1 < -90); f.done(); }
    }
    if (fanning.size) fanRaf = requestAnimationFrame(fanTick);
  }
  // items: [{ leaf, to }] with the page that should lead first. Resolves when the last one lands.
  // Always about `total` seconds however many pages: the lag between pages shrinks as the stack grows.
  function bundle(items, total = 0.9) {
    if (!items.length) return Promise.resolve();
    const dur = total * 0.72, gap = items.length > 1 ? Math.min(0.045, (total - dur) / (items.length - 1)) : 0;
    const t0 = performance.now();
    return Promise.all(items.map(({ leaf, to }, i) => new Promise((done) => {
      const a0 = angleOf(leaf), a1 = to ? -178 : 0;
      fanning.get(leaf)?.done();                        // a page sent somewhere new: its old trip is over
      if (reduce.matches) { fanning.delete(leaf); leaf.style.transform = ""; land(leaf, to); return done(); }
      fanning.set(leaf, { a0, a1, now: a0, start: t0 + i * gap * 1000, dur: dur * 1000, done });
      if (!fanRaf) fanRaf = requestAnimationFrame(fanTick);
    }))).then(() => {});
  }

  return {
    // to: 1 = turned over, 0 = lying open. k: spring stiffness. pull: seconds the hand takes (0 = let go).
    // strips: detail of the curl.
    turn(leaf, book, { to, delay = 0, k = 60, v, pull = 0.3, strips = detail(), onStart, onDone }) {
      let st = active.get(leaf);
      if (reduce.matches) { if (st) { teardown(st); active.delete(leaf); } land(leaf, to); onStart?.(); onDone?.(); return; }
      if (!st) { st = { leaf, book, p: 1 - to, v: 0 }; active.set(leaf, st); }
      Object.assign(st, {
        held: false, from: st.p, to, k, c: 2 * Math.sqrt(k) * ZETA, pull, onStart, onDone, n: strips,
        startAt: performance.now() + delay * 1000, started: false,
      });
      if (v !== undefined) st.v = v;
      kick();
    },
    // finger or trackpad in control: p as given, no physics
    hold(leaf, book, p) {
      let st = active.get(leaf);
      if (!st) { st = { leaf, book, v: 0 }; active.set(leaf, st); }
      if (!st.root) build(st, detail());
      Object.assign(st, { held: true, p, v: 0 });
      kick();
    },
    bundle,
    busy: () => active.size > 0 || fanning.size > 0,
    set(leaf, to) { fanning.delete(leaf); leaf.style.transform = ""; const st = active.get(leaf); if (st) { teardown(st); active.delete(leaf); } land(leaf, to); },
    clear() { for (const st of active.values()) teardown(st); active.clear(); for (const l of fanning.keys()) l.style.transform = ""; fanning.clear(); },
  };
})();
