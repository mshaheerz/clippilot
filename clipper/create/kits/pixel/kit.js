/* HD-2D Pixel kit: a pixel-art diorama (dithered sky, far roofs, lit houses, lantern strings, stone street)
   drawn at 360x640 and scaled up with hard pixels, then "HD" light on top at full size: tilt-shift blur at
   the top and bottom, bloom around every lantern, drifting bokeh and embers. Pixel sprites for the props
   (made from the shared icons), a little pixel hero, RPG windows for the text. Canvas 2D only. */
"use strict";
const PX_PALETTES = {
  lantern: { sky: ["#0d0824", "#2a1446", "#5a2a5a"], far: "#22163e", far2: "#2e1d4c", wall: ["#3b2c55", "#47355f", "#33264a"], roof: ["#7a2638", "#5e1d30"], win: "#ffc864", ground: ["#4a3b5e", "#57476b", "#3e3152"], light: "#ffae48", accent: "#ffd86b", bokeh: ["#ffae48", "#ff6b8a", "#7bd8ff"], ui: "#1a1438", star: true },
  dawn: { sky: ["#7fb6ef", "#ffc3b0", "#ffe3c8"], far: "#c99ab8", far2: "#b884a8", wall: ["#f0d8bc", "#e6c8a8", "#d8b898"], roof: ["#3a6688", "#2d5373"], win: "#fff2a8", ground: ["#bca38a", "#c9b297", "#a88f78"], light: "#fff0c0", accent: "#ff7a5a", bokeh: ["#fff0c0", "#ffb3a0", "#a8d8ff"], ui: "#2b2a4a", star: false },
  forest: { sky: ["#163232", "#5a4a3a", "#e48a4a"], far: "#22403a", far2: "#2c4a3c", wall: ["#5a4636", "#664f3c", "#4c3b2e"], roof: ["#3a5a2a", "#2e4a22"], win: "#ffd080", ground: ["#4a5a38", "#566842", "#3e4c30"], light: "#ffcf7a", accent: "#ffd86b", bokeh: ["#ffcf7a", "#a8ff8a", "#ff9a5a"], ui: "#1c2a22", star: false },
  snow: { sky: ["#1c2a5a", "#4a62a0", "#9ab4e0"], far: "#b8c8e8", far2: "#a4b6dc", wall: ["#5e4f72", "#6a5a80", "#524566"], roof: ["#eef3ff", "#d8e2f6"], win: "#ffd890", ground: ["#dfe7f7", "#eef3ff", "#cbd6ec"], light: "#ffe0a0", accent: "#ff8a5c", bokeh: ["#ffe0a0", "#ffffff", "#a8c8ff"], ui: "#1a2244", star: true },
};
const LW = 360, LH = 640, SC = 3, GY = 430;  /* low-res size, scale, street level (low-res y) */
const UI = '"Bahnschrift","Segoe UI","Nirmala UI",' + FONT_UI;
const UIB = '"Segoe UI Black","Arial Black","Nirmala UI",' + FONT_UI;
let P = PX_PALETTES.lantern, LR = null, LX = null, SKY = null, FAR = null, MID = null, NEAR = null, TS = null, TSX = null, TS2 = null, TS2X = null;
let LAMPS = [], WINS = [], BOKEH = [], SPR = new Map(), WORLD_W = 0;

/* ------------------------------------------------------------------ helpers */
function cv(w, h) { const c = document.createElement("canvas"); c.width = w; c.height = h; return c; }
const px = (x, c, X, Y, w = 1, h = 1) => { x.fillStyle = c; x.fillRect(Math.round(X), Math.round(Y), w, h); };
/* dithered vertical gradient through colours (pixel-art bands with a checker step between them) */
function dither(x, X, Y, w, h, cols, steps = 7) {
  for (let y = 0; y < h; y++) {
    const u = y / h * (cols.length - 1), i = Math.min(cols.length - 2, Math.floor(u)), f = u - i;
    const q = f * steps, band = Math.floor(q), fr = q - band;
    const c0 = mix(cols[i], cols[i + 1], band / steps), c1 = mix(cols[i], cols[i + 1], Math.min(1, (band + 1) / steps));
    x.fillStyle = c0; x.fillRect(X, Y + y, w, 1);
    if (fr > .5) { x.fillStyle = c1; for (let xx = (y % 2); xx < w; xx += 2) x.fillRect(X + xx, Y + y, 1, 1); }
  }
}
/* a crisp pixel sprite of an icon: drawn small, alpha snapped, 1-px dark outline, top-left highlight */
function sprite(name, size) {
  const key = name + ":" + size;
  if (SPR.has(key)) return SPR.get(key);
  const pad = 2, c = cv(size + pad * 2, size + pad * 2), x = c.getContext("2d");
  /* dark lines inside coloured shapes keep the drawing readable under the glow; line-only icons stay light */
  const filled = ICONS[iconName(name)].some(p => p.f);
  flatIcon(x, name, size / 2 + pad, size / 2 + pad, size, { a: P.accent, b: P.light, c: "#ffffff" }, filled ? "#2a1c30" : mix(P.light, "#ffffff", .35), filled ? Math.max(4.5, 240 / size) : Math.max(7, 420 / size), 1);
  const img = x.getImageData(0, 0, c.width, c.height), d = img.data, w = c.width, h = c.height, solid = new Uint8Array(w * h);
  for (let i = 0; i < w * h; i++) { solid[i] = d[i * 4 + 3] > 110 ? 1 : 0; d[i * 4 + 3] = solid[i] ? 255 : 0; }
  const ol = rgb("#1a1020");
  for (let y = 0; y < h; y++) for (let xx = 0; xx < w; xx++) {
    const i = y * w + xx;
    if (solid[i]) continue;
    if ((xx > 0 && solid[i - 1]) || (xx < w - 1 && solid[i + 1]) || (y > 0 && solid[i - w]) || (y < h - 1 && solid[i + w])) { d[i * 4] = ol[0]; d[i * 4 + 1] = ol[1]; d[i * 4 + 2] = ol[2]; d[i * 4 + 3] = 255; }
  }
  x.putImageData(img, 0, 0);
  SPR.set(key, c);
  return c;
}
function hero(x, X, Y, t, walk = false, dir = 1, wave = false) {  /* feet at (X, Y), low-res units, 10x22 */
  const f = walk ? Math.floor(t * 8) % 2 : 0, bob = walk ? (f ? -1 : 0) : (Math.sin(t * 2.5) > .6 ? -1 : 0);
  x.save(); x.translate(Math.round(X), Math.round(Y + bob * 2)); x.scale(2 * (dir < 0 ? -1 : 1), 2);
  const K = "#1a1020", skin = "#f2c29b", hair = "#3a2418", coat = P.accent, pants = "#2a3050", scarf = "#ffffff";
  const R = (c, a, b, w, h) => px(x, c, a, b, w, h);
  /* outline first (1 px bigger), then fills */
  R(K, -4, -23, 9, 9); R(K, -5, -15, 11, 9); R(K, -4, -7, (f ? 4 : 3), 8); R(K, (f ? 1 : 1), -7, 4, 8);
  R(skin, -3, -22, 7, 7); R(hair, -3, -22, 7, 3); R(hair, -3, -19, 1, 2); R(K, 1, -18, 1, 1); R(K, 3, -18, 1, 1);
  R(coat, -4, -14, 9, 7); R(scarf, -3, -15, 7, 2); R(scarf, -5 - Math.round(Math.sin(t * 6)), -14, 2, 1);
  R(pants, -3, -7, 2, f ? 6 : 7); R(pants, 2, -7, 2, f ? 7 : 6); R("#5a3a2a", -3, -1 - (f ? 1 : 0), 3, 1); R("#5a3a2a", 2, -1, 3, 1);
  if (wave) { R(K, 5, -22, 3, 9); R(skin, 6, -22 + (Math.floor(t * 6) % 2), 1, 3); R(coat, 6, -19, 1, 5); } else { R(skin, 5, -9, 1, 2); }
  R(skin, -5, -9, 1, 2);
  x.restore();
}

/* ------------------------------------------------------------------ the diorama (pre-drawn layers) */
function buildWorld(seed, nScenes) {
  const R = rnd(seed);
  WORLD_W = LW + nScenes * 300 + 200;
  SKY = cv(LW, LH); const sx = SKY.getContext("2d");
  dither(sx, 0, 0, LW, 360, P.sky, 6); px(sx, P.sky[2], 0, 360, LW, LH - 360);
  if (P.star) for (let i = 0; i < 90; i++) px(sx, R() < .2 ? "#ffe9a8" : "#ffffff", R() * LW, R() * 260, 1, 1);
  const moon = P.sky[0] < "#5" ? "#fff2c8" : "#fff8e8"; for (let y = -12; y <= 12; y++) for (let xx = -12; xx <= 12; xx++) if (xx * xx + y * y <= 144) px(sx, moon, 280 + xx, 70 + y);
  /* far: hills and pagoda roofs (parallax .3) */
  FAR = cv(WORLD_W, LH); const fx = FAR.getContext("2d");
  for (let xx = 0; xx < WORLD_W; xx++) { const h = 250 + Math.round(noise1(xx * .012, seed) * 70 + noise1(xx * .05, seed + 1) * 14); px(fx, P.far, xx, h, 1, LH - h); }
  for (let k = 0; k < WORLD_W / 90; k++) {
    const bx = k * 90 + R() * 40, by = 270 + R() * 30, w = 28 + R() * 20;
    px(fx, P.far2, bx, by, w, 120); for (let r = 0; r < 3; r++) { const ry = by - 10 - r * 16, rw = w + 14 - r * 8; px(fx, P.far2, bx - 7 + r * 4, ry, rw, 6); px(fx, P.far2, bx - 9 + r * 4, ry + 4, 3, 2); px(fx, P.far2, bx + rw - 6 + r * 4, ry + 4, 3, 2); px(fx, P.far2, bx + 4 + r * 4, ry + 6, w - r * 8 - 2, 10); }
  }
  /* mid: houses with tiled roofs and windows (parallax .6) */
  MID = cv(WORLD_W, LH); const mx = MID.getContext("2d"); WINS = [];
  for (let bx = -20; bx < WORLD_W;) {
    const w = 46 + Math.floor(R() * 40), h = 60 + Math.floor(R() * 70), top = GY - 18 - h, wall = P.wall[Math.floor(R() * 3)], roof = P.roof[Math.floor(R() * 2)];
    px(mx, "#1a1020", bx - 1, top - 1, w + 2, h + 2); px(mx, wall, bx, top, w, h);
    for (let y = top + 6; y < top + h; y += 9) px(mx, mix(wall, "#000000", .12), bx, y, w, 1);
    for (let r = 0; r < 4; r++) { px(mx, "#1a1020", bx - 8 + r * 2, top - 6 - r * 4, w + 16 - r * 4, 5); px(mx, roof, bx - 7 + r * 2, top - 5 - r * 4, w + 14 - r * 4, 3); }
    px(mx, roof, bx - 10, top - 4, 3, 2); px(mx, roof, bx + w + 7, top - 4, 3, 2);
    for (let wy = top + 10; wy < top + h - 20; wy += 20) for (let wx = bx + 6; wx < bx + w - 10; wx += 15) {
      if (R() < .25) continue;
      px(mx, "#1a1020", wx - 1, wy - 1, 10, 11); px(mx, P.win, wx, wy, 8, 9); px(mx, mix(P.win, "#ffffff", .5), wx, wy, 3, 3); px(mx, "#1a1020", wx + 3, wy, 1, 9);
      WINS.push({ x: wx, y: wy, ph: R() * 10 });
    }
    px(mx, "#1a1020", bx + w / 2 - 5, GY - 32, 11, 14); px(mx, mix(wall, "#000000", .4), bx + w / 2 - 4, GY - 31, 9, 13);
    bx += w + 10 + Math.floor(R() * 26);
  }
  /* near: street, steps, lantern posts (parallax 1) */
  NEAR = cv(WORLD_W, LH); const nx = NEAR.getContext("2d"); LAMPS = [];
  px(nx, "#1a1020", 0, GY - 1, WORLD_W, 1);
  for (let y = GY; y < LH; y += 8) for (let xx = -((y / 8) % 2) * 8; xx < WORLD_W; xx += 16) { px(nx, P.ground[(xx / 16 + y / 8) & 1 ? 0 : 1], xx, y, 15, 7); px(nx, P.ground[2], xx, y + 7, 16, 1); }
  for (let lx = 40; lx < WORLD_W; lx += 110 + Math.floor(R() * 40)) {
    px(nx, "#1a1020", lx - 2, GY - 64, 5, 64); px(nx, "#5a3a2a", lx - 1, GY - 63, 3, 63);
    px(nx, "#1a1020", lx - 6, GY - 78, 13, 15); px(nx, P.light, lx - 5, GY - 77, 11, 13); px(nx, mix(P.light, "#ffffff", .6), lx - 3, GY - 75, 4, 5); px(nx, "#7a2638", lx - 5, GY - 77, 11, 2); px(nx, "#7a2638", lx - 5, GY - 66, 11, 2);
    LAMPS.push({ x: lx, y: GY - 71, layer: 1, r: 1 });
  }
  /* lantern strings across the street, on the mid layer */
  for (let sx0 = 30; sx0 < WORLD_W; sx0 += 200) {
    const y0 = 225 + R() * 25, len = 170;
    for (let k = 0; k <= len; k++) { const y = y0 + Math.sin(k / len * Math.PI) * 26; px(mx, "#1a1020", sx0 + k, y); if (k % 24 === 12) { const c = [P.light, "#ff6b8a", P.accent][(k / 24 | 0) % 3]; px(mx, "#1a1020", sx0 + k - 3, y + 1, 7, 9); px(mx, c, sx0 + k - 2, y + 2, 5, 7); LAMPS.push({ x: sx0 + k, y: y + 5, layer: .6, r: .6, c }); } }
  }
  const Rb = rnd(seed + 9);
  BOKEH = Array.from({ length: 26 }, () => ({ x: Rb() * W, y: Rb() * H, r: 18 + Rb() * 70, c: P.bokeh[Math.floor(Rb() * 3)], v: 4 + Rb() * 14, ph: Rb() * 6.28, a: .08 + Rb() * .16 }));
}

/* ------------------------------------------------------------------ text: RPG windows */
function win(x, X, Y, w, h, a = 1) {  /* full-res RPG window: dark glass + double pixel border */
  x.save(); x.globalAlpha *= a;
  x.fillStyle = rgba(P.ui, .86); x.fillRect(X, Y, w, h);
  x.fillStyle = "#ffffff"; x.fillRect(X, Y, w, 6); x.fillRect(X, Y + h - 6, w, 6); x.fillRect(X, Y, 6, h); x.fillRect(X + w - 6, Y, 6, h);
  x.fillStyle = P.accent; x.fillRect(X + 12, Y + 12, w - 24, 3); x.fillRect(X + 12, Y + h - 15, w - 24, 3); x.fillRect(X + 12, Y + 12, 3, h - 24); x.fillRect(X + w - 15, Y + 12, 3, h - 24);
  x.fillStyle = "#1a1020"; [[X, Y], [X + w - 6, Y], [X, Y + h - 6], [X + w - 6, Y + h - 6]].forEach(([a, b]) => x.fillRect(a, b, 6, 6));
  x.restore();
}
/* text drawn at half size and scaled up with hard pixels (a retro look that still reads) */
const PT = cv(1080, 360), PTX = PT.getContext("2d");
function pixText(x, words, cx, cy, px0, cols, maxW = 900) {
  PTX.clearRect(0, 0, PT.width, PT.height);
  const half = px0 / 2;
  setFont(PTX, half, UIB, "900"); PTX.textBaseline = "middle";
  const sp = PTX.measureText(" ").width, ws = words.map(o => ({ ...o, ww: PTX.measureText(o.w).width }));
  const lines = []; let cur = [], cw = 0;
  ws.forEach(o => { if (cur.length && cw + sp + o.ww > maxW / 2) { lines.push([cur, cw]); cur = []; cw = 0; } cw += (cur.length ? sp : 0) + o.ww; cur.push(o); });
  if (cur.length) lines.push([cur, cw]);
  const lh = half * 1.15, top = 180 - (lines.length - 1) * lh / 2;
  lines.forEach(([ln, lw], li) => {
    let X = 270 - lw / 2;
    ln.forEach(o => {
      PTX.fillStyle = "#1a1020"; for (const [dx, dy] of [[-2, 0], [2, 0], [0, -2], [0, 2], [2, 2], [3, 3]]) PTX.fillText(o.w, X + dx, top + li * lh + dy);
      PTX.fillStyle = o.em ? cols.em : cols.fill; PTX.fillText(o.w, X, top + li * lh); X += o.ww + sp;
    });
  });
  x.save(); x.imageSmoothingEnabled = false; x.drawImage(PT, 0, 0, 540, 360, cx - 540, cy - 360, 1080, 720); x.restore();
  return lines.length;
}
function headline(x, sc, lt) {
  if (!sc.caption) return;
  const k = clamp(lt / .35);
  if (k <= 0) return;
  const words = emWords(sc.caption);
  let px0 = 96; setFont(PTX, px0 / 2, UIB, "900");
  while (px0 > 56 && words.reduce((a, o) => a + PTX.measureText(o.w + " ").width, 0) > 820 * 1.6 / 2) { px0 -= 6; setFont(PTX, px0 / 2, UIB, "900"); }
  const shown = words.slice(0, Math.ceil(words.length * clamp(lt / .7)));  /* typed in, RPG style */
  win(x, 60, 170, W - 120, 300, k);
  x.save(); x.globalAlpha *= k; pixText(x, shown.length ? shown : [{ w: "" }], W / 2, 320, px0, { fill: "#ffffff", em: P.accent }, 880); x.restore();
}
const CAP = { family: UI, weight: "bold", px: 74, minPx: 52, maxW: 860, fill: "#ffffff", active: "#ffd86b", pop: false, activeScale: 1.04, futureAlpha: .35, upper: false, shadow: "#1a1020", shadowBlur: 0, shadowY: 4 };

/* ------------------------------------------------------------------ scenes (low-res stage drawing) */
const camX = i => 200 + i * 300;  /* world x each scene looks at (screen centre) */
function bloom(cx, cy, r, c, a) { return { cx, cy, r, c, a }; }
const ON_ALTAR = ["float", "grow", "shrink", "beat", "spin", "swing", "shake", "vanish", "burst", "multiply", "become", "orbit"];
const actor = size => (x, prop) => { const s = sprite(prop, size); x.imageSmoothingEnabled = false; x.drawImage(s, -s.width / 2, -s.height / 2); };
/* the props act on (or beside) the stone altar while the little hero watches and reacts */
function playScene(x, sc, lt, t, glows, size) {
  const dur = sc.end - sc.start, dir = sc.flip ? -1 : 1, X = v => dir > 0 ? v : LW - v, up = ON_ALTAR.includes(sc.act), cx = X(210), cy = up ? GY - 38 - size / 2 : GY - size / 2 + 4;
  if (up) altar(x, cx, GY);
  glows.push(bloom(cx, cy, 190, P.light, .13));
  MV.stage(x, sc, lt, dur, t, cx, cy, size, actor(size), { ink: "#ffffff", hot: P.accent, mirror: dir > 0 });
  const r = reaction(sc, lt), wk = walksIn(sc) ? clamp(lt / .9) : 1, q = wk >= 1 ? r.pose : "walk";
  const jump = q === "cheer" ? Math.round(Math.abs(Math.sin(t * 7)) * 14) : q === "surprised" ? Math.round(Math.max(0, Math.sin(clamp(r.age / .3) * Math.PI)) * 12) : 0, dx = q === "scared" ? (Math.floor(t * 16) % 2) * 2 : 0;
  hero(x, X(lerp(-20, 72, wk)) + dx, GY + 6 - jump, t, q === "walk" || q === "scared", q === "scared" || q === "sad" ? -dir : dir, q === "cheer");
  if (r.after && (q === "surprised" || q === "scared")) { px(x, "#1a1020", X(72) - 3, GY - 78, 7, 20); px(x, P.accent, X(72) - 2, GY - 77, 5, 12); px(x, P.accent, X(72) - 2, GY - 63, 5, 4); }
}
const DRAW = {
  title(x, sc, lt, t, ox, glows) {
    if (sc.act) { playScene(x, sc, lt, t, glows, 110); return; }
    const cx = LW / 2, top = GY - 40;
    altar(x, cx + 30, GY); const s = sprite(sc.prop, 110), bob = Math.round(Math.sin(t * 2) * 3);
    if (lt > .2) x.drawImage(s, Math.round(cx + 30 - s.width / 2), top - 130 + bob);
    glows.push(bloom(cx + 30, top - 74 + bob, 190, P.light, .13 * clamp(lt / .6)));
    hero(x, cx - 75, GY + 6, t, false, 1);
    sparkle(x, cx + 30, top - 74, 66, t, clamp(lt / .6));
  },
  focus(x, sc, lt, t, ox, glows) {
    if (sc.act) { playScene(x, sc, lt, t, glows, 116); return; }
    const cx = LW / 2 + 30; altar(x, cx, GY);
    const s = sprite(sc.prop, 120), bob = Math.round(Math.sin(t * 1.8) * 4);
    x.drawImage(s, Math.round(cx - s.width / 2), GY - 190 + bob); glows.push(bloom(cx, GY - 128 + bob, 200, P.light, .13));
    hero(x, cx - 110, GY + 6, t, false, 1); sparkle(x, cx, GY - 128, 76, t, 1);
  },
  list(x, sc, lt, t, ox, glows) {  /* "stack" is drawn in full-res UI */
    if (sc.view !== "solo") return;
    altar(x, LW / 2, GY); glows.push(bloom(LW / 2, GY - 100, 190, P.light, .13));
    MV.solo(sc, lt).forEach(p => { x.save(); x.globalAlpha = p.o; x.translate(LW / 2 + p.x / SC, GY - 98 + p.y / SC); x.rotate(p.r); x.scale(p.s, p.s); actor(120)(x, sc.items[p.j].prop || sc.prop); x.restore(); });
    hero(x, 60, GY + 6, t, false, 1, true);
  },
  compare(x, sc, lt, t, ox, glows) {
    const items = sc.items.length >= 2 ? sc.items : [{ prop: sc.prop }, { prop: "question" }];
    [0, 1].forEach(j => {
      const at = sc._times[j] ?? j * .8, cx = j ? 270 : 90;
      altar(x, cx, GY);
      if (lt < at) return;
      const s = sprite(items[j].prop || sc.prop, 92), bob = Math.round(Math.sin(t * 2 + j) * 3), drop = Math.round((1 - outBack(clamp((lt - at) / .5))) * -40);
      x.drawImage(s, Math.round(cx - s.width / 2), GY - 140 + bob + drop); glows.push(bloom(cx, GY - 92 + bob, 140, j ? P.bokeh[1] : P.light, .13));
    });
    hero(x, LW / 2, GY + 6, t, false, (sc._times[1] ?? 1) <= lt ? 1 : -1);
  },
  stat(x, sc, lt, t, ox, glows) {
    const cx = LW / 2; altar(x, cx, GY);
    const s = sprite(sc.prop, 80); x.drawImage(s, Math.round(cx - s.width / 2), GY - 122 + Math.round(Math.sin(t * 2) * 3));
    glows.push(bloom(cx, GY - 82, 140, P.light, .13)); hero(x, cx - 80, GY + 6, t, false, 1, lt > .8 && lt < 2.2);
  },
  journey() {},  /* the hero walks along the street: see drawJourney */
  outro(x, sc, lt, t, ox, glows) {
    const cx = LW / 2 + 40; altar(x, cx, GY);
    const s = sprite(sc.prop || "bell", 100), sw = Math.sin(t * 5) * .15;
    x.save(); x.translate(cx, GY - 180); x.rotate(sw); x.drawImage(s, -s.width / 2, 0); x.restore();
    glows.push(bloom(cx, GY - 130, 180, P.light, .13)); hero(x, cx - 105, GY + 6, t, false, 1, true);
  },
};
function altar(x, cx, gy) {
  px(x, "#1a1020", cx - 25, gy - 33, 51, 34); px(x, "#9a8a9e", cx - 24, gy - 32, 49, 6); px(x, "#7a6a80", cx - 20, gy - 26, 41, 26); px(x, "#b8a8bc", cx - 24, gy - 32, 49, 2);
  for (let y = gy - 22; y < gy; y += 7) px(x, "#5e4f66", cx - 20, y, 41, 1);
}
function sparkle(x, cx, cy, r, t, k) {
  if (k <= 0) return;
  for (let i = 0; i < 6; i++) { const a = t * .9 + i * 1.047, on = Math.sin(t * 5 + i * 2) > -.2; if (!on) continue; const sx = Math.round(cx + Math.cos(a) * r), sy = Math.round(cy + Math.sin(a) * r * .6); px(x, "#ffffff", sx, sy - 2, 1, 5); px(x, "#ffffff", sx - 2, sy, 5, 1); }
}

/* ------------------------------------------------------------------ frame */
function journeyState(sc, lt) {
  const items = sc.items.slice(0, 4), n = Math.max(2, items.length), times = sc._times;
  const reached = items.reduce((m, _, j) => lt >= (times[j] ?? j) ? j : m, -1);
  let u = 0;
  if (reached >= 0) { const t0 = times[reached], t1 = times[reached + 1] ?? t0 + 1; u = reached + (reached < n - 1 ? ease(clamp((lt - t0) / Math.max(.4, t1 - t0 - .15))) : 0); }
  return { n, reached, u, walking: reached >= 0 && reached < n - 1 && u % 1 > .02 && u % 1 < .98 };
}
const STOP_GAP = 140;
/* the camera zooms the finished low-res picture, so it may never look past its edges */
function zoomOf(sc, lt) {
  const c = sceneCamera(sc, lt); if (!c) return null;
  if (sc.view === "follow") c.z *= 1.2;
  const mx = W / 2 - W / 2 / c.z, my = H / 2 - H / 2 / c.z;
  if (c.shot?.frame === "close") c.x += (sc.flip ? -1 : 1) * 80;
  return { z: c.z, r: 0, x: clamp(c.x, -mx, mx), y: clamp(c.y - 20, -my, my) };
}
function sceneCam(i, lt) {
  const sc = S.scenes[i];
  if (sc.type === "journey") { const js = journeyState(sc, lt); return camX(i) - STOP_GAP * 1.5 + js.u * STOP_GAP; }
  return camX(i) + Math.sin(lt * .3) * 6;
}
function drawWorld(cam, t) {
  const o = Math.round(cam - LW / 2);
  LX.drawImage(SKY, 0, 0);
  LX.drawImage(FAR, -Math.round(o * .3) - 40, 0);
  LX.drawImage(MID, -Math.round(o * .6) - 60, 0);
  /* windows flicker a little */
  WINS.forEach(w => { const sx = w.x - Math.round(o * .6) - 60; if (sx < -10 || sx > LW) return; if (noise1(t * 1.5 + w.ph, 3) < .3) px(LX, mix(P.win, "#000000", .35), sx, w.y, 8, 9); });
  LX.drawImage(NEAR, -o, 0);
  return o;
}
setupKit({
  accent: () => P.accent,
  load(spec) {
    P = PX_PALETTES[spec.palette] || PX_PALETTES.lantern;
    LR = cv(LW, LH); LX = LR.getContext("2d");
    TS = cv(540, 960); TSX = TS.getContext("2d"); TS2 = cv(540, 960); TS2X = TS2.getContext("2d");
    buildWorld(hash(spec.title || "pixel"), spec.scenes.length);
    spec.scenes.forEach(sc => [sc.prop, ...(sc.items || []).map(i => i.prop)].forEach(n => { [110, 120, 92, 80, 100, 56, 40].forEach(z => sprite(iconName(n), z)); }));
  },
  draw(x, t) {
    const { i, sc, lt } = sceneAt(t), dur = sc.end - sc.start, l = lt + (i === 0 ? HOOK_PREROLL : 0), pan = .7;
    let cam = sceneCam(i, l);
    if (i > 0 && lt < pan && ownChange(i)) { const prev = S.scenes[i - 1]; cam = lerp(sceneCam(i - 1, prev.end - prev.start), cam, ease(lt / pan)); }
    const o = drawWorld(cam, t), glows = [];
    /* the stage of this scene, in world space on the street */
    const stageX = camX(i) - o - LW / 2;
    LX.save(); LX.translate(Math.round(stageX), 0);
    if (sc.type === "journey") {
      const js = journeyState(sc, l), items = sc.items.slice(0, 4), base = LW / 2 - STOP_GAP * 1.5;
      items.forEach((it, j) => {
        const sx = base + j * STOP_GAP; px(LX, "#1a1020", sx - 1, GY - 40, 3, 40); px(LX, "#7a5a3a", sx, GY - 39, 1, 39);
        px(LX, "#1a1020", sx - 14, GY - 52, 29, 16); px(LX, j <= js.reached ? P.accent : "#8a7a6a", sx - 13, GY - 51, 27, 14);
        if (j <= js.reached) { const s = sprite(it.prop || sc.prop, 56); LX.drawImage(s, Math.round(sx - s.width / 2), GY - 118 + Math.round(Math.sin(t * 3 + j) * 2)); glows.push(bloom(sx + stageX, GY - 78, 80, P.light, .16)); }
      });
      hero(LX, base + js.u * STOP_GAP - 22, GY + 6, t, js.walking, 1, js.reached >= js.n - 1);
    } else (DRAW[sc.type] || DRAW.focus)(LX, sc, l, t, o, glows);
    LX.restore();
    glows.forEach(g => { if (sc.type !== "journey") g.cx += stageX; });
    /* up-scale with hard pixels */
    const zc = zoomOf(sc, lt), look = (c, k) => { if (zc) { c.scale(k, k); MV.apply(c, zc, W / 2, H / 2); c.scale(1 / k, 1 / k); } };
    x.save(); look(x, 1); x.imageSmoothingEnabled = false; x.drawImage(LR, 0, 0, W, H); x.imageSmoothingEnabled = true; x.restore();
    /* tilt-shift: blurred copy faded in at the top and bottom */
    TSX.save(); look(TSX, .5); TSX.filter = "blur(4px)"; TSX.drawImage(LR, 0, 0, 540, 960); TSX.filter = "none"; TSX.restore();
    TS2X.globalCompositeOperation = "copy"; TS2X.drawImage(TS, 0, 0); TS2X.globalCompositeOperation = "destination-in";
    const m = TS2X.createLinearGradient(0, 0, 0, 960); m.addColorStop(0, "rgba(0,0,0,1)"); m.addColorStop(.3, "rgba(0,0,0,0)"); m.addColorStop(.7, "rgba(0,0,0,0)"); m.addColorStop(.86, "rgba(0,0,0,1)");
    TS2X.fillStyle = m; TS2X.fillRect(0, 0, 540, 960); TS2X.globalCompositeOperation = "source-over";
    x.drawImage(TS2, 0, 0, W, H);
    /* bloom: lanterns and glowing props */
    x.save(); look(x, 1); x.globalCompositeOperation = "lighter";
    LAMPS.forEach(L => {
      const sx = (L.x - Math.round(o * L.layer) - (L.layer < 1 ? 60 : 0)) * SC, sy = L.y * SC;
      if (sx < -200 || sx > W + 200) return;
      const fl = .8 + .2 * noise1(t * 3 + L.x, 7), r = 120 * L.r * fl, g = x.createRadialGradient(sx, sy, 0, sx, sy, r);
      g.addColorStop(0, rgba(L.c || P.light, .5)); g.addColorStop(1, rgba(L.c || P.light, 0)); x.fillStyle = g; x.fillRect(sx - r, sy - r, r * 2, r * 2);
    });
    glows.forEach(gl => { const cx = gl.cx * SC, cy = gl.cy * SC, r = gl.r * 2; const g = x.createRadialGradient(cx, cy, 0, cx, cy, r); g.addColorStop(0, rgba(gl.c, gl.a)); g.addColorStop(1, rgba(gl.c, 0)); x.fillStyle = g; x.fillRect(cx - r, cy - r, r * 2, r * 2); });
    /* bokeh + embers */
    BOKEH.forEach(b => { const bx = ((b.x - cam * SC * 1.3) % (W + 300) + W + 300) % (W + 300) - 150, by = (b.y - t * b.v + H * 2) % H, g = x.createRadialGradient(bx, by, b.r * .6, bx, by, b.r); g.addColorStop(0, rgba(b.c, b.a * (.7 + .3 * Math.sin(t + b.ph)))); g.addColorStop(1, rgba(b.c, 0)); x.fillStyle = g; x.beginPath(); x.arc(bx, by, b.r, 0, Math.PI * 2); x.fill(); });
    x.restore();
    const v = x.createRadialGradient(W / 2, H / 2, H * .3, W / 2, H / 2, H * .75); v.addColorStop(0, "rgba(0,0,0,0)"); v.addColorStop(1, "rgba(10,0,20,.45)"); x.fillStyle = v; x.fillRect(0, 0, W, H);
    /* full-res UI */
    const io = inOut(lt, dur, .35, .3);
    x.save(); x.globalAlpha = io.o; ui(x, sc, l, t); headline(x, sc, l); x.restore();
    CAP.plate = (x, b) => win(x, 50, b.y - 50, W - 100, b.h + 100, 1);
    drawCaption(x, captionAt(sc, lt), W / 2, 1580, CAP);
  },
});

/* ------------------------------------------------------------------ full-res UI per scene */
function itemWin(x, text, cx, cy, w, k, num = null, active = true, t = 0) {
  if (k <= 0 || !text) return;
  const fit = fitText(x, text, w - 80 - (num ? 60 : 0), 2, 50, 30, UI, "bold"), h = fit.lines.length * fit.px * 1.15 + 50;
  x.save(); x.globalAlpha *= clamp(k); win(x, cx - w / 2, cy - h / 2, w, h);
  setFont(x, fit.px, UI, "bold"); x.textBaseline = "middle"; x.textAlign = "left";
  let tx = cx - w / 2 + 40;
  if (num) { x.fillStyle = active && Math.sin(t * 8) > -.3 ? P.accent : "rgba(255,255,255,.35)"; x.beginPath(); x.moveTo(tx, cy - 16); x.lineTo(tx + 24, cy); x.lineTo(tx, cy + 16); x.fill(); tx += 50; }
  x.fillStyle = "#1a1020"; fit.lines.forEach((ln, li) => x.fillText(ln, tx + 3, cy + (li - (fit.lines.length - 1) / 2) * fit.px * 1.15 + 4));
  x.fillStyle = active ? "#ffffff" : "rgba(255,255,255,.6)"; fit.lines.forEach((ln, li) => x.fillText(ln, tx, cy + (li - (fit.lines.length - 1) / 2) * fit.px * 1.15));
  x.restore();
}
function ui(x, sc, lt, t) {
  const items = sc.items || [], times = sc._times || [];
  if (sc.type === "list" && sc.view === "solo") {
    const j = items.slice(0, 4).reduce((m, _, q) => lt >= (times[q] ?? q) - .1 ? q : m, -1);
    if (j >= 0) itemWin(x, items[j].text, W / 2, 1365, 820, (lt - (times[j] ?? j) + .1) / .25, String(j + 1), true, t);
  } else if (sc.type === "list") {
    const n = Math.min(4, items.length), rowH = 132, h = n * rowH + 60, top = 560;
    win(x, 90, top, W - 180, h, clamp(lt / .3));
    const act = items.reduce((m, _, j) => lt >= (times[j] ?? j) ? j : m, -1);
    items.slice(0, 4).forEach((it, j) => {
      const k = clamp((lt - (times[j] ?? j)) / .3), cy = top + 30 + rowH * (j + .5);
      if (k <= 0) return;
      x.save(); x.globalAlpha *= k;
      if (j === act && Math.sin(t * 8) > -.3) { x.fillStyle = P.accent; x.beginPath(); x.moveTo(130, cy - 18); x.lineTo(158, cy); x.lineTo(130, cy + 18); x.fill(); }
      const s = sprite(it.prop || sc.prop, 40); x.imageSmoothingEnabled = false; x.drawImage(s, 180, cy - s.height * 1.15, s.width * 2.3, s.height * 2.3); x.imageSmoothingEnabled = true;
      const fit = fitText(x, it.text, W - 180 - 330, 2, 56, 34, UI, "bold"); setFont(x, fit.px, UI, "bold"); x.textBaseline = "middle"; x.textAlign = "left";
      fit.lines.forEach((ln, li) => { const yy = cy + (li - (fit.lines.length - 1) / 2) * fit.px * 1.1; x.fillStyle = "#1a1020"; x.fillText(ln, 313, yy + 4); x.fillStyle = j === act ? "#ffffff" : "rgba(255,255,255,.7)"; x.fillText(ln, 310, yy); });
      x.restore();
    });
  }
  if (sc.type === "compare") {
    const two = items.length >= 2 ? items : [{ text: items[0]?.text }, { text: "" }];
    [0, 1].forEach(j => itemWin(x, two[j]?.text, j ? 810 : 270, 1365, 440, (lt - (times[j] ?? j * .8)) / .3));
    const vk = outBack((lt - (times[1] ?? .8)) / .5);
    if (vk > 0) { x.save(); x.translate(W / 2, 830); x.scale(vk, vk); pixText(x, [{ w: "VS", em: true }], 0, 0, 120, { fill: "#fff", em: P.accent }); x.restore(); }
  }
  if (sc.type === "stat") {
    const st = sc.stat || {}, v = Number(st.value) || 0, k = statCount(sc, lt, Math.abs(v) < 10 ? 1 : ease((lt - .25) / 1.3)), dec = Math.abs(v) < 10 && v % 1 ? 1 : 0;
    const txt = `${st.prefix || ""}${numText(v * k, dec, v)}${st.suffix || ""}`, pk = statSize(sc, lt, outBack(lt / .45));
    x.save(); x.translate(W / 2, 680 - Math.max(0, 1 - lt / .45) * 60); x.scale(pk, pk);
    let p0 = 240; setFont(PTX, p0 / 2, UIB, "900"); while (p0 > 100 && PTX.measureText(txt).width > 470) { p0 -= 10; setFont(PTX, p0 / 2, UIB, "900"); }
    pixText(x, [{ w: txt, em: true }], 0, 0, p0, { fill: "#fff", em: P.accent }); x.restore();
    if (st.label) itemWin(x, st.label, W / 2, 1365, 860, (lt - .8) / .35);
  }
  if (sc.type === "journey") {
    const js = journeyState(sc, lt);
    if (js.reached >= 0) itemWin(x, items[js.reached]?.text, W / 2, 1365, 760, (lt - times[js.reached]) / .3, String(js.reached + 1), true, t);
  }
  if (sc.type === "outro") {
    const k = clamp((lt - .5) / .3);
    if (k > 0) { const lab = (sc.cta || "Follow for more"); itemWin(x, lab, W / 2, 1365, 700, k, "1", true, t); }
  }
}
