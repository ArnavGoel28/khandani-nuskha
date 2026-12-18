// Background music, composed live in the browser: no audio file, nothing to license.
// A tanpura-like drone (Pa, Sa', Sa', Sa) under slow santoor-like plucks in Raag Bhupali
// (S R G P D: gentle, evening, nothing sour), plus a faint old-radio crackle.
window.Music = (() => {
  const SA = 146.83;                          // D3 as Sa
  const SCALE = [0, 2, 4, 7, 9];              // Bhupali in semitones
  const hz = (semi) => SA * 2 ** (semi / 12);
  let noise, ctx, master, timer, nextDrone = 0, nextNote = 0, step = 2, playing = false;

  function setup() {
    ctx = new AudioContext();
    master = ctx.createGain();
    master.gain.value = 0;
    const warm = ctx.createBiquadFilter();    // roll off the top: sounds like an old speaker
    warm.type = "lowpass"; warm.frequency.value = 2600;
    const echo = ctx.createDelay(); echo.delayTime.value = 0.38;
    const fb = ctx.createGain(); fb.gain.value = 0.32;
    master.connect(warm); warm.connect(ctx.destination);
    warm.connect(echo); echo.connect(fb); fb.connect(echo); fb.connect(ctx.destination);
    crackle();
  }

  function pluck(freq, t, { len = 1.6, vol = 0.25, bright = 1 } = {}) {
    for (const [mult, amp] of [[1, 1], [2, 0.35 * bright], [3, 0.12 * bright]]) {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.type = mult === 1 ? "triangle" : "sine";
      o.frequency.value = freq * mult;
      g.gain.setValueAtTime(0, t);
      g.gain.linearRampToValueAtTime(vol * amp, t + 0.008);
      g.gain.exponentialRampToValueAtTime(0.0001, t + len / mult);
      o.connect(g); g.connect(master);
      o.start(t); o.stop(t + len + 0.1);
    }
  }

  function drone(t) {                         // one tanpura cycle, about 4 s
    [[7 - 12, 0], [0, 1], [0, 2], [-12, 3]].forEach(([semi, i]) =>
      pluck(hz(semi), t + i * 1.0, { len: 4.5, vol: 0.13, bright: 1.6 }));
    return t + 4.0;
  }

  function melody(t) {                        // a slow random walk along the scale, with rests
    if (Math.random() < 0.22) return t + 1.2; // breathe
    step = Math.max(0, Math.min(9, step + [-2, -1, -1, 1, 1, 2][Math.floor(Math.random() * 6)]));
    const semi = SCALE[step % 5] + 12 * Math.floor(step / 5);
    pluck(hz(semi + 12), t, { len: 1.8, vol: 0.16 });
    if (Math.random() < 0.25) pluck(hz(semi + 12), t + 0.12, { len: 1.2, vol: 0.08 });  // santoor double-strike
    return t + [0.6, 0.9, 0.9, 1.2, 1.8][Math.floor(Math.random() * 5)];
  }

  function crackle() {                        // sparse pops over faint hiss, looped
    const len = ctx.sampleRate * 4, buf = ctx.createBuffer(1, len, ctx.sampleRate), d = buf.getChannelData(0);
    for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * 0.012 + (Math.random() < 0.0004 ? (Math.random() - 0.5) * 0.6 : 0);
    const src = ctx.createBufferSource(), g = ctx.createGain();
    src.buffer = buf; src.loop = true; g.gain.value = 0.5;
    src.connect(g); g.connect(master); src.start();
  }

  function schedule() {                       // look 1.5 s ahead; timers can be late, audio can't
    const horizon = ctx.currentTime + 1.5;
    while (nextDrone < horizon) nextDrone = drone(nextDrone);
    while (nextNote < horizon) nextNote = melody(nextNote);
  }

  function fadeTo(v, secs) {
    const g = master.gain, now = ctx.currentTime;
    g.cancelScheduledValues(now); g.setValueAtTime(g.value, now); g.linearRampToValueAtTime(v, now + secs);
  }

  // ---- page sounds: filtered noise, gentle envelopes, straight to the speakers (not muted with the music) ----
  function soundStart() {
    if (!ctx) setup();
    if (ctx.state === "suspended") ctx.resume();
    if (!noise) {
      noise = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate);
      const d = noise.getChannelData(0);
      for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    }
    return ctx.currentTime + 0.02;
  }
  // One shaped puff of filtered noise. Linear swell and fade, so even short grains never click.
  function brush(start, len, f0, f1, peak, type = "lowpass", q = 0.3, attack = 0.45) {
    const src = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain();
    src.buffer = noise;
    f.type = type; f.Q.value = q;
    f.frequency.setValueAtTime(f0, start);
    f.frequency.exponentialRampToValueAtTime(f1, start + len);
    g.gain.setValueAtTime(0, start);
    g.gain.linearRampToValueAtTime(peak, start + len * attack);
    g.gain.linearRampToValueAtTime(0, start + len);
    src.connect(f); f.connect(g); g.connect(ctx.destination);
    src.start(start, Math.random() * 0.5); src.stop(start + len + 0.05);
  }
  // A crisp sheet of paper: a soft body of air, a bright swish riding on it, a few light rustles
  // as the sheet flexes, and a clean little tap as it lands. Bright, but nothing sharp.
  function sheet(t, len, strength) {
    brush(t, len, 1600, 600, 0.03 * strength + 0.01);                                   // body
    brush(t, len * 0.85, 2400, 4200, 0.028 * strength + 0.008, "bandpass", 0.9, 0.35);   // swish
    for (let i = 0; i < 3; i++)                                                         // rustle
      brush(t + len * (0.15 + 0.22 * i + Math.random() * 0.08), 0.06, 3400, 4800, 0.009 * strength + 0.003, "bandpass", 1.4, 0.4);
    brush(t + len * 0.88, 0.08, 1400, 500, 0.03 * strength + 0.01, "bandpass", 0.7, 0.15);   // landing tap
  }

  return {
    get playing() { return playing; },
    start() {                                 // must be called from a click: browsers block autoplay
      if (!ctx) setup();
      ctx.resume();
      if (!timer) { nextDrone = nextNote = ctx.currentTime + 0.1; timer = setInterval(schedule, 300); schedule(); }
      fadeTo(0.55, 3); playing = true;
    },
    stop() {
      if (!ctx) return;
      fadeTo(0, 1.2); playing = false;
      setTimeout(() => { if (!playing) { clearInterval(timer); timer = null; ctx.suspend(); } }, 1300);
    },
    duck(on) { if (ctx && playing) fadeTo(on ? 0.08 : 0.55, on ? 0.4 : 2); },   // let her voice through

    // One page turning. strength 0..1.
    flip(strength = 1) { sheet(soundStart(), 0.42, strength); },
    // Several pages going over together, `seconds` long: overlapping sheets, the last one loudest.
    riffle(seconds, pages) {
      const t = soundStart(), n = Math.min(pages, 6);
      for (let i = 0; i < n; i++) sheet(t + ((seconds - 0.35) * i) / Math.max(1, n - 1), 0.35, i === n - 1 ? 0.8 : 0.35);
    },
  };
})();
