/* Stick Figures kit: a white page, "boiling" hand-drawn black lines (they wobble a little 8 times a second,
   like hand-drawn animation), a stick figure with poses (idle, walk, point, cheer, shrug, think, hold up a
   sign, wave, surprised) that blinks and breathes, line-art props with one flat accent colour.
   Canvas 2D only. */
"use strict";
const ST_PALETTES = {
  classic: { paper: "#fbfaf6", ink: "#17171c", a: "#ff4b3e", b: "#ffd84a", c: "#e9e6de", soft: "#ffe4df" },
  blue: { paper: "#f7f9fc", ink: "#172033", a: "#2f7bff", b: "#ffcf3a", c: "#e3e8f0", soft: "#dfeaff" },
  sunny: { paper: "#fff8e8", ink: "#1d1a16", a: "#ff9f1c", b: "#2ec4b6", c: "#efe6d0", soft: "#ffe8c4" },
};
const HAND = '"Ink Free","Segoe Print","Comic Sans MS","Nirmala UI",' + FONT_UI;
const MARK = '"Segoe Print","Comic Sans MS","Ink Free","Nirmala UI",' + FONT_UI;
let P = ST_PALETTES.classic, BOIL = 0, PAPER = null;
const GROUND = 1150;

/* ------------------------------------------------------------------ boiling lines */
function jit(px, py, id, k, amp = 2.4) {
  const s = (BOIL * 131 + id * 17 + k * 7) | 0;
  return [px + (ihash2(s, 1) - .5) * amp * 2, py + (ihash2(s, 2) - .5) * amp * 2];
}
function ihash2(a, b) { let h = Math.imul(a, 374761393) + Math.imul(b, 668265263) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; }
/* a wobbly line through pts (each segment split so the wobble shows), drawn up to k */
function line(x, pts, w, id, k = 1, color = P.ink, amp = 2.4) {
  if (k <= 0 || pts.length < 2) return;
  const dense = [];
  for (let i = 0; i < pts.length - 1; i++) {
    const [ax, ay] = pts[i], [bx, by] = pts[i + 1], n = Math.max(1, Math.ceil(Math.hypot(bx - ax, by - ay) / 26));
    for (let j = 0; j < n; j++) dense.push([lerp(ax, bx, j / n), lerp(ay, by, j / n)]);
  }
  dense.push(pts[pts.length - 1]);
  const m = Math.max(2, Math.ceil(dense.length * clamp(k)));
  x.beginPath();
  for (let i = 0; i < m; i++) { const [px, py] = jit(dense[i][0], dense[i][1], id, i, amp); i ? x.lineTo(px, py) : x.moveTo(px, py); }
  x.strokeStyle = color; x.lineWidth = w; x.lineCap = "round"; x.lineJoin = "round"; x.stroke();
}
function circle(x, cx, cy, r, w, id, fill = null, k = 1) {
  const pts = [], n = Math.max(12, Math.round(r / 5));
  for (let i = 0; i <= n; i++) { const a = i / n * Math.PI * 2 - Math.PI / 2; pts.push([cx + Math.cos(a) * r, cy + Math.sin(a) * r]); }
  if (fill) { x.fillStyle = fill; x.beginPath(); pts.forEach((p, i) => { const [px, py] = jit(p[0], p[1], id, i, 1.5); i ? x.lineTo(px, py) : x.moveTo(px, py); }); x.fill(); }
  line(x, pts, w, id, k);
}
function box(x, X, Y, w, h, lw, id, fill = null, k = 1) {
  if (fill) { x.fillStyle = fill; x.fillRect(X + 6, Y + 7, w, h); }
  line(x, [[X, Y], [X + w, Y], [X + w, Y + h], [X, Y + h], [X, Y]], lw, id, k);
}
/* line-art icon with the flat colour printed a little off the lines */
function icon(x, name, cx, cy, size, k = 1, id = 1, rot = 0) {
  const parts = ICONS[iconName(name)], s = size / 100;
  x.save(); x.translate(cx, cy); x.rotate(rot); x.scale(s, s); x.translate(-50, -50);
  parts.forEach((pt, i) => {
    const kk = clamp(k * parts.length * 1.1 - i);
    if (kk <= 0) return;
    const info = pathInfo(pt.d);
    if (pt.f) { x.save(); x.translate(3.5, 4); x.globalAlpha *= clamp(kk * 2 - 1); x.fillStyle = pt.f === "a" ? P.a : pt.f === "b" ? P.b : NATURAL[pt.f] || P.c; x.fill(info.p2d); x.restore(); }
    if (pt.s !== false) info.polys.forEach((poly, pi) => line(x, poly.filter((_, q) => q % 3 === 0 || q === poly.length - 1), clamp(size / 32, 5, 10) * (pt.w || 1) / s, id * 13 + i * 5 + pi, kk, P.ink, 1.8 / s));
  });
  x.restore();
}
function paper(seed) {
  const c = document.createElement("canvas"); c.width = W; c.height = H;
  const x = c.getContext("2d"), R = rnd(seed);
  x.fillStyle = P.paper; x.fillRect(0, 0, W, H);
  for (let i = 0; i < 1400; i++) { x.fillStyle = `rgba(0,0,0,${.015 + R() * .025})`; x.fillRect(R() * W, R() * H, 1 + R() * 2, 1 + R() * 2); }
  const v = x.createRadialGradient(W / 2, H / 2, H * .35, W / 2, H / 2, H * .8); v.addColorStop(0, "rgba(0,0,0,0)"); v.addColorStop(1, "rgba(0,0,0,.08)");
  x.fillStyle = v; x.fillRect(0, 0, W, H);
  return c;
}
function ground(x, k = 1) {
  line(x, [[-120, GROUND + 6], [300, GROUND], [620, GROUND + 5], [1200, GROUND - 2]], 5, 901, k);
  for (let g = -1; g < 10; g++) { const gx = 60 + g * 120 + (g % 3) * 14; line(x, [[gx, GROUND + 3], [gx + 8, GROUND - 16]], 3, 950 + g, k); line(x, [[gx + 10, GROUND + 3], [gx + 22, GROUND - 12]], 3, 970 + g, k); }
}

/* ------------------------------------------------------------------ the stick figure */
/* angles: 0 = straight down, + = toward the right of the screen. Lengths for a figure 1 unit = 1 px at s=1. */
function poseOf(name, t, opt = {}) {
  const sway = Math.sin(t * 2) * .05, br = Math.sin(t * 2.4) * 3;
  const P0 = { la: [-.28 + sway, .12], ra: [.28 + sway, -.12], ll: [-.13, .06], rl: [.13, -.06], lean: sway * .4, bob: br, tilt: sway * .6 };
  const dir = opt.dir || 1, ph = t * 9;
  switch (name) {
    case "walk": return { la: [-Math.sin(ph) * .45, .3], ra: [Math.sin(ph) * .45, .3], ll: [Math.sin(ph) * .45, Math.max(0, -Math.sin(ph)) * .6 + .05], rl: [-Math.sin(ph) * .45, Math.max(0, Math.sin(ph)) * .6 + .05], lean: dir * .06, bob: -Math.abs(Math.sin(ph)) * 10, tilt: dir * .05 };
    case "point": return { ...P0, [dir > 0 ? "ra" : "la"]: [dir * (1.45 + Math.sin(t * 3) * .04), 0], lean: dir * .05 };
    case "cheer": return { la: [-2.55 + Math.sin(t * 9) * .12, -.25], ra: [2.55 - Math.sin(t * 9) * .12, .25], ll: [-.2, .1], rl: [.2, -.1], lean: 0, bob: -Math.abs(Math.sin(t * 6)) * 34, tilt: Math.sin(t * 6) * .08 };
    case "shrug": return { la: [-.95, 1.9], ra: [.95, -1.9], ll: [-.13, .06], rl: [.13, -.06], lean: 0, bob: br - Math.abs(Math.sin(t * 2.5)) * 6, tilt: Math.sin(t * 1.5) * .18 };
    case "think": return { la: [-.25, .35], ra: [.35, -2.75], ll: [-.1, .05], rl: [.13, -.06], lean: .02, bob: br, tilt: .14 + Math.sin(t) * .04 };
    case "hold": return { la: [-2.45, .55], ra: [2.45, -.55], ll: [-.16, .06], rl: [.16, -.06], lean: 0, bob: br, tilt: Math.sin(t * 1.4) * .06 };
    case "wave": return { ...P0, ra: [1.95, .85 + Math.sin(t * 10) * .4], tilt: -.06 };
    case "surprised": return { la: [-1.15, -.7], ra: [1.15, .7], ll: [-.2, .05], rl: [.2, -.05], lean: -.04, bob: -Math.abs(Math.sin(Math.min(t, .3) * 10)) * 20, tilt: -.08 };
    case "run": { const q = t * 15; return { la: [-Math.sin(q) * 1.1, 1.2], ra: [Math.sin(q) * 1.1, 1.2], ll: [Math.sin(q) * .85, -Math.max(0, -Math.sin(q)) * 1.1], rl: [-Math.sin(q) * .85, -Math.max(0, Math.sin(q)) * 1.1], lean: dir * .22, bob: -Math.abs(Math.sin(q)) * 16, tilt: 0 }; }
    case "sad": return { la: [-.08, .05], ra: [.08, -.05], ll: [-.1, .04], rl: [.1, -.04], lean: dir * .1, bob: 8 + br * .5, tilt: dir * (.42 + Math.sin(t * 1.1) * .05) };
    case "scared": { const q = Math.sin(t * 46) * .05; return { la: [-2.5 + q, 2.05], ra: [2.5 + q, -2.05], ll: [-.1 + q, .25], rl: [.1 + q, -.25], lean: -dir * .1 + q * .5, bob: 10, tilt: q }; }
    case "angry": return { la: [-.75, -.9 + Math.sin(t * 17) * .1], ra: [.75, .9 + Math.cos(t * 17) * .1], ll: [-.24, .04], rl: [.24, -.04], lean: dir * .12, bob: -Math.abs(Math.sin(t * 8.5)) * 8, tilt: dir * .08 };
    default: return P0;
  }
}
const seg = (p, a, l) => [p[0] + Math.sin(a) * l, p[1] + Math.cos(a) * l];
/* figure with feet on (fx, fy); s scale; look -1..1 (eyes); mouth: smile|o|flat|grin; id: line seed */
function figure(x, fx, fy, s, pose, t, opt = {}) {
  const p = poseOf(pose, t, opt), lw = 9 * s, id = opt.id || 1;
  const hip = [fx + Math.sin(p.lean) * 20 * s, fy - 170 * s + p.bob * s];
  const neck = [hip[0] + Math.sin(p.lean) * 150 * s, hip[1] - Math.cos(p.lean) * 150 * s];
  const sh = [lerp(hip[0], neck[0], .86), lerp(hip[1], neck[1], .86)];
  const head = [neck[0] + Math.sin(p.lean + p.tilt) * 46 * s, neck[1] - Math.cos(p.lean + p.tilt) * 46 * s], hr = 44 * s;
  const limb = (base, [a1, a2], l1, l2) => { const m = seg(base, a1, l1); return [base, m, seg(m, a1 + a2, l2)]; };
  const LL = limb(hip, p.ll, 88 * s, 86 * s), RL = limb(hip, p.rl, 88 * s, 86 * s), LA = limb(sh, p.la, 66 * s, 64 * s), RA = limb(sh, p.ra, 66 * s, 64 * s);
  [LL, RL].forEach((l, i) => { line(x, l, lw, id * 10 + i); line(x, [l[2], [l[2][0] + (i ? 16 : -16) * s, l[2][1] + 1]], lw, id * 10 + i + 5); });
  line(x, [hip, neck], lw, id * 10 + 2);
  [LA, RA].forEach((a, i) => line(x, a, lw, id * 10 + 3 + i));
  if (opt.hold) opt.hold(LA[2], RA[2]);
  circle(x, head[0], head[1], hr, lw, id * 10 + 7, P.paper);
  /* face */
  const lk = (opt.look || 0) * 10 * s, blink = ((t + id * 1.7) % 3.4) < .12, ey = head[1] - 6 * s;
  x.save(); x.fillStyle = P.ink; x.strokeStyle = P.ink; x.lineCap = "round";
  [-1, 1].forEach(e => {
    const ex = head[0] + e * 15 * s + lk;
    if (blink) { x.lineWidth = 5 * s; x.beginPath(); x.moveTo(ex - 6 * s, ey); x.lineTo(ex + 6 * s, ey); x.stroke(); }
    else { x.beginPath(); x.ellipse(ex, ey, 5.5 * s, 7.5 * s, 0, 0, Math.PI * 2); x.fill(); }
  });
  const my = head[1] + 17 * s, mx = head[0] + lk * .6, m = opt.mouth || "smile";
  x.lineWidth = 5 * s;
  if (m === "o") { x.beginPath(); x.ellipse(mx, my + 2 * s, 7 * s, 9 * s, 0, 0, Math.PI * 2); x.stroke(); }
  else if (m === "flat") { x.beginPath(); x.moveTo(mx - 12 * s, my); x.lineTo(mx + 12 * s, my + 2 * s); x.stroke(); }
  else if (m === "frown") { x.beginPath(); x.arc(mx, my + 14 * s, 13 * s, 1.25 * Math.PI, 1.75 * Math.PI); x.stroke(); }
  else { x.beginPath(); x.arc(mx, my - 8 * s, m === "grin" ? 17 * s : 14 * s, .25 * Math.PI, .75 * Math.PI); x.stroke(); }
  x.restore();
  return { head, hr, hands: [LA[2], RA[2]] };
}

/* ------------------------------------------------------------------ text */
function headline(x, sc, lt) {
  if (!sc.caption) return;
  const lay = layoutWords(x, sc.caption, 940, 3, 104, 60, MARK, "bold"), n = lay.lines.length, lh = lay.px * 1.2, top = 320 - (n - 1) * lh / 2;
  setFont(x, lay.px, MARK, "bold"); x.textBaseline = "middle"; x.textAlign = "left";
  lay.lines.forEach((ln, li) => {
    const k = clamp((lt - li * .25) / .45);
    if (k <= 0) return;
    const left = W / 2 - lay.lw[li] / 2, py = top + li * lh;
    let px = left;
    x.save(); x.beginPath(); x.rect(left - 30, py - lay.px, (lay.lw[li] + 60) * k, lay.px * 2); x.clip();
    ln.forEach(o => {
      x.fillStyle = o.em ? P.a : P.ink; x.fillText(o.w, px, py);
      if (o.em) line(x, [[px, py + lay.px * .5], [px + o.ww * .5, py + lay.px * .56], [px + o.ww, py + lay.px * .48]], 7, hash(o.w), clamp((lt - li * .25 - .35) / .3), P.a);
      px += o.ww + lay.sp;
    });
    x.restore();
  });
}
const CAP = { family: MARK, weight: "bold", px: 80, minPx: 56, maxW: 920, fill: "#17171c", active: "#ff4b3e", stroke: "#fbfaf6", strokeW: 18, pop: true, activeScale: 1.08, futureAlpha: .3 };
function label(x, text, cx, cy, px, k, maxW = 400, color = P.ink) {
  if (k <= 0 || !text) return;
  const fit = fitText(x, text, maxW, 2, px, 30, HAND, "bold"); setFont(x, fit.px, HAND, "bold");
  x.save(); x.globalAlpha *= clamp(k); x.fillStyle = color; x.textAlign = "center"; x.textBaseline = "middle";
  fit.lines.forEach((l, li) => x.fillText(l, cx, cy + (li - (fit.lines.length - 1) / 2) * fit.px * 1.15)); x.restore();
}
function bubble(x, cx, cy, r, k, id, tailTo = null) {
  if (k <= 0) return;
  x.save(); x.translate(cx, cy); x.scale(outBack(k), outBack(k)); x.translate(-cx, -cy);
  if (tailTo) for (let q = 0; q < 3; q++) { const u = .55 + q * .16; circle(x, lerp(cx, tailTo[0], u), lerp(cy + r * .8, tailTo[1], u), 14 - q * 4, 4, id + 40 + q, P.paper); }
  const pts = [], n = 10;
  for (let i = 0; i < n; i++) { const a = i / n * Math.PI * 2; pts.push([cx + Math.cos(a) * r * 1.15, cy + Math.sin(a) * r * .9]); }
  x.fillStyle = P.paper; x.beginPath(); x.ellipse(cx, cy, r * 1.25, r, 0, 0, Math.PI * 2); x.fill();
  pts.forEach((p, i) => { const q = pts[(i + 1) % n], a = (i + .5) / n * Math.PI * 2; const mid = [cx + Math.cos(a) * r * 1.42, cy + Math.sin(a) * r * 1.12]; line(x, [p, mid, q], 5, id + i, 1); });
  x.restore();
}
function marks(x, cx, cy, k, id, kind = "!") {  /* surprise lines / sparkles near a head */
  if (k <= 0) return;
  if (kind === "!") { line(x, [[cx, cy - 70], [cx + 4, cy - 10]], 9, id, k, P.a); circle(x, cx + 5, cy + 12, 5, 7, id + 1, P.a, k); return; }
  for (let i = 0; i < 3; i++) { const a = -Math.PI / 2 + (i - 1) * .6; line(x, [[cx + Math.cos(a) * 40, cy + Math.sin(a) * 40], [cx + Math.cos(a) * 75, cy + Math.sin(a) * 75]], 6, id + i, k); }
}

/* ------------------------------------------------------------------ scene types */
const MOUTH = { cheer: "grin", sad: "frown", scared: "o", angry: "frown", surprised: "o", think: "flat", shrug: "flat" };
const actor = (x, prop, U, k) => icon(x, prop, 0, 0, U, k, hash(prop || "a") % 50 + 3);
/* the figure stands on one side and reacts to what the props do on the other */
function playScene(x, sc, lt, dur, t, s) {
  ground(x);
  const dir = sc.flip ? -1 : 1, X = v => dir > 0 ? v : W - v, r = reaction(sc, lt), wk = walksIn(sc) ? clamp(lt / .7) : 1;
  MV.stage(x, sc, lt, dur, t, X(700), 850, 330, actor, { ink: P.ink, hot: P.a, mirror: dir > 0, drawn: .6 });
  const pose = wk < 1 ? "run" : r.pose, f = figure(x, X(lerp(-120, 235, outCubic(wk))), GROUND, s, pose, pose === "surprised" ? r.age : t, { look: dir, dir, mouth: wk < 1 ? "grin" : MOUTH[pose] || "smile", id: 3 });
  if (r.after && ["surprised", "scared"].includes(pose)) marks(x, f.head[0] + dir * 80, f.head[1] - 50, clamp(r.age / .25), 31, "!");
  if (r.after && pose === "cheer") marks(x, f.head[0], f.head[1] - 40, clamp(r.age / .25), 35, "*");
}
function soloLabel(x, text, cx, k, j) {
  const fit = fitText(x, text, 780, 2, 80, 44, MARK, "bold"); setFont(x, fit.px, MARK, "bold");
  const w = Math.max(...fit.lines.map(l => x.measureText(l).width)) + 80, h = fit.lines.length * fit.px * 1.2 + 36;
  box(x, cx - w / 2, 1240 - h / 2, w, h, 6, 700 + j, "#ffffff", k); label(x, text, cx, 1242, fit.px, k, 780);
  circle(x, 150, 640, 62, 7, 710 + j, P.b, k); label(x, String(j + 1), 150, 644, 84, k, 120);
}
/* close-ups go to the figure's face or to the prop, in turn */
function camOf(sc, lt) {
  const xs = n => Array.from({ length: n }, (_, j) => [lerp(170, 910, j / (n - 1)), 900]);
  const c = sceneCamera(sc, lt, sc.type === "journey" ? xs(Math.max(2, Math.min(4, sc.items.length))) : sc.type === "compare" ? [[270, 850], [810, 850]] : null, sc.type === "compare" ? 1.45 : 1.3);
  if (c?.shot?.frame === "close" && (sc.type === "title" || sc.type === "focus")) { const face = c.shot.side > 0 && !c.strikes, v = face ? 330 : 745; c.x += (sc.flip ? W - v : v) - W / 2; c.y += face ? -70 : -20; }
  return c;
}
const DRAW = {
  title(x, sc, lt, dur, t) {
    if (sc.act) { playScene(x, sc, lt, dur, t, 1.25); return; }
    ground(x);
    const k = clamp(lt / .9), bob = Math.sin(t * 2.2) * 10;
    icon(x, sc.prop, 720, 820 + bob, 330, k, 3, Math.sin(t * 1.5) * .05);
    const f = figure(x, 270, GROUND, 1.3, lt < 1.4 ? "surprised" : "point", lt, { look: 1, mouth: "o", id: 2 });
    marks(x, f.head[0] + 80, f.head[1] - 50, clamp((lt - .3) / .3), 31, "!");
  },
  focus(x, sc, lt, dur, t) {
    if (sc.act) { playScene(x, sc, lt, dur, t, 1.2); return; }
    ground(x);
    const bob = Math.sin(t * 2) * 12;
    circle(x, 690, 830 + bob, 210, 5, 77, P.soft, clamp(lt / .5));
    icon(x, sc.prop, 690, 830 + bob, 300, clamp((lt - .15) / .9), 4);
    figure(x, 230, GROUND, 1.25, "point", t, { look: 1, mouth: "smile", id: 3 });
  },
  list(x, sc, lt, dur, t) {
    if (sc.view === "solo") {
      ground(x); soloList(x, sc, lt, 830, 400, actor, soloLabel);
      const j = sc._times.reduce((m, at, q) => lt >= at ? q : m, 0); figure(x, 900, GROUND, .8, ["point", "shrug", "cheer", "surprised"][j % 4], t, { look: -1, dir: -1, mouth: "grin", id: 5 }); return;
    }
    const items = sc.items.slice(0, 4), n = Math.max(1, items.length), bx = 320, bw = 640, by = 600, rowH = Math.min(150, 520 / n), bh = rowH * n + 60;
    /* a whiteboard on legs */
    line(x, [[bx + 60, by + bh], [bx + 30, GROUND]], 7, 201); line(x, [[bx + bw - 60, by + bh], [bx + bw - 30, GROUND]], 7, 202);
    box(x, bx, by, bw, bh, 7, 203, "#ffffff");
    let act = -1;
    items.forEach((it, j) => {
      const at = sc._times[j] ?? j, k = clamp((lt - at) / .5), y = by + 30 + rowH * (j + .5);
      box(x, bx + 30, y - 26, 52, 52, 5, 210 + j);
      if (k <= 0) return;
      act = j;
      line(x, [[bx + 38, y], [bx + 52, y + 16], [bx + 78, y - 22]], 8, 220 + j, clamp(k * 2), P.a);
      icon(x, it.prop || sc.prop, bx + 135, y, rowH * .62, k, 230 + j);
      const fit = fitText(x, it.text, bw - 220, 2, 52, 30, HAND, "bold"); setFont(x, fit.px, HAND, "bold");
      x.save(); x.beginPath(); x.rect(bx + 180, y - rowH / 2, (bw - 190) * clamp(k * 1.4), rowH); x.clip();
      x.fillStyle = P.ink; x.textAlign = "left"; x.textBaseline = "middle"; fit.lines.forEach((l, li) => x.fillText(l, bx + 185, y + (li - (fit.lines.length - 1) / 2) * fit.px * 1.1)); x.restore();
    });
    ground(x);
    /* the figure points a stick at the newest line */
    const ty = act >= 0 ? by + 30 + rowH * (act + .5) : by + bh / 2;
    figure(x, 150, GROUND, 1.02, "point", t, { look: 1, mouth: act >= 0 ? "grin" : "smile", id: 5, hold: (l, r) => line(x, [r, [lerp(r[0], bx + 20, 1), lerp(r[1], ty, .9)]], 6, 240, 1, P.a) });
  },
  compare(x, sc, lt, dur, t) {
    ground(x);
    const items = sc.items.length >= 2 ? sc.items.slice(0, 2) : [{ text: sc.items[0]?.text || "", prop: sc.prop }, { text: "", prop: "question" }];
    let side = 0;
    items.forEach((it, j) => {
      const at = sc._times[j] ?? j * .8, k = clamp((lt - at) / .5);
      if (lt >= at) side = j;
      const cx = j ? 810 : 270;
      if (k <= 0) { box(x, cx - 190, 600, 380, 340, 5, 300 + j, null, clamp(lt / .4) * .99); return; }
      box(x, cx - 190, 600, 380, 340, 6, 300 + j, j ? P.c : P.soft);
      icon(x, it.prop || sc.prop, cx, 770, 230, k, 310 + j);
      label(x, it.text, cx, 1010, 50, k, 380);
    });
    const vk = clamp((lt - (sc._times[1] ?? .8)) / .4);
    if (vk > 0) { circle(x, W / 2, 770, 58, 6, 330, P.b, vk); label(x, "VS", W / 2, 772, 60, vk, 200); }
    figure(x, W / 2, GROUND, .62, "shrug", t, { look: side ? 1 : -1, mouth: "flat", id: 6 });
  },
  stat(x, sc, lt, dur, t) {
    ground(x);
    const st = sc.stat || {}, v = Number(st.value) || 0, k = statCount(sc, lt, Math.abs(v) < 10 ? 1 : ease((lt - .25) / 1.4)), dec = Math.abs(v) < 10 && v % 1 ? 1 : 0;
    const txt = `${st.prefix || ""}${numText(v * k, dec, v)}${st.suffix || ""}`;
    const pk = outBack(lt / .5);
    figure(x, 540, GROUND, 1.1, "hold", t, { mouth: "grin", id: 7, hold: (l, r) => {
      const cx = (l[0] + r[0]) / 2, top = Math.min(l[1], r[1]) - 300 * pk, w = 760, h = 300;
      x.save(); x.translate(cx, top + h); x.rotate(Math.sin(t * 1.4) * .025); x.translate(-cx, -(top + h));
      line(x, [l, [cx - 120, top + h]], 7, 410); line(x, [r, [cx + 120, top + h]], 7, 411);
      box(x, cx - w / 2, top, w, h, 7, 412, "#ffffff");
      const fit = fitText(x, txt, w - 80, 1, 190, 80, MARK, "bold"); setFont(x, fit.px, MARK, "bold");
      x.fillStyle = P.a; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText(txt, cx, top + h / 2 + 6); x.restore();
    } });
    if (st.label) label(x, st.label, W / 2, 1240, 52, (lt - .9) / .5, 900);
    icon(x, sc.prop, 900, 1040, 150, clamp((lt - .5) / .8), 9, Math.sin(t * 2) * .1);
  },
  journey(x, sc, lt, dur, t) {
    const items = sc.items.slice(0, 4), n = Math.max(2, items.length), times = sc._times;
    const xs = Array.from({ length: n }, (_, j) => lerp(170, 910, j / (n - 1))), gy = 1050;
    line(x, [[40, gy + 4], [1040, gy - 4]], 6, 501);
    for (let j = 0; j < n - 1; j++) for (let d = 0; d < 5; d++) { const u = (d + .5) / 5; line(x, [[lerp(xs[j], xs[j + 1], u) - 10, gy + 28], [lerp(xs[j], xs[j + 1], u) + 10, gy + 28]], 4, 520 + j * 9 + d); }
    const reached = items.reduce((m, _, j) => lt >= (times[j] ?? j) ? j : m, -1);
    items.forEach((it, j) => {
      const k = clamp((lt - (times[j] ?? j)) / .5), on = k > 0;
      line(x, [[xs[j], gy], [xs[j], gy - 70]], 5, 540 + j); line(x, [[xs[j], gy - 70], [xs[j] + 40, gy - 58], [xs[j], gy - 46]], 5, 550 + j, 1, on ? P.a : P.ink);
      if (on) { icon(x, it.prop || sc.prop, xs[j], gy - 250 - (j % 2) * 40, 170, k, 560 + j); label(x, it.text, xs[j], gy + 100 + (j % 2) * 70, 42, k, 250); }
    });
    let u = 0;
    if (reached >= 0) { const t0 = times[reached], t1 = times[reached + 1] ?? t0 + 1; u = reached + (reached < n - 1 ? ease(clamp((lt - t0) / Math.max(.4, t1 - t0 - .1))) : 0); }
    const fx = lerp(xs[0], xs[n - 1], u / (n - 1)) - 40, walking = reached >= 0 && reached < n - 1 && u % 1 > .02 && u % 1 < .98;
    figure(x, fx, gy, .8, walking ? "walk" : reached >= n - 1 ? "cheer" : "idle", t, { mouth: "grin", id: 8, look: 1 });
  },
  outro(x, sc, lt, dur, t) {
    ground(x);
    if (sc.act) MV.stage(x, sc, lt, dur, t, 760, 780, 260, actor, { ink: P.ink, hot: P.a, mirror: true }); else icon(x, sc.prop || "bell", 760, 760 + Math.sin(t * 2.5) * 12, 240, clamp(lt / .8), 12, Math.sin(t * 6) * .12);
    figure(x, 290, GROUND, 1.3, "wave", t, { look: 1, mouth: "grin", id: 9 });
    const k = outBack((lt - .5) / .6);
    if (k > 0) {
      const lab = (sc.cta || "FOLLOW FOR MORE").toUpperCase(), fit = fitText(x, lab, 760, 1, 62, 40, MARK, "bold");
      x.save(); x.translate(W / 2, 1250); x.scale(k * (1 + .04 * Math.sin(t * 6)), k * (1 + .04 * Math.sin(t * 6))); setFont(x, fit.px, MARK, "bold");
      const tw = x.measureText(lab).width + 90; box(x, -tw / 2, -62, tw, 124, 7, 610, P.a);
      x.fillStyle = "#ffffff"; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText(lab, 0, 4); x.restore();
    }
  },
};

/* ------------------------------------------------------------------ frame */
function drawScene(x, i, t, dx = 0) {
  const sc = S.scenes[i], lt0 = t - sc.start, dur = sc.end - sc.start, lt = lt0 + (i === 0 ? HOOK_PREROLL + .6 : 0);
  x.save(); x.translate(dx, 0);
  const c = camOf(sc, lt0);
  x.save(); if (c) MV.apply(x, c);
  (DRAW[sc.type] || DRAW.focus)(x, sc, lt, dur, t);
  x.restore();
  headline(x, sc, lt);
  x.restore();
}
setupKit({
  preroll: HOOK_PREROLL + .6,
  accent: () => P.a,
  load(spec) {
    P = ST_PALETTES[spec.palette] || ST_PALETTES.classic;
    PAPER = paper(hash(spec.title || "stick"));
    CAP.fill = P.ink; CAP.active = P.a; CAP.stroke = P.paper;
  },
  draw(x, t) {
    BOIL = Math.floor(t * 8);
    const { i, sc, lt } = sceneAt(t), pan = .45;
    const c = camOf(sc, lt);
    x.save(); if (c) MV.far(x, c, .8); x.drawImage(PAPER, 0, 0); x.restore();
    if (i > 0 && lt < pan && ownChange(i)) {  /* comic-strip slide to the next panel */
      const k = ease(lt / pan), off = -k * W;
      drawScene(x, i - 1, S.scenes[i - 1].end - .001, off);
      line(x, [[off + W + 10, 0], [off + W - 6, H]], 10, 990);
      drawScene(x, i, t, off + W + 20);
    } else drawScene(x, i, t);
    if (S.lang && S.lang !== "en") CAP.upper = false;
    drawCaption(x, captionAt(sc, lt), W / 2, 1420, CAP);
  },
});
