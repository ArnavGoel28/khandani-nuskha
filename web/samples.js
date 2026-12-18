// Sample recipes, so the diary can be tried without a video or a backend.
// Made-up data shaped exactly like a real result; marked as samples on the page.
// Their "photos" are drawn here in code: no frames from anyone's video.
window.SAMPLES = (() => {
  // A kadhai or tawa seen from above, with food of a given colour in it.
  function pan(food, { tawa = false, spoon = false, specks = "#fff3", steam = false } = {}) {
    const c = document.createElement("canvas"); c.width = 320; c.height = 180;
    const x = c.getContext("2d");
    x.fillStyle = "#3b332d"; x.fillRect(0, 0, 320, 180);                       // stove top
    x.fillStyle = "#2a2420"; x.beginPath(); x.ellipse(160, 95, 120, 78, 0, 0, 7); x.fill();   // pan rim
    x.fillStyle = "#4a4440"; x.beginPath(); x.ellipse(160, 95, 110, 70, 0, 0, 7); x.fill();
    const r = tawa ? [70, 44] : [96, 60];
    const g = x.createRadialGradient(150, 85, 5, 160, 95, r[0]);
    g.addColorStop(0, food); g.addColorStop(1, shade(food, -0.25));
    x.fillStyle = g; x.beginPath(); x.ellipse(160, 95, r[0], r[1], 0, 0, 7); x.fill();
    x.fillStyle = specks;                                                        // grated texture / spots
    for (let i = 0; i < 160; i++) {
      const a = Math.random() * 7, d = Math.sqrt(Math.random());
      x.fillRect(160 + Math.cos(a) * d * r[0] * .92, 95 + Math.sin(a) * d * r[1] * .92, 3, 1.5);
    }
    if (spoon) {                                                                 // a steel spoon dipping in
      x.strokeStyle = "#c9c4bd"; x.lineWidth = 7; x.lineCap = "round";
      x.beginPath(); x.moveTo(300, 20); x.lineTo(190, 80); x.stroke();
      x.fillStyle = "#d8d3cc"; x.beginPath(); x.ellipse(180, 86, 16, 10, -0.5, 0, 7); x.fill();
    }
    if (steam) {
      x.strokeStyle = "#ffffff40"; x.lineWidth = 3;
      for (const sx of [130, 165, 200]) { x.beginPath(); x.moveTo(sx, 60); x.bezierCurveTo(sx - 12, 40, sx + 12, 25, sx, 5); x.stroke(); }
    }
    return c.toDataURL("image/jpeg", 0.8);
  }
  function shade(hex, f) {
    const n = parseInt(hex.slice(1), 16), ch = [n >> 16, (n >> 8) & 255, n & 255];
    return `rgb(${ch.map((v) => Math.round(f < 0 ? v * (1 + f) : v + (255 - v) * f)).join(",")})`;
  }
  const rgb = (hex) => { const n = parseInt(hex.slice(1), 16); return [n >> 16, (n >> 8) & 255, n & 255]; };
  const fade = (from, to, k) => {                           // colours a pan passes through as it cooks
    const a = rgb(from), b = rgb(to);
    return Array.from({ length: k }, (_, i) => a.map((v, j) => Math.round(v + (b[j] - v) * i / (k - 1))));
  };
  const hexOf = (c) => "#" + c.map((v) => v.toString(16).padStart(2, "0")).join("");

  const halwaCols = fade("#f08a2c", "#9c3f1e", 5);
  const chaiCols = fade("#d9b48a", "#7a4a2a", 4);
  const parathaCols = fade("#efe0b8", "#c98a3a", 4);

  return [
    {
      id: "sample-halwa", saved: 0, sample: true,
      recipe: {
        title: "Gajar ka Halwa", duration: 407,
        ingredients: [
          { name: "Grated red carrots", amount: "1.5 kg (डेढ़ किलो)", source: "said", t: 41 },
          { name: "Ghee", amount: "4 tbsp (चार टेबल स्पून)", source: "said", t: 96 },
          { name: "Milk", amount: "1 cup (एक कप)", source: "said", t: 120 },
          { name: "Mawa", amount: "250 g", source: "said", t: 180 },
          { name: "Sugar", amount: "as the cook judges it (अपनी पसंद के अनुसार)", source: "unknown", t: 143 },
          { name: "Dry fruits", amount: "about 25–40 g (थोड़े से)", source: "estimated", t: 300 },
          { name: "Green cardamom", amount: "6 pods", source: "unverified", t: 310 },
        ],
        steps: [
          { text: "Heat the ghee in a heavy kadhai and add the grated carrots. Roast on medium heat, stirring.", t: 96, cue: null },
          { text: "Pour in the milk and keep cooking until the juice has dried up (जब तक इसका जूस कम नहीं होता).", t: 168, cue: 0 },
          { text: "Add sugar to taste (अपनी पसंद के अनुसार); it will turn wet again, so keep stirring.", t: 143, cue: 1 },
          { text: "Crumble in the mawa and roast until the colour changes and it thickens (गाढ़ा होने तक).", t: 276, cue: 2 },
          { text: "Add a little of the dry fruits (थोड़े से ड्राई फ्रूट) and the cardamom, mix, and serve warm.", t: 300, cue: 3 },
        ],
        facts: [
          { kind: "state", said: "जब तक", colours: halwaCols.slice(0, 3), done_sign: "no milk left at the bottom of the kadhai", confidence: "high" },
          { kind: "taste", said: "अपनी पसंद के अनुसार" },
          { kind: "state", said: "गाढ़ा होने तक", colours: halwaCols.slice(2), done_sign: "deep red-brown, ghee shining at the edges", confidence: "medium" },
          { kind: "amount", said: "थोड़े से", estimate: { low: 25, high: 40, unit: "g", label: "about 25–40 g" }, seen: "a fistful of chopped cashews and almonds", confidence: "medium" },
        ],
        problems: ["Green cardamom: [6.0] not found in the cook's words or measurements"],
        metrics: { frames_sent: 15, calls: 4, inputTokens: 21480, outputTokens: 1320, total_s: 84 },
      },
      shots: {
        0: halwaCols.slice(0, 3).map((c) => pan(hexOf(c), { steam: true })),
        2: halwaCols.slice(2).map((c) => pan(hexOf(c), { spoon: true })),
        3: [pan(hexOf(halwaCols[4]), { specks: "#f3e2c0" }), pan(hexOf(halwaCols[4]), { specks: "#f3e2c0", spoon: true })],
      },
    },
    {
      id: "sample-chai", saved: 1, sample: true,
      recipe: {
        title: "Adrak wali Chai", duration: 214,
        ingredients: [
          { name: "Water", amount: "1 cup (एक कप)", source: "said", t: 12 },
          { name: "Ginger", amount: "about 1–2 tsp, crushed (थोड़ा सा)", source: "estimated", t: 30 },
          { name: "Tea leaves", amount: "2 tsp (दो चम्मच)", source: "said", t: 52 },
          { name: "Milk", amount: "1 cup (एक कप)", source: "said", t: 95 },
          { name: "Sugar", amount: "as the cook judges it (स्वाद अनुसार)", source: "unknown", t: 110 },
        ],
        steps: [
          { text: "Boil the water and add a little crushed ginger (थोड़ा सा अदरक).", t: 30, cue: 0 },
          { text: "Add the tea leaves and boil until the colour turns deep (रंग बदल जाए).", t: 70, cue: 1 },
          { text: "Pour in the milk, add sugar to taste, and let it rise twice before you strain it.", t: 110, cue: 2 },
        ],
        facts: [
          { kind: "amount", said: "थोड़ा सा", estimate: { low: 4, high: 8, unit: "ml", label: "about 1–2 tsp" }, seen: "a small piece of crushed ginger on her fingertips", confidence: "high" },
          { kind: "state", said: "रंग बदल", colours: chaiCols, done_sign: "the water is dark like strong coffee", confidence: "high" },
          { kind: "taste", said: "स्वाद अनुसार" },
        ],
        problems: [],
        metrics: { frames_sent: 7, calls: 3, inputTokens: 9120, outputTokens: 810, total_s: 41 },
      },
      shots: {
        0: [pan("#c9b89a", { specks: "#e8d9a0" }), pan("#c9b89a", { specks: "#e8d9a0", spoon: true }), pan("#c4ae8a", { specks: "#e8d9a0" })],
        1: chaiCols.map((c) => pan(hexOf(c), { steam: true, specks: "#0002" })),
      },
    },
    {
      id: "sample-paratha", saved: 2, sample: true,
      recipe: {
        title: "Aloo Paratha", duration: 512,
        ingredients: [
          { name: "Wheat flour dough", amount: "4 balls, each about a lemon's size", source: "said", t: 20 },
          { name: "Boiled potatoes", amount: "3 (तीन)", source: "said", t: 64 },
          { name: "Salt", amount: "about 0.3–0.6 g a pinch (चुटकी भर)", source: "estimated", t: 88 },
          { name: "Green chilli, coriander", amount: "as the cook judges it (अंदाज से)", source: "unknown", t: 92 },
          { name: "Ghee for the tawa", amount: "about 1–2 tsp per side", source: "estimated", t: 300 },
        ],
        steps: [
          { text: "Mash the potatoes with a pinch of salt (चुटकी भर नमक), chilli and coriander.", t: 88, cue: 0 },
          { text: "Fill a dough ball with the potato, seal it, and roll it out gently.", t: 160, cue: null },
          { text: "Cook on a hot tawa, then add ghee and press until golden spots appear (सुनहरा होने तक).", t: 300, cue: 1 },
          { text: "Green chilli and coriander are up to you (अंदाज से).", t: 92, cue: 2 },
        ],
        facts: [
          { kind: "amount", said: "चुटकी भर", estimate: { low: 0.3, high: 0.6, unit: "g", label: "about 0.3–0.6 g" }, seen: "salt held between thumb and two fingers", confidence: "high" },
          { kind: "state", said: "सुनहरा", colours: parathaCols, done_sign: "golden-brown spots all over, edges crisp", confidence: "medium" },
          { kind: "taste", said: "अंदाज से" },
        ],
        problems: [],
        metrics: { frames_sent: 7, calls: 3, inputTokens: 9640, outputTokens: 900, total_s: 58 },
      },
      shots: {
        0: [pan("#e8d8a8", { specks: "#3a7a3a55" }), pan("#e8d8a8", { specks: "#3a7a3a55", spoon: true })],
        1: parathaCols.map((c, i) => pan(hexOf(c), { tawa: true, specks: i > 1 ? "#7a4a1a88" : "#fff2" })),
      },
    },
  ];
})();
