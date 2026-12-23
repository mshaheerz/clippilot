/* 3D Story kit: places, light and the Earth. story3d.py reads the names in PLACES, ROOMS, TIMES and WEATHERS here
   (one "  name: {" per line). Outdoor places stand in one long row (LAY.cx), so that a story can walk from one into the next. */
"use strict";
const STRIP = 46;  /* the length of one outdoor place along x */
/* t: sky top, h: horizon, sun: [colour, strength, direction], a: light from all around, fog: density factor, glow: around the sun */
const TIMES = {
  day: { t: "#0f6cea", h: "#bfe8fb", sun: ["#fff1d6", 3.1, [.55, .95, .6]], a: 1.25, g: "#ffe9c0", ex: 1.15 },
  dawn: { t: "#4a7fd0", h: "#ffd3b8", sun: ["#ffdcb4", 2.7, [.8, .5, .5]], a: 1.15, g: "#ffc09a", ex: 1.12 },
  golden: { t: "#4a78cc", h: "#ffc78c", sun: ["#ffcf90", 3.0, [-.7, .5, .5]], a: 1.1, g: "#ffb060", ex: 1.12 },
  night: { t: "#061233", h: "#23406f", sun: ["#a8c4ff", 1.7, [-.4, .8, .55]], a: 1.05, g: "#5a78c0", ex: 1.12, stars: 1 },
  storm: { t: "#29323f", h: "#75828f", sun: ["#ccd8e8", 1.3, [.3, .9, .5]], a: 1.15, g: "#8f9aa6", ex: 1.08, fog: 1.25 },
};
const WEATHERS = {
  rain: { n: 700 },
  snow: { n: 500 },
  leaves: { n: 90 },
  petals: { n: 120 },
  embers: { n: 160 },
  ash: { n: 260 },
  fireflies: { n: 110 },
  sparkles: { n: 140 },
  confetti: { n: 220 },
  fog: { n: 0 },
  bubbles: { n: 80 },
};
/* g: ground colours [low, high, spots], base: height, hills: near and far, grass: [colour, colour, how many],
   put: [thing, count, z from, z to, size from, size to] (scattered), set: [thing, x, z, scale, turn] (fixed), light: a fixed sky */
const PLACES = {
  sea: { g: ["#cdb684", "#a88f62", "#8a7a5a"], base: -5.2, hills: [.8, 5], put: [["rock", 26, -16, -2.5, .5, 1.5]], reef: 1, under: 1 },
  ocean: { g: ["#a89468", "#8a7850", "#8a7a5a"], base: -4, hills: [.3, 0], put: [], afloat: 1 },
  beach: { g: ["#edd8a4", "#e0c488", "#d2b070"], base: .3, hills: [.5, 3], shore: 1, put: [["palm", 9, -12, -3.2, .8, 1.25], ["rock", 7, -10, -3, .4, 1], ["bush", 6, -12, -4, .7, 1.2]] },
  island: { g: ["#edd8a4", "#7fb648", "#d2b070"], base: .35, hills: [1.2, 0], shore: 1, put: [["palm", 14, -9, -2.8, .8, 1.3], ["bush", 14, -8, -3, .6, 1.2], ["rock", 6, -8, -3, .5, 1.2]] },
  river: { g: ["#4d8a34", "#7fb648", "#b08a54"], base: .4, hills: [.6, 14], channel: [-9.5, -3.6], grass: ["#3a7a2c", "#74b53e", 2600], put: [["tree", 24, -30, -11, .8, 1.4], ["bush", 16, -14, -10, .6, 1.3], ["rock", 14, -10, -3.2, .3, .9]] },
  forest: { g: ["#4a6a2c", "#6f9a3e", "#7a5a38"], base: .3, hills: [.9, 9], grass: ["#3a7a2c", "#74b53e", 2600], put: [["tree", 44, -30, -4, .9, 1.6], ["pine", 26, -34, -7, 1, 1.8], ["bush", 24, -16, -3, .6, 1.2], ["mushroom", 9, -5, -2, .4, .8]] },
  jungle: { g: ["#3f6426", "#5f9438", "#5a4628"], base: .3, hills: [1.1, 12], ferns: 170, grass: ["#2f7028", "#64a838", 1800], put: [["jungletree", 40, -32, -4.4, .8, 1.4], ["palm", 12, -16, -3.6, .8, 1.3], ["bush", 26, -14, -3, .7, 1.4], ["tree", 14, -26, -6, 1, 1.5]] },
  savanna: { g: ["#b7a24c", "#d9bf62", "#b88f58"], base: .3, hills: [.8, 10], grass: ["#8a7430", "#d4b356", 3600], put: [["acacia", 13, -34, -6, .9, 1.8], ["rock", 10, -14, -3, .4, 1.1]] },
  meadow: { g: ["#4d8a34", "#86bd4c", "#7a9a3c"], base: .3, hills: [1.2, 16], flowers: 200, grass: ["#3a7a2c", "#7fc044", 3800], put: [["tree", 9, -34, -9, 1, 1.7], ["bush", 9, -18, -5, .7, 1.2]] },
  garden: { g: ["#4d9236", "#7cc04a", "#b8a070"], base: .3, hills: [.3, 6], path: "#d8c8a0", flowers: 320, grass: ["#3f8a30", "#80c848", 2800], put: [["bush", 24, -10, -3.4, .8, 1.3], ["tree", 12, -26, -8, .9, 1.5], ["flower", 26, -6, -2.6, .5, .9]] },
  desert: { g: ["#e0b46c", "#eec888", "#c88e4c"], base: .3, hills: [2.2, 15], dunes: 1, put: [["cactus", 9, -28, -5, .8, 1.5], ["rock", 12, -22, -3, .4, 1.4]] },
  snow: { g: ["#dfeaf4", "#ffffff", "#b8cce0"], base: .3, hills: [1.4, 26], put: [["pine", 24, -34, -6, 1, 1.8], ["rock", 9, -14, -3, .4, 1.1]], cold: 1 },
  mountains: { g: ["#6a7a4a", "#8a9a5c", "#7a7468"], base: .3, hills: [1.6, 20], grass: ["#5a7a34", "#9ab054", 1500], put: [["mountain", 9, -90, -46, 1.6, 3.2], ["pine", 20, -30, -7, 1, 1.7], ["boulder", 14, -18, -3.4, .6, 1.8]] },
  volcano: { g: ["#3a302c", "#5a463c", "#7a3420"], base: .3, hills: [1.6, 8], put: [["volcano", 1, -34, -33, 2.4, 2.5], ["rock", 26, -20, -2.8, .5, 1.5], ["deadtree", 9, -20, -5, .8, 1.3]], hot: 1 },
  farm: { g: ["#6a8a34", "#92b24c", "#8a6238"], base: .3, hills: [.4, 8], rows: 1, grass: ["#4d8a30", "#94c44c", 1200], put: [["tree", 9, -36, -16, 1, 1.5]], set: [["house", 5.5, -11, 1.15, -.35], ["windmill", -7, -17, 1.3, .2], ["fence", -3.4, -4.4, 1, 0], ["fence", 3.6, -4.6, 1, 0]] },
  village: { g: ["#7a8a44", "#a0a458", "#b89060"], base: .3, hills: [.5, 9], path: "#c8a470", grass: ["#4d8a30", "#94b44c", 1500], put: [["hut", 7, -26, -8, .95, 1.25], ["tree", 14, -34, -9, .9, 1.5], ["bush", 9, -12, -4, .6, 1]], set: [["hut", 4.6, -6.4, 1.1, -.4], ["hut", -4.8, -7.2, 1.15, .4], ["well", 1.2, -8.5, 1, 0]] },
  kerala: { g: ["#4a7a30", "#7ab04a", "#a86a40"], base: .4, hills: [.4, 7], channel: [-10, -4], grass: ["#3a7a2c", "#78b83e", 2200], put: [["palm", 34, -30, -11, .9, 1.6], ["palm", 5, -3.6, -2.8, .9, 1.2], ["bush", 14, -14, -10.6, .6, 1.2]], set: [["tharavad", 4, -15, 1.3, -.2], ["boat", -3, -6.8, .9, .5]] },
  medieval: { g: ["#6a7a40", "#93a456", "#a08a64"], base: .3, hills: [.5, 14], path: "#b09a78", grass: ["#4d7a30", "#8aa84a", 1400], put: [["house", 6, -26, -10, .9, 1.2], ["pine", 14, -36, -14, 1, 1.6]], set: [["castle", 1.5, -30, 2.6, 0], ["wall", -7, -7, 1.2, 0], ["wall", 7.4, -7, 1.2, 0]] },
  ancientcity: { g: ["#c8b088", "#dcc8a0", "#a89068"], base: .3, hills: [.2, 8], path: "#e0d0ac", put: [["palm", 9, -30, -6, .9, 1.4], ["oldtemple", 4, -40, -16, .9, 1.4], ["monument", 4, -26, -9, .9, 1.3]], set: [["oldtemple", 3.6, -11, 1.15, -.15], ["statue", -3.8, -6.6, 1.1, .3], ["gate", -4, -16, 1.2, .2]] },
  egypt: { g: ["#e0b870", "#efd094", "#c89a58"], base: .3, hills: [1.2, 3], dunes: 1, put: [["palm", 10, -20, -5, .9, 1.4], ["rock", 9, -14, -3, .4, 1]], set: [["pyramid", 4, -34, 2.6, .3], ["pyramid", -13, -44, 2.2, .2], ["monument", -3.6, -9, 1, 0]] },
  city: { g: ["#7d838c", "#969ca6", "#6a707a"], base: .3, hills: [0, 0], path: "#4a4f58", streets: 1, put: [["tree", 9, -8, -4.4, .7, .9]], buildings: 1 },
  street: { g: ["#8a8f98", "#a2a6ae", "#6a707a"], base: .3, hills: [0, 0], path: "#4a4f58", streets: 1, put: [["tree", 6, -5, -4.2, .7, .9]], buildings: .6, set: [["shop", 4.4, -8, 1.25, 0], ["house", -.6, -9, 1.25, 0], ["shop", -5.6, -8.2, 1.2, 0], ["house", 9.6, -9, 1.25, 0]] },
  battlefield: { g: ["#6a5a3c", "#8a7650", "#4a3a28"], base: .3, hills: [1.1, 10], grass: ["#6a6a34", "#a09a50", 1100], put: [["deadtree", 9, -28, -6, .9, 1.4], ["flag", 7, -20, -5, .8, 1.2], ["tent", 5, -26, -12, 1, 1.4], ["rock", 14, -16, -3, .4, 1.1]] },
  graveyard: { g: ["#3f5234", "#5a6e42", "#4a4030"], base: .3, hills: [.6, 8], grass: ["#3a5a2c", "#6a8a40", 1700], put: [["grave", 15, -14, -3.2, .8, 1.1], ["deadtree", 7, -20, -5, 1, 1.6]] },
  ruins: { g: ["#6a7a4a", "#93a060", "#a89a7a"], base: .3, hills: [.7, 10], grass: ["#4d7a34", "#8aac4c", 2000], put: [["boulder", 16, -14, -3, .5, 1.3], ["tree", 12, -30, -9, 1, 1.6], ["bush", 14, -12, -3.4, .6, 1.1]], set: [["oldtemple", 1, -12, 1.2, .15], ["statue", -4, -7, 1.1, .3], ["wall", 5, -6, 1, -.2]] },
  stadium: { g: ["#3f9a3c", "#58b84c", "#3f9a3c"], base: .3, hills: [0, 0], stripes: 1, stands: 1, put: [] },
  sky: { g: ["#fff", "#fff", "#fff"], base: -70, hills: [0, 0], cloudsea: 1, put: [] },
  moon: { g: ["#8f9196", "#b8bac0", "#6c6e74"], base: .3, hills: [1.2, 9], craters: 1, black: 1, put: [["rock", 26, -26, -2.6, .3, 1.3]] },
  mars: { g: ["#b0582c", "#d07a44", "#8a3c1c"], base: .3, hills: [1.8, 16], craters: 1, tint: ["#a8643c", "#e8b088"], put: [["rock", 30, -26, -2.6, .3, 1.5], ["boulder", 9, -30, -6, 1, 2.4]] },
  space: { g: ["#000", "#000", "#000"], base: -900, hills: [0, 0], black: 1, planets: 1, put: [] },
};
/* rooms: wall, floor, trim colours; put: [thing, x, z, scale, turn]; the front is open to the camera */
const ROOMS = {
  home: { w: "#f2d8b0", f: "#a8703f", b: "#c89a68", window: 1, put: [["table", 2.1, -2.3, 1, 0], ["lamp", -2.7, -2.6, 1, 0], ["plant", 3.2, -2.8, 1, 0], ["clock", -1.4, -3.2, .7, 0, 2.6]] },
  bedroom: { w: "#b8c8e8", f: "#9a6a44", b: "#8aa0d0", window: 1, put: [["bed", 1.9, -2.2, 1.7, 0], ["lamp", -2.6, -2.5, 1, 0], ["book", -2.6, -1.6, 1, .4]] },
  kitchen: { w: "#f6e6b8", f: "#c89a6a", b: "#e08a4a", window: 1, put: [["table", 1.8, -2.2, 1.1, 0], ["pot", 1.7, -2.2, 1, 0, .95], ["basket", -2.4, -2.4, 1, 0], ["bread", 2.3, -2.1, .8, 0, .95]] },
  classroom: { w: "#cfe4c8", f: "#b08050", b: "#7a9a68", window: 1, board: 1, put: [["table", -2.3, -1.9, .9, 0], ["table", 2.4, -1.9, .9, 0], ["book", 2.4, -1.9, .8, .3, .85], ["globe", -2.3, -1.9, .9, 0, .85]] },
  lab: { w: "#d4e4ee", f: "#8a9aa8", b: "#5ab0d0", window: 0, screens: 1, put: [["table", 2.2, -2.2, 1.1, 0], ["flask", 2.0, -2.2, 1, 0, .98], ["microscope", 2.7, -2.1, 1, 0, .98], ["atom", -2.4, -2.4, .9, 0]] },
  office: { w: "#dfe4ea", f: "#7a8490", b: "#4a6a9a", window: 1, put: [["table", 1.9, -2.2, 1.2, 0], ["laptop", 1.9, -2.1, .9, 0, 1.05], ["plant", -2.9, -2.6, 1.2, 0], ["chair", 1.9, -3, 1, 0]] },
  hospital: { w: "#e4f2f2", f: "#a8c0c4", b: "#5ac0b8", window: 1, put: [["bed", 1.7, -2.2, 1.7, 0], ["heart", -2.4, -3.1, .7, 0, 2.6], ["plant", -2.9, -2.6, 1, 0]] },
  palace: { w: "#9a3040", f: "#c8a878", b: "#e0b040", pillars: 1, carpet: "#b02438", put: [["throne", 0, -3.0, 1.3, 0], ["torch", -2.5, -2.9, 1.5, 0, 1.6], ["torch", 2.5, -2.9, 1.5, 0, 1.6]] },
  temple: { w: "#7a4a2c", f: "#9a7a58", b: "#d8a040", pillars: 1, dark: .75, put: [["lamp", -2.4, -2.4, 1, 0], ["candle", 2.4, -2.2, 1, 0], ["bell", 0, -2.6, .8, 0, 3.4]] },
  shop: { w: "#f0d4a4", f: "#b07a48", b: "#d8584a", shelves: 1, put: [["basket", -2.4, -1.9, 1.2, 0], ["box", 2.6, -2.1, 1.1, .3], ["pot", 2.0, -1.6, .8, 0]] },
  workshop: { w: "#a8866a", f: "#7a5a40", b: "#5a4030", window: 1, shelves: 1, put: [["table", 2.0, -2.2, 1.2, 0], ["hammer", 1.8, -2.1, .8, .6, 1.05], ["gear", 2.5, -2.3, .7, 0, 1.05], ["wood", -2.4, -2.2, 1.2, .3]] },
  prison: { w: "#6a6e74", f: "#4a4c50", b: "#3a3c42", bars: 1, dark: .8, put: [["bed", 2.1, -2.4, 1.4, 0]] },
  cave: { w: "#5a4a3e", f: "#6a5a4a", b: "#4a3c32", rocky: 1, dark: .7, put: [["campfire", 1.9, -1.8, 1, 0], ["boulder", -2.6, -2.3, 1.4, 0], ["boulder", 3.0, -2.8, 1.8, 1]] },
  spaceship: { w: "#c4ccd8", f: "#5a6474", b: "#3ab0e8", screens: 1, porthole: 1, put: [["chair", 2.2, -2.2, 1.2, -.6], ["table", -2.3, -2.4, 1, 0]] },
  studio: { w: "#f0a84a", f: "#f0a84a", b: "#f0a84a", plain: 1, put: [] },
};
const PLACE_FALLBACK = "meadow";

/* ------------------------------------------------ building blocks shared by all places */
const DBL = { side: THREE.DoubleSide };
const _blade = (h, w, lean, a) => { const s = Math.sin(a), k = Math.cos(a), G = new THREE.BufferGeometry(); G.setAttribute("position", new THREE.Float32BufferAttribute([-w * k, 0, -w * s, w * k, 0, w * s, lean * s * .4 + w * .6 * k, h * .6, lean * k * .4 + w * .6 * s, -w * k, 0, -w * s, lean * s * .4 + w * .6 * k, h * .6, lean * k * .4 + w * .6 * s, lean * s, h, lean * k], 3)); G.setAttribute("normal", new THREE.Float32BufferAttribute(Array(6).fill([0, .98, .2]).flat(), 3)); return G; };
const tuftGeo = (a, b) => merge(Array.from({ length: 7 }, (_, i) => part(_blade(.2 + (i % 3) * .06, .014, .09, i * .9), a, mat4(Math.sin(i * 2.4) * .06, 0, Math.cos(i * 2.4) * .06), b)));
const _geo = {};
const fernGeo = () => _geo.fern || (_geo.fern = merge(Array.from({ length: 9 }, (_, i) => part(leaf(.75 + (i % 3) * .12, .085, u => 1.0 * u - .85 * u * u), "#225a26", mat4(0, .02, 0, 1, 1, 1, 0, i * .7, .2), "#62a83c"))));
const petalGeo = c => merge([part(pole([0, 0, 0], [0, .24, 0], .008, .008), "#4d8a34"), ...[0, 1, 2, 3, 4].map(i => part(new THREE.SphereGeometry(.032, 8, 6), c, mat4(Math.cos(i * 1.257) * .042, .25, Math.sin(i * 1.257) * .042, 1, .5, 1))), part(new THREE.SphereGeometry(.024, 8, 6), "#ffd23e", mat4(0, .262, 0))]);
const weedGeo = () => _geo.weed || (_geo.weed = merge([0, 1, 2].map(i => part(leaf(1.6 + i * .3, .06, u => .06 * Math.sin(u * 9 + i)), "#1f7a4a", mat4(i * .13 - .13, 0, i * .07, 1, 1, 1, 0, i, Math.PI / 2 - .05), "#7fe08a"))));
function coralGeo(i, q, q2) { const br = [], RR = rnd(i * 7 + 3), gr = (a, d, r, n) => { const b = [a[0] + d[0], a[1] + d[1], a[2] + d[2]]; br.push(part(pole(a, b, r, r * .8), q, null, q2), part(new THREE.SphereGeometry(r * .82, 8, 6), q2, mat4(...b))); if (n) for (let k = 0; k < 2 + (RR() > .5); k++) gr(b, [d[0] * .5 + (RR() - .5) * .34, .2 + RR() * .1, d[2] * .5 + (RR() - .5) * .34], r * .72, n - 1); }; gr([0, 0, 0], [0, .24, 0], .085, 3); return merge(br); }
/* many copies of one geometry. s: {x, y, z, s, r, t: stretch, c: brightness} */
function scatter(to, geo, L, o = {}) { if (!L.length || !geo) return; const m = new THREE.InstancedMesh(geo, o.mat || matte(), L.length), q = new THREE.Color(); L.forEach((s, i) => { m.setMatrixAt(i, mat4(s.x, s.y, s.z, s.s, s.s * (s.t || 1), s.s, 0, s.r || 0, 0)); m.setColorAt(i, q.set("#fff").multiplyScalar(s.c || 1)); }); m.castShadow = o.shadow !== false; m.receiveShadow = true; m.frustumCulled = false; to.add(m); return m; }
const thingGeo = name => { makeThing(name); return _thingCache.get(name); };
const usualScale = name => makeThing(name).userData.k || 1;

/* ------------------------------------------------ the row of outdoor places */
const LAY = { zones: [], of: {} };  /* zones: {key, name, p, cx, i, room, group} */
function placeOf(sc) { const c = sc.place; if (c && typeof c === "object") return { name: PLACES[c.like] || ROOMS[c.like] ? c.like : PLACE_FALLBACK, own: c }; return { name: PLACES[c] || ROOMS[c] || c === "globe" ? c : PLACE_FALLBACK, own: null }; }
function planPlaces(scenes) {
  LAY.zones = []; LAY.of = {}; let row = 0;
  for (const sc of scenes) {
    const { name, own } = placeOf(sc), key = own ? name + JSON.stringify(own) : name;
    if (!LAY.of[key]) {
      const room = !!ROOMS[name], globe = name === "globe", p = globe ? {} : { ...(room ? ROOMS[name] : PLACES[name]) };
      if (own) { if (own.ground && !room) p.g = [own.ground, own.ground2 || mix(own.ground, "#ffffff", .22), mix(own.ground, "#000000", .25)]; if (room && own.wall) p.w = own.wall; if (room && own.floor) p.f = own.floor; if (own.sky) p.sky = own.sky; p.extra = own; }
      const out = !room && !globe && !["space", "sky", "stadium"].includes(name);
      LAY.of[key] = { key, name, p, room, globe, out, cx: out ? STRIP * row++ : 5000 + LAY.zones.length * 900, i: LAY.zones.length }; LAY.zones.push(LAY.of[key]);
    }
    sc._z = LAY.of[key];
  }
  LAY.row = LAY.zones.filter(z => z.out);
}
/* which places meet at x: [[zone, weight]] */
function near(x, soft = 7) { const R = LAY.row; if (!R.length) return []; const u = x / STRIP, i = clamp(Math.round(u), 0, R.length - 1), d = x - i * STRIP, j = i + Math.sign(d), k = R[j] ? .5 * io((Math.abs(d) - STRIP / 2 + soft) / soft) : 0; return k > 0 ? [[R[i], 1 - k], [R[j], k]] : [[R[i], 1]]; }
function zoneGround(Z, x, z) {
  const p = Z.p, a = Math.abs(z), [h1, h2x] = p.hills, dx = x - Z.cx; let y = p.base;
  y += (fbm(x * .12 + 3, z * .12, 3) - .45) * h1 * io((a - 2.6) / 10);
  y += Math.max(0, fbm(x * .035, z * .035 + 7, 4) - .38) * h2x * 1.8 * io((-z - 20) / 40);
  if (p.dunes) y += (Math.sin(x * .16 + Math.sin(z * .1) * 2 + z * .12) * .5 + .5) * 1.8 * io((-z - 5) / 12);
  if (p.shore) y -= 3.4 * io((-z - 12) / 10) + (Z.name === "island" ? 3.4 * io((Math.abs(dx) - 12) / 7) : 0);
  if (p.channel) { const [z0, z1] = p.channel, m = (z0 + z1) / 2 + Math.sin(x * .15) * .5, w = (z1 - z0) / 2; y -= 1.5 * io((w + .7 - Math.abs(z - m)) / 1.5); }
  if (p.rows && z < -5 && z > -16 && Math.abs(dx) < 15) y += Math.sin(z * 4.5) * .07;
  if (p.craters) for (let i = 0; i < 9; i++) { const cx = Z.cx + (h2(i, 3) - .5) * 40, cz = -5 - h2(i, 4) * 26, r = 1.2 + h2(i, 5) * 3, d = Math.hypot(x - cx, z - cz) / r; if (d < 1.5) y += d < 1 ? -.45 * r * .35 * (1 - d * d) + .12 * r * d ** 6 : .12 * r * (1 - (d - 1) * 2); }
  return y;
}
function ground(x, z) { let y = 0; for (const [Z, k] of near(x)) y += zoneGround(Z, x, z) * k; return y; }
function groundCol(Z, x, z, n, f, c) {
  const p = Z.p, [a, b, d] = p.g; c.copy(mixC(a, b, clamp(n * 1.3 - .1))); c.lerp(new THREE.Color(d), io((n - .62) / .15) * .5);
  if (p.path && Math.abs(z + .2) < 1.9) c.lerp(new THREE.Color(p.path), .92 * io((1.75 - Math.abs(z + .2) + (p.streets ? 0 : (n - .5) * 1.2)) / (p.streets ? .08 : .6)));
  if (p.streets) { if (Math.abs(z + .2) < .07 && Math.abs(x % 2.4) < 1.3) c.set("#f0ead8"); return c; }
  if (p.rows && z < -5 && z > -16) c.lerp(new THREE.Color(Math.sin(z * 4.5) > 0 ? "#6f9a34" : "#7a5230"), .85);
  if (p.stripes) { c.lerp(new THREE.Color(Math.floor((x + 500) / 3) % 2 ? "#4aac44" : "#3c943a"), .9); if (Math.abs(z + 7) < .08 || Math.abs(x - Z.cx - 7) < .08) c.set("#f8fff4"); }
  if (p.channel) { const y = ground(x, z); if (y < .2) c.lerp(new THREE.Color("#b89a68"), io((.25 - y) / .3)); }
  if (p.shore) { const y = ground(x, z); if (y < .15) c.lerp(new THREE.Color("#c8a870"), io((.2 - y) / .3)); else if (y > .6) c.lerp(new THREE.Color("#6fa83c"), io((y - .6) / .5) * .8); }
  return c.multiplyScalar(.88 + f * .17);
}
function terrain(Z) {
  const lone = !Z.out, nx = 150, nz = 120, g = new THREE.PlaneGeometry(1, 1, nx, nz), p = g.attributes.position, K = new Float32Array(p.count * 3), c = new THREE.Color(), c2 = new THREE.Color();
  const first = Z === LAY.row[0], last = Z === LAY.row[LAY.row.length - 1], xa = Z.cx - (first || lone ? 90 : STRIP / 2), xb = Z.cx + (last || lone ? 90 : STRIP / 2);
  for (let j = 0, i = 0; j <= nz; j++) for (let k = 0; k <= nx; k++, i++) {
    let u = k / nx * 2 - 1; const mid = Z.cx, x = u < 0 ? mid - (mid - xa) * Math.pow(-u, xa < mid - 40 ? 1.7 : 1) : mid + (xb - mid) * Math.pow(u, xb > mid + 40 ? 1.7 : 1), z = lerp(20, -130, (j / nz) ** 1.8), y = lone ? zoneGround(Z, x, z) : ground(x, z), n = fbm(x * .35, z * .35, 4), f = noise2(x * 2.3, z * 2.3);
    p.setXYZ(i, x, y, z); if (lone) groundCol(Z, x, z, n, f, c); else { let w = 0; for (const [q, kk] of near(x)) { groundCol(q, x, z, n, f, c2); w += kk; w === kk ? c.copy(c2) : c.lerp(c2, kk / w); } } K.set([c.r, c.g, c.b], i * 3);
  }
  g.setAttribute("color", new THREE.BufferAttribute(K, 3)); g.computeVertexNormals(); if (g.attributes.normal.getY(5) < 0) { const ix = g.index.array; for (let i = 0; i < ix.length; i += 3) { const q = ix[i]; ix[i] = ix[i + 1]; ix[i + 1] = q; } g.computeVertexNormals(); }
  const m = new THREE.Mesh(g, matte({ roughness: .95 })); m.receiveShadow = true; m.frustumCulled = false; return m;
}
const WINDOWS = () => _geo.win || (_geo.win = (() => { const c = document.createElement("canvas"); c.width = 64; c.height = 128; const x = c.getContext("2d"); x.fillStyle = "#000"; x.fillRect(0, 0, 64, 128); const r = rnd(3); for (let j = 0; j < 16; j++) for (let i = 0; i < 8; i++) { x.fillStyle = r() < .55 ? "#ffcf80" : "#1a2430"; x.fillRect(i * 8 + 2, j * 8 + 2, 4, 5); } const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; t.magFilter = THREE.NearestFilter; return t; })());
function buildZone(Z) {
  const G = new THREE.Group(), p = Z.p, R = rnd(hash(Z.key) || 7), gy = (x, z) => Z.out ? ground(x, z) : zoneGround(Z, x, z); Z.group = G; Z.windows = [];
  if (Z.room) { buildRoom(Z, G); return G; }
  if (Z.name === "space") { buildSpace(Z, G); return G; }
  if (Z.name === "sky") { const L = []; for (let i = 0; i < 90; i++) L.push({ x: Z.cx + (R() - .5) * 120, y: -9 - R() * 7, z: 10 - R() * 110, s: 2.5 + R() * 4, t: .7, r: R() * 3 }); for (let i = 0; i < 26; i++) L.push({ x: Z.cx + (R() - .5) * 60, y: -2 + R() * 13, z: -14 - R() * 40, s: 1.2 + R() * 2.4, t: .7, r: R() * 3 }); scatter(G, thingGeo("cloud").geo, L, { shadow: false, mat: matte({ emissive: "#ffffff", emissiveIntensity: .22 }) }); return G; }
  G.add(terrain(Z));
  const lim = STRIP / 2 - 1, taken = (p.set || []).map(([n, x, z, s]) => [Z.cx + x, z, thingGeo(n).w * usualScale(n) * s * .55 + 1]), free = (x, z, m = 0) => !taken.some(([a, b, r]) => Math.hypot(a - x, b - z) < r + m);
  const spots = (n, z0, z1, s0, s1, ok = () => true, wide = 1) => { const L = []; let q = 0; while (L.length < n && q++ < n * 12) { const x = Z.cx + (R() * 2 - 1) * lim * wide, z = lerp(z1, z0, R()); if (Z.out && Math.abs(near(x)[0][0].cx - Z.cx) > 1) continue; const y = gy(x, z); if (!p.under && y < .12 && !p.afloat || !free(x, z) || !ok(x, z)) continue; L.push({ x, z, y: y - .03, s: lerp(s0, s1, R()), r: R() * 6.28, c: .84 + R() * .28, t: .9 + R() * .25 }); } return L; };
  for (const [name, n, z0, z1, s0, s1] of p.put) { const c = thingGeo(name), k = usualScale(name), far = z0 < -40; scatter(G, c.geo, spots(n, z0, z1, s0 * k, s1 * k, (x, z) => { if (z > -4.5 && Math.abs(x - Z.cx) < 1.4 && name !== "mushroom") return false; return true; }, far ? 1.6 : 1), { mat: matte(["palm", "flower"].includes(name) ? DBL : {}) }); }
  const fixed = [...(p.set || [])], ex = p.extra || {};
  (ex.things || []).forEach((n, i) => { const x = [3.8, -4, 8, -8.5, .5][i % 5], z = [-8, -9.5, -13, -14, -20][i % 5]; fixed.push([n, x, z, 1.15, x > 0 ? -.3 : .3]); });
  for (const [n, x, z, s, r] of fixed) { const o = makeThing(n); o.scale.setScalar((o.userData.k || 1) * s); o.position.set(Z.cx + x, gy(Z.cx + x, z) - .05, z); o.rotation.y = r || 0; G.add(o); if (o.userData.flame) (Z.flames = Z.flames || []).push(o.userData.flame); }
  const trail = (x, z) => Math.abs(z) > .5 + noise2(x, z) * .4 && !(p.path && Math.abs(z + .2) < 1.9) && !(p.rows && z < -5 && z > -16);
  if (p.grass) scatter(G, tuftGeo(p.grass[0], p.grass[1]), spots(p.grass[2] * 1.1, -13, 2.2, .7, 1.7, (x, z) => trail(x, z) && (z < 0 || R() < .5)).map(q => (q.z > 0 && (q.s *= .6), q)), { shadow: false, mat: sway(matte(DBL), .06, .3) });
  if (p.ferns) scatter(G, fernGeo(), spots(p.ferns, -14, -1.2, .5, 1.15), { mat: sway(matte(DBL), .05, .5) });
  if (p.flowers) for (const q of ["#ff7fa8", "#ffffff", "#ffb03a", "#b07af0"]) scatter(G, petalGeo(q), spots(p.flowers / 4, -8, 1.4, .6, 1.2, trail), { shadow: false });
  if (p.reef) { scatter(G, weedGeo(), spots(90, -13, -1.6, .6, 1.4), { mat: sway(matte(DBL), .22, 1.6) }); [["#e0527a", "#ffb0c0"], ["#ff8a3c", "#ffd28a"], ["#8a5ad8", "#d0b0ff"]].forEach((q, i) => scatter(G, coralGeo(i, ...q), spots(20, -10, -1.7, 1, 2.2))); }
  if (p.buildings) buildings(Z, G, R, p.buildings);
  if (p.streets) { G.add(new THREE.Mesh(merge([part(softBox(STRIP, .14, .5), "#c4c8ce", mat4(Z.cx, .36, -2.35)), ...[-14, -5, 5, 14].flatMap(x => [part(pole([Z.cx + x, .3, -2.9], [Z.cx + x, 3.6, -2.9], .05, .04), "#4a505a"), part(new THREE.SphereGeometry(.17, 14, 10), "#fff2c8", mat4(Z.cx + x, 3.7, -2.9))])]), matte())); }
  if (p.stands) { const L = []; for (let j = 0; j < 7; j++) for (let i = 0; i < 90; i++) L.push({ x: Z.cx + (i - 45) * .62 + (j % 2) * .3, y: .6 + j * 1.15, z: -13 - j * 1.4, s: 1, c: 1, r: 0 }); const cols = ["#e04a3a", "#f0c040", "#3a78d0", "#f4f0e8", "#4aa858"], geo = part(new THREE.CapsuleGeometry(.2, .45, 4, 10), "#ffffff", mat4(0, .4, 0)), head = part(new THREE.SphereGeometry(.17, 12, 8), "#c08a60", mat4(0, .98, 0)); G.add(new THREE.Mesh(merge(Array.from({ length: 7 }, (_, j) => part(softBox(62, 1.15, 1.5), j % 2 ? "#8a94a4" : "#a2acba", mat4(Z.cx, .3 + j * 1.15 - .2, -13 - j * 1.4)))), matte())); const m = scatter(G, geo, L), hd = scatter(G, head, L); L.forEach((q, i) => m.setColorAt(i, new THREE.Color(cols[(i * 7 + (i / 90 | 0) * 3) % 5]))); Z.fans = { m, hd, L }; }
  if (!p.under && !p.black && !p.cloudsea) { const L = []; for (let i = 0; i < 13; i++) L.push({ x: Z.cx + (R() * 2 - 1) * 60, y: 20 + R() * 18, z: -50 - R() * 60, s: 4 + R() * 6, t: .6, r: R() * .6 }); Z.clouds = scatter(G, thingGeo("cloud").geo, L, { shadow: false, mat: matte({ fog: false, emissive: "#ffffff", emissiveIntensity: .4 }) }); }
  return G;
}
function buildings(Z, G, R, dens) {
  const L = [], n = 90 * dens; for (let i = 0; i < n * 3 && L.length < n; i++) { const z = -11 - 75 * R() ** 1.3, x = Z.cx + (R() * 2 - 1) * (dens < 1 ? 26 : 34), w = 2.6 + R() * 2.6, d = -z; if (dens < 1 && z > -17) continue; if (L.some(b => Math.abs(b.x - x) < (b.w + w) * .55 && Math.abs(b.z - z) < (b.w + w) * .55)) continue; L.push({ x, z, w, h: (4 + R() * 7 + R() ** 3 * 14) * (.6 + d / 90) }); }
  for (const [i, b] of L.entries()) { const { x, z, w, h } = b, g = new THREE.BoxGeometry(w, h, w); g.translate(0, h / 2, 0); const uv = g.attributes.uv, nn = g.attributes.normal; for (let k = 0; k < uv.count; k++) Math.abs(nn.getY(k)) > .5 ? uv.setXY(k, 0, 0) : uv.setXY(k, uv.getX(k) * Math.round(w * 1.1) / 2, uv.getY(k) * Math.round(h * 1.6) / 8); const m = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: ["#b8c4d2", "#d8c8b4", "#8fa6bd", "#c9a48c", "#e6e0d6"][i % 5], roughness: .45, metalness: .1, emissiveMap: WINDOWS(), emissive: "#fff", emissiveIntensity: .5 })); m.position.set(x, .2, z); m.castShadow = m.receiveShadow = true; G.add(m); Z.windows.push(m.material); }
}
const ROOM = { w: 8.4, d: 7, h: 6.6, z: -3.6 };  /* its back wall stands at z */
function buildRoom(Z, G) {
  const p = Z.p, { w, d, h, z } = ROOM, X = Z.cx, L = [], add = (...g) => L.push(...g);
  if (p.plain) { const g = new THREE.PlaneGeometry(60, 40, 1, 60), q = g.attributes.position; for (let i = 0; i < q.count; i++) { const v = q.getY(i) + 20; v < 14 ? q.setXYZ(i, q.getX(i), 0, 10 - v) : v < 20 ? q.setXYZ(i, q.getX(i), 6 - Math.cos((v - 14) / 6 * 1.571) * 6, -4 - Math.sin((v - 14) / 6 * 1.571) * 6) : q.setXYZ(i, q.getX(i), v - 14, -10); } g.computeVertexNormals(); const m = new THREE.Mesh(part(g, p.w, mat4(X, 0, 0)), matte({ ...DBL, roughness: 1 })); m.receiveShadow = true; G.add(m); return; }
  if (p.rocky) { const c = new THREE.Mesh(part((() => { const g = new THREE.SphereGeometry(6.4, 60, 40), q = g.attributes.position; for (let i = 0; i < q.count; i++) { const k = 1 + (fbm(q.getX(i) * .7 + 5, q.getY(i) * .7 + q.getZ(i) * .5, 4) - .5) * .5; q.setXYZ(i, q.getX(i) * k * .95, q.getY(i) * k, q.getZ(i) * k * .85); } g.computeVertexNormals(); return g; })(), mix(p.w, "#000000", .3), mat4(X, 1.6, -.2), p.w), matte({ side: THREE.BackSide })); c.receiveShadow = true; G.add(c); const f = new THREE.PlaneGeometry(16, 14, 60, 50), q = f.attributes.position; for (let i = 0; i < q.count; i++) q.setZ(i, (fbm(q.getX(i) * .8, q.getY(i) * .8, 3) - .5) * .25 * io((Math.hypot(q.getX(i), q.getY(i)) - 1.5) / 3)); f.rotateX(-Math.PI / 2); f.computeVertexNormals(); const fl = new THREE.Mesh(part(f, p.f, mat4(X, 0, 0)), matte()); fl.receiveShadow = true; G.add(fl); }
  else {
    const n = 14; for (let i = 0; i < n; i++) add(part(new THREE.BoxGeometry(w / n - .015, .1, d + 5), mix(p.f, i % 2 ? "#000000" : "#ffffff", .04 + h2(i, 2) * .07), mat4(X - w / 2 + (i + .5) * w / n, -.05, z + (d + 5) / 2)));
    add(part(new THREE.BoxGeometry(w + .4, h, .2), p.w, mat4(X, h / 2, z - .1), mix(p.w, "#ffffff", .12)));
    for (const s of [-1, 1]) add(part(new THREE.BoxGeometry(.2, h, d + 1), mix(p.w, "#000000", .08), mat4(X + s * (w / 2 + .1), h / 2, z + (d + 1) / 2), p.w));
    add(part(softBox(w, .26, .12), p.b, mat4(X, .13, z + .06)), part(softBox(w, .12, .1), p.b, mat4(X, 1.35, z + .05)));
    if (p.carpet) add(part(new THREE.BoxGeometry(2.2, .03, d + 4), p.carpet, mat4(X, .02, z + (d + 4) / 2 + .2)), ...[-1.04, 1.04].map(x => part(new THREE.BoxGeometry(.08, .035, d + 4), "#e8b848", mat4(X + x, .022, z + (d + 4) / 2 + .2))));
    if (p.pillars) for (const x of [-3.4, -1.75, 1.75, 3.4]) add(part(new THREE.CylinderGeometry(.24, .28, h - .4, 24), mix(p.b, "#ffffff", .2), mat4(X + x, h / 2, z + .6)), part(softBox(.8, .3, .8), p.b, mat4(X + x, .15, z + .6)), part(softBox(.8, .3, .8), p.b, mat4(X + x, h - .5, z + .6)));
    if (p.board) add(part(softBox(3.4, 1.7, .1), "#8a5a34", mat4(X, 2.55, z + .08)), part(softBox(3.15, 1.45, .06), "#24523c", mat4(X, 2.55, z + .13)), ...[0, 1, 2].map(i => part(new THREE.BoxGeometry(1.5 - i * .35, .05, .02), "#e8f0e4", mat4(X - .6 + i * .1, 2.95 - i * .32, z + .17))), part(new THREE.TorusGeometry(.3, .025, 8, 28), "#f0e08a", mat4(X + .9, 2.5, z + .17)));
    if (p.shelves) for (const y of [1.7, 2.6, 3.5]) { add(part(softBox(6.4, .1, .5), "#8a5a34", mat4(X, y, z + .3))); for (let i = 0; i < 9; i++) add(part(i % 3 ? new THREE.CylinderGeometry(.14, .17, .4 + h2(i, y) * .2, 16) : softBox(.36, .42, .3), ["#d8584a", "#e8b040", "#4a90b8", "#6aa84c", "#b07ac0"][(i + y * 10 | 0) % 5], mat4(X - 2.8 + i * .7, y + .28, z + .32))); }
    if (p.bars) for (let i = 0; i < 9; i++) add(part(new THREE.CylinderGeometry(.045, .045, 1.3, 10), "#22242a", mat4(X - .8 + i * .2, 3.4, z + .1)));
  }
  if (L.length) { const m = new THREE.Mesh(merge(L), matte()); m.castShadow = m.receiveShadow = true; G.add(m); }
  if (p.window) { const g = new THREE.Mesh(new THREE.PlaneGeometry(1.9, 1.9), new THREE.MeshBasicMaterial({ color: "#cfeaff" })); g.position.set(X - .2, 3.0, z + .03); Z.pane = g.material; G.add(g, new THREE.Mesh(merge([[0, 1, 2.2, .14], [0, -1, 2.3, .16]].map(([x, y, a, b]) => part(softBox(a, b, .16), "#fffaf0", mat4(X - .2 + x, 3 + y, z + .06))).concat([-1, 0, 1].map(x => part(softBox(x ? .14 : .07, 2, .14), "#fffaf0", mat4(X - .2 + x, 3, z + .06))), [part(softBox(2, .07, .12), "#fffaf0", mat4(X - .2, 3, z + .06))])), matte())); }
  if (p.porthole) { const g = new THREE.Mesh(new THREE.CircleGeometry(1.15, 48), new THREE.MeshBasicMaterial({ color: "#050a1c" })); g.position.set(X, 3.1, z + .04); G.add(g, new THREE.Mesh(merge([part(new THREE.TorusGeometry(1.2, .13, 14, 48), "#e8eef6", mat4(X, 3.1, z + .06)), ...Array.from({ length: 40 }, (_, i) => part(new THREE.SphereGeometry(.012 + h2(i, 4) * .014, 6, 5), "#ffffff", mat4(X + Math.cos(i * 2.4) * Math.sqrt(h2(i, 1)) * 1.05, 3.1 + Math.sin(i * 2.4) * Math.sqrt(h2(i, 1)) * 1.05, z + .06)))]), new THREE.MeshStandardMaterial({ vertexColors: true, emissive: "#ffffff", emissiveIntensity: .12 }))); }
  if (p.screens) { const g = new THREE.Mesh(merge([-2.7, 2.7].flatMap(x => [part(softBox(1.5, 1.0, .1), "#1a2634", mat4(X + x, 2.7, z + .08)), ...[0, 1, 2, 3, 4].map(i => part(new THREE.BoxGeometry(.16, .12 + h2(i, x + 9) * .5, .03), ["#4ad0f0", "#6af0b0", "#f0c04a"][i % 3], mat4(X + x - .5 + i * .25, 2.45, z + .14)))])), new THREE.MeshStandardMaterial({ vertexColors: true, emissive: "#3a90c0", emissiveIntensity: .25 })); G.add(g); }
  for (const [n, x, zz, s, r, y] of [...p.put, ...((p.extra || {}).things || []).map((n, i) => [n, [2.5, -2.6, 3.2, -3.2, 0][i % 5], [-1.6, -1.7, -2.8, -2.9, -2.9][i % 5], .9, i % 2 ? .3 : -.3])]) { const o = makeThing(n); o.scale.setScalar((o.userData.k || 1) * s); o.position.set(X + x, y || 0, zz); o.rotation.y = r || 0; G.add(o); if (o.userData.flame) (Z.flames = Z.flames || []).push(o.userData.flame); }
}
function starPoints(n, r, size = 2.6) { const R = rnd(5), sp = [], sc = []; for (let i = 0; i < n; i++) { const u = R() * 2 - 1, a = R() * 6.283, q = Math.sqrt(1 - u * u); sp.push(r * q * Math.cos(a), r * u, r * q * Math.sin(a)); const b = .25 + R() ** 4 * .9, w = R(); sc.push(b, b * (.9 + w * .1), b * (.8 + w * .35)); } const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(sp, 3)); g.setAttribute("color", new THREE.Float32BufferAttribute(sc, 3)); const m = new THREE.Points(g, new THREE.PointsMaterial({ size, sizeAttenuation: false, vertexColors: true, fog: false, transparent: true, depthWrite: false })); m.frustumCulled = false; return m; }
function buildSpace(Z, G) {
  const ball = (r, a, b, x, y, z, ring) => { const g = new THREE.SphereGeometry(r, 64, 40), m = part(g, a, null, b), c = m.attributes.color, p = m.attributes.position; for (let i = 0; i < p.count; i++) { const k = .8 + .45 * fbm(p.getX(i) / r * 1.5 + 4, p.getY(i) / r * 7, 4); c.setXYZ(i, c.getX(i) * k, c.getY(i) * k, c.getZ(i) * k); } const o = new THREE.Mesh(m, matte({ fog: false })); o.position.set(Z.cx + x, y, z); G.add(o); if (ring) { const q = new THREE.Mesh(new THREE.RingGeometry(r * 1.35, r * 2.1, 80), new THREE.MeshBasicMaterial({ color: ring, side: THREE.DoubleSide, transparent: true, opacity: .55, fog: false })); q.position.copy(o.position); q.rotation.set(1.25, .25, 0); G.add(q); } };
  ball(9, "#8a3f6a", "#f0a07a", 16, 17, -70, null); ball(5, "#c8965a", "#f4dca0", -12, -13, -60, "#e8cc9a"); ball(1.6, "#3a78b0", "#a8e0f0", 7, -7, -34);
  const n = new THREE.Mesh(new THREE.SphereGeometry(250, 32, 20), new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, fog: false, vertexShader: "varying vec3 P;void main(){P=normalize(position);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}", fragmentShader: "varying vec3 P;float h(vec3 p){return fract(sin(dot(p,vec3(12.9,78.2,37.7)))*43758.5);}float n(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(mix(h(i),h(i+vec3(1,0,0)),f.x),mix(h(i+vec3(0,1,0)),h(i+vec3(1,1,0)),f.x),f.y),mix(mix(h(i+vec3(0,0,1)),h(i+vec3(1,0,1)),f.x),mix(h(i+vec3(0,1,1)),h(i+vec3(1,1,1)),f.x),f.y),f.z);}void main(){vec3 p=P*2.6;float a=n(p)*.5+n(p*2.1)*.25+n(p*4.3)*.13+n(p*8.7)*.07;float b=n(p*1.7+9.)*.6+n(p*4.+3.)*.3;vec3 c=vec3(.006,.012,.04)+vec3(.20,.06,.34)*pow(a,2.6)*1.5+vec3(.02,.17,.30)*pow(b,3.4)*1.3;gl_FragColor=vec4(c,1.);\n#include <colorspace_fragment>\n}" })); n.position.x = Z.cx; n.renderOrder = -2; G.add(n);
}

/* ------------------------------------------------ Earth */
function landPath(ctx, w, h) { const T = LAND, [kx, ky] = T.transform.scale, [ox, oy] = T.transform.translate, arcs = T.arcs.map(a => { let x = 0, y = 0; return a.map(([p, q]) => [(x += p) * kx + ox, (y += q) * ky + oy]); }), ring = r => r.flatMap((i, k) => { const a = i < 0 ? arcs[~i].slice().reverse() : arcs[i]; return k ? a.slice(1) : a; }); ctx.beginPath(); for (const p of T.objects.land.geometries.flatMap(g => g.type === "Polygon" ? [g.arcs] : g.arcs)) for (const r of p) { /* rings may cross the date line: unroll them, then draw them once on each side */ let q = null; const R = ring(r).map(([lo, la]) => { if (q !== null) { while (lo - q > 180) lo -= 360; while (lo - q < -180) lo += 360; } q = lo; return [lo, la]; }); if (Math.abs(R[R.length - 1][0] - R[0][0]) > 300) R.push([R[R.length - 1][0], -90], [R[0][0], -90]); for (const s of [-360, 0, 360]) { R.forEach(([lo, la], i) => ctx[i ? "lineTo" : "moveTo"]((lo + s + 180) / 360 * w, (90 - la) / 180 * h)); ctx.closePath(); } } ctx.fill("evenodd"); }
let _earth = null;
function earthMaps() {
  if (_earth) return _earth;
  const w = 4096, h = 2048, cv = (a = w, b = h) => { const c = document.createElement("canvas"); c.width = a; c.height = b; return c; }, m = cv(), mx = m.getContext("2d", { willReadFrequently: true }); mx.fillStyle = "#fff"; landPath(mx, w, h);
  const bl = cv(), bx2 = bl.getContext("2d", { willReadFrequently: true }); bx2.filter = "blur(14px)"; bx2.drawImage(m, 0, 0); const M = mx.getImageData(0, 0, w, h).data, B = bx2.getImageData(0, 0, w, h).data;
  const c = cv(), x = c.getContext("2d"), I = x.createImageData(w, h), D = I.data, rc = cv(), rx = rc.getContext("2d"), RI = rx.createImageData(w, h), bc = cv(), bbx = bc.getContext("2d"), BI = bbx.createImageData(w, h);
  const dry = [[10, 23, 30, 9, 1.3], [47, 24, 12, 9, 1.2], [60, 34, 14, 7, 1], [70, 43, 18, 6, .9], [100, 42, 14, 5, 1], [134, -25, 15, 8, 1.15], [-110, 33, 9, 8, .9], [21, -24, 7, 6, .9], [-69, -24, 4, 9, .9], [-68, -42, 4, 7, .7], [45, 6, 6, 5, .6], [73, 27, 5, 4, .8]];
  const [jungle, green, sand, taiga, ice, deep, shal] = ["#1f5a24", "#4a7a34", "#d9b676", "#3c5c3a", "#f2f7fb", "#08295c", "#1f86a8"].map(rgb), mx3 = (a, b, k) => [lerp(a[0], b[0], k), lerp(a[1], b[1], k), lerp(a[2], b[2], k)];
  for (let j = 0; j < h; j++) { const la = 90 - (j + .5) / h * 180, al = Math.abs(la); for (let i = 0; i < w; i++) {
    const o = (j * w + i) * 4, lo = (i + .5) / w * 360 - 180, n = fbm(i * .012, j * .012, 4), f = noise2(i * .19, j * .19), k = M[o + 3] / 255, sh = B[o + 3] / 255; let q;
    if (k > .02) { q = mx3(jungle, green, io((al - 8 + n * 12) / 22)); q = mx3(q, taiga, io((al - 46 + n * 10) / 14)); let d = 0; for (const [a, b, r, s, g] of dry) d += g * Math.exp(-(((lo - a) / r) ** 2 + ((la - b) / s) ** 2)); q = mx3(q, sand, clamp((d * 1.35 - .25) * (.65 + n))); q = mx3(q, ice, io((al - 64 + n * 14 + (la < -60 ? 20 : 0) + (lo > -58 && lo < -18 && la > 60 ? 14 : 0)) / 9)); const g = .8 + n * .32 + f * .1; q = q.map(v => v * g); }
    const z = mx3(deep, shal, clamp(sh * 1.7) * .85).map(v => v * (.92 + n * .16)); q = q ? mx3(z, q, k) : z; if (la > 78) q = mx3(q, ice, io((la - 78 - n * 6) / 5));
    D[o] = q[0]; D[o + 1] = q[1]; D[o + 2] = q[2]; D[o + 3] = 255; const r = k > .5 ? 235 : 105; RI.data[o] = RI.data[o + 1] = RI.data[o + 2] = r; RI.data[o + 3] = 255; const e = k * (60 + n * 190); BI.data[o] = BI.data[o + 1] = BI.data[o + 2] = e; BI.data[o + 3] = 255; } }
  x.putImageData(I, 0, 0); rx.putImageData(RI, 0, 0); bbx.putImageData(BI, 0, 0);
  const K = cv(2048, 1024), kx = K.getContext("2d"), KI = kx.createImageData(2048, 1024); for (let j = 0; j < 1024; j++) for (let i = 0; i < 2048; i++) { const e = Math.min(1, Math.min(i, 2047 - i) / 90), wob = (a) => { const u = a * .0062, v = j * .0105, dx = fbm(u * 2, v * 2, 3), dy = fbm(u * 2 + 9, v * 2 + 4, 3); return fbm(u * 2.2 + dx * 2.6, v * 3 + dy * 1.6, 6); }, n = e < 1 ? lerp((wob(i) + wob(i < 1024 ? i + 2048 : i - 2048)) / 2, wob(i), e) : wob(i), la = Math.abs(j / 512 - 1), a = clamp((n - .47 + .07 * Math.sin(la * 9 + 1.6)) * 5.2) * (1 - io((la - .66) / .2)); const o = (j * 2048 + i) * 4; KI.data[o] = KI.data[o + 1] = KI.data[o + 2] = 255; KI.data[o + 3] = a * 240; } kx.putImageData(KI, 0, 0);
  const tex = (q, srgb) => { const t = new THREE.CanvasTexture(q); if (srgb) t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; t.wrapS = THREE.RepeatWrapping; return t; };
  return _earth = { map: tex(c, 1), rough: tex(rc), bump: tex(bc), cloud: tex(K, 1) };
}
/* a globe of radius 1 with clouds */
function earthBall() { const T = earthMaps(), G = new THREE.Group(); G.add(new THREE.Mesh(new THREE.SphereGeometry(1, 160, 100), new THREE.MeshStandardMaterial({ map: T.map, roughnessMap: T.rough, roughness: 1, bumpMap: T.bump, bumpScale: 1.6, fog: false })), new THREE.Mesh(new THREE.SphereGeometry(1.012, 128, 96), new THREE.MeshStandardMaterial({ map: T.cloud, transparent: true, roughness: 1, depthWrite: false, emissive: "#ffffff", emissiveMap: T.cloud, emissiveIntensity: .38, fog: false }))); return G; }
let GLOBE = null;
function makeGlobe() {
  const S3 = new THREE.Scene(), G = earthBall(); S3.background = new THREE.Color("#02040b"); S3.add(G);
  const sun = V3(-.42, .34, .9).normalize(), glow = (r, side, f) => new THREE.Mesh(new THREE.SphereGeometry(r, 96, 64), new THREE.ShaderMaterial({ side, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { L: { value: sun } }, vertexShader: "varying vec3 N,P;void main(){N=normalize(mat3(modelMatrix)*normal);vec4 w=modelMatrix*vec4(position,1.);P=w.xyz;gl_Position=projectionMatrix*viewMatrix*w;}", fragmentShader: `uniform vec3 L;varying vec3 N,P;void main(){vec3 V=normalize(cameraPosition-P);float d=dot(normalize(N),V),s=clamp(dot(normalize(N),L)*.8+.45,0.,1.);${f}}` }));
  S3.add(glow(1.018, THREE.FrontSide, "float f=pow(1.-max(d,0.),3.);gl_FragColor=vec4(vec3(.3,.62,1.)*f*s*1.5,1.);"), glow(1.17, THREE.BackSide, "float f=pow(clamp(-d*2.05,0.,1.),2.6);gl_FragColor=vec4(vec3(.22,.5,1.)*f*s*1.1,1.);"));
  const L = new THREE.DirectionalLight("#fff4e2", 4.4); L.position.copy(sun).multiplyScalar(5); S3.add(L, new THREE.AmbientLight("#5a78b8", .32), starPoints(2600, 60));
  const pin = new THREE.Group(), pm = new THREE.MeshStandardMaterial({ color: "#ff4a3a", emissive: "#ff2a1a", emissiveIntensity: .5, roughness: .3 }); pin.add(new THREE.Mesh(new THREE.SphereGeometry(.028, 20, 14).translate(0, .075, 0), pm), new THREE.Mesh(new THREE.ConeGeometry(.02, .06, 18).rotateX(Math.PI).translate(0, .03, 0), pm)); G.add(pin);
  return { S: S3, G, pin };
}
/* k 0..1 through the scene. mode: spin (turns, stays far), zoom (dives to the spot), away (from the spot out into space), pin (a pin drops on the spot) */
function globeFrame(R3, cam, sc, k, t) {
  if (!GLOBE) GLOBE = makeGlobe(); const [la, lo] = sc.at || [12, 60], g = GLOBE, m = sc.globe || "spin", u = m === "away" ? 1 - k : k, near2 = m === "zoom" || m === "away", LA = la * Math.PI / 180, face = -Math.PI / 2 - lo * Math.PI / 180;
  g.G.rotation.y = m === "spin" ? face - 1.1 + k * 2.2 : face - .9 * Math.pow(1 - u, 1.7) * (near2 ? 1 : .5);
  const d = 1 + Math.exp(near2 ? lerp(Math.log(4.1), Math.log(.06), Math.pow(u, 1.5)) : m === "pin" ? lerp(Math.log(3.9), Math.log(2.3), io(k)) : Math.log(4.0 - .5 * k)), e = near2 ? 1 : m === "pin" ? io(k * 1.6) * .8 : .25;
  cam.fov = 36; cam.near = .004; cam.position.set(0, Math.sin(LA * e) * d + (near2 ? (1 - u) * .2 : 0), Math.cos(LA * e) * d); cam.up.set(0, 1, 0); cam.lookAt(0, near2 ? Math.sin(LA) * .9 * u : 0, near2 ? Math.cos(LA) * .9 * u : 0); cam.updateProjectionMatrix();
  g.pin.visible = m === "pin"; if (m === "pin") { const p = V3(Math.cos(LA) * Math.cos(lo * Math.PI / 180), Math.sin(LA), -Math.cos(LA) * Math.sin(lo * Math.PI / 180)), q = clamp((k - .3) / .15); g.pin.visible = q > 0; g.pin.position.copy(p).multiplyScalar(1 + .5 * (1 - outBack(q))); g.pin.quaternion.setFromUnitVectors(V3(0, 1, 0), p); g.pin.scale.setScalar(1.6); }
  R3.toneMappingExposure = 1.05; shoot(g.S);
}
