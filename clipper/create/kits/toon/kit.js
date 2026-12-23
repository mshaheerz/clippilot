/* Toon Story kit, part 5: the film. Python (toonstory.py) says who does what where, when the cue strikes ("hit") and how the
   camera cuts ("shots"); this file puts everybody in place, moves them, lights the set, films it and writes the words on it. */
"use strict";
const DOES = {
  stand: (g, k, a, o) => {},
  open: (g, k, a, o) => o.open?.(outCubic(a / 1.1)),
  close: (g, k, a, o) => o.open?.(1 - inCubic(a / .5)),
  shake: (g, k, a, o) => { g.rotation.z += Math.sin(a * 41) * .035 * k; g.position.x += Math.sin(a * 53) * .02 * k; },
  glow: (g, k, a, o) => { o.shine = k * (.8 + .2 * Math.sin(a * 5)); },
  flicker: (g, k, a, o) => { o.dim = noise1(a * 13, 5) > .45 ? 1 : .08; },
  appear: (g, k, a, o) => { g.scale.multiplyScalar(Math.max(.001, outBack(a / .5))); o.shine = Math.exp(-a * 2.2); },
  vanish: (g, k, a, o) => { g.scale.multiplyScalar(Math.max(.001, 1 - inCubic(a / .4))); o.shine = a < .4 ? a * 2.5 : Math.exp(-(a - .4) * 4); },
  fall: (g, k, a, o) => { if (o.h > 1) { const q = clamp(a / .7); g.rotation.z += -1.5 * q * q * o.side; } else { const y = 2.2 * (1 - Math.min(1, a * a * 4.4)); g.position.y += Math.max(0, y) + (a > .48 ? .1 * Math.exp(-(a - .48) * 6) * Math.abs(Math.sin((a - .48) * 14)) : 0); g.rotation.z += (1 - clamp(a / .6)) * 3; } },
  drive: (g, k, a, o) => { g.position.y += Math.sin(a * 23) * .008; },
  burn: (g, k, a, o) => { o.fire = k; },
  float: (g, k, a, o) => { g.position.y += k * (.35 + .08 * Math.sin(a * 2)); g.rotation.y += Math.sin(a * .9) * .4; o.shine = .35 * k; },
  ring: (g, k, a, o) => { if (o.ring) o.ring(a, 1); else { const q = a % 1.6 < .9 ? 1 : 0; g.rotation.z += Math.sin(a * 60) * .05 * q; } },
  spin: (g, k, a, o) => { g.rotation.y += a * 2.4; },
  rise: (g, k, a, o) => { g.position.y -= (o.h + .1) * (1 - outCubic(a / 1.6)); },
};
const LIE = new Set(["sleep", "fall"]), LOW = new Set(["sit", "kneel", "hide", "crawl"]), SHOCK = new Set(["fall", "attack", "appear"]), REACHES = new Set(["open", "knock", "push", "give", "hug", "attack"]);
const G3 = { sets: new Map(), people: new Map(), things: new Map() };
let ren, stage, cam, hemi, backL, fillL, keyL, lamps, wet, flies, small, vig, FL = [];
const side = s => s === "left" ? -1 : s === "right" ? 1 : 0;

function boot() {
  const c = document.getElementById("gl"); ren = new T3.WebGLRenderer({ canvas: c, antialias: true, preserveDrawingBuffer: true }); ren.setSize(W, H, false); ren.shadowMap.enabled = true; ren.shadowMap.type = T3.PCFShadowMap; stage = new T3.Scene(); cam = new T3.PerspectiveCamera(40, W / H, .05, 120);
  hemi = new T3.HemisphereLight(0xffffff, 0x222222, 1); backL = new T3.DirectionalLight(0xffffff, 1); backL.position.set(3, 6, -5); fillL = new T3.DirectionalLight(0xffffff, .5); fillL.position.set(-2, 3, 6); keyL = new T3.SpotLight(0xffffff, 10, 0, .8, .6, 1.6); keyL.castShadow = true; keyL.shadow.mapSize.set(1024, 1024); keyL.shadow.bias = -.002; keyL.shadow.normalBias = .03; keyL.shadow.camera.near = .3; keyL.shadow.camera.far = 24;
  lamps = [0, 1].map(() => new T3.PointLight(0xffffff, 0, 0, 1.5)); stage.add(hemi, backL, fillL, keyL, keyL.target, ...lamps); stage.fog = new T3.FogExp2(0x223344, .04);
  const r = rnd(11), n = 900, p = new Float32Array(n * 6); wet = new T3.LineSegments(new T3.BufferGeometry(), new T3.LineBasicMaterial({ color: 0xbfd2ea, transparent: true, opacity: .42, fog: false })); wet.geometry.setAttribute("position", new T3.BufferAttribute(p, 3)); wet.userData.at = Array.from({ length: n }, () => [r() * 9 - 4.5, r() * 6, r() * 9 - 5, r()]); wet.frustumCulled = false; stage.add(wet);
  flies = Array.from({ length: 46 }, () => { const s = glow(0xffffff, .1, stage, .9); s.userData.at = [r() * 6 - 3, r() * 2.6 + .2, r() * 6 - 5, r()]; return s; });
  small = cv(270, 480, () => {}).getContext("2d"); vig = cv(W, H, g => { const a = g.createRadialGradient(W / 2, H * .47, H * .26, W / 2, H * .47, H * .7); a.addColorStop(0, "rgba(4,6,20,0)"); a.addColorStop(1, "rgba(4,6,20,1)"); g.fillStyle = a; g.fillRect(0, 0, W, H); const b = g.createLinearGradient(0, H * .68, 0, H); b.addColorStop(0, "rgba(4,6,20,0)"); b.addColorStop(1, "rgba(4,6,20,.55)"); g.fillStyle = b; g.fillRect(0, 0, W, H); });
}

/* ------------------------------------------------ who and what stands where */
const placeKey = sc => JSON.stringify([sc.place, sc.time || "night"]);
function setOf(sc) {
  const k = placeKey(sc); if (!G3.sets.has(k)) { const own = typeof sc.place === "object" ? sc.place : {}, name = own.like || sc.place, extra = {}; if (own.wall) extra.wall = [own.wall, shade(own.wall, -.35)]; if (own.floor) extra.floor = own.floor; if (own.ground) extra.ground = own.ground; const Z = makePlace(name, sc.time || "night", extra); Z.g.visible = false; stage.add(Z.g); G3.sets.set(k, Z); }
  return G3.sets.get(k);
}
function person(id, n) {
  const key = id + "#" + n; if (!G3.people.has(key)) { const c = { ...(S.cast[id] || { kind: "man" }) }; seedOf(key); if (n && !c.ghost) { const cols = ["teal", "orange", "green", "purple", "blue", "khaki", "pink", "yellow"]; if (!ANIMALS[c.kind] && !["police", "soldier", "ghost", "ghostman", "shadow"].includes(c.kind)) c.color = cols[(hash(id) + n) % cols.length]; c.size = (c.size || 1) * rr(.93, 1.05); } if (!c.size) delete c.size; for (const k in c) if (c[k] === undefined || c[k] === "") delete c[k]; if (c.size && PEOPLE[c.kind]?.size) c.size *= PEOPLE[c.kind].size; const P = ANIMALS[c.kind] ? makeAnimal(c) : makePerson(c); P.seed = hash(key) % 997; P.root.visible = false; stage.add(P.root); G3.people.set(key, P); }
  return G3.people.get(key);
}
function thing(o, slot) { const key = [o.name, o.label || "", o.size || "", o.color || "", slot].join("|"); if (!G3.things.has(key)) { const g = makeThing(o); g.visible = false; stage.add(g); G3.things.set(key, g); } return G3.things.get(key); }
const SPOT = { left: [-1.15, -.3], right: [1.15, -.3], center: [0, .2], back: [.15, -1.9], "back-left": [-1.35, -1.7], "back-right": [1.35, -1.7], far: [.9, -6.5], sky: [.6, -6] };
const LAND = new Set(["bus", "car", "rickshaw", "truck", "train", "bicycle", "boat"]);

function castScene(sc, i) {
  const Z = setOf(sc), room = Z.room, dur = sc.end - sc.start, hit = sc.hit, acts = sc.actors || [], C = sc._c = { first: i === 0, Z, room, dur, hit, A: [], O: [] }, seed = hash(sc.narration || "" + i);
  /* things first: people stand next to them */
  const free = room ? ["right", "left", "back"] : ["back-right", "back-left", "right", "left", "back"], used = new Set((sc.things || []).map(o => o.at)), held = new Set(acts.map(a => a.holds).filter(Boolean)); let table = null;
  (sc.things || []).forEach((o, j) => {
    if (held.has(o.name) && !o.at) return; const had = !o.at && !o.count && !o.label && !o.size && (Z.put || []).find(q => q[0] === o.name), n = had ? 1 : o.count || 1;
    for (let k = 0; k < n; k++) {
      const g = had ? had[1] : thing(o, i % 2 + "." + j + "." + k), u = g.userData, big = u.big || u.w > 1.5, small = !had && (HOLDS.has(o.name) || ["radio", "oldphone"].includes(o.name)); let x, z, y = 0, ry = 0, at = o.at;
      if (had) { x = g.position.x; z = g.position.z; y = g.position.y; ry = g.rotation.y; if (!u.home) u.home = [x, y, z, ry]; [x, y, z, ry] = u.home; }
      else {
        if (!at) { at = (sc.focus === o.name || !acts.length) && !big ? "center" : big ? "back" : free.find(q => !used.has(q)) || "back"; used.add(at); } [x, z] = SPOT[at] || SPOT.right; ry = -x * .22; const user = !o.at && acts.find(a => a.with === o.name && [a.do, a.then].some(b => ["sit", "sleep", "ride"].includes(b))); if (user) { x = acts.length > 1 ? -.5 : 0; z = .1; ry = 0; }
        if (big && !room && !user) { x *= at === "left" || at === "right" ? 1.7 : 1; z = Math.min(z, at === "far" ? -7 : at === "center" ? -1.4 : -1.7) - u.d / 2 - (at.startsWith("back") ? .3 : 0); if (LAND.has(o.name) && at === "back") x = .75; ry *= .6; }
        if (room) { x = clamp(x, -1.75 + u.w / 2 * .7, 1.75 - u.w / 2 * .7); z = at === "far" ? Z.back + u.d / 2 + .1 : clamp(z, Z.back + u.d / 2 + .08, .4); if (["door", "window", "mirror", "clock", "cupboard", "shelf", "gate"].includes(o.name)) z = Z.back + u.d / 2 + .06, ry = 0; if (at === "sky") y = 1.7; } else if (at === "sky") y = 3.6;
        if (u.floats && Z.p.water !== undefined && !Z.p.planks) z = Math.min(z, Z.p.water - 1.1), y = -.1; if (n > 1) { const c = k - (n - 1) / 2; x += c * Math.max(.35, u.w * .95) * (at === "center" || at === "back" ? 1 : .7); z -= Math.abs(c) * .25 + (k % 2) * .3; }
        if (small && at !== "sky") { if (table) { y = table[1]; x = table[0] + (j % 3 - 1) * .3; z = table[2] + .1; } else if (!["float", "fall"].includes(o.do) && (at === "center" || sc.focus === o.name || !acts.length)) { const st = thing({ name: room ? "table" : "crate" }, "stand" + i % 2), h = room ? .66 : .5; C.O.push({ g: st, x, y: 0, z, ry: ry * .5, o: { name: "crate", do: "stand" }, side: 1, stand: 1 }); y = h; } y -= u.low; if (u.hold === "card" && o.do !== "fall") { ry += .001; } }
        if (u.top) table = [x, u.top, z];
      }
      C.O.push({ g, x, y, z, ry, o, side: x > 0 ? -1 : 1, had: !!had, k });
    }
  });
  const find = w => C.O.find(q => q.o.name === w && !q.stand);
  /* people: in a row in front, or at the place they were given */
  const row = acts.filter(a => !a.at || a.at === "center"), slots = { 1: [0], 2: [-.52, .52], 3: [-.86, 0, .86], 4: [-1, -.35, .35, 1] }[Math.min(4, row.length)] || [0]; const front = C.O.some(q => !q.stand && q.x > .3 && q.z > -1) ? -.28 : C.O.some(q => !q.stand && q.x < -.3 && q.z > -1) ? .28 : 0;
  acts.forEach((a, j) => {
    const r = row.indexOf(a), sp = SPOT[a.at]; let x = r >= 0 ? slots[Math.min(r, slots.length - 1)] + (row.length < 3 ? front : 0) : sp[0] * (a.at === "far" ? .6 : .9), z = r >= 0 ? .75 - (row.length > 2 && r % 2 ? .4 : 0) : a.at === "far" ? -5 : a.at === "sky" ? -3 : sp[1] + (a.at.startsWith("back") ? -.2 : .5), y = a.at === "sky" ? 2.2 : 0, P = person(a.id, 0); if (room) z = Math.max(z, Z.back + .5); if (!P.person && row.length > 1) x *= Math.max(1.15, Math.min(1.7, P.w));
    for (let k = 0; k < (a.count || 1); k++) { const c = k ? (k % 2 ? 1 : -1) * Math.ceil(k / 2) : 0; C.A.push({ P: k ? person(a.id, k) : P, a, j, k, x: x + c * (acts.length > 1 ? .4 : .62) * P.size, z: z - Math.abs(c) * (acts.length > 1 ? .75 : .35) - (k % 3) * .12, y, do: a.do || (P.person ? "stand" : "stand"), then: a.then, sp: sc.speaker === a.id && !k }); }
  });
  C.A.forEach(q => {
    const { P, a } = q, mate = a.with && C.A.find(b => b !== q && b.a.id === a.with && !b.k), o = a.with && !mate && find(a.with); q.near = 0;
    const lag = mate && q.do === "run" && mate.do === "run" ? .9 : 0; if (mate) q.near = Math.sign(mate.x - q.x) || 1; else if (!a.with && C.A.length > 1 && !q.k) { const b = C.A.find(b => b !== q && !b.k); if (b) q.near = Math.sign(b.x - q.x) || 1; }
    if (o) {
      const u = o.g.userData, w = u.w / 2, on = ["sit", "sleep", "ride"].includes(q.do) || ["sit", "sleep", "ride"].includes(q.then); q.near = Math.sign(o.x - q.x) || 1;
      if (on && u.seat) { q.on = o; q.x = o.x; q.z = o.z + (q.do === "ride" || o.o.name === "boat" ? 0 : .1); q.y0 = o.y; q.seat = u.seat; }
      else { q.x = o.x - q.near * (["knock", "open"].includes(q.do) || ["knock", "open"].includes(q.then) ? Math.min(w, .45) * .4 + .34 : w + .42); q.z = Math.max(q.z > .3 && o.z > -1.2 ? o.z + .25 : -99, o.z + u.d / 2 + .28); if (Z.p.water !== undefined && !Z.p.planks) q.z = Math.max(q.z, Z.p.water + .3); if (room) q.x = clamp(q.x, -1.8, 1.8); q.by = o; }
    } else if (["sit", "sleep"].includes(q.do) || ["sit", "sleep"].includes(q.then)) {
      const s = C.O.find(b => b.g.userData.seat && !b.taken && !b.stand) || (Z.put || []).map(b => ({ g: b[1], x: b[1].position.x, z: b[1].position.z, y: 0 })).find(b => b.g.userData.seat && Math.abs(b.x) < 2 && b.z > -2.6); if (s && !s.taken) { s.taken = 1; q.x = s.x; q.z = s.z + .1; q.seat = s.g.userData.seat; } else if (Z.rides) { const l = q.j % 2 ? -1 : 1; q.x = l * .98; q.z = -.85 - Math.floor(q.j / 2) * 1.05; q.seat = .5; } }
    if (Z.rides && !q.seat) q.x = clamp(q.x, -.42, .42), q.z -= q.j * .7;
    const f = a.face; q.yaw = f === "left" ? -1.15 : f === "right" ? 1.15 : f === "away" ? PI : f === "camera" ? 0 : q.near ? q.near * (P.person ? .62 : 1) : P.person ? ((P.seed % 5) - 2) * .06 : .85 * (P.seed % 2 ? 1 : -1); if (q.seat && !f) q.yaw *= .4; if (o && ["knock", "open"].includes(q.do)) q.yaw = q.near * .8;
    /* the way of a walk */
    const way = (act, end) => { const s = f === "left" ? -1 : f === "right" ? 1 : 0, back = f === "away"; if (q.on) return [o.x > 0 ? -1 : 1, 0]; if (s) return [s, 0]; if (back) return [0, -1]; if (mate && !end && !GOES[mate.a.do]) return [q.near, 0]; if (o && !end) return [q.near * .5, .2]; if (end && mate && act === "run" && mate.a.then !== "run" && mate.a.do !== "run") return [-q.near, .15]; if (end && mate && act !== "run") return [q.near * .4, .05]; return [0, 1]; };
    const most = (w, end) => room ? w[0] ? 1.2 : end ? .9 : 1.5 : w[0] ? 3 : end ? 2 : 6; if (GOES[q.do]) { const T = q.then && !GOES[q.then] ? hit : dur, w = way(q.do), v = GOES[q.do] * (P.person ? P.size : 1.2); q.w1 = { w, T, L: Math.min(v * T, most(w)) }; if (!w[0] && w[1] > 0 && !room) { const wall = Math.max(-9, ...(Z.put || []).filter(b => Math.abs(b[1].position.x - q.x) < b[1].userData.w / 2 + .5).map(b => b[1].position.z + b[1].userData.d / 2 + .5)), z0 = Math.max(wall, q.z - q.w1.L); if (C.A.every(b => GOES[b.do])) q.z = clamp(z0 + q.w1.L, q.z, 2.6); q.w1.L = Math.max(.1, q.z - z0); } if (Math.abs(w[0]) > .4 && !f && !q.on) q.yaw1 = Math.sign(w[0]) * 1.1; if (!w[0] && w[1] > 0) q.yaw1 = 0; } if (q.then && GOES[q.then]) { const w = way(q.then, 1), v = GOES[q.then] * 1.1; q.w2 = { w, v, L: most(w, 1) }; q.yaw2 = Math.abs(w[0]) > .3 ? Math.sign(w[0]) * 1.1 : 0; } q.z -= lag;
  });
  C.O.forEach(q => { const L = LAND.has(q.o.name); if (q.o.do === "drive") q.w1 = { L: L ? 15 : 3, T: q.o.then && q.o.then !== "drive" ? Math.max(1.2, hit) : dur }; if (q.o.then === "drive") q.w2 = 1; });
}
/* where somebody is at lt */
function spot(q, lt, hit) {
  let x = q.x, z = q.z, yaw = q.yaw; if (q.w1) { const k = 1 - clamp(lt / q.w1.T); x -= q.w1.w[0] * q.w1.L * k; z -= q.w1.w[1] * q.w1.L * k; if (q.yaw1 !== undefined) yaw = lerp(q.yaw1, q.yaw, smooth(q.w1.T - .1, q.w1.T + .3, q.w1.T >= q.dur ? 0 : lt)); } if (q.w2 && lt > hit) { const a = lt - hit, d = Math.min(q.w2.L, q.w2.v * (a < .5 ? a * a : a - .25)); x += q.w2.w[0] * d; z += q.w2.w[1] * d; yaw = lerp(yaw, q.yaw2, smooth(0, .3, a)); }
  return [x, z, yaw];
}
function poseOf(q, sc, lt, t) {
  const C = sc._c, mk = (act, a) => { const p = { ...REST }; (ACTS[act] || ACTS.stand)(p, a, { t, near: q.near, seat: q.seat, seed: q.P.seed, way: 0 }); return p; }; let p = mk(q.do, lt + (sc._pre || 0) + (q.k ? q.P.seed % 7 * .13 : 0)); const k = q.then ? smooth(C.hit, C.hit + .3, lt) : 0;
  if (k > 0) { const b = mk(q.then, lt - C.hit); if (b.alpha < 1 || p.alpha < 1) b.alpha = k < 1 ? Math.min(p.alpha, lerp(p.alpha, b.alpha, k)) : b.alpha; const m = {}; for (const n in REST) m[n] = lerp(p[n], b[n], k); m.both = k > .5 ? b.both : p.both; m.talks = k > .5 ? b.talks : p.talks; m.ear = k > .5 ? b.ear : p.ear; m.alpha = q.then === "appear" || q.then === "vanish" || q.do === "appear" ? b.alpha : m.alpha; p = m; }
  if (q.then === "appear" && lt < C.hit) p.alpha = 0; if (q.then === "rise" && lt < C.hit) p.y = -3; if (q.do === "vanish" && q.then === "appear" && lt >= C.hit) p.alpha = Math.min(1, (lt - C.hit) / .8);
  const f = FEEL[q.a.feel || (q.j === 0 || !q.a.do ? sc.feel : "") || ""] || {}, fk = q.then || sc.cue ? .25 + .75 * smooth(C.hit - .1, C.hit + .25, lt) : 1; for (const n in f) if (Math.abs(p[n]) < .05) p[n] = f[n] * fk;
  if (q.a.holds && ["look", "think", "whisper", "scared", "hide", "cry", "pray", "freeze"].includes(k > .5 ? q.then : q.do)) { p.rhx = .3; p.rhy = .24; p.rhz = .24; } const e = sc.envelope, voice = e ? e.values[Math.round(lt * e.hz)] || 0 : lt < (sc.speech_end || 9) ? Math.abs(Math.sin(lt * 11)) * .6 : 0; if (q.sp || p.talks && !sc.speaker) p.mouth = Math.max(p.mouth, voice * .95); return p;
}
/* its box for the camera */
function boxOf(q, lt, hit) { const [x, z] = spot(q, lt, hit), k = q.then ? smooth(hit, hit + .4, lt) : 0, P = q.P, y = q.y + (q.y0 || 0), high = a => P.person ? (LIE.has(a) ? .55 : LOW.has(a) ? P.h * .8 : a === "float" || a === "fly" ? P.h + .3 : a === "jump" ? P.h + .32 : a === "cheer" || a === "wave" ? P.h + .15 : P.h) + (q.seat && a !== "stand" ? Math.max(0, q.seat - .17) : 0) : P.h + (P.o.bird && (P.o.bat || a === "fly" || a === "run") ? 1.4 : 0), wide = a => LIE.has(a) && P.person ? 1.6 : P.w; const n = P.person ? 0 : (P.o.l || 0) * .5 + (P.o.r || 0) * .6, w = spot(q, lt, hit)[2]; return { x, z, y, hx: Math.sin(w) * n, hz: Math.cos(w) * n, h: lerp(high(q.do), high(q.then || q.do), k), w: lerp(wide(q.do), wide(q.then || q.do), k), head: y + (LIE.has(k > .5 ? q.then : q.do) ? .3 : P.headY + (q.seat ? q.seat - .44 : LOW.has(k > .5 ? q.then : q.do) ? -.2 : 0) + (P.o.bird && !P.person && (P.o.bat || q.do === "fly") ? 1.4 : 0)) }; }
const boxThing = (q, lt) => { const u = q.g.userData, z = q.z - (q.w1 ? q.w1.L * Math.pow(1 - clamp(lt / q.w1.T), 1.6) * .3 : 0); return { x: q.x, z, y: q.y + u.low, h: u.h - u.low, w: Math.min(u.w, 4), head: q.y + (u.h + u.low) / 2 }; };

/* ------------------------------------------------ the camera: where it has to stand so that everybody fits */
function film(sc, lt, t) {
  const C = sc._c, sh = sc.shots, n = Math.max(0, sh.findLastIndex(s => lt >= s.t - 1e-6)), s = sh[n], len = (sh[n + 1]?.t ?? C.dur) - s.t, u = clamp((lt - s.t) / len), room = C.room, fov = room ? 50 : 42, th = Math.tan(fov * PI / 360), tw = th * W / H, E = ease(u) * .5 + u * .5;
  const A = C.A.filter(q => q.k < 3 && q.a.at !== "far"), who = A.find(q => q.j === (s.who || 0) && !q.k) || A[0], O = C.O.filter(q => !q.stand && q.o.at !== "far" && q.o.at !== "sky"), foc = s.on && C.O.find(q => q.o.name === s.on && !q.stand), hand = s.on && !foc && C.A.find(q => q.a.holds === s.on); let B, pad = 1.26, cy, frame = s.frame;
  if (!A.length && ["close", "face"].includes(frame)) frame = "mid"; if (frame === "detail" && !foc && !hand) frame = "close";
  if (frame === "detail") { B = foc ? [boxThing(foc, lt)] : [{ ...boxOf(hand, lt, C.hit) }]; if (!foc) { const w = hand.P.hold[1].children.find(c => c.visible) || hand.P.hold[1]; w.updateWorldMatrix(true, false); const v = V3().setFromMatrixPosition(w.matrixWorld); B = [{ x: v.x, z: v.z, y: v.y - .3, h: .6, w: .6, head: v.y }]; } pad = foc ? 1.7 : 1.1; if (foc && B[0].h < .5) { B[0].y -= (.5 - B[0].h) / 2; B[0].h = .5; } }
  else if (frame === "close" || frame === "face") { const b = boxOf(who, lt, C.hit), r = who.P.person ? .42 * who.P.size : clamp(who.P.h * .4, .2, .5), k = frame === "face" ? 1 : 1.45; B = [{ x: b.x + b.hx, z: b.z + b.hz, y: b.head - r * k, h: r * 2 * k, w: r * 2 * (frame === "face" ? 1 : 1.25), head: b.head }]; pad = 1.02; }
  else { B = A.filter(q => frame === "wide" || !(q.y > 1)).map(q => boxOf(q, lt, C.hit)); const near = [...new Set([...A.map(q => q.by || q.on), ...O.filter(q => (q.o.do !== "stand" || q.o.then) && q.z > -4)])].filter(Boolean); (frame === "wide" || !A.length ? O : near).forEach(q => { const b = boxThing(q, lt); if (A.length && b.h > 2.4) b.h = 2.4; B.push(b); }); if (frame === "wide") pad = 1.34; if (frame === "mid" && A.length) B.forEach(b => { if (b.h > 1.2) { b.h -= .32; b.y += .32; } }); }
  if (!B.length) B = [{ x: 0, z: -1.5, y: 0, h: 2.4, w: 2.2 }];
  let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9, z = -1e9; for (const b of B) { x0 = Math.min(x0, b.x - b.w / 2); x1 = Math.max(x1, b.x + b.w / 2); y0 = Math.min(y0, b.y); y1 = Math.max(y1, b.y + b.h); z = Math.max(z, b.z); } const cx = (x0 + x1) / 2; cy = (y0 + y1) / 2; let d = 0; for (const b of B) d = Math.max(d, (Math.abs(b.x - cx) + b.w / 2) * pad / tw + b.z - z, (y1 - y0) / 2 * pad * 1.12 / th + b.z - z);
  if (frame === "wide") d = Math.max(d, room ? 3.6 : 5); const mv = s.move, q = { push: lerp(1.13, .97, E), pull: lerp(.97, 1.13, E) }[mv] ?? 1.04; let az = (s.side || 1) * ({ close: .22, face: .1, detail: .12, wide: .1 }[frame] ?? .17), el = { low: -.16, high: .52, wide: .13, detail: .3, close: .03, face: .02 }[frame] ?? .07; if (mv === "left" || mv === "right") az += (mv === "left" ? -1 : 1) * lerp(-.14, .14, E); if (mv === "up") el += lerp(-.07, .06, E); if (who && Math.abs(who.yaw) > .9 && frame !== "wide" && who.yaw < 3) az += Math.sign(who.yaw) * .28; if (room) az *= .7; d *= q;
  const big = sc.caption ? C.first ? 1 : 1 - smooth(3.2, 4, lt) : 0; if (frame !== "wide") d *= 1 + .2 * big; const sk = hits(sc, lt), hx = (noise1(t * .7, 1) - .5) * .05, hy = (noise1(t * .8, 2) - .5) * .05, T = V3(cx, cy - th * d * (frame === "wide" ? -.02 : lerp(.09, -.1, big)), z); cam.position.set(cx + Math.sin(az) * Math.cos(el) * d + hx, Math.max(["grass", "paddy"].includes(C.Z.p.ground) && !room ? .42 : .14, T.y + Math.sin(el) * d + hy), z + Math.cos(az) * Math.cos(el) * d); if (room) { const X = C.Z.p.deep ? 1.5 : 2; cam.position.x = clamp(cam.position.x, -X, X); cam.position.y = Math.min(cam.position.y, 2.65); if (C.Z.rides) cam.position.x = clamp(cam.position.x, -.4, .4), cam.position.y = Math.min(cam.position.y, 2); }
  cam.position.x += Math.sin(lt * 71) * .035 * sk * Math.min(1, d / 4); cam.position.y += Math.cos(lt * 83) * .04 * sk * Math.min(1, d / 4); cam.fov = fov; cam.near = .05; cam.updateProjectionMatrix(); cam.lookAt(T); cam.rotateZ(Math.sin(t * .5) * .006 + (s.tilt || 0) * .07 * (s.side || 1)); return { s, u, d, focus: V3(cx, cy, z) };
}
function hits(sc, lt) { const C = sc._c, a = lt - C.hit; if (a < 0) return 0; const hard = C.A.some(q => SHOCK.has(q.then) && (q.then !== "appear" || sc.sting)) || C.O.some(q => ["fall", "close", "shake"].includes(q.o.then)) || sc.sting; return hard ? Math.exp(-a * 5) : 0; }

/* ------------------------------------------------ light */
function light(sc, lt, t, f) {
  const C = sc._c, Z = C.Z, T = Z.T, a = lt - C.hit, room = C.room; let on = 1, bright = room ? .92 : 1, bolt = 0; if (sc.light === "flicker" && a > -.3) on = noise1(t * 12, 4) > .4 ? 1 : .12; if (sc.light === "out" && a > 0) { on = a < .35 ? (Math.floor(a * 16) % 2 ? .7 : .05) : 0; bright *= .55; }
  if (sc.bolt !== undefined) { const b = lt - sc.bolt; bolt = b > 0 && b < .7 ? (b < .09 || b > .16 && b < .26 ? 1 : Math.exp(-(b - .26) * 6) * .5) : 0; }
  hemi.color.set(T.hemi[0]); hemi.groundColor.set(T.hemi[1]); hemi.intensity = T.hemi[2] * bright * (room ? (Z.p.dark ? .62 : T.moon ? .8 : .95) : Z.p.dark ? .92 : 1) + bolt * 2.6; backL.color.set(T.back[0]); backL.intensity = room ? .3 : T.back[1] + bolt * 3; fillL.color.set(T.fill[0]); fillL.intensity = (room ? (Z.p.dark ? .8 : 1.15) : T.fill[1]) * bright + bolt * .8;
  const L = Z.lampAt; keyL.color.set(room ? Z.p.cold ? "#e4f6ff" : "#ffe0b8" : L ? "#ffcf94" : T.key[0]); if (L) { keyL.position.set(L.x, L.y + (room ? .1 : 0), L.z + (room ? 2.3 : 1.1)); keyL.target.position.set(room ? 0 : .1, 0, room ? .1 : .8); keyL.angle = room ? 1.15 : .95; keyL.penumbra = .7; keyL.intensity = (room ? 7.5 : T.moon || sc.time === "storm" ? 17 : 7) * on; } else { keyL.position.set(f.focus.x - 3.2, 6, f.focus.z + 4.5); keyL.target.position.set(f.focus.x, .6, f.focus.z); keyL.angle = .5; keyL.penumbra = .8; keyL.intensity = T.key[1] * 1.5 * (sc.light === "out" ? Math.max(on, .3) : 1); }
  if (L && !room) { const far = Math.hypot(f.focus.x - L.x, f.focus.z - L.z); if (far > 2.4) { const k = clamp((far - 2.4) / 1.5); keyL.position.lerp(V3(f.focus.x - 2.2, 5.5, f.focus.z + 3.5), k); keyL.target.position.lerp(f.focus, k); keyL.color.lerp(new T3.Color(T.key[0]), k); } } if (Z.bulb) { Z.bulb.visible = on > .3; if (Z.halo) Z.halo.material.opacity = (room ? .7 : .85) * on; if (Z.cone) Z.cone.material.uniforms.k.value = on; }
  FL.sort((p, q) => q[2] - p[2]); lamps.forEach((l, i) => { const q = FL[i]; if (!q) { l.intensity = 0; return; } l.color.set(q[1]); l.position.copy(q[0]); l.intensity = q[2] * 1.6 * (T.moon || room || sc.time === "storm" ? 1 : .35); });
  const fog = sc.weather === "fog" ? 2.1 : 1; stage.fog.color.set(room ? "#141019" : T.fog[0]); stage.fog.density = room ? .012 : T.fog[1] * fog * (Z.p.dark ? 1.15 : 1); stage.background = room ? new T3.Color("#0b0912") : Z.sky; if (Z.sky) { const asp = 576 / 1024 / (W / H); Z.sky.offset.x = (1 - 1 / 1.08) / 2 + cam.position.x * .006; Z.sky.repeat.x = 1 / 1.08 / asp * .99; } Z.glass.forEach(g => g.material.color.setScalar(1 + bolt * 2)); return { on, bolt };
}
const _w = V3(); function lampOf(g, q = 1) { const l = g.userData.lamp; if (!l || q < .05) return; g.updateWorldMatrix(true, false); _w.set(0, (l.y || 0), (l.z || .2)).applyMatrix4(g.matrixWorld); FL.push([_w.clone(), l.c, l.i * q]); }

/* ------------------------------------------------ one frame */
let shown = [];
function world(sc, lt, t) {
  const C = sc._c, Z = C.Z; shown.forEach(g => g.visible = false); shown = [Z.g]; Z.g.visible = true; FL = []; Z.ticks.forEach(k => k(t)); (Z.put || []).forEach(([, g]) => { const u = g.userData, h = u.home; g.scale.setScalar(1); if (h) { g.position.set(h[0], h[1], h[2]); g.rotation.set(0, h[3], 0); } u.open?.(0); });
  (Z.put || []).forEach(([, g]) => lampOf(g, .9));
  C.O.forEach(q => {
    const g = q.g, u = g.userData, now = q.o.then && lt >= C.hit, D = now ? q.o.then : q.o.do, a = now ? lt - C.hit : lt + (sc._pre || 0), st = { h: u.h, side: q.side, open: u.open, ring: u.ring, dim: 1, shine: 0, fire: 0 }; g.visible = true; shown.push(g); g.position.set(q.x, q.y, q.z); g.rotation.set(0, q.ry, 0); g.scale.setScalar(1); if (u.tick && !q.had) u.tick(t);
    if (now && q.o.do === "open") u.open?.(1); if (q.o.then === "close" && !now) u.open?.(1); if (["appear", "rise"].includes(q.o.then) && !now) g.visible = false; if (q.o.do === "burn" && now) st.fire = 1; if (q.w1 && lt < q.w1.T) { const k = Math.pow(1 - clamp(lt / q.w1.T), 1.6); g.position.z -= q.w1.L * k; g.position.x += k * .6; } if (q.w2 && now) { const d = 4 * a * a + 1.2 * a; g.position.z += d; g.position.x += (q.x >= 0 ? .4 : -.4) * Math.min(3, d); if (g.position.z > cam.position.z - .3) g.visible = false; }
    if (u.floats) { g.position.y += Math.sin(t * 1.3) * .03; g.rotation.z += Math.sin(t * 1.1) * .03; } (DOES[D] || DOES.stand)(g, now ? smooth(0, .3, a) : 1, a, st); if (st.shine > .01) { const s = u.halo ||= glow(0xffd98a, Math.max(1, u.h * 1.9), g, 0); s.position.y = u.mid; s.material.opacity = .6 * st.shine; FL.push([V3(q.x, q.y + u.mid, q.z + .5), 0xffd98a, st.shine]); } else if (u.halo) u.halo.material.opacity = 0; if (st.fire) { const f = u.fire ||= (() => { const c = makeThing({ name: "campfire" }); c.scale.setScalar(Math.max(1, u.w * .9)); g.add(c); return c; })(); f.visible = true; f.position.set(0, u.h * .35, u.d * .3); f.userData.tick(t); FL.push([V3(q.x, q.y + u.h * .6, q.z + u.d / 2 + .5), 0xff9a4a, 1.8]); } else if (u.fire) u.fire.visible = false; if (g.visible) lampOf(g, st.dim); if (u.bulb) u.bulb.visible = st.dim > .3;
  });
  C.A.forEach(q => {
    const P = q.P, p = poseOf(q, sc, lt, t), now = q.then && lt >= C.hit, [x, z, yaw] = spot(q, lt, C.hit); q.dur = C.dur; p.yaw += yaw; if (q.y) p.y += q.y; if (q.y0) p.y += q.y0; shown.push(P.root); let X = x, zz = z; if (q.on && q.w1) { q.on.g.position.x = x; q.on.g.rotation.y = q.w1.w[0] < 0 ? PI : 0; }
    if (P.person) { applyPose(P, p, X, zz, t); P.root.position.y += q.do === "rise" || p.y > -1 ? 0 : 0; hold(q, p, sc, t); if (P.root.visible) P.hold.forEach(h => h.children.forEach(c => c.visible && lampOf(c))); } else poseAnimal(P, now ? q.then : q.do, now ? lt - C.hit : lt, { t, seed: P.seed }, X, zz, p);
  });
}
/* the thing in the hand */
function hold(q, p, sc, t) {
  const P = q.P, n = q.a.holds; P.hold.forEach(h => h.children.forEach(c => c.visible = false)); if (!n) return; const o = (sc.things || []).find(x => x.name === n) || { name: n }, key = n + "|" + (o.label || ""), had = (P.kept ||= {}); let g = had[key]; if (!g) { g = makeThing({ ...o, size: "", name: n }); const u = g.userData; if (u.h > .95 || u.w > .95) { u.fit = .8 / Math.max(u.h, u.w); } had[key] = g; P.hold[1].add(g); }
  g.visible = p.alpha > .3 && (n !== "receiver" || !!p.ear); g.scale.setScalar(g.userData.fit || 1); const h = g.userData.hold, both = p.both; if (p.ear) at(g, -.02, .07, .03, 0, -.5, .1); else if (h === "hang") at(g, 0, -g.userData.h * (g.userData.fit || 1) + .01, .02, -p.lean * .8, 0, -p.roll); else if (h === "card") at(g, both ? -.13 : -.02, .1, .07, both ? -.55 : -.12, both ? 0 : -q.yaw * .6, both ? 0 : .06); else if (n === "torch") at(g, 0, .02, .08, .1, 0, 0); else at(g, both ? -.17 : 0, HOLDS.has(n) ? .02 : 0, .06, both ? 0 : .15, 0, 0); if (g.userData.tick) g.userData.tick(t);
}
function weather(sc, t) {
  const w = sc.weather || (sc.time === "storm" ? "rain" : ""), rain = (w === "rain" || w === "storm") && !sc._c.room, bits = ["fireflies", "leaves", "snow"].includes(w) && !sc._c.room ? w : ""; wet.visible = rain;
  if (rain) { const p = wet.geometry.attributes.position, o = cam.position; wet.userData.at.forEach(([x, y, z, k], i) => { const q = 5.8 - ((y + t * (9 + k * 3)) % 6), X = o.x + x + q * .12, Z = o.z - 5 + z; p.setXYZ(i * 2, X, q, Z); p.setXYZ(i * 2 + 1, X + .035, q + .3, Z); }); p.needsUpdate = true; }
  flies.forEach((s, i) => { s.visible = !!bits; if (!bits) return; const [x, y, z, k] = s.userData.at, m = s.material; if (bits === "fireflies") { m.color.set(0xd8ff7a); m.opacity = .9 * Math.max(0, Math.sin(t * 1.6 + k * 40)); s.scale.setScalar(.13); s.position.set(cam.position.x + x + Math.sin(t * .6 + k * 9) * .5, y + Math.sin(t * .8 + k * 20) * .3, cam.position.z - 4.5 + z); } else { m.color.set(bits === "snow" ? 0xffffff : 0xd98a3a); m.opacity = .95; s.scale.setScalar(bits === "snow" ? .07 : .12); s.position.set(cam.position.x + x + Math.sin(t + k * 9) * .4, 3 - ((y + t * (.6 + k * .5)) % 3.1), cam.position.z - 4 + z); } });
}

/* ------------------------------------------------ the words */
function words(x, sc, lt, i) {
  if (sc.caption) {
    const a = clamp((lt + (sc._pre || 0)) / .35), out = i ? 1 - smooth(3.4, 3.8, lt) : 1; if (out > .01) { const L = layoutWords(x, sc.caption, 940, 2, i ? 112 : 128, 64, FONT_TOON, 700), lh = L.px * 1.1; x.save(); x.globalAlpha = out * clamp(a * 2); x.translate(W / 2, 235); x.scale(lerp(.8, 1, outBack(a)), lerp(.8, 1, outBack(a))); x.textBaseline = "middle"; x.textAlign = "left"; x.lineJoin = "round"; setFont(x, L.px, FONT_TOON, 700); L.lines.forEach((l, j) => { let X = -L.lw[j] / 2; l.forEach(w => { const Y = j * lh; x.strokeStyle = "#0b0a14"; x.lineWidth = 26; x.strokeText(w.w, X, Y + 5); x.fillStyle = w.em ? "#ffd23c" : "#ffffff"; x.fillText(w.w, X, Y); X += w.ww + L.sp; }); }); if (sc.sub) { setFont(x, 50, FONT_TOON, 700); x.textAlign = "center"; x.lineWidth = 14; const Y = L.lines.length * lh - 8; x.strokeText(sc.sub, 0, Y); x.fillStyle = "#cfe0ff"; x.fillText(sc.sub, 0, Y); } x.restore(); } }
  for (const q of sc._c.A) if (q.a.label && !q.k && lt < 2.6 && q.P.root.visible) { const b = boxOf(q, lt, sc._c.hit), v = V3(b.x, b.y + b.h + .16, b.z).project(cam); if (Math.abs(v.x) < .95 && v.y < .7 && v.z < 1) { setFont(x, 44, FONT_TOON, 700); x.textAlign = "center"; x.textBaseline = "middle"; const w = x.measureText(q.a.label).width + 44, X = clamp((v.x + 1) / 2 * W, w / 2 + 20, W - w / 2 - 20), Y = Math.max(sc.caption ? 480 : 180, (1 - v.y) / 2 * H - 20); x.save(); x.globalAlpha = Math.min(1, lt * 4 + .3, (2.6 - lt) * 3); x.fillStyle = "#ffd23c"; x.strokeStyle = "#0b0a14"; x.lineWidth = 8; x.beginPath(); x.roundRect(X - w / 2, Y - 34, w, 68, 16); x.stroke(); x.fill(); x.fillStyle = "#17141f"; x.fillText(q.a.label, X, Y + 4); x.restore(); } }
  drawCaption(x, captionAt(sc, lt), W / 2, 1490, { family: FONT_TOON, weight: 700, px: 92, minPx: 58, maxW: 940, fill: "#ffffff", active: "#ffd23c", stroke: "#0b0a14", strokeW: 22, futureAlpha: 1 });
}
setupKit({
  preroll: .5, accent: () => "#ffd23c",
  load: async spec => { spec.cast = spec.cast || {}; spec.models = spec.models || {}; try { await Promise.all([document.fonts.load('700 40px "Baloo Toon"', "മലയാളം"), document.fonts.load('700 40px "Baloo Toon"', "Story")]); } catch (e) { /* the system font does */ } if (!ren) boot(); for (const m of [G3.sets, G3.people, G3.things]) { m.forEach(v => stage.remove(v.g || v.root || v)); m.clear(); } shown = []; spec.scenes.forEach(s => { s.hit = s.hit ?? (s.end - s.start) * .45; s.shots = s.shots || [{ t: 0, frame: "mid", move: "push", side: 1 }]; }); },
  draw: (x, t) => {
    const { i, sc, lt } = sceneAt(t); if (!sc._c) castScene(sc, i); world(sc, lt, t); const f = film(sc, lt, t), l = light(sc, lt, t, f); weather(sc, t); ren.render(stage, cam);
    x.drawImage(ren.domElement, 0, 0); small.clearRect(0, 0, 270, 480); small.filter = "brightness(.72) contrast(1.9) blur(7px)"; small.drawImage(ren.domElement, 0, 0, 270, 480); small.filter = "none"; const night = sc._c.Z.T.moon || sc.time === "storm" || sc._c.room; x.globalCompositeOperation = "lighter"; x.globalAlpha = night ? .32 : .12; x.drawImage(small.canvas, 0, 0, W, H); x.globalCompositeOperation = "source-over"; x.globalAlpha = night ? .62 : .34; x.drawImage(vig, 0, 0); x.globalAlpha = 1;
    if (l.bolt > .4) { x.fillStyle = `rgba(214,228,255,${.28 * l.bolt})`; x.fillRect(0, 0, W, H); } const old = i && S.scenes[i - 1], cut = old && placeKey(old) !== placeKey(sc) && sc.trans !== "cut"; if (cut && lt < .16) { x.fillStyle = `rgba(3,3,10,${1 - lt / .16})`; x.fillRect(0, 0, W, H); }
    words(x, sc, lt, i);
  },
});
