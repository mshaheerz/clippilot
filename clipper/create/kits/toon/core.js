/* Toon Story kit, part 1: ink outlines, flat toon light, painted textures, plants, small shape helpers.
   Everything is built from code with seeded random numbers: same script, same picture. */
"use strict";
const T3 = THREE, V3 = (x = 0, y = 0, z = 0) => new T3.Vector3(x, y, z), PI = Math.PI;
const INK = 0x0b0a14, FONT_TOON = '"Baloo Toon",' + FONT_UI;
function registerCustom() { /* this kit has no flat pictures */ }

/* one random stream; every place, thing and person starts it from its own name */
let RND = rnd(7); const seedOf = s => { RND = rnd(hash(s)); }, R = () => RND(), rr = (a, b) => a + R() * (b - a), any = a => a[Math.floor(R() * a.length) % a.length];
const COLORS = { red: "#c8322b", orange: "#e07a2c", yellow: "#e8b83c", green: "#3f8a4c", teal: "#2b8a86", blue: "#3566b0", navy: "#26365f", purple: "#6b3fa0", pink: "#d9688f",
  white: "#efe9dc", cream: "#e6d5ac", grey: "#84868e", silver: "#b9bec8", black: "#24222b", brown: "#7a4e30", gold: "#d9a53a", khaki: "#b7955a" };
const col = (c, d = "#888888") => /^#[0-9a-f]{6}$/i.test(c || "") ? c : COLORS[c] || d;

/* ------------------------------------------------ materials */
const RAMP = (() => { const t = new T3.DataTexture(new Uint8Array([95, 95, 95, 255, 175, 175, 175, 255, 255, 255, 255, 255, 255, 255, 255, 255]), 4, 1); t.minFilter = t.magFilter = T3.NearestFilter; t.needsUpdate = true; return t; })();
const _mats = new Map(), keep = (k, f) => { if (!_mats.has(k)) _mats.set(k, f()); return _mats.get(k); };
const toon = (c, o) => o ? new T3.MeshToonMaterial({ color: c, gradientMap: RAMP, ...o }) : keep("t" + c, () => new T3.MeshToonMaterial({ color: c, gradientMap: RAMP }));
const lam = (c, o) => o ? new T3.MeshLambertMaterial({ color: c, ...o }) : keep("l" + c, () => new T3.MeshLambertMaterial({ color: c }));
const flat = (c, o) => o ? new T3.MeshBasicMaterial({ color: c, ...o }) : keep("b" + c, () => new T3.MeshBasicMaterial({ color: c }));
/* the black line: the same shape once more, a little fatter and inside out */
const ink = w => keep("ink" + w, () => { const m = new T3.MeshBasicMaterial({ color: INK, side: T3.BackSide }); m.onBeforeCompile = s => { s.vertexShader = s.vertexShader.replace("#include <begin_vertex>", `vec3 transformed = position + normalize(normal) * ${w.toFixed(4)};`); }; m.customProgramCacheKey = () => "ink" + w; return m; });
function mesh(g, m, p, line = .014, shadow = true) { const x = new T3.Mesh(g, m); x.castShadow = shadow; x.receiveShadow = true; if (line) x.add(new T3.Mesh(g, ink(line))); if (p) p.add(x); return x; }
const at = (m, x, y, z, rx = 0, ry = 0, rz = 0) => { m.position.set(x, y, z); m.rotation.set(rx, ry, rz); return m; };

/* ------------------------------------------------ shapes */
/* a box with round edges (the outline needs smooth corners); its faces carry a picture 0..1 */
function rbox(w, h, d, r = .025, n = 2) {
  r = Math.min(r, w / 2, h / 2, d / 2); const s = n * 2 + 1, g = new T3.BoxGeometry(1, 1, 1, s, s, s), p = g.attributes.position, q = g.attributes.normal, uv = g.attributes.uv, k = .5 / s, B = [w / 2 - r, h / 2 - r, d / 2 - r], v = V3(), per = p.count / 6;
  for (let i = 0; i < p.count; i++) {
    const c = [p.getX(i), p.getY(i), p.getZ(i)], sg = c.map(Math.sign); v.set(c[0] - sg[0] * k, c[1] - sg[1] * k, c[2] - sg[2] * k).normalize();
    const o = [B[0] * sg[0] + v.x * r, B[1] * sg[1] + v.y * r, B[2] * sg[2] + v.z * r]; p.setXYZ(i, ...o); q.setXYZ(i, v.x, v.y, v.z);
    const f = Math.floor(i / per), X = o[0] / w + .5, Y = o[1] / h + .5, Z = o[2] / d + .5; uv.setXY(i, ...[[1 - Z, Y], [Z, Y], [X, 1 - Z], [X, Z], [X, Y], [1 - X, Y]][f]);
  }
  return g;
}
const cyl = (a, b, h, n = 20, open = false) => new T3.CylinderGeometry(a, b, h, n, 1, open), ball = (r, a = 20, b = 14) => new T3.SphereGeometry(r, a, b), caps = (r, l, a = 6, b = 16) => new T3.CapsuleGeometry(r, l, a, b), donut = (r, t, a = 8, b = 28, arc = PI * 2) => new T3.TorusGeometry(r, t, a, b, arc);
const lathe = (pts, n = 36) => new T3.LatheGeometry((pts[0][1] > pts[pts.length - 1][1] ? [...pts].reverse() : pts).map(p => new T3.Vector2(p[0], p[1])), n);
/* a rod from a to b */
function rod(a, b, r, m, p, line = .008, n = 8) { const x = mesh(cyl(r, r, a.distanceTo(b), n), m, p, line); x.position.copy(a).lerp(b, .5); x.quaternion.setFromUnitVectors(V3(0, 1, 0), b.clone().sub(a).normalize()); return x; }
const tube = (pts, r, n = 12, k = 8) => new T3.TubeGeometry(new T3.CatmullRomCurve3(pts), n, r, k);

/* ------------------------------------------------ painted pictures */
const cv = (w, h, f) => { const c = document.createElement("canvas"); c.width = w; c.height = h; f(c.getContext("2d"), w, h); return c; };
const tex = (c, rep) => { const t = new T3.CanvasTexture(c); t.colorSpace = T3.SRGBColorSpace; t.anisotropy = 4; if (rep) { t.wrapS = t.wrapT = T3.RepeatWrapping; t.repeat.set(...rep); } return t; };
const shade = (c, k) => k < 0 ? mix(c, "#07060e", -k) : mix(c, "#ffffff", k);
const speckle = (g, w, h, cols, n, a = 9, b = 4) => { for (let i = 0; i < n; i++) { g.fillStyle = any(cols); g.beginPath(); g.ellipse(R() * w, R() * h, rr(1, a), rr(1, b), R() * 3, 0, 7); g.fill(); } };
const PAINT = {
  earth: g => { g.fillStyle = "#6d3f28"; g.fillRect(0, 0, 512, 512); speckle(g, 512, 512, ["#7d4a3066", "#5a321f66", "#8a573866", "#4c2a1b66"], 2600); pebbles(g, "#2c1710", "#a07354"); },
  sand: g => { g.fillStyle = "#c9a56c"; g.fillRect(0, 0, 512, 512); speckle(g, 512, 512, ["#d8b98266", "#b38f5a66", "#e2c79566"], 2600, 8, 3); },
  tar: g => { g.fillStyle = "#34363e"; g.fillRect(0, 0, 512, 512); speckle(g, 512, 512, ["#3e414a77", "#2a2c3377", "#4a4d5755"], 3200, 4, 3); },
  stone: g => { g.fillStyle = "#6d6a68"; g.fillRect(0, 0, 512, 512); for (let y = 0; y < 512; y += 64) for (let x = -32; x < 512; x += 96) { g.fillStyle = any(["#75726f", "#625f5e", "#7e7a75"]); g.fillRect(x + (y / 64 % 2) * 48 + 3, y + 3, 90, 58); } speckle(g, 512, 512, ["#8a868155", "#4a484855"], 900, 6, 4); },
  grass: g => { g.fillStyle = "#2a4a27"; g.fillRect(0, 0, 512, 512); strokes(g, ["#35602f", "#213c22", "#447239"]); },
  paddy: g => { g.fillStyle = "#4c7a32"; g.fillRect(0, 0, 512, 512); strokes(g, ["#5f953c", "#3c6529", "#78ac48"]); for (let y = 0; y < 512; y += 64) { g.fillStyle = "#2a472066"; g.fillRect(0, y, 512, 12); } },
  wood: g => { g.fillStyle = "#7b5233"; g.fillRect(0, 0, 512, 512); for (let x = 0; x < 512; x += 85.4) { g.fillStyle = any(["#83593a", "#70492c", "#8b6140"]); g.fillRect(x + 2, 0, 81, 512); g.strokeStyle = "#3a2414"; g.lineWidth = 4; g.strokeRect(x, -5, 85, 522); for (let i = 0; i < 9; i++) { g.strokeStyle = "#5a391f55"; g.lineWidth = 2; g.beginPath(); const q = x + rr(8, 78); g.moveTo(q, 0); g.bezierCurveTo(q + rr(-9, 9), 170, q + rr(-9, 9), 340, q, 512); g.stroke(); } } },
  tiles: g => { for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) { g.fillStyle = (x + y) % 2 ? "#9a5f48" : "#85503c"; g.fillRect(x * 64, y * 64, 64, 64); g.strokeStyle = "#573024"; g.lineWidth = 3; g.strokeRect(x * 64, y * 64, 64, 64); } speckle(g, 512, 512, ["#ffffff0c", "#0000000f"], 500, 20, 9); },
  white: g => { for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) { g.fillStyle = (x + y) % 2 ? "#cfd6d6" : "#bcc6c8"; g.fillRect(x * 64, y * 64, 64, 64); g.strokeStyle = "#8e9a9e"; g.lineWidth = 2; g.strokeRect(x * 64, y * 64, 64, 64); } },
  bark: g => { g.fillStyle = "#4d3a2e"; g.fillRect(0, 0, 512, 512); for (let i = 0; i < 170; i++) { g.strokeStyle = any(["#2d2019", "#6a5241", "#3a2a20"]); g.lineWidth = rr(1, 6); let x = R() * 512, y = 0; g.beginPath(); g.moveTo(x, 0); while (y < 512) { y += 40; x += rr(-9, 9); g.lineTo(x, y); } g.stroke(); } },
  roof: g => { g.fillStyle = "#8c3f28"; g.fillRect(0, 0, 512, 512); for (let y = 0; y < 512; y += 32) for (let x = -32; x < 512; x += 32) { g.fillStyle = any(["#a04b30", "#7b3422", "#934329"]); g.beginPath(); g.arc(x + (y / 32 % 2) * 16 + 16, y, 17, 0, PI); g.fill(); g.strokeStyle = "#3d1a12"; g.lineWidth = 3; g.stroke(); } },
  thatch: g => { g.fillStyle = "#8d713f"; g.fillRect(0, 0, 512, 512); strokes(g, ["#a88a50", "#6d552c", "#c0a265"], 26); },
  brick: g => { g.fillStyle = "#5b3a2e"; g.fillRect(0, 0, 512, 512); for (let y = 0; y < 512; y += 32) for (let x = -64; x < 512; x += 64) { g.fillStyle = any(["#96513a", "#87442f", "#a25c42"]); g.fillRect(x + (y / 32 % 2) * 32 + 2, y + 2, 60, 28); } } };
function pebbles(g, dark, light) { for (let i = 0; i < 80; i++) { const x = R() * 512, y = R() * 512, r = rr(2, 5); g.fillStyle = dark; g.beginPath(); g.ellipse(x, y + 1.5, r, r * .7, 0, 0, 7); g.fill(); g.fillStyle = light; g.beginPath(); g.ellipse(x, y, r * .85, r * .55, 0, 0, 7); g.fill(); } }
function strokes(g, cols, len = 12) { for (let i = 0; i < 7000; i++) { g.strokeStyle = any(cols); g.lineWidth = 1.5; const x = R() * 512, y = R() * 512; g.beginPath(); g.moveTo(x, y); g.lineTo(x + rr(-4, 4), y - rr(4, len)); g.stroke(); } }
const painted = name => keep("p" + name, () => { seedOf("paint" + name); return cv(512, 512, PAINT[name]); });
const surf = (name, rx = 1, ry = 1, o = {}) => keep(`s${name}|${rx}|${ry}|${JSON.stringify(o)}`, () => lam(0xffffff, { map: tex(painted(name), [rx, ry]), ...o }));
/* a wall: plaster with a darker skirting, stains, optional picture rail */
const wallPaint = (c, c2) => keep(`wall${c}${c2}`, () => { seedOf(c); return tex(cv(512, 512, g => { g.fillStyle = c; g.fillRect(0, 0, 512, 512); speckle(g, 512, 512, [rgba(shade(c, -.25), .12), rgba(shade(c, .25), .12)], 260, 46, 24); g.fillStyle = c2; g.fillRect(0, 372, 512, 140); g.fillStyle = shade(c2, -.45); g.fillRect(0, 366, 512, 9); g.fillRect(0, 494, 512, 18); })); });
/* words on a board, a letter, a sign */
function label(text, w, h, bg, fg, o = {}) {
  return tex(cv(w, h, g => {
    g.fillStyle = bg; g.fillRect(0, 0, w, h); if (o.frame) { g.strokeStyle = o.frame; g.lineWidth = h * .05; g.strokeRect(h * .05, h * .05, w - h * .1, h - h * .1); }
    if (o.paint) o.paint(g, w, h); if (!text) return;
    const f = fitText(g, text, w * .82, o.lines || 2, h * (o.size || .5), 16, FONT_TOON, 700); setFont(g, f.px, FONT_TOON, 700); g.textAlign = "center"; g.textBaseline = "middle"; g.fillStyle = fg;
    f.lines.forEach((l, i) => g.fillText(l, w / 2, h * (o.y || .54) + (i - (f.lines.length - 1) / 2) * f.px * 1.12));
  }));
}
const BLOB = tex(cv(128, 128, g => { const a = g.createRadialGradient(64, 64, 0, 64, 64, 64); a.addColorStop(0, "rgba(255,255,255,1)"); a.addColorStop(.4, "rgba(255,255,255,.35)"); a.addColorStop(1, "rgba(255,255,255,0)"); g.fillStyle = a; g.fillRect(0, 0, 128, 128); }));
const glow = (c, s, p, o = .6) => { const m = new T3.Sprite(new T3.SpriteMaterial({ map: BLOB, color: c, blending: T3.AdditiveBlending, depthWrite: false, opacity: o, fog: false })); m.scale.setScalar(s); m.userData.o = o; if (p) p.add(m); return m; };

/* ------------------------------------------------ plants */
const leafG = (() => { const g = new T3.BufferGeometry(); g.setAttribute("position", new T3.Float32BufferAttribute([0, -1, 0, .55, 0, .12, 0, 1, 0, -.55, 0, .12], 3)); g.setIndex([0, 1, 2, 0, 2, 3]); g.setAttribute("normal", new T3.Float32BufferAttribute([0, 0, 1, .4, 0, .9, 0, 0, 1, -.4, 0, .9], 3)); return g; })();
const GREENS = [["#2f6b34", "#24562c", "#3d7d3a", "#1d4727"], ["#3f7a35", "#2d6230", "#55913f", "#244f29"], ["#6a7a2f", "#54662a", "#83903a", "#475724"]];
/* leaves laid like scales over balls [x, y, z, r] */
function leaves(balls, n, size, cols) {
  const m = new T3.InstancedMesh(leafG, lam(0xffffff, { side: T3.DoubleSide }), n), d = new T3.Object3D(), c = new T3.Color(), tot = balls.reduce((s, k) => s + k[3] * k[3], 0); let i = 0;
  for (const k of balls) { const q = Math.round(n * k[3] * k[3] / tot); for (let j = 0; j < q && i < n; j++, i++) { const v = V3(rr(-1, 1), rr(-1, 1), rr(-1, 1)).normalize(), r = k[3] * rr(.8, 1.06); d.position.set(k[0] + v.x * r, k[1] + v.y * r * .8, k[2] + v.z * r); d.lookAt(d.position.x + v.x + rr(-.5, .5), d.position.y + v.y + rr(-.3, .7), d.position.z + v.z + rr(-.5, .5)); d.rotateZ(R() * 6.3); d.scale.setScalar(size * rr(.7, 1.3)); d.updateMatrix(); m.setMatrixAt(i, d.matrix); c.set(any(cols)).multiplyScalar(.75 + .4 * (v.y * .5 + .5)); m.setColorAt(i, c); } }
  m.count = i; m.frustumCulled = false; return m;
}
const crown = (g, balls, n, size, cols, dark = 0x14301c) => { balls.forEach(q => at(mesh(ball(q[3] * .86, 14, 10), lam(dark), g, 0, true), q[0], q[1], q[2])); g.add(leaves(balls, n, size, cols)); };
let _frond;
const PLANTS = {
  bush: s => { const g = new T3.Group(), k = []; for (let i = 0; i < 4; i++) k.push([rr(-.45, .45) * s, rr(.2, .45) * s, rr(-.3, .3) * s, rr(.3, .45) * s]); crown(g, k, 300, .075 * Math.sqrt(s), GREENS[1]); return g; },
  tree: s => { const g = new T3.Group(), h = 2.3 * s; mesh(lathe([[.3 * s, 0], [.17 * s, .3 * s], [.13 * s, h]], 12), surf("bark", 2, 1), g, .016); crown(g, [[0, h + .5 * s, 0, 1.05 * s], [-.7 * s, h + .1 * s, .1, .75 * s], [.75 * s, h + .15 * s, -.1, .72 * s], [.1, h + 1.2 * s, 0, .7 * s]], 1500, .11 * s, GREENS[Math.floor(R() * 2)]); return g; },
  palm: (s, lean = rr(-.9, .9)) => {
    const g = new T3.Group(), h = 5.2 * s, pts = []; for (let i = 0; i <= 8; i++) { const u = i / 8; pts.push(V3(lean * u * u, h * u, 0)); } mesh(tube(pts, .11, 16), lam(0x5a4a3c), g, .012);
    if (!_frond) { const t = tex(cv(512, 160, (a, w, q) => { for (let i = 0; i < 64; i++) { const u = i / 64, x = u * w, l = q * .5 * Math.sin(PI * (.12 + u * .86)); a.strokeStyle = ["#2b5a30", "#3a7238", "#1f4627"][i % 3]; a.lineWidth = 6; for (const z of [-1, 1]) { a.beginPath(); a.moveTo(x, q / 2); a.lineTo(x + 26, q / 2 + z * l); a.stroke(); } } a.strokeStyle = "#5a7a3a"; a.lineWidth = 5; a.beginPath(); a.moveTo(0, q / 2); a.lineTo(w, q / 2); a.stroke(); })); const p = new T3.PlaneGeometry(2.3, .75, 12, 2), q = p.attributes.position; for (let i = 0; i < q.count; i++) { const X = q.getX(i) + 1.15, y = q.getY(i); q.setXYZ(i, X * .93, .32 * Math.sin(X * 1.5) - .21 * X * X - Math.abs(y) * .35, y); } p.computeVertexNormals(); _frond = [p, lam(0xffffff, { map: t, alphaTest: .4, side: T3.DoubleSide })]; }
    const top = new T3.Group(); top.position.copy(pts[8]); for (let i = 0; i < 11; i++) { const f = new T3.Mesh(..._frond); f.rotation.set(0, i * 2.4 + R(), rr(-.25, .45), "YXZ"); f.scale.setScalar(rr(.85, 1.15)); top.add(f); } for (let i = 0; i < 4; i++) at(mesh(ball(.12, 10, 8), lam(0x6a7a35), top, .01), Math.cos(i * 1.6) * .17, -.13, Math.sin(i * 1.6) * .17); g.add(top); g.userData.sway = top; return g;
  },
  banyan: s => {
    const g = new T3.Group(), bark = surf("bark", 3, 1), trunk = lathe([[.95, 0], [.68, .25], [.52, .8], [.5, 1.8], [.62, 2.8], [.9, 3.5]], 22), p = trunk.attributes.position; for (let i = 0; i < p.count; i++) { const x = p.getX(i), z = p.getZ(i), a = Math.atan2(z, x), k = 1 + .16 * Math.sin(a * 6) * (1.2 - p.getY(i) / 4); p.setX(i, x * k); p.setZ(i, z * k); } trunk.computeVertexNormals(); mesh(trunk, bark, g, .02);
    [[-1.6, 4.3, .3], [1.7, 4.4, .7], [.2, 4.7, -1.2], [1.1, 4.2, 1.4]].forEach(q => mesh(new T3.TubeGeometry(new T3.QuadraticBezierCurve3(V3(0, 2.6, 0), V3(q[0] * .4, 3.8, q[2] * .4), V3(...q)), 10, .2, 8), bark, g, .02));
    for (let i = 0; i < 24; i++) { const h = rr(1, 2.6); at(mesh(cyl(.018, .009, h, 5), lam(0x5b4636), g, .006), rr(-1.9, 1.5), 4.2 - h / 2, rr(-1, 1.3)); }
    crown(g, [[0, 5.4, 0, 1.6], [-1.8, 4.9, .3, 1.3], [1.9, 4.9, .7, 1.25], [1.2, 4.75, 1.4, 1.05], [-.7, 4.8, 1.3, 1.1], [.3, 5, -1.5, 1.4], [2.7, 5.2, .2, .9]], 6000, .11, GREENS[0], 0x10281a); g.scale.setScalar(s); return g;
  },
  bare: s => { const g = new T3.Group(), m = lam(0x3b302c), go = (a, d, l, r, n) => { const b = a.clone().addScaledVector(d, l); rod(a, b, r, m, g, .008, 6); if (n) for (let i = 0; i < 3; i++) go(b, d.clone().add(V3(rr(-.9, .9), rr(-.1, .5), rr(-.6, .6))).normalize(), l * rr(.55, .8), r * .6, n - 1); }; go(V3(0, 0, 0), V3(rr(-.1, .1), 1, 0).normalize(), 1.5 * s, .13 * s, 3); return g; },
  banana: s => { const g = new T3.Group(); mesh(cyl(.09 * s, .13 * s, 1.1 * s, 12), lam(0x6f8a45), g, .012).position.y = .55 * s; const m = lam(0x4f8a3a, { side: T3.DoubleSide }); for (let i = 0; i < 8; i++) { const p = new T3.PlaneGeometry(1.25 * s, .36 * s, 10, 2), q = p.attributes.position; for (let j = 0; j < q.count; j++) { const x = q.getX(j) + .62 * s, y = q.getY(j) * Math.sin(PI * clamp(.08 + x / (1.3 * s))); q.setXYZ(j, x, x * .75 - .75 * x * x / s + Math.abs(y) * .4, y); } p.computeVertexNormals(); const l = new T3.Mesh(p, m); l.position.y = 1.05 * s; l.rotation.y = i * 2.4; g.add(l); } return g; },
  rock: s => { const g = new T3.Group(), b = new T3.IcosahedronGeometry(.5 * s, 2), p = b.attributes.position; for (let i = 0; i < p.count; i++) { const k = 1 + .22 * Math.sin(p.getX(i) * 7 / s + s * 9) * Math.cos(p.getZ(i) * 6 / s); p.setXYZ(i, p.getX(i) * k * 1.2, Math.max(-.12 * s, p.getY(i) * k * .8), p.getZ(i) * k); } b.computeVertexNormals(); mesh(b, lam(0x77716c), g, .016).position.y = .1 * s; return g; } };
/* blades of grass in the given area; keep(x, z) says where none grow */
function grass(n, x0, x1, z0, z1, off, cols = GREENS[1], high = .26) {
  const b = new T3.BufferGeometry(); b.setAttribute("position", new T3.Float32BufferAttribute([-.018, 0, 0, .018, 0, 0, .02, 1, .12], 3)); b.setAttribute("normal", new T3.Float32BufferAttribute([0, .6, .8, 0, .6, .8, 0, 1, 0], 3));
  const m = new T3.InstancedMesh(b, lam(0xffffff, { side: T3.DoubleSide }), n), d = new T3.Object3D(), c = new T3.Color(); let k = 0;
  for (let i = 0; i < n * 3 && k < n; i++) { const z = z1 - Math.pow(R(), 1.5) * (z1 - z0), x = rr(x0, x1); if (off && off(x, z)) continue; d.position.set(x, 0, z); d.rotation.set(rr(-.3, .3), R() * 6.3, rr(-.3, .3)); d.scale.set(1, rr(.3, 1) * high, 1); d.updateMatrix(); m.setMatrixAt(k, d.matrix); m.setColorAt(k++, c.set(any(cols))); }
  m.count = k; m.frustumCulled = false; return m;
}
