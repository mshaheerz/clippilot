/* ClipPilot Create: draws a whole Short on a 1080x1920 canvas from a scene spec, one frame at a
   time (renderFrames(t0, n, dt) -> JPEG data URLs). Everything is drawn by code: no images, no
   downloads. Three styles, chosen per scene:
     illustrated  flat vector scenes: sky, sun/moon, mountains, palms, houses, people walking, rain...
     motion       kinetic typography: big bold words in time with the voice, emoji, counters, bars
     whiteboard   line drawings (SVG paths written by Claude) drawn stroke by stroke with a pen
   Deterministic: the same t always gives the same picture. */
"use strict";
const W = 1080, H = 1920;
const cv = document.getElementById("c"), x = cv.getContext("2d");
const SVGNS = "http://www.w3.org/2000/svg";
const FONT = '"Noto Sans Malayalam","Nirmala UI","Segoe UI","Noto Sans","DejaVu Sans",Arial,sans-serif';
const EMOJI = '"Segoe UI Emoji","Noto Color Emoji","Apple Color Emoji",sans-serif';
let S = null;

/* ------------------------------------------------------------------ helpers */
const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const lerp = (a, b, t) => a + (b - a) * t;
const ease = t => (t = clamp(t), t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
const outCubic = t => 1 - Math.pow(1 - clamp(t), 3);
const outBack = t => { t = clamp(t); const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); };
function hash(s) { let h = 2166136261; for (const ch of String(s)) { h ^= ch.codePointAt(0); h = Math.imul(h, 16777619); } return h >>> 0; }
function rnd(seed) { let s = (seed >>> 0) || 1; return () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return (s % 1000003) / 1000003; }; }
const font = (px, w = "bold") => `${w} ${Math.round(px)}px ${FONT}`;
const num = (v, d) => (typeof v === "number" && isFinite(v)) ? v : (v != null && isFinite(+v) && v !== "" ? +v : d);
function col(c, d) { return (typeof c === "string" && /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.test(c.trim())) ? c.trim() : d; }
function rgb(hex) { let c = hex.replace("#", ""); if (c.length === 3) c = c.split("").map(k => k + k).join(""); const n = parseInt(c, 16); return [n >> 16, n >> 8 & 255, n & 255]; }
function shade(hex, f) { const [r, g, b] = rgb(hex), t = f < 0 ? 0 : 255, p = Math.abs(f); return `rgb(${Math.round((t - r) * p + r)},${Math.round((t - g) * p + g)},${Math.round((t - b) * p + b)})`; }
function alpha(hex, a) { const [r, g, b] = rgb(hex); return `rgba(${r},${g},${b},${a})`; }
function rr(X, Y, w, h, r) { r = Math.min(r, w / 2, h / 2); x.beginPath(); x.moveTo(X + r, Y); x.arcTo(X + w, Y, X + w, Y + h, r); x.arcTo(X + w, Y + h, X, Y + h, r); x.arcTo(X, Y + h, X, Y, r); x.arcTo(X, Y, X + w, Y, r); x.closePath(); }
function circle(cx, cy, r) { x.beginPath(); x.arc(cx, cy, Math.max(0, r), 0, Math.PI * 2); }
function poly(pts) { x.beginPath(); pts.forEach(([a, b], i) => i ? x.lineTo(a, b) : x.moveTo(a, b)); x.closePath(); }
function wrap(text, maxW, px, w = "bold") {
  x.font = font(px, w);
  const words = String(text || "").split(/\s+/).filter(Boolean), lines = [];
  let cur = "";
  for (const wd of words) { const t = cur ? cur + " " + wd : wd; if (x.measureText(t).width > maxW && cur) { lines.push(cur); cur = wd; } else cur = t; }
  if (cur) lines.push(cur);
  return lines;
}
function fit(text, maxW, maxLines, px, minPx, w = "bold") {
  for (; px > minPx; px -= 3) {
    const l = wrap(text, maxW, px, w);
    if (l.length <= maxLines && l.every(s => x.measureText(s).width <= maxW)) return [l, px];
  }
  return [wrap(text, maxW, minPx, w), minPx];
}
function emoji(ch, cx, cy, px) { x.fillStyle = "#000"; /* colour glyphs take the fill alpha */ x.font = `${Math.round(px)}px ${EMOJI}`; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText(ch, cx, cy); }

/* ------------------------------------------------------------------ illustrated */
const SKIES = {
  dawn: ["#2b2d6e", "#9a5a8c", "#ee9a6a", "#fcd08c"],
  day: ["#5aa4e4", "#94cbee", "#d3ebf6", "#f2ead0"],
  dusk: ["#221d4c", "#6d3b78", "#d9696b", "#f6b166"],
  night: ["#060a22", "#0f1840", "#1b285a", "#2a386c"],
  rain: ["#46525f", "#5f6c79", "#7c8a97", "#9aa6b1"],
  storm: ["#1b222b", "#2d3743", "#434f5c", "#58636f"],
};
const GROUND = {
  field: ["#7cc46a", "#4f9b45", "#2f6d33"], paddy: ["#8fd16f", "#5daa4a", "#2f7a35"],
  sand: ["#f0d49a", "#ddb877", "#c29a5c"], city: ["#8a8f99", "#6b707b", "#4c515b"],
  water: ["#5fb3d6", "#3a8fbf", "#1f6a99"], snow: ["#ffffff", "#e3ecf5", "#c7d6e6"],
};
const DARK = { night: .55, storm: .35, rain: .2, dusk: .15 };

function sky(time, horizon) {
  const sk = SKIES[time], g = x.createLinearGradient(0, 0, 0, horizon);
  sk.forEach((c, i) => g.addColorStop(i / (sk.length - 1), c));
  x.fillStyle = g; x.fillRect(-200, -200, W + 400, horizon + 220);
}
function stars(R, horizon, t) {
  for (let i = 0; i < 90; i++) {
    const sx = R() * W, sy = R() * horizon * .8, tw = .5 + .5 * Math.sin(t * (1 + R() * 2) + i);
    x.fillStyle = `rgba(255,255,240,${.35 + .6 * tw})`; circle(sx, sy, 1.5 + R() * 2.2); x.fill();
  }
}
function sunMoon(time, horizon, t, dur, I) {
  if (time === "rain" || time === "storm") return;
  const night = time === "night", rise = time === "dawn" ? -1 : time === "dusk" ? 1 : 0;
  const sx = W * num(I.sun_x, night ? .78 : time === "day" ? .72 : .5);
  const base = night ? horizon * .28 : time === "day" ? horizon * .22 : horizon * .86;
  const sy = base + rise * 50 * ease(t / Math.max(dur, 1)) * (time === "dawn" ? -1 : 1) * -1;
  const r = night ? 56 : time === "day" ? 70 : 95;
  const glow = x.createRadialGradient(sx, sy, r * .4, sx, sy, r * 3.2);
  glow.addColorStop(0, night ? "rgba(255,250,220,.35)" : "rgba(255,236,170,.55)"); glow.addColorStop(1, "rgba(255,236,170,0)");
  x.fillStyle = glow; circle(sx, sy, r * 3.2); x.fill();
  x.fillStyle = night ? "#f5f1da" : time === "day" ? "#fff3b8" : "#ffd27a"; circle(sx, sy, r); x.fill();
  if (night) { x.fillStyle = "rgba(200,200,180,.35)"; circle(sx - r * .3, sy - r * .2, r * .18); x.fill(); circle(sx + r * .25, sy + r * .3, r * .12); x.fill(); }
}
function clouds(R, time, t, horizon) {
  const n = time === "night" ? 2 : 4, c = time === "night" ? "rgba(150,160,200,.18)" : time === "storm" || time === "rain" ? "rgba(220,225,232,.35)" : "rgba(255,255,255,.55)";
  for (let i = 0; i < n; i++) {
    const w = 220 + R() * 260, y = horizon * (.12 + R() * .45), sp = 8 + R() * 14;
    const cx = ((R() * (W + 600) + t * sp) % (W + 600)) - 300;
    x.fillStyle = c; x.beginPath(); x.ellipse(cx, y, w / 2, 30, 0, 0, Math.PI * 2); x.fill();
    x.beginPath(); x.ellipse(cx - w * .15, y - 22, w * .22, 34, 0, 0, Math.PI * 2); x.fill();
    x.beginPath(); x.ellipse(cx + w * .12, y - 30, w * .26, 42, 0, 0, Math.PI * 2); x.fill();
  }
}
function mountains(R, time, horizon, t) {
  const tone = { day: ["#8fb0b8", "#6f9a8f"], dawn: ["#7a6290", "#5b4f7a"], dusk: ["#6b4777", "#4d3762"], night: ["#1d2550", "#151c3e"], rain: ["#6b7883", "#56636e"], storm: ["#3c4652", "#2f3843"] }[time];
  [[.0, 1.0, tone[0], 260], [.5, 1.6, tone[1], 170]].forEach(([off, par, c, hgt], k) => {
    x.fillStyle = c; x.beginPath(); x.moveTo(-200, horizon + 2);
    const shift = -t * 4 * par;
    for (let i = -1; i < 4; i++) { const w = 420 + R() * 260, mx = i * 470 + off * 230 + shift, mh = hgt * (.45 + R() * .55); x.lineTo(mx + w * .5, horizon - mh); x.lineTo(mx + w, horizon - 6); }
    x.lineTo(W + 200, horizon + 2); x.closePath(); x.fill();
  });
}
function ground(kind, time, horizon, t, I) {
  if (kind === "room") return room(time, horizon, I, t);
  const g = GROUND[kind] || GROUND.field, gr = x.createLinearGradient(0, horizon, 0, H);
  gr.addColorStop(0, g[0]); gr.addColorStop(.45, g[1]); gr.addColorStop(1, g[2]);
  x.fillStyle = gr; x.fillRect(-200, horizon, W + 400, H - horizon + 200);
  if (kind === "field" || kind === "paddy") {
    x.strokeStyle = "rgba(255,255,255,.10)"; x.lineWidth = 3;
    for (let i = 0; i < 14; i++) { const y = horizon + Math.pow(i / 14, 1.6) * (H - horizon); x.beginPath(); x.moveTo(-200, y); x.lineTo(W + 200, y); x.stroke(); }
  }
  if (kind === "water") {
    x.strokeStyle = "rgba(255,255,255,.35)"; x.lineWidth = 3;
    for (let i = 0; i < 26; i++) { const y = horizon + 20 + (i * 47) % (H - horizon), xx = (i * 173 + t * 30) % (W + 200) - 100; x.beginPath(); x.moveTo(xx, y); x.quadraticCurveTo(xx + 20, y - 6, xx + 40, y); x.stroke(); }
  }
  if (kind === "city") { x.fillStyle = "#3a3e46"; x.fillRect(-200, horizon + (H - horizon) * .45, W + 400, (H - horizon) * .3); x.fillStyle = "#e8e2c8"; for (let i = 0; i < 9; i++) x.fillRect(((i * 160 - t * 60) % (W + 160) + W + 160) % (W + 160) - 80, horizon + (H - horizon) * .59, 80, 10); }
  if (I.path) { // a dirt road from the front to the horizon
    x.fillStyle = kind === "city" ? "#555a64" : "#b78a55";
    poly([[W * .30, H + 10], [W * .70, H + 10], [W * .53, horizon + 8], [W * .47, horizon + 8]]); x.fill();
  }
  if (I.courtyard) { x.fillStyle = "#e8cf98"; x.beginPath(); x.ellipse(W / 2, horizon + (H - horizon) * .55, W * .45, (H - horizon) * .22, 0, 0, Math.PI * 2); x.fill(); }
}
function room(time, horizon, I, t) {
  const wall = col(I.wall, "#e9b872"); x.fillStyle = wall; x.fillRect(-200, -200, W + 400, horizon + 200);
  x.fillStyle = shade(wall, -.15); x.fillRect(-200, horizon - 30, W + 400, 30);
  const fl = col(I.floor, "#8a5a3c"), g = x.createLinearGradient(0, horizon, 0, H); g.addColorStop(0, fl); g.addColorStop(1, shade(fl, -.35));
  x.fillStyle = g; x.fillRect(-200, horizon, W + 400, H - horizon + 200);
  const wx = W * .14, wy = horizon * .52, ww = 340, wh = 320; // window (below the title and subtitles)
  x.fillStyle = "#6b4226"; rr(wx - 16, wy - 16, ww + 32, wh + 32, 8); x.fill();
  const sk = SKIES[time === "room" ? "day" : time] || SKIES.day, sg = x.createLinearGradient(0, wy, 0, wy + wh); sg.addColorStop(0, sk[0]); sg.addColorStop(1, sk[3]);
  x.fillStyle = sg; x.fillRect(wx, wy, ww, wh);
  if (time === "rain" || time === "storm" || I.rain) { x.save(); x.beginPath(); x.rect(wx, wy, ww, wh); x.clip(); rain(t || 0, 1); x.restore(); }
  else if (time === "night") { x.fillStyle = "#f5f1da"; circle(wx + ww * .7, wy + wh * .3, 26); x.fill(); }
  x.fillStyle = "#6b4226"; x.fillRect(wx + ww / 2 - 6, wy, 12, wh); x.fillRect(wx, wy + wh / 2 - 6, ww, 12);
}
function rain(t, k) {
  x.strokeStyle = "rgba(230,240,255,.55)"; x.lineWidth = 2.5;
  for (let i = 0; i < 160 * k; i++) {
    const sx = (i * 97.3) % (W + 200) - 100, sp = 1500 + (i % 7) * 120, sy = ((i * 211 + t * sp) % (H + 200)) - 100;
    x.beginPath(); x.moveTo(sx, sy); x.lineTo(sx - 10, sy + 42); x.stroke();
  }
}

/* -- things in a scene. it.x, it.y: 0..1 of the frame (y = where it stands), it.scale ~1 */
function at(it) { return [W * num(it.x, .5), H * num(it.y, .8), clamp(num(it.scale, 1), .2, 3)]; }
function palm(it, t, time) {
  const [px, py, s] = at(it), h = 520 * s, sway = Math.sin(t * 1.2 + px) * 10 * s;
  x.strokeStyle = "#6b4426"; x.lineWidth = 16 * s; x.lineCap = "round";
  x.beginPath(); x.moveTo(px, py); x.quadraticCurveTo(px + 20 * s, py - h * .5, px + sway, py - h); x.stroke();
  const tx = px + sway, ty = py - h, leaf = time === "night" ? "#1d3d2a" : "#2f6b3a", leaf2 = time === "night" ? "#244a31" : "#3e8749";
  for (let i = 0; i < 9; i++) {
    const a = -Math.PI + (i / 8) * Math.PI + Math.sin(t * 1.5 + i) * .05, L = (150 + (i % 3) * 25) * s;
    const ex = tx + Math.cos(a) * L, ey = ty + Math.sin(a) * L * .55 + (Math.abs(Math.cos(a)) * 60 * s);
    x.fillStyle = i % 2 ? leaf : leaf2; poly([[tx, ty], [ex, ey], [tx + Math.cos(a + .14) * L * .5, ty + Math.sin(a + .14) * L * .3 + 14 * s]]); x.fill();
  }
}
function tree(it, t, time) {
  const [px, py, s] = at(it), c = col(it.color, time === "night" ? "#1f4a2c" : "#3f9a46");
  x.fillStyle = "#6b4426"; x.fillRect(px - 16 * s, py - 260 * s, 32 * s, 260 * s);
  const sw = Math.sin(t + px) * 4 * s;
  [[0, -330, 150], [-95, -270, 110], [95, -270, 110], [0, -420, 110]].forEach(([dx, dy, r], i) => { x.fillStyle = i % 2 ? shade(c, -.12) : c; circle(px + dx * s + sw, py + dy * s, r * s); x.fill(); });
}
function plant(it, t) {
  const [px, py, s] = at(it);
  for (let i = 0; i < 6; i++) { const a = -Math.PI / 2 + (i - 2.5) * .35 + Math.sin(t * 1.4 + i) * .05, L = 170 * s; x.strokeStyle = "#3f8f3f"; x.lineWidth = 34 * s; x.lineCap = "round"; x.beginPath(); x.moveTo(px, py); x.quadraticCurveTo(px + Math.cos(a) * L * .4, py - L * .6, px + Math.cos(a) * L, py + Math.sin(a) * L); x.stroke(); }
}
function house(it, t, time) {
  const [px, py, s] = at(it), w = 300 * s, h = 190 * s, wall = col(it.color, "#f2e6cf"), roof = col(it.roof, "#b4533a");
  const lit = time === "night" || time === "dusk" || it.lit;
  x.fillStyle = wall; x.fillRect(px - w / 2, py - h, w, h);
  x.fillStyle = roof; poly([[px - w / 2 - 34 * s, py - h + 4 * s], [px + w / 2 + 34 * s, py - h + 4 * s], [px + w / 3, py - h - 120 * s], [px - w / 3, py - h - 120 * s]]); x.fill();
  x.fillStyle = shade(roof, -.25); x.fillRect(px - w / 2 - 34 * s, py - h, w + 68 * s, 10 * s);
  x.fillStyle = "#6b4226"; x.fillRect(px - 34 * s, py - 120 * s, 68 * s, 120 * s);
  x.fillStyle = lit ? "#ffd76a" : "#6f8fa8"; x.fillRect(px + w * .2, py - h * .7, 56 * s, 56 * s); x.fillRect(px - w * .2 - 56 * s, py - h * .7, 56 * s, 56 * s);
  if (lit) { const g = x.createRadialGradient(px, py - h * .5, 10, px, py - h * .5, 260 * s); g.addColorStop(0, "rgba(255,210,110,.25)"); g.addColorStop(1, "rgba(255,210,110,0)"); x.fillStyle = g; circle(px, py - h * .5, 260 * s); x.fill(); }
  if (it.type === "school") { x.strokeStyle = "#555"; x.lineWidth = 5 * s; x.beginPath(); x.moveTo(px, py - h - 120 * s); x.lineTo(px, py - h - 260 * s); x.stroke(); const wv = Math.sin(t * 4) * 8 * s; x.fillStyle = col(it.flag, "#ff8a2a"); poly([[px, py - h - 260 * s], [px + 90 * s, py - h - 245 * s + wv], [px, py - h - 210 * s]]); x.fill(); }
}
function hut(it, t, time) {
  const [px, py, s] = at(it), w = 240 * s, h = 140 * s;
  x.fillStyle = col(it.color, "#c98f55"); x.fillRect(px - w / 2, py - h, w, h);
  x.fillStyle = col(it.roof, "#8a6a3a"); poly([[px - w / 2 - 40 * s, py - h + 6 * s], [px + w / 2 + 40 * s, py - h + 6 * s], [px, py - h - 150 * s]]); x.fill();
  x.fillStyle = "#4a3020"; x.fillRect(px - 28 * s, py - 95 * s, 56 * s, 95 * s);
  if (time === "night" || time === "dusk") { x.fillStyle = "#ffc95a"; x.fillRect(px - 22 * s, py - 89 * s, 44 * s, 60 * s); }
}
function building(it, t, time) {
  const [px, py, s] = at(it), R = rnd(hash(px + "b" + py)), w = (140 + R() * 80) * s, h = (420 + R() * 520) * s * num(it.height, 1);
  const c = col(it.color, time === "night" ? "#1c2448" : "#7d8aa3"); x.fillStyle = c; x.fillRect(px - w / 2, py - h, w, h);
  for (let r = 0; r < h / (46 * s) - 1; r++) for (let k = 0; k < Math.floor(w / (40 * s)); k++) {
    const on = time === "night" || time === "dusk" ? R() < .55 : R() < .15;
    x.fillStyle = on ? (time === "night" ? "#ffd56a" : "#cfe6ff") : shade(c, -.2);
    x.fillRect(px - w / 2 + 12 * s + k * 40 * s, py - h + 16 * s + r * 46 * s, 22 * s, 26 * s);
  }
}
function hat(kind, px, hy, hr, s, t, c) {
  if (kind === "cap") { x.fillStyle = col(c, "#d23b3b"); x.beginPath(); x.arc(px, hy - 4 * s, hr * 1.02, Math.PI, 0); x.fill(); x.fillRect(px, hy - 8 * s, hr * 1.3, 8 * s); }
  if (kind === "conehat" || kind === "olakuda") { x.fillStyle = col(c, "#c9a25a"); poly([[px - hr * 2.4, hy - hr * .25], [px + hr * 2.4, hy - hr * .25], [px, hy - hr * 1.9]]); x.fill(); x.strokeStyle = "rgba(90,60,20,.45)"; x.lineWidth = 2 * s; for (let i = -3; i <= 3; i++) { x.beginPath(); x.moveTo(px, hy - hr * 1.9); x.lineTo(px + i * hr * .7, hy - hr * .25); x.stroke(); } }
  if (kind === "umbrella" || kind === "leafumbrella") {
    const ux = px + Math.sin(t * 2) * 3 * s, uy = hy - hr * 2.6;
    x.strokeStyle = "#3a2a1a"; x.lineWidth = 4 * s; x.beginPath(); x.moveTo(ux, uy); x.lineTo(ux, hy + hr * 1.4); x.stroke();
    x.fillStyle = col(c, kind === "leafumbrella" ? "#3fae4a" : "#1f2a44");
    x.beginPath(); x.ellipse(ux, uy + 6 * s, hr * 2.6, hr * (kind === "leafumbrella" ? .9 : 1.3), 0, Math.PI, 0); x.fill();
  }
}
function person(it, t, time) {
  let [px, py, s] = at(it); s *= it.kid ? .82 : 1;
  const h = 250 * s, walk = !!it.walk, dir = num(it.dir, 1) < 0 ? -1 : 1, i0 = it._i || 0;
  if (walk) px += dir * num(it.speed, 55) * s * t;
  const ph = t * 6.5 + i0 * 1.7, sw = walk ? Math.sin(ph) : 0, bob = walk ? Math.abs(Math.sin(ph)) * 5 * s : Math.sin(t * 2 + i0) * 2 * s;
  const skin = col(it.skin, ["#6b3f22", "#8a5a36", "#a8714a", "#5a341c"][i0 % 4]), shirt = col(it.shirt, ["#e0574f", "#3b82d6", "#f0c23a", "#5cb85c", "#9b59b6"][i0 % 5]);
  const pants = col(it.pants, "#283059"), hair = col(it.hair, "#141414");
  x.fillStyle = "rgba(0,0,0,.15)"; x.beginPath(); x.ellipse(px, py + 4 * s, 46 * s, 10 * s, 0, 0, Math.PI * 2); x.fill();
  const hipY = py - h * .42 - bob, legL = h * .42;
  x.strokeStyle = pants; x.lineWidth = 15 * s; x.lineCap = "round";
  if (it.dress) { x.fillStyle = shirt; poly([[px - 40 * s, py - 30 * s - bob], [px + 40 * s, py - 30 * s - bob], [px + 22 * s, hipY - h * .3], [px - 22 * s, hipY - h * .3]]); x.fill(); x.strokeStyle = skin; x.lineWidth = 10 * s; }
  x.beginPath(); x.moveTo(px - 9 * s, hipY); x.lineTo(px - 9 * s + sw * legL * .38, py - 2 * s); x.stroke();
  x.beginPath(); x.moveTo(px + 9 * s, hipY); x.lineTo(px + 9 * s - sw * legL * .38, py - 2 * s); x.stroke();
  const bw = 62 * s, bh = h * .34, by = hipY - bh;
  if (it.bag) { x.fillStyle = col(it.bag, "#2b48a6"); rr(px - dir * (bw / 2 + 6 * s) - 14 * s, by + 12 * s, 28 * s, bh * .62, 6 * s); x.fill(); }
  x.fillStyle = shirt; rr(px - bw / 2, by, bw, bh + (it.dress ? 0 : 6 * s), 12 * s); x.fill();
  x.strokeStyle = shade(shirt, -.08); x.lineWidth = 12 * s;
  const arm = it.wave ? -1.2 + Math.sin(t * 8) * .4 : walk ? -sw * .5 : 0;
  x.beginPath(); x.moveTo(px - bw / 2 + 4 * s, by + 10 * s); x.lineTo(px - bw / 2 - 6 * s + Math.sin(-arm) * 40 * s, by + 10 * s + Math.cos(arm) * 70 * s); x.stroke();
  x.beginPath(); x.moveTo(px + bw / 2 - 4 * s, by + 10 * s); x.lineTo(px + bw / 2 + 6 * s + Math.sin(arm) * 40 * s, by + 10 * s + (it.wave ? -60 * s : Math.cos(arm) * 70 * s)); x.stroke();
  const hr = 27 * s, hy = by - hr - 2 * s;
  x.fillStyle = skin; circle(px, hy, hr); x.fill();
  x.fillStyle = hair; x.beginPath(); x.arc(px, hy - 3 * s, hr * 1.02, Math.PI * 1.02, Math.PI * 1.98); x.fill();
  if (it.long_hair) { x.fillRect(px - hr, hy - 3 * s, 12 * s, hr * 1.5); x.fillRect(px + hr - 12 * s, hy - 3 * s, 12 * s, hr * 1.5); }
  if (it.face !== false && s > .55) { x.fillStyle = "rgba(0,0,0,.55)"; circle(px - 9 * s * dir + 4 * s * dir, hy - 2 * s, 2.6 * s); x.fill(); circle(px + 9 * s * dir + 4 * s * dir, hy - 2 * s, 2.6 * s); x.fill(); }
  if (it.hat) hat(it.hat, px, hy, hr, s, t, it.hat_color);
  if (it.say) { const bx = px + 60 * s, byy = hy - 90 * s; x.fillStyle = "rgba(255,255,255,.95)"; rr(bx, byy, 120 * s, 64 * s, 26 * s); x.fill(); x.fillStyle = "#333"; for (let k = 0; k < 3; k++) { circle(bx + 32 * s + k * 28 * s, byy + 32 * s, 6 * s * (.6 + .4 * Math.abs(Math.sin(t * 4 + k)))); x.fill(); } }
}
function birds(it, t) {
  const [px, py, s] = at(it), n = clamp(num(it.n, 5), 1, 12);
  x.strokeStyle = col(it.color, "#2a2a3a"); x.lineWidth = 4 * s; x.lineCap = "round";
  for (let i = 0; i < n; i++) {
    const bx = ((px + i * 70 * s + t * 70) % (W + 200)) - 100, by = py + Math.sin(i * 1.7) * 50 * s + Math.sin(t * 2 + i) * 8, f = Math.sin(t * 9 + i) * 10 * s;
    x.beginPath(); x.moveTo(bx - 22 * s, by - f); x.quadraticCurveTo(bx - 10 * s, by - 8 * s, bx, by); x.quadraticCurveTo(bx + 10 * s, by - 8 * s, bx + 22 * s, by - f); x.stroke();
  }
}
function boat(it, t) {
  const [px0, py, s] = at(it), px = px0 + num(it.speed, 20) * t * s, rock = Math.sin(t * 1.8) * 6 * s;
  x.fillStyle = col(it.color, "#6b3f22"); poly([[px - 180 * s, py - 40 * s + rock], [px + 180 * s, py - 40 * s - rock], [px + 130 * s, py + 10 * s], [px - 130 * s, py + 10 * s]]); x.fill();
  if (it.sail !== false) { x.fillStyle = "#f4efe2"; poly([[px, py - 50 * s], [px, py - 300 * s], [px + 150 * s, py - 60 * s]]); x.fill(); }
}
function vehicle(it, t) {
  const [px0, py, s] = at(it), dir = num(it.dir, 1) < 0 ? -1 : 1, px = px0 + dir * num(it.speed, 120) * t * s, bus = it.type === "bus";
  const w = (bus ? 420 : 260) * s, h = (bus ? 170 : 90) * s, c = col(it.color, bus ? "#d8442f" : "#2f7bd8");
  x.fillStyle = c; rr(px - w / 2, py - h - 40 * s, w, h, 22 * s); x.fill();
  if (!bus) { rr(px - w * .3, py - h - 95 * s, w * .6, 70 * s, 20 * s); x.fill(); }
  x.fillStyle = "#cfe6ff"; const nw = bus ? 6 : 2; for (let i = 0; i < nw; i++) x.fillRect(px - w / 2 + 24 * s + i * ((w - 48 * s) / nw), py - h - (bus ? 20 : 85) * s, (w - 48 * s) / nw - 14 * s, (bus ? 60 : 48) * s);
  x.fillStyle = "#222"; [-.3, .3].forEach(k => { const wx = px + k * w; circle(wx, py - 30 * s, 34 * s); x.fill(); x.fillStyle = "#888"; circle(wx, py - 30 * s, 12 * s); x.fill(); x.fillStyle = "#222"; });
}
function lamp(it, t, time) {
  const [px, py, s] = at(it); x.fillStyle = "#3a3a44"; x.fillRect(px - 7 * s, py - 420 * s, 14 * s, 420 * s); x.fillRect(px - 7 * s, py - 420 * s, 80 * s, 12 * s);
  const on = time === "night" || time === "dusk" || time === "storm"; x.fillStyle = on ? "#ffe08a" : "#ddd"; circle(px + 70 * s, py - 396 * s, 18 * s); x.fill();
  if (on) { const g = x.createRadialGradient(px + 70 * s, py - 396 * s, 5, px + 70 * s, py - 300 * s, 260 * s); g.addColorStop(0, "rgba(255,220,120,.45)"); g.addColorStop(1, "rgba(255,220,120,0)"); x.fillStyle = g; poly([[px + 52 * s, py - 396 * s], [px + 88 * s, py - 396 * s], [px + 260 * s, py], [px - 120 * s, py]]); x.fill(); }
}
function fence(it) { const [px, py, s] = at(it), n = clamp(num(it.n, 8), 2, 20); x.fillStyle = col(it.color, "#6b4a2a"); for (let i = 0; i < n; i++) x.fillRect(px + (i - n / 2) * 110 * s, py - 70 * s, 10 * s, 70 * s); x.fillRect(px - n / 2 * 110 * s, py - 50 * s, n * 110 * s, 6 * s); }
function flowers(it, t) { const [px, py, s] = at(it), R = rnd(hash(px + "f")); for (let i = 0; i < 14; i++) { const fx = px + (R() - .5) * 360 * s, fy = py - R() * 60 * s, sw = Math.sin(t * 2 + i) * 3; x.strokeStyle = "#3f8f3f"; x.lineWidth = 3 * s; x.beginPath(); x.moveTo(fx, fy); x.lineTo(fx + sw, fy - 30 * s); x.stroke(); x.fillStyle = ["#ff6b8a", "#ffd23f", "#ffffff", "#ff9f43"][i % 4]; circle(fx + sw, fy - 34 * s, 9 * s); x.fill(); } }
function smoke(it, t) { const [px, py, s] = at(it); for (let i = 0; i < 8; i++) { const k = ((t * .5 + i / 8) % 1), sy = py - k * 300 * s, sx = px + Math.sin(k * 6 + i) * 30 * s; x.fillStyle = `rgba(235,235,235,${.45 * (1 - k)})`; circle(sx, sy, (16 + k * 40) * s); x.fill(); } }
function fire(it, t) { const [px, py, s] = at(it); for (let i = 0; i < 3; i++) { const fl = 1 + Math.sin(t * 12 + i * 2) * .15; x.fillStyle = ["#ff5a1f", "#ff9a1f", "#ffd84a"][i]; x.beginPath(); x.moveTo(px - (40 - i * 12) * s, py); x.quadraticCurveTo(px - (30 - i * 8) * s, py - 70 * s * fl, px, py - (130 - i * 30) * s * fl); x.quadraticCurveTo(px + (30 - i * 8) * s, py - 70 * s * fl, px + (40 - i * 12) * s, py); x.fill(); } }
function kite(it, t) { const [px0, py0, s] = at(it), px = px0 + Math.sin(t * .9) * 40 * s, py = py0 + Math.cos(t * 1.3) * 25 * s; x.fillStyle = col(it.color, "#ff4d6d"); poly([[px, py - 60 * s], [px + 45 * s, py], [px, py + 70 * s], [px - 45 * s, py]]); x.fill(); x.strokeStyle = "rgba(255,255,255,.7)"; x.lineWidth = 2; x.beginPath(); x.moveTo(px, py + 70 * s); x.quadraticCurveTo(px + 60 * s, py + 300 * s, px - 40 * s, H); x.stroke(); }
function ball(it, t) { const [px, py, s] = at(it), b = Math.abs(Math.sin(t * 3)) * 120 * s; x.fillStyle = col(it.color, "#e23b3b"); circle(px, py - 22 * s - b, 22 * s); x.fill(); }
function propEmoji(it, t) { const [px, py, s] = at(it), b = Math.sin(t * 2 + px) * 6 * s; emoji(String(it.emoji || it.text || "⭐").slice(0, 8), px, py - 70 * s + b, 130 * s); }

const ITEMS = { palm, coconut: palm, tree, banana: plant, plant, house, school: house, hut, building, person, kid: person, man: person, woman: person, birds, bird: birds, boat, car: vehicle, bus: vehicle, lamp, fence, flowers, smoke, fire, kite, ball, emoji: propEmoji, prop: propEmoji };

function drawIllustrated(sc, t, dur, idx) {
  const I = sc.illustrated || {}, time = SKIES[I.time] ? I.time : I.ground === "room" ? "day" : "day";
  const R = rnd(hash((sc.caption || "") + idx));
  const horizon = H * clamp(num(I.horizon, .58), .42, .75), p = clamp(t / Math.max(dur, .1));
  const zoom = 1 + .07 * ease(p), pan = ({ left: -1, right: 1 }[I.pan] || 0) * 60 * ease(p);
  x.save(); x.translate(W / 2, H * .62); x.scale(zoom, zoom); x.translate(-W / 2 + pan, -H * .62);
  if (I.ground === "room") ground("room", time, horizon, t, I);
  else {
    sky(time, horizon);
    if (time === "night") stars(rnd(hash("stars" + idx)), horizon, t);
    sunMoon(time, horizon, t, dur, I);
    clouds(R, time, t, horizon);
    if (I.mountains !== false) mountains(rnd(hash("m" + idx)), time, horizon, t);
    ground(GROUND[I.ground] ? I.ground : "field", time, horizon, t, I);
  }
  const items = (Array.isArray(I.items) ? I.items : []).slice(0, 30).map((it, i) => Object.assign({}, it, { _i: i }))
    .sort((a, b) => num(a.y, .8) - num(b.y, .8));
  for (const it of items) { const f = ITEMS[it.type]; if (f) { x.save(); try { f(it, t, time); } catch (e) { } x.restore(); } }
  if ((time === "rain" || time === "storm" || I.rain) && I.ground !== "room") rain(t, time === "storm" ? 1.6 : 1);
  if (time === "storm" && I.ground !== "room" && (Math.floor(t * 2.3) % 7 === 3)) { x.fillStyle = "rgba(255,255,255,.35)"; x.fillRect(-200, -200, W + 400, H + 400); }
  x.restore();
  if (DARK[time] && I.ground !== "room") { const g = x.createLinearGradient(0, 0, 0, H); g.addColorStop(0, "rgba(0,0,20,0)"); g.addColorStop(1, `rgba(0,0,20,${DARK[time] * .5})`); x.fillStyle = g; x.fillRect(0, 0, W, H); }
}

/* ------------------------------------------------------------------ motion graphics */
const PALETTES = [["#ff5f6d", "#ffc371"], ["#4776e6", "#8e54e9"], ["#11998e", "#38ef7d"], ["#fc466b", "#3f5efb"], ["#f7971e", "#ffd200"], ["#1d2b64", "#f8cdda"], ["#0f2027", "#2c5364"], ["#ee0979", "#ff6a00"]];
function drawMotion(sc, t, dur, idx) {
  const M = sc.motion || {}, pal = Array.isArray(M.bg) && M.bg.length >= 2 ? [col(M.bg[0], "#4776e6"), col(M.bg[1], "#8e54e9")] : PALETTES[(hash(sc.caption || "") + idx) % PALETTES.length];
  const ang = t * .15 + idx, gx = Math.cos(ang) * W, gy = Math.sin(ang) * H * .5;
  const g = x.createLinearGradient(W / 2 - gx, H / 2 - gy, W / 2 + gx, H / 2 + gy); g.addColorStop(0, pal[0]); g.addColorStop(1, pal[1]);
  x.fillStyle = g; x.fillRect(0, 0, W, H);
  const R = rnd(hash("blob" + idx));
  for (let i = 0; i < 7; i++) { const bx = R() * W + Math.sin(t * .6 + i) * 80, by = R() * H + Math.cos(t * .5 + i) * 90, r = 120 + R() * 220; x.fillStyle = `rgba(255,255,255,${.06 + R() * .07})`; circle(bx, by, r); x.fill(); }
  x.strokeStyle = "rgba(255,255,255,.08)"; x.lineWidth = 2; for (let i = -10; i < 30; i++) { const o = (i * 90 + t * 40) % (W + H); x.beginPath(); x.moveTo(o, 0); x.lineTo(o - H * .6, H); x.stroke(); }
  const accent = col(M.accent, "#ffe14d");
  let top = H * .26;
  if (M.emoji) { const p = outBack((t - .1) / .5), b = Math.sin(t * 3) * 10; x.save(); x.translate(W / 2, top + b); x.scale(p, p); emoji(String(M.emoji).slice(0, 8), 0, 0, 230); x.restore(); top += 210; }
  if (M.counter && isFinite(+M.counter.to)) {
    const c = M.counter, p = outCubic((t - .2) / Math.max(.6, Math.min(dur * .6, 2.2))), v = lerp(num(c.from, 0), +c.to, p);
    const dec = String(c.to).includes(".") ? 1 : 0, txt = (c.prefix || "") + v.toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec }) + (c.suffix || "");
    const [l, px] = fit(txt, W * .86, 1, 190, 80, "900"); x.font = font(px, "900"); x.textAlign = "center"; x.textBaseline = "middle";
    x.fillStyle = "rgba(0,0,0,.25)"; x.fillText(l[0], W / 2 + 6, top + 6); x.fillStyle = "#fff"; x.fillText(l[0], W / 2, top); top += px * .9;
    if (c.label) { x.font = font(48, "bold"); x.fillStyle = "rgba(255,255,255,.9)"; x.fillText(String(c.label), W / 2, top); top += 70; }
  }
  if (M.bar != null && isFinite(+M.bar)) {
    const v = clamp(+M.bar), p = outCubic((t - .3) / 1.4) * v, bw = W * .74, bx = (W - bw) / 2;
    x.fillStyle = "rgba(255,255,255,.22)"; rr(bx, top, bw, 46, 23); x.fill(); x.fillStyle = accent; rr(bx, top, Math.max(46, bw * p), 46, 23); x.fill();
    x.font = font(40); x.fillStyle = "#fff"; x.textAlign = "right"; x.textBaseline = "bottom"; x.fillText(Math.round(p * 100) + "%", bx + bw, top - 10); top += 110;
  }
  if (Array.isArray(M.points)) {
    M.points.slice(0, 4).forEach((pt, i) => {
      const st = .4 + i * Math.max(.5, (dur - 1) / Math.max(1, M.points.length)), p = outCubic((t - st) / .45);
      if (p <= 0) return; const A = x.globalAlpha; x.globalAlpha = A * p; const yy = top + i * 120, xx = W * .1 - (1 - p) * 120;
      x.fillStyle = "rgba(255,255,255,.18)"; rr(xx, yy, W * .8, 96, 30); x.fill();
      x.fillStyle = accent; circle(xx + 52, yy + 48, 18); x.fill();
      const [l, px] = fit(String(pt), W * .8 - 120, 1, 46, 26); x.font = font(px); x.fillStyle = "#fff"; x.textAlign = "left"; x.textBaseline = "middle"; x.fillText(l[0], xx + 92, yy + 50);
      x.globalAlpha = A;
    });
    top += M.points.length * 120;
  }
  kinetic(sc, t, Math.max(top + 40, H * .5), accent);
}
/* big words in time with the voice: the phrase being spoken, the current word popping in */
function kinetic(sc, t, y0, accent) {
  const ws = sc.words || [];
  if (!ws.length) { const [l, px] = fit(sc.narration || sc.caption || "", W * .84, 4, 96, 46, "900"); x.font = font(px, "900"); x.textAlign = "center"; x.textBaseline = "middle"; x.fillStyle = "#fff"; l.forEach((s, i) => x.fillText(s, W / 2, y0 + i * px * 1.15)); return; }
  let cur = -1; for (let i = 0; i < ws.length; i++) if (ws[i].t <= t) cur = i;
  if (cur < 0) return;
  const g = sc._groups.find(gr => cur >= gr[0] && cur <= gr[1]); if (!g) return;
  const words = ws.slice(g[0], cur + 1), all = ws.slice(g[0], g[1] + 1).map(w => w.text).join(" ");
  let [lines, px] = fit(all, W * .86, 3, 128, 56, "900");
  x.font = font(px, "900"); x.textAlign = "left"; x.textBaseline = "middle";
  let wi = 0; const lh = px * 1.18, y = y0 + (3 - lines.length) * lh * .3;
  lines.forEach((line, li) => {
    const parts = line.split(/\s+/), lw = x.measureText(line).width, sp = x.measureText(" ").width;
    let lx = (W - lw) / 2;
    parts.forEach(p => {
      const w = ws[g[0] + wi], ww = x.measureText(p).width;
      if (wi < words.length) {
        const isCur = g[0] + wi === cur, k = isCur ? outBack((t - w.t) / .22) : 1;
        x.save(); x.translate(lx + ww / 2, y + li * lh); x.scale(.6 + .4 * k, .6 + .4 * k); x.rotate(isCur ? (1 - clamp((t - w.t) / .22)) * -.08 : 0);
        x.fillStyle = "rgba(0,0,0,.28)"; x.fillText(p, -ww / 2 + 6, 7);
        x.fillStyle = isCur ? accent : "#ffffff"; x.fillText(p, -ww / 2, 0); x.restore();
      }
      lx += ww + sp; wi++;
    });
  });
}

/* ------------------------------------------------------------------ whiteboard */
function prepBoard(sc) {
  const svg = document.getElementById("svg"), out = [];
  const paths = ((sc.whiteboard || {}).paths || []).slice(0, 80);
  for (const p of paths) {
    if (!p || typeof p.d !== "string" || p.d.length > 6000) continue;
    try {
      const el = document.createElementNS(SVGNS, "path"); el.setAttribute("d", p.d); svg.appendChild(el);
      const len = el.getTotalLength(); if (!isFinite(len) || len <= 0) continue;
      out.push({ el, len, p2: new Path2D(p.d), stroke: col(p.stroke, "#1d1d1f"), width: clamp(num(p.width, 6), 1, 30), fill: col(p.fill, null) });
    } catch (e) { }
  }
  sc._board = out; sc._boardLen = out.reduce((a, b) => a + b.len, 0);
}
function pencil(px, py, t) {
  x.save(); x.translate(px, py); x.rotate(-.6 + Math.sin(t * 9) * .03);
  x.fillStyle = "#f2c14e"; x.fillRect(0, -14, 170, 28); x.fillStyle = "#e8a1a1"; x.fillRect(170, -14, 30, 28);
  x.fillStyle = "#f5deb3"; poly([[0, -14], [0, 14], [-36, 0]]); x.fill(); x.fillStyle = "#333"; poly([[-24, -5], [-24, 5], [-36, 0]]); x.fill();
  x.restore();
}
function drawBoard(sc, t, dur) {
  x.fillStyle = col((sc.whiteboard || {}).paper, "#fbf8f1"); x.fillRect(0, 0, W, H);
  x.strokeStyle = "rgba(80,110,160,.07)"; x.lineWidth = 2; for (let y = 0; y < H; y += 60) { x.beginPath(); x.moveTo(0, y); x.lineTo(W, y); x.stroke(); }
  if (!sc._board) prepBoard(sc);
  const B = sc._board, size = W * .86, ox = (W - size) / 2, oy = H * .22, k = size / 1000;
  const drawT = Math.max(1, dur * .72), done = clamp(t / drawT) * sc._boardLen;
  let acc = 0, pen = null;
  x.save(); x.translate(ox, oy); x.scale(k, k); x.lineCap = "round"; x.lineJoin = "round";
  B.forEach(b => {
    const d = clamp(done - acc, 0, b.len);
    if (d > 0) {
      if (b.fill && d >= b.len) { const ft = acc + b.len, fa = clamp((done - ft) / (sc._boardLen * .08 + 1)), A = x.globalAlpha; x.globalAlpha = A * fa; x.fillStyle = b.fill; x.fill(b.p2); x.globalAlpha = A; }
      x.strokeStyle = b.stroke; x.lineWidth = b.width; x.setLineDash([d, b.len + 10]); x.stroke(b.p2); x.setLineDash([]);
      if (d < b.len) { const pt = b.el.getPointAtLength(d); pen = [ox + pt.x * k, oy + pt.y * k]; }
    }
    acc += b.len;
  });
  x.restore();
  if (pen && done < sc._boardLen) pencil(pen[0], pen[1], t);
  else if (!B.length) { const [l, px] = fit(sc.narration || sc.caption || "", W * .8, 5, 80, 40); x.font = font(px); x.fillStyle = "#222"; x.textAlign = "center"; x.textBaseline = "middle"; l.forEach((s, i) => x.fillText(s, W / 2, H * .45 + i * px * 1.2)); }
}

/* ------------------------------------------------------------------ overlays */
function titleCard(sc, t, idx) {
  const text = sc.caption; if (!text) return;
  const th = S.theme || {}, p = outCubic(t / .45), style = sc.style;
  const [lines, px] = fit(text, W * .76, 2, idx === 0 ? 74 : 64, 34);
  const bw = Math.min(W * .9, Math.max(...lines.map(l => (x.font = font(px), x.measureText(l).width))) + 110), bh = lines.length * px * 1.3 + 56;
  const bx = (W - bw) / 2, by = H * .085 - (1 - p) * 60, A = x.globalAlpha;
  x.globalAlpha = A * p;
  if (style === "motion") { x.fillStyle = "rgba(0,0,0,.28)"; rr(bx, by, bw, bh, bh / 2); x.fill(); }
  else { x.fillStyle = col(th.card, "#1b2142"); x.globalAlpha = A * p * .94; rr(bx, by, bw, bh, 22); x.fill(); x.globalAlpha = A * p; x.strokeStyle = col(th.border, "#d4ad62"); x.lineWidth = 4; rr(bx + 2, by + 2, bw - 4, bh - 4, 20); x.stroke(); }
  x.font = font(px); x.textAlign = "center"; x.textBaseline = "middle";
  lines.forEach((l, i) => { x.fillStyle = i === 1 && idx === 0 ? col(th.accent, "#ffd76a") : "#ffffff"; x.fillText(l, W / 2, by + 28 + px * .65 + i * px * 1.3); });
  x.globalAlpha = A;
}
function subtitles(sc, t) {
  if (!S.subtitles || sc.style === "motion") return;
  const ws = sc.words || []; let cur = -1; for (let i = 0; i < ws.length; i++) if (ws[i].t <= t) cur = i;
  if (cur < 0 || t > (sc.speech_end || 1e9) + .4) return;
  const g = sc._groups.find(gr => cur >= gr[0] && cur <= gr[1]); if (!g) return;
  const phrase = ws.slice(g[0], g[1] + 1);
  const [lines, px] = fit(phrase.map(w => w.text).join(" "), W * .8, 2, 58, 34);
  x.font = font(px); const bw = Math.max(...lines.map(l => x.measureText(l).width)) + 70, bh = lines.length * px * 1.25 + 34, by = (sc.style === "whiteboard" ? H * .80 : H * .27) - bh / 2;
  x.fillStyle = "rgba(0,0,0,.55)"; rr((W - bw) / 2, by, bw, bh, 26); x.fill();
  x.textAlign = "left"; x.textBaseline = "middle"; let wi = 0;
  lines.forEach((line, li) => {
    const lw = x.measureText(line).width, sp = x.measureText(" ").width; let lx = (W - lw) / 2;
    line.split(/\s+/).forEach(p => { const idx = g[0] + wi; x.fillStyle = idx === cur ? "#ffd76a" : idx < cur ? "#ffffff" : "rgba(255,255,255,.75)"; x.fillText(p, lx, by + 17 + px * .62 + li * px * 1.25); lx += x.measureText(p).width + sp; wi++; });
  });
}
function footer(sc) {
  if (!S.brand) return;
  const light = sc && sc.style === "whiteboard";
  x.font = font(36); x.textAlign = "center"; x.textBaseline = "middle"; x.fillStyle = light ? "rgba(0,0,0,.08)" : "rgba(0,0,0,.35)"; x.fillText(S.brand, W / 2 + 2, H * .935 + 2); x.fillStyle = light ? "#2a2a2e" : "#ffffff"; x.fillText(S.brand, W / 2, H * .935);
}
function progressBar(t) { if (!S.progress_bar) return; x.fillStyle = "rgba(255,255,255,.25)"; x.fillRect(0, 0, W, 10); x.fillStyle = col((S.theme || {}).accent, "#ffd76a"); x.fillRect(0, 0, W * clamp(t / S.duration), 10); }

/* ------------------------------------------------------------------ frame */
function drawScene(i, t) {
  const sc = S.scenes[i], lt = t - sc.start, dur = sc.end - sc.start;
  x.save();
  if (sc.shots) MV.far(x, MV.cam(sc, lt, dur, sc.style === "illustrated"), sc.style === "illustrated" ? .9 : .5);  /* the camera planned by moves.py */
  if (sc.style === "motion") drawMotion(sc, lt, dur, i);
  else if (sc.style === "whiteboard") drawBoard(sc, lt, dur);
  else drawIllustrated(sc, lt, dur, i);
  x.restore();
  titleCard(sc, lt, i); subtitles(sc, lt);
}
let before = null, beforeOf = -1;  /* the last frame of the scene before, for the transitions of moves.js */
function drawFrame(t) {
  x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = 1; x.fillStyle = "#000"; x.fillRect(0, 0, W, H);
  let i = S.scenes.findIndex(s => t >= s.start && t < s.end); if (i < 0) i = t < 0 ? 0 : S.scenes.length - 1;
  const sc = S.scenes[i], fade = .4, own = !sc.trans || sc.trans === "own", len = own || !i ? 0 : MV.length(sc.trans);
  if (len && t - sc.start < len) {
    if (beforeOf !== i) {
      if (!before) { before = document.createElement("canvas"); before.width = W; before.height = H; }
      drawScene(i - 1, sc.start - .001); before.getContext("2d").drawImage(cv, 0, 0); beforeOf = i; x.fillStyle = "#000"; x.fillRect(0, 0, W, H);
    }
    drawScene(i, t); MV.transition(x, cv, before, sc.trans, (t - sc.start) / len, i % 2 ? 1 : -1, col((S.theme || {}).accent, "#ffd76a"));
  } else if (own && i > 0 && t - sc.start < fade) { drawScene(i - 1, Math.min(t, S.scenes[i - 1].end - .001)); x.save(); x.globalAlpha = ease((t - sc.start) / fade); drawScene(i, t); x.restore(); }
  else drawScene(i, t);
  footer(sc); progressBar(t);
  const out = S.duration - t; if (out < .5) { x.fillStyle = `rgba(0,0,0,${clamp(1 - out / .5)})`; x.fillRect(0, 0, W, H); }
  if (t < .25) { x.fillStyle = `rgba(0,0,0,${1 - t / .25})`; x.fillRect(0, 0, W, H); }
}

/* phrases of up to 4 words (or up to a comma / full stop) for the kinetic words and subtitles */
function groups(ws) {
  const out = []; let s = 0;
  ws.forEach((w, i) => { if (i - s + 1 >= 4 || /[.,!?;:।]$/.test(w.text) || i === ws.length - 1) { out.push([s, i]); s = i + 1; } });
  return out;
}

window.loadSpec = async spec => {
  S = spec; beforeOf = -1; S.scenes.forEach(sc => { sc.words = sc.words || []; sc._groups = groups(sc.words); });
  try { await Promise.all([document.fonts.load(font(60)), document.fonts.load(font(60, "900")), document.fonts.load(`60px ${EMOJI}`)]); } catch (e) { }
  S.scenes.filter(sc => sc.style === "whiteboard").forEach(prepBoard);
  return { scenes: S.scenes.length, duration: S.duration };
};
window.renderFrames = (t0, n, dt, q) => { const out = []; for (let i = 0; i < n; i++) { drawFrame(t0 + i * dt); out.push(cv.toDataURL("image/jpeg", q || .9)); } return out; };
window.drawAt = t => { drawFrame(t); return true; };
