/* ClipPilot Create style kits: shared runtime.
   A kit page draws one 1080x1920 frame for any time t (pure function of t: same t, same picture).
   Python injects the scene spec with loadSpec(spec), then asks for frames with renderFrames(t0, n, dt, q)
   (JPEG data URLs) or seek(t) (draw only). The kit supplies KIT = {load(spec), draw(ctx, t)}.
   Spec: {kit, palette, duration, lang, scenes: [{type, caption, narration, start, end, speech_end,
          words: [{t, text}], prop, items: [{text, prop}], stat: {value, prefix, suffix, label}, camera, mood}],
          custom_props: {x_name: {parts, solids}} (props the AI drew for this video, see props.js)} */
"use strict";
const W = 1080, H = 1920;
const FONT_UI = '"Segoe UI","Nirmala UI","Noto Sans Malayalam","Noto Sans","DejaVu Sans",Arial,sans-serif';
let S = null;
const HOOK_PREROLL = .8;  /* scene 1 starts its build-in animations this far along: frame 0 is a full hook */

/* ------------------------------------------------------------------ maths */
const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const lerp = (a, b, t) => a + (b - a) * t;
const ease = t => (t = clamp(t), t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
const outCubic = t => 1 - Math.pow(1 - clamp(t), 3);
const inCubic = t => Math.pow(clamp(t), 3);
const outBack = t => { t = clamp(t); const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); };
const outElastic = t => { t = clamp(t); return t === 0 || t === 1 ? t : Math.pow(2, -10 * t) * Math.sin((t * 10 - .75) * (2 * Math.PI / 3)) + 1; };
const smooth = (a, b, v) => { const k = clamp((v - a) / (b - a)); return k * k * (3 - 2 * k); };
function hash(s) { let h = 2166136261; for (const ch of String(s)) { h ^= ch.codePointAt(0); h = Math.imul(h, 16777619); } return h >>> 0; }
function rnd(seed) { let s = (seed >>> 0) || 1; return () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return (s % 1000003) / 1000003; }; }
/* smooth 1D value noise, deterministic */
function noise1(x, seed = 0) { const i = Math.floor(x), f = x - i, a = (hash(i + ":" + seed) % 1000) / 1000, b = (hash(i + 1 + ":" + seed) % 1000) / 1000, u = f * f * (3 - 2 * f); return a + (b - a) * u; }
function rgb(hex) { let c = String(hex || "#000").replace("#", ""); if (c.length === 3) c = c.split("").map(k => k + k).join(""); const n = parseInt(c, 16) || 0; return [n >> 16, n >> 8 & 255, n & 255]; }
function rgba(hex, a) { const [r, g, b] = rgb(hex); return `rgba(${r},${g},${b},${a})`; }
function mix(h1, h2, k) { const a = rgb(h1), b = rgb(h2); return "#" + a.map((v, i) => Math.round(lerp(v, b[i], k)).toString(16).padStart(2, "0")).join(""); }

/* ------------------------------------------------------------------ timing */
/* which scene is on screen at t, its local time lt and length */
function sceneAt(t) {
  const sc = S.scenes; let i = sc.findIndex(s => t >= s.start && t < s.end);
  if (i < 0) i = t < 0 ? 0 : sc.length - 1;
  const s = sc[i];
  return { i, sc: s, lt: t - s.start, dur: s.end - s.start, speak: s.speech_end || (s.end - s.start) };
}
/* a 0..1 "in" factor at the start of a scene and an "out" factor at its end */
let HOLD = false;  /* the next scene arrives with a transition of moves.js: stay on screen until then */
function inOut(lt, dur, inT = .45, outT = .28) { return { a: outCubic(lt / inT), o: HOLD ? 1 : 1 - inCubic((lt - (dur - outT)) / outT) }; }
/* does scene i arrive with the kit's own change of scene (glide, warp, page slide ...)? */
const ownChange = i => !S.scenes[i]?.trans || S.scenes[i].trans === "own";

/* When each list item should appear: find the item's main word in the narration, else spread evenly. */
function itemTimes(sc) {
  const items = sc.items || [], ws = sc.words || [], n = items.length, out = [];
  const norm = s => String(s).toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
  let from = 0;
  items.forEach((it, j) => {
    const even = .25 + (sc.speech_end || 2) * j / Math.max(1, n);
    const keys = String(it.text || "").split(/\s+/).map(norm).filter(k => k.length > 2).sort((a, b) => b.length - a.length).slice(0, 3);
    let hit = -1;
    for (let w = from; w < ws.length && hit < 0; w++) { const nw = norm(ws[w].text); if (keys.some(k => nw && (nw.startsWith(k.slice(0, 5)) || k.startsWith(nw.slice(0, 5)) && nw.length > 3))) hit = w; }
    if (hit >= 0) { from = hit + 1; out.push(Math.max(j ? out[j - 1] + .35 : .15, ws[hit].t - .2)); }
    else out.push(Math.max(j ? out[j - 1] + .35 : .15, even));
  });
  return out;
}

/* a counting number; commas only from 10,000 up, so that a year reads 2023 and not 2,023 */
function numText(x, dec, v) { const s = x.toFixed(dec); return Math.abs(v) < 10000 ? s : s.replace(/\B(?=(\d{3})+(?!\d))/g, ","); }

/* phrases of up to 3 words (or to a comma / full stop) for the kinetic captions */
function captionGroups(ws, max = 3) {
  const out = []; let s = 0;
  ws.forEach((w, i) => { if (i - s + 1 >= max || /[.,!?;:।]$/.test(w.text) || i === ws.length - 1) { out.push([s, i]); s = i + 1; } });
  return out;
}
/* the caption phrase on screen at lt: {words: [{text, on, age}], age (since phrase start), g} or null */
function captionAt(sc, lt) {
  const ws = sc.words || []; if (!ws.length) return null;
  const gs = sc._groups || (sc._groups = captionGroups(ws));
  let g = -1;
  for (let k = 0; k < gs.length; k++) if (lt >= ws[gs[k][0]].t - .06) g = k;
  if (g < 0) return null;
  const [a, b] = gs[g], end = (g + 1 < gs.length ? ws[gs[g + 1][0]].t : (sc.speech_end || 99) + .4);
  if (lt > end + .1) return null;
  const words = [];
  for (let k = a; k <= b; k++) words.push({ text: ws[k].text.replace(/[.,;:]+$/, ""), on: lt >= ws[k].t - .04, age: lt - ws[k].t, active: lt >= ws[k].t - .04 && (k === b || lt < ws[k + 1].t - .04) });
  return { words, age: lt - ws[a].t, g };
}

/* ------------------------------------------------------------------ text */
function setFont(x, px, family, weight = "bold") { x.font = `${weight} ${Math.round(px)}px ${family}`; }
function wrapLines(x, text, maxW) {
  const words = String(text || "").split(/\s+/).filter(Boolean), lines = []; let cur = "";
  for (const w of words) { const t = cur ? cur + " " + w : w; if (x.measureText(t).width <= maxW || !cur) cur = t; else { lines.push(cur); cur = w; } }
  if (cur) lines.push(cur);
  return lines;
}
/* largest font size (px..minPx) at which text fits maxW in maxLines -> {lines, px} */
function fitText(x, text, maxW, maxLines, px, minPx, family, weight = "bold") {
  for (let p = px; p >= minPx; p -= 4) {
    setFont(x, p, family, weight);
    const ls = wrapLines(x, text, maxW);
    if (ls.length <= maxLines && ls.every(l => x.measureText(l).width <= maxW)) return { lines: ls, px: p };
  }
  setFont(x, minPx, family, weight);
  let ls = wrapLines(x, text, maxW);
  if (ls.length > maxLines) { ls = ls.slice(0, maxLines); ls[maxLines - 1] = ls[maxLines - 1].replace(/\s*\S*$/, "") + "…"; }
  return { lines: ls, px: minPx };
}
/* "Why the *ocean* is salty" -> [{w: "Why", em: false}, ..., {w: "ocean", em: true}, ...] */
function emWords(text) {
  const out = []; let em = false;
  String(text || "").split(/\s+/).filter(Boolean).forEach(w => {
    const st = w.startsWith("*"), en = /\*[^\p{L}\p{N}]*$/u.test(w);
    const clean = w.replace(/\*/g, "");
    if (clean) out.push({ w: clean, em: em || st });
    if (st) em = true;
    if (en) em = false;
  });
  return out;
}
/* lay out emphasised words in lines (fitting maxW and maxLines) -> {px, lines: [[{w, em, ww}], ...], lw: [...]} */
function layoutWords(x, text, maxW, maxLines, px, minPx, family, weight) {
  const ws = emWords(text), plain = ws.map(w => w.w).join(" ");
  const fit = fitText(x, plain, maxW, maxLines, px, minPx, family, weight);
  setFont(x, fit.px, family, weight);
  const sp = x.measureText(" ").width, lines = [], lw = [];
  let cur = [], cw = 0;
  ws.forEach(o => { const ww = x.measureText(o.w).width; if (cur.length && cw + sp + ww > maxW) { lines.push(cur); lw.push(cw); cur = []; cw = 0; } cw += (cur.length ? sp : 0) + ww; cur.push({ ...o, ww }); });
  if (cur.length) { lines.push(cur); lw.push(cw); }
  return { px: fit.px, lines: lines.slice(0, maxLines + 1), lw, sp };
}

/* draw a kinetic caption phrase centred at (cx, cy). st: {family, weight, px, minPx, maxW, fill, active,
   stroke, strokeW, shadow, upper, pop, plate: fn(x, box)} */
function drawCaption(x, cap, cx, cy, st) {
  if (!cap) return;
  const words = cap.words.map(w => st.upper ? w.text.toUpperCase() : w.text);
  const full = words.join(" ");
  const fit = fitText(x, full, st.maxW || 900, 2, st.px || 86, st.minPx || 54, st.family, st.weight || "bold");
  setFont(x, fit.px, st.family, st.weight || "bold");
  const lh = fit.px * 1.18, space = x.measureText(" ").width * (st.gap || 1.45);  /* room for the active word to grow */
  /* lay words out line by line */
  const lines = []; let line = [], lw = 0;
  words.forEach((w, i) => { const ww = x.measureText(w).width; if (line.length && lw + space + ww > (st.maxW || 900)) { lines.push({ line, lw }); line = []; lw = 0; } lw += (line.length ? space : 0) + ww; line.push({ w, ww, i }); });
  if (line.length) lines.push({ line, lw });
  const top = cy - lines.length * lh / 2;
  if (st.plate) st.plate(x, { x: cx - Math.max(...lines.map(l => l.lw)) / 2, y: top, w: Math.max(...lines.map(l => l.lw)), h: lines.length * lh, px: fit.px, age: cap.age });
  x.textBaseline = "middle"; x.textAlign = "left";
  lines.forEach((l, li) => {
    let px0 = cx - l.lw / 2;
    const py = top + lh * (li + .5);
    l.line.forEach(({ w, ww, i }) => {
      const cw = cap.words[i];
      if (!cw.on && st.hideFuture) { px0 += ww + space; return; }
      const k = st.pop === false ? 1 : outBack(clamp(cw.age / .18 + 1));
      const sc = cw.on ? lerp(.7, 1, k) * (cw.active && st.activeScale ? st.activeScale : 1) : 1;
      x.save(); x.translate(px0 + ww / 2, py); x.scale(sc, sc);
      if (st.word) st.word(x, w, ww, fit.px, cw);
      else {
        x.globalAlpha = cw.on ? 1 : (st.futureAlpha ?? .45);
        if (st.shadow) { x.shadowColor = st.shadow; x.shadowBlur = st.shadowBlur ?? 18; x.shadowOffsetY = st.shadowY ?? 4; }
        if (st.stroke) { x.lineJoin = "round"; x.strokeStyle = st.stroke; x.lineWidth = st.strokeW || 12; x.strokeText(w, -ww / 2, 0); x.shadowColor = "transparent"; }
        x.fillStyle = cw.active ? st.active : st.fill; x.fillText(w, -ww / 2, 0);
      }
      x.restore();
      px0 += ww + space;
    });
  });
}

/* ------------------------------------------------------------------ SVG path helpers */
const _svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
_svg.setAttribute("width", "0"); _svg.setAttribute("height", "0"); _svg.style.position = "absolute";
document.documentElement.appendChild(_svg);
const _pathCache = new Map();
/* {p2d: Path2D, len, polys: [[[x,y],...] per subpath], pts: all points} for an SVG path in its own units.
   Subpaths (each absolute M) are sampled apart so a pen never jumps between them. */
function pathInfo(d, step = 2.5) {
  if (_pathCache.has(d)) return _pathCache.get(d);
  const subs = String(d).split(/(?=M)/).map(p => p.trim()).filter(Boolean), polys = [];
  let len = 0;
  for (const sd of subs) {
    const el = document.createElementNS("http://www.w3.org/2000/svg", "path");
    el.setAttribute("d", sd); _svg.appendChild(el);
    const l = el.getTotalLength(), n = Math.max(2, Math.ceil(l / step)), pts = [];
    for (let i = 0; i <= n; i++) { const p = el.getPointAtLength(l * i / n); pts.push([p.x, p.y]); }
    _svg.removeChild(el); len += l; polys.push(pts);
  }
  const info = { p2d: new Path2D(d), len, polys, pts: polys.flat() };
  _pathCache.set(d, info);
  return info;
}

/* ------------------------------------------------------------------ movement (planned by moves.py, see moves.js) */
/* The camera of a scene. pts: where its items stand, for the views that go from item to item; null = no plan, no camera */
function sceneCamera(sc, lt, pts = null, zoom = 1.3) {
  if (!sc.shots || typeof MV === "undefined") return null;
  const dur = sc.end - sc.start;
  if (pts && (sc.view === "follow" || sc.view === "turns")) return MV.follow(sc, lt, dur, pts, zoom);
  const c = MV.cam(sc, lt, dur, ["title", "focus", "outro"].includes(sc.type));
  if (sc.view === "slam" && lt > .3 && lt < .9) { const a = lt - .3, e = Math.exp(-7 * a); c.x += Math.sin(a * 71) * 24 * e; c.y += Math.cos(a * 83) * 28 * e; }
  return c;
}
/* a list told one item at a time: the prop fills the stage, its words stand below. draw as in MV.stage, label(x, text, cx, k, j) */
function soloList(x, sc, lt, cy, U, draw, label) {
  MV.solo(sc, lt).forEach(p => {
    const it = sc.items[p.j];
    x.save(); x.globalAlpha *= p.o; x.translate(W / 2 + p.x, cy + p.y); x.rotate(p.r); x.scale(p.s, p.s); draw(x, it.prop || sc.prop, U, clamp(p.age / .5), p); x.restore();
    x.save(); x.globalAlpha *= p.o; label(x, it.text, W / 2 + p.x * .6, clamp(p.age / .35), p.j); x.restore();
  });
}
/* what a little character does: before the action strikes it waits (or walks in), after it reacts as the scene "feels" */
const REACT = { happy: "cheer", proud: "cheer", sad: "sad", scared: "scared", angry: "angry", surprised: "surprised", thinking: "think" };
function reaction(sc, lt) {
  const h = (sc.hit ?? 1) + (sc._pre || 0), n = hash(sc.caption || sc.narration || "");
  if (lt < h) return { pose: sc.feel === "scared" ? "scared" : ["point", "think", "idle", "point"][n % 4], age: lt, after: false };
  return { pose: REACT[sc.feel] || (["fall", "hit", "burst", "vanish", "drop"].includes(sc.act) ? "surprised" : ["cheer", "surprised", "shrug", "point"][n % 4]), age: lt - h, after: true };
}
const walksIn = sc => !sc._pre && hash(sc.narration || "") % 2 === 0;
/* the number of a "stat": how far it has counted, and its size. View "slam": it lands at once, big, instead of counting */
const statCount = (sc, lt, k) => sc.view === "slam" ? 1 : k;
const statSize = (sc, lt, k) => sc.view !== "slam" ? k : lt < .32 ? lerp(3.4, 1, inCubic(lt / .32)) : 1 + .1 * MV.wob(lt - .32, 18, 7);

/* ------------------------------------------------------------------ frame loop */
let OUT = null, OX = null;
function setupKit(kit) {
  OUT = document.getElementById("c"); OX = OUT.getContext("2d");
  window.loadSpec = async spec => {
    S = spec; beforeOf = -1; registerCustom(spec);
    S.scenes.forEach(sc => { sc.words = sc.words || []; sc.items = sc.items || []; sc._groups = captionGroups(sc.words); sc._times = itemTimes(sc); });
    if (S.scenes[0]) S.scenes[0]._pre = kit.preroll ?? HOOK_PREROLL;
    try { await document.fonts.ready; } catch (e) { /* no fonts api */ }
    if (kit.load) await kit.load(spec);
    return { scenes: S.scenes.length, duration: S.duration };
  };
  let before = null, beforeOf = -1;  /* the last frame of the scene before, for the transitions */
  const paint = (x, t) => {
    const i = sceneAt(t).i;
    x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = 1; x.globalCompositeOperation = "source-over"; x.filter = "none";
    HOLD = i + 1 < S.scenes.length && !ownChange(i + 1);
    kit.draw(x, t);
  };
  const frame = t => {
    const { i, sc, lt } = sceneAt(t), len = i > 0 && typeof MV !== "undefined" ? MV.length(sc.trans) : 0;
    if (len && lt < len && beforeOf !== i) {
      if (!before) { before = document.createElement("canvas"); before.width = W; before.height = H; }
      paint(before.getContext("2d"), sc.start - .001); beforeOf = i;
    }
    paint(OX, t);
    if (len && lt < len) MV.transition(OX, OUT, before, sc.trans, lt / len, i % 2 ? 1 : -1, kit.accent ? kit.accent() : "#ffd84a");
    OX.setTransform(1, 0, 0, 1, 0, 0); OX.globalAlpha = 1;
    const out = S.duration - t;
    if (out < .45 && (!S.shot_mode || S.last_shot)) { OX.fillStyle = `rgba(0,0,0,${clamp(1 - out / .45)})`; OX.fillRect(0, 0, W, H); }
  };
  window.seek = t => { frame(t); return true; };
  window.drawAt = window.seek;
  window.renderFrames = (t0, n, dt, q) => { const out = []; for (let i = 0; i < n; i++) { frame(t0 + i * dt); out.push(OUT.toDataURL("image/jpeg", q || .9)); } return out; };
}
