/* Toon Story kit, part 4: places. The stage is around x 0, z 0..1; the camera looks from +z. Nothing tall stands between them.
   PLACES: outdoors. ROOMS: three walls, a floor and a ceiling, open toward the camera. TIMES: sky and light. */
"use strict";
const TIMES = {
  night: { sky: ["#0a1230", "#1c3160", "#3e5f8c", "#5b7c9c"], cloud: ["#6d8fbd", "#48689a"], moon: 1, stars: 1, fog: ["#2b4568", .052], hemi: ["#8fb2ea", "#2c2a30", 1.25], back: ["#9cc0ff", 1.1], fill: ["#7f9ad6", .95], hill: "#1c3152", mist: "#9db9dc", key: ["#a9c4ff", 8], lamps: 1 },
  storm: { sky: ["#0c1019", "#1b2331", "#303b49", "#46525e"], cloud: ["#3f4a5a", "#262e3b"], fog: ["#2b3846", .06], hemi: ["#a4bad6", "#32323c", 1.6], back: ["#9db4d6", .9], fill: ["#8aa0c4", 1.1], hill: "#1a222e", mist: "#8595a8", key: ["#b9c9e6", 14], lamps: 1 },
  dusk: { sky: ["#2a2358", "#7d3f66", "#df7a4c", "#f6bb6c"], cloud: ["#f0a070", "#a8557a"], stars: .4, sun: "#ffd9a0", fog: ["#8f5a62", .036], hemi: ["#f4cfc8", "#5a4450", 1.35], back: ["#ffb272", 1.7], fill: ["#d8b4c4", .9], hill: "#4d3358", mist: "#e8a890", key: ["#ffc08a", 16], lamps: 1 },
  dawn: { sky: ["#40568c", "#8c93bd", "#efb99c", "#fbe2bb"], cloud: ["#f7d6c4", "#c49bb0"], sun: "#fff1c8", fog: ["#b9a8b6", .04], hemi: ["#ffe2d2", "#56483e", 1.5], back: ["#ffd6a0", 1.5], fill: ["#b8b4d8", .9], hill: "#66688e", mist: "#f2dcd6", key: ["#ffe0b0", 18] },
  day: { sky: ["#3c84cf", "#79b4e6", "#bfe0f2", "#e8f4f2"], cloud: ["#ffffff", "#cfe2ee"], fog: ["#b8d8ea", .02], hemi: ["#e2f1ff", "#74805a", 1.75], back: ["#fff0cc", 1.1], fill: ["#dfe9ff", .7], hill: "#6f9aa8", mist: "#ffffff", key: ["#fff1cf", 34] },
};
function skyPic(T, plain) {
  return tex(cv(576, 1024, (g, w, h) => {
    const a = g.createLinearGradient(0, 0, 0, h * .78); T.sky.forEach((c, i) => a.addColorStop([0, .45, .78, 1][i], c)); g.fillStyle = a; g.fillRect(0, 0, w, h); if (T.stars) for (let i = 0; i < 130; i++) { g.fillStyle = `rgba(230,240,255,${rr(.2, .9) * T.stars})`; g.beginPath(); g.arc(R() * w, R() * h * .42, rr(.4, 1.2), 0, 7); g.fill(); }
    const x = 390, y = T.moon ? 300 : 470; if (T.moon || T.sun) { const c = T.moon ? "#dcebff" : T.sun, m = g.createRadialGradient(x, y, 10, x, y, 190); m.addColorStop(0, rgba(c, .75)); m.addColorStop(.25, rgba(c, .25)); m.addColorStop(1, rgba(c, 0)); g.fillStyle = m; g.fillRect(0, 0, w, h); g.fillStyle = T.moon ? "#f4f1dc" : T.sun; g.beginPath(); g.arc(x, y, T.moon ? 30 : 36, 0, 7); g.fill(); if (T.moon) { g.fillStyle = "rgba(190,195,190,.5)"; [[-8, -8, 6], [10, 7, 8], [5, -14, 3], [-11, 11, 4]].forEach(q => { g.beginPath(); g.arc(x + q[0], y + q[1], q[2], 0, 7); g.fill(); }); } }
    if (plain) return; const cloud = (x, y, s, c) => { g.fillStyle = c; [[0, 0, 34], [31, -12, 29], [-34, 5, 26], [62, 5, 25], [-60, 10, 16], [88, 11, 15]].forEach(q => { g.beginPath(); g.arc(x + q[0] * s, y + q[1] * s, q[2] * s, 0, 7); g.fill(); }); }; for (const [x, y, s] of [[130, 480, 1.1], [470, 540, 1.2], [300, 395, .7]]) { cloud(x, y, s, T.cloud[0]); cloud(x + 3, y + 9 * s, s * .96, T.cloud[1]); }
  }));
}

/* a place: ground (PAINT), path (PAINT or none), plants [name, how many, size], marks: [thing, x, z, turn, extra], water: from that z backwards, lamp: [x, z] of the street lamp */
const PLACES = {
  road: { ground: "grass", path: "earth", big: [["banyan", -2.5, -2.4, 1]], trees: "palm", lamp: [.95, -.75], marks: [["house", 4.9, -8.6, -.45]], fence: 0 },
  forest: { ground: "grass", path: "earth", trees: "tree", dense: 1, dark: 1 },
  village: { ground: "grass", path: "earth", trees: "palm", lamp: [1.5, -1.6], marks: [["house", -3.1, -4.2, .42], ["house", 3.5, -5.6, -.4, { color: "teal" }], ["hut", -1.6, -10, .2], ["well", 2.2, -2.2, 0]] },
  field: { ground: "paddy", path: "earth", trees: "palm", far: 1, marks: [["scarecrow", -1.9, -3.2, .2], ["hut", 3.6, -10, -.3]] },
  river: { ground: "grass", trees: "palm", water: -1.7, marks: [["boat", 1.2, -3.4, .3]] },
  beach: { ground: "sand", water: -3.2, trees: "palm", side: 1, marks: [["boat", -1.9, -2.2, .5]] },
  graveyard: { ground: "grass", path: "earth", trees: "bare", dark: 1, marks: [["grave", -1.5, -1.6, .15], ["grave", 1.7, -2.3, -.12], ["grave", -2.4, -4.2, .1], ["grave", .5, -4.6, 0], ["grave", 2.7, -5.2, -.2], ["gate", .3, -8.5, 0]] },
  temple: { ground: "grass", path: "stone", trees: "palm", big: [["banyan", 3.4, -4, .8]], marks: [["temple", -.6, -5.4, .06], ["oillamp", .9, -2.4, 0, { size: "big" }], ["oillamp", -1.9, -2.4, 0, { size: "big" }]] },
  town: { ground: "tar", path: "tar", line: 1, trees: "", lamp: [1.35, -1.3], marks: [["shop", -2.3, -3, .3], ["shop", 2.7, -4.4, -.35, { label: "സ്റ്റോർ", color: "#8a5a6a" }], ["mansion", -.4, -10, 0]], hills: 0 },
  highway: { ground: "grass", path: "tar", line: 1, trees: "tree", dense: 1, marks: [["milestone", -1.05, -.7, .15]] },
  busstop: { ground: "grass", path: "tar", line: 1, trees: "tree", dense: 1, lamp: [-.2, -2.6], marks: [["shelter", -1.6, -1.9, .22], ["milestone", 1.9, -1.9, -.2]] },
  station: { ground: "stone", trees: "palm", far: 1, rails: 1, lamp: [1.4, -1.5], marks: [["bench", -1.2, -1.1, .12], ["sign", 1.8, -1.9, -.1, { label: "സ്റ്റേഷൻ", color: "#d9a92f", size: "big" }]] },
  school: { ground: "sand", trees: "tree", far: 1, marks: [["mansion", 0, -6.5, 0], ["bell", -1.9, -2.3, .2]] },
  mansion: { ground: "grass", path: "stone", trees: "bare", dark: 1, marks: [["mansion", .1, -6.2, 0], ["gate", .3, -2.2, 0]] },
  bridge: { ground: "", water: 0, planks: 1, trees: "tree", far: 1 },
  hill: { ground: "grass", trees: "tree", far: 1, rocks: 1, marks: [["baretree", -1.9, -2, 0]] },
};
/* rooms: wall colours, floor (PAINT), window or not, furniture [thing, x, z, turn, extra]; the lamp hangs from the ceiling */
const ROOMS = {
  home: { wall: ["#b9a37e", "#7a4a3a"], floor: "tiles", window: -1.05, door: 1.1, put: [["cupboard", -1.75, -1.6, .5], ["clock", .12, -1.95, 0]] },
  bedroom: { wall: ["#8a9fae", "#4a5a78"], floor: "wood", window: .95, put: [["bed", -.55, -1.35, 0], ["mirror", 1.75, -1.4, -.5]], pic: -.7 },
  kitchen: { wall: ["#b0956c", "#6b4a34"], floor: "stone", window: 1, put: [["stove", -.9, -1.6, .1], ["shelf", 1.75, -1.7, -.4]] },
  corridor: { wall: ["#7d8576", "#4a4f46"], floor: "wood", deep: 1, door: 0, put: [["clock", 1.45, -3.7, -.75]] },
  shop: { wall: ["#c0a070", "#7a4a2a"], floor: "wood", put: [["shelf", -1, -1.8, 0], ["shelf", .6, -1.8, 0], ["crate", 1.7, -1.3, -.3], ["radio", 1.7, -1.3, -.2, { y: .5 }]] },
  classroom: { wall: ["#a9b29a", "#5c6a55"], floor: "tiles", window: 1.5, board: 1, put: [["table", -1.3, -1.2, .2], ["chair", 1.6, -.9, -.5]] },
  hospital: { wall: ["#b9cfcf", "#6fa0a0"], floor: "white", window: 1.15, put: [["bed", -.4, -1.35, 0, { color: "#8fc0c0" }]], cold: 1 },
  office: { wall: ["#a89a88", "#5c4a3a"], floor: "tiles", window: .9, put: [["table", 0, -1.1, 0], ["shelf", -1.65, -1.7, .4], ["oldphone", .2, -1.05, 0, { y: .66 }]] },
  police: { wall: ["#b5a07a", "#5a3a2a"], floor: "stone", put: [["table", 0, -1.1, 0], ["shelf", 1.6, -1.7, -.3], ["oldphone", -.25, -1.05, 0, { y: .66 }]], bars: -1.1 },
  hut: { wall: ["#94704a", "#5f4329"], floor: "sand", window: .9, put: [["cot", -.8, -1.4, 0], ["crate", 1.6, -1.4, .2]] },
  cellar: { wall: ["#5f5b58", "#3f3c3b"], floor: "stone", dark: 1, put: [["chest", 0, -1.5, 0], ["crate", -1.5, -1.5, .3], ["crate", 1.5, -1.6, -.4]] },
  shrine: { wall: ["#8a6a48", "#5a3a26"], floor: "stone", dark: 1, put: [["statue", 0, -1.6, 0], ["oillamp", -1.1, -1.2, 0], ["oillamp", 1.1, -1.2, 0]] },
  bus: { vehicle: 1, wall: ["#d9c79a", "#4f7f5a"], floor: "wood" },
  train: { vehicle: 1, wall: ["#a8b8b0", "#3f5f7a"], floor: "wood", bunks: 1 },
};
const WEATHERS = { rain: 1, storm: 1, fog: 1, fireflies: 1, leaves: 1, snow: 1 };

/* builds one place -> {g, T, room, keyAt, tick(t), water} */
function makePlace(name, time, own) {
  const Tm = TIMES[time] || TIMES.night, room = ROOMS[name], p = { ...(room || PLACES[name] || PLACES.road), ...own }, g = new T3.Group(), Z = { g, T: Tm, room: !!room, p, name, ticks: [], glass: [] }; seedOf(name + time);
  const put = (n, x, z, turn = 0, e = {}) => { const q = makeThing({ name: n, ...e }); at(q, x, e.y || 0, z, 0, turn, 0); g.add(q); if (q.userData.tick) Z.ticks.push(q.userData.tick); (Z.put ||= []).push([n, q]); seedOf(name + n + x); return q; };
  if (room) { buildRoom(Z, p, put, Tm); return Z; }
  Z.sky = skyPic(Tm); Z.lampAt = p.lamp && Tm.lamps ? V3(p.lamp[0] - .78, 3.45, p.lamp[1] + .39) : null;
  const bend = d => Math.sin(d * .16) * 1.2 * smooth(5, 20, d), onPath = (x, z) => p.path && Math.abs(x - .35 - bend(5 - z)) < (p.path === "tar" ? 1.75 : 1.2) || p.water !== undefined && z < p.water + .15;
  if (p.ground) { const f = mesh(new T3.PlaneGeometry(60, p.water !== undefined ? 14 : 60), surf(p.ground, 22, p.water !== undefined ? 5 : 22), g, 0); at(f, 0, 0, p.water !== undefined ? p.water + 7 : -20, -PI / 2, 0, 0); }
  if (p.path) { const w = p.path === "tar" ? 3.5 : 2.4, q = new T3.PlaneGeometry(w, 36, 10, 60), a = q.attributes.position; for (let i = 0; i < a.count; i++) { const y = a.getY(i) + 18; a.setX(i, a.getX(i) * (1 + (p.path === "tar" ? 0 : .06 * Math.sin(y * 3))) + bend(y - 2)); } at(mesh(q, surf(p.path, w / 2.4, 14), g, 0), .35, .012, -11, -PI / 2, 0, 0); if (p.line) for (let i = 0; i < 11; i++) at(mesh(new T3.PlaneGeometry(.1, 1.1), lam(0xb9b6a8), g, 0), .35 + bend(3 + i * 2.6), .02, 2.4 - i * 2.6, -PI / 2, 0, 0); }
  if (p.water !== undefined) {
    const w = new T3.PlaneGeometry(60, 44, 1, 1), sea = tex(cv(512, 512, c => { c.fillStyle = mix(Tm.sky[2], Tm.moon ? "#0c3040" : "#1c5f78", .62); c.fillRect(0, 0, 512, 512); for (let i = 0; i < 420; i++) { c.strokeStyle = rgba(i % 3 ? Tm.sky[3] : "#ffffff", rr(.08, .32)); c.lineWidth = rr(1, 3); const x = R() * 512, y = R() * 512, l = rr(10, 46); c.beginPath(); c.moveTo(x, y); c.quadraticCurveTo(x + l / 2, y - 5, x + l, y); c.stroke(); } }), [16, 14]); at(mesh(w, lam(0xffffff, { map: sea }), g, 0), 0, p.planks ? -.75 : -.06, p.water - (p.planks ? 16 : 22), -PI / 2, 0, 0); Z.ticks.push(t => { sea.offset.set(t * .006, t * .014 + Math.sin(t * .8) * .004); });
    if (Tm.moon || Tm.sun) { const m = glow(Tm.moon ? "#cfe0ff" : Tm.sun, 1, g, .35); m.scale.set(1.6, 9, 1); m.material.rotation = 0; m.position.set(2.4, -.02, p.water - 12); m.scale.set(2.2, .9, 1); }
    if (!p.planks) { const q = mesh(new T3.PlaneGeometry(60, .5), flat(0xffffff, { transparent: true, opacity: .4 }), g, 0); at(q, 0, .01, p.water, -PI / 2, 0, 0); Z.ticks.push(t => { q.position.z = p.water + .2 * Math.sin(t * .9); q.material.opacity = .3 + .15 * Math.cos(t * .9); }); }
  }
  if (p.planks) { for (let i = 0; i < 46; i++) box(g, 2.6, .08, .5, surf("wood", 1, .3), .2, -.04, 8.5 - i * .55, .01); for (const s of [-1, 1]) { for (let i = 0; i < 12; i++) box(g, .1, 1.05, .1, "#5a3b22", .2 + s * 1.3, .5, 7.9 - i * 2.1, .012); for (const y of [.55, 1]) box(g, .07, .07, 25, "#6b4326", .2 + s * 1.3, y, -4, .01); } }
  if (p.rails) { for (let i = 0; i < 26; i++) box(g, 3 * .5, .08, .22, "#4a3426", -8 + i * .65, .04 - .35, -3.6, .008).rotation.y = PI / 2; for (const z of [-3.2, -4]) box(g, 40, .08, .07, "#8a8f98", 0, -.24, z, .008); box(g, 40, .5, .2, "#8d8780", 0, -.25, -2.55, .014); const pit = mesh(new T3.PlaneGeometry(40, 3), lam(0x3a3230), g, 0); at(pit, 0, .005, -4.05, -PI / 2, 0, 0); }
  (p.big || []).forEach(([n, x, z, s]) => { const q = PLANTS[n](s); at(q, x, 0, z); g.add(q); });
  const spots = p.far ? [[-4.6, -9, 1], [4.4, -8, 1.1], [-3, -13, 1.2], [6, -13, 1.2], [-6.5, -14, 1.3], [2.6, -17, 1.2], [7.6, -18, 1.4]] : p.side ? [[-3.2, -1.4, 1], [3.6, -.6, .95], [-4.8, -1.8, 1.1], [5.2, -1.6, 1.05]] : [[-4.4, -5.6, 1.05], [4, -4.6, 1], [-3.3, -10, 1.2], [5.4, -10.5, 1.25], [-5.6, -14, 1.3], [7.2, -15, 1.35], [3.9, -18, 1.35], [-1.9, -18, 1.3]];
  if (p.dense) spots.push([-2.5, -2, .9], [2.95, -2.2, 1], [-2.9, -4, 1.1], [3.5, -7.2, 1.2], [-3.1, -7.6, 1.15], [-4.4, -3.4, 1.2], [5, -6.4, 1.2], [-2.6, -13, 1.3], [4.4, -13, 1.3], [-4.9, -11, 1.3]);
  const free = (x, z, r = 1.4) => !(p.marks || []).some(m => Math.hypot(m[1] - x, m[2] - z) < r + (THINGS_WIDE.has(m[0]) ? 1.6 : 0)) && !(p.water !== undefined && !p.planks && z < p.water && !p.far); if (p.trees) spots.forEach(([x, z, s]) => { if (!free(x, z)) return; const q = PLANTS[p.trees](s * rr(.9, 1.1)); at(q, x, p.planks ? -.6 : 0, z, 0, R() * 6, 0); g.add(q); if (q.userData.sway) { const k = R() * 6; Z.ticks.push(t => { q.userData.sway.rotation.set(.04 * Math.sin(t * .7 + k), 0, .05 * Math.sin(t * .9 + k)); }); } });
  if (p.ground === "grass" || p.ground === "paddy") { [[-1.75, -.9, .6], [-2.9, .2, .8], [-1.6, -4.6, 1.1], [2.7, -1.5, .95], [2.8, .3, .7], [3.4, -3.4, 1.1], [-2.4, -7, 1.3], [4.2, -7.5, 1.3], [-3.7, -3.5, 1.1], [2.9, -9.8, 1.2], [6, -9.5, 1.5], [-1.9, -11, 1.4], [5.8, -14, 1.8]].forEach(([x, z, s]) => { if (p.ground === "paddy" || onPath(x, z) && Math.abs(x) < 2.4 || !free(x, z, .7)) return; const b = R() < .25 && z < -1.8 ? PLANTS.banana(s * .8) : PLANTS.bush(s); at(b, x, 0, z); g.add(b); }); g.add(grass(p.ground === "paddy" ? 7000 : 4600, -5.5, 6, p.water !== undefined ? p.water : -13, 3.2, onPath, p.ground === "paddy" ? ["#6a9a3c", "#7fb04a", "#557f30"] : GREENS[p.dark ? 0 : 1], p.ground === "paddy" ? .42 : p.water !== undefined ? .15 : .26)); }
  if (p.rocks) for (const [x, z, s] of [[2, -1.8, 1.4], [2.9, -3, 2.1], [-3, -4.5, 1.8], [.6, -7, 2.4]]) { const q = PLANTS.rock(s); at(q, x, 0, z, 0, R() * 6, 0); g.add(q); }
  if (p.hills !== 0) [[-9, -34, 9], [7, -36, 11], [0, -42, 8]].forEach(q => { at(mesh(new T3.ConeGeometry(q[2] * 1.5, q[2] * .95, 18), flat(shade(Tm.hill, q[0] ? 0 : .08), { fog: false }), g, 0), q[0], 0, q[1]); });
  (p.marks || []).forEach(m => put(...m)); if (p.lamp) { const l = put("streetlamp", p.lamp[0], p.lamp[1]); Z.bulb = l.children[0].userData.bulb; if (Tm.lamps) { Z.cone = lampCone(1.75, 3.5); Z.cone.position.copy(Z.lampAt).setY(1.72); g.add(Z.cone); Z.halo = glow(0xffc878, 1.3, g, .85); Z.halo.position.copy(Z.lampAt); } else Z.bulb.material = flat(0xcfc8b4); }
  if (!p.water && time !== "day") { Z.mist = []; for (let i = 0; i < 14; i++) { const m = new T3.Sprite(new T3.SpriteMaterial({ map: BLOB, color: Tm.mist, opacity: p.dark ? .18 : .12, transparent: true, depthWrite: false, fog: false })); m.scale.set(rr(5, 8), rr(1, 1.7), 1); const x = rr(-6, 7); m.position.set(x, rr(.2, .7), rr(-15, -2.8)); g.add(m); Z.ticks.push(t => { m.position.x = x + Math.sin(t * .12 + i) * 1.1; }); } }
  return Z;
}
const THINGS_WIDE = new Set(["house", "hut", "mansion", "shop", "temple", "shelter"]);
const lampCone = (r, h) => new T3.Mesh(new T3.ConeGeometry(r, h, 36, 1, true), new T3.ShaderMaterial({ transparent: true, depthWrite: false, side: T3.DoubleSide, blending: T3.AdditiveBlending, uniforms: { k: { value: 1 } }, vertexShader: "varying float h;varying vec3 n;varying vec3 v;void main(){h=uv.y;n=normalize(normalMatrix*normal);vec4 p=modelViewMatrix*vec4(position,1.);v=normalize(-p.xyz);gl_Position=projectionMatrix*p;}", fragmentShader: "varying float h;varying vec3 n;varying vec3 v;uniform float k;void main(){float e=pow(abs(dot(n,v)),1.6);gl_FragColor=vec4(vec3(1.,.74,.4)*k*.2*e*pow(h,1.3),1.);}" }));
function buildRoom(Z, p, put, Tm) {
  const g = Z.g, back = p.deep ? -5.5 : -2.25, X = p.deep ? 1.75 : 2.3, high = 2.9, D = p.deep ? 11.5 : 8, view = skyPic(Tm, 1), W1 = wallPaint(...p.wall); Z.sky = null; Z.back = back;
  const f = mesh(new T3.PlaneGeometry(X * 2, D), surf(p.floor, X * .8, 3), g, 0); at(f, 0, 0, back + D / 2, -PI / 2, 0, 0); if (p.vehicle) return vehicle(Z, p, put, Tm, view);
  const wall = (w, x, z, ry) => { const m = W1.clone(); m.wrapS = T3.RepeatWrapping; m.repeat.set(w / 2.9, 1); m.needsUpdate = true; return at(mesh(new T3.PlaneGeometry(w, high), lam(0xffffff, { map: m }), g, 0), x, high / 2, z, 0, ry, 0); }; wall(X * 2, 0, back, 0); wall(D, -X, back + D / 2, PI / 2); wall(D, X, back + D / 2, -PI / 2);
  at(mesh(new T3.PlaneGeometry(X * 2, D), lam(new T3.Color(shade(p.wall[0], -.5))), g, 0, false), 0, high, back + D / 2, PI / 2, 0, 0); for (let i = 0; i < 4; i++) box(g, X * 2, .14, .16, "#4a2e1c", 0, high - .07, back + .5 + i * 1.3, .012);
  if (p.window !== undefined) { const w = new T3.Group(); at(w, p.window, 1.5, back + .03); g.add(w); box(w, 1.02, 1.12, .06, "#4a2e1c", 0, 0, 0, .014); view.repeat.set(.7, .4); view.offset.set(.3, .5); const q = at(mesh(new T3.PlaneGeometry(.86, .96), flat(0xffffff, { map: view }), w, 0), 0, 0, .035); Z.glass.push(q); for (const x of [-.2, 0, .2]) box(w, .028, .96, .028, "#3a2418", x, 0, .055, .005); box(w, .86, .035, .03, "#3a2418", 0, 0, .06, .005); }
  if (p.door !== undefined) { const d = put("door", p.door, back + .06); Z.door = d; } if (p.pic !== undefined) { const q = put("photo", p.pic, back + .04, 0, { y: 1.95, size: "big" }); }
  if (p.board) { const b = at(mesh(rbox(1.7, .9, .05, .015), toon(0xffffff, { map: label("അ  ആ  ഇ", 680, 360, "#24473a", "#e9efe4", { frame: "#6b4326", size: .3 }) }), g, .014), -.35, 1.6, back + .04); }
  if (p.bars) for (let i = 0; i < 8; i++) pole(g, .025, 2.4, "#2b2d36", p.bars - .7 + i * .17, back + .35, 0, .008); (p.put || []).forEach(q => put(...q));
  /* the lamp on its wire */
  const L = Z.lampAt = V3(.35, 2.2, -.1); rod(V3(L.x, high, L.z), V3(L.x, L.y + .1, L.z), .008, toon("#22202a"), g, .004); at(mesh(lathe([[.04, .12], [.07, .1], [.22, 0], [.2, -.01]]), toon(p.cold ? "#dfe8e8" : "#2f5b50", { side: T3.DoubleSide }), g, .012), L.x, L.y, L.z); Z.bulb = at(mesh(ball(.06, 14, 10), flat(p.cold ? 0xf2ffff : 0xffe2a0), g, 0, false), L.x, L.y - .02, L.z); Z.halo = glow(p.cold ? 0xdff4ff : 0xffc878, .9, g, .7); Z.halo.position.copy(L).setY(L.y - .04);
}
/* the inside of a bus or a train coach: seats on both sides, windows with the world rushing by */
function vehicle(Z, p, put, Tm, view) {
  const g = Z.g, X = 1.75, back = -5, high = 2.35; Z.back = back; Z.rides = 1; const cream = toon(p.wall[0]), low = toon(p.wall[1]); for (const s of [-1, 1]) { box(g, .1, .95, 8, low, s * X, .47, back + 4, .014); box(g, .1, .42, 8, cream, s * X, 2.05, back + 4, .012); for (let i = 0; i < 6; i++) box(g, .1, 1, .14, cream, s * X, 1.4, back + .3 + i * 1.35, .012); }
  const pic = tex(cv(1024, 256, (c, w, h) => { const a = c.createLinearGradient(0, 0, 0, h); a.addColorStop(0, Tm.sky[1]); a.addColorStop(1, Tm.sky[2]); c.fillStyle = a; c.fillRect(0, 0, w, h); for (let i = 0; i < 40; i++) { c.fillStyle = mix(Tm.hill, "#0c1c14", R() * .7); const x = i * 26, r = rr(30, 60); for (const o of [0, w, -w]) { c.beginPath(); c.arc(x + o, h - rr(10, 60), r, 0, 7); c.fill(); } } }), [1, 1]); for (const s of [-1, 1]) at(mesh(new T3.PlaneGeometry(8, 1.3), flat(0xffffff, { map: pic, fog: false }), g, 0), s * (X + .25), 1.4, back + 4, 0, -s * PI / 2, 0); Z.ticks.push(t => { pic.offset.x = t * .45; g.position.y = Math.sin(t * 9) * .004 + Math.sin(t * 5.3) * .005; });
  box(g, X * 2 + .1, high, .1, cream, 0, high / 2, back, .014); box(g, 1.7, .62, .05, flat(new T3.Color(Tm.sky[1])), 0, 1.6, back + .06, .014); const roof = mesh(new T3.CylinderGeometry(2.6, 2.6, 8, 30, 1, true, PI - .74, 1.48), lam(new T3.Color(p.wall[0]), { side: T3.DoubleSide }), g, 0, false); at(roof, 0, -.1, back + 4, PI / 2, 0, 0); roof.rotation.set(-PI / 2, 0, 0); roof.position.y = high + .2 - 2.6; for (let i = 0; i < 6; i++) { const r = mesh(donut(2.55, .025, 6, 30, 1.48), toon("#6b6a62"), g, .006); at(r, 0, high + .2 - 2.6, back + .5 + i * 1.3, 0, 0, PI / 2 - .74); }
  for (const s of [-1, 1]) { for (let i = 0; i < 4; i++) { const z = back + .9 + i * 1.05; box(g, .95, .12, .5, "#8a2a26", s * 1.15, .42, z, .013, .04); box(g, .95, .75, .12, "#2f6a5e", s * 1.15, .82, z - .28, .013, .05); box(g, .9, .4, .4, "#4a5058", s * 1.15, .2, z, .008); } rod(V3(s * .55, 2.12, back), V3(s * .55, 2.12, back + 7), .018, toon("#c9ccd4"), g, .006); for (let i = 0; i < 4; i++) { const h = new T3.Group(); at(h, s * .55, 2.12, back + 1.6 + i * 1.2); g.add(h); rod(V3(0, 0, 0), V3(0, -.18, 0), .01, toon("#d8c9a4"), h, .004); at(mesh(donut(.055, .012, 6, 18), toon("#efe6cc"), h, .005), 0, -.24, 0); Z.ticks.push(t => { h.rotation.z = Math.sin(t * 2.3 + i) * .12; }); } } for (const x of [-.55, .55]) pole(g, .02, 2.1, "#c9ccd4", x, back + 2.9, 0, .007);
  const L = Z.lampAt = V3(0, 2.25, -1.1); Z.bulb = at(mesh(cyl(.17, .17, .05, 20), flat(0xffe9b8), g, .008), 0, 2.28, -1.1); Z.halo = glow(0xffd28a, .9, g, .6); Z.halo.position.copy(L); for (const z of [-3.4]) at(mesh(cyl(.15, .15, .05, 18), flat(0xffe9b8), g, .008), 0, 2.28, z);
}
