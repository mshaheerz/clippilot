/* 3D Low-Poly kit: a flat-shaded low-poly island (terrain, trees, rocks, water, clouds, sky gradient, fog,
   warm light) built by code with three.js (vendored, no network). Each scene places its props on the
   stage in the middle and the camera moves slowly; text is drawn in 2D on top. */
"use strict";
const LP_PALETTES = {
  meadow: { top: "#4f97e0", bottom: "#d4ecf7", fog: "#cfe6f2", sun: "#fff1d8", sunI: 2.1, hemiSky: "#dff1ff", hemiGround: "#6d8a46", hemiI: 1.1, grass: ["#86bd4d", "#73ad41", "#94c95a", "#6aa23c"], rock: "#8f9196", sand: "#e9d6a0", water: "#3f9ed8", leaves: ["#4f9c3a", "#3f8a34", "#68b544", "#7cc04f"], trunk: "#7a4b2a", accent: "#ffd84a", sunDir: [-.6, .9, .45] },
  golden: { top: "#e9824b", bottom: "#ffe0a3", fog: "#ffd3a0", sun: "#ffd1a0", sunI: 2.3, hemiSky: "#ffe8cf", hemiGround: "#8a7a45", hemiI: 1.25, grass: ["#b9c94f", "#a7bd46", "#c9d262", "#9cb441"], rock: "#9b8f86", sand: "#efd49a", water: "#4b9fc9", leaves: ["#6a9a34", "#7fa83b", "#5b8a2e", "#c9a43a"], trunk: "#6b3f22", accent: "#ffe66b", sunDir: [-.9, .45, .3] },
  dusk: { top: "#2a2b62", bottom: "#f0907e", fog: "#c98485", sun: "#ffb38c", sunI: 1.6, hemiSky: "#a7a3e8", hemiGround: "#3e3550", hemiI: 1.0, grass: ["#5f8a4a", "#557d44", "#6b9650", "#4c7040"], rock: "#7e7a86", sand: "#d9b79a", water: "#4b6fa8", leaves: ["#3f7046", "#35623f", "#4f8050", "#8a6a8a"], trunk: "#5a3a2a", accent: "#ffcf6b", sunDir: [.8, .35, .2] },
  night: { top: "#060a22", bottom: "#28407a", fog: "#1d2c58", sun: "#a9bcff", sunI: 1.1, hemiSky: "#5d74c4", hemiGround: "#1a2238", hemiI: .9, grass: ["#3d6a55", "#355f4c", "#457560", "#2f5544"], rock: "#5d6378", sand: "#8f8a9a", water: "#22427a", leaves: ["#2c5a48", "#25503f", "#356a55", "#2a4f63"], trunk: "#3d2a24", accent: "#ffe27a", sunDir: [.5, .8, .3], stars: true },
  snow: { top: "#8fbde6", bottom: "#f1f6fb", fog: "#e8f0f8", sun: "#fff6ea", sunI: 2.0, hemiSky: "#ffffff", hemiGround: "#9fb2c6", hemiI: 1.2, grass: ["#f3f7fb", "#e6eef6", "#dde8f2", "#eef3f8"], rock: "#8d97a6", sand: "#e7edf3", water: "#5c9fcf", leaves: ["#2f6b52", "#2a6049", "#3a7a5e", "#e9f1f7"], trunk: "#5e4434", accent: "#ff8a5c", sunDir: [-.5, .8, .5] },
  desert: { top: "#4f9ae0", bottom: "#ffe8bd", fog: "#ffe1b3", sun: "#fff0d0", sunI: 2.3, hemiSky: "#fff0d8", hemiGround: "#b88a52", hemiI: 1.1, grass: ["#e8c27e", "#ddb46c", "#efcd8c", "#d6a862"], rock: "#c07a4f", sand: "#f0d49a", water: "#3fa7c4", leaves: ["#5f9a46", "#6aa64e", "#4f8a3e", "#7ab055"], trunk: "#7a5232", accent: "#ff6b4a", sunDir: [-.7, .8, .35] },
};
const HEAD = '"Segoe UI Black","Arial Black","Nirmala UI",' + FONT_UI;
const BODY = '"Segoe UI","Nirmala UI",' + FONT_UI;
let P = LP_PALETTES.meadow, R3 = null, SCENE = null, CAM = null, GL = null, WATER = null, CLOUDS = [], SCN = [], CHAR = null, STARS = null;
const STAGE_Y = 1.2;
const V = (x, y, z) => new THREE.Vector3(x, y, z);

/* ------------------------------------------------------------------ materials + helpers */
const _mats = new Map();
function mat(c, emissive = 0, opacity = 1) {
  const key = c + ":" + emissive + ":" + opacity;
  if (!_mats.has(key)) {
    const m = new THREE.MeshLambertMaterial({ color: c, flatShading: true, transparent: opacity < 1, opacity });
    if (emissive) { m.emissive = new THREE.Color(c); m.emissiveIntensity = emissive; }
    _mats.set(key, m);
  }
  return _mats.get(key);
}
function mesh(geo, c, opts = {}) {
  const m = new THREE.Mesh(geo, mat(c, opts.e || 0, opts.o ?? 1));
  if (opts.p) m.position.set(...opts.p);
  if (opts.r) m.rotation.set(...opts.r);
  if (opts.s) typeof opts.s === "number" ? m.scale.setScalar(opts.s) : m.scale.set(...opts.s);
  return m;
}
function group(...kids) { const g = new THREE.Group(); kids.forEach(k => k && g.add(k)); return g; }
/* jitter the vertices of a geometry (for rocks, brains...) deterministically */
function jitter(geo, amt, seed) {
  geo = geo.index ? geo.toNonIndexed() : geo;
  const p = geo.attributes.position, R = rnd(seed), seen = new Map();
  for (let i = 0; i < p.count; i++) {
    const k = `${p.getX(i).toFixed(3)},${p.getY(i).toFixed(3)},${p.getZ(i).toFixed(3)}`;
    if (!seen.has(k)) seen.set(k, [(R() - .5) * amt, (R() - .5) * amt, (R() - .5) * amt]);
    const d = seen.get(k); p.setXYZ(i, p.getX(i) + d[0], p.getY(i) + d[1], p.getZ(i) + d[2]);
  }
  geo.computeVertexNormals();
  return geo;
}
function shapeFromPts(pts, s = .03) {
  const sh = new THREE.Shape();
  pts.forEach(([px, py], i) => i ? sh.lineTo((px - 50) * s, (50 - py) * s) : sh.moveTo((px - 50) * s, (50 - py) * s));
  return sh;
}

/* ------------------------------------------------------------------ props (3D) */
const PCOL = () => ({ a: P.accent, b: "#ff6b5a", c: "#ffffff" });
const MODELS = {
  tree: () => group(mesh(new THREE.CylinderGeometry(.14, .22, 1.3, 5), P.trunk, { p: [0, .65, 0] }), mesh(new THREE.IcosahedronGeometry(.95, 0), P.leaves[0], { p: [0, 1.75, 0] }), mesh(new THREE.IcosahedronGeometry(.6, 0), P.leaves[2], { p: [.45, 1.3, .2] })),
  pine: () => group(mesh(new THREE.CylinderGeometry(.12, .18, .8, 5), P.trunk, { p: [0, .4, 0] }), mesh(new THREE.ConeGeometry(.95, 1.3, 7), P.leaves[1], { p: [0, 1.25, 0] }), mesh(new THREE.ConeGeometry(.75, 1.1, 7), P.leaves[0], { p: [0, 1.85, 0] }), mesh(new THREE.ConeGeometry(.5, .9, 7), P.leaves[2], { p: [0, 2.4, 0] })),
  rock: (s = 7) => group(mesh(jitter(new THREE.DodecahedronGeometry(.9, 0), .35, s), P.rock, { p: [0, .55, 0], s: [1.25, .85, 1] }), mesh(jitter(new THREE.DodecahedronGeometry(.45, 0), .2, s + 1), P.rock, { p: [.9, .3, .3] })),
  house: () => {
    const roof = new THREE.ConeGeometry(1.45, 1.1, 4); roof.rotateY(Math.PI / 4);
    return group(mesh(new THREE.BoxGeometry(2, 1.4, 1.6), "#f3e3c7", { p: [0, .7, 0] }), mesh(roof, "#c8553d", { p: [0, 1.95, 0], s: [1, 1, .82] }),
      mesh(new THREE.BoxGeometry(.45, .8, .06), "#7a4b2a", { p: [0, .4, .81] }), mesh(new THREE.BoxGeometry(.4, .4, .06), "#9fd3f5", { p: [-.6, .85, .81], e: .2 }), mesh(new THREE.BoxGeometry(.4, .4, .06), "#9fd3f5", { p: [.6, .85, .81], e: .2 }));
  },
  cloud: () => group(mesh(new THREE.IcosahedronGeometry(.9, 0), "#ffffff", { p: [0, .9, 0], e: .45 }), mesh(new THREE.IcosahedronGeometry(.7, 0), "#f4f7fb", { p: [-.9, .7, 0], e: .4 }), mesh(new THREE.IcosahedronGeometry(.65, 0), "#f4f7fb", { p: [.9, .65, .1], e: .4 })),
  sun: () => { const g = group(mesh(new THREE.IcosahedronGeometry(1, 1), "#ffcf3a", { p: [0, 1.6, 0], e: .7 })); for (let i = 0; i < 8; i++) { const c = mesh(new THREE.ConeGeometry(.18, .5, 4), "#ffb02e", { e: .6 }); const a = i * Math.PI / 4; c.position.set(Math.cos(a) * 1.45, 1.6 + Math.sin(a) * 1.45, 0); c.rotation.z = a - Math.PI / 2; g.add(c); } return g; },
  moon: () => group(mesh(jitter(new THREE.IcosahedronGeometry(1, 1), .12, 3), "#f3efd8", { p: [0, 1.6, 0], e: .45 })),
  mountain: () => group(mesh(new THREE.ConeGeometry(1.6, 2.8, 6), P.rock, { p: [0, 1.4, 0] }), mesh(new THREE.ConeGeometry(.62, 1.1, 6), "#ffffff", { p: [0, 2.26, 0] })),
  flower: () => { const g = group(mesh(new THREE.CylinderGeometry(.05, .06, 1.6, 4), "#3f8a34", { p: [0, .8, 0] }), mesh(new THREE.IcosahedronGeometry(.22, 0), "#ffcf3a", { p: [0, 1.65, .05] })); for (let i = 0; i < 6; i++) { const a = i * Math.PI / 3; g.add(mesh(new THREE.IcosahedronGeometry(.24, 0), "#ff6b8a", { p: [Math.cos(a) * .38, 1.65 + Math.sin(a) * .38, 0], s: [1, 1, .5] })); } g.add(mesh(new THREE.ConeGeometry(.25, .6, 4), "#5fae45", { p: [.25, .6, 0], r: [0, 0, -.9] })); return g; },
  fish: () => group(mesh(new THREE.OctahedronGeometry(.8, 0), "#ff8a3d", { p: [0, 1.4, 0], s: [1.6, .9, .55] }), mesh(new THREE.ConeGeometry(.5, .8, 4), "#ff6b2a", { p: [-1.45, 1.4, 0], r: [0, 0, Math.PI / 2] }), mesh(new THREE.IcosahedronGeometry(.1, 0), "#1a1a1a", { p: [.75, 1.55, .32] })),
  bee: () => { const g = group(mesh(new THREE.SphereGeometry(.7, 7, 5), "#ffc21a", { p: [0, 1.5, 0], s: [1.35, 1, 1] }), mesh(new THREE.CylinderGeometry(.7, .7, .18, 8), "#2a2018", { p: [-.2, 1.5, 0], r: [0, 0, Math.PI / 2], s: [1, 1, 1] }), mesh(new THREE.CylinderGeometry(.62, .62, .18, 8), "#2a2018", { p: [.35, 1.5, 0], r: [0, 0, Math.PI / 2] }), mesh(new THREE.IcosahedronGeometry(.4, 0), "#2a2018", { p: [.95, 1.62, 0] })); const w1 = mesh(new THREE.CircleGeometry(.6, 6), "#eaf6ff", { p: [0, 2.15, .3], r: [-.4, 0, .3], o: .75 }), w2 = mesh(new THREE.CircleGeometry(.6, 6), "#eaf6ff", { p: [0, 2.15, -.3], r: [.4, 0, .3], o: .75 }); w1.material.side = THREE.DoubleSide; g.add(w1, w2); g.userData.hover = 1; g.userData.wings = [w1, w2]; return g; },
  hive: () => { const pts = [[0, 0], [.95, 0], [1.05, .35], [.95, .7], [1, 1.05], [.85, 1.4], [.78, 1.75], [.5, 2.1], [0, 2.25]].map(([a, b]) => new THREE.Vector2(a, b)); return group(mesh(new THREE.LatheGeometry(pts, 9), "#f2b233"), mesh(new THREE.CircleGeometry(.28, 8), "#3a2412", { p: [0, .45, .99] })); },
  honey: () => group(mesh(new THREE.CylinderGeometry(.85, .8, 1.7, 9), "#f5a623", { p: [0, .85, 0], e: .1 }), mesh(new THREE.CylinderGeometry(.9, .9, .3, 9), "#c8553d", { p: [0, 1.85, 0] }), mesh(new THREE.CylinderGeometry(.87, .87, .1, 9), "#ffffff", { p: [0, 1.25, 0] }), mesh(new THREE.ConeGeometry(.16, .5, 5), "#f5a623", { p: [.55, 1.55, .6], r: [Math.PI, 0, 0], e: .15 })),
  salt: () => { const g = group(mesh(new THREE.CylinderGeometry(.6, .72, 1.5, 8), "#f4f6f8", { p: [0, .75, 0] }), mesh(new THREE.SphereGeometry(.6, 8, 4, 0, Math.PI * 2, 0, Math.PI / 2), "#b7c2cc", { p: [0, 1.5, 0] })); const R = rnd(9); for (let i = 0; i < 9; i++) g.add(mesh(new THREE.BoxGeometry(.22, .22, .22), "#ffffff", { p: [1 + R() * .7, .11 + (i > 5 ? .2 : 0), (R() - .5) * .9], r: [R(), R(), R()] })); return g; },
  crystal: () => group(mesh(new THREE.OctahedronGeometry(.9, 0), P.accent, { p: [0, 1.6, 0], s: [.8, 1.5, .8], e: .25 }), mesh(new THREE.OctahedronGeometry(.4, 0), "#9fe3ff", { p: [.8, .7, .2], s: [.8, 1.4, .8], e: .2 })),
  drop: () => { const g = group(mesh(new THREE.IcosahedronGeometry(.9, 1), "#3fb0ff", { p: [0, 1.25, 0], e: .12 }), mesh(new THREE.ConeGeometry(.66, 1.35, 10, 1, true), "#3fb0ff", { p: [0, 2.3, 0], e: .12 }), mesh(new THREE.IcosahedronGeometry(.18, 0), "#e8f7ff", { p: [-.38, 1.55, .62], e: .6 })); g.userData.hover = 1; return g; },
  wave: () => {
    const top = jitter(new THREE.CylinderGeometry(1.7, 1.7, .5, 9, 1), .18, 4);
    const g = group(mesh(new THREE.CylinderGeometry(1.75, 1.6, .9, 9), "#e9d6a0", { p: [0, .35, 0] }), mesh(top, "#2f95dc", { p: [0, .9, 0] }));
    const R = rnd(4);
    for (let i = 0; i < 5; i++) { const a = R() * 6.28, d = R() * 1.1; g.add(mesh(new THREE.ConeGeometry(.35, .45, 4), i % 2 ? "#5fc0f0" : "#d9f2ff", { p: [Math.cos(a) * d, 1.25, Math.sin(a) * d], r: [0, R() * 3, 0], s: [1.6, 1, .7] })); }
    const boat = MODELS.boat(); boat.scale.setScalar(.55); boat.position.set(.4, 1.05, .2); boat.userData.hover = 1; g.add(boat);
    return g;
  },
  fire: () => { const g = group(mesh(new THREE.BoxGeometry(1.5, .22, .22), "#6b3f22", { p: [0, .12, 0], r: [0, .5, 0] }), mesh(new THREE.BoxGeometry(1.5, .22, .22), "#6b3f22", { p: [0, .12, 0], r: [0, -.5, 0] })); [["#ff4a1c", .7, 1.6], ["#ff9a1f", .5, 1.25], ["#ffe04a", .3, .9]].forEach(([c, r, h], i) => { const m = mesh(new THREE.ConeGeometry(r, h, 6), c, { p: [0, .2 + h / 2, 0], e: .7 }); m.userData.flicker = i + 1; g.add(m); }); return g; },
  coin: () => { const g = group(mesh(new THREE.CylinderGeometry(1, 1, .25, 10), "#ffc93a", { r: [Math.PI / 2, 0, 0], e: .15 }), mesh(new THREE.CylinderGeometry(.7, .7, .3, 10), "#ffb21a", { r: [Math.PI / 2, 0, 0] })); g.position.y = 1.6; const o = group(g); o.userData.spin = g; return o; },
  globe: () => { const geo = new THREE.IcosahedronGeometry(1.2, 1).toNonIndexed(), R = rnd(5), cols = [], c1 = new THREE.Color("#3f8fe0"), c2 = new THREE.Color("#5fbf4a"); for (let f = 0; f < geo.attributes.position.count / 3; f++) { const c = R() < .38 ? c2 : c1; for (let k = 0; k < 3; k++) cols.push(c.r, c.g, c.b); } geo.setAttribute("color", new THREE.Float32BufferAttribute(cols, 3)); const m = new THREE.Mesh(geo, new THREE.MeshLambertMaterial({ vertexColors: true, flatShading: true })); m.position.y = 1.6; const g = group(m); g.userData.spin = m; return g; },
  rocket: () => { const g = group(mesh(new THREE.CylinderGeometry(.5, .55, 1.8, 8), "#f4f6f8", { p: [0, 1.4, 0] }), mesh(new THREE.ConeGeometry(.5, .9, 8), "#ff5a4a", { p: [0, 2.75, 0] }), mesh(new THREE.CylinderGeometry(.2, .2, .1, 8), "#4fb6ff", { p: [0, 1.8, .5], r: [Math.PI / 2, 0, 0], e: .3 })); for (let i = 0; i < 3; i++) { const f = mesh(new THREE.BoxGeometry(.08, .6, .5), "#ff5a4a"); const a = i * 2.09; f.position.set(Math.cos(a) * .55, .7, Math.sin(a) * .55); f.rotation.y = -a; g.add(f); } const fl = mesh(new THREE.ConeGeometry(.32, .8, 6), "#ffb02e", { p: [0, .2, 0], r: [Math.PI, 0, 0], e: .8 }); fl.userData.flicker = 2; g.add(fl); g.userData.hover = 1; return g; },
  bulb: () => group(mesh(new THREE.IcosahedronGeometry(.95, 1), "#fff3a8", { p: [0, 1.9, 0], e: .75 }), mesh(new THREE.CylinderGeometry(.42, .5, .6, 8), "#a9b0b8", { p: [0, .95, 0] }), mesh(new THREE.CylinderGeometry(.3, .3, .2, 8), "#5d646c", { p: [0, .58, 0] })),
  book: () => { const l = mesh(new THREE.BoxGeometry(1.2, .14, 1.6), "#ffffff", { p: [-.6, .9, 0], r: [0, 0, .25] }), r = mesh(new THREE.BoxGeometry(1.2, .14, 1.6), "#ffffff", { p: [.6, .9, 0], r: [0, 0, -.25] }); return group(mesh(new THREE.BoxGeometry(2.6, .1, 1.8), "#c8553d", { p: [0, .72, 0] }), l, r); },
  boat: () => { const hull = new THREE.Shape([V(-1.3, .5), V(1.3, .5), V(.9, 0), V(-.9, 0)].map(v => new THREE.Vector2(v.x, v.y))); const hg = new THREE.ExtrudeGeometry(hull, { depth: .8, bevelEnabled: false }); hg.translate(0, 0, -.4); const sail = new THREE.Shape([new THREE.Vector2(0, 0), new THREE.Vector2(0, 1.6), new THREE.Vector2(1, 0)]); const sg = new THREE.ExtrudeGeometry(sail, { depth: .05, bevelEnabled: false }); return group(mesh(hg, "#9b5a32", { p: [0, .2, 0] }), mesh(new THREE.CylinderGeometry(.05, .05, 2, 5), "#5a3a22", { p: [0, 1.7, 0] }), mesh(sg, "#ffffff", { p: [.06, .9, 0] })); },
  person: () => makeCharacter(),
};
const MODEL_ALIAS = { water: "drop", ocean: "wave", sea: "wave", earth: "globe", world: "globe", idea: "bulb", light: "bulb", money: "coin", gold: "coin", honeybee: "bee", home: "house", user: "person", night: "moon", salt: "salt", river: "wave", nature: "tree", energy: "crystal", gem: "crystal" };
function makeProp(name, seed = 1) {
  let n = String(name || "").toLowerCase();
  const own = (S.custom_props || {})[n];
  if (own && own.solids?.length) return customModel(own.solids);
  if (!MODELS[n] && MODELS[MODEL_ALIAS[n]]) n = MODEL_ALIAS[n];
  if (MODELS[n]) return MODELS[n](seed);
  return iconToken(iconName(name));
}
/* any 2D icon as a chunky extruded 3D token standing up */
function iconToken(name) {
  const g = new THREE.Group(), cols = { a: P.accent, b: "#ff6b5a", c: "#ffffff" };
  const back = mesh(new THREE.CylinderGeometry(1.55, 1.55, .3, 12), "#ffffff", { r: [Math.PI / 2, 0, 0], p: [0, 0, -.25] });
  g.add(back);
  ICONS[name].forEach((pt, i) => {
    const info = pathInfo(pt.d);
    if (pt.f) {
      info.polys.forEach(poly => {
        if (poly.length < 3) return;
        const geo = new THREE.ExtrudeGeometry(shapeFromPts(poly), { depth: .22, bevelEnabled: false, curveSegments: 1 });
        g.add(mesh(geo, cols[pt.f] === "#ffffff" ? "#e9eef3" : cols[pt.f] || NATURAL[pt.f], { p: [0, 0, i * .05] }));
      });
    }
    if (pt.s !== false && (!pt.f || i === 0)) {
      info.polys.forEach(poly => {
        if (poly.length < 2) return;
        const curve = new THREE.CatmullRomCurve3(poly.filter((_, k) => k % 2 === 0 || k === poly.length - 1).map(([px, py]) => V((px - 50) * .03, (50 - py) * .03, .3 + i * .05)));
        g.add(mesh(new THREE.TubeGeometry(curve, Math.min(48, poly.length), .07 * (pt.w || 1), 4, false), "#2a2f3a"));
      });
    }
  });
  g.position.y = 1.7;
  const o = group(g); o.userData.token = g;
  return o;
}
function makeCharacter() {
  const skin = "#f2c29b", shirt = "#ff6b4a", pants = "#3a4a6b";
  const body = mesh(new THREE.CylinderGeometry(.32, .4, .9, 6), shirt, { p: [0, 1.35, 0] });
  const head = mesh(new THREE.IcosahedronGeometry(.32, 1), skin, { p: [0, 2.1, 0] });
  const hair = mesh(new THREE.SphereGeometry(.34, 6, 3, 0, Math.PI * 2, 0, Math.PI / 2.2), "#3a2418", { p: [0, 2.14, -.02] });
  const leg = x0 => { const g = group(mesh(new THREE.BoxGeometry(.2, .85, .22), pants, { p: [0, -.42, 0] })); g.position.set(x0, .9, 0); return g; };
  const arm = x0 => { const g = group(mesh(new THREE.BoxGeometry(.16, .75, .18), shirt, { p: [0, -.36, 0] }), mesh(new THREE.IcosahedronGeometry(.1, 0), skin, { p: [0, -.78, 0] })); g.position.set(x0, 1.75, 0); return g; };
  const L1 = leg(-.13), L2 = leg(.13), A1 = arm(-.44), A2 = arm(.44);
  const g = group(body, head, hair, L1, L2, A1, A2);
  g.userData.limbs = { L1, L2, A1, A2 };
  return g;
}
function animCharacter(c, t, walking, wave = false) {
  const { L1, L2, A1, A2 } = c.userData.limbs, s = walking ? Math.sin(t * 9) * .6 : 0;
  L1.rotation.x = s; L2.rotation.x = -s; A1.rotation.x = -s * .8; A2.rotation.x = s * .8;
  if (wave) { A2.rotation.z = 2.6 + Math.sin(t * 8) * .35; } else A2.rotation.z = 0;
  c.children[0].position.y = 1.35 + (walking ? Math.abs(Math.sin(t * 9)) * .05 : Math.sin(t * 2) * .01);
}
function pedestal() {
  return group(mesh(new THREE.CylinderGeometry(1.5, 1.75, .45, 7), "#d9d3c7", { p: [0, .22, 0] }), mesh(new THREE.CylinderGeometry(1.25, 1.5, .2, 7), "#efe9de", { p: [0, .55, 0] }));
}
function shadowBlob(r = 1.4) { const m = new THREE.Mesh(new THREE.CircleGeometry(r, 12), new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: .22, depthWrite: false })); m.rotation.x = -Math.PI / 2; m.position.y = .02; return m; }

/* ------------------------------------------------------------------ world */
function heightAt(x, z, R) {
  const d = Math.hypot(x, z);
  let h = 0;
  for (const w of R.waves) h += Math.sin(x * w[0] + z * w[1] + w[2]) * w[3];
  const island = 1 - smooth(26, 46, d);
  h = (h + 1.6) * island - (1 - island) * 1.5;
  const back = smooth(10, 34, -z) * smooth(14, 40, d) * 7;  /* hills behind the stage */
  h += back * island;
  const stage = 1 - smooth(7, 13, d);
  return lerp(h, STAGE_Y, stage);
}
function buildWorld(seed) {
  const R = rnd(seed);
  const T = { waves: Array.from({ length: 5 }, (_, i) => [(R() - .5) * .35 * (i + 1) * .5, (R() - .5) * .35 * (i + 1) * .5, R() * 6.28, .6 / (i + 1)]) };
  SCENE = new THREE.Scene();
  SCENE.fog = new THREE.Fog(new THREE.Color(P.fog), 30, 120);
  /* sky gradient as the background */
  const sc = document.createElement("canvas"); sc.width = 4; sc.height = 512;
  const sx = sc.getContext("2d"), g = sx.createLinearGradient(0, 0, 0, 512); g.addColorStop(0, P.top); g.addColorStop(.75, P.bottom); g.addColorStop(1, P.fog);
  sx.fillStyle = g; sx.fillRect(0, 0, 4, 512);
  const tex = new THREE.CanvasTexture(sc); tex.colorSpace = THREE.SRGBColorSpace; SCENE.background = tex;
  SCENE.add(new THREE.HemisphereLight(P.hemiSky, P.hemiGround, P.hemiI));
  const sun = new THREE.DirectionalLight(P.sun, P.sunI); sun.position.set(...P.sunDir.map(v => v * 50)); SCENE.add(sun);
  SCENE.add(new THREE.AmbientLight(0xffffff, .15));
  /* terrain */
  const size = 110, seg = 70, geo = new THREE.PlaneGeometry(size, size, seg, seg); geo.rotateX(-Math.PI / 2);
  const pos = geo.attributes.position;
  for (let i = 0; i < pos.count; i++) { const x = pos.getX(i), z = pos.getZ(i); pos.setY(i, heightAt(x, z, T) + (R() - .5) * .25 * (Math.hypot(x, z) > 12 ? 1 : 0)); }
  const flat = geo.toNonIndexed(), fp = flat.attributes.position, cols = [];
  for (let f = 0; f < fp.count / 3; f++) {
    const y = (fp.getY(f * 3) + fp.getY(f * 3 + 1) + fp.getY(f * 3 + 2)) / 3;
    const hx = Math.hypot(fp.getX(f * 3), fp.getZ(f * 3));
    let c = y < .35 ? P.sand : y > 5.5 ? P.rock : P.grass[Math.floor(R() * P.grass.length)];
    if (hx < 12 && y >= .35) c = P.grass[(f >> 1) % 2];
    const cc = new THREE.Color(c);
    for (let k = 0; k < 3; k++) cols.push(cc.r, cc.g, cc.b);
  }
  flat.setAttribute("color", new THREE.Float32BufferAttribute(cols, 3)); flat.computeVertexNormals();
  SCENE.add(new THREE.Mesh(flat, new THREE.MeshLambertMaterial({ vertexColors: true, flatShading: true })));
  /* water */
  const wg = new THREE.PlaneGeometry(260, 260, 34, 34); wg.rotateX(-Math.PI / 2);
  WATER = new THREE.Mesh(wg, new THREE.MeshLambertMaterial({ color: P.water, flatShading: true, transparent: true, opacity: .92 }));
  WATER.userData.base = Float32Array.from(wg.attributes.position.array);
  WATER.position.y = .05; SCENE.add(WATER);
  /* scatter trees, rocks, flowers away from the stage */
  for (let i = 0; i < 140; i++) {
    const a = R() * Math.PI * 2, d = 12 + Math.pow(R(), 1.6) * 28, x = Math.cos(a) * d, z = Math.sin(a) * d, y = heightAt(x, z, T);
    if (y < .5 || y > 6.5) continue;
    if (z > 8 && Math.abs(x) < 9) continue;  /* keep the view in front of the stage open */
    const kind = R(), o = kind < .45 ? MODELS.pine() : kind < .75 ? MODELS.tree() : kind < .9 ? MODELS.rock(i) : MODELS.flower();  /* flowers stay tiny: big ones look like the story's subject */
    o.position.set(x, y - .1, z); o.rotation.y = R() * 6.28; o.scale.setScalar((.7 + R() * .8) * (kind < .9 ? 1 : .3));
    SCENE.add(o);
  }
  /* distant mountains */
  for (let i = 0; i < 16; i++) {
    const a = -Math.PI * .95 + i / 15 * Math.PI * .9, d = 75 + R() * 20, h = 14 + R() * 18;
    const m = mesh(new THREE.ConeGeometry(h * .7, h, 5 + Math.floor(R() * 3)), mix(P.rock, P.fog, .45), { p: [Math.cos(a) * d, h / 2 - 2, Math.sin(a) * d], r: [0, R() * 6, 0] });
    SCENE.add(m);
    if (P !== LP_PALETTES.desert) SCENE.add(mesh(new THREE.ConeGeometry(h * .7 * .32, h * .32, m.geometry.parameters.radialSegments), "#ffffff", { p: [m.position.x, h - 2 - h * .16, m.position.z], r: [0, m.rotation.y, 0] }));
  }
  /* clouds */
  CLOUDS = [];
  for (let i = 0; i < 9; i++) { const c = MODELS.cloud(); c.position.set((R() - .5) * 90, 16 + R() * 10, -20 - R() * 50); c.scale.setScalar(1.8 + R() * 2.2); c.userData.v = .3 + R() * .6; c.userData.x0 = c.position.x; SCENE.add(c); CLOUDS.push(c); }
  if (P.stars) {
    const sg = new THREE.BufferGeometry(), sp = [];
    for (let i = 0; i < 500; i++) { const a = R() * Math.PI * 2, e = .15 + R() * 1.2, d = 150; sp.push(Math.cos(a) * Math.cos(e) * d, Math.sin(e) * d, Math.sin(a) * Math.cos(e) * d); }
    sg.setAttribute("position", new THREE.Float32BufferAttribute(sp, 3));
    STARS = new THREE.Points(sg, new THREE.PointsMaterial({ color: 0xffffff, size: 1.3, fog: false })); SCENE.add(STARS);
  }
  CHAR = makeCharacter(); CHAR.visible = false; SCENE.add(CHAR);
  T.R = R; return T;
}

/* ------------------------------------------------------------------ per-scene layout */
let TERR = null;
function buildScene(sc, i) {
  const g = new THREE.Group(), slots = [];
  const add = (name, x, z, s = 1, ped = true, room = 3.1) => {
    const holder = new THREE.Group(); holder.position.set(x, STAGE_Y, z);
    if (ped) holder.add(pedestal());
    holder.add(shadowBlob(ped ? 1.8 : 1.3));
    const p = makeProp(name, i * 10 + slots.length); p.position.y = ped ? .62 : 0; 
    /* wide or tall models (an airport, a pillar) shrink to fit the stage and stay below the headline */
    const bb = new THREE.Box3().setFromObject(p), wide = bb.max.x - bb.min.x, tall = bb.max.y - p.position.y;
    p.scale.setScalar(Math.min(1, room / Math.max(.1, wide * Math.max(1, s)), 3.4 / Math.max(.1, tall * Math.max(1, s))));
    holder.scale.setScalar(s); holder.add(p);
    holder.userData.prop = p; g.add(holder); slots.push(holder);
    return holder;
  };
  const items = sc.items || [];
  if (sc.act && ["title", "focus", "outro"].includes(sc.type)) { g.visible = false; SCENE.add(g); return { g, slots, play: buildPlay(sc, i, g) }; }
  if (sc.type === "list") items.slice(0, 4).forEach((it, j, a) => add(it.prop || sc.prop, (j - (a.length - 1) / 2) * 2.45, -Math.abs(j - (a.length - 1) / 2) * 1.2, .62));
  else if (sc.type === "compare") { const two = items.length >= 2 ? items : [{ prop: sc.prop }, { prop: "question" }]; add(two[0].prop || sc.prop, -2.15, 0, .64); add(two[1].prop || "question", 2.15, 0, .64); }
  else if (sc.type === "journey") {
    const n = Math.max(2, Math.min(4, items.length));
    for (let j = 0; j < n; j++) { const u = j / (n - 1); add((items[j] || {}).prop || sc.prop, (j % 2 ? 2.4 : -2.4), lerp(5, -7, u), .62, false); }
  }
  else if (sc.type === "stat") add(sc.prop, 0, 0, .9);
  else add(sc.prop, 0, 0, sc.type === "outro" ? 1 : 1.25, true, sc.type === "title" ? 2.6 : 3.1);  /* the title shares the stage with the character */
  g.visible = false; SCENE.add(g);
  return { g, slots };
}

/* the props of a scene that acts something out: one holder for each copy the action needs, turning around its middle */
const ON_STAND = ["float", "grow", "shrink", "beat", "spin", "swing", "shake", "vanish", "burst", "multiply", "become", "orbit"];
function buildPlay(sc, i, g) {
  const n = { burst: 9, multiply: 8 }[sc.act] || 1, U = MV.DUO[sc.act] ? 2.4 : n > 1 ? 2.7 : 3, stand = ON_STAND.includes(sc.act);
  const make = name => {
    const p = makeProp(name, i * 10 + 1), bb = new THREE.Box3().setFromObject(p), sz = bb.getSize(V(0, 0, 0)), k = U / Math.max(sz.x, sz.y, .1), mid = bb.getCenter(V(0, 0, 0));
    const inner = new THREE.Group(); p.position.sub(V(mid.x, bb.min.y + U / 2 / k, 0)); inner.add(p); inner.scale.setScalar(k);
    const holder = new THREE.Group(); holder.add(inner); holder.userData.prop = p; g.add(holder); return holder;
  };
  if (stand) { const p = pedestal(); p.position.y = STAGE_Y; g.add(p); }
  const sh = shadowBlob(1.5); sh.position.y = STAGE_Y + (stand ? .68 : .03); g.add(sh);
  return { U, y: STAGE_Y + (stand ? .66 : 0) + U / 2, main: Array.from({ length: n }, () => make(sc.prop)), other: sc.with ? [make(sc.with)] : [], shadow: sh };
}
function posePlay(L, sc, lt, dur, t) {
  const p = L.play, { a, fx } = MV.act(sc, lt, dur, t), m = sc.flip ? -1 : 1, left = [[...p.main], [...p.other]], turn = sc.act === "spin" || sc.act === "become";
  p.main.concat(p.other).forEach(h => h.visible = false);
  a.forEach((q, n) => {
    const h = (left[q.p] || []).shift(); if (!h) return;
    const s = Math.max(.001, q.s * (q.o < 1 ? .1 + .9 * q.o : 1));
    h.visible = s > .01; h.position.set(m * q.x * p.U, p.y - q.y * p.U, sc.act === "orbit" && q.p ? Math.sin(t * 1.9) * p.U * .7 : n * .04);
    h.rotation.set(0, turn ? Math.acos(clamp(q.sx, -1, 1)) : Math.sin(t * .7) * .25, -m * q.r); h.scale.set(s * (turn ? 1 : q.sx), s * q.sy, s);
    animProp(h.userData.prop, t);
  });
  const f = a[a.length - 1]; p.shadow.position.x = f ? m * f.x * p.U : 0; p.shadow.visible = !!f && f.y < .9; if (f) p.shadow.scale.setScalar(Math.max(.05, f.s * clamp(1 + f.y * .5, .2, 1)));
  return { fx: fx.map(e => ({ ...e, x: e.x * m, d: e.d && e.d * m })), U: p.U, y: p.y };
}
/* camera for a scene at local time lt: {pos, look} */
/* the planned camera: cuts, frames and moves around the stage */
function cameraFor(sc, k, lt, j) {
  const cam = baseCamera(sc, k, lt, j); if (!sc.shots) return aim(cam);
  const l0 = lt - (sc._pre || 0), dur = sc.end - sc.start, free = !!SCN[S.scenes.indexOf(sc)]?.play;
  if (["solo", "turns", "follow"].includes(sc.view) && j.slots.length > 1) {
    const f = MV.follow(sc, l0, dur, j.slots.map(h => [h.position.x, h.position.z]), sc.type === "journey" ? 1.7 : 1.75, cam.look.x, cam.look.z);
    cam.look.x += f.x; cam.look.z += f.y; cam.look.y += (f.z - 1) * .35; cam.dist /= f.z; cam.el -= (f.z - 1) * .08; cam.az += Math.sin(lt * .6 + 1) * .2 * (f.z - 1) + (j.active % 2 ? -1 : 1) * .3 * (f.z - 1); cam.near = f.z;
    return aim(cam);
  }
  const m = MV.cam(sc, l0, dur, free), q = m.shot || { side: 1, frame: "wide" };
  if (free) {
    if (S.scenes.indexOf(sc) > 0 || sc.type !== "title") { cam.az = 0; cam.el = .15; cam.dist = MV.DUO[sc.act] || ["fly", "burst", "multiply", "run"].includes(sc.act) ? 13.2 : 12; }
    const who = sc.type !== "focus" || !!sc.feel;  /* room for the little person */
    if (who) cam.dist = Math.max(cam.dist, 14.5);
    cam.look.set(sc.type === "outro" ? -.95 : who ? (sc.flip ? -1 : 1) * .85 : 0, STAGE_Y + 1.25, 0);
    cam.az += q.side * ({ wide: .15, mid: .4, close: .3, tilt: .65, low: .45, high: .2 }[q.frame] || 0); cam.el += { low: -.13, high: .32, tilt: .06, close: .02 }[q.frame] || 0;
    cam.look.x += m.x / 260; cam.look.y -= m.y / 420; cam.az += m.x / 700;
    cam.roll = m.r * (q.frame === "tilt" ? .8 : 1);
  } else cam.look.x += m.x / 200;
  cam.dist /= Math.pow(m.z, free ? 1.2 : 1); cam.el = Math.max(.03, cam.el);
  return aim(cam);
}
function aim({ az, el, dist, look, roll = 0, near = 1 }) { return { pos: V(look.x + Math.sin(az) * Math.cos(el) * dist, look.y + Math.sin(el) * dist, look.z + Math.cos(az) * Math.cos(el) * dist), look, roll, near }; }
function baseCamera(sc, k, lt, j) {
  const cam = sc.camera || "";
  let az = .15, el = .16, dist = 12, look = V(0, STAGE_Y + 1.5, 0);
  switch (sc.type) {
    case "title": el = lerp(.42, .15, ease(k * 1.5)); dist = lerp(19, 11, ease(k * 1.3)); az = lerp(-.35, .15, k); break;
    case "focus": az = lerp(-.55, .55, k); el = .14; dist = 10; look.y += .2; break;
    case "list": {
      const sl = j.slots, idx = j.active, n = sl.length;
      const tx = idx < 0 ? 0 : lerp(0, sl[idx].position.x, .3);
      look = V(tx, STAGE_Y + 1, -.5); el = .17; dist = 8 + n * 2.8; az = lerp(-.06, .06, k); break;
    }
    case "compare": el = .15; dist = lerp(15.5, 14.5, ease(k)); az = lerp(-.08, .08, k); look.y -= .2; break;
    case "stat": el = .1; dist = lerp(12, 10.5, ease(k)); az = lerp(.35, -.2, k); look = V(0, STAGE_Y + 2.2, 0); break;
    case "journey": { const p = j.walker; look = V(p.x * .15, STAGE_Y + .8, p.z * .35 - .8); el = .4; dist = 17; az = lerp(-.12, .12, k); break; }
    case "outro": el = lerp(.15, .38, ease(k)); dist = lerp(11, 20, ease(k)); az = lerp(.1, .6, k); break;
  }
  if (sc.shots) return { az, el, dist, look };  /* "camera" is already part of the plan */
  if (cam === "orbit") az += lerp(-.35, .35, k);
  else if (cam === "pan") look.x += lerp(-1.5, 1.5, k);
  else if (cam === "rise") el += lerp(-.1, .2, k);
  else if (cam === "dolly") dist *= lerp(1.15, .9, ease(k));
  return { az, el, dist, look };
}

/* what a scene's props do at lt -> extra info for the camera */
function poseScene(i, lt, t) {
  const sc = S.scenes[i], L = SCN[i], dur = sc.end - sc.start, info = { slots: L.slots, active: -1, walker: V(0, 0, 0) };
  const times = sc._times || [];
  if (L.play) info.play = posePlay(L, sc, lt, dur, t);
  L.slots.forEach((h, j) => {
    let at = 0;
    if (["list", "compare", "journey"].includes(sc.type)) at = times[j] ?? j * .8;
    const k = outBack((lt - at) / .6), vis = sc.type === "journey" ? 1 : clamp(k, 0, 1.2);
    h.userData.prop.scale.setScalar((h.userData.base ??= h.userData.prop.scale.x) * Math.max(.001, sc.type === "journey" ? clamp(outBack((lt - at) / .6), .35, 1.2) : vis));
    h.visible = sc.type === "journey" || k > 0 || lt < 0;
    if (lt >= at) info.active = j;
    animProp(h.userData.prop, t + j);
  });
  if (sc.type === "journey") {
    const n = L.slots.length, a = Math.max(0, info.active), t0 = times[a] ?? 0, t1 = times[a + 1] ?? (t0 + 1);
    const u = a >= n - 1 ? 1 : clamp((lt - t0) / Math.max(.4, t1 - t0 - .1));
    const p0 = L.slots[a].position, p1 = L.slots[Math.min(n - 1, a + 1)].position, wp = p0.clone().lerp(p1, ease(u)).add(V(.9, 0, 1));
    info.walker = wp;
    CHAR.visible = true; CHAR.position.copy(wp); CHAR.position.y = STAGE_Y;
    const dir = p1.clone().sub(p0); CHAR.rotation.y = Math.atan2(dir.x, dir.z);
    animCharacter(CHAR, t, u > 0 && u < 1);
  } else if (sc.type === "title" || sc.type === "outro") {
    CHAR.visible = true;
    if (sc.type === "outro") { CHAR.position.set(-2.9, STAGE_Y, .6); CHAR.rotation.y = .6; } else { CHAR.position.set(2.2, STAGE_Y, .9); CHAR.rotation.y = -.5; } animCharacter(CHAR, t, false, true);
  } else CHAR.visible = false;
  if (L.play && (sc.type === "title" || sc.feel) && sc.type !== "outro") {  /* the little person watches, then reacts */
    const m = sc.flip ? -1 : 1, r = reaction(sc, lt), wk = walksIn(sc) ? clamp(lt / .8) : 1;
    CHAR.visible = true; CHAR.position.set(m * lerp(6, 2.45, wk), STAGE_Y, 1); CHAR.rotation.set(0, wk < 1 ? -m * 1.5 : -m * .55, 0);
    animCharacter(CHAR, t, wk < 1); feelCharacter(CHAR, wk < 1 ? "" : r.pose, r.age, t);
  } else feelCharacter(CHAR, "", 0, t);
  /* after a camera glide the character pops in (it could stand right in front of the moving camera) */
  const pop = i === 0 || !ownChange(i) ? 1 : outBack((lt - .55) / .4);
  CHAR.scale.setScalar(Math.max(.001, pop)); if (pop <= 0) CHAR.visible = false;
  return info;
}
function feelCharacter(c, pose, age, t) {
  const { A1, A2 } = c.userData.limbs, head = [c.children[1], c.children[2]], q = Math.sin(t * 45) * .05;
  A1.rotation.z = 0; head.forEach(h => { h.rotation.x = 0; h.position.z = h === c.children[2] ? -.02 : 0; }); c.rotation.z = 0;
  if (pose === "cheer") { A1.rotation.z = -2.6 + Math.sin(t * 9) * .2; A2.rotation.z = 2.6 - Math.sin(t * 9) * .2; c.position.y = STAGE_Y + Math.abs(Math.sin(t * 6.5)) * .55; }
  else if (pose === "surprised") { A1.rotation.z = -1.5; A2.rotation.z = 1.5; c.position.y = STAGE_Y + Math.max(0, Math.sin(clamp(age / .35) * Math.PI)) * .5; }
  else if (pose === "scared") { A1.rotation.z = -2.7 + q; A2.rotation.z = 2.7 + q; c.rotation.z = q * .7; }
  else if (pose === "sad") head.forEach(h => { h.rotation.x = .5; h.position.z += .14; });
  else if (pose === "angry") { A1.rotation.z = -.6; A2.rotation.z = .6; c.position.y = STAGE_Y + Math.abs(Math.sin(t * 9)) * .12; }
  else if (pose === "point") A1.rotation.z = -1.6 + Math.sin(t * 3) * .05;
  else if (pose === "shrug") { A1.rotation.z = -.9; A2.rotation.z = .9; }
}
function animProp(p, t) {
  p.traverse(o => {
    if (o.userData.flicker) o.scale.set(1, 1 + Math.sin(t * 13 * o.userData.flicker) * .08, 1);
  });
  if (p.userData.hover) p.position.y = (p.userData.y0 ??= p.position.y) + Math.sin(t * 2.2) * .15;
  if (p.userData.wings) p.userData.wings.forEach((w, i) => w.rotation.x = (i ? .4 : -.4) + Math.sin(t * 40) * .35);
  if (p.userData.spin) p.userData.spin.rotation.y = t * 1.3;
  if (p.userData.token) { p.userData.token.rotation.y = Math.sin(t * 1.2) * .35; p.userData.token.position.y = 1.7 + Math.sin(t * 1.8) * .08; }
}

/* ------------------------------------------------------------------ 2D overlay */
function project(v) { const p = v.clone().project(CAM); return [(p.x + 1) / 2 * W, (1 - p.y) / 2 * H]; }
function topShade(x) {
  const g = x.createLinearGradient(0, 0, 0, 760); g.addColorStop(0, "rgba(10,20,40,.45)"); g.addColorStop(1, "rgba(10,20,40,0)");
  x.fillStyle = g; x.fillRect(0, 0, W, 760);
  const b = x.createLinearGradient(0, 1150, 0, H); b.addColorStop(0, "rgba(10,15,30,0)"); b.addColorStop(1, "rgba(10,15,30,.5)");
  x.fillStyle = b; x.fillRect(0, 1150, W, H - 1150);
}
function headline(x, sc, lt) {
  if (!sc.caption) return;
  const lay = layoutWords(x, sc.caption, 940, 3, 104, 62, HEAD, "900"), n = lay.lines.length, lh = lay.px * 1.1, top = 330 - (n - 1) * lh / 2;
  setFont(x, lay.px, HEAD, "900"); x.textBaseline = "middle"; x.textAlign = "left";
  lay.lines.forEach((ln, li) => {
    const k = outBack((lt - li * .08) / .5);
    if (k <= 0) return;
    let px = W / 2 - lay.lw[li] / 2; const py = top + li * lh;
    x.save(); x.globalAlpha *= clamp(k); x.translate(W / 2, py); x.scale(lerp(.85, 1, k), lerp(.85, 1, k)); x.translate(-W / 2, -py);
    ln.forEach(o => {
      x.shadowColor = "rgba(0,0,0,.45)"; x.shadowBlur = 24; x.shadowOffsetY = 6;
      x.lineJoin = "round"; x.strokeStyle = "rgba(20,24,40,.55)"; x.lineWidth = 10; x.strokeText(o.w, px, py); x.shadowColor = "transparent";
      x.fillStyle = o.em ? P.accent : "#ffffff"; x.fillText(o.w, px, py); px += o.ww + lay.sp;
    });
    x.restore();
  });
}
const CAP = { family: HEAD, weight: "900", px: 80, minPx: 54, maxW: 920, fill: "#ffffff", active: "#ffd84a", stroke: "#141826", strokeW: 16, upper: true, activeScale: 1.1, futureAlpha: .55, shadow: "rgba(0,0,0,.4)", shadowBlur: 14, shadowY: 5 };
function label(x, text, cx, cy, px, k, color = "#1d2333", bg = "rgba(255,255,255,.92)", num = null) {
  if (k <= 0 || !text) return;
  const fit = fitText(x, text, 440, 2, px, 30, BODY, "bold"); setFont(x, fit.px, BODY, "bold");
  const w = Math.max(...fit.lines.map(l => x.measureText(l).width)) + 56 + (num ? fit.px * 1.3 : 0), h = fit.lines.length * fit.px * 1.15 + 34;
  x.save(); x.globalAlpha *= clamp(k); x.translate(cx, cy); x.scale(lerp(.6, 1, outBack(k)), lerp(.6, 1, outBack(k)));
  x.shadowColor = "rgba(0,0,0,.3)"; x.shadowBlur = 20; x.shadowOffsetY = 8; x.fillStyle = bg; x.beginPath(); x.roundRect(-w / 2, -h / 2, w, h, 26); x.fill(); x.shadowColor = "transparent";
  let tx = -w / 2 + 28;
  if (num) { x.fillStyle = P.accent; x.beginPath(); x.arc(tx + fit.px * .5, 0, fit.px * .62, 0, Math.PI * 2); x.fill(); setFont(x, fit.px * .8, HEAD, "900"); x.fillStyle = "#1d2333"; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText(num, tx + fit.px * .5, 2); tx += fit.px * 1.3; setFont(x, fit.px, BODY, "bold"); }
  x.fillStyle = color; x.textAlign = "left"; x.textBaseline = "middle";
  fit.lines.forEach((l, li) => x.fillText(l, tx, (li - (fit.lines.length - 1) / 2) * fit.px * 1.15));
  x.restore();
}
function overlay(x, sc, lt, dur, t, info) {
  const items = sc.items || [], times = sc._times || [];
  if (info.play) {
    const o = V(0, info.play.y, 0), [ox, oy] = project(o), U = Math.abs(project(V(0, info.play.y + info.play.U, 0))[1] - oy);
    x.save(); x.translate(ox, oy); info.play.fx.forEach(e => MV.effect(x, e, U, "#ffffff", P.accent)); x.restore();
  }
  const alone = (info.near || 1) > 1.08;
  if (sc.type === "list" && info.active >= 0) {
    info.slots.forEach((h, j) => { if (lt < (times[j] ?? 0)) return; const [px0, py0] = project(h.position.clone().add(V(0, 4.3, 0))), px = clamp(px0, 60, W - 60), py = clamp(py0, 600, 1150); x.save(); x.fillStyle = j === info.active ? P.accent : "rgba(255,255,255,.9)"; x.beginPath(); x.arc(px, py, 38, 0, Math.PI * 2); x.fill(); setFont(x, 44, HEAD, "900"); x.fillStyle = "#1d2333"; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText(j + 1, px, py + 2); x.restore(); });
    const j = info.active; label(x, items[j]?.text, W / 2, 1215, 54, (lt - (times[j] ?? 0)) / .35, "#1d2333", "rgba(255,255,255,.94)", String(j + 1));
  }
  if (sc.type === "compare") {
    const two = items.length >= 2 ? items : [{ text: items[0]?.text }, { text: "" }];
    info.slots.forEach((h, j) => { const [px] = project(h.position); if (!alone || j === info.active) label(x, two[j]?.text, alone ? W / 2 : clamp(px, 270, W - 270), 1215, alone ? 58 : 46, (lt - (times[j] ?? j * .8)) / .35); });
    const vk = alone ? 0 : outBack((lt - (times[1] ?? .8)) / .5);
    if (vk > 0) { x.save(); x.translate(W / 2, 860); x.scale(vk, vk); x.fillStyle = P.accent; x.beginPath(); x.arc(0, 0, 68, 0, Math.PI * 2); x.fill(); setFont(x, 60, HEAD, "900"); x.fillStyle = "#1d2333"; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText("VS", 0, 4); x.restore(); }
  }
  if (sc.type === "journey") {
    /* numbers over the steps, and one card for the step being spoken (projected labels overlapped) */
    info.slots.forEach((h, j) => { if (lt < (times[j] ?? 0)) return; const [px0, py0] = project(h.position.clone().add(V(0, 2.4, 0))), px = clamp(px0, 60, W - 60), py = clamp(py0, 600, 1150); const k = outBack((lt - times[j]) / .35); x.save(); x.translate(px, py); x.scale(k, k); x.fillStyle = j === info.active ? P.accent : "rgba(255,255,255,.92)"; x.beginPath(); x.arc(0, 0, 34, 0, Math.PI * 2); x.fill(); setFont(x, 40, HEAD, "900"); x.fillStyle = "#1d2333"; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText(j + 1, 0, 2); x.restore(); });
    const j = info.active; if (j >= 0 && items[j]) label(x, items[j].text, W / 2, 1215, 54, (lt - (times[j] ?? 0)) / .35, "#1d2333", "rgba(255,255,255,.94)", String(j + 1));
  }
  if (sc.type === "stat") {
    const st = sc.stat || {}, v = Number(st.value) || 0, k = statCount(sc, lt, Math.abs(v) < 10 ? 1 : ease((lt - .2) / 1.3)), dec = Math.abs(v) < 10 && v % 1 ? 1 : 0;
    const txt = `${st.prefix || ""}${numText(v * k, dec, v)}${st.suffix || ""}`;
    const fit = fitText(x, txt, 900, 1, 240, 90, HEAD, "900"), pk = statSize(sc, lt, outBack(lt / .5));
    x.save(); x.translate(W / 2, 700); x.scale(pk, pk); setFont(x, fit.px, HEAD, "900"); x.textAlign = "center"; x.textBaseline = "middle";
    x.shadowColor = "rgba(0,0,0,.4)"; x.shadowBlur = 30; x.shadowOffsetY = 10; x.lineJoin = "round"; x.strokeStyle = "#141826"; x.lineWidth = 18; x.strokeText(txt, 0, 0); x.shadowColor = "transparent";
    x.fillStyle = P.accent; x.fillText(txt, 0, 0); x.restore();
    if (st.label) label(x, st.label, W / 2, 1215, 50, (lt - .8) / .4);
  }
  if (sc.type === "outro") {
    const k = outBack((lt - .5) / .6);
    if (k > 0) {
      const pulse = 1 + .04 * Math.sin(t * 6), labelT = (sc.cta || "FOLLOW FOR MORE").toUpperCase(), fit = fitText(x, labelT, 640, 1, 64, 40, HEAD, "900");
      x.save(); x.translate(W / 2, 1215); x.scale(k * pulse, k * pulse); setFont(x, fit.px, HEAD, "900"); const tw = x.measureText(labelT).width + 110;
      x.shadowColor = "rgba(0,0,0,.35)"; x.shadowBlur = 24; x.shadowOffsetY = 8; x.fillStyle = "#ff4a3d"; x.beginPath(); x.roundRect(-tw / 2, -62, tw, 124, 62); x.fill(); x.shadowColor = "transparent";
      x.fillStyle = "#fff"; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText(labelT, 0, 4); x.restore();
    }
  }
}

/* ------------------------------------------------------------------ frame */
function camState(i, t) {
  const sc = S.scenes[i], lt = t - sc.start + (i === 0 ? HOOK_PREROLL : 0), dur = sc.end - sc.start;
  SCN.forEach((L, k) => L.g.visible = k === i);
  const info = poseScene(i, lt, t);
  const cam = cameraFor(sc, clamp(lt / dur), lt, info); info.near = cam.near;
  return { ...cam, info, lt };
}
setupKit({
  accent: () => P.accent,
  load(spec) {
    P = LP_PALETTES[spec.palette] || LP_PALETTES.meadow;
    GL = document.getElementById("gl");
    R3 = new THREE.WebGLRenderer({ canvas: GL, antialias: true, preserveDrawingBuffer: true, powerPreference: "high-performance" });
    R3.setPixelRatio(1); R3.setSize(W * (spec.gl_scale || 1), H * (spec.gl_scale || 1), false);
    R3.outputColorSpace = THREE.SRGBColorSpace;
    CAM = new THREE.PerspectiveCamera(46, W / H, .1, 400);
    TERR = buildWorld(hash(spec.title || "lowpoly"));
    SCN = spec.scenes.map((sc, i) => buildScene(sc, i));
  },
  draw(x, t) {
    const { i, sc, lt } = sceneAt(t), dur = sc.end - sc.start;
    let st = camState(i, t);
    const blend = .55;
    if (i > 0 && lt < blend && ownChange(i)) {
      /* glide from where the last scene's camera ended */
      const prev = S.scenes[i - 1], pt = prev.end - .001, k = ease(lt / blend);
      const ps = cameraFor(prev, 1, pt - prev.start, poseScene(i - 1, pt - prev.start, pt));
      st = camState(i, t);
      st.pos = ps.pos.clone().lerp(st.pos, k); st.look = ps.look.clone().lerp(st.look, k);
    }
    CAM.position.copy(st.pos); CAM.lookAt(st.look); if (st.roll) CAM.rotateZ(st.roll);
    CAM.updateMatrixWorld();
    /* water + clouds move */
    const wp = WATER.geometry.attributes.position, b = WATER.userData.base;
    for (let k = 0; k < wp.count; k++) wp.setY(k, Math.sin(b[k * 3] * .25 + t * 1.2) * .18 + Math.cos(b[k * 3 + 2] * .3 + t * .9) * .15);
    wp.needsUpdate = true; WATER.geometry.computeVertexNormals();
    CLOUDS.forEach(c => c.position.x = c.userData.x0 + t * c.userData.v);
    R3.render(SCENE, CAM);
    x.drawImage(GL, 0, 0, W, H);
    topShade(x);
    const io = inOut(t - sc.start, dur, .4, .3);
    x.save(); x.globalAlpha = io.o; overlay(x, sc, st.lt, dur, t, st.info); headline(x, sc, st.lt); x.restore();
    if (S.lang && S.lang !== "en") CAP.upper = false;
    drawCaption(x, captionAt(sc, t - sc.start), W / 2, 1420, CAP);
  },
});
