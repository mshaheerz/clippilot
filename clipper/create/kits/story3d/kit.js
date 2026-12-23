/* 3D Story kit: acts out any story in one 3D world. The script (story3d.py) says who is where and does what;
   this file stages it: where everybody stands, how the action looks, where the camera is.
   scene: {place, time, weather, narration, words, hit, shots, arrive, title, sub, feel,
     actors: [{id, do, then, at, face, with, holds, into, count, feel}], things: [{name, do, at, size, count, label}]}
   spec.cast: {id: {kind, color, ...}}. Everything is a pure function of time. */
"use strict";
let R3, cam, world, lights, skyM, waterM, starsM, FXB, blank;
const POOL = new Map(), TH = new Map();
const G9 = V3(0, 0, 0);
const seg = (a, b, x) => io((x - a) / (b - a));
const wobble = (a, f = 14, d = 6) => a < 0 ? 0 : Math.exp(-d * a) * Math.sin(f * a);
const elastic = u => u <= 0 ? .0001 : u >= 1 ? 1 : 1 + Math.pow(2, -9 * u) * Math.sin((u * 9 - .75) * 2.094);

/* ------------------------------------------------ staging */
const RIDE = { boat: .5, snakeboat: .42, cart: 1.08, bicycle: .5, balloon: .5, tractor: 1.0, raft: .3 }, CLOSED = new Set(["car", "bus", "train", "plane", "rocket", "submarine", "helicopter", "truck", "ufo", "rickshaw", "ship"]);
const kindOf = id => { const c = (S.cast || {})[id]; return c ? { id, ...c } : { id, kind: PEOPLE[id] || ANIMALS[id] ? id : "man" }; };
const _kinds = new Map();
function kind(id, n = 0) { const key = id + "#" + n; if (!_kinds.has(key)) { const w = { ...kindOf(id) }; if (n) { w.id = key; if (PEOPLE[w.kind]) { if (!w.color) w.color = ["red", "teal", "orange", "purple", "green", "blue"][(n - 1) % 6]; delete w.skin; delete w.hair; } } const k = makeKind(w), s = k.s, b = s.size, M = bodyBox(s), slim = s.biped > .5 && s.tail < .5; _kinds.set(key, { ...k, h: (s.H[1] + s.hd[1] + .06 + (s.antler || 0) * .8 + (s.horn || 0) * .6 + (k.hat ? .12 : 0)) * b, l: (M[1] - M[0]) * b, cx: slim ? 0 : (M[0] + M[1]) / 2 * b, water: s.swim > .5, wings: s.wing > .3 }); } return _kinds.get(key); }
/* from where to where a body reaches, standing still: [back, front] */
function bodyBox(s) { const g = skin(pose(s, { ...st0().q, t: 0, phase: 0, hands: [null, null] }).A, .05, null), p = g.attributes.position; let a = 9, b = -9; for (let i = 0; i < p.count; i++) { const x = p.getX(i); a = Math.min(a, x); b = Math.max(b, x); } g.dispose(); return [a, b]; }
const scaled = (k, m) => m === 1 ? k : { ...k, s: { ...k.s, size: k.s.size * m }, h: k.h * m, l: k.l * m, cx: k.cx * m };
const WALK = { walk: 1.25, run: 3.1, chase: 3.1, fly: 2.3, swim: 1.3, sneak: .7, march: 1.2, ride: 2.2, push: .8, carry: 1.0, crawl: .6 };
const moving = d => WALK[d] || 0;
/* things that are not there yet until the story says so: "stand, then build" means build */
const COMING = new Set(["build", "appear", "rise", "drop"]), CLIMBED = /tree|palm|pole|ladder|tower|rock|mountain|pillar|building|house|wall/;
function thingSize(o, room) { const G = getThing(o.name, 0, "size"), u = G.userData, k = (u.k || 1) * ({ tiny: .4, small: .65, big: 1.6, huge: 2.6 }[o.size] || 1); let h = u.h * k, w = u.w * k, q = k; const top = room ? 3.4 : 99; if (h > top) { q *= top / h; w *= top / h; h = top; } return { k: q, h, w }; }
function getThing(name, n, tag) { const key = `${name}|${n}|${tag}`; if (!TH.has(key)) { const g = makeThing(name); g.visible = false; world.add(g); TH.set(key, g); } return TH.get(key); }

const paceOf = a => a.do === "chase" || a._hunt || a._hunted ? .8 : Math.sqrt(clamp(a._k.s.size, .4, 2.5));
function stage(spec) {
  planPlaces(spec.scenes); let prev = null;
  spec.scenes.forEach((sc, i) => {
    const Z = sc._z, room = Z.room, same = prev && prev._z === Z, old = prev ? prev._end : {}; sc._i = i;
    let off = 0; if (same) { off = prev._off + (prev._go || 0); const keep = (sc.actors || []).some(a => old[a.id] !== undefined); if (!keep && !room) off += i % 2 ? 5 : -5; if (Math.abs(off) > 13) off = 0; } if (room) off = 0; sc._off = off;
    /* nobody gets lost beside a giant: the small ones are drawn larger, as in a cartoon */
    const near = (sc.actors || []).filter(a => !/far|sky/.test(a.at || "")), magOf = id => { const h = kind(id).h, top = Math.max(0, ...near.filter(a => a.id !== id).map(a => kind(a.id).h)); if (top > 3.2 * h) return Math.min(3, top / 3.2 / h); const low = Math.max(1.2, Math.min(...near.map(a => kind(a.id).h))); return clamp(3 * low / kind(id).l, .72, 1); };
    const A = (sc.actors || []).map((a, j) => { const m = near.length > 1 ? magOf(a.id) : 1, k = scaled(kind(a.id), m), to = a.into ? scaled(kind(a.into), near.length > 1 ? clamp(Math.max(0, ...near.filter(q => q !== a).map(q => kind(q.id).h)) / 3.2 / kind(a.into).h, 1, 3) : 1) : null, d = a.do || (k.water ? "swim" : "stand"); return { ...a, do: d, _k: k, _into: to, _mag: m, _j: j, h: k.h, w: Math.max(.75, k.person ? (["fly", "swim"].includes(d) ? 1.8 : .85) * k.s.size : k.l * .92), actor: true }; });
    /* a room that has its own fire does not get a second one */
    let O = (sc.things || []).filter(o => !(room && (Z.p.put || []).some(q => q[0] === o.name) && !COMING.has(o.do) && !COMING.has(o.then) && !o.then && !(sc.actors || []).some(a => a.with === o.name))).map((o, j) => ({ ...o, do: o.do || "stand", _j: j, ...thingSize(o, room), actor: false }));
    const tall = Math.max(1.2, ...A.map(a => a.h)); O.forEach(o => { if (COMING.has(o.then) && ["stand", "glow", "shake", "spin"].includes(o.do)) { o.do = o.then; delete o.then; }
      /* what falls from the sky and bursts comes down across the sky and hits the ground */
      if (!room && (o.do === "fall" || o.do === "drop" || o.do === "fly") && (o.name === "meteor" || o.then === "explode" && /sky/.test(o.at || "")) || o.name === "meteor" && !room && !["space", "sky"].includes(Z.name) && ["explode", "drop"].includes(o.then || o.do)) { o.do = "impact"; delete o.then; o.at = /left/.test(o.at || "") ? "back-left" : "back-right"; o.k *= 1.5; o.h *= 1.5; o.w *= 1.5; }
      if (A.length && !/back|far|sky/.test(o.at || "") && o.w > tall * 3) { const q = tall * 3 / o.w; o.k *= q; o.h *= q; o.w *= q; } });
    /* riders sit on their mount and take no room of their own */
    const by = n => n && (A.find(q => q.id === n) || O.find(q => q.name === n));
    A.forEach(a => { a._with = by(a.with) || null; if (Z.p.afloat && !a._k.water && !["fly", "swim", "fall"].includes(a.do) && !a._with) { const b = O.find(o => RIDE[o.name] !== undefined || CLOSED.has(o.name)); if (b) { a._with = b; a._aboard = 1; } } if (a.do === "ride" && a._with) a._aboard = 1; if (a._aboard && a._with === a) a._aboard = 0; });
    /* "swim, then chase": both go the same way from the start, the hunter behind */
    A.forEach(a => { const p = a._with; if (!p || !p.actor || a._aboard || a.then !== "chase" && a.do !== "chase") return; a._behind = 1; if (a.do === "chase") return; a._hunt = 1; if (moving(p.do)) a.do = p.do; if (!moving(p.then)) { p.feel = "scared"; p.then = p._k.water ? "swim" : p.do === "fly" ? "fly" : "run"; } });
    /* climbing needs something to climb: a tall thing of the scene, or a tree */
    if (!room && !["space", "sky", "sea", "ocean"].includes(Z.name)) A.forEach(a => { if (a.do !== "climb" && a.then !== "climb" || a._aboard) return; let o = a._with && !a._with.actor ? a._with : O.find(q => CLIMBED.test(q.name) && q.h > 1.5 && !/far|sky/.test(q.at || "")); if (!o) { o = { name: Z.name === "jungle" ? "jungletree" : "tree", do: "stand", _j: O.length, actor: false }; Object.assign(o, thingSize(o, room)); O.push(o); } a._with = null; a._climbs = o; o._for = a; });
    A.forEach(a => { const p = a._with; if (p && p.actor && !p._with && !p.face && !a._aboard && a.do !== "chase") p._meet = a; }); const ridden = o => A.some(a => a._aboard && a._with === o);
    const free = [...A.filter(a => !a._aboard), ...O.filter(o => !o._for)], side = { left: -1, right: 1, center: 0 };
    free.forEach(e => { if (!e.at) { if (!e.actor && (e.h > 2.7 || e.w > 2.8) && A.length && !ridden(e)) e.at = "back"; else if (!e.actor && ["fly", "float"].includes(e.do) && A.length) e.at = "sky"; else if (["sun", "moon", "cloud", "star", "planet"].includes(e.name) && A.length) e.at = "sky"; } });
    let front = free.filter(e => !/back|far|sky/.test(e.at || "")); const rear = free.filter(e => !front.includes(e));
    if (front.length > 1) { const key = e => side[e.at] ?? (old[e.id || e.name] !== undefined ? clamp(old[e.id || e.name] - off - Z.cx, -.6, .6) : null), base = front.map((e, j) => [e, key(e) ?? (front.length === 2 ? (j ? .5 : -.5) : (j - (front.length - 1) / 2) * .5)]); base.sort((a, b) => a[1] - b[1]); front = base.map(b => b[0]); front.forEach(e => { if (e._with && front.includes(e._with) && front.length > 2) { front.splice(front.indexOf(e), 1); const q = front.indexOf(e._with); front.splice(e.at === "right" ? q + 1 : q, 0, e); } });
      front.filter(e => e._behind && front.includes(e._with)).forEach(e => { front.splice(front.indexOf(e), 1); const q = front.indexOf(e._with); front.splice(e._with.face === "left" ? q + 1 : q, 0, e); }); }
    while (front.length > 3 || front.length > 1 && front.reduce((s, e) => s + e.w, 0) > (room ? 3.6 : 5)) { const c = front.filter(e => !e.actor && !A.some(a => a._with === e) && !["roll"].includes(e.do)).sort((a, b) => b.w - a.w)[0] || (front.length > 3 ? front[front.length - 1] : null); if (!c) break; front.splice(front.indexOf(c), 1); c.at = "back"; rear.push(c); }
    const gap = .28, tot = front.reduce((s, e) => s + e.w, 0) + gap * (front.length - 1); let x = -tot / 2;
    front.forEach((e, j) => { e.x = front.length === 1 ? 0 : x + e.w / 2; e.z = front.length > 2 && j % 2 ? -.55 : 0; x += e.w + gap; });
    let nb = 0; rear.forEach(e => { const s = /left/.test(e.at) ? -1 : /right/.test(e.at) ? 1 : nb % 2 ? -1 : 1, lone = !front.length && rear.length === 1; nb++; const n = Math.floor((nb - 1) / 2);
      if (/sky/.test(e.at)) { e.x = s * (.7 + n) * (lone ? 0 : 1); e.z = -3 - n; e.y = Math.max(2.9, 2.2 + (room ? 1.4 : 1.8)); if (e.h > 2) e.z -= 3; if (["sun", "moon"].includes(e.name)) { e.x *= 5; e.z = -24; e.y = 9; e.k *= 2.6; } }
      else if (/far/.test(e.at)) { e.x = s * (2 + n * 4); e.z = -15 - n * 5; }
      else { e.x = room ? s * (1.3 + n) : s * (Math.min(1.1 + e.w * .28, 3.4) + n * 1.6); e.z = room ? Math.max(-2.7, -1.6 - e.w * .3) : -2.2 - e.w * .55 - n * 1.5; if (!room && e.h > 5) { e.z -= (e.h - 5) * .9; e.x *= 1.15; } if (e.do === "impact") { e.x = 1.6; e.z = -8; } } });
    const bed = room && (Z.p.put || []).find(q => q[0] === "bed"); if (bed) { const a = A.find(q => q.do === "sleep" && q._k.person && !q._aboard); if (a) { a._bed = { z: bed[2] + .3, top: makeThing("bed").userData.h * (makeThing("bed").userData.k || 1) * bed[3] * .56 }; a.x = bed[1]; a.z = -1; a.face = "right"; } }
    sc._A = A; sc._O = O; sc._hit = sc.hit ?? 1.5; const main = A.find(a => !a._aboard && !/back|far|sky/.test(a.at || "")) || A[0]; sc._main = main || O[0];
    /* how far the company travels in this scene */
    const dur = sc.end - sc.start, dirOf = a => a.face === "left" ? -1 : 1; let go = 0;
    A.forEach(a => { a._dir = dirOf(a); if (a._behind) a._dir = a._with.face === "left" ? -1 : 1; else if (a._with && !a._aboard && !a.face) a._dir = Math.sign(a._with.x - a.x) || 1; else if (a._meet && !moving(a.do)) a._dir = Math.sign(a._meet.x - a.x) || 1; }); A.forEach(a => { if (a._behind) { a._with._dir = a._dir; a._with._hunted = a; } });
    A.forEach(a => { if (a._aboard) return; const t1 = moving(a.do) && (!a._with || a._behind) ? (a.then ? sc._hit : dur) : 0, t2 = a.then && moving(a.then) && (!a._with || a._behind) ? dur - sc._hit : 0, sp = paceOf(a); const early = a.do === "chase" || a._hunted && !a._hunted._hunt, late = a._behind || a._hunted; let d = (t1 * moving(early ? "chase" : a.do) + t2 * moving(late ? "chase" : a.then)) * sp; const most = room ? (a === main ? 1.4 : .5) : 9; a._slow = d > most ? most / d : 1; if (a === main) go = d * a._slow * a._dir; });
    /* somebody who stands in the way is walked up to, not walked through */
    if (go && main && !main._with && !main._hunted && A.some(q => q !== main && !q._aboard && !moving(q.do) && !moving(q.then) && !/back|far|sky/.test(q.at || "") && (q.x - main.x) * main._dir > 0)) { const d = Math.min(Math.abs(go), 1.3); main._slow *= d / Math.abs(go); go = d * main._dir; main.x -= go; }
    /* the others keep up with the one the story is about; what stands behind is where the company gets to */
    if (!room) A.forEach(a => { if (a === main || a._behind || a._hunted || a._with || a._aboard || !moving(a.do) && !moving(a.then)) return; const d = ((a.then ? sc._hit : dur) * moving(a.do) + (a.then ? (dur - sc._hit) * moving(a.then) : 0)) * paceOf(a), most = Math.max(.6, a._dir * go + .5); a._slow = d > most ? most / d : 1; });
    if (go && !room) rear.forEach(o => { if (!o.actor && !/sky/.test(o.at) && o.do !== "impact") o.x += go * (COMING.has(o.do) ? sc._hit / dur : .5); });
    O.forEach(o => { if (!o._for) return; const a = o._for, d = a.face === "left" ? -1 : 1; o.x = a.x + (a.do !== "climb" ? sc._hit * moving(a.do) * paceOf(a) * a._slow * d : 0) + d * (a._k.person ? .3 : .42) * Math.max(.8, a._k.s.size); o.z = (a.z || 0) - .3; o._turn = 0; });
    sc._go = go; if (room) sc._go = 0; if (!room && Math.abs(sc._off + go) > 17) { sc._off = -Math.sign(go) * 6; }
    sc._x = Z.cx + sc._off; sc._end = {}; free.forEach(e => { sc._end[e.id || e.name] = sc._x + e.x + (e.actor && moving(e.do) ? go : 0); if (e.into) sc._end[e.into] = sc._end[e.id]; });
    if (go) O.forEach(o => { if (!o.z && o.at !== "back" && !A.some(a => a._with === o)) o.z = -.9; });
    A.forEach(a => { a._from = old[a.id]; });
    sc._glide = i > 0 && sc.arrive === "glide" && prev._z.out && Z.out && !same && Math.abs(LAY.row.indexOf(prev._z) - LAY.row.indexOf(Z)) === 1 && A.some(a => a._from !== undefined && !a._aboard) ? 1.5 : 0; if (sc._glide && A.some(a => a._mag > 1.2)) sc._glide = 0;
    prev = sc;
  });
}

/* ------------------------------------------------ what an action looks like */
const st0 = () => ({ dx: 0, dy: 0, dz: 0, ry: 0, rz: 0, rx: 0, k: 1, sq: 0, vis: 1, mv: 0, q: { move: 0, sit: 0, crouch: 0, bend: 0, pitch: 0, roll: 0, flap: 0, trunk: 0 }, hands: [null, null] });
function mixSt(a, b, k) { if (k <= 0) return a; if (k >= 1) return b; const o = { ...b, q: {}, hands: [0, 1].map(i => { const p = a.hands[i], q = b.hands[i]; if (!p && !q) return null; if (!p) return { p: q.p, k: q.k * k }; if (!q) return { p: p.p, k: p.k * (1 - k) }; return { k: lerp(p.k, q.k, k), p: (sh, hp) => { const u = p.p(sh, hp), v = q.p(sh, hp); return u.map((c, j) => lerp(c, v[j], k)); } }; }) }; for (const n of ["dx", "dy", "dz", "ry", "rz", "rx", "k", "sq", "vis", "mv"]) o[n] = lerp(a[n], b[n], k); for (const n in b.q) o.q[n] = lerp(a.q[n] || 0, b.q[n] || 0, k); return o; }
const arm = (x, y, z, k = 1) => ({ k, p: sh => [sh[0] + x, sh[1] + y, sh[2] + z] });
/* c: {t, lt: since the scene started, e: since the moment it happens (negative before), dur, k: kind, d: distance to the partner, near: the hand on the camera's side} */
const ACTS = {
  stand: c => { const s = st0(); s.q.roll = Math.sin(c.t * .9 + c.seed) * .05; s.q.pitch = Math.sin(c.t * .7 + c.seed * 2) * .05; if (c.k.water) s.dy = Math.sin(c.t * 1.7) * .08; return s; },
  walk: c => { const s = st0(); s.mv = 1; s.q.move = 1; return s; },
  run: c => { const s = st0(); s.mv = 1; s.q.move = 1.25; s.q.bend = c.k.person ? .22 : 0; s.dy = Math.abs(Math.sin(c.t * 9)) * .05; if (c.k.person) s.hands = [arm(.2 + .16 * Math.sin(c.t * 13), -.12 + .1 * Math.sin(c.t * 13), 0), arm(.2 - .16 * Math.sin(c.t * 13), -.12 - .1 * Math.sin(c.t * 13), 0)]; return s; },
  sneak: c => { const s = st0(); s.mv = 1; s.q.move = .8; s.q.crouch = .38; s.q.bend = c.k.person ? .4 : 0; if (c.k.person) s.hands = [arm(.32, -.05, 0), arm(.32, -.02, 0)]; return s; },
  crawl: c => { const s = st0(); s.mv = 1; s.q.move = 1; if (c.k.person) { s.q.crouch = .95; s.q.bend = 1.05; s.q.pitch = .6; s.hands = [arm(.2 + .15 * Math.sin(c.t * 5), -.4, 0), arm(.2 - .15 * Math.sin(c.t * 5), -.4, 0)]; } return s; },
  march: c => { const s = st0(); s.mv = 1; s.q.move = 1.15; return s; },
  chase: c => ACTS.run(c),
  swim: c => { const s = st0(); s.mv = 1; if (!c.k.water) { s.q.move = .9; if (c.k.person || c.k.s.biped > .5) { s.rz = -1.15; s.dy = .35; s.dx = -.8 * c.k.s.size * c.dir; s.flat = 1; s.hands = [0, 1].map(i => { const a = c.t * 4.5 + i * Math.PI; return arm(.1 + .18 * Math.sin(a), .42 + .1 * Math.cos(a), 0); }); } } s.dy += Math.sin(c.t * 2.1 + c.seed) * .1; return s; },
  fly: c => { const s = st0(); s.mv = 1; s.dy = 1.5 + Math.sin(c.t * 1.9 + c.seed) * .16; s.q.flap = 1; if (!c.k.wings) { s.rz = c.k.person ? -1.05 : 0; s.q.move = 0; if (c.k.person) { s.dx = -.8 * c.k.s.size * c.dir; s.dy -= .4; s.flat = 1; } if (c.k.person) s.hands = [arm(.0, .52, 0), arm(-.05, -.5, 0, .5)]; } else if (c.k.person) s.rz = -.35; return s; },
  sit: c => { const s = st0(); if (c.k.s.biped > .5) { s.q.crouch = 1; s.dy = -.02; s.q.bend = -.04; s.hands = [arm(.24, -.38, -.02), arm(.24, -.38, .02)]; } else s.q.sit = 1; return s; },
  kneel: c => { const s = st0(); s.q.crouch = .8; s.q.bend = .35; if (c.k.person) s.hands = [arm(.3, -.18, .12), arm(.3, -.18, -.12)]; s.q.pitch = -.25; return s; },
  pray: c => { const s = st0(); s.q.pitch = -.3; if (c.k.person) s.hands = [arm(.3, .02, .15), arm(.3, .02, -.15)]; return s; },
  sleep: c => { const s = st0(); s.sleep = 1; if (c.k.s.biped > .5) { s.rz = 1.5; s.dy = .16; s.dx = .75 * c.k.s.size; } else { s.q.crouch = .95; s.q.pitch = -.4; } s.k = 1 + Math.sin(c.t * 1.9) * .012; return s; },
  jump: c => { const s = st0(), T = .95, u = c.e < 0 ? (c.lt > .2 ? 0 : 0) : (c.e % T) / T, h = c.e < 0 ? 0 : Math.sin(clamp((u - .18) / .64) * Math.PI), pre = c.e < 0 ? seg(-.3, 0, c.e) : 1 - Math.abs(clamp((u - .82) / .18) - .5) * 2 * (u > .82 ? 1 : 0); s.dy = h * .85; s.q.crouch = h > .02 ? 0 : .35 * (c.e < 0 ? pre : 1); s.sq = h > .02 ? .06 : -.05; if (c.k.person) s.hands = [arm(.1, .1 + h * .42, 0), arm(.1, .1 + h * .42, 0)]; return s; },
  dance: c => { const s = st0(), b = c.t * 6.4 + c.seed; s.dy = Math.abs(Math.sin(b)) * .09; s.ry = Math.sin(b / 2) * .45; s.rz = Math.sin(b) * .06; s.q.move = .55; s.mv = 0; s.step = c.t * 1.6; s.q.roll = Math.sin(b) * .16; if (c.k.person || c.k.s.biped > .5) s.hands = [arm(.16, .3 + .18 * Math.sin(b), -.08), arm(.16, .3 - .18 * Math.sin(b), .08)]; return s; },
  wave: c => { const s = st0(); s.hands[c.near] = arm(.1, .4, (c.near ? 1 : -1) * (.27 + .13 * Math.sin(c.t * 10))); s.q.roll = Math.sin(c.t * 2.4) * .08; return s; },
  point: c => { const s = st0(), k = c.e < -.4 && c.lt < .6 ? seg(.15, .5, c.lt) : 1; s.hands[c.near] = arm(.5, .1 + Math.sin(c.t * 5) * .02, .05, k); s.q.pitch = .05; return s; },
  show: c => { const s = st0(), k = seg(.1, .5, c.lt); s.hands[c.near] = arm(.3, .1, (c.near ? 1 : -1) * .25, k); return s; },
  talk: c => { const s = st0(), g = Math.sin(c.t * 3.1 + c.seed), h = Math.sin(c.t * 2.3 + c.seed * 2); if (c.k.person) s.hands = [arm(.26, -.12 + .1 * h, -.06, .8), arm(.3, -.06 + .16 * g, .1, .9)]; s.q.pitch = Math.sin(c.t * 5.3) * .06; s.q.roll = g * .06; s.talk = 1; return s; },
  shout: c => { const s = ACTS.talk(c); s.talk = 1.6; s.q.pitch = .15; if (c.k.person) s.hands = [arm(.22, .22, -.05), arm(.22, .22, .05)]; s.q.bend = -.1; return s; },
  laugh: c => { const s = st0(); s.q.pitch = .22 + .08 * Math.sin(c.t * 14); s.q.bend = -.1; s.dy = Math.abs(Math.sin(c.t * 9)) * .025; if (c.k.person) s.hands = [arm(.14, -.3, .1), arm(.14, -.3, -.1)]; s.talk = 1; s.feel = "happy"; return s; },
  cheer: c => { const s = st0(), b = Math.abs(Math.sin(c.t * 7 + c.seed)); s.dy = b * .22; s.q.pitch = .14; if (c.k.person || c.k.s.biped > .5) s.hands = [arm(.06, .5 + .05 * b, -.12), arm(.06, .5 + .05 * b, .12)]; s.feel = "happy"; s.talk = .7; return s; },
  think: c => { const s = st0(); s.q.pitch = .1; s.q.roll = .14; if (c.k.person || c.k.s.biped > .5) { s.hands[c.near] = { k: 1, p: (sh, hp) => hp(.17, -.2, 0) }; s.hands[1 - c.near] = arm(.2, -.28, (c.near ? 1 : -1) * .2); } s.feel = "thinking"; return s; },
  sad: c => { const s = st0(); s.q.pitch = -.42; s.q.bend = c.k.person ? .24 : 0; s.q.crouch = .1; s.q.roll = Math.sin(c.t * 1.2) * .05; s.feel = "sad"; return s; },
  cry: c => { const s = ACTS.sad(c); s.dy = Math.abs(Math.sin(c.t * 11)) * .015; if (c.k.person) s.hands = [0, 1].map(i => ({ k: 1, p: (sh, hp) => hp(.2, 0, (i ? 1 : -1) * .08) })); s.tears = 1; return s; },
  scared: c => { const s = st0(); s.dx = Math.sin(c.t * 47) * .012; s.q.bend = c.k.person ? -.12 : 0; s.q.crouch = .22; if (c.k.person) s.hands = [arm(.24, .12, .06), arm(.24, .12, -.06)]; s.feel = "scared"; return s; },
  look: c => { const s = st0(); s.scan = 1; if (c.k.person) s.hands[c.near] = { k: 1, p: (sh, hp) => hp(.17, .12, (c.near ? 1 : -1) * .1) }; return s; },
  lookup: c => { const s = st0(); s.q.pitch = .5 * seg(.1, .7, c.lt); s.q.bend = c.k.person ? -.08 : 0; s.up = 1; return s; },
  read: c => { const s = st0(); s.q.pitch = -.3; if (c.k.person) s.hands = [arm(.32, -.1, .1), arm(.32, -.1, -.1)]; return s; },
  write: c => { const s = st0(); s.q.pitch = -.35; s.q.bend = .18; if (c.k.person) s.hands = [arm(.3, -.2, .1), arm(.34 + Math.sin(c.t * 11) * .03, -.2, -.02 + Math.sin(c.t * 3) * .07)]; return s; },
  eat: c => { const s = st0(), u = (c.t * .8 + c.seed) % 1, k = seg(.2, .5, u) * (1 - seg(.75, 1, u)); if (c.k.person || c.k.s.biped > .5) s.hands[c.near] = { k: 1, p: (sh, hp) => { const m = hp(.2, -.08, 0); return [lerp(sh[0] + .3, m[0], k), lerp(sh[1] - .2, m[1], k), lerp(sh[2], m[2], k)]; } }; else { s.q.pitch = -.75; s.q.trunk = Math.abs(Math.sin(c.t * 2)); } s.talk = .6; return s; },
  work: c => { const s = st0(), u = (c.t * 1.7 + c.seed) % 1, up = u < .62 ? io(u / .62) : 1 - Math.pow((u - .62) / .38, 2); if (c.k.person || c.k.s.biped > .5) { s.q.bend = .3; s.hands = [arm(.32, -.2, .1), arm(.36 - up * .12, -.18 + up * .62, -.02)]; } else s.q.pitch = -.4 + up * .3; s.beat = u; return s; },
  dig: c => { const s = ACTS.work(c); s.q.bend = .5; s.dust = 1; return s; },
  fight: c => { const s = st0(), T = .8, u = ((c.t + c.seed % 2 * .4) % T) / T, l = Math.sin(clamp(u / .45) * Math.PI); s.dx = l * .28 * c.dir; s.dy = l * .06; s.rz = -l * .08; if (c.k.person || c.k.s.biped > .5) s.hands = [arm(.22 + .3 * l, .06, .1), arm(.26, .1, -.05)]; if (c.hold) s.hands[c.near] = arm(.26 + .2 * l, .42 - .5 * l, 0); s.feel = "angry"; s.q.crouch = .15; s.clash = u; return s; },
  attack: c => { const s = st0(), l = c.e < 0 ? -.18 * seg(-.6, -.15, c.e) : c.e < .25 ? c.e / .25 : 1 - seg(.35, 1, c.e); s.dx = l * clamp(c.d - c.reach, .3, 1.8) * c.dir; s.dy = Math.max(0, l) * .12; if (c.k.person || c.k.s.biped > .5) s.hands[c.near] = arm(.2 + .3 * Math.max(0, l), .45 - .45 * Math.max(0, l), 0); else { s.rz = .12 * l; s.q.pitch = -.1 * l; } s.feel = "angry"; s.talk = c.e > -.5 && c.e < .8 ? 1 : 0; return s; },
  throw: c => { const s = st0(), w = c.e < 0 ? seg(-.7, -.12, c.e) : 1 - seg(0, .14, c.e); s.hands[c.near] = c.e < .5 ? arm(lerp(.5, -.25, w), .38, 0) : arm(.4, -.1, 0, 1 - seg(.5, .9, c.e)); s.q.bend = .16 - .3 * w; s.throws = 1; return s; },
  push: c => { const s = st0(); s.mv = 1; s.q.move = .8; s.q.bend = .42; s.hands = [arm(.46, .1, 0), arm(.46, .1, 0)]; return s; },
  carry: c => { const s = st0(); s.mv = 1; s.q.move = .8; s.hands = [arm(.1, .5, .02), arm(.1, .5, -.02)]; s.over = 1; return s; },
  give: c => { const s = st0(), k = seg(-.5, .1, c.e); s.hands[c.near] = arm(lerp(.25, .52, k), lerp(-.15, .02, k), 0); s.q.bend = .1 * k; return s; },
  hug: c => { const s = st0(), k = seg(-.5, .2, c.e); s.dx = c.dir * k * Math.max(0, c.d * .5 - .2); s.hands = [arm(.34, .06, .1, k), arm(.34, -.02, -.1, k)]; s.q.roll = .12 * k; s.feel = "happy"; s.hearts = k; return s; },
  bow: c => { const s = st0(), k = seg(-.3, .3, c.e) * (1 - .0 * seg(1.6, 2.2, c.e)); s.q.bend = (c.k.person ? .95 : 0) * k; s.q.pitch = -.2 * k; s.q.crouch = (c.k.person ? .12 : .4) * k; return s; },
  fall: c => { const s = st0(), u = clamp(c.e / .55), k = u * u, b = wobble(c.e - .55, 16, 7) * .08; s.rz = (c.k.s.biped > .5 ? 1.45 : 0) * (k + b); s.rx = c.k.s.biped > .5 ? 0 : 1.4 * (k + b); s.dy = .14 * k; if (c.k.person && c.e > 0) s.hands = [arm(-.1, .4, 0, k), arm(.1, .4, 0, k)]; if (c.e < 0) { s.rz = Math.sin(c.t * 6) * .06 * seg(-1.2, 0, c.e); } s.thud = c.e - .5; s.feel = c.e > 0 ? "sad" : "scared"; s.sleep = c.e > .9 ? 1 : 0; return s; },
  drop: c => { const s = st0(), u = clamp(c.lt / .5); s.dy = 6 * (1 - u * u); s.sq = -wobble(c.lt - .5, 20, 7) * .25; s.thud = c.lt - .5; return s; },
  spin: c => { const s = st0(); s.ry = Math.max(0, c.e) * 9 * Math.exp(-Math.max(0, c.e) * .4); return s; },
  grow: c => { const s = st0(); s.k = lerp(.45, 1.3, elastic((c.e + .1) / .9)); s.poof = c.e; return s; },
  shrink: c => { const s = st0(); s.k = lerp(1.15, .35, elastic((c.e + .1) / .9)); s.poof = c.e; return s; },
  appear: c => { const s = st0(); s.vis = c.e > 0 ? 1 : 0; s.k = c.e > 0 ? elastic(c.e / .6) : .001; s.poof = c.e; return s; },
  vanish: c => { const s = st0(); s.k = c.e < 0 ? 1 : Math.max(.001, 1 - io(c.e / .35)); s.vis = c.e < .36 ? 1 : 0; s.poof = c.e - .1; return s; },
  become: c => { const s = st0(); if (moving("walk")) { s.mv = c.still ? 0 : 1; s.q.move = c.still ? 0 : 1; } s.morph = io((c.e + .35) / 1.1); return s; },
  ride: c => { const s = st0(); s.hands = [arm(.3, -.2, .08), arm(.3, -.2, -.08)]; s.q.crouch = 0; s.dy = 0; return s; },
  row: c => { const s = st0(), a = Math.sin(c.t * 3.4); s.q.bend = .15 + .25 * a; s.hands = [arm(.32 + a * .12, -.12, 0), arm(.32 + a * .12, -.08, 0)]; return s; },
  climb: c => { const s = st0(), a = Math.sin(c.t * 5); s.dy = Math.min(2, c.lt * .45); s.hands = [arm(.28, .3 + a * .14, 0), arm(.28, .3 - a * .14, 0)]; s.q.move = .7; s.step = c.t * 1.2; return s; },
  play: c => { const s = st0(), a = c.t * 8; s.hands = [arm(.3, -.18 + .08 * Math.sin(a), .06), arm(.3, -.18 - .08 * Math.sin(a), -.06)]; s.q.roll = Math.sin(c.t * 4) * .1; s.dy = Math.abs(Math.sin(c.t * 4)) * .03; return s; },
  magic: c => { const s = st0(), k = seg(-.5, 0, c.e); s.hands[c.near] = arm(.34 + .1 * k, lerp(-.05, .32, k), 0); s.magic = c.e; return s; },
};
/* objects: e as above -> {dx, dy, dz, ry, rz, k, sq, vis, fx} */
const o0 = () => ({ dx: 0, dy: 0, dz: 0, rx: 0, ry: 0, rz: 0, k: 1, sq: 0, vis: 1 });
const DOES = {
  stand: c => { const s = o0(), u = c.fresh ? elastic((c.lt + .1) / .5) : 1; s.k = u; return s; },
  appear: c => { const s = o0(); s.k = c.e > 0 ? elastic(c.e / .6) : .001; s.vis = c.e > 0 ? 1 : 0; s.poof = c.e; return s; },
  drop: c => { const s = o0(), T = Math.max(.1, c.hit - .45), u = clamp((c.lt - T) / .45); s.vis = c.lt > T - .02 ? 1 : 0; s.dy = 8 * (1 - u * u); s.sq = -wobble(c.lt - T - .45, 20, 7) * .22; s.thud = c.lt - T - .45; return s; },
  rise: c => { const s = o0(), u = clamp((c.e + .3) / 1.4); s.dy = -(c.h + .3) * (1 - outCubic(u)); s.dx = u < 1 && u > 0 ? Math.sin(c.t * 46) * .025 : 0; s.vis = u > 0 ? 1 : 0; s.dusty = u > 0 && u < 1 ? 1 : 0; return s; },
  build: c => { const s = o0(), u = clamp((c.e + .4) / 1.7); s.build = u; s.vis = u > 0 ? 1 : 0; s.dusty = u > 0 && u < 1 ? 1 : 0; return s; },
  grow: c => { const s = o0(); s.k = lerp(.3, 1.35, elastic((c.e + .1) / .9)); return s; },
  shrink: c => { const s = o0(); s.k = lerp(1.2, .3, elastic((c.e + .1) / .9)); return s; },
  spin: c => { const s = o0(); s.ry = c.t * 2.2; return s; },
  float: c => { const s = o0(); s.dy = .5 + Math.sin(c.t * 1.6 + c.seed) * .18; s.ry = Math.sin(c.t * .6 + c.seed) * .5; s.rz = Math.sin(c.t * 1.1) * .06; return s; },
  fly: c => { const s = o0(), u = c.lt / c.dur - .5; s.dx = u * 7 * c.dir; s.dy = 1.4 + Math.sin(c.t * 1.5) * .15; s.ry = c.dir < 0 ? Math.PI : 0; s.rz = .06 * c.dir; return s; },
  roll: c => { const s = o0(), d = c.lt * 1.4 * c.dir; s.dx = d - .7 * c.dur * c.dir; s.rz = -d / Math.max(.2, c.h / 2); s.mid = 1; return s; },
  drive: c => { const s = o0(); s.dx = (c.lt / c.dur - .5) * 6 * c.dir; s.dy = Math.abs(Math.sin(c.t * 13)) * .02; s.puffs = 1; s.ry = c.dir < 0 ? Math.PI : 0; return s; },
  launch: c => { const s = o0(), u = Math.max(0, c.e); s.dy = u * u * 2.6; s.dx = c.e > -.8 && c.e < .6 ? Math.sin(c.t * 60) * .03 : 0; s.fire = c.e > -.6 ? 1 : 0; return s; },
  shake: c => { const s = o0(), g = seg(-1, 0, c.e) * (1 - seg(1.6, 2.4, c.e)); s.dx = Math.sin(c.t * 57) * .04 * g; s.rz = Math.sin(c.t * 43) * .035 * g; return s; },
  burn: c => { const s = o0(); s.burn = seg(-.2, .5, c.e); return s; },
  impact: c => { const s = o0(), u = clamp((c.lt + .2) / (c.hit + .2)), v = 1 - u; s.dx = -5.5 * v; s.dy = 15 * v; s.dz = -7 * v; s.rz = c.t * 5; s.rx = c.t * 3; s.vis = c.e < .04 ? 1 : 0; s.boom = c.e; s.trail = c.e < 0 ? 1 : 0; s.mid = 1; return s; },
  explode: c => { const s = o0(); s.vis = c.e < .06 ? 1 : 0; s.k = c.e < 0 ? 1 + .14 * seg(-.7, 0, c.e) : 1; s.dx = c.e < 0 ? Math.sin(c.t * 60) * .03 * seg(-.8, 0, c.e) : 0; s.boom = c.e; return s; },
  break: c => { const s = o0(); s.vis = c.e < 0 ? 1 : 0; s.shards = c.e; return s; },
  fall: c => { const s = o0(), u = clamp(c.e / .7), k = u * u; s.rz = -1.45 * c.dir * (k + wobble(c.e - .7, 14, 7) * .06); s.dy = .1 * k; s.thud = c.e - .65; return s; },
  glow: c => { const s = o0(); s.glow = .6 + .4 * Math.sin(c.t * 3); s.dy = .05 * Math.sin(c.t * 2); return s; },
  vanish: c => { const s = o0(); s.k = c.e < 0 ? 1 : Math.max(.001, 1 - io(c.e / .35)); s.vis = c.e < .36 ? 1 : 0; s.poof = c.e - .1; return s; },
  open: c => { const s = o0(); s.sq = wobble(c.e, 16, 5) * .14; s.glow = seg(0, .4, c.e); return s; },
  swing: c => { const s = o0(); s.rz = Math.sin(c.t * 2.4) * .16; return s; },
};

/* ------------------------------------------------ smoke, sparks, weather */
function makeFx() {
  const puff = new THREE.InstancedMesh(lump(1, 3, .1), new THREE.MeshStandardMaterial({ roughness: 1 }), 160), pts = (n, size, add) => { const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(n * 3), 3)); g.setAttribute("color", new THREE.BufferAttribute(new Float32Array(n * 3), 3)); const m = new THREE.Points(g, new THREE.PointsMaterial({ size, map: SOFT_DOT, vertexColors: true, transparent: true, depthWrite: false, fog: false, blending: add ? THREE.AdditiveBlending : THREE.NormalBlending })); m.frustumCulled = false; world.add(m); return { m, n, i: 0 }; };
  puff.setColorAt(0, new THREE.Color("#fff")); puff.frustumCulled = false; puff.castShadow = true; world.add(puff);
  const bits = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial({ roughness: .6, side: THREE.DoubleSide }), 760); bits.setColorAt(0, new THREE.Color("#fff")); bits.frustumCulled = false; world.add(bits);
  const F = { puff: { m: puff, n: 160, i: 0 }, bits: { m: bits, n: 760, i: 0 }, spark: pts(520, .11, true), big: pts(60, 1.2, true), flake: pts(520, .1, false) }, C = new THREE.Color();
  F.inst = (b, x, y, z, sx, sy, sz, col, rx = 0, ry = 0, rz = 0) => { if (b.i >= b.n) return; b.m.setMatrixAt(b.i, mat4(x, y, z, Math.max(sx, .0001), Math.max(sy, .0001), Math.max(sz, .0001), rx, ry, rz)); b.m.setColorAt(b.i++, C.set(col)); };
  F.dot = (b, x, y, z, col, k = 1) => { if (b.i >= b.n) return; C.set(col); const p = b.m.geometry.attributes; p.position.setXYZ(b.i, x, y, z); p.color.setXYZ(b.i++, C.r * k, C.g * k, C.b * k); };
  F.reset = () => { for (const b of [F.puff, F.bits, F.spark, F.big, F.flake]) b.i = 0; };
  F.done = () => { for (const b of [F.puff, F.bits]) { b.m.count = b.i; b.m.visible = b.i > 0; b.m.instanceMatrix.needsUpdate = true; b.m.instanceColor.needsUpdate = true; } for (const b of [F.spark, F.big, F.flake]) { b.m.geometry.setDrawRange(0, b.i); b.m.visible = b.i > 0; b.m.geometry.attributes.position.needsUpdate = b.m.geometry.attributes.color.needsUpdate = true; } };
  return F;
}
const FX = {
  dust(x, y, z, a, k = 1, col = "#d8c8a8") { if (a < 0 || a > .7) return; const u = a / .7; for (let i = 0; i < 12; i++) { const an = i / 12 * 6.283 + h2(i, 3), r = (.25 + outCubic(u) * (.8 + h2(i, 1) * .5)) * k; FXB.inst(FXB.puff, x + Math.cos(an) * r, y + .08 * k + u * .25 * k * h2(i, 2), z + Math.sin(an) * r * .7, ...Array(3).fill(.15 * k * (1 - u) * (.7 + h2(i, 4) * .6)), col); } },
  poof(x, y, z, a, k = 1) { if (a < -.05 || a > .7) return; const u = clamp((a + .05) / .75); for (let i = 0; i < 14; i++) { const p = h2(i, 5) * 2 - 1, an = i * 2.4, q = Math.sqrt(1 - p * p), r = k * (.15 + outCubic(u) * .75); FXB.inst(FXB.puff, x + Math.cos(an) * q * r, y + p * r, z + Math.sin(an) * q * r * .6 + .2, ...Array(3).fill(k * .3 * (1 - u) * (.6 + h2(i, 6) * .6)), i % 3 ? "#ffffff" : "#ffe9b8"); } for (let i = 0; i < 26; i++) { const an = h2(i, 7) * 6.283, p = h2(i, 8) * 2 - 1, r = k * (.3 + u * 1.5); FXB.dot(FXB.spark, x + Math.cos(an) * r * Math.sqrt(1 - p * p), y + p * r, z + .3, "#ffd45a", 1 - u); } },
  hit(x, y, z, a, k = 1) { if (a < 0 || a > .4) return; const u = a / .4; for (let i = 0; i < 22; i++) { const an = h2(i, 9) * 6.283, r = k * (.1 + outCubic(u) * (.5 + h2(i, 10) * .7)); FXB.dot(FXB.spark, x + Math.cos(an) * r, y + Math.sin(an) * r, z + .1, i % 2 ? "#fff0a0" : "#ff9a3a", 1.4 * (1 - u)); } FXB.dot(FXB.big, x, y, z + .15, "#ffe6a0", (1 - u) * 1.2); },
  boom(x, y, z, a, k = 1) { if (a < 0 || a > 1.5) return; const u = a / 1.5; for (let i = 0; i < 34; i++) { const p = h2(i, 11) * 1.6 - .4, an = i * 2.4, r = k * outCubic(u * 1.4) * (.7 + h2(i, 12)); FXB.inst(FXB.puff, x + Math.cos(an) * r, y + p * r * .9 + u * .8 * k, z + Math.sin(an) * r * .7, ...Array(3).fill(k * .32 * Math.sin(clamp(u * 1.1 + .12) * Math.PI) * (.6 + h2(i, 13) * .7)), u < .2 ? "#fff0a0" : u < .42 ? (i % 2 ? "#ff9a2a" : "#ff6a1a") : i % 3 ? "#5a5048" : "#7a6c60"); } for (let i = 0; i < 60; i++) { const an = h2(i, 14) * 6.283, v = k * (1.5 + h2(i, 15) * 3.4); FXB.dot(FXB.spark, x + Math.cos(an) * v * a, y + (2 + h2(i, 16) * 3) * k * a - 4 * a * a, z + Math.sin(an) * v * a * .6, "#ffb040", 1.5 * (1 - u)); } if (a < .25) for (let i = 0; i < 4; i++) FXB.dot(FXB.big, x, y + i * .3, z + .4, "#ffd080", 2 * (1 - a / .25)); },
  shards(x, y, z, a, k, col = "#c8b89a") { if (a < 0 || a > 1.4) return; for (let i = 0; i < 30; i++) { const an = h2(i, 17) * 6.283, v = .5 + h2(i, 18) * 1.6, yy = Math.max(.05, y + (1.2 + h2(i, 19) * 1.6) * a - 4.4 * a * a); FXB.inst(FXB.bits, x + Math.cos(an) * v * a * k, yy, z + Math.sin(an) * v * a * k, .16 * k, .1 * k, .14 * k, col, a * 5 * h2(i, 2), a * 6, i); } },
  /* fire behind something that falls out of the sky to the lower right */
  trail(x, y, z, t, k) { for (let i = 0; i < 40; i++) { const u = (h2(i, 31) + t * 1.6) % 1, w = k * (.5 + u * .9), a = h2(i, 32) * 6.28; FXB.inst(FXB.puff, x - u * k * 3.6 + Math.cos(a) * w * .5, y + u * k * 8.4 + Math.sin(a) * w * .5, z - u * k * 3.8 + .1, ...Array(3).fill(k * .85 * (1 - u) + .02), u < .18 ? "#fff2b0" : u < .45 ? "#ffa030" : u < .7 ? "#f0581a" : "#6a5a52"); } FXB.dot(FXB.big, x, y, z + k, "#ff9a40", 1); },
  smoke(x, y, z, t, k = 1, col = "#8a8078") { for (let i = 0; i < 14; i++) { const u = (i / 14 + t * .35) % 1; FXB.inst(FXB.puff, x + Math.sin(u * 5 + i) * .15 * k + u * .4 * k, y + u * 2 * k, z, ...Array(3).fill(k * .17 * Math.sin(u * Math.PI)), col); } },
  flames(x, y, z, t, k, w) { for (let i = 0; i < 16; i++) { const u = (h2(i, 21) + t * 1.3) % 1, a = h2(i, 22) * 6.28; FXB.inst(FXB.puff, x + Math.cos(a) * w * .5 * (1 - u * .6), y + u * 1.5 * k, z + Math.sin(a) * w * .35 * (1 - u * .6) + .1, ...[1, 1.6, 1].map(q => q * k * .24 * (1 - u)), u < .3 ? "#ffe07a" : u < .6 ? "#ff9a2a" : "#f0501a"); } FXB.dot(FXB.big, x, y + .5 * k, z + .3, "#ff8a30", .9 + .2 * Math.sin(t * 19)); },
  magic(x, y, z, t, k, col = "#ffe08a") { for (let i = 0; i < 46; i++) { const an = h2(i, 5) * 6.28 + t * (2 + h2(i, 6) * 2), r = (.35 + h2(i, 7) * .5) * k; FXB.dot(FXB.spark, x + Math.cos(an) * r, y + ((h2(i, 8) + t * .7) % 1) * 1.9 * k, z + Math.sin(an) * r, i % 3 ? col : "#ffffff", 1.2); } },
  hearts(x, y, z, t) { for (let i = 0; i < 6; i++) { const u = (i / 6 + t * .4) % 1, s = .07 * Math.sin(u * Math.PI), px = x + Math.sin(i * 2.6 + t) * .4, py = y + u * .9; for (const d of [-1, 1]) FXB.inst(FXB.puff, px + d * s * .75, py + s * .5, z + .3, s, s, s * .6, "#ff4a6a"); FXB.inst(FXB.bits, px, py - s * .1, z + .3, s * 1.75, s * 1.75, s, "#ff4a6a", 0, 0, .785); } },
  splash(x, y, z, a, k = 1) { if (a < 0 || a > .9) return; for (let i = 0; i < 40; i++) { const an = h2(i, 31) * 6.283, v = (.4 + h2(i, 32) * 1.2) * k; FXB.inst(FXB.puff, x + Math.cos(an) * v * a, y + (1.6 + h2(i, 33) * 2) * k * a - 4.6 * a * a, z + Math.sin(an) * v * a, ...Array(3).fill(.05 * k * (1 - a / .9)), "#d8f4ff"); } },
};
function weather(kind2, t, f, amt, Z) {
  if (!kind2 || amt <= 0) return; const n = Math.round((WEATHERS[kind2]?.n || 0) * amt), box = (i, w = 7, d = 9, o = 3) => [f.x + (h2(i, 1) - .5) * 2 * w, f.z + o - h2(i, 2) * d], gy = f.gy; let c;
  for (let i = 0; i < n; i++) { const [x, z] = box(i), u = h2(i, 3);
    if (kind2 === "rain") { const y = 7 - ((u * 7 + t * 13) % 7.2); FXB.inst(FXB.bits, x - (7 - y) * .08, gy + y, z, .012, .42, .012, "#c8dcf0", 0, 0, -.08); }
    else if (kind2 === "snow" || kind2 === "ash") { const y = 6.5 - ((u * 6.5 + t * (kind2 === "snow" ? .9 : .5) * (.7 + h2(i, 4) * .6)) % 6.5); FXB.dot(FXB.flake, x + Math.sin(t * .9 + i) * .35, gy + y, z, kind2 === "snow" ? "#ffffff" : i % 5 ? "#4a4644" : "#ff8a3a"); }
    else if (kind2 === "leaves" || kind2 === "petals" || kind2 === "confetti") { const y = 5.5 - ((u * 5.5 + t * (.8 + h2(i, 5) * .6)) % 5.5), cs = kind2 === "leaves" ? ["#d8842c", "#c05a24", "#e8b040", "#8aa03c"] : kind2 === "petals" ? ["#ffb4cc", "#ffd8e4", "#ff94b4"] : ["#ff4a5a", "#ffd23e", "#3ab4f0", "#6ad05a", "#c06af0"]; FXB.inst(FXB.bits, x + Math.sin(t * 1.3 + i) * .5 + (kind2 === "leaves" ? ((t * .7) % 1) * 0 : 0), gy + y, z, kind2 === "leaves" ? .13 : .085, .012, kind2 === "leaves" ? .09 : .06, cs[i % cs.length], t * 2 + i, t * 1.4 + i * 2, t + i * 3); }
    else if (kind2 === "embers") FXB.dot(FXB.spark, x + Math.sin(t * 2 + i) * .3, gy + ((u * 6 + t * (.8 + h2(i, 6))) % 6), z, i % 2 ? "#ff9a3a" : "#ffc85a", .6 + .5 * Math.sin(t * 9 + i));
    else if (kind2 === "fireflies" || kind2 === "sparkles") { const g = Math.max(0, Math.sin(t * (kind2 === "sparkles" ? 4 : 1.8) + i * 2.1)); FXB.dot(FXB.spark, x + Math.sin(t * .7 + i) * .4, gy + .3 + u * 3.6 + Math.sin(t + i * 2) * .15, z, kind2 === "fireflies" ? "#d8ff8a" : "#fff0b0", g * 1.2); }
    else if (kind2 === "bubbles") FXB.inst(FXB.puff, x, gy + ((u * 6 + t * (.6 + h2(i, 6) * .6)) % 6), z, ...Array(3).fill(.02 + .045 * h2(i, 8)), "#d8f6ff"); }
}

/* ------------------------------------------------ light and air */
function env(sc) {
  const Z = sc._z, p = Z.p, T = TIMES[sc.time] || TIMES.day, w = sc.weather, C = x => new THREE.Color(x), room = Z.room;
  let t = C(T.t), h = C(T.h), den = p.under ? .062 : p.buildings ? .011 : .0135, sun = T.sun[1], amb = T.a, sc2 = C(T.sun[0]);
  if (p.sky) { t = C(mix(p.sky, "#000000", .3)); h = C(p.sky); } if (p.tint) { t = C(p.tint[0]); h = C(p.tint[1]); if (sc.time === "night") { t.multiplyScalar(.25); h.multiplyScalar(.35); } } if (p.cold) h.lerp(C("#e4f0fa"), .4);
  if (p.hot) { h.lerp(C("#a85a3a"), .45); t.lerp(C("#4a2c2c"), .5); } if (p.black) { t = C("#02040b"); h = C("#0a0e1c"); den = Z.name === "space" ? 0 : .004; sun = 3.4; amb = .55; sc2 = C("#fff6ea"); }
  if (w === "fog") den *= 3; if (w === "rain") { den *= 1.35; if (sc.time !== "night" && !p.black) { t.lerp(C("#5a6876"), .55); h.lerp(C("#9aa8b4"), .55); } } if (w === "snow") den *= 1.3; den *= T.fog || 1;
  if (p.under) { h = sc.time === "night" ? C("#0a3a58") : C("#0f7fa0"); t = h.clone(); sun = 2.2; amb = 1.7; }
  if (room) { const night = ["night", "storm"].includes(sc.time) ? .62 : 1, d = p.dark || 1; t = h = C(mix(p.w, "#000000", .35)); den = 0; sun = 2.0 * d * night; amb = 1.35 * d * night; sc2 = C(sc.time === "golden" ? "#ffc890" : sc.time === "night" ? "#ffd8a0" : "#fff0dc"); if (p.plain) amb = 1.7; }
  return { t, h, den, sun, sc: sc2, dir: V3(...(room ? [-.45, 1, .75] : T.sun[2])).normalize(), a: amb, g: C(p.black ? "#ffffff" : T.g).multiplyScalar(p.under ? 0 : 1), ex: T.ex, stars: T.stars && !room && !p.under || p.black ? 1 : 0, room: room ? 1 : 0, dark: sc.time === "night" ? 1 : 0, ground: C(p.under ? "#1a6a80" : room ? p.f : p.g[0]) };
}
function mixEnv(a, b, k) { if (k >= 1) return b; const o = { ...b }; for (const n of ["t", "h", "sc", "g", "ground"]) o[n] = a[n].clone().lerp(b[n], k); for (const n of ["den", "sun", "a", "ex", "stars", "dark"]) o[n] = lerp(a[n], b[n], k); o.dir = a.dir.clone().lerp(b.dir, k).normalize(); return o; }
function setup() {
  const c = document.getElementById("gl"); R3 = new THREE.WebGLRenderer({ canvas: c, antialias: true, preserveDrawingBuffer: true }); R3.setSize(W, H, false); R3.shadowMap.enabled = true; R3.shadowMap.type = THREE.PCFSoftShadowMap; R3.toneMapping = THREE.ACESFilmicToneMapping;
  cam = new THREE.PerspectiveCamera(36, W / H, .05, 700); world = new THREE.Scene(); world.fog = new THREE.FogExp2("#fff", .02); blank = new THREE.Color();
  skyM = new THREE.Mesh(new THREE.SphereGeometry(300, 40, 24), new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, fog: false, uniforms: { a: { value: new THREE.Color() }, b: { value: new THREE.Color() }, L: { value: V3(0, 1, 0) }, g: { value: new THREE.Color() } }, vertexShader: "varying vec3 P;void main(){P=normalize(position);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}", fragmentShader: "uniform vec3 a,b,g,L;varying vec3 P;void main(){vec3 p=normalize(P);float s=max(dot(p,L),0.);vec3 c=mix(b,a,pow(clamp(p.y*2.4+.02,0.,1.),.7));c+=g*(pow(s,6.)*.35+pow(s,60.)*.5+smoothstep(.9992,.9996,s)*2.);gl_FragColor=vec4(c,1.);\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\n}" })); skyM.renderOrder = -3; world.add(skyM);
  starsM = starPoints(1500, 260, 3); starsM.renderOrder = -2; world.add(starsM);
  const wg = new THREE.PlaneGeometry(320, 320); wg.rotateX(-Math.PI / 2); waterM = new THREE.Mesh(wg, new THREE.ShaderMaterial({ transparent: true, side: THREE.DoubleSide, depthWrite: false, uniforms: { t: TIME, sk: { value: new THREE.Color() }, L: { value: V3(0, 1, 0) }, dk: { value: 0 } }, vertexShader: "varying vec3 P;void main(){vec4 w=modelMatrix*vec4(position,1.);P=w.xyz;gl_Position=projectionMatrix*viewMatrix*w;}", fragmentShader: `uniform float t,dk;uniform vec3 sk,L;varying vec3 P;float w(vec2 p){return sin(p.x*1.3+t*1.4)+sin(p.y*1.7-t*1.1+p.x*.6)+.6*sin(p.x*3.1-p.y*2.3+t*2.1)+.35*sin(p.x*6.3+p.y*5.1-t*2.9);}
   void main(){vec2 p=P.xz;float e=.05,a=w(p),dx=(w(p+vec2(e,0.))-a)/e,dz=(w(p+vec2(0.,e))-a)/e;float far=length(cameraPosition-P);float k=.06/(1.+far*.16);vec3 N=normalize(vec3(-dx*k,1.,-dz*k)),V=normalize(cameraPosition-P);if(cameraPosition.y<0.){float s=pow(clamp(1.-length(p-cameraPosition.xz)/18.,0.,1.),1.4);float r=pow(abs(sin(a*1.2)),5.);gl_FragColor=vec4(mix(vec3(.05,.42,.62),vec3(.75,1.,1.),clamp(s*.75+r*.35*s,0.,1.))*(1.-dk*.6),mix(.35,.95,s)*(1.-smoothstep(9.,34.,far)));}
   else{float f=.04+.96*pow(1.-max(dot(N,V),0.),4.);vec3 c=mix(vec3(.02,.30,.42)*(1.-dk*.75),sk,f);vec3 h=normalize(V+L);c+=vec3(1.,.95,.8)*pow(max(dot(N,h),0.),220.)*1.6;gl_FragColor=vec4(c,mix(.72,.97,clamp(f*1.5+far*.01,0.,1.)));}
   #include <colorspace_fragment>
   }` })); waterM.renderOrder = 2; world.add(waterM);
  const sun = new THREE.DirectionalLight("#fff", 3); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -.0004; sun.shadow.normalBias = .03; const hemi = new THREE.HemisphereLight("#fff", "#888", 1), rim = new THREE.DirectionalLight("#bfe0ff", 1.3), fire = new THREE.PointLight("#ff8a30", 0, 9, 1.5); world.add(sun, sun.target, hemi, rim, rim.target, fire); lights = { sun, hemi, rim, fire };
  FXB = makeFx();
}

/* ------------------------------------------------ one moment of the story */
const talkAt = (sc, lt) => { const w = (sc.words || []).findLast(q => q.t <= lt + .02); if (!w || lt > (sc.speech_end || 99)) return 0; const a = lt - w.t; return a > .42 ? .08 : .35 + .5 * Math.abs(Math.sin(a * 15 + 1)); };
const footY = (sc, x, z) => { const p = sc._z.p; if (sc._z.room) return 0; if (sc._z.name === "space" || sc._z.name === "sky") return 0; if (p.afloat) return Math.sin(TIME.value * 1.3 + x) * .05 - .05; return ground2(sc._z, x, z); };
const ground2 = (Z, x, z) => Z.out ? ground(x, z) : zoneGround(Z, x, z);
/* where an actor is and what it does -> {x, y, z, ry, st, phase} */
function actorAt(sc, a, lt, t, n = 0) {
  const k = a._k, hit = sc._hit, dur = sc.end - sc.start, e = lt - hit, sz = paceOf(a), W2 = a._with, still = !!a.into && a.do === "become" && !a.then && a.still;
  const c = { t, lt, e, hit, dur, k, dir: a._dir, seed: a._j * 1.7 + n * .9, reach: W2 ? (W2.w + a.w) * .42 : 0, d: W2 ? Math.abs((W2.x ?? 0) - (a.x ?? 0)) : 1, near: a._dir > 0 ? 1 : 0, hold: a.holds, still };
  const f = d => (ACTS[d] || ACTS.stand)(c), A = f(a.do), B = a.then ? f(a.then) : null, kk = B ? io((e + .1) / .4) : 0; let s = B ? mixSt(A, B, kk) : A;
  if (B) for (const q of ["talk", "feel", "sleep", "step", "throws", "over", "scan", "up", "tears", "magic", "hearts", "poof", "thud", "clash", "beat", "dust", "morph", "flat"]) { const v = kk > .5 ? B[q] : A[q]; if (v !== undefined) s[q] = v; else delete s[q]; }
  const v = (d, late) => moving(moving(d) && (a._hunted || a._behind) && (late || !(a._hunt || a._hunted && a._hunted._hunt)) ? "chase" : d) * sz * (a._slow || 1), t1 = B ? Math.min(lt, hit) : lt, t2 = B ? Math.max(0, lt - hit) : 0; let go = 0, spd = 0;
  if (a._aboard) go = 0;
  else if (W2 && !a._behind && a.do !== "become") { /* comes up to its partner and is there when it happens */ if (moving(a.do)) { const T = Math.min(hit, 2.4), left = Math.max(0, T - lt); go = -v(a.do) * left * a._dir; spd = left > 0 ? v(a.do) : 0; if (["push"].includes(a.do)) { go = (lt - dur / 2) * v("push") * a._dir; spd = v("push"); } else { const stop = io((lt - T + .1) / .35); if (!B) s = mixSt(s, ACTS.stand(c), stop); } } }
  else { go = (v(a.do === "become" && !still ? "walk" : a.do) * t1 + (B ? v(a.then, 1) * t2 : 0)) * a._dir; spd = kk > .5 ? v(a.then, 1) : v(a.do === "become" && !still ? "walk" : a.do); if (sc._z.room) go -= 0; }
  if (a._climbs) { const u = a.do === "climb" ? 1 - kk : kk; s.dz -= .05 * u; s.dy *= 1 + u * (Math.max(1, .9 / k.s.size) - 1); s.dy = Math.min(s.dy, lerp(9, (k.person ? .22 : .4) * a._climbs.h / k.s.size, u)); if (!k.person && k.s.biped < .5) s.rz = 1.25 * u; if (u > .4) spd = 0; }
  if (a.do === "become" && !still) { s.q.move = 1; }
  let x = sc._x + (a.x || 0) + go + s.dx, z = (a.z || 0) + s.dz;
  const inBed = a._bed ? 1 - kk : 0; if (inBed) { z = lerp(z, a._bed.z, inBed); s.dy += a._bed.top / k.s.size * inBed; }
  let ry = a._dir > 0 ? -.42 : Math.PI + .42; if (a.face === "camera" || (!a.face && !W2 && !spd && !moving(a.do) && sc._A.length === 1 && !["think", "point", "work", "dig", "write", "sit", "climb", "throw", "attack"].includes(a.do))) ry = a._dir > 0 ? -1.05 : Math.PI + 1.05; if (a.face === "away") ry = 1.45; if (spd > 0) ry = a._dir > 0 ? -.2 : Math.PI + .2;
  if (inBed) ry *= 1 - inBed;
  if (k.l > 1.4 * k.h && !spd) ry = a._dir > 0 ? -.55 : Math.PI + .55;
  return { x, z, ry: ry + s.ry, s, c, phase: (Math.abs(go) + (s.step || 0) * (s.step ? 1 : 0)) / (k.s.stride * k.s.size), spd };
}
function thingAt(sc, o, lt, t, n = 0) {
  const c = { t, lt, e: lt - sc._hit, hit: sc._hit, dur: sc.end - sc.start, h: o.h, seed: o._j * 1.3 + n, dir: o.face === "left" ? -1 : 1, fresh: o._fresh }, f = d => (DOES[d] || DOES.stand)(c); let s = f(o.do); if (o.then && c.e > 0) { const b = f(o.then); s = { ...b }; }
  const pusher = sc._A.find(a => a._with === o && a.do === "push"); if (pusher) { s.dx += (lt - c.dur / 2) * WALK.push * pusher._dir; if (["wheel", "boulder", "football", "coin"].includes(o.name)) { s.rz = -(lt - c.dur / 2) * WALK.push * pusher._dir / (o.h / 2); s.mid = 1; } }
  if (sc._go && ["roll", "drive", "float", "fly"].includes(o.do) && !/back|far/.test(o.at || "")) s.dx += sc._go * clamp(lt / c.dur) - (o.do === "roll" ? s.dx : 0);
  const carried = sc._A.some(a => a._aboard && a._with === o); if (carried && !sc._z.room && o.do === "stand") { s.dx += (lt - c.dur / 2) * 1.0; if (!sc._z.p.afloat) s.dy += Math.abs(Math.sin(t * 7)) * .02; else { s.rz = Math.sin(t * 1.3) * .04; } }
  return { x: sc._x + o.x + s.dx, z: o.z + s.dz, s, c };
}
function place3(sc, t, lt, ENV) {
  const Z = sc._z, inSea = Z.p.under, aloft = Z.name === "space" || Z.name === "sky", used = new Set(), seen = [], fxy = {}; let nFire = null;
  /* things */
  sc._O.forEach((o, oi) => { const N = Math.min(12, o.count || 1); for (let n = 0; n < N; n++) {
    const g = getThing(o.name, n + oi * 20, "s"), T = thingAt(sc, o, lt, t, n), s = T.s; used.add(g); g.visible = s.vis > 0; let x = T.x, z = T.z; if (n) { x += (n % 2 ? 1 : -1) * Math.ceil(n / 2) * o.w * .8; z -= .5 * n + o.w * .2; if (Z.room) z = Math.max(-3, z); }
    const by = o.at === "sky" || aloft ? 0 : inSea ? ground2(Z, x, z) : footY(sc, x, z), y = by + (o.y || 0) + s.dy + (aloft && !o.y ? -o.h * .5 + 1 : 0) + (inSea && ["float", "fly"].includes(o.do) ? 1 : 0), k = o.k * s.k;
    g.position.set(x, y + (s.mid ? o.h / 2 : 0), z); g.rotation.set(s.rx, s.ry + (o._turn ?? (o.x > .5 ? -.35 : o.x < -.5 ? .35 : .15)) * (s.mid ? 0 : 1), s.rz); g.scale.set(k * (1 - s.sq * .6), k * (1 + s.sq) * (s.build !== undefined ? Math.max(.001, outBack(s.build)) : 1), k * (1 - s.sq * .6));
    if (s.mid) g.children.forEach(ch => ch.position.y = -g.userData.h / 2); else g.children.forEach(ch => { if (!ch.userData.f && !g.userData.earth) ch.position.y = 0; });
    if (g.userData.flame) { animFlame(g.userData.flame, t + n); nFire = [x, y + .8, z + .3]; }
    if (g.userData.earth) g.userData.earth.rotation.y = t * .25; const m = o.h * .5; fxy[o.name] = { x, y: y + m, z, h: o.h, w: o.w };
    if (s.vis || s.boom > 0) { if (s.thud !== undefined) FX.dust(x, y, z, s.thud, clamp(o.w * .7, .6, 2.4)); if (s.poof !== undefined) FX.poof(x, y + m, z, s.poof, clamp(o.h * .6, .5, 2)); }
    if (s.dusty) for (let q = 0; q < 3; q++) FX.dust(x + (q - 1) * o.w * .4, by, z + .3, (t * 1.7 + q * .33) % .7, .7); if (s.burn) { const own = !!FLAMES[o.name]; if (!own) FX.flames(x, y + m * .3, z + .2, t, clamp(o.h * .55, .5, 2.2) * s.burn, o.w); FX.smoke(x, y + o.h * .8, z, t, (own ? .5 : 1.1) * s.burn, own ? "#8a8480" : "#4a4643"); nFire = [x, y + m, z + 1]; }
    if (s.trail) FX.trail(x, y + m, z, t, o.h * .5); if (o.do === "impact" && s.boom > 0) { FX.dust(x, by, z + 1, s.boom * .6, 7); [[0, 0], [-4, 1.5], [3.6, 2.5], [-7.5, -1], [-2, 4.6], [6, 4]].forEach(([p, q], j) => { const g2 = seg(.25 + j * .12, .8 + j * .12, s.boom); if (g2 > 0) { const fx2 = x + p, fz = z + q; FX.flames(fx2, footY(sc, fx2, fz), fz, t + j, (j ? 1.7 : 3) * g2, j ? 1.6 : 3.4); if (j < 3) FX.smoke(fx2, footY(sc, fx2, fz) + 1, fz, t + j, 4 * g2, "#4a4643"); } }); nFire = [sc._x + 1, by + 1.5, -2]; }
    if (s.boom !== undefined) { if (o.do === "impact") [[0, 0, 0, 3.4], [-2.2, .8, .12, 2.4], [2.3, 1.1, .18, 2.6], [.4, 3.2, .26, 2.8], [-1.2, 5, .4, 2.1]].forEach(([p, q, w, k2]) => FX.boom(x + p, y + m + q, z + w * 3, (s.boom - w) * .8, k2)); else FX.boom(x, y + m, z, s.boom, clamp(o.h * .6, .55, 2.6)); if (s.boom > 0 && s.boom < .6) nFire = [x, y + m, z + 1]; } if (s.shards !== undefined) FX.shards(x, y + m, z, s.shards, clamp(o.h * .8, .6, 2)); if (s.fire) { FX.flames(x, y - .5, z, t, .9, .5); FX.smoke(x, by + .1, z, t, 1.6, "#d8d4d0"); }
    if (s.glow) { FXB.dot(FXB.big, x, y + m, z + .3, "#ffe08a", s.glow); FX.magic(x, y, z, t, o.h * .5); } if (s.puffs) FX.smoke(x - T.c.dir * o.w * .5, y + .2, z, t, .35, "#c8c4c0");
    seen.push({ e: o, x, y: by + (o.y || 0) + (aloft ? -o.h * .5 + 1 : 0), z, h: o.h, w: o.w, n }); } });
  /* actors */
  const order = [...sc._A].sort((a, b) => (a._aboard ? 1 : 0) - (b._aboard ? 1 : 0)), at = new Map();
  for (const a of order) { const N = Math.min(14, a.count || 1); for (let n = 0; n < N; n++) {
    const T = actorAt(sc, a, lt, t, n), s = T.s, vary = N > 1 ? n % 3 : 0, K = vary ? scaled(kind(a.id, vary), a._mag || 1) : a._k; let spec2 = K.s, hat = K.hat;
    if (s.morph !== undefined && a.into) { const b = a._into; spec2 = s.morph <= 0 ? a._k.s : s.morph >= 1 ? b.s : mixSpecies(a._k.s, b.s, s.morph); hat = s.morph > .6 ? b.hat : s.morph < .3 ? a._k.hat : ""; }
    const key = a.id + "#" + (N > 1 ? vary : 0); if (!POOL.has(key)) { const c = new Creature(N > 1 ? .034 : .021); world.add(c.g); POOL.set(key, c); } const cr = POOL.get(key), copy = N > 1 && n >= 3;
    let x = T.x, z = T.z, y; if (n) { const row = Math.ceil(n / 4), q = (n - 1) % 4; x += (q - 1.5) * a.w * 1.15 + (row % 2) * .3; z -= row * .95 + h2(n, 2) * .3; if (Z.room) z = Math.max(-2.9, z); }
    const mount = a._aboard && a._with; let ry = T.ry;
    if (mount) { if (mount.actor) { const M = at.get(mount); if (M) { x = M.x + (mount._k.s.C[0] + mount._k.s.P[0]) / 2 * mount._k.s.size * .6 * mount._dir; z = M.z; ry = M.ry; y = M.y + (Math.max(mount._k.s.P[1], mount._k.s.C[1]) + mount._k.s.rW * .85) * mount._k.s.size - (spec2.P[1] - spec2.rP * .6) * spec2.size; spec2 = { ...spec2, sprawl: .24 }; } }
      else { const M = thingAt(sc, mount, lt, t); x = M.x + (a._j - (sc._A.length - 1) / 2) * .8; z = M.z + .02; y = footY(sc, x, z) + (mount.y || 0) + M.s.dy + (RIDE[mount.name] ?? .4) * mount.k - (["snakeboat", "boat"].includes(mount.name) ? .12 : 0); ry = -.35; } }
    const g0 = footY(sc, x, z); if (y === undefined) y = inSea ? (K.water || a.do === "swim" || a.do === "fly" ? Math.max(g0 + .4, Math.min(-1.3 - a.h * .5, g0 + 1.5)) : g0) : aloft ? 0 : g0; if (Z.p.afloat && !mount && (K.water || a.do === "swim")) y = g0 - .45 * K.s.size; if (spec2.swim > .02 && !inSea && !Z.p.afloat && !aloft && !mount) y -= .3 * spec2.swim * spec2.size; if (aloft && !mount) y += Math.sin(t * 1.1 + a._j) * .1 + (a.do === "fly" ? -1.0 : 0);
    if (sc._glide && lt < sc._glide && a._from !== undefined && !n) { const u = io(lt / sc._glide), pv = S.scenes[sc._i - 1]; if (!pv._A.some(q => q.id === a.id && (q.then || q.do) === "fly")) s.dy *= u; x = lerp(a._from, x, u); y = footY(sc, x, z) + (y - g0); if (pv._z.p.under && u < 1) y = Math.max(y, Math.min(-.9 - a.h * .5 + u * .6, footY(sc, x, z) + 1.5 * (1 - u))); T.phase += (x - a._from) / (K.s.stride * K.s.size) * .45; ry = Math.sign(sc._x - a._from) > 0 ? lerp(-.1, ry, seg(.7, 1, u)) : lerp(Math.PI + .1, ry, seg(.7, 1, u)); s.q.move = Math.max(s.q.move || 0, 1.2 * (1 - seg(.8, 1, u))); s.mv = 1; }
    x -= (s.morph !== undefined && a.into ? lerp(K.cx, a._into.cx, s.morph) : K.cx) * a._dir * (mount ? 0 : 1); y += s.dy * K.s.size; at.set(a, { x, y: y - s.dy * K.s.size, z, ry }); const hidden = mount && !mount.actor && CLOSED.has(mount.name);
    const G = copy ? cloneOf(key, n) : cr.g; used.add(G); G.visible = s.vis > 0 && !hidden; const kk = s.k * spec2.size; G.position.set(x, y, z); G.rotation.set(0, ry, 0); G.rotateZ(s.rz); G.rotateX(s.rx); G.scale.set(kk * (1 - s.sq * .5), kk * (1 + s.sq), kk * (1 - s.sq * .5));
    if (copy) { G.clear(); cr.g.children.forEach(ch => { const d = ch.clone(); G.add(d); }); continue; }
    /* the head: toward the partner, the camera or around */
    G.updateMatrixWorld(true); const eye = V3(spec2.H[0], spec2.H[1], 0).applyMatrix4(G.matrixWorld); let to = null; const P2 = a._with && !a._aboard && a._with, cp = cam.position;
    if (s.up) to = V3(x + 1, y + 6, z + 1); else if (P2) { const M = at.get(P2) || (P2.actor ? { x: sc._x + P2.x, y, z: P2.z } : { ...thingAt(sc, P2, lt, t), y: g0 }); to = V3(M.x, (M.y ?? g0) + (P2.y || 0) + P2.h * .75, M.z); const c2 = seg(0, 1, .5 + .9 * Math.sin(t * .8 + a._j)) * .5; if (s.talk || a._j === 0) to.lerp(cp, c2 * .6); } else if (!T.spd || a.face === "camera") to = cp.clone(); else to = eye.clone().add(V3(a._dir * 4, .1, 2.2));
    const l = G.worldToLocal(to.clone()), q = { ...s.q, phase: T.phase + n * .37, t: t + a._j * 1.3 + n * .7, seed: a._j + n, hands: s.hands, feel: a.feel && !s.feel ? a.feel : s.feel || (sc._A.length === 1 || a._j === 0 ? sc.feel : ""), look: a.face === "away" ? null : l.toArray() };
    q.yaw = clamp(Math.atan2(l.z, l.x - spec2.H[0]), -1.15, 1.15) * (a.face === "away" ? 0 : .8) + (s.scan ? Math.sin(t * 1.8) * .7 : 0); q.pitch = (q.pitch || 0) + clamp((l.y - spec2.H[1]) / Math.max(1, Math.hypot(l.x, l.z)), -.4, .4) * (Math.abs(q.pitch || 0) > .2 ? 0 : .6);
    if (s.talk) q.talk = Math.min(1, talkAt(sc, lt) * s.talk); if (s.sleep) q.blink = 0; if (K.wings && a.do === "fly") q.flapRate = K.s.size > 1.2 ? 6 : 11;
    if (a.holds && !s.hands.some(Boolean) && (K.person || K.s.biped > .5)) q.hands = c0(T.c.near);
    if (spec2.swim < .5 && a.do !== "swim" && !aloft && !mount && !Z.room && !inSea && !(s.dy > .02)) { const yy = y, sn = Math.sin(ry), cs = Math.cos(ry), kz = spec2.size; q.ground = (lx, lz) => clamp((footY(sc, x + (lx * cs + lz * sn) * kz, z + (-lx * sn + lz * cs) * kz) - yy) / kz, -.12, .12); }
    cr.wear(hat); cr.update(spec2, q);
    /* what is in the hand */
    if (a.holds) { const h = getThing(a.holds, 40 + a._j * 15 + n, "h"), hd = cr.p.hands[T.c.near] || [0, 0, 0], w = G.localToWorld(V3(...hd)); used.add(h); const flying = s.throws && T.c.e > 0; h.visible = G.visible; let hk = (h.userData.k || 1) * Math.min(1, (["spear", "ladder", "flag"].includes(a.holds) ? 2 : HELD[a.holds] || .34) * spec2.size / (h.userData.h * (h.userData.k || 1))); const mid = ["spear"].includes(a.holds) ? .5 : ["sword", "stoneaxe", "torch", "hammer", "umbrella", "flag", "shovel"].includes(a.holds) ? .12 : ["shield", "bow", "scroll", "map", "book", "letter", "coin"].includes(a.holds) ? .5 : .1; let hy = h.userData.h * hk;
      if (s.over) { const hp2 = G.localToWorld(V3(spec2.H[0], spec2.H[1] + spec2.hd[1] + .1, 0)); h.position.copy(hp2); hk = (h.userData.k || 1) * Math.min(1, 1.1 / (h.userData.w * (h.userData.k || 1))); } else h.position.set(w.x, w.y - hy * mid, w.z + .06);
      h.rotation.set(0, 0, 0); if (["sword", "stoneaxe", "hammer", "torch", "spear"].includes(a.holds)) h.rotation.z = -a._dir * (["fight", "attack", "work"].includes(a.then && T.c.e > 0 ? a.then : a.do) ? 1.1 - Math.min(1, Math.max(0, (hd[1] - spec2.C[1]) * 2)) : .16);
      if (flying) { const P3 = a._with, u = T.c.e / .75, d = P3 ? (P3.x - a.x) : 4 * a._dir, y1 = P3 ? P3.h * .55 : .1; const hw = w; h.position.set(lerp(hw.x, sc._x + a.x + d, Math.min(u, 1)), u < 1 ? lerp(hw.y, g0 + y1, u) + Math.sin(u * Math.PI) * 1.1 : Math.max(g0 + .05, g0 + y1 - (u - 1) ** 2 * 3), P3 ? lerp(hw.z, P3.z + .2, Math.min(u, 1)) : z); h.rotation.z = -T.c.e * 9 * a._dir * (u < 1 ? 1 : 0); if (P3) FX.hit(sc._x + P3.x, g0 + y1, P3.z + .3, T.c.e - .75); }
      h.scale.setScalar(hk); if (h.userData.flame) { animFlame(h.userData.flame, t); nFire = [h.position.x, h.position.y + .6, h.position.z + .3]; } }
    /* effects that belong to the body */
    const my = y + a.h * .5; if (s.poof !== undefined) FX.poof(x, my, z, s.poof, clamp(a.h * .5, .5, 1.8)); if (s.thud !== undefined) FX.dust(x, g0, z, s.thud, clamp(a.w, .6, 2)); if (s.morph > 0 && s.morph < 1) FX.magic(x, y, z, t, Math.max(.7, a.h * .55)); if (s.hearts > .3) FX.hearts(x + a._dir * .4, y + a.h * .9, z, t); if (s.sleep && !(s.thud !== undefined)) for (let i = 0; i < 0; i++);
    if (s.tears) for (let i = 0; i < 8; i++) { const u = (i / 8 + t * 1.2) % 1, h9 = G.localToWorld(V3(spec2.H[0] + .18, spec2.H[1] - u * .7, (i % 2 ? .1 : -.1))); FXB.inst(FXB.puff, h9.x, h9.y, h9.z, .02, .03, .02, "#8ad4ff"); }
    if (s.clash !== undefined && a._with && a._dir > 0) FX.hit(sc._x + (a.x + a._with.x) / 2, g0 + Math.min(a.h, a._with.h) * .65, .3, (s.clash - .2) * .8, .8); if (s.beat !== undefined) { const hh = G.localToWorld(V3(...cr.p.hands[T.c.near])); FX.hit(hh.x + a._dir * .15, hh.y - .12, hh.z, s.beat < .1 ? s.beat * .6 + .1 : -1, .45); if (s.dust) FX.dust(hh.x + a._dir * .2, g0, hh.z, s.beat * .7, .4, "#8a6a48"); }
    if (a.do === "attack" && a._with) FX.hit(sc._x + a._with.x - a._dir * .2, g0 + a._with.h * .6, a._with.z + .4, T.c.e - .2, 1.1); if (s.magic !== undefined) { const hh = G.localToWorld(V3(...cr.p.hands[T.c.near])); if (s.magic > -.4) { FXB.dot(FXB.big, hh.x, hh.y + .1, hh.z + .1, "#b08aff", .9); FX.magic(hh.x, hh.y - .4, hh.z, t, .5, "#c8a4ff"); } if (a._with && s.magic > 0) FX.magic(sc._x + a._with.x, g0, a._with.z, t, a._with.h * .6, "#c8a4ff"); }
    if (T.spd > 2.2 && !aloft && !inSea && a.do !== "fly" && !K.water) for (let i = 0; i < 3; i++) { const u = (t * 2.2 + i / 3) % 1; FXB.inst(FXB.puff, x - a._dir * (.35 + u * .8) * K.s.size, g0 + .06 + u * .15, z + (i - 1) * .1, ...Array(3).fill(.09 * (1 - u) * K.s.size), "#dcccae"); }
    if (Z.p.afloat && a.do === "swim") FX.splash(x, g0, z, (t * .8) % .9, .35);
    seen.push({ e: a, x, y: y - s.dy * K.s.size, z, h: a.h, w: a.w, n, hidden }); } }
  for (const [, g] of TH) if (!used.has(g)) g.visible = false; for (const [, c] of POOL) if (!used.has(c.g)) c.g.visible = false; for (const [, g] of CLONES) if (!used.has(g)) g.visible = false;
  return { seen, nFire };
}
const c0 = near => { const h = [null, null]; h[near] = arm(.27, -.06, (near ? 1 : -1) * .06); return h; };
/* how high things are in the hand of a grown person */
const HELD = { sword: .95, stoneaxe: .62, torch: .75, hammer: .6, shovel: 1.2, shield: .8, bow: 1.05, umbrella: 1.15, scroll: .6, coin: .3, key: .34, apple: .2, bread: .16, flower: .55, letter: .32, map: .5, book: .14, phone: .3, crown: .24, bone: .3, basket: .45, pot: .4, lantern: .5, guitar: 1, drum: .5, telescope: .8, flask: .36, crystal: .4, egg: .3, bomb: .4, treasure: .4, gift: .4, trophy: .5, football: .3, heart: .4, stone: .22, rock: .24 };
const CLONES = new Map(); function cloneOf(key, n) { const k = key + "/" + n; if (!CLONES.has(k)) { const g = new THREE.Group(); world.add(g); CLONES.set(k, g); } return CLONES.get(k); }

/* ------------------------------------------------ camera */
const AZ = { wide: .22, mid: .34, close: .42, tilt: .5, low: .38, high: .3 };
function shotOf(sc, lt) { const s = sc.shots || [], dur = sc.end - sc.start; let k = 0; while (k + 1 < s.length && lt >= s[k + 1].t) k++; const a = s[k] || { t: 0, frame: "mid", move: "push", side: 1 }, end = k + 1 < s.length ? s[k + 1].t : dur, len = Math.max(.4, end - a.t); return { ...a, k: clamp((lt - a.t) / len), age: lt - a.t, len, n: k }; }
/* the box the shot has to show, from the plan alone (no wobble) */
function subject(sc, lt, t, frame) {
  const E = [], add = (e, thing) => { if (!thing && e._aboard) { return; } const T = thing ? thingAt(sc, e, lt, t) : actorAt(sc, e, lt, t), aloft = ["space", "sky"].includes(sc._z.name), g = sc._z.p.under ? (thing ? ground2(sc._z, T.x, T.z) : e._k.water || ["swim", "fly"].includes(e.do) ? Math.max(ground2(sc._z, T.x, T.z) + .4, Math.min(-1.3 - e.h * .5, ground2(sc._z, T.x, T.z) + 1.5)) : ground2(sc._z, T.x, T.z)) : aloft ? (thing ? -e.h * .5 + 1 : 0) : footY(sc, T.x, T.z); let y = g + (e.y || 0), h = e.h, w = e.w * (thing ? .9 : 1.08); if (thing && e.do === "impact") return; if (!thing) { if ([e.do, e.then].includes("fly") && !aloft && !sc._z.p.under) y += (e.do === "fly" ? 1 : 0) * 1.4 * e._k.s.size; if (aloft && e.do === "fly") y += .4 * e._k.s.size; if (e._bed && T.z < -1.2) y += e._bed.top; if (T.s.flat) { y += (e.do === "fly" ? -.35 : 0) * e._k.s.size; h = 1.15 * e._k.s.size; w = 2.3 * e._k.s.size; } if ((e.do === "sleep") || (e.do === "fall" && lt > sc._hit + .3)) { h *= .55; w = Math.max(w, e.h); } if ((e.do === "become" || e.then === "become") && e._into) { /* the camera makes room a moment before a body grows */ const b = e._into, bw = Math.max(.8, b.person ? .85 : b.l * .92), u = io((lt - sc._hit + (b.h > h || bw > w ? .75 : .2)) / 1.1); h = lerp(h, b.h, u); w = lerp(w, bw, u); } if (e._climbs) { y += Math.max(0, T.s.dy) * e._k.s.size; h += .3; } const rider = sc._A.find(q => q._aboard && q._with === e); if (rider) h += rider.h * .55; if ((e.count || 1) > 1) { w = Math.max(w, Math.min(3.4, e.w * 2.6)); } } else { const rider = sc._A.find(q => q._aboard && q._with === e); if (rider && !CLOSED.has(e.name)) h = Math.max(h, (RIDE[e.name] ?? .4) * e.k + rider.h); if (["launch"].includes(e.do)) y += Math.max(0, lt - sc._hit) ** 2 * 2.2; if ((e.count || 1) > 1) w *= 2; if (["fly", "drive", "roll"].includes(e.do) && sc._A.length) T.x = sc._x + e.x + (/back|far/.test(e.at || "") ? 0 : sc._go * clamp(lt / (sc.end - sc.start))); } if (thing && sc._A.length && e.z < -1) { h = Math.min(h, 3.6); w = Math.min(w, 2.4); } if (!thing && e.do !== "fall" && e.then !== "fall") { if (T.s.sleep && e._k.person) T.x -= T.s.dx * 1.6; } else if (!thing && e._k.person && lt > sc._hit) T.x -= e._dir * e.h * .4 * io((lt - sc._hit) / .6); E.push({ x: T.x - (thing || !T.s.flat ? 0 : T.s.dx), y, z: T.z, h, w, e }); };
  if (frame === "close" && [sc._main && sc._main.do, sc._main && sc._main.then].includes("become") && Math.abs(lt - sc._hit) < .8) frame = "mid";
  const main = sc._main; if (!main) return { x: sc._x, y: 1, z: 0, h: 2, w: 1.6 }; const lead = main._aboard ? main._with : main; add(lead, !lead.actor);
  const partner = main._with && main._with !== lead ? main._with : null; if (partner && frame !== "close") add(partner, !partner.actor);
  if (frame !== "close") { sc._A.forEach(a => { if (a !== lead && a !== partner && !a._aboard && (!/far|sky/.test(a.at || "") || frame === "wide")) add(a, false); }); sc._O.forEach(o => { if (o === lead || o === partner || o._for) return; const back = /back|far|sky/.test(o.at || ""); if (!back || frame === "wide" || ["appear", "build", "rise", "explode", "drop", "burn", "launch", "fall", "break"].includes(o.do) && Math.abs(lt - sc._hit) < 2.4) add(o, true); }); }
  let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9, zz = 0; for (const b of E) { const f = b.z < -2 ? .72 : 1; x0 = Math.min(x0, b.x - b.w / 2 * f); x1 = Math.max(x1, b.x + b.w / 2 * f); y0 = Math.min(y0, b.y); y1 = Math.max(y1, b.y + b.h * (b.z < -2 ? .85 : 1)); zz += b.z / E.length; }
  return { x: (x0 + x1) / 2, y: (y0 + y1) / 2, z: E[0].z, h: y1 - y0, w: x1 - x0, lead: E[0], top: y1, bot: y0 };
}
function framing(sc, lt, t) {
  const s = shotOf(sc, lt), room = sc._z.room; let fr = s.frame; if (fr === "close" && sc._main && sc._main._with && ["push", "attack", "fight", "hug", "give", "throw", "chase", "work", "magic"].some(d => sc._main.do === d || sc._main.then === d)) fr = "mid"; if (sc._O.some(o => COMING.has(o.do) && o.h > 4) && lt > sc._hit - .5) fr = "wide"; let B = subject(sc, lt, t, fr); let h = B.h, w = B.w, y = B.y, boom = sc._O.some(o => o.do === "impact"); if (boom) { fr = "wide"; B = subject(sc, lt, t, fr); h = B.h; w = B.w; y = B.y + h * .35; } let share = { wide: .42, mid: .54, close: .48, tilt: .52, low: .54, high: .46 }[fr] || .5;
  if (fr === "close" && B.lead) { const b = B.lead, tall = b.h > 1.0 && b.h > b.w * 1.1; h = tall ? b.h * .44 : b.h; y = tall ? b.y + b.h * .80 : b.y + b.h * .55; w = tall ? .8 * b.h * .55 : b.w * .8; B.x = b.x; }
  const titled = (sc.caption || "").trim() ? 1 : 0; if (titled) share *= .8;
  h = Math.max(h, .5); let d = Math.max(h / (2 * .325 * share), w / (2 * .183 * .78)); d = Math.max(d, 1.7); if (fr === "wide") d *= 1.12; 
  let az = boom ? .02 : (AZ[fr] || .3) * s.side;
  /* a long row (a chase, a rider, a ship) is seen from in front at an angle, so it fits an upright picture and comes nearer */
  const need = h / (2 * .325 * share), over = w / (2 * .183 * .78) / Math.max(1.7, need); if (!room && over > 1.15 && !boom && fr !== "close") { const m0 = sc._main, dir = m0 && m0._behind | (m0 && !!m0._hunted) ? m0._dir : s.side, a2 = clamp((over - 1.15) * .9 + Math.abs(az), Math.abs(az), m0 && m0.actor ? .92 : .45); az = a2 * dir; d = Math.max(need, 1.7, w * (Math.cos(a2) + .12) / (2 * .183 * .78)) * (fr === "wide" ? 1.12 : 1); }
  /* the one the story is about never gets smaller than this, whatever else is there */
  if (B.lead) { const L = B.lead, most = Math.max(L.h, L.w * .6) / (2 * .325 * (sc._A.length > 1 ? .115 : fr === "wide" ? .15 : .19)); d = Math.min(d, Math.max(most, 2.2)); if (fr !== "close") { const half = d * .183 * .76, q = Math.max(0, half - L.w / 2 * Math.cos(az)) / Math.max(.4, Math.cos(az)); B.x = clamp(B.x, L.x - q, L.x + q); y = clamp(y, L.y + L.h - d * .2, L.y + d * .12); } }
  if (room) d = Math.min(d, 9.5);
  let el = fr === "low" ? -.05 : fr === "high" ? .38 : .13, roll = fr === "tilt" ? .06 * s.side : 0; const u = s.k - .5, amt = Math.min(1, s.len / 2.4);
  switch (s.move) { case "push": d *= 1.07 - .15 * amt * s.k; break; case "pull": d *= .95 + .15 * amt * s.k; break; case "left": az -= u * .5 * amt; break; case "right": az += u * .5 * amt; break; case "up": el += u * .22 * amt; break; case "down": el -= u * .22 * amt; break; case "roll": roll += u * .1 * amt * s.side; d *= 1.03 - .06 * s.k; break; case "orbit": az += u * 1.5 * amt; break; default: az += Math.sin(lt * .8) * .05; d *= 1.02 - .05 * s.k; }
  if (room) { az = clamp(az, -.42, .42); if (Math.abs(Math.sin(az) * d) > 3.4) az = Math.asin(3.4 / d) * Math.sign(az); }
  const look = V3(B.x, y - d * .012 + titled * d * .05, B.z), pos = look.clone().add(V3(Math.sin(az) * Math.cos(el) * d, Math.sin(el) * d, Math.cos(az) * Math.cos(el) * d));
  pos.x += Math.sin(t * .9) * .025; pos.y += Math.sin(t * 1.3) * .02; return { look, pos, roll, d, s, B, y: B.bot };
}
function strike(sc, lt) { const all = [...sc._A.map(a => [a.do, a.then]), ...sc._O.map(o => [o.do, o.then])].flat(), a = lt - sc._hit; let p = all.includes("impact") ? 2.2 : all.includes("explode") || all.includes("launch") ? 1 : all.includes("fall") || all.includes("drop") || all.includes("rise") ? .45 : all.includes("attack") || all.includes("shake") ? .6 : 0; if (!p || a < 0 || a > 1.2) return [0, 0]; const e = p * Math.exp(-4 * a); return [Math.sin(a * 61) * .05 * e, Math.cos(a * 73) * .06 * e]; }

/* ------------------------------------------------ a frame */
const cover = {};
/* the picture of a scene: drawn here with three.js, or handed to Blender and got back as an image (blender.js) */
let SHOOT = null, PICTURE = null;
function shoot(scene, E, sunDir, uw) { if (SHOOT) SHOOT(scene, E, sunDir, uw); else if (!PICTURE) R3.render(scene, cam); }
function draw3(sc, t) {
  const lt = t - sc.start, Z = sc._z, i = sc._i; TIME.value = t; FXB.reset();
  if (Z.globe) { globeFrame(R3, cam, sc, clamp(lt / (sc.end - sc.start)), t); return { globe: 1 }; }
  let F = framing(sc, lt, t), E1 = env(sc), gl = sc._glide && lt < sc._glide ? io(lt / sc._glide) : 1; const pv = S.scenes[i - 1];
  if (gl < 1) { const A = framing(pv, pv.end - pv.start - .001, sc.start - .001); F.look.lerpVectors(A.look, F.look, gl); F.pos.lerpVectors(A.pos, F.pos, gl); const mid = Math.sin(gl * Math.PI); F.pos.z += mid * 1.6; F.pos.y += mid * .6; F.roll = lerp(A.roll, F.roll, gl); F.d = lerp(A.d, F.d, gl); E1 = mixEnv(env(pv), E1, gl); }
  if (sc.arrive === "cloud" && lt < 1.2 && !Z.room) { const u = Math.pow(1 - clamp(lt / 1.2), 1.7); F.pos.y += u * 22; F.pos.z += u * 4; }
  const q = strike(sc, lt); F.pos.x += q[0] * F.d * .3; F.pos.y += q[1] * F.d * .3; F.look.x += q[0] * F.d * .3;
  if (!Z.room && !["space", "sky"].includes(Z.name)) { const g = Math.max(ground2(Z, F.pos.x, F.pos.z), Z.p.afloat ? 0 : -99) + .22; if (F.pos.y < g) F.pos.y = g; if (Z.p.under && gl >= 1) F.pos.y = Math.min(F.pos.y, -.5); } else if (Z.room) F.pos.y = Math.max(.25, F.pos.y);
  cam.fov = 36; cam.near = .08; cam.position.copy(F.pos); cam.up.set(Math.sin(F.roll), Math.cos(F.roll), 0); cam.lookAt(F.look); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
  /* places */
  const fx = F.look.x; for (const z2 of LAY.zones) { if (z2.globe) continue; const on = z2 === Z || (gl < 1 && z2 === pv._z) || (z2.out && Z.out && Math.abs(z2.cx - fx) < STRIP * .5 + 18); if (on && !z2.group) { world.add(buildZone(z2)); } if (z2.group) z2.group.visible = on; if (on) { if (z2.flames) z2.flames.forEach((f, j) => animFlame(f, t + j)); z2.windows.forEach(m => m.emissiveIntensity = lerp(.35, 1.5, E1.dark)); if (z2.pane) z2.pane.color.set(sc.time === "night" ? "#16264a" : sc.time === "golden" ? "#ffd8a0" : sc.time === "storm" ? "#76828e" : "#cfeaff"); } if (on && z2.fans) z2.fans.L.forEach((p, j) => { if (j % 3 === (Math.floor(t * 8) % 3)) return; }); }
  const f = { x: fx, z: F.look.z, gy: F.y ?? 0 }, R = place3(sc, t, lt, E1); weather(sc.weather || (Z.p.under ? "bubbles" : Z.p.hot ? "embers" : ""), t, f, 1, Z);
  if (Z.p.rows || Z.p.flowers || Z.name === "jungle") if (!sc.weather && sc.time !== "night") weather("sparkles", t, f, .18, Z); FXB.done();
  /* light */
  const uw = F.pos.y < 0 && !Z.room && (Z.p.under || gl < 1 && pv._z.p.under), open = !Z.room && Z.name !== "space"; const h = uw ? new THREE.Color("#0b6f92").lerp(E1.h, Z.p.under ? 1 : .3) : E1.h; skyM.visible = open && !uw && !Z.p.black; skyM.position.copy(F.pos); const M = skyM.material.uniforms; M.a.value.copy(E1.t); M.b.value.copy(E1.h); M.g.value.copy(E1.g).multiplyScalar(E1.dark > .5 ? .35 : 1); const sd = V3(E1.dir.x * .8 + .15, sc.time === "golden" || sc.time === "dawn" ? .2 : .55, -1).normalize(); M.L.value.copy(sd); starsM.visible = E1.stars > .1 && !uw; starsM.position.copy(F.pos); starsM.material.opacity = E1.stars;
  waterM.visible = !!(Z.out && (Z.p.under || Z.p.shore || Z.p.channel || Z.p.afloat) || gl < 1 && pv._z.p && (pv._z.p.under || pv._z.p.shore || pv._z.p.channel || pv._z.p.afloat)); waterM.position.set(fx, 0, 0); const U = waterM.material.uniforms; U.sk.value.copy(E1.h); U.L.value.copy(sd); U.dk.value = E1.dark;
  world.background = uw || Z.room ? (blank.copy(h), blank) : Z.p.black ? blank.set("#02040b") : null; world.fog.color.copy(h); world.fog.density = E1.den * (uw ? clamp(6 / F.d, .3, 1) : 1);
  const wide = clamp(F.d * .75, 4, 26), L = lights, S2 = L.sun.shadow.camera; L.sun.position.copy(F.look).addScaledVector(E1.dir, 40); L.sun.target.position.copy(F.look); Object.assign(S2, { left: -wide, right: wide, top: wide, bottom: -wide, near: 1, far: 90 }); S2.updateProjectionMatrix(); L.sun.color.copy(E1.sc); L.sun.intensity = E1.sun; L.hemi.color.copy(uw ? new THREE.Color("#8fe4ff") : E1.h.clone().lerp(new THREE.Color("#ffffff"), Z.room ? .75 : .35)); L.hemi.groundColor.copy(E1.ground).lerp(new THREE.Color("#7d6a48"), .4); L.hemi.intensity = E1.a; L.rim.position.copy(F.look).add(V3(-4, 4, -7)); L.rim.target.position.copy(F.look); L.rim.color.set(uw ? "#9ff0ff" : sc.time === "golden" ? "#ffc890" : "#dff0ff"); L.rim.intensity = Z.room ? .9 : 1.5;
  if (Z.room && L.sun.castShadow) { /* the side walls do not shade the room */ }
  let fire = R.nFire; if (!fire && Z.flames && Z.group) { const w = V3(0, 0, 0); Z.flames[0].getWorldPosition(w); fire = [w.x, w.y + .5, w.z + .5]; } L.fire.visible = true; L.fire.intensity = fire ? (E1.dark > .5 || Z.p.dark ? 9 : 3.5) * (1 + .15 * Math.sin(t * 17)) : 0; if (fire) L.fire.position.set(...fire);
  R3.toneMappingExposure = E1.ex; shoot(world, E1, sd, uw); return { uw, F, sc };
}
function rays(x, t) { x.save(); x.globalCompositeOperation = "screen"; for (let k = 0; k < 6; k++) { const a = 120 + k * 190 + Math.sin(t * .7 + k * 2) * 60, w = 60 + 40 * Math.sin(k * 5), g = x.createLinearGradient(0, 0, 0, 1500); g.addColorStop(0, `rgba(190,245,255,${.13 + .06 * Math.sin(t * 1.4 + k * 1.7)})`); g.addColorStop(1, "rgba(190,245,255,0)"); x.fillStyle = g; x.beginPath(); x.moveTo(a, -10); x.lineTo(a + w, -10); x.lineTo(a + w * 2.4 - 260, 1500); x.lineTo(a - w - 260, 1500); x.fill(); } x.restore(); }
function titleText(x, sc, lt, dur) {
  const big = sc.caption, small = sc.sub; if (!big) return; const u = clamp((lt + (sc._pre || 0)) / .45), o = 1 - smooth(dur - .3, dur - .02, lt) * (sc._i === S.scenes.length - 1 ? 0 : 1); if (u <= 0 || o <= 0) return; const e = outCubic(u), num = /^[\d.,]+\D{0,8}$/.test(big);
  x.save(); x.globalAlpha = Math.min(e, o); const g = x.createLinearGradient(0, 0, 0, 700); g.addColorStop(0, "rgba(6,16,36,.5)"); g.addColorStop(.6, "rgba(6,16,36,.24)"); g.addColorStop(1, "rgba(6,16,36,0)"); x.fillStyle = g; x.fillRect(0, 0, W, 700);
  const L = layoutWords(x, big, 920, 2, num ? 190 : 100, 56, FONT_UI, "800"), lh = L.px * 1.12, y0 = 300; x.translate(0, (1 - e) * 46); x.textBaseline = "alphabetic"; x.textAlign = "left"; x.shadowColor = "rgba(0,0,0,.5)"; x.shadowBlur = 24; x.shadowOffsetY = 6; setFont(x, L.px, FONT_UI, "800");
  L.lines.forEach((ln, i) => { let px = W / 2 - L.lw[i] / 2; ln.forEach(w => { x.fillStyle = w.em ? "#ffd84a" : "#ffffff"; x.fillText(w.w, px, y0 + i * lh); px += w.ww + L.sp; }); });
  if (small) { const f = fitText(x, small, 900, 2, 48, 34, FONT_UI, "700"); x.textAlign = "center"; x.fillStyle = "#ffe08a"; f.lines.forEach((l, i) => x.fillText(l, W / 2, y0 + (L.lines.length - 1) * lh + 74 + i * f.px * 1.2)); } x.restore();
}
function nameTags(x, sc, lt, F) { const v = V3(0, 0, 0); [...sc._A, ...sc._O].forEach(e => { if (!e.label) return; const T = e.actor ? actorAt(sc, e, lt, TIME.value) : thingAt(sc, e, lt, TIME.value); if (T.s.vis <= 0) return; v.set(T.x, footY(sc, T.x, T.z) + (e.y || 0) + e.h + .16 + (e.do === "fly" ? 1.4 : 0), T.z).project(cam); if (v.z > 1) return; const u = outBack(clamp((lt - .25) / .35)); if (u <= 0) return; x.save(); const f = fitText(x, e.label, 480, 1, 46, 30, FONT_UI, "700"), w = x.measureText(f.lines[0]).width, px = clamp((v.x + 1) / 2 * W, w / 2 + 50, W - w / 2 - 50), py = clamp((1 - v.y) / 2 * H, 480, 1300); x.translate(px, py); x.scale(u, u); x.fillStyle = "rgba(12,20,36,.78)"; x.beginPath(); x.roundRect(-w / 2 - 24, -f.px * .75, w + 48, f.px * 1.5, f.px * .75); x.fill(); x.fillStyle = "#fff"; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText(f.lines[0], 0, 2); x.restore(); }); }
setupKit({
  accent: () => "#ffd84a",
  load(spec) { if (!R3) setup(); spec.scenes.forEach(sc => { sc.actors = sc.actors || []; sc.things = sc.things || []; }); stage(spec); spec.scenes.forEach((sc, i) => sc._O.forEach(o => { o._fresh = i > 0 && !(spec.scenes[i - 1]._O || []).some(p => p.name === o.name); })); },
  draw(x, t) {
    const { sc, lt, dur, i } = sceneAt(t), r = draw3(sc, t); x.drawImage(PICTURE ? PICTURE(t) : R3.domElement, 0, 0, W, H); if (r.uw) rays(x, t);
    const g = x.createRadialGradient(W / 2, H * .48, 640, W / 2, H * .5, 1250); g.addColorStop(0, "rgba(10,10,30,0)"); g.addColorStop(1, "rgba(10,10,30,.32)"); x.fillStyle = g; x.fillRect(0, 0, W, H);
    if (sc.time === "storm" || sc.weather === "rain") { const q = noise1(t * 1.1, 5), fl = q > .8 && sc.time === "storm" ? Math.max(0, Math.sin(t * 40)) * (q - .8) * 2.4 : 0; if (fl) { x.fillStyle = `rgba(230,240,255,${Math.min(.6, fl)})`; x.fillRect(0, 0, W, H); } }
    if (sc._O.some(o => o.do === "impact") && lt > sc._hit) { const a = .85 * Math.exp(-5 * (lt - sc._hit)); if (a > .01) { x.fillStyle = `rgba(255,236,190,${a})`; x.fillRect(0, 0, W, H); } }
    /* clouds between the globe or another land and this place */
    const nx = S.scenes[i + 1], a = sc.arrive === "cloud" ? 1 - smooth(.02, .6, lt) : 0, b = nx && nx.arrive === "cloud" ? smooth(dur - .45, dur - .02, lt) : 0, c = Math.max(a * (i ? 1 : 0), b); if (c > .002) { x.fillStyle = `rgba(246,250,255,${c})`; x.fillRect(0, 0, W, H); }
    if (!r.globe) nameTags(x, sc, lt, r.F); titleText(x, sc, lt, dur);
    if (S.subtitles !== false) drawCaption(x, captionAt(sc, lt), W / 2, 1500, { family: FONT_UI, weight: "800", px: 88, minPx: 52, maxW: 900, fill: "#ffffff", active: "#ffd84a", stroke: "rgba(8,14,28,.92)", strokeW: 16, activeScale: 1.08, futureAlpha: .0, hideFuture: true });
  },
});
