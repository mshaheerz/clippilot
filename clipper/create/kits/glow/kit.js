/* Flat Glow kit: dark gradient, neon flat icons that draw themselves on, bloom via layered shadows,
   eased motion, bold kinetic captions. Canvas 2D only. */
"use strict";
const GLOW_PALETTES = {
  cyber: { bg: ["#0a0620", "#1b0b40"], a: "#00e5ff", b: "#ff3df2", c: "#ffe14d" },
  sunset: { bg: ["#170510", "#3a0c26"], a: "#ff8a3d", b: "#ff3d81", c: "#ffe14d" },
  aqua: { bg: ["#03131d", "#072b3d"], a: "#3dfcff", b: "#3dff9e", c: "#b39bff" },
  lime: { bg: ["#061204", "#0f2b14"], a: "#b6ff3d", b: "#3dffd2", c: "#ffe14d" },
  royal: { bg: ["#07071d", "#181642"], a: "#8c9cff", b: "#ff6bd6", c: "#5ef1ff" },
};
const HEAD_FONT = '"Arial Black","Segoe UI Black","Nirmala UI",' + FONT_UI;
const BODY_FONT = '"Bahnschrift","Segoe UI","Nirmala UI",' + FONT_UI;
let P = GLOW_PALETTES.cyber, PARTS = [];

const NEON = { g: "#4dff88", w: "#ffb066", u: "#4fc3ff", r: "#ff5a5a", y: "#ffe14a", o: "#ff9d3a", p: "#ff86c0", m: "#b8c8e8", k: "#8fa2d8", n: "#ffd9ae" };  /* the natural slots, bright enough to glow */
function slot(k, i = 0) { return k === "a" ? P.a : k === "b" ? P.b : k === "c" ? P.c : NEON[k] || [P.a, P.b, P.c][i % 3]; }

/* ------------------------------------------------------------------ background */
function background(x, t) {
  const g = x.createLinearGradient(0, 0, 0, H); g.addColorStop(0, P.bg[0]); g.addColorStop(1, P.bg[1]);
  x.fillStyle = g; x.fillRect(0, 0, W, H);
  /* soft colour blobs drifting */
  [[P.a, .22, 0], [P.b, .18, 1], [P.c, .08, 2]].forEach(([c, al, i]) => {
    const bx = W * (.5 + .38 * Math.sin(t * .13 + i * 2.1)), by = H * (.42 + .25 * Math.cos(t * .11 + i * 1.7)), r = 620 + 80 * Math.sin(t * .3 + i);
    const rg = x.createRadialGradient(bx, by, 0, bx, by, r); rg.addColorStop(0, rgba(c, al)); rg.addColorStop(1, rgba(c, 0));
    x.fillStyle = rg; x.fillRect(0, 0, W, H);
  });
  /* perspective floor grid */
  x.save(); x.globalAlpha = .22; x.strokeStyle = P.a; x.lineWidth = 2;
  const hz = 1560;
  for (let i = -10; i <= 10; i++) { x.beginPath(); x.moveTo(W / 2 + i * 40, hz); x.lineTo(W / 2 + i * 260, H); x.stroke(); }
  for (let j = 0; j < 9; j++) { const k = ((j + (t * .35) % 1) / 9), y = hz + Math.pow(k, 2.2) * (H - hz); x.globalAlpha = .22 * k + .03; x.beginPath(); x.moveTo(0, y); x.lineTo(W, y); x.stroke(); }
  x.restore();
  const fade = x.createLinearGradient(0, hz - 40, 0, hz + 140); fade.addColorStop(0, rgba(P.bg[1], 1)); fade.addColorStop(1, rgba(P.bg[1], 0));
  x.fillStyle = fade; x.fillRect(0, hz - 40, W, 180);
  /* particles */
  for (const p of PARTS) {
    const y = ((p.y - t * p.v) % 1 + 1) % 1 * H, xx = p.x * W + Math.sin(t * p.w + p.ph) * 22, tw = .35 + .65 * Math.abs(Math.sin(t * p.tw + p.ph));
    x.fillStyle = rgba(p.c, .55 * tw); x.beginPath(); x.arc(xx, y, p.r, 0, Math.PI * 2); x.fill();
  }
}

/* ------------------------------------------------------------------ neon pieces */
/* a neon icon centred at (cx, cy), size px wide; k = draw-on progress 0..1 */
function glowIcon(x, name, cx, cy, size, k = 1, tint = null, glow = 1) {
  const parts = ICONS[iconName(name)], s = size / 100, a0 = x.globalAlpha;
  x.save(); x.translate(cx - size / 2, cy - size / 2); x.scale(s, s); x.lineCap = "round"; x.lineJoin = "round";
  parts.forEach((pt, i) => {
    const info = pathInfo(pt.d), c = NEON[pt.f] || tint || slot(pt.f || "a", i), kk = clamp(k * 1.25 - i * .25 / parts.length);
    if (kk <= 0) return;
    if (pt.f && kk > .5) {
      const fk = clamp((kk - .5) * 2);
      x.fillStyle = rgba(slot(pt.f, i), .22 * fk); x.fill(info.p2d);
    }
    const lw = 4.2 * (pt.w || 1);
    x.setLineDash([info.len * kk + .01, info.len + 10]);
    x.strokeStyle = c; x.lineWidth = lw * 1.6; x.shadowColor = c; x.shadowBlur = 34 * glow; x.globalAlpha = a0 * .55; x.stroke(info.p2d);
    x.globalAlpha = a0; x.shadowBlur = 14 * glow; x.lineWidth = lw; x.stroke(info.p2d);
    x.shadowBlur = 0; x.strokeStyle = mix(c, "#ffffff", .7); x.lineWidth = lw * .38; x.stroke(info.p2d);
  });
  x.restore();
}
function neonRect(x, X, Y, w, h, r, c, alpha = 1, fill = .08) {
  x.save(); x.globalAlpha *= alpha;
  x.beginPath(); x.roundRect(X, Y, w, h, r);
  x.fillStyle = rgba(c, fill); x.fill();
  x.strokeStyle = c; x.lineWidth = 5; x.shadowColor = c; x.shadowBlur = 28; x.stroke();
  x.shadowBlur = 0; x.strokeStyle = mix(c, "#ffffff", .65); x.lineWidth = 1.8; x.stroke();
  x.restore();
}
function neonText(x, text, cx, cy, px, c, family = HEAD_FONT, weight = "900", align = "center") {
  setFont(x, px, family, weight); x.textAlign = align; x.textBaseline = "middle";
  x.shadowColor = c; x.shadowBlur = 30; x.fillStyle = c; x.fillText(text, cx, cy);
  x.shadowBlur = 0; x.fillStyle = mix(c, "#ffffff", .75); x.fillText(text, cx, cy);
}
function rings(x, cx, cy, r, t, c) {
  for (let i = 0; i < 3; i++) {
    const k = ((t * .45 + i / 3) % 1);
    x.strokeStyle = rgba(c, .45 * (1 - k)); x.lineWidth = 4; x.beginPath(); x.arc(cx, cy, r * (.75 + k * .6), 0, Math.PI * 2); x.stroke();
  }
}

/* ------------------------------------------------------------------ headline + captions */
function headline(x, sc, lt, y = 330) {
  if (!sc.caption) return;
  const lay = layoutWords(x, sc.caption, 950, 3, 108, 62, HEAD_FONT, "900");
  const n = lay.lines.length, lh = lay.px * 1.12, top = y - (n - 1) * lh / 2;
  setFont(x, lay.px, HEAD_FONT, "900"); x.textBaseline = "middle"; x.textAlign = "left";
  lay.lines.forEach((ln, li) => {
    const k = outCubic((lt - li * .09) / .5);
    if (k <= 0) return;
    let px = W / 2 - lay.lw[li] / 2; const py = top + li * lh + (1 - k) * 40;
    x.save(); x.globalAlpha *= k;
    ln.forEach(o => {
      const c = o.em ? P.c : "#ffffff";
      x.shadowColor = o.em ? P.c : P.a; x.shadowBlur = o.em ? 36 : 22; x.fillStyle = c; x.fillText(o.w, px, py);
      x.shadowBlur = 0; if (o.em) { x.fillStyle = mix(P.c, "#ffffff", .5); x.fillText(o.w, px, py); }
      px += o.ww + lay.sp;
    });
    x.restore();
  });
}
const CAP = { family: HEAD_FONT, weight: "900", px: 80, minPx: 54, maxW: 920, fill: "#ffffff", active: null, stroke: "rgba(5,0,20,.75)", strokeW: 14, upper: true, activeScale: 1.08, futureAlpha: .4 };
function captions(x, sc, lt) {
  const cap = captionAt(sc, lt);
  if (!cap) return;
  CAP.active = P.c; CAP.shadow = rgba(P.a, .55); CAP.shadowBlur = 24; CAP.shadowY = 0;
  if (S.lang && S.lang !== "en") CAP.upper = false;
  drawCaption(x, cap, W / 2, 1405, CAP);
}

/* ------------------------------------------------------------------ scene types */
const actor = (x, prop, U, k) => glowIcon(x, prop, 0, 0, U, k, null, 1.1);
const actOut = (x, sc, lt, dur, t, cy, U) => MV.stage(x, sc, lt, dur, t, W / 2, cy, U, actor, { ink: P.a, hot: P.c });
const stopsOf = n => Array.from({ length: n }, (_, j) => [j % 2 ? 790 : 290, 660 + j * (580 / (Math.max(2, n) - 1))]);
let CAMNOW = null;
const near = y => CAMNOW ? MV.room(CAMNOW, y) : 1;
function soloLabel(x, text, cx, k, j) {
  const c = [P.a, P.b, P.c, P.a][j], fit = fitText(x, text, 780, 2, 76, 44, HEAD_FONT, "900"), h = fit.lines.length * fit.px * 1.14 + 50;
  setFont(x, fit.px, HEAD_FONT, "900"); const w = Math.max(...fit.lines.map(l => x.measureText(l).width)) + 90;
  x.save(); x.translate(cx, 1225); x.scale(lerp(.6, 1, outBack(k)), lerp(.6, 1, outBack(k))); neonRect(x, -w / 2, -h / 2, w, h, 34, c, 1, .16);
  setFont(x, fit.px, HEAD_FONT, "900"); x.fillStyle = "#ffffff"; x.textAlign = "center"; x.textBaseline = "middle"; fit.lines.forEach((l, li) => x.fillText(l, 0, (li - (fit.lines.length - 1) / 2) * fit.px * 1.14 + 4)); x.restore();
  neonText(x, String(j + 1), 150, 640, 120, c);
}
const DRAW = {
  title(x, sc, lt, dur, t) {
    const k = outCubic(lt / 1.1), cy = 880 + Math.sin(t * 1.3) * 14;
    rings(x, W / 2, cy, 300, t, P.a);
    if (sc.act) actOut(x, sc, lt, dur, t, cy, 480); else glowIcon(x, sc.prop, W / 2, cy, lerp(360, 480, outBack(lt / .8)), k, null, 1.1);
  },
  focus(x, sc, lt, dur, t) {
    const cy = 880 + Math.sin(t * 1.1) * 12, r = 300;
    x.save(); x.translate(W / 2, cy); x.rotate(t * .25); x.setLineDash([18, 22]); x.strokeStyle = rgba(P.b, .7); x.lineWidth = 5; x.shadowColor = P.b; x.shadowBlur = 20;
    x.beginPath(); x.arc(0, 0, r * outCubic(lt / .7), 0, Math.PI * 2); x.stroke(); x.setLineDash([]);
    for (let i = 0; i < 3; i++) { const a = t * .8 + i * 2.09; x.fillStyle = [P.a, P.b, P.c][i]; x.shadowColor = x.fillStyle; x.beginPath(); x.arc(Math.cos(a) * r, Math.sin(a) * r, 14, 0, Math.PI * 2); x.fill(); }
    x.restore();
    if (sc.act) actOut(x, sc, lt, dur, t, cy, 430); else glowIcon(x, sc.prop, W / 2, cy, 400, outCubic(lt / 1.2));
  },
  list(x, sc, lt, dur, t) {
    if (sc.view === "solo") { rings(x, W / 2, 860, 270, t, P.a); soloList(x, sc, lt, 860, 430, actor, soloLabel); return; }
    const items = sc.items.slice(0, 4), n = Math.max(1, items.length), gap = 26;
    const top = 620, total = 640, ch = Math.min(190, (total - gap * (n - 1)) / n);
    const y0 = top + (total - (ch * n + gap * (n - 1))) / 2;
    items.forEach((it, j) => {
      const at = sc._times[j] ?? 0, k = outCubic((lt - at) / .45);
      const c = [P.a, P.b, P.c, P.a][j], y = y0 + j * (ch + gap), dx = (1 - k) * 140;
      if (k < 1) { /* waiting slot: a dim card with its number */
        x.save(); x.globalAlpha *= (1 - k) * outCubic(lt / .4) * .5;
        x.setLineDash([14, 14]); x.strokeStyle = rgba(c, .8); x.lineWidth = 4; x.beginPath(); x.roundRect(70, y, W - 140, ch, 34); x.stroke(); x.setLineDash([]);
        neonText(x, String(j + 1), 70 + ch * .62, y + ch / 2 + 4, ch * .5, c); x.restore();
      }
      if (k <= 0) return;
      const latest = j === items.length - 1 || lt < (sc._times[j + 1] ?? 1e9);
      x.save(); x.globalAlpha *= k * (latest ? 1 : .7); x.translate(dx, 0);
      neonRect(x, 70, y, W - 140, ch, 34, c, 1, latest ? .14 : .06);
      glowIcon(x, it.prop || sc.prop, 70 + ch * .62, y + ch / 2, ch * .62, outCubic((lt - at) / .7), c, .8);
      const fit = fitText(x, it.text, W - 140 - ch * 1.3 - 40, 2, 62, 38, BODY_FONT, "bold");
      setFont(x, fit.px, BODY_FONT, "bold"); x.fillStyle = "#ffffff"; x.textAlign = "left"; x.textBaseline = "middle";
      fit.lines.forEach((l, li) => x.fillText(l, 70 + ch * 1.25, y + ch / 2 + (li - (fit.lines.length - 1) / 2) * fit.px * 1.12));
      x.restore();
    });
  },
  compare(x, sc, lt, dur, t) {
    const items = sc.items.length >= 2 ? sc.items.slice(0, 2) : [{ text: sc.items[0]?.text || "", prop: sc.prop }, { text: "", prop: "question" }];
    items.forEach((it, j) => {
      const at = sc._times[j] ?? j * .8, k = outBack((lt - at) / .55);
      if (k <= 0) return;
      const c = j ? P.b : P.a, X = j ? 560 : 60;
      x.save(); x.globalAlpha *= clamp(k); x.translate(X + 230, 900); x.scale(k, k); x.translate(-(X + 230), -900);
      neonRect(x, X, 640, 460, 540, 40, c, 1, .1);
      glowIcon(x, it.prop || sc.prop, X + 230, 830, 250, outCubic((lt - at) / .9), c);
      const fit = fitText(x, it.text, 400, 3, 56, 34, BODY_FONT, "bold");
      setFont(x, fit.px, BODY_FONT, "bold"); x.fillStyle = "#fff"; x.textAlign = "center"; x.textBaseline = "middle";
      fit.lines.forEach((l, li) => x.fillText(l, X + 230, 1060 + (li - (fit.lines.length - 1) / 2) * fit.px * 1.12));
      x.restore();
    });
    const vk = outBack((lt - (sc._times[1] ?? .8)) / .5);
    if (vk > 0) {
      x.save(); x.translate(W / 2, 910); x.scale(vk, vk);
      x.fillStyle = P.bg[1]; x.beginPath(); x.arc(0, 0, 74, 0, Math.PI * 2); x.fill();
      x.strokeStyle = P.c; x.lineWidth = 6; x.shadowColor = P.c; x.shadowBlur = 30; x.stroke(); x.shadowBlur = 0;
      neonText(x, "VS", 0, 4, 62, P.c); x.restore();
    }
  },
  stat(x, sc, lt, dur, t) {
    const st = sc.stat || {}, v = Number(st.value) || 0, k = statCount(sc, lt, Math.abs(v) < 10 ? 1 : ease((lt - .25) / 1.3));
    const dec = Math.abs(v) < 10 && v % 1 ? 1 : 0, shown = numText(v * k, dec, v);
    const cy = 880, r = 330;
    x.save(); x.lineCap = "round";
    x.strokeStyle = rgba(P.a, .15); x.lineWidth = 26; x.beginPath(); x.arc(W / 2, cy, r, 0, Math.PI * 2); x.stroke();
    x.strokeStyle = P.a; x.shadowColor = P.a; x.shadowBlur = 30; x.beginPath(); x.arc(W / 2, cy, r, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * k * .999); x.stroke();
    x.restore();
    const txt = `${st.prefix || ""}${shown}${st.suffix || ""}`;
    const fit = fitText(x, txt, 560, 1, 230, 90, HEAD_FONT, "900");
    x.save(); const pk = statSize(sc, lt, outBack((lt - .1) / .5)); x.translate(W / 2, cy); x.scale(pk, pk);
    neonText(x, txt, 0, -10, fit.px, P.c); x.restore();
    if (st.label) {
      const lk = outCubic((lt - .9) / .5); x.save(); x.globalAlpha *= lk;
      const lf = fitText(x, st.label.toUpperCase(), 860, 2, 54, 34, BODY_FONT, "bold");
      setFont(x, lf.px, BODY_FONT, "bold"); x.fillStyle = "#fff"; x.textAlign = "center"; x.textBaseline = "middle";
      lf.lines.forEach((l, li) => x.fillText(l, W / 2, 1265 + li * lf.px * 1.1 - (lf.lines.length - 1) * lf.px * .55));
      x.restore();
    }
    glowIcon(x, sc.prop, W / 2, cy + 175, 110, outCubic(lt / .8), P.b, .7);
  },
  journey(x, sc, lt, dur, t) {
    const items = sc.items.slice(0, 4), n = Math.max(2, items.length);
    const pts = stopsOf(items.length);
    let d = `M${pts[0][0]} ${pts[0][1]}`;
    for (let j = 1; j < pts.length; j++) { const [ax, ay] = pts[j - 1], [bx, by] = pts[j]; d += ` C${ax} ${(ay + by) / 2} ${bx} ${(ay + by) / 2} ${bx} ${by}`; }
    const info = pts.length > 1 ? pathInfo(d) : null;
    const reached = items.reduce((m, _, j) => lt >= (sc._times[j] ?? 0) ? j : m, -1);
    let prog = 0;
    if (info && reached >= 0) {
      const t0 = sc._times[reached], t1 = sc._times[reached + 1] ?? (t0 + 1);
      prog = clamp((reached + clamp((lt - t0) / Math.max(.3, t1 - t0)) * (reached < items.length - 1 ? 1 : 0)) / (items.length - 1));
      x.save(); x.lineCap = "round";
      x.setLineDash([16, 18]); x.strokeStyle = rgba(P.a, .25); x.lineWidth = 6; x.stroke(info.p2d);
      x.setLineDash([info.len * prog + .01, info.len + 10]); x.strokeStyle = P.a; x.shadowColor = P.a; x.shadowBlur = 26; x.lineWidth = 9; x.stroke(info.p2d);
      x.restore();
      const p = info.pts[Math.min(info.pts.length - 1, Math.round(prog * (info.pts.length - 1)))];
      x.save(); x.fillStyle = "#fff"; x.shadowColor = P.c; x.shadowBlur = 40; x.beginPath(); x.arc(p[0], p[1], 16, 0, Math.PI * 2); x.fill(); x.restore();
    }
    items.forEach((it, j) => {
      const at = sc._times[j] ?? 0, k = outBack((lt - at) / .5);
      const [px, py] = pts[j], c = [P.a, P.b, P.c, P.a][j], on = k > 0;
      x.save(); x.globalAlpha *= (on ? 1 : .35) * near(py);
      x.fillStyle = P.bg[0]; x.beginPath(); x.arc(px, py, 92, 0, Math.PI * 2); x.fill();
      x.strokeStyle = on ? c : rgba(c, .5); x.lineWidth = 6; x.shadowColor = c; x.shadowBlur = on ? 30 : 0; x.stroke(); x.shadowBlur = 0;
      if (on) glowIcon(x, it.prop || sc.prop, px, py, 112 * clamp(k, 0, 1.2), outCubic((lt - at) / .7), c, .7);
      x.restore();
      if (on) {
        const right = px < W / 2, tx = right ? px + 120 : px - 120, fit = fitText(x, it.text, 400, 2, 50, 32, BODY_FONT, "bold");
        x.save(); x.globalAlpha *= clamp(k) * near(py); setFont(x, fit.px, BODY_FONT, "bold"); x.fillStyle = "#fff"; x.textAlign = right ? "left" : "right"; x.textBaseline = "middle";
        fit.lines.forEach((l, li) => x.fillText(l, tx, py + (li - (fit.lines.length - 1) / 2) * fit.px * 1.12)); x.restore();
      }
    });
  },
  outro(x, sc, lt, dur, t) {
    const cy = 820 + Math.sin(t * 1.4) * 10;
    rings(x, W / 2, cy, 240, t, P.b);
    if (sc.act) actOut(x, sc, lt, dur, t, cy, 370); else glowIcon(x, sc.prop || "bell", W / 2, cy, 360, outCubic(lt / 1), null, 1.1);
    const k = outBack((lt - .5) / .6);
    if (k > 0) {
      const pulse = 1 + .04 * Math.sin(t * 6);
      x.save(); x.translate(W / 2, 1180); x.scale(k * pulse, k * pulse);
      const label = (sc.cta || "FOLLOW FOR MORE").toUpperCase(), fit = fitText(x, label, 640, 1, 64, 40, HEAD_FONT, "900");
      setFont(x, fit.px, HEAD_FONT, "900"); const tw = x.measureText(label).width + 110;
      x.beginPath(); x.roundRect(-tw / 2, -62, tw, 124, 62); x.fillStyle = P.b; x.shadowColor = P.b; x.shadowBlur = 50; x.fill(); x.shadowBlur = 0;
      x.fillStyle = "#fff"; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText(label, 0, 4);
      x.restore();
    }
  },
};

/* ------------------------------------------------------------------ frame */
const camOf = (sc, lt) => sceneCamera(sc, lt, sc.type === "journey" ? stopsOf(Math.min(4, sc.items.length)).map(([a, y]) => [a < W / 2 ? 500 : 580, y]) : sc.type === "compare" ? [[290, 900], [790, 900]] : null, sc.type === "compare" ? 1.45 : 1.28);
function drawScene(x, i, t) {
  const sc = S.scenes[i], lt0 = t - sc.start, dur = sc.end - sc.start, io = inOut(lt0, dur, .4, .3);
  const lt = lt0 + (i === 0 ? HOOK_PREROLL : 0);  /* the very first frame already shows the hook */
  x.save(); x.globalAlpha = io.o;
  const zoom = 1 + .025 * clamp(lt / dur);
  CAMNOW = camOf(sc, lt0);
  if (CAMNOW) MV.apply(x, CAMNOW); else { x.translate(W / 2, H / 2); x.scale(zoom, zoom); x.translate(-W / 2, -H / 2); }
  (DRAW[sc.type] || DRAW.focus)(x, sc, lt, dur, t);
  x.restore();
  x.save(); x.globalAlpha = io.o; headline(x, sc, lt); x.restore();
  captions(x, sc, lt0);
}
setupKit({
  accent: () => P.a,
  load(spec) {
    P = GLOW_PALETTES[spec.palette] || GLOW_PALETTES.cyber;
    const R = rnd(hash(spec.title || "glow"));
    PARTS = Array.from({ length: 70 }, () => ({ x: R(), y: R(), v: .01 + R() * .03, w: .3 + R(), ph: R() * 6.28, tw: .5 + R() * 2, r: 1.5 + R() * 3.5, c: [P.a, P.b, P.c, "#ffffff"][Math.floor(R() * 4)] }));
    spec.scenes.forEach(sc => { pathInfo; Object.values(ICONS[iconName(sc.prop)]).forEach(p => pathInfo(p.d)); });
  },
  draw(x, t) {
    const { i, sc, lt } = sceneAt(t), c = camOf(sc, lt);
    x.save(); if (c) MV.far(x, c); background(x, t); x.restore();
    drawScene(x, i, t);
    /* light sweep on a scene change */
    if (i > 0 && lt < .35 && ownChange(i)) {
      const k = lt / .35, sx = lerp(-400, W + 400, k);
      const g = x.createLinearGradient(sx - 200, 0, sx + 200, 0); g.addColorStop(0, "rgba(255,255,255,0)"); g.addColorStop(.5, rgba(P.a, .22)); g.addColorStop(1, "rgba(255,255,255,0)");
      x.fillStyle = g; x.fillRect(0, 0, W, H);
    }
  },
});
