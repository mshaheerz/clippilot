/* 3D Map kit: a tilted relief map of an invented land (drawn by code from seeded noise: coast, contours,
   hill shading, forests, mountains, grid) in three.js; the camera flies between places. Pins, routes,
   labels and numbers are drawn in 2D on top at the projected map points, so they stay sharp. */
"use strict";
const MAP_PALETTES = {
  parchment: { sea: "#a9cdc8", deep: "#86b3b0", shallow: "#c6e0d9", land: ["#efe2bd", "#e4d1a1", "#d6bd85"], mtn: "#b99a69", snow: "", ink: "#4e3d2a", tree: "#7f8f55", route: "#d9412b", accent: "#d9412b", pin: "#d9412b", bg: "#b6d3cd", card: "#fbf4e2", cardInk: "#3b2e20", glow: false },
  atlas: { sea: "#5aa7dc", deep: "#3a86c2", shallow: "#8ccaea", land: ["#c4e2a2", "#a2cf86", "#86b86c"], mtn: "#c9b183", snow: "#f6f6f2", ink: "#1f3d5a", tree: "#4f8a45", route: "#ff5a3c", accent: "#ffcf3a", pin: "#ff5a3c", bg: "#4f9fd8", card: "#ffffff", cardInk: "#1d2a3a", glow: false },
  midnight: { sea: "#081530", deep: "#050e22", shallow: "#112a52", land: ["#2a5a8a", "#336a9c", "#3d78ad"], mtn: "#5288bd", snow: "#7fb0e0", ink: "#7cc4ff", tree: "#2f6f7a", route: "#ffd84a", accent: "#ffd84a", pin: "#ff5ca8", bg: "#0a1730", card: "#10244a", cardInk: "#eaf4ff", glow: true },
};
const SERIF = '"Georgia","Cambria","Nirmala UI",' + FONT_UI;
const SANS = '"Bahnschrift","Segoe UI","Nirmala UI",' + FONT_UI;
const BOLD = '"Segoe UI Black","Arial Black","Nirmala UI",' + FONT_UI;
const MAP = 60, N = 1280, SEA = .5, RELIEF = 9;  /* map size in world units, field resolution, sea level, height scale */
let P = MAP_PALETTES.parchment, R3 = null, SCENE = null, CAM = null, FIELD = null, CLOUDS = [], SPOTS = [];
const V = (x, y, z) => new THREE.Vector3(x, y, z);

/* ------------------------------------------------------------------ the land (seeded noise) */
function ihash(x, y, s) { let h = Math.imul(x, 374761393) + Math.imul(y, 668265263) + Math.imul(s, 982451653) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; }
function vnoise(x, y, s) {
  const xi = Math.floor(x), yi = Math.floor(y), xf = x - xi, yf = y - yi, u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf);
  const a = ihash(xi, yi, s), b = ihash(xi + 1, yi, s), c = ihash(xi, yi + 1, s), d = ihash(xi + 1, yi + 1, s);
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
}
function fbm(x, y, s) { let f = 0, amp = .5, fr = 1; for (let o = 0; o < 6; o++) { f += amp * vnoise(x * fr, y * fr, s + o * 17); amp *= .5; fr *= 2.03; } return f; }
function makeField(seed) {
  const f = new Float32Array(N * N), s = seed % 100000;
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
    const u = i / N - .5, v = j / N - .5, d = Math.hypot(u, v * 1.15);
    const wx = u * 3.2 + vnoise(u * 2, v * 2, s + 5) * .8, wy = v * 3.2 + vnoise(u * 2 + 9, v * 2, s + 6) * .8;  /* warped: wigglier coasts */
    f[j * N + i] = fbm(wx + 10, wy + 10, s) * 1.05 + .2 * (1 - d * 2.3) + .02;
  }
  return f;
}
/* elevation above the sea (field units) at world (x, z) */
function elev(x, z) {
  const fx = clamp((x / MAP + .5) * N, 0, N - 1.001), fz = clamp((z / MAP + .5) * N, 0, N - 1.001);
  const i = Math.floor(fx), j = Math.floor(fz), a = fx - i, b = fz - j;
  const h = lerp(lerp(FIELD[j * N + i], FIELD[j * N + i + 1], a), lerp(FIELD[(j + 1) * N + i], FIELD[(j + 1) * N + i + 1], a), b);
  return h - SEA;
}
const groundY = (x, z) => Math.max(0, elev(x, z)) * RELIEF;
function mapTexture(seed) {
  const c = document.createElement("canvas"); c.width = c.height = N;
  const x = c.getContext("2d"), img = x.createImageData(N, N), d = img.data, R = rnd(seed);
  const C = k => rgb(k), sea = C(P.sea), deep = C(P.deep), sh = C(P.shallow), lands = P.land.map(C), mtn = C(P.mtn), snow = P.snow && C(P.snow), ink = C(P.ink);
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
    const k = j * N + i, e = FIELD[k] - SEA, eR = FIELD[k + (i < N - 1 ? 1 : 0)] - SEA, eD = FIELD[k + (j < N - 1 ? N : 0)] - SEA;
    let col;
    if (e < 0) col = e > -.035 ? sh : e > -.11 ? sea : deep;
    else { const b = e < .05 ? lands[0] : e < .12 ? lands[1] : e < .2 ? lands[2] : snow && e > .29 ? snow : mtn; col = b; }
    let r = col[0], g = col[1], bl = col[2];
    if (e >= 0) {  /* hill shading: light from the north-west */
      const i0 = Math.max(0, i - 4), i1 = Math.min(N - 1, i + 4), j0 = Math.max(0, j - 4), j1 = Math.min(N - 1, j + 4);
      const sx = (FIELD[j * N + i1] - FIELD[j * N + i0]) * N / 8, sz = (FIELD[j1 * N + i] - FIELD[j0 * N + i]) * N / 8;
      const lit = clamp(.5 + (sx * .6 + sz * .7) * 1.6, 0, 1.1), m = .8 + lit * .28; r *= m; g *= m; bl *= m;
      if (Math.floor(e / .045) !== Math.floor(eR / .045) || Math.floor(e / .045) !== Math.floor(eD / .045)) { r = lerp(r, ink[0], .28); g = lerp(g, ink[1], .28); bl = lerp(bl, ink[2], .28); }
    }
    if ((e < 0) !== (eR < 0) || (e < 0) !== (eD < 0)) { r = ink[0]; g = ink[1]; bl = ink[2]; }
    const n = (R() - .5) * 8;
    d[k * 4] = r + n; d[k * 4 + 1] = g + n; d[k * 4 + 2] = bl + n; d[k * 4 + 3] = 255;
  }
  x.putImageData(img, 0, 0);
  /* thicker coast: draw the field again slightly blurred into a mask would be costly; a soft ink halo is enough */
  x.save(); x.globalAlpha = .35; x.filter = "blur(1.2px)"; x.drawImage(c, 0, 0); x.restore();
  /* sea hatching */
  x.strokeStyle = rgba(P.ink, P.glow ? .16 : .12); x.lineWidth = 2; x.lineCap = "round";
  for (let n = 0; n < 420; n++) {
    const px = R() * N, py = R() * N, e = FIELD[Math.floor(py) * N + Math.floor(px)] - SEA;
    if (e > -.05) continue;
    x.beginPath(); x.moveTo(px, py); x.quadraticCurveTo(px + 7, py - 4, px + 14, py); x.quadraticCurveTo(px + 21, py + 4, px + 28, py); x.stroke();
  }
  /* forests and mountain marks */
  for (let n = 0; n < 2600; n++) {
    const px = R() * N, py = R() * N, e = FIELD[Math.floor(py) * N + Math.floor(px)] - SEA;
    if (e > .045 && e < .14 && noise1(px * .02, py * .02 | 0) > .45) { x.fillStyle = rgba(P.tree, .85); x.beginPath(); x.arc(px, py, 3.2 + R() * 2.2, 0, Math.PI * 2); x.fill(); x.fillStyle = rgba(P.ink, .3); x.fillRect(px - .6, py + 2.5, 1.2, 3); }
    else if (e > .2 && R() < .25) { const s = 7 + R() * 6; x.strokeStyle = rgba(P.ink, .55); x.lineWidth = 2; x.beginPath(); x.moveTo(px - s, py + s * .5); x.lineTo(px, py - s * .7); x.lineTo(px + s, py + s * .5); x.stroke(); }
  }
  /* graticule + sheet border */
  x.strokeStyle = rgba(P.ink, .22); x.lineWidth = 2;
  for (let g = 1; g < 8; g++) { const p = g * N / 8; x.beginPath(); x.moveTo(p, 0); x.lineTo(p, N); x.moveTo(0, p); x.lineTo(N, p); x.stroke(); }
  x.strokeStyle = rgba(P.ink, .8); x.lineWidth = 8; x.strokeRect(14, 14, N - 28, N - 28); x.lineWidth = 2.5; x.strokeRect(30, 30, N - 60, N - 60);
  return c;
}
function buildWorld(seed) {
  FIELD = makeField(seed);
  SCENE = new THREE.Scene();
  SCENE.background = new THREE.Color(P.bg);
  SCENE.fog = new THREE.Fog(new THREE.Color(P.bg), 45, 110);
  const tex = new THREE.CanvasTexture(mapTexture(seed)); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = R3.capabilities.getMaxAnisotropy();
  const seg = 150, geo = new THREE.PlaneGeometry(MAP, MAP, seg, seg); geo.rotateX(-Math.PI / 2);
  const pos = geo.attributes.position;
  for (let i = 0; i < pos.count; i++) pos.setY(i, groundY(pos.getX(i), pos.getZ(i)));
  SCENE.add(new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ map: tex })));
  /* the sea around the sheet */
  const under = new THREE.Mesh(new THREE.PlaneGeometry(400, 400), new THREE.MeshBasicMaterial({ color: mix(P.deep, P.bg, .5) }));
  under.rotation.x = -Math.PI / 2; under.position.y = -.4; SCENE.add(under);
  /* soft clouds floating over the map (parallax while the camera flies) */
  const cc = document.createElement("canvas"); cc.width = cc.height = 128;
  const cx = cc.getContext("2d"), g = cx.createRadialGradient(64, 64, 0, 64, 64, 64);
  g.addColorStop(0, "rgba(255,255,255,.75)"); g.addColorStop(.6, "rgba(255,255,255,.3)"); g.addColorStop(1, "rgba(255,255,255,0)");
  cx.fillStyle = g; cx.fillRect(0, 0, 128, 128);
  const ct = new THREE.CanvasTexture(cc), R = rnd(seed + 3);
  CLOUDS = [];
  for (let i = 0; i < 14; i++) {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: ct, transparent: true, opacity: P.glow ? .12 : .5, depthWrite: false, fog: false }));
    s.position.set((R() - .5) * 70, 9 + R() * 6, (R() - .5) * 70); s.scale.set(9 + R() * 8, 5 + R() * 3, 1); s.userData.x0 = s.position.x; s.userData.v = .2 + R() * .3;
    SCENE.add(s); CLOUDS.push(s);
  }
  /* places for the scenes: land, not at the edge, each a short flight from the last */
  const Rs = rnd(seed + 11), land = (x, z) => elev(x, z) > .02 && elev(x, z) < .2;
  let cur = null;
  SPOTS = S.scenes.map((sc, i) => {
    let best = null;
    for (let tries = 0; tries < 400 && !best; tries++) {
      const x = (Rs() - .5) * 36, z = (Rs() - .5) * 36;
      if (!land(x, z)) continue;
      if (cur) { const dd = Math.hypot(x - cur.x, z - cur.z); if (dd < 7 || dd > 16) continue; }
      best = { x, z };
    }
    cur = best || (cur ? { x: clamp(cur.x + 6, -18, 18), z: cur.z } : { x: 0, z: 0 });
    return cur;
  });
}

/* ------------------------------------------------------------------ places in a scene */
function scenePoints(sc, i) {
  const c = SPOTS[i], items = sc.items || [];
  const at = (dx, dz) => { const x = c.x + dx, z = c.z + dz; return V(x, groundY(x, z), z); };
  if (sc.type === "list") { const n = Math.max(1, Math.min(4, items.length)); return Array.from({ length: n }, (_, j) => at((j % 2 ? 2.3 : -2.3) * (n > 1 ? 1 : 0), n > 1 ? lerp(-3.3, 3.3, j / (n - 1)) : 0)); }
  if (sc.type === "compare") return [at(-3.4, .4), at(3.4, -.4)];
  if (sc.type === "journey") { const n = Math.max(2, Math.min(4, items.length)); return Array.from({ length: n }, (_, j) => { const u = j / (n - 1); return at((j % 2 ? 1 : -1) * 2.6 * (j && j < n - 1 ? 1 : .5), lerp(2.2, -6.6, u)); }); }
  return [at(0, 0)];
}
/* a smooth route through the stops (y follows the ground), sampled */
function routeOf(pts) {
  const curve = new THREE.CatmullRomCurve3(pts.map(p => V(p.x, 0, p.z)), false, "centripetal");
  return curve.getSpacedPoints(160).map(p => V(p.x, groundY(p.x, p.z) + .05, p.z));
}

/* ------------------------------------------------------------------ camera */
/* the planned camera (cuts, frames, moves), put into the flight over the land */
function camFor(sc, i, lt, dur) {
  const st = baseCam(sc, i, lt, dur), l0 = lt - (sc._pre || 0), c = SPOTS[i], pts = scenePoints(sc, i);
  if (!sc.shots) return st;
  if ((sc.view === "solo" || sc.view === "follow" || sc.view === "turns") && pts.length > 1) {
    const f = MV.follow(sc, l0, dur, pts.map(p => [p.x, p.z]), sc.type === "compare" ? 1.55 : 1.5, c.x, c.z);
    st.look.set(c.x + f.x, Math.max(0, groundY(c.x + f.x, c.z + f.y)), c.z + f.y + (f.z - 1) * .6); st.dist /= f.z; st.el -= (f.z - 1) * .3; st.az += Math.sin(lt * .5) * .12; st.near = f.z;
    return st;
  }
  const free = ["title", "focus", "outro"].includes(sc.type), m = MV.cam(sc, l0, dur, free), q = m.shot || { side: 1, frame: "wide" };
  if (sc.type === "title" && i > 0) { st.dist = 17; st.el = .9; st.az = 0; }
  if (sc.type === "focus") st.az = 0;
  st.dist /= Math.pow(m.z, 1.25);
  st.az += m.x / 420 + (free ? q.side * ({ wide: .1, mid: .3, close: .2, tilt: .6, low: .4, high: 0 }[q.frame] || 0) : 0) + m.r * 1.5;
  st.el = clamp(st.el - m.y / 260 + (free ? { low: -.28, high: .25, tilt: -.12 }[q.frame] || 0 : 0), .5, 1.35);
  return st;
}
function baseCam(sc, i, lt, dur) {
  const k = clamp(lt / dur), c = SPOTS[i], look = V(c.x, groundY(c.x, c.z), c.z);
  let dist = 20, el = .95, az = lerp(-.12, .12, k);
  switch (sc.type) {
    case "title": dist = lerp(46, 17, ease(clamp(lt / 2.2))); el = lerp(1.25, .9, ease(clamp(lt / 2.2))); az = lerp(-.5, .1, ease(clamp(lt / 2.6))); break;
    case "focus": dist = 15; el = .78; az = lerp(-.45, .45, k); break;
    case "list": dist = 21; el = .95; look.z += .3; break;
    case "compare": dist = 25; el = .95; break;
    case "stat": dist = lerp(18, 15, ease(k)); el = .9; az = lerp(.3, -.2, k); break;
    case "journey": { const pts = scenePoints(sc, i), rt = routeOf(pts), p = rt[Math.round(journeyProg(sc, lt) * (rt.length - 1))]; look.set(lerp(c.x, p.x, .2), p.y, c.z - 1.3 + (p.z - c.z + 1.3) * .12); dist = 24; el = 1.0; break; }
    case "outro": dist = lerp(17, 42, ease(k)); el = lerp(.9, 1.2, ease(k)); az = lerp(.1, .6, k); break;
  }
  look.y = Math.max(look.y, 0);
  return { look, dist, el, az };
}
function placeCam(st) {
  const { look, dist, el, az } = st;
  CAM.position.set(look.x + Math.sin(az) * Math.cos(el) * dist, look.y + Math.sin(el) * dist, look.z + Math.cos(az) * Math.cos(el) * dist);
  CAM.lookAt(look); CAM.updateMatrixWorld(); CAM.EL = el;
}
function project(v) { const p = v.clone().project(CAM); return [(p.x + 1) / 2 * W, (1 - p.y) / 2 * H, p.z]; }
const pxScale = v => clamp(22 / CAM.position.distanceTo(v), .7, 1.35);
function journeyProg(sc, lt) {
  const n = Math.max(2, Math.min(4, (sc.items || []).length)), times = sc._times || [];
  const reached = Array.from({ length: n }, (_, j) => j).reduce((m, j) => lt >= (times[j] ?? j) ? j : m, -1);
  if (reached < 0) return 0;
  if (reached >= n - 1) return 1;
  const t0 = times[reached], t1 = times[reached + 1] ?? t0 + 1;
  return (reached + ease(clamp((lt - t0) / Math.max(.4, t1 - t0 - .15)))) / (n - 1);
}

/* ------------------------------------------------------------------ 2D pieces */
const ICOLS = () => ({ a: P.accent === P.pin ? "#ffcf3a" : P.accent, b: P.pin, c: "#ffffff" });
function ring(x, sx, sy, r, col, a, w = 5) { x.save(); x.globalAlpha *= a; x.strokeStyle = col; x.lineWidth = w; x.beginPath(); x.ellipse(sx, sy, r, r * Math.sin(CAM.EL || 1), 0, 0, Math.PI * 2); x.stroke(); x.restore(); }
/* a map pin standing on (sx, sy); k = appear (drops in with a bounce) */
function pin(x, sx, sy, size, k, icon, t, opt = {}) {
  if (k <= 0) return;
  const kk = clamp(k), drop = (1 - outBack(clamp(k * 1.1))) * -260, r = size / 2, tip = sy + drop, cy = tip - size * 1.08;
  for (let q = 0; q < 2; q++) { const p = ((t * .7 + q * .5) % 1); ring(x, sx, sy, size * (.25 + p * .9), opt.col || P.pin, (1 - p) * .55 * kk, 4); }
  x.save(); x.globalAlpha *= kk;
  x.fillStyle = "rgba(0,0,0,.28)"; x.beginPath(); x.ellipse(sx, sy, r * .55, r * .55 * Math.sin(CAM.EL || 1) * .6, 0, 0, Math.PI * 2); x.fill();
  x.beginPath(); x.moveTo(sx, tip);
  x.bezierCurveTo(sx - r * .5, tip - r * .75, sx - r, cy + r * .6, sx - r, cy); x.arc(sx, cy, r, Math.PI, 0); x.bezierCurveTo(sx + r, cy + r * .6, sx + r * .5, tip - r * .75, sx, tip);
  x.fillStyle = opt.col || P.pin; if (P.glow) { x.shadowColor = opt.col || P.pin; x.shadowBlur = 40; }
  x.fill(); x.shadowBlur = 0; x.lineWidth = 6; x.strokeStyle = P.glow ? "#ffffff" : mix(opt.col || P.pin, "#000000", .45); x.stroke();
  x.fillStyle = P.glow ? P.card : "#ffffff"; x.beginPath(); x.arc(sx, cy, r * .78, 0, Math.PI * 2); x.fill();
  flatIcon(x, icon, sx, cy, r * 1.25, ICOLS(), P.glow ? "#eaf4ff" : "#1d2333", 5, 1);
  if (opt.num) { x.fillStyle = P.accent; x.beginPath(); x.arc(sx + r * .78, cy - r * .7, r * .34, 0, Math.PI * 2); x.fill(); x.lineWidth = 4; x.strokeStyle = "#1d2333"; x.stroke(); setFont(x, r * .42, BOLD, "900"); x.fillStyle = "#1d2333"; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText(opt.num, sx + r * .78, cy - r * .68); }
  x.restore();
  return cy - r;
}
/* a small-caps place card */
function card(x, text, cx, cy, px, k, opt = {}) {
  if (k <= 0 || !text) return;
  const up = String(text).toUpperCase();
  x.save(); x.letterSpacing = "3px";
  const fit = fitText(x, up, opt.maxW || 760, 2, px, 30, SANS, "bold"); setFont(x, fit.px, SANS, "bold");
  const tw = Math.max(...fit.lines.map(l => x.measureText(l).width)), num = opt.num ? fit.px * 1.4 : 0, w = tw + 70 + num, h = fit.lines.length * fit.px * 1.2 + 40;
  const s = lerp(.7, 1, outBack(clamp(k))); x.globalAlpha *= clamp(k); x.translate(cx, cy); x.scale(s, s);
  x.shadowColor = "rgba(0,0,0,.3)"; x.shadowBlur = 22; x.shadowOffsetY = 8; x.fillStyle = P.card; x.beginPath(); x.roundRect(-w / 2, -h / 2, w, h, 14); x.fill(); x.shadowColor = "transparent";
  x.strokeStyle = P.glow ? P.route : P.ink; x.lineWidth = 4; x.stroke(); x.lineWidth = 1.5; x.beginPath(); x.roundRect(-w / 2 + 9, -h / 2 + 9, w - 18, h - 18, 8); x.stroke();
  let tx = -w / 2 + 35;
  if (opt.num) { x.fillStyle = P.pin; x.beginPath(); x.arc(tx + fit.px * .55, 0, fit.px * .62, 0, Math.PI * 2); x.fill(); setFont(x, fit.px * .8, BOLD, "900"); x.fillStyle = "#fff"; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText(opt.num, tx + fit.px * .55, 2); tx += num; setFont(x, fit.px, SANS, "bold"); }
  x.fillStyle = P.cardInk; x.textAlign = "left"; x.textBaseline = "middle";
  fit.lines.forEach((l, li) => x.fillText(l, tx, (li - (fit.lines.length - 1) / 2) * fit.px * 1.2 + 2));
  x.restore();
}
function strokePts(x, pts, col, w, dash = null, glow = 0) {
  if (pts.length < 2) return;
  x.save(); x.lineCap = "round"; x.lineJoin = "round"; if (dash) x.setLineDash(dash);
  x.beginPath(); pts.forEach((p, i) => i ? x.lineTo(p[0], p[1]) : x.moveTo(p[0], p[1]));
  if (glow) { x.shadowColor = col; x.shadowBlur = glow; }
  x.strokeStyle = col; x.lineWidth = w; x.stroke(); x.restore();
}
/* a prop as a paper cut-out standing on the land */
function sticker(x, prop, U) {
  const cols = ICOLS(), s = U / 100;
  x.save(); x.scale(s, s); x.translate(-50, -50); x.lineJoin = "round"; x.lineCap = "round"; x.strokeStyle = "#ffffff"; x.fillStyle = "#ffffff"; x.lineWidth = 15; x.shadowColor = "rgba(0,0,0,.35)"; x.shadowBlur = 14; x.shadowOffsetY = 8;
  ICONS[iconName(prop)].forEach(p => { const d = pathInfo(p.d).p2d; x.stroke(d); if (p.f) x.fill(d); }); x.restore();
  flatIcon(x, prop, 0, 0, U, cols, "#1d2333", 5, 1);
}
function compass(x, t) {
  const cx = 960, cy = 1650, r = 62, a = CAM.AZ || 0;
  x.save(); x.translate(cx, cy); x.globalAlpha = .9;
  x.fillStyle = rgba(P.card, .85); x.beginPath(); x.arc(0, 0, r, 0, Math.PI * 2); x.fill(); x.strokeStyle = P.glow ? P.route : P.ink; x.lineWidth = 3; x.stroke();
  x.rotate(a);
  x.fillStyle = P.pin; x.beginPath(); x.moveTo(0, -r * .82); x.lineTo(r * .2, 0); x.lineTo(-r * .2, 0); x.fill();
  x.fillStyle = P.glow ? "#eaf4ff" : P.ink; x.beginPath(); x.moveTo(0, r * .82); x.lineTo(r * .2, 0); x.lineTo(-r * .2, 0); x.fill();
  setFont(x, 26, SERIF, "bold"); x.textAlign = "center"; x.textBaseline = "middle"; x.fillStyle = P.cardInk; x.fillText("N", 0, -r - 20);
  x.restore();
}

/* ------------------------------------------------------------------ headline + captions */
function headline(x, sc, lt) {
  if (!sc.caption) return;
  const lay = layoutWords(x, sc.caption, 880, 3, 92, 56, SERIF, "bold"), n = lay.lines.length, lh = lay.px * 1.16;
  const k = outBack(lt / .55);
  if (k <= 0) return;
  const bw = Math.max(...lay.lw) + 120, bh = n * lh + 70, top = 300 - bh / 2;
  x.save(); x.globalAlpha *= clamp(k); x.translate(W / 2, 300); x.scale(lerp(.85, 1, k), lerp(.85, 1, k)); x.translate(-W / 2, -300);
  /* a cartouche: card with folded ribbon ends */
  x.fillStyle = mix(P.card, "#000000", .12);
  [[-1], [1]].forEach(([s]) => { const ex = W / 2 + s * bw / 2; x.beginPath(); x.moveTo(ex, top + 26); x.lineTo(ex + s * 60, top + 26); x.lineTo(ex + s * 36, top + bh / 2 + 13); x.lineTo(ex + s * 60, top + bh); x.lineTo(ex, top + bh); x.fill(); });
  x.shadowColor = "rgba(0,0,0,.3)"; x.shadowBlur = 26; x.shadowOffsetY = 8; x.fillStyle = P.card; x.beginPath(); x.roundRect(W / 2 - bw / 2, top, bw, bh, 10); x.fill(); x.shadowColor = "transparent";
  x.strokeStyle = P.glow ? P.route : P.ink; x.lineWidth = 4; x.stroke(); x.lineWidth = 1.5; x.beginPath(); x.roundRect(W / 2 - bw / 2 + 10, top + 10, bw - 20, bh - 20, 6); x.stroke();
  setFont(x, lay.px, SERIF, "bold"); x.textBaseline = "middle"; x.textAlign = "left";
  lay.lines.forEach((ln, li) => {
    let px = W / 2 - lay.lw[li] / 2; const py = top + 35 + lh * (li + .5);
    ln.forEach(o => { x.font = `${o.em ? "italic " : ""}bold ${lay.px}px ${SERIF}`; x.fillStyle = o.em ? P.route : P.cardInk; x.fillText(o.w, px, py); px += o.ww + lay.sp; });
  });
  x.restore();
}
const CAP = { family: BOLD, weight: "900", px: 80, minPx: 54, maxW: 920, fill: "#ffffff", active: "#ffd84a", stroke: "#141826", strokeW: 16, upper: true, activeScale: 1.1, futureAlpha: .55, shadow: "rgba(0,0,0,.4)", shadowBlur: 14, shadowY: 5 };
function shade(x) {
  const g = x.createLinearGradient(0, 0, 0, 620); g.addColorStop(0, "rgba(10,20,40,.35)"); g.addColorStop(1, "rgba(10,20,40,0)"); x.fillStyle = g; x.fillRect(0, 0, W, 620);
  const b = x.createLinearGradient(0, 1250, 0, H); b.addColorStop(0, "rgba(10,15,30,0)"); b.addColorStop(1, "rgba(10,15,30,.55)"); x.fillStyle = b; x.fillRect(0, 1250, W, H - 1250);
}

/* ------------------------------------------------------------------ scene overlays */
function overlay(x, sc, i, lt, dur, t) {
  const items = sc.items || [], times = sc._times || [], pts = scenePoints(sc, i), scr = pts.map(project);
  const big = (p, s) => s * pxScale(p);
  if (sc.type === "title" || sc.type === "focus" || sc.type === "outro") {
    const s = big(pts[0], sc.type === "title" ? 210 : sc.type === "focus" ? 190 : 170);
    if (sc.act && sc.type !== "outro") {
      const U = big(pts[0], 330), [gx, gy] = scr[0];
      for (let q = 0; q < 2; q++) { const p = ((t * .7 + q * .5) % 1); ring(x, gx, gy, U * (.3 + p * .6), P.pin, (1 - p) * .5, 4); }
      x.save(); x.fillStyle = "rgba(0,0,0,.25)"; x.beginPath(); x.ellipse(gx, gy, U * .36, U * .36 * Math.sin(CAM.EL || 1) * .6, 0, 0, Math.PI * 2); x.fill(); x.restore();
      MV.stage(x, sc, lt, dur, t, gx, gy - U * .47, U, sticker, { ink: P.glow ? "#ffffff" : P.ink, hot: P.route, mirror: sc.flip });
    } else pin(x, scr[0][0], scr[0][1], s, (lt - (sc.type === "title" ? .2 : .35)) / .55, sc.prop || (sc.type === "outro" ? "bell" : "pin"), t);
  }
  if (sc.type === "list") {
    const act = items.reduce((m, _, j) => lt >= (times[j] ?? j) ? j : m, -1);
    for (let j = 1; j < scr.length; j++) if (lt >= (times[j] ?? j)) strokePts(x, [scr[j - 1], scr[j]], rgba(P.glow ? P.route : P.ink, .6), 5, [4, 14]);
    scr.forEach((p, j) => pin(x, p[0], p[1], big(pts[j], j === act ? 195 : 160), (lt - (times[j] ?? j)) / .5, items[j]?.prop || sc.prop, t + j, { num: String(j + 1) }));
    if (act >= 0) card(x, items[act].text, W / 2, 1300, 56, (lt - times[act]) / .35, { num: String(act + 1) });
  }
  if (sc.type === "compare") {
    const alone = (CAM.NEAR || 1) > 1.08, cur = lt >= (times[1] ?? .8) ? 1 : 0, vk = alone ? 0 : clamp((lt - (times[1] ?? .8)) / .9);
    if (vk > 0) {  /* a flight arc from A to B */
      const arc = []; for (let s = 0; s <= 40; s++) { const u = s / 40 * vk, p = pts[0].clone().lerp(pts[1], u); p.y += Math.sin(u * Math.PI) * 4; arc.push(project(p)); }
      strokePts(x, arc, P.route, 7, [18, 14], P.glow ? 20 : 0);
    }
    scr.forEach((p, j) => { pin(x, p[0], p[1], big(pts[j], 175), (lt - (times[j] ?? j * .8)) / .5, items[j]?.prop || sc.prop, t + j, { col: j ? P.accent === P.pin ? "#3a7bd5" : P.accent : P.pin }); if (!alone || j === cur) card(x, items[j]?.text, alone ? W / 2 : j ? 790 : 290, 1225, alone ? 62 : 50, (lt - (times[j] ?? j * .8)) / .35, { maxW: alone ? 760 : 400 }); });
    const ok = alone ? 0 : outBack((lt - (times[1] ?? .8)) / .5);
    if (ok > 0) { const m = project(pts[0].clone().lerp(pts[1], .5).add(V(0, 4, 0))); x.save(); x.translate(m[0], m[1]); x.scale(ok, ok); x.fillStyle = P.card; x.beginPath(); x.arc(0, 0, 80, 0, Math.PI * 2); x.fill(); x.lineWidth = 7; x.strokeStyle = P.route; x.stroke(); x.font = `italic bold 70px ${SERIF}`; x.fillStyle = P.route; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText("vs", 0, 0); x.restore(); }
  }
  if (sc.type === "stat") {
    const st = sc.stat || {}, v = Number(st.value) || 0, k = statCount(sc, lt, Math.abs(v) < 10 ? 1 : ease((lt - .25) / 1.4)), dec = Math.abs(v) < 10 && v % 1 ? 1 : 0;
    const area = clamp((lt - .2) / 1.4);
    for (let q = 0; q < 3; q++) ring(x, scr[0][0], scr[0][1], big(pts[0], 140 + q * 120) * ease(area), P.route, .8 - q * .22, 6 - q);
    x.save(); x.globalAlpha = .18 * area; x.fillStyle = P.route; x.beginPath(); x.ellipse(scr[0][0], scr[0][1], big(pts[0], 380) * ease(area), big(pts[0], 380) * ease(area) * Math.sin(CAM.EL), 0, 0, Math.PI * 2); x.fill(); x.restore();
    pin(x, scr[0][0], scr[0][1], big(pts[0], 130), (lt - .1) / .5, sc.prop, t);
    const txt = `${st.prefix || ""}${numText(v * k, dec, v)}${st.suffix || ""}`;
    const fit = fitText(x, txt, 900, 1, 220, 90, BOLD, "900"), pk = statSize(sc, lt, outBack(lt / .5));
    x.save(); x.translate(W / 2, 640); x.scale(pk, pk); setFont(x, fit.px, BOLD, "900"); x.textAlign = "center"; x.textBaseline = "middle";
    x.shadowColor = "rgba(0,0,0,.4)"; x.shadowBlur = 30; x.shadowOffsetY = 10; x.lineJoin = "round"; x.strokeStyle = "#141826"; x.lineWidth = 18; x.strokeText(txt, 0, 0); x.shadowColor = "transparent";
    x.fillStyle = P.accent; x.fillText(txt, 0, 0); x.restore();
    if (st.label) card(x, st.label, W / 2, 1225, 46, (lt - .8) / .4);
  }
  if (sc.type === "journey") {
    const rt = routeOf(pts), rs = rt.map(project), prog = journeyProg(sc, lt), upto = Math.round(prog * (rs.length - 1));
    strokePts(x, rs, rgba(P.glow ? P.route : P.ink, .55), 6, [3, 14]);
    strokePts(x, rs.slice(0, upto + 1), P.route, 10, null, P.glow ? 26 : 0);
    scr.forEach((p, j) => pin(x, p[0], p[1], big(pts[j], 140), (lt - (times[j] ?? j)) / .5, items[j]?.prop || sc.prop, t + j, { num: String(j + 1) }));
    const a = rs[Math.max(0, upto - 2)], b = rs[Math.min(rs.length - 1, upto + 2)], here = rs[upto];
    if (lt >= (times[0] ?? 0)) {
      x.save(); x.translate(here[0], here[1]); x.rotate(Math.atan2(b[1] - a[1], b[0] - a[0]) + Math.PI / 2);
      x.fillStyle = "rgba(0,0,0,.25)"; x.beginPath(); x.ellipse(10, 14, 30, 30, 0, 0, Math.PI * 2); x.fill();
      flatIcon(x, "plane", 0, 0, 86, { a: "#ffffff" }, "#1d2333", 6); x.restore();
    }
    const act = (items.length ? items : []).reduce((m, _, j) => lt >= (times[j] ?? j) ? j : m, -1);
    if (act >= 0) card(x, items[act].text, W / 2, 1300, 54, (lt - times[act]) / .35, { num: String(act + 1) });
  }
  if (sc.type === "outro") {
    const k = outBack((lt - .6) / .6);
    if (k > 0) {
      const pulse = 1 + .04 * Math.sin(t * 6), lab = (sc.cta || "FOLLOW FOR MORE").toUpperCase(), fit = fitText(x, lab, 640, 1, 64, 40, BOLD, "900");
      x.save(); x.translate(W / 2, 1225); x.scale(k * pulse, k * pulse); setFont(x, fit.px, BOLD, "900"); const tw = x.measureText(lab).width + 110;
      x.shadowColor = "rgba(0,0,0,.35)"; x.shadowBlur = 24; x.shadowOffsetY = 8; x.fillStyle = P.pin; x.beginPath(); x.roundRect(-tw / 2, -62, tw, 124, 62); x.fill(); x.shadowColor = "transparent";
      x.fillStyle = "#fff"; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText(lab, 0, 4); x.restore();
    }
  }
}

/* ------------------------------------------------------------------ frame */
function camAt(i, t) {
  const sc = S.scenes[i], lt = t - sc.start + (i === 0 ? HOOK_PREROLL : 0), dur = sc.end - sc.start;
  return { st: camFor(sc, i, lt, dur), lt };
}
setupKit({
  accent: () => P.route,
  load(spec) {
    P = MAP_PALETTES[spec.palette] || MAP_PALETTES.parchment;
    R3 = new THREE.WebGLRenderer({ canvas: document.getElementById("gl"), antialias: true, preserveDrawingBuffer: true, powerPreference: "high-performance" });
    R3.setPixelRatio(1); R3.setSize(W, H, false); R3.outputColorSpace = THREE.SRGBColorSpace;
    CAM = new THREE.PerspectiveCamera(52, W / H, .1, 300);
    buildWorld(hash(spec.title || "map"));
  },
  draw(x, t) {
    const { i, sc, lt } = sceneAt(t), dur = sc.end - sc.start, fly = .9;
    let { st, lt: llt } = camAt(i, t);
    if (i > 0 && lt < fly && ownChange(i)) {  /* fly from the last place to this one, rising a little on the way */
      const prev = S.scenes[i - 1], ps = camFor(prev, i - 1, prev.end - prev.start, prev.end - prev.start), k = ease(lt / fly);
      st = { look: ps.look.clone().lerp(st.look, k), dist: lerp(ps.dist, st.dist, k) * (1 + .45 * Math.sin(k * Math.PI)), el: lerp(ps.el, st.el, k), az: lerp(ps.az, st.az, k) };
    }
    placeCam(st); CAM.AZ = st.az; CAM.NEAR = st.near || 1;
    CLOUDS.forEach(c => c.position.x = c.userData.x0 + Math.sin(t * .05 + c.userData.v * 9) * 3 + t * c.userData.v);
    R3.render(SCENE, CAM);
    x.drawImage(R3.domElement, 0, 0, W, H);
    shade(x);
    const io = inOut(lt, dur, .4, .3);
    x.save(); x.globalAlpha = io.o * (i > 0 && ownChange(i) ? clamp((lt - fly * .7) / .3) : 1); overlay(x, sc, i, llt, dur, t); x.restore();
    x.save(); x.globalAlpha = io.o; headline(x, sc, llt); x.restore();
    compass(x, t);
    if (S.lang && S.lang !== "en") CAP.upper = false;
    drawCaption(x, captionAt(sc, lt), W / 2, 1430, CAP);
  },
});
