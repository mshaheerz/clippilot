/* Glossy Space kit: deep space with a painted nebula and parallax stars, rim-lit glossy planets (gas
   bands, craters, ice) that turn slowly, glass orbs for the props, a warp jump between scenes and a slow
   push in. Canvas 2D only. */
"use strict";
const SP_PALETTES = {
  deep: { bg: ["#02030a", "#0b1236"], neb: ["#3b2a8a", "#1f5fbf", "#7a2a8a"], a: "#6fd3ff", b: "#b88cff", c: "#ffd36b", planets: [["#e8b48a", "#c9805a", "#f3d9b8", "#a5603f"], ["#7fb2ff", "#3f6fd8", "#c9e2ff", "#2a4aa0"], ["#bfa2ff", "#7a5ad8", "#e6dcff", "#4f3a9a"]] },
  ember: { bg: ["#0a0206", "#2a0a1a"], neb: ["#8a2a4a", "#c8562a", "#5a1a6a"], a: "#ff9d5c", b: "#ff5ca0", c: "#ffe08a", planets: [["#ffb36b", "#e0602a", "#ffe0b0", "#a0381a"], ["#ff8fb0", "#c83a6a", "#ffd0e0", "#801a40"], ["#ffd27a", "#d89a2a", "#fff0c0", "#9a6a1a"]] },
  aurora: { bg: ["#010a0a", "#06232a"], neb: ["#1a7a6a", "#2a4a9a", "#1a5a3a"], a: "#5cffc8", b: "#5cb8ff", c: "#e8ff8a", planets: [["#8affd8", "#2ab890", "#d8fff0", "#1a7a5a"], ["#8ac8ff", "#3a7ad8", "#d8ecff", "#1a4a90"], ["#d8ff8a", "#8ac83a", "#f0ffd0", "#4a7a1a"]] },
};
const HEAD = '"Segoe UI Black","Arial Black","Nirmala UI",' + FONT_UI;
const BODY = '"Segoe UI Semibold","Segoe UI","Nirmala UI",' + FONT_UI;
let P = SP_PALETTES.deep, NEB = null, STARS = [], TEX = [];

/* ------------------------------------------------------------------ backdrop */
function makeNebula(seed) {
  const w = 300, h = 520, c = document.createElement("canvas"); c.width = w; c.height = h;
  const x = c.getContext("2d"), R = rnd(seed);
  x.globalCompositeOperation = "lighter";
  for (let i = 0; i < 70; i++) {
    const bx = R() * w, by = R() * h, r = 30 + R() * 110, col = P.neb[Math.floor(R() * P.neb.length)];
    const g = x.createRadialGradient(bx, by, 0, bx, by, r); g.addColorStop(0, rgba(col, .16 + R() * .12)); g.addColorStop(1, rgba(col, 0));
    x.fillStyle = g; x.fillRect(0, 0, w, h);
  }
  /* dark dust lanes */
  x.globalCompositeOperation = "source-over";
  for (let i = 0; i < 18; i++) {
    const bx = R() * w, by = R() * h, r = 20 + R() * 60, g = x.createRadialGradient(bx, by, 0, bx, by, r);
    g.addColorStop(0, rgba(P.bg[0], .35)); g.addColorStop(1, rgba(P.bg[0], 0)); x.fillStyle = g; x.fillRect(0, 0, w, h);
  }
  return c;
}
function backdrop(x, t, i, zoom) {
  const g = x.createLinearGradient(0, 0, W * .3, H); g.addColorStop(0, P.bg[1]); g.addColorStop(1, P.bg[0]);
  x.fillStyle = g; x.fillRect(0, 0, W, H);
  const off = (i * 260 + t * 6) % (W * .6);
  x.save(); x.globalAlpha = .95; x.imageSmoothingQuality = "high";
  x.drawImage(NEB, -160 - off * .25, -200 + Math.sin(t * .05) * 30, W * 1.5 * zoom, H * 1.25 * zoom); x.restore();
  STARS.forEach(s => {
    const px = ((s.x * W * 1.4 - (i * 180 + t * 10) * s.z) % (W * 1.4) + W * 1.4) % (W * 1.4) - W * .2;
    const py = s.y * H, tw = .55 + .45 * Math.sin(t * s.tw + s.ph);
    x.fillStyle = rgba(s.c, s.a * tw); x.beginPath(); x.arc(W / 2 + (px - W / 2) * zoom, H / 2 + (py - H / 2) * zoom, s.r * s.z, 0, Math.PI * 2); x.fill();
    if (s.r > 2.2) { x.fillStyle = rgba(s.c, .18 * tw); x.fillRect(px - 10 * s.z, py - .6, 20 * s.z, 1.2); x.fillRect(px - .6, py - 10 * s.z, 1.2, 20 * s.z); }
  });
}

/* ------------------------------------------------------------------ glossy planets */
function makeTex(kind, cols, seed) {
  const w = 512, h = 256, c = document.createElement("canvas"); c.width = w; c.height = h;
  const x = c.getContext("2d"), R = rnd(seed);
  if (kind === 0) {  /* gas giant: wavy bands and a storm */
    for (let y = 0; y < h; y++) {
      const v = Math.sin(y * .09 + noise1(y * .05, seed) * 4) * .5 + .5, k = noise1(y * .3, seed + 3);
      x.fillStyle = mix(mix(cols[0], cols[1], v), cols[2], k * .45); x.fillRect(0, y, w, 1);
    }
    for (let i = 0; i < 40; i++) { const y = R() * h, l = 40 + R() * 160; x.strokeStyle = rgba(R() < .5 ? cols[2] : cols[3], .25); x.lineWidth = 1 + R() * 3; x.beginPath(); x.moveTo(R() * w, y); x.bezierCurveTo(R() * w, y + 6, R() * w, y - 6, R() * w + l, y); x.stroke(); }
    x.fillStyle = rgba(cols[3], .75); x.beginPath(); x.ellipse(w * .3, h * .62, 34, 16, 0, 0, Math.PI * 2); x.fill();
    x.strokeStyle = rgba(cols[2], .6); x.lineWidth = 4; x.stroke();
  } else if (kind === 1) {  /* rocky: speckles and craters */
    x.fillStyle = cols[1]; x.fillRect(0, 0, w, h);
    for (let i = 0; i < 900; i++) { x.fillStyle = rgba(R() < .5 ? cols[0] : cols[3], .18); x.beginPath(); x.arc(R() * w, R() * h, 2 + R() * 14, 0, Math.PI * 2); x.fill(); }
    for (let i = 0; i < 46; i++) {
      const cx = R() * w, cy = 20 + R() * (h - 40), r = 4 + Math.pow(R(), 2) * 26;
      x.fillStyle = rgba(cols[3], .55); x.beginPath(); x.arc(cx, cy, r, 0, Math.PI * 2); x.fill();
      x.strokeStyle = rgba(cols[2], .55); x.lineWidth = Math.max(1.5, r * .18); x.beginPath(); x.arc(cx + r * .12, cy + r * .12, r, Math.PI * .9, Math.PI * 1.9); x.stroke();
    }
  } else {  /* ice: pale with long streaks */
    const g = x.createLinearGradient(0, 0, 0, h); g.addColorStop(0, cols[2]); g.addColorStop(.5, cols[0]); g.addColorStop(1, cols[2]);
    x.fillStyle = g; x.fillRect(0, 0, w, h);
    for (let i = 0; i < 70; i++) { x.strokeStyle = rgba(i % 3 ? "#ffffff" : cols[1], .3); x.lineWidth = 1 + R() * 2.5; x.beginPath(); const y = R() * h; x.moveTo(R() * w, y); x.quadraticCurveTo(R() * w, y + (R() - .5) * 40, R() * w, y + (R() - .5) * 30); x.stroke(); }
  }
  /* copy the left edge onto the right so it wraps */
  return c;
}
/* planet at (cx, cy) radius r; kind 0 gas, 1 rock, 2 ice; la = light angle (where the sun is) */
function planet(x, cx, cy, r, n, t, opt = {}) {
  const kind = n % 3, cols = P.planets[n % P.planets.length], tex = TEX[n % TEX.length], la = opt.la ?? -2.3, ring = opt.ring;
  const lx = Math.cos(la), ly = Math.sin(la);
  /* atmosphere glow */
  const ag = x.createRadialGradient(cx, cy, r * .9, cx, cy, r * 1.35); ag.addColorStop(0, rgba(cols[0], .45)); ag.addColorStop(1, rgba(cols[0], 0));
  x.fillStyle = ag; x.beginPath(); x.arc(cx, cy, r * 1.35, 0, Math.PI * 2); x.fill();
  if (ring) drawRing(x, cx, cy, r, cols, true);
  x.save(); x.beginPath(); x.arc(cx, cy, r, 0, Math.PI * 2); x.clip();
  x.translate(cx, cy); x.rotate(opt.tilt ?? -.3);
  const tw = r * 4, scroll = ((t * r * .06 * (opt.spin ?? 1)) % tw + tw) % tw;
  x.drawImage(tex, -r - scroll, -r, tw, r * 2); x.drawImage(tex, -r - scroll + tw, -r, tw, r * 2);
  x.rotate(-(opt.tilt ?? -.3)); x.translate(-cx, -cy);
  /* limb darkening and the night side */
  const sh = x.createRadialGradient(cx + lx * r * .45, cy + ly * r * .45, r * .1, cx + lx * r * .1, cy + ly * r * .1, r * 1.45);
  sh.addColorStop(0, "rgba(255,255,255,.18)"); sh.addColorStop(.45, "rgba(0,0,0,0)"); sh.addColorStop(.78, "rgba(0,0,8,.62)"); sh.addColorStop(1, "rgba(0,0,8,.92)");
  x.fillStyle = sh; x.fillRect(cx - r, cy - r, r * 2, r * 2);
  x.restore();
  /* rim light on the sun side + glossy highlight */
  x.save(); x.globalCompositeOperation = "lighter";
  x.strokeStyle = rgba(mix(cols[2], "#ffffff", .4), .85); x.lineWidth = r * .04; x.shadowColor = cols[0]; x.shadowBlur = r * .25;
  x.beginPath(); x.arc(cx, cy, r * .985, la - 1.25, la + 1.25); x.stroke(); x.shadowBlur = 0;
  const hx = cx + lx * r * .48, hy = cy + ly * r * .48, hg = x.createRadialGradient(hx, hy, 0, hx, hy, r * .42);
  hg.addColorStop(0, "rgba(255,255,255,.42)"); hg.addColorStop(1, "rgba(255,255,255,0)");
  x.fillStyle = hg; x.beginPath(); x.ellipse(hx, hy, r * .42, r * .3, la + Math.PI / 2, 0, Math.PI * 2); x.fill();
  x.restore();
  if (ring) drawRing(x, cx, cy, r, cols, false);
}
function drawRing(x, cx, cy, r, cols, back) {
  x.save(); x.translate(cx, cy); x.rotate(-.32);
  [[1.35, .18, .55], [1.62, .1, .4], [1.86, .14, .3]].forEach(([k, w, a]) => {
    x.strokeStyle = rgba(cols[2], back ? a * .6 : a); x.lineWidth = r * w;
    x.beginPath(); x.ellipse(0, 0, r * k, r * k * .26, 0, back ? Math.PI : 0, back ? Math.PI * 2 : Math.PI); x.stroke();
  });
  x.restore();
}
/* a glossy glass orb with an icon */
function orb(x, cx, cy, r, icon, col, k = 1) {
  if (k <= 0) return;
  x.save(); x.translate(cx, cy); x.scale(k, k);
  x.shadowColor = col; x.shadowBlur = r * .7;
  const g = x.createRadialGradient(-r * .35, -r * .45, r * .1, 0, 0, r); g.addColorStop(0, mix(col, "#ffffff", .55)); g.addColorStop(.6, col); g.addColorStop(1, mix(col, "#000020", .55));
  x.fillStyle = g; x.beginPath(); x.arc(0, 0, r, 0, Math.PI * 2); x.fill(); x.shadowBlur = 0;
  flatIcon(x, icon, 0, r * .04, r * 1.18, { a: "#ffffff", b: mix(col, "#ffffff", .65), c: mix(col, "#000030", .4) }, mix(col, "#000030", .6), 5.5, 1);
  const hl = x.createLinearGradient(0, -r, 0, -r * .1); hl.addColorStop(0, "rgba(255,255,255,.65)"); hl.addColorStop(1, "rgba(255,255,255,0)");
  x.fillStyle = hl; x.beginPath(); x.ellipse(0, -r * .52, r * .7, r * .42, 0, 0, Math.PI * 2); x.fill();
  x.strokeStyle = "rgba(255,255,255,.55)"; x.lineWidth = 3; x.beginPath(); x.arc(0, 0, r - 1.5, 0, Math.PI * 2); x.stroke();
  x.restore();
}
/* frosted glass panel */
function glass(x, X, Y, w, h, r, col, a = 1) {
  x.save(); x.globalAlpha *= a;
  const g = x.createLinearGradient(X, Y, X, Y + h); g.addColorStop(0, "rgba(255,255,255,.16)"); g.addColorStop(1, "rgba(255,255,255,.05)");
  x.fillStyle = g; x.beginPath(); x.roundRect(X, Y, w, h, r); x.fill();
  const b = x.createLinearGradient(X, Y, X + w, Y + h); b.addColorStop(0, rgba(col, .95)); b.addColorStop(1, "rgba(255,255,255,.25)");
  x.strokeStyle = b; x.lineWidth = 3; x.shadowColor = col; x.shadowBlur = 18; x.stroke();
  x.restore();
}
function glossText(x, text, cx, cy, px, col, family = HEAD) {
  setFont(x, px, family, "900"); x.textAlign = "center"; x.textBaseline = "middle";
  const g = x.createLinearGradient(0, cy - px * .5, 0, cy + px * .5); g.addColorStop(0, "#ffffff"); g.addColorStop(.55, mix(col, "#ffffff", .35)); g.addColorStop(1, col);
  x.shadowColor = col; x.shadowBlur = px * .3; x.fillStyle = g; x.fillText(text, cx, cy); x.shadowBlur = 0;
}

/* ------------------------------------------------------------------ headline + captions */
function headline(x, sc, lt) {
  if (!sc.caption) return;
  const lay = layoutWords(x, sc.caption, 940, 3, 104, 60, HEAD, "900"), n = lay.lines.length, lh = lay.px * 1.12, top = 320 - (n - 1) * lh / 2;
  setFont(x, lay.px, HEAD, "900"); x.textBaseline = "middle"; x.textAlign = "left";
  lay.lines.forEach((ln, li) => {
    const k = outCubic((lt - li * .1) / .6);
    if (k <= 0) return;
    let px = W / 2 - lay.lw[li] / 2; const py = top + li * lh;
    x.save(); x.globalAlpha *= k; x.translate(0, (1 - k) * 30);
    ln.forEach(o => {
      const g = x.createLinearGradient(0, py - lay.px * .5, 0, py + lay.px * .5);
      if (o.em) { g.addColorStop(0, "#ffffff"); g.addColorStop(.5, P.c); g.addColorStop(1, mix(P.c, P.b, .5)); } else { g.addColorStop(0, "#ffffff"); g.addColorStop(1, mix("#ffffff", P.a, .45)); }
      x.shadowColor = o.em ? P.c : P.a; x.shadowBlur = o.em ? 34 : 20; x.fillStyle = g; x.fillText(o.w, px, py); px += o.ww + lay.sp;
    });
    x.restore();
  });
}
const CAP = { family: HEAD, weight: "900", px: 80, minPx: 54, maxW: 920, fill: "#ffffff", active: null, stroke: "rgba(2,4,20,.85)", strokeW: 14, upper: true, activeScale: 1.08, futureAlpha: .45 };

/* ------------------------------------------------------------------ scene types */
const actor = (x, prop, U) => orb(x, 0, 0, U * .5, prop, P.a, 1);
const actOut = (x, sc, lt, dur, t, cy, U) => MV.stage(x, sc, lt, dur, t, W / 2, cy, U, (x, prop, u, k, p) => orb(x, 0, 0, u * .5, prop, p.p ? P.b : P.a, 1), { ink: "#dfe8ff", hot: P.c });
const stopsOf = n => Array.from({ length: n }, (_, j) => [j % 2 ? 760 : 320, 640 + j * (560 / (n - 1))]);
const camOf = (sc, lt) => sceneCamera(sc, lt, sc.type === "journey" ? stopsOf(Math.max(2, Math.min(4, sc.items.length))).map(([a, y]) => [a < W / 2 ? 500 : 580, y]) : sc.type === "compare" ? [[290, 930], [790, 930]] : null, sc.type === "compare" ? 1.4 : 1.28);
let CAMNOW = null;
const near = y => CAMNOW ? MV.room(CAMNOW, y) : 1;
function soloLabel(x, text, cx, k, j) {
  const c = [P.a, P.b, P.c, P.a][j], fit = fitText(x, text, 780, 2, 74, 44, HEAD, "900"), h = fit.lines.length * fit.px * 1.14 + 50; setFont(x, fit.px, HEAD, "900");
  const w = Math.max(...fit.lines.map(l => x.measureText(l).width)) + 100, s = lerp(.6, 1, outBack(k));
  x.save(); x.translate(cx, 1225); x.scale(s, s); glass(x, -w / 2, -h / 2, w, h, 40, c); setFont(x, fit.px, HEAD, "900"); x.fillStyle = "#fff"; x.textAlign = "center"; x.textBaseline = "middle";
  fit.lines.forEach((l, li) => x.fillText(l, 0, (li - (fit.lines.length - 1) / 2) * fit.px * 1.14 + 4)); x.restore();
  glossText(x, String(j + 1), 150, 640, 130, c);
}
const DRAW = {
  title(x, sc, lt, dur, t, i) {
    const cy = 900, r = 320;
    if (sc.act) {  /* the planet waits behind, the props play in front */
      planet(x, W / 2 + (sc.flip ? -1 : 1) * 270, 760, r * .56 * lerp(.9, 1, outCubic(lt / 1.2)), i, t, { ring: true });
      actOut(x, sc, lt, dur, t, cy + 20, 380); return;
    }
    planet(x, W / 2, cy, r * lerp(.9, 1, outCubic(lt / 1.2)), i, t, { ring: true });
    const a = t * .7, ox = Math.cos(a) * 420, oy = Math.sin(a) * 110, front = Math.sin(a) > 0;
    orb(x, W / 2 + ox, cy + 60 + oy, 120 * (front ? 1 : .8), sc.prop, P.a, outBack(lt / .7));
  },
  focus(x, sc, lt, dur, t, i) {
    planet(x, sc.flip ? W - 160 : 160, 1560, 560, i + 1, t, { la: -1.2, spin: .5 });
    const cy = 840 + Math.sin(t * 1.2) * 14;
    for (let q = 0; q < 2; q++) { x.save(); x.translate(W / 2, cy); x.rotate(t * (q ? -.4 : .3)); x.strokeStyle = rgba(q ? P.b : P.a, .55); x.lineWidth = 3; x.setLineDash([4, 16]); x.beginPath(); x.ellipse(0, 0, 300 + q * 60, 300 + q * 60, 0, 0, Math.PI * 2 * outCubic(lt / 1)); x.stroke(); x.restore(); }
    if (sc.act) actOut(x, sc, lt, dur, t, cy, 420); else orb(x, W / 2, cy, 210, sc.prop, P.a, outBack(lt / .7));
  },
  list(x, sc, lt, dur, t, i) {
    planet(x, 990, 1330, 210, i, t, { ring: true, la: -2.6 });
    if (sc.view === "solo") { soloList(x, sc, lt, 860, 420, actor, soloLabel); return; }
    const items = sc.items.slice(0, 4), n = Math.max(1, items.length), gap = 30, top = 640, total = 660, ch = Math.min(180, (total - gap * (n - 1)) / n);
    const y0 = top + (total - (ch * n + gap * (n - 1))) / 2;
    items.forEach((it, j) => {
      const at = sc._times[j] ?? 0, k = outCubic((lt - at) / .45), y = y0 + j * (ch + gap), c = [P.a, P.b, P.c, P.a][j];
      if (k <= 0) { glass(x, 80, y, W - 160, ch, ch / 2, c, .25 * outCubic(lt / .5)); return; }
      const latest = j === items.length - 1 || lt < (sc._times[j + 1] ?? 1e9);
      x.save(); x.globalAlpha *= latest ? 1 : .75; x.translate((1 - k) * -160, 0); x.globalAlpha *= k;
      glass(x, 80, y, W - 160, ch, ch / 2, c);
      orb(x, 80 + ch / 2, y + ch / 2, ch * .42, it.prop || sc.prop, c, outBack((lt - at) / .5));
      const fit = fitText(x, it.text, W - 160 - ch - 60, 2, 60, 36, BODY, "bold");
      setFont(x, fit.px, BODY, "bold"); x.fillStyle = "#ffffff"; x.textAlign = "left"; x.textBaseline = "middle";
      fit.lines.forEach((l, li) => x.fillText(l, 80 + ch + 24, y + ch / 2 + (li - (fit.lines.length - 1) / 2) * fit.px * 1.12));
      x.restore();
    });
  },
  compare(x, sc, lt, dur, t, i) {
    const items = sc.items.length >= 2 ? sc.items.slice(0, 2) : [{ text: sc.items[0]?.text || "", prop: sc.prop }, { text: "", prop: "question" }];
    items.forEach((it, j) => {
      const at = sc._times[j] ?? j * .8, k = outBack((lt - at) / .6);
      if (k <= 0) return;
      const cx = j ? 790 : 290, cy = 880, c = j ? P.b : P.a;
      x.save(); x.globalAlpha *= clamp(k); x.translate(cx, cy); x.scale(k, k); x.translate(-cx, -cy);
      planet(x, cx, cy, 175, i + j, t, { la: j ? -1.0 : -2.2, spin: j ? -1 : 1 });
      orb(x, cx + 120, cy + 120, 78, it.prop || sc.prop, c);
      x.restore();
      x.save(); x.globalAlpha *= clamp(k);
      const fit = fitText(x, it.text, 420, 2, 54, 34, BODY, "bold"); setFont(x, fit.px, BODY, "bold");
      const tw = Math.max(...fit.lines.map(l => x.measureText(l).width)) + 60, th = fit.lines.length * fit.px * 1.15 + 34;
      glass(x, cx - tw / 2, 1170 - th / 2, tw, th, 24, c);
      x.fillStyle = "#fff"; x.textAlign = "center"; x.textBaseline = "middle";
      fit.lines.forEach((l, li) => x.fillText(l, cx, 1170 + (li - (fit.lines.length - 1) / 2) * fit.px * 1.15));
      x.restore();
    });
    const vk = outBack((lt - (sc._times[1] ?? .8)) / .5);
    if (vk > 0) { x.save(); x.translate(W / 2, 880); x.scale(vk, vk); glossText(x, "VS", 0, 0, 96, P.c); x.restore(); }
  },
  stat(x, sc, lt, dur, t, i) {
    const st = sc.stat || {}, v = Number(st.value) || 0, k = statCount(sc, lt, Math.abs(v) < 10 ? 1 : ease((lt - .25) / 1.4)), dec = Math.abs(v) < 10 && v % 1 ? 1 : 0;
    const cy = 900, r = 260;
    planet(x, W / 2, cy, r, i, t, { la: -2.0 });
    x.save(); x.lineCap = "round"; x.globalCompositeOperation = "lighter";
    x.strokeStyle = rgba(P.a, .18); x.lineWidth = 16; x.beginPath(); x.arc(W / 2, cy, r + 70, 0, Math.PI * 2); x.stroke();
    x.strokeStyle = P.a; x.shadowColor = P.a; x.shadowBlur = 30; x.beginPath(); x.arc(W / 2, cy, r + 70, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * clamp(k) * .999); x.stroke();
    const ang = -Math.PI / 2 + Math.PI * 2 * clamp(k); x.fillStyle = "#fff"; x.beginPath(); x.arc(W / 2 + Math.cos(ang) * (r + 70), cy + Math.sin(ang) * (r + 70), 14, 0, Math.PI * 2); x.fill();
    x.restore();
    const txt = `${st.prefix || ""}${numText(v * k, dec, v)}${st.suffix || ""}`;
    const fit = fitText(x, txt, 2 * r - 40, 1, 200, 70, HEAD, "900"), pk = statSize(sc, lt, outBack((lt - .1) / .5));
    x.save(); x.translate(W / 2, cy); x.scale(pk, pk); x.fillStyle = "rgba(2,4,20,.35)"; x.beginPath(); x.ellipse(0, 0, fit.px * 2, fit.px * .7, 0, 0, Math.PI * 2); x.fill(); glossText(x, txt, 0, 0, fit.px, P.c); x.restore();
    if (st.label) {
      const lk = outCubic((lt - .9) / .5), lf = fitText(x, st.label, 820, 2, 52, 34, BODY, "bold");
      x.save(); x.globalAlpha *= lk; setFont(x, lf.px, BODY, "bold");
      const tw = Math.max(...lf.lines.map(l => x.measureText(l).width)) + 70, th = lf.lines.length * lf.px * 1.15 + 36;
      glass(x, W / 2 - tw / 2, 1290 - th / 2, tw, th, th / 2, P.b);
      x.fillStyle = "#fff"; x.textAlign = "center"; x.textBaseline = "middle"; lf.lines.forEach((l, li) => x.fillText(l, W / 2, 1290 + (li - (lf.lines.length - 1) / 2) * lf.px * 1.15)); x.restore();
    }
  },
  journey(x, sc, lt, dur, t, i) {
    const items = sc.items.slice(0, 4), n = Math.max(2, items.length);
    const pts = stopsOf(n);
    let d = `M${pts[0][0]} ${pts[0][1]}`;
    for (let j = 1; j < n; j++) { const [ax, ay] = pts[j - 1], [bx, by] = pts[j]; d += ` C${ax + (bx - ax) * .1} ${(ay + by) / 2 + 40} ${bx - (bx - ax) * .1} ${(ay + by) / 2 - 40} ${bx} ${by}`; }
    const info = pathInfo(d), times = sc._times;
    const reached = items.reduce((m, _, j) => lt >= (times[j] ?? j) ? j : m, -1);
    let prog = 0;
    if (reached >= 0) { const t0 = times[reached], t1 = times[reached + 1] ?? t0 + 1; prog = clamp((reached + (reached < n - 1 ? ease(clamp((lt - t0) / Math.max(.4, t1 - t0 - .1))) : 0)) / (n - 1)); }
    x.save(); x.lineCap = "round"; x.setLineDash([6, 18]); x.strokeStyle = rgba(P.a, .45); x.lineWidth = 5; x.stroke(info.p2d);
    x.setLineDash([info.len * prog + .01, info.len + 10]); x.strokeStyle = P.c; x.shadowColor = P.c; x.shadowBlur = 24; x.lineWidth = 8; x.stroke(info.p2d); x.restore();
    items.forEach((it, j) => {
      const at = times[j] ?? j, k = outBack((lt - at) / .5), [px, py] = pts[j], on = k > 0;
      x.save(); x.globalAlpha *= (on ? 1 : .45) * near(py); planet(x, px, py, 78, i + j, t, { la: -2.2 }); x.restore();
      if (on) {
        x.save(); x.globalAlpha *= near(py); orb(x, px + (j % 2 ? -72 : 72), py - 56, 46, it.prop || sc.prop, [P.a, P.b, P.c, P.a][j], clamp(k, 0, 1.2)); x.restore();
        const right = px < W / 2, tx = right ? px + 120 : px - 120, fit = fitText(x, it.text, 380, 2, 50, 32, BODY, "bold");
        x.save(); x.globalAlpha *= clamp(k) * near(py); setFont(x, fit.px, BODY, "bold"); x.fillStyle = "#fff"; x.textAlign = right ? "left" : "right"; x.textBaseline = "middle"; x.shadowColor = "rgba(0,0,0,.8)"; x.shadowBlur = 12;
        fit.lines.forEach((l, li) => x.fillText(l, tx, py + 20 + (li - (fit.lines.length - 1) / 2) * fit.px * 1.12)); x.restore();
      }
    });
    if (reached >= 0) {
      const pi = Math.round(prog * (info.pts.length - 1)), p = info.pts[pi], q = info.pts[Math.min(info.pts.length - 1, pi + 3)], pr = info.pts[Math.max(0, pi - 3)];
      x.save(); x.translate(p[0], p[1]); x.rotate(Math.atan2(q[1] - pr[1], q[0] - pr[0]) + Math.PI / 2);
      x.globalCompositeOperation = "lighter"; const fl = x.createRadialGradient(0, 50, 0, 0, 50, 60); fl.addColorStop(0, rgba(P.c, .9)); fl.addColorStop(1, rgba(P.b, 0)); x.fillStyle = fl; x.beginPath(); x.ellipse(0, 55, 22 + Math.sin(t * 30) * 4, 60, 0, 0, Math.PI * 2); x.fill();
      x.globalCompositeOperation = "source-over"; flatIcon(x, "rocket", 0, 0, 100, { a: "#ffffff", b: P.b, c: P.a }, "#1a1d3a", 5); x.restore();
    }
  },
  outro(x, sc, lt, dur, t, i) {
    planet(x, W / 2, 820, 250, i, t, { ring: true });
    orb(x, W / 2 + 230, 640, 92, sc.prop || "bell", P.b, outBack((lt - .3) / .6));
    const k = outBack((lt - .5) / .6);
    if (k > 0) {
      const pulse = 1 + .04 * Math.sin(t * 6), lab = (sc.cta || "FOLLOW FOR MORE").toUpperCase(), fit = fitText(x, lab, 640, 1, 64, 40, HEAD, "900");
      x.save(); x.translate(W / 2, 1200); x.scale(k * pulse, k * pulse); setFont(x, fit.px, HEAD, "900"); const tw = x.measureText(lab).width + 120;
      const g = x.createLinearGradient(0, -62, 0, 62); g.addColorStop(0, mix(P.b, "#ffffff", .35)); g.addColorStop(.5, P.b); g.addColorStop(1, mix(P.b, "#000020", .35));
      x.shadowColor = P.b; x.shadowBlur = 50; x.fillStyle = g; x.beginPath(); x.roundRect(-tw / 2, -62, tw, 124, 62); x.fill(); x.shadowBlur = 0;
      const hl = x.createLinearGradient(0, -62, 0, 0); hl.addColorStop(0, "rgba(255,255,255,.55)"); hl.addColorStop(1, "rgba(255,255,255,0)"); x.fillStyle = hl; x.beginPath(); x.roundRect(-tw / 2 + 10, -56, tw - 20, 56, 50); x.fill();
      x.fillStyle = "#fff"; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText(lab, 0, 4); x.restore();
    }
  },
};

/* ------------------------------------------------------------------ frame */
setupKit({
  accent: () => P.b,
  load(spec) {
    P = SP_PALETTES[spec.palette] || SP_PALETTES.deep;
    const seed = hash(spec.title || "space"), R = rnd(seed);
    NEB = makeNebula(seed);
    STARS = Array.from({ length: 260 }, () => ({ x: R(), y: R(), z: [.4, .7, 1.2][Math.floor(R() * 3)], r: .8 + Math.pow(R(), 3) * 2.8, a: .5 + R() * .5, tw: 1 + R() * 3, ph: R() * 6.28, c: R() < .8 ? "#ffffff" : [P.a, P.b, P.c][Math.floor(R() * 3)] }));
    TEX = P.planets.map((cols, k) => makeTex(k % 3, cols, seed + k));
    spec.scenes.forEach(sc => [sc.prop, ...(sc.items || []).map(i => i.prop), "rocket"].forEach(n => ICONS[iconName(n)].forEach(p => pathInfo(p.d))));
  },
  draw(x, t) {
    const { i, sc, lt } = sceneAt(t), dur = sc.end - sc.start, l = lt + (i === 0 ? HOOK_PREROLL : 0);
    const c = CAMNOW = camOf(sc, lt), zoom = c ? 1 : 1 + .05 * ease(clamp(l / dur)), warp = i > 0 && lt < .45 && ownChange(i) ? 1 - lt / .45 : 0;
    x.save(); if (c) MV.far(x, c, .35); backdrop(x, t, i, zoom); x.restore();
    if (warp > 0) {  /* warp jump: stars stretch toward the centre */
      const R = rnd(i * 77);
      x.save(); x.globalCompositeOperation = "lighter"; x.lineCap = "round";
      for (let s = 0; s < 120; s++) { const a = R() * 6.28, d0 = 80 + R() * 900, len = warp * (120 + R() * 500); x.strokeStyle = rgba(s % 4 ? "#ffffff" : P.a, .5 * warp); x.lineWidth = 1 + R() * 3; x.beginPath(); x.moveTo(W / 2 + Math.cos(a) * d0, H / 2 + Math.sin(a) * d0); x.lineTo(W / 2 + Math.cos(a) * (d0 + len), H / 2 + Math.sin(a) * (d0 + len)); x.stroke(); }
      x.restore();
    }
    const io = inOut(lt, dur, .45, .3);
    x.save(); x.globalAlpha = io.o * (warp > 0 ? 1 - warp * .9 : 1);
    x.translate(W / 2, H / 2); x.scale(zoom * (1 + warp * .25), zoom * (1 + warp * .25)); x.translate(-W / 2, -H / 2);
    if (c) MV.apply(x, c);
    (DRAW[sc.type] || DRAW.focus)(x, sc, l, dur, t, i);
    x.restore();
    x.save(); x.globalAlpha = io.o; headline(x, sc, l); x.restore();
    CAP.active = P.c; CAP.shadow = rgba(P.a, .6); CAP.shadowBlur = 22; CAP.shadowY = 0;
    if (S.lang && S.lang !== "en") CAP.upper = false;
    drawCaption(x, captionAt(sc, lt), W / 2, 1430, CAP);
  },
});
