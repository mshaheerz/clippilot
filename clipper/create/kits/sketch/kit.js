/* Sketchbook kit: procedural paper, hand-drawn ink lines that draw themselves on (with wobble and a
   pencil double line), marker highlights, doodle icons, handwritten captions. Canvas 2D only. */
"use strict";
const SK_PALETTES = {
  classic: { paper: "#f6f1e4", ink: "#25252b", a: "#ffd23f", b: "#ff8fab", c: "#7cc6ff" },
  warm: { paper: "#f8ead6", ink: "#3a2a1e", a: "#ffb347", b: "#ff7f6e", c: "#9ad17a" },
  mint: { paper: "#edf4ec", ink: "#1f2d2a", a: "#8fe0a8", b: "#ffd166", c: "#8ec5ff" },
};
const HAND = '"Segoe Print","Ink Free","Comic Sans MS","Nirmala UI",' + FONT_UI;
const HAND2 = '"Ink Free","Segoe Print","Comic Sans MS","Nirmala UI",' + FONT_UI;
let P = SK_PALETTES.classic, PAPER = null;

function slot(k, i = 0) { return k === "a" ? P.a : k === "b" ? P.b : k === "c" ? P.c : NATURAL[k] || [P.a, P.b, P.c][i % 3]; }

/* ------------------------------------------------------------------ paper */
function makePaper(seed) {
  const c = document.createElement("canvas"); c.width = W; c.height = H;
  const x = c.getContext("2d"), R = rnd(seed);
  x.fillStyle = P.paper; x.fillRect(0, 0, W, H);
  const img = x.getImageData(0, 0, W, H), d = img.data;
  for (let i = 0; i < d.length; i += 4) {
    const n = (R() - .5) * 16 + (R() < .004 ? -40 : 0);
    d[i] += n; d[i + 1] += n; d[i + 2] += n * .9;
  }
  x.putImageData(img, 0, 0);
  /* fibres */
  x.lineWidth = 1;
  for (let i = 0; i < 260; i++) {
    const fx = R() * W, fy = R() * H, a = R() * 6.28, l = 10 + R() * 40;
    x.strokeStyle = `rgba(120,100,70,${.04 + R() * .06})`; x.beginPath(); x.moveTo(fx, fy); x.quadraticCurveTo(fx + Math.cos(a + 1) * l / 2, fy + Math.sin(a + 1) * l / 2, fx + Math.cos(a) * l, fy + Math.sin(a) * l); x.stroke();
  }
  /* faint dot grid */
  x.fillStyle = "rgba(90,120,170,.16)";
  for (let gy = 40; gy < H; gy += 60) for (let gx = 30; gx < W; gx += 60) { x.beginPath(); x.arc(gx, gy, 2.2, 0, Math.PI * 2); x.fill(); }
  /* vignette */
  const v = x.createRadialGradient(W / 2, H / 2, H * .3, W / 2, H / 2, H * .75); v.addColorStop(0, "rgba(80,60,30,0)"); v.addColorStop(1, "rgba(80,60,30,.22)");
  x.fillStyle = v; x.fillRect(0, 0, W, H);
  return c;
}

/* ------------------------------------------------------------------ ink */
/* a wobbly hand line along pts (any units; the context transform scales it), drawn up to k */
function inkLine(x, pts, k, width, seed, color = P.ink, amp = 1.3) {
  const n = Math.max(2, Math.floor(pts.length * clamp(k)));
  if (k <= 0 || n < 2) return;
  const a0 = x.globalAlpha;
  for (let pass = 0; pass < 2; pass++) {
    x.beginPath();
    for (let i = 0; i < n; i++) {
      const j = noise1(i * .08, seed + pass * 7) - .5, j2 = noise1(i * .08 + 50, seed + pass * 13) - .5;
      const px = pts[i][0] + j * amp * 2 + (pass ? .9 : 0), py = pts[i][1] + j2 * amp * 2 + (pass ? .6 : 0);
      i ? x.lineTo(px, py) : x.moveTo(px, py);
    }
    x.strokeStyle = color; x.globalAlpha = a0 * (pass ? .35 : .92); x.lineWidth = pass ? width * .45 : width; x.stroke();
  }
  x.globalAlpha = a0;
}
/* marker hatch inside a Path2D (icon units), revealed left to right with k */
function markerFill(x, p2d, color, k, seed, box = [0, 0, 100, 100]) {
  if (k <= 0) return;
  x.save(); x.clip(p2d); x.globalCompositeOperation = "multiply";
  x.strokeStyle = color; x.globalAlpha *= .75; x.lineWidth = 11; x.lineCap = "round";
  const [bx, by, bw, bh] = box, R = rnd(seed), end = bx + bw * k + 10;
  x.beginPath();
  for (let sx = bx - 30; sx < end; sx += 9) { x.moveTo(sx, by + bh + 6); x.lineTo(sx + 30 + R() * 6, by - 6); }
  x.stroke(); x.restore();
}
function sketchIcon(x, name, cx, cy, size, k = 1, seed = 1, rot = 0) {
  const parts = ICONS[iconName(name)], s = size / 100;
  x.save(); x.translate(cx, cy); x.rotate(rot); x.scale(s, s); x.translate(-50, -50); x.lineCap = "round"; x.lineJoin = "round";
  parts.forEach((pt, i) => {
    const info = pathInfo(pt.d), kk = clamp(k * 1.3 - i * .3 / parts.length);
    if (pt.f) markerFill(x, info.p2d, slot(pt.f, i), clamp((kk - .45) * 2), seed + i);
    const tot = info.polys.reduce((a, p) => a + p.length, 0); let done = 0;
    info.polys.forEach((poly, pi) => { inkLine(x, poly, clamp((kk * tot - done) / poly.length), 3.4 * (pt.w || 1), seed * 31 + i * 5 + pi, P.ink, 1.1); done += poly.length; });
  });
  x.restore();
}
/* hand-drawn ellipse that overshoots its start, drawn on with k */
function scribbleCircle(x, cx, cy, rx, ry, k, seed, color = P.ink, w = 6) {
  const pts = [], n = 90, R = rnd(seed), a0 = R() * 6.28;
  for (let i = 0; i <= n; i++) { const a = a0 + i / n * Math.PI * 2.15, wob = 1 + (noise1(i * .15, seed) - .5) * .08; pts.push([cx + Math.cos(a) * rx * wob, cy + Math.sin(a) * ry * wob]); }
  x.lineCap = "round"; inkLine(x, pts, k, w, seed, color, 2);
}
function handRect(x, X, Y, w, h, k, seed, color = P.ink, lw = 5) {
  const pts = [], seg = (ax, ay, bx, by) => { for (let i = 0; i <= 20; i++) pts.push([lerp(ax, bx, i / 20), lerp(ay, by, i / 20)]); };
  seg(X, Y, X + w, Y + 2); seg(X + w, Y + 2, X + w - 2, Y + h); seg(X + w - 2, Y + h, X + 1, Y + h - 2); seg(X + 1, Y + h - 2, X, Y);
  x.lineCap = "round"; inkLine(x, pts, k, lw, seed, color, 2);
}
/* marker swipe (highlighter) behind a box, grows left to right */
function swipe(x, X, Y, w, h, k, color, seed) {
  if (k <= 0) return;
  const R = rnd(seed);
  x.save(); x.globalCompositeOperation = "multiply"; x.fillStyle = rgba(color, .8);
  x.beginPath(); x.moveTo(X - 10, Y + h * .15 + R() * 6); x.lineTo(X - 10 + (w + 20) * k, Y + R() * 8); x.lineTo(X - 6 + (w + 20) * k, Y + h - R() * 6); x.lineTo(X - 14, Y + h + R() * 4); x.closePath(); x.fill();
  x.restore();
}
/* text written on left to right (clip sweep), returns nothing */
function writeText(x, text, X, Y, px, k, family = HAND, align = "left", color = P.ink, weight = "bold") {
  if (k <= 0) return;
  setFont(x, px, family, weight); x.textBaseline = "middle"; x.textAlign = align;
  const w = x.measureText(text).width, left = align === "center" ? X - w / 2 : align === "right" ? X - w : X;
  x.save(); x.beginPath(); x.rect(left - 20, Y - px, (w + 40) * clamp(k), px * 2); x.clip();
  x.fillStyle = color; x.fillText(text, X, Y); x.restore();
}

/* ------------------------------------------------------------------ headline + captions */
function headline(x, sc, lt, y = 330) {
  if (!sc.caption) return;
  const lay = layoutWords(x, sc.caption, 930, 3, 100, 60, HAND, "bold");
  const n = lay.lines.length, lh = lay.px * 1.22, top = y - (n - 1) * lh / 2;
  lay.lines.forEach((ln, li) => {
    const k = clamp((lt - li * .35) / .55);
    if (k <= 0) return;
    let px = W / 2 - lay.lw[li] / 2; const py = top + li * lh;
    ln.forEach((o, wi) => {
      if (o.em) swipe(x, px, py - lay.px * .42, o.ww, lay.px * .86, clamp((lt - li * .35 - .3) / .4), P.a, hash(o.w));
      px += o.ww + lay.sp;
    });
    setFont(x, lay.px, HAND, "bold"); x.textBaseline = "middle"; x.textAlign = "left";
    const left = W / 2 - lay.lw[li] / 2;
    x.save(); x.beginPath(); x.rect(left - 20, py - lay.px, (lay.lw[li] + 40) * k, lay.px * 2); x.clip();
    px = left; ln.forEach(o => { x.fillStyle = P.ink; x.fillText(o.w, px, py); px += o.ww + lay.sp; });
    x.restore();
  });
  /* wavy underline */
  const uw = Math.min(700, Math.max(...lay.lw)), uy = top + (n - 1) * lh + lay.px * .72, pts = [];
  for (let i = 0; i <= 60; i++) pts.push([W / 2 - uw / 2 + uw * i / 60, uy + Math.sin(i / 60 * Math.PI * 3) * 6]);
  x.lineCap = "round"; inkLine(x, pts, clamp((lt - n * .35 - .1) / .4), 5, hash(sc.caption), P.ink, 1.5);
}
const CAP = { family: HAND2, weight: "bold", px: 84, minPx: 56, maxW: 920, fill: "#25252b", active: "#25252b", pop: true, activeScale: 1.06, futureAlpha: .3 };
function captions(x, sc, lt) {
  const cap = captionAt(sc, lt);
  if (!cap) return;
  CAP.fill = P.ink; CAP.active = P.ink;
  CAP.word = (x, w, ww, px, cw) => {
    if (cw.active) { x.save(); x.globalCompositeOperation = "multiply"; x.fillStyle = rgba(P.b, .75); x.beginPath(); x.roundRect(-ww / 2 - 12, -px * .45, ww + 24, px * .95, 10); x.fill(); x.restore(); }
    x.globalAlpha = cw.on ? 1 : .3; x.fillStyle = P.ink; x.fillText(w, -ww / 2, 0);
  };
  CAP.plate = (x, b) => {
    x.save(); x.fillStyle = rgba(P.paper, .88); x.shadowColor = "rgba(60,40,10,.18)"; x.shadowBlur = 18; x.shadowOffsetY = 6;
    x.beginPath(); x.roundRect(b.x - 40, b.y - 14, b.w + 80, b.h + 28, 18); x.fill(); x.restore();
  };
  drawCaption(x, cap, W / 2, 1415, CAP);
}

/* ------------------------------------------------------------------ scene types */
function sparkles(x, cx, cy, r, k, seed) {
  if (k <= 0) return;
  const R = rnd(seed);
  for (let i = 0; i < 5; i++) {
    const a = R() * 6.28, d = r * (1 + R() * .3), sx = cx + Math.cos(a) * d, sy = cy + Math.sin(a) * d, s = 14 + R() * 12, kk = clamp(k * 2 - i * .2);
    inkLine(x, [[sx - s, sy], [sx + s, sy]], kk, 4, seed + i); inkLine(x, [[sx, sy - s], [sx, sy + s]], clamp(kk * 2 - 1), 4, seed + i + 9);
  }
}
/* drawn fast enough to act: the lines are there before the action strikes */
const actor = (x, prop, U, k) => sketchIcon(x, prop, 0, 0, U, k, hash(prop || "a"));
const actOut = (x, sc, lt, dur, t, cy, U) => MV.stage(x, sc, lt, dur, t, W / 2, cy, U, actor, { ink: P.ink, hot: "#d2343e", drawn: .9 });
const stopsOf = n => Array.from({ length: n }, (_, j) => [j % 2 ? 790 : 290, 660 + j * (580 / (Math.max(2, n) - 1))]);
const camOf = (sc, lt) => sceneCamera(sc, lt, sc.type === "journey" ? stopsOf(Math.min(4, sc.items.length)).map(([a, y]) => [a < W / 2 ? 500 : 580, y]) : sc.type === "compare" ? [[290, 900], [790, 900]] : null, sc.type === "compare" ? 1.45 : 1.28);
let CAMNOW = null;
const near = y => CAMNOW ? MV.room(CAMNOW, y) : 1;
function soloLabel(x, text, cx, k, j) {
  const fit = fitText(x, text, 820, 2, 84, 46, HAND, "bold"), col = [P.a, P.b, P.c, P.a][j]; setFont(x, fit.px, HAND, "bold");
  fit.lines.forEach((l, li) => { const y = 1215 + (li - (fit.lines.length - 1) / 2) * fit.px * 1.16; setFont(x, fit.px, HAND, "bold"); const w = x.measureText(l).width; swipe(x, cx - w / 2, y - fit.px * .1, w, fit.px * .5, clamp(k * 1.6 - .4), col, li + 3); writeText(x, l, cx, y, fit.px, k, HAND, "center"); });
  scribbleCircle(x, 160, 640, 62, 58, k, j + 5, "#d2343e", 6); writeText(x, String(j + 1), 160, 644, 78, k, HAND, "center", "#d2343e");
}
const DRAW = {
  title(x, sc, lt, dur, t) {
    const rot = Math.sin(t * .8) * .02, k = clamp(lt / 1.5);
    if (sc.act) { actOut(x, sc, lt, dur, t, 880, 480); return; }
    sketchIcon(x, sc.prop, W / 2, 880, 470, k, hash(sc.prop || "t"), rot);
    sparkles(x, W / 2, 880, 290, clamp((lt - 1.4) / .6), hash(sc.caption));
  },
  focus(x, sc, lt, dur, t) {
    if (sc.act) {  /* scribbled lines around whatever happens */
      actOut(x, sc, lt, dur, t, 880, 440);
      if (["float", "beat", "grow", "become"].includes(sc.act)) scribbleCircle(x, W / 2, 880, 330, 315, clamp((lt - (sc.hit + (sc._pre || 0)) - .1) / .6), hash(sc.caption || "c"), P.ink, 6);
      return;
    }
    sketchIcon(x, sc.prop, W / 2, 880, 400, clamp(lt / 1.4), hash(sc.prop || "f"), Math.sin(t * .7) * .02);
    scribbleCircle(x, W / 2, 880, 300, 290, clamp((lt - 1.1) / .7), hash(sc.caption || "c"), P.ink, 6);
    for (let i = 0; i < 3; i++) { const a = -2.4 + i * .35, r1 = 340, r2 = 400, kk = clamp((lt - 1.6 - i * .1) / .3); inkLine(x, [[W / 2 + Math.cos(a) * r1, 880 + Math.sin(a) * r1], [W / 2 + Math.cos(a) * r2, 880 + Math.sin(a) * r2]], kk, 6, i + 3); }
  },
  list(x, sc, lt, dur, t) {
    if (sc.view === "solo") { soloList(x, sc, lt, 860, 440, actor, soloLabel); return; }
    const items = sc.items.slice(0, 4), n = Math.max(1, items.length), rowH = Math.min(170, 640 / n), y0 = 640 + (640 - rowH * n) / 2;
    items.forEach((it, j) => {
      const at = sc._times[j] ?? 0, y = y0 + j * rowH + rowH / 2, k = clamp((lt - at) / .6), seed = hash(it.text) + j;
      handRect(x, 90, y - 38, 76, 76, clamp(lt / .5 - j * .2), seed, P.ink, 5);
      if (k > 0) {
        inkLine(x, [[102, y], [124, y + 22], [176, y - 44]].flatMap((p, i, a) => i ? Array.from({ length: 12 }, (_, s) => [lerp(a[i - 1][0], p[0], s / 11), lerp(a[i - 1][1], p[1], s / 11)]) : []), clamp(k * 2), 9, seed, "#d2343e", 1);
        sketchIcon(x, it.prop || sc.prop, 255, y, Math.min(118, rowH * .75), clamp((lt - at) / .9), seed);
        const fit = fitText(x, it.text, 640, 2, 62, 38, HAND, "bold");
        fit.lines.forEach((l, li) => writeText(x, l, 335, y + (li - (fit.lines.length - 1) / 2) * fit.px * 1.15, fit.px, clamp((lt - at - .15 - li * .3) / .5)));
      }
    });
  },
  compare(x, sc, lt, dur, t) {
    const items = sc.items.length >= 2 ? sc.items.slice(0, 2) : [{ text: sc.items[0]?.text || "", prop: sc.prop }, { text: "", prop: "question" }];
    items.forEach((it, j) => {
      const at = sc._times[j] ?? j * .8, k = outBack((lt - at) / .5);
      if (k <= 0) return;
      const cx = j ? 790 : 290, rot = j ? .035 : -.035, col = j ? P.b : P.c;
      x.save(); x.translate(cx, 900); x.rotate(rot); x.scale(k, k);
      x.fillStyle = rgba(col, .9); x.shadowColor = "rgba(60,40,10,.25)"; x.shadowBlur = 22; x.shadowOffsetY = 10;
      x.beginPath(); x.moveTo(-215, -270); x.lineTo(215, -262); x.lineTo(210, 268); x.lineTo(-212, 262); x.closePath(); x.fill();
      x.shadowColor = "transparent";
      x.fillStyle = "rgba(255,255,255,.35)"; x.fillRect(-60, -290, 120, 40); /* tape */
      sketchIcon(x, it.prop || sc.prop, 0, -60, 250, clamp((lt - at) / 1), hash(it.text) + j);
      const fit = fitText(x, it.text, 380, 3, 54, 34, HAND, "bold");
      fit.lines.forEach((l, li) => writeText(x, l, 0, 150 + (li - (fit.lines.length - 1) / 2) * fit.px * 1.15, fit.px, clamp((lt - at - .3 - li * .25) / .5), HAND, "center"));
      x.restore();
    });
    const vk = clamp((lt - (sc._times[1] ?? .8)) / .5);
    if (vk > 0) { scribbleCircle(x, W / 2, 900, 70, 64, vk, 77, "#d2343e", 6); writeText(x, "vs", W / 2, 902, 64, clamp(vk * 1.5), HAND, "center", "#d2343e"); }
  },
  stat(x, sc, lt, dur, t) {
    const st = sc.stat || {}, v = Number(st.value) || 0, k = statCount(sc, lt, Math.abs(v) < 10 ? 1 : ease((lt - .2) / 1.2));
    const dec = Math.abs(v) < 10 && v % 1 ? 1 : 0, shown = numText(v * k, dec, v);
    const txt = `${st.prefix || ""}${shown}${st.suffix || ""}`, full = `${st.prefix || ""}${numText(v, dec, v)}${st.suffix || ""}`;
    const fit = fitText(x, full, 760, 1, 250, 100, HAND, "bold");
    setFont(x, fit.px, HAND, "bold"); const tw = x.measureText(full).width;
    swipe(x, W / 2 - tw / 2, 880 - fit.px * .3, tw, fit.px * .6, clamp((lt - .1) / .5), P.a, 5);
    const pk = statSize(sc, lt, 1);
    x.save(); x.translate(W / 2, 870); x.scale(pk, pk); writeText(x, txt, 0, 0, fit.px, 1, HAND, "center"); x.restore();
    scribbleCircle(x, W / 2, 875, tw / 2 + 110, fit.px * .78, clamp((lt - 1.2) / .6), 11, "#d2343e", 7);
    if (st.label) {
      const lf = fitText(x, st.label, 860, 2, 60, 38, HAND, "bold");
      lf.lines.forEach((l, li) => writeText(x, l, W / 2, 1150 + li * lf.px * 1.15, lf.px, clamp((lt - 1 - li * .3) / .6), HAND, "center"));
    }
    sketchIcon(x, sc.prop, W / 2, 640, 130, clamp(lt / .8), 3);
  },
  journey(x, sc, lt, dur, t) {
    const items = sc.items.slice(0, 4), n = Math.max(2, items.length);
    const pts = stopsOf(items.length);
    let d = `M${pts[0][0]} ${pts[0][1]}`;
    for (let j = 1; j < pts.length; j++) { const [ax, ay] = pts[j - 1], [bx, by] = pts[j]; d += ` C${ax} ${(ay + by) / 2 + 60} ${bx} ${(ay + by) / 2 - 60} ${bx} ${by}`; }
    if (pts.length > 1) {
      const info = pathInfo(d), reached = items.reduce((m, _, j) => lt >= (sc._times[j] ?? 0) ? j : m, -1);
      const t0 = sc._times[Math.max(0, reached)], t1 = sc._times[reached + 1] ?? (t0 + 1);
      const prog = reached < 0 ? 0 : clamp((reached + (reached < items.length - 1 ? clamp((lt - t0) / Math.max(.3, t1 - t0)) : 0)) / (items.length - 1));
      x.save(); x.setLineDash([22, 18]); x.lineCap = "round"; inkLine(x, info.pts, prog, 6, 21, P.ink, 1.5); x.restore();
    }
    items.forEach((it, j) => {
      const at = sc._times[j] ?? 0, k = clamp((lt - at) / .6), [px, py] = pts[j], seed = hash(it.text) + j;
      x.save(); x.globalAlpha *= near(py);
      x.save(); x.beginPath(); x.arc(px, py, 98, 0, Math.PI * 2); x.fillStyle = P.paper; x.fill(); x.restore();  /* the dashed path stops at the circle */
      scribbleCircle(x, px, py, 92, 88, clamp(lt / .6 - j * .15), seed, P.ink, 5);
      if (k > 0) {
        x.save(); x.beginPath(); x.arc(px, py, 84, 0, Math.PI * 2); x.globalCompositeOperation = "multiply"; x.fillStyle = rgba([P.a, P.b, P.c, P.a][j], .55 * k); x.fill(); x.restore();
        sketchIcon(x, it.prop || sc.prop, px, py, 110, clamp((lt - at) / .8), seed);
        const right = px < W / 2, fit = fitText(x, it.text, 400, 2, 52, 34, HAND, "bold");
        fit.lines.forEach((l, li) => writeText(x, l, right ? px + 120 : px - 120, py + (li - (fit.lines.length - 1) / 2) * fit.px * 1.15, fit.px, clamp((lt - at - .1 - li * .25) / .5), HAND, right ? "left" : "right"));
      }
      x.restore();
    });
  },
  outro(x, sc, lt, dur, t) {
    if (sc.act) actOut(x, sc, lt, dur, t, 800, 370); else sketchIcon(x, sc.prop || "heart", W / 2, 800, 360, clamp(lt / 1.2), 9, Math.sin(t * 1.5) * .04);
    const k = clamp((lt - .6) / .6), label = sc.cta || "Follow for more!";
    const fit = fitText(x, label, 700, 1, 76, 44, HAND, "bold"); setFont(x, fit.px, HAND, "bold"); const tw = x.measureText(label).width;
    swipe(x, W / 2 - tw / 2, 1150 - fit.px * .45, tw, fit.px * .9, k, P.b, 8);
    writeText(x, label, W / 2, 1150, fit.px, clamp((lt - .8) / .6), HAND, "center");
    sparkles(x, W / 2, 800, 250, clamp((lt - 1.2) / .6), 31);
  },
};

/* ------------------------------------------------------------------ frame */
function drawScene(x, i, t, dx = 0) {
  const sc = S.scenes[i], lt0 = t - sc.start, dur = sc.end - sc.start;
  const lt = lt0 + (i === 0 ? HOOK_PREROLL + .6 : 0);
  x.save(); x.translate(dx, 0);
  const drift = Math.sin(t * .4 + i) * 6; x.translate(0, drift);
  CAMNOW = camOf(sc, lt0);
  x.save(); if (CAMNOW) MV.apply(x, CAMNOW);
  (DRAW[sc.type] || DRAW.focus)(x, sc, lt, dur, t);
  x.restore();
  headline(x, sc, lt);
  x.restore();
  if (!dx) captions(x, sc, lt0);
}
setupKit({
  preroll: HOOK_PREROLL + .6,
  accent: () => P.a,
  load(spec) {
    P = SK_PALETTES[spec.palette] || SK_PALETTES.classic;
    PAPER = makePaper(hash(spec.title || "paper"));
  },
  draw(x, t) {
    const { i, sc, lt } = sceneAt(t), pan = .5;
    if (i > 0 && lt < pan && ownChange(i)) {
      /* the camera slides along the sketchbook to the next drawing */
      const k = ease(lt / pan), off = -k * W;
      x.drawImage(PAPER, off, 0); x.drawImage(PAPER, off + W, 0);
      drawScene(x, i - 1, S.scenes[i - 1].end - .001, off);
      drawScene(x, i, t, off + W);
      captions(x, sc, lt);
      return;
    }
    const c = camOf(sc, lt);
    x.save(); if (c) MV.far(x, c, .8); x.drawImage(PAPER, 0, 0); x.restore();
    drawScene(x, i, t);
  },
});
