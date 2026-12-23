/* 3D Story kit: one body that can be any animal or person. A soft skeleton (spine, head, limbs, tail) is wrapped in a
   smooth skin: a signed distance field turned into a mesh for each frame (surface nets). Every kind is the same list
   of numbers (kinds.js), so anything can turn into anything ("become"). Looks along +x, stands on y 0, a person is
   about 1.85 high. */
"use strict";
const BASE = { P: [0, .5], C: [.3, .5], N: [.4, .55], H: [.5, .6], rP: .15, rW: .15, rC: .15, rN: .1, zs: 1, hd: [.15, .15, .15], sn: .1, sr: .06, snY: -.25, snC: 0,
  ear: 0, earY: .3, earL: 1, eye: .04, eyeA: 35, eyeY: .18, brow: 0, nose: 0, arm: [.2, .2], ar: .05, hand: .05, leg: [.2, .2], lr: .06, foot: .1, sprawl: .08, shz: .12, hpz: .09,
  tail: 0, tr: .05, curl: 0, fin: 0, dorsal: 0, hair: 0, hairL: 0, beard: 0, cloth: 0, robe: 0, biped: 0, swim: 0, stride: .8, lift: .1, mouth: .05,
  horn: 0, antler: 0, tusk: 0, trunk: 0, beak: 0, mane: 0, hump: 0, shell: 0, wing: 0, spike: 0, stripes: 0, spots: 0, spotF: 11, tuft: 0, nhorn: 0, cape: 0, metal: 0, size: 1, legs: 1, arms: 1,
  body: "#888888", belly: "#dddddd", face: "#888888", limb: "#888888", legC: "", footC: "", sleeve: "", hairC: "#2a1a10", clothC: "#a8683a", hornC: "#e8dcc0", beakC: "#f0a030", patC: "#2a2018", capeC: "#b02a30", eyeC: "#5a3214" };
const COLOURS = ["body", "belly", "face", "limb", "legC", "footC", "sleeve", "hairC", "clothC", "hornC", "beakC", "patC", "capeC", "eyeC"];
/* the numbers of a kind, with every colour as linear rgb */
function species(o) { const s = { ...BASE, ...o }; if (!s.legC) s.legC = s.limb; if (!s.footC) s.footC = s.snC > .5 ? s.face : s.legC; if (!s.sleeve) s.sleeve = s.clothC; for (const k of COLOURS) if (typeof s[k] === "string") s[k] = lin(s[k]); return s; }
const mixSpecies = (a, b, k) => { const o = {}; for (const q in a) o[q] = Array.isArray(a[q]) ? a[q].map((v, i) => lerp(v, b[q][i], k)) : lerp(a[q], b[q], k); return o; };

/* ---------------------------------------------------------------- pose -> list of soft shapes */
/* two-bone limb: joint between a and b, bending toward side (dx, dy) */
function joint(a, b, l1, l2, bend) {
  const d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], L = Math.max(1e-4, Math.hypot(...d)), M = (l1 + l2) * .998;
  if (L > M) { const f = M / L; d.forEach((v, i) => { b[i] = a[i] + v * f; d[i] *= f; }); }
  const q = Math.min(L, M), x = (l1 * l1 - l2 * l2 + q * q) / (2 * q), h = Math.sqrt(Math.max(0, l1 * l1 - x * x)), u = d.map(v => v / q);
  const dot = bend[0] * u[0] + bend[1] * u[1] + bend[2] * u[2], n = bend.map((v, i) => v - dot * u[i]), nl = Math.max(1e-4, Math.hypot(...n));
  return a.map((v, i) => v + u[i] * x + n[i] / nl * h);
}
/* q: {phase, move 0..1, t, yaw, pitch, ground(dx,z)->height difference, lean, hands: [l, r] overrides {p, k}, sit} */
function pose(s, q) {
  const A = [], t = q.t, m = q.move, br = Math.sin(t * 2.6) * .006, w = (sw, off) => Math.sin(t * 9 + off) * sw * s.swim;
  const cone = (a, b, ra, rb, c, k = .05, zs = 1, o = {}) => A.push({ y: 0, a, b, ra, rb, c, k, zs, ...o });
  const bob = m * (s.biped * .025 * Math.cos(q.phase * 4 * Math.PI) + (1 - s.biped) * (1 - s.swim) * .018 * Math.cos(q.phase * 4 * Math.PI + 1)) + br;
  const sit = (q.sit || 0) * (1 - s.biped), up = sit * .32, back = sit * .16;
  const pt = s.stripes + s.spots > .02 ? 1 : 0, low = q.crouch || 0, bend = q.bend || 0;
  const P = [s.P[0], s.P[1] + bob * .8 - sit * .20 - low * (s.leg[0] + s.leg[1]) * .62, w(.05, 1.2)], C = [s.C[0] - back * 1.1, s.C[1] + bob + up * .55, w(.03, 0)], N = [s.N[0] - back * 1.7, s.N[1] + bob + up * .72, w(.02, -.6)], H = [s.H[0] - back * 1.8, s.H[1] + bob * 1.1 + up * .75, w(.02, -.9)];
  if (low) for (const v of [C, N, H]) v[1] -= low * (s.leg[0] + s.leg[1]) * .62;
  if (bend) for (const v of [C, N, H]) { const dx = v[0] - P[0], dy = v[1] - P[1], c = Math.cos(bend), n = Math.sin(bend); v[0] = P[0] + dx * c + dy * n; v[1] = P[1] - dx * n + dy * c; }
  const W = [lerp(P[0], C[0], .5), lerp(P[1], C[1], .5) - (1 - s.biped) * .01, w(.04, .6)];
  const tunic = s.cloth, bc = s.body.map((v, i) => lerp(v, s.clothC[i], tunic > .5 ? io((tunic - .5) * 2) : 0));
  cone(P, W, s.rP, s.rW, bc, .06, s.zs, { pt, be: tunic < .5 ? s.belly : null }); cone(W, C, s.rW, s.rC, bc, .06, s.zs, { pt, be: tunic < .5 ? s.belly : null });
  cone(C, N, s.rC * .82, s.rN, s.body, .07, s.zs, { pt, be: s.belly }); cone(N, H, s.rN, s.rN * .95, s.body, .06, s.zs, { pt, be: s.belly });
  if (s.biped > .3) cone([C[0], C[1] + .02, -s.shz * .75], [C[0], C[1] + .02, s.shz * .75], s.rC * .5, s.rC * .5, bc, .07);
  /* head: turns by yaw / pitch around H */
  const cy = Math.cos(q.yaw || 0), sy = Math.sin(q.yaw || 0), cp = Math.cos(q.pitch || 0), spi = Math.sin(q.pitch || 0), cr = Math.cos(q.roll || 0), sr = Math.sin(q.roll || 0);
  const hp = (x, y, z) => { const y0 = y * cr - z * sr, z0 = y * sr + z * cr, x1 = x * cp - y0 * spi, y1 = x * spi + y0 * cp; return [H[0] + x1 * cy - z0 * sy, H[1] + y1, H[2] + x1 * sy + z0 * cy]; };
  const [hx, hy, hz] = s.hd, ell = (c, r, col, k, o = {}) => A.push({ y: 1, a: c, r, c: col, k, cy, sy, cp, sp: spi, cr, sr, ...o });
  const skull = s.body.map((v, i) => lerp(v, s.face[i], s.beak > .02 || s.snC < .01 && s.cloth < .05 && s.hair < .05 ? 0 : s.biped));
  ell(H, [hx, hy, hz], skull, .05, { pt: pt * .8 });
  if (s.snC > .02) ell(hp(hx * .42, -hy * .02, 0), [hx * .66, hy * .72, hz * .78], s.body.map((v, i) => lerp(v, s.face[i], s.snC)), .015);  /* a pale face on a furry head */
  const mz = hp(hx * .62 + s.sn, hy * s.snY, 0); cone(hp(hx * .35, hy * s.snY, 0), mz, s.sr * 1.05, s.sr, s.face, .05);
  if (s.brow > .005) cone(hp(hx * .86, hy * (s.eyeY + .36), -hz * .42), hp(hx * .86, hy * (s.eyeY + .36), hz * .42), s.brow, s.brow, s.brow < .03 ? s.hairC : s.body, .02);
  if (s.nose > .003) { const nx = s.sn > .06 ? hx * .62 + s.sn + s.sr * .85 : hx * .98 + .01; A.push({ y: 0, a: hp(nx, hy * (s.sn > .06 ? s.snY + .28 : -.12), 0), b: hp(nx + .005, hy * (s.sn > .06 ? s.snY + .28 : -.2), 0), ra: s.nose * .8, rb: s.nose, c: s.sn > .1 ? s.hairC : s.face, k: .02, zs: 1 }); }
  if (s.ear > .01) for (const d of [-1, 1]) { ell(hp(-hx * .08, hy * s.earY + s.ear * (s.earL - 1) * .7, d * (hz * .92 + s.ear * .35)), [s.ear * .5, s.ear * s.earL, s.ear * .9], s.body, .02); ell(hp(-hx * .08 + s.ear * .3, hy * s.earY + s.ear * (s.earL - 1) * .7, d * (hz * .92 + s.ear * .45)), [s.ear * .28, s.ear * .66 * s.earL, s.ear * .55], s.face, .008); }
  if (s.hair > .05) { const h = s.hair; ell(hp(-hx * .24, hy * .26, 0), [hx * 1.0 * h, hy * .98 * h, hz * 1.1 * h], s.hairC, .012); const lg = Math.min(1, s.hairL * 2.5); ell(hp(-hx * .52, -hy * (.02 + .24 * lg), 0), [hx * .62 * h, hy * (.72 + .24 * lg) * h, hz * .94 * h], s.hairC, .03); ell(hp(hx * .42, hy * .78, hz * .2), [hx * .55 * h, hy * .3 * h, hz * .7 * h], s.hairC, .03); }
  /* legs and arms: feet stay planted while the body moves over them */
  const L = s.stride, duty = .62, g = q.ground || (() => 0);
  const step = (ph, lift) => { ph = ((ph % 1) + 1) % 1; const span = L * duty; return ph < duty ? [span * (.5 - ph / duty), 0] : [span * (-.5 + io((ph - duty) / (1 - duty))), Math.sin((ph - duty) / (1 - duty) * Math.PI) * lift]; };
  const hands = [];
  [-1, 1].forEach((d, i) => {
    if (s.legs < .3) { hands.push(hp(hx, -hy, d * hz)); return; }
    const hip = [P[0], P[1] - s.rP * .35, P[2] + d * s.hpz], [fx, fy] = step(q.phase + (d > 0 ? .5 : 0), s.lift), ank = .045 + s.lr * .25;
    const fz = d * (s.hpz + s.sprawl), foot = [hip[0] + fx * m + .02 + sit * .16, g(hip[0] + fx * m, fz) + fy * m + ank, fz + sit * d * .08];
    if (s.swim > .01) { const k = s.swim; foot[0] = lerp(foot[0], hip[0] - .10, k); foot[1] = lerp(foot[1], hip[1] - .09, k); foot[2] = lerp(foot[2], d * .12 + w(.02, d), k); }
    const kn = joint(hip, foot, s.leg[0], s.leg[1], [1 - s.sprawl * 2, .15, d * s.sprawl * 5]);
    const th = s.legC.map((v, j) => lerp(v, s.clothC[j], smooth(.2, .5, s.robe))), hem = s.legC.map((v, j) => lerp(v, s.clothC[j], smooth(.6, .9, s.robe)));
    cone(hip, kn, s.lr * 1.25, s.lr * .85, th, .05 + s.robe * .06, 1, { pt }); cone(kn, foot, s.lr * .85, s.lr * .6, hem, .03 + s.robe * .06);
    const roll = fy * m * 2.2; cone([foot[0] - .02, foot[1] - .01, foot[2]], [foot[0] + s.foot * (1 - roll * .6), foot[1] - ank * .55 - roll * .25 * s.foot * 3, foot[2] + d * s.foot * .12], s.lr * .6, s.lr * .52, s.footC, .03);
    if (s.arms < .3) { hands.push(hp(hx, -hy, d * hz)); return; }
    /* arm: front leg on all fours, swinging arm when upright */
    const sh = [C[0] + (1 - s.biped) * .03, C[1] - s.rC * (.35 - s.biped * .55), C[2] + d * s.shz], [ax, ay] = step(q.phase + (d > 0 ? .25 : .75), s.lift), al = s.arm[0] + s.arm[1];
    const hz2 = d * (s.shz + s.sprawl), gnd = [sh[0] + ax * m + .03, g(sh[0] + ax * m, hz2) + ay * m + s.hand * .75, hz2];
    const sw = Math.sin(q.phase * 2 * Math.PI + (d > 0 ? Math.PI : 0) + Math.PI / 2) * .55 * m, air = [sh[0] + Math.sin(sw) * al * .86 + .06, sh[1] - Math.cos(sw) * al * .9, sh[2] + d * .06];
    let hnd = gnd.map((v, j) => lerp(v, air[j], io(s.biped)));
    if (sit > 0) { const rest = [sh[0] + .20, foot[1] + .16, d * .14]; hnd = hnd.map((v, j) => lerp(v, rest[j], sit)); }
    if (s.swim > .01) { const k = s.swim; hnd = [sh[0] - .10, sh[1] - .10 + Math.sin(t * 6 + d) * .04, d * .24].map((v, j) => lerp(hnd[j], v, k)); }
    const ov = (q.hands || [])[i]; if (ov && ov.k > 0) { const T = typeof ov.p === "function" ? ov.p(sh, hp) : ov.p; hnd = hnd.map((v, j) => lerp(v, T[j], ov.k)); }
    const el = joint(sh, hnd, s.arm[0], s.arm[1], [-1 + s.swim, -.25 * s.biped, d * (.25 + s.sprawl * 5 + (ov?.k || 0) * .9)]);
    const sl = s.limb.map((v, j) => lerp(v, s.sleeve[j], tunic > .75 ? io((tunic - .75) * 4) : 0));
    cone(sh, el, s.ar * 1.2, s.ar * .9, s.limb, .045); if (tunic > .75) { const long = s.robe > .3 ? 1 : .55; cone(sh, sh.map((v, j) => lerp(v, el[j], long)), s.ar * 1.45, s.ar * 1.5, sl, .03); }
    if (s.robe > .3) cone(el, hnd.map((v, j) => lerp(el[j], v, .8)), s.ar * 1.4, s.ar * 1.7, sl, .02);
    cone(el, hnd, s.ar * .92, s.ar * .7, s.limb, .03);
    const u = hnd.map((v, j) => v - el[j]), ul = Math.max(.001, Math.hypot(...u)), tip = hnd.map((v, j) => v + u[j] / ul * s.hand * .8);
    cone(hnd, tip, s.hand * .85, s.hand * .72, s.snC > .5 ? s.face : s.limb, .025); hands.push(tip);
  });
  if (s.cloth > .05) { const h = s.cloth; cone([P[0], P[1] + .06, 0], [P[0] + .01, P[1] - .17 * h, 0], s.rP * 1.02, s.rP * (.98 + .2 * h), s.clothC, .03, .95);
    if (s.robe > .05) cone([P[0], P[1], 0], [P[0], lerp(P[1], .1, s.robe), 0], s.rP * 1.02, s.rP * (1.05 + .5 * s.robe), s.clothC, .03, .95); }
  if (tunic > .6) A.push({ y: 2, a: [P[0] * .7 + W[0] * .3, P[1] * .62 + W[1] * .38, 0], R: s.rW * 1.08, r: .02, c: lin("#5a3520"), k: .008 });  /* a belt */
  /* what makes a kind: horns, trunk, beak, mane, hump, shell, wings ... each grows from nothing when one becomes another */
  const col = (a, b, k) => a.map((v, i) => lerp(v, b[i], k));
  if (s.horn > .02) for (const d of [-1, 1]) { const h = s.horn, a = hp(-hx * .1, hy * .72, d * hz * .55), b = hp(-hx * .1 - h * .1, hy * .8 + h * .45, d * (hz * .7 + h * .4)), c = hp(hx * .2, hy * .8 + h, d * (hz * .7 + h * .32)); cone(a, b, .022 + h * .1, .016 + h * .07, s.hornC, .015); cone(b, c, .016 + h * .07, .013, s.hornC, .01); }
  if (s.nhorn > .02) { const m0 = hx * .62 + s.sn; cone(hp(m0 + s.sr * .3, hy * s.snY + s.sr * .6, 0), hp(m0 + s.sr * .3 + s.nhorn * .45, hy * s.snY + s.sr * .7 + s.nhorn, 0), .02 + s.nhorn * .2, .012, s.hornC, .012); }
  if (s.antler > .02) for (const d of [-1, 1]) { const h = s.antler, a = hp(-hx * .1, hy * .8, d * hz * .45), b = hp(-hx * .5, hy * .8 + h * .55, d * (hz * .5 + h * .4)), c = hp(hx * .1, hy * .8 + h, d * (hz * .5 + h * .55)); cone(a, b, .024, .02, s.hornC, .01); cone(b, c, .02, .014, s.hornC, .01); cone(b, hp(hx * .5, hy + h * .6, d * (hz * .5 + h * .35)), .018, .014, s.hornC, .01); cone(hp(-hx * .3, hy * .8 + h * .3, d * (hz * .5 + h * .22)), hp(hx * .5, hy * .8 + h * .38, d * (hz * .5 + h * .2)), .018, .014, s.hornC, .01); }
  if (s.tusk > .02) for (const d of [-1, 1]) { const a = hp(hx * .75, -hy * .5, d * hz * .45), b = hp(hx * 1.0 + s.tusk * .7, -hy * .75 - s.tusk * .25, d * hz * .55), c = hp(hx + s.tusk, -hy * .5 + s.tusk * .1, d * hz * .5); cone(a, b, .028, .022, s.hornC, .01); cone(b, c, .022, .013, s.hornC, .01); }
  if (s.trunk > .02) { let a = hp(hx * .8, -hy * .15, 0), r0 = hz * .42; const n = 6, up = q.trunk || 0; for (let j = 0; j < n; j++) { const u = (j + 1) / n, an = lerp(-1.35, 1.1 * u, up) + Math.sin(t * 1.6 + u * 3) * .12 * u + (u > .7 ? .5 : 0), l = s.trunk / n, b = [a[0] + Math.cos(an) * l * cy, a[1] + Math.sin(an) * l, a[2] + Math.cos(an) * l * sy], r2 = r0 * .84; cone(a, b, r0, r2, s.body, .03); a = b; r0 = r2; } }
  if (s.beak > .02) { const o = (q.talk || 0) * .3, b = s.beak; for (const e of [1, -1]) cone(hp(hx * .75, -hy * .12 + e * .012, 0), hp(hx * .8 + b, -hy * (.28 + (e < 0 ? o * 1.6 : 0)), 0), .035 + b * .22, .012, s.beakC, .012); }
  if (s.mane > .02) { const m2 = s.mane; ell(hp(-hx * .45, -hy * .1, 0), [hx * (.8 + m2 * .1), hy * (1 + m2 * .55), hz * (1 + m2 * .55)], s.hairC, .03); ell([lerp(N[0], C[0], .4), N[1] - .04, 0], [s.rN * (1 + m2 * .4), s.rN * (1.1 + m2 * .7), s.rN * (1.1 + m2 * .6)], s.hairC, .04); }
  if (s.hump > .02) A.push({ y: 1, a: [W[0], W[1] + s.rW * .8, W[2]], r: [.16, s.hump, .12], c: s.body, k: .08, cy: 1, sy: 0, cp: 1, sp: 0, cr: 1, sr: 0 });
  if (s.shell > .02) A.push({ y: 1, a: [W[0], W[1] + s.rW * .25, W[2]], r: [s.shell, s.shell * .62, s.shell * .8], c: s.clothC, k: .02, pt: 1, cy: 1, sy: 0, cp: 1, sp: 0, cr: 1, sr: 0 });
  if (s.spike > .02) for (let j = 0; j < 7; j++) { const u = j / 6, x = lerp(P[0] - s.rP * .4, N[0], u), y = lerp(P[1] + s.rP, N[1] + s.rN, u) - .02 + Math.sin(u * Math.PI) * (s.rW - s.rP) * .5; cone([x, y - .02, 0], [x - s.spike * .3, y + s.spike * (.6 + .4 * Math.sin(u * Math.PI)), 0], .02 + s.spike * .28, .006, s.hornC, .012, .5); }
  if (s.cape > .05) for (let j = 0; j < 4; j++) { const u = j / 3, v = (j + 1) / 3; if (j < 3) cone([C[0] - s.rC - u * .16 - m * u * .3, lerp(C[1] + .05, P[1] - .42, u), 0], [C[0] - s.rC - v * .16 - m * v * .3 + Math.sin(t * 5 + v * 3) * .03, lerp(C[1] + .05, P[1] - .42, v), 0], .035 * s.cape, .04 * s.cape, s.capeC, .02, 5 + u); }
  if (s.wing > .05 && s.biped > .5 && s.robe + s.cloth > .5) { /* people carry big feathered wings, half open */
    const beat = Math.sin(t * (q.flap ? 9 : 1.6)) * (q.flap ? .35 : .06), L2 = s.wing;
    for (const d of [-1, 1]) for (let j = 0; j < 5; j++) { const an = .25 + j * .4 + beat * (1 - j * .1), l = L2 * (1 - j * .12), sh = [C[0] - s.rC * .75, C[1] + s.rC * (.6 - j * .16), d * s.rC * .45], dir = [-.5 * Math.sin(an) - .12, Math.cos(an), d * .85 * Math.sin(an) + d * .1], at = k => sh.map((v, n) => v + dir[n] * l * k); cone(sh, at(.55), .06, .1, s.patC, .06); cone(at(.55), at(1), .1, .055, s.patC, .06); }
  } else if (s.wing > .05) for (const d of [-1, 1]) { const f = q.flap ?? 0, an = lerp(-1.15, Math.sin(t * (q.flapRate || 9)) * .8, f), L2 = s.wing, sh = [C[0] - .02, C[1] + s.rC * .45, d * s.rC * .7], up = [Math.sin(an), Math.cos(an)], fold = 1 - f; let a = sh; for (let j = 0; j < 3; j++) { const l = L2 / 3, b = [a[0] - (fold * .8 + .12) * l, a[1] + up[0] * l * (f > .5 ? 1 : .35), a[2] + d * up[1] * l * (f > .1 ? 1 : .2)]; cone([a[0] - .05 * L2, a[1], a[2]], [b[0] - .05 * L2, b[1], b[2]], .05 + L2 * .05, .04 + L2 * .035, j === 2 ? s.patC : s.sleeve, .04); cone([a[0] - .2 * L2, a[1], a[2]], [b[0] - .22 * L2, b[1], b[2]], .035 + L2 * .035, .03 + L2 * .03, j ? s.patC : s.sleeve, .05); a = b; } }
  if (s.hairL > .05) { const l = s.hairL; cone(hp(-hx * .7, hy * .1, 0), [H[0] - hx * .95, H[1] - hy * .8 - l * .5, 0], hz * .85, hz * .6, s.hairC, .04, 1.05); }
  if (s.beard > .05) { const b = s.beard; ell(hp(hx * .55, -hy * (.62 + b * .3), 0), [hx * .5, hy * (.3 + b * .5), hz * .62], s.hairC, .02); }
  /* tail */
  if (s.tail > .02) {
    let a = [P[0] - s.rP * .55, P[1] + s.rP * .15, P[2]], ang = Math.PI + (s.curl > .5 ? -.2 : .12), n = 8, r = s.tr; const l = s.tail / n;
    for (let j = 0; j < n; j++) {
      ang += s.curl > .5 ? (j < 4 ? -.24 : .62) * s.curl + Math.sin(t * 2 + j * .5) * .05 : s.curl * -.12; const sway = (s.swim ? Math.sin(t * 9 + 1.6 + j * .45) * .055 * s.swim : 0) + (1 - s.swim) * Math.sin(t * 3 + j * .5) * .02;
      const b = [a[0] + Math.cos(ang) * l, a[1] + Math.sin(ang) * l, a[2] + sway], r2 = r * (j < n - 1 ? .91 : .8); cone(a, b, r, r2, j === n - 1 && s.tuft > .3 ? s.patC : s.body, .025, lerp(1, .6, s.fin), { pt }); a = b; r = r2;
    }
    if (s.fin > .05) for (const d of [-1, 1]) A.push({ y: 1, a: [a[0] - .05 * s.fin, a[1] + d * .11 * s.fin, a[2]], r: [.075 * s.fin + .02, .15 * s.fin + .01, .022], c: s.limb, k: .03, cy: 1, sy: 0, cp: Math.cos(d * .75), sp: Math.sin(d * .75), cr: 1, sr: 0 });
  }
  if (s.dorsal > .05) A.push({ y: 1, a: [W[0] + .02, W[1] + s.rW * .95, W[2]], r: [.17 * s.dorsal + .02, .13 * s.dorsal + .01, .022], c: s.limb, k: .03, cy: 1, sy: 0, cp: Math.cos(-.35), sp: Math.sin(-.35), cr: 1, sr: 0 });
  const E = [-1, 1].map(d => { const a = s.eyeA * Math.PI / 180; return { from: hp(0, hy * s.eyeY, 0), to: hp(Math.cos(a), hy * s.eyeY + (s.eyeY > .5 ? .35 : 0), d * Math.sin(a)), r: s.eye }; });
  const mo = { from: hp(hx * .2, hy * (s.snY - .1), 0), to: hp(1.2, hy * (s.snY - (s.sn > .06 ? .22 : .06)) - (s.sn > .06 ? .28 : .02), 0), up: hp(0, 1, 0).map((v, i) => v - H[i]), w: s.beak > .05 || s.trunk > .1 ? 0 : s.mouth };
  return { A, E, mo, hands, H, hp, P, C };
}

/* ---------------------------------------------------------------- distance + skin mesh */
function dist(p, x, y, z) {
  if (p.y === 0) {
    const zs = p.zs, ax = p.a[0], ay = p.a[1], az = p.a[2], bx = p.b[0] - ax, by = p.b[1] - ay, bz = (p.b[2] - az) / zs, X = x - ax, Y = y - ay, Z = (z - az) / zs;
    const h = clamp((X * bx + Y * by + Z * bz) / (bx * bx + by * by + bz * bz + 1e-9)), dx = X - bx * h, dy = Y - by * h, dz = Z - bz * h;
    return (Math.sqrt(dx * dx + dy * dy + dz * dz) - (p.ra + (p.rb - p.ra) * h)) * (zs < 1 ? .5 + zs * .5 : 1);
  }
  if (p.y === 2) { const X = x - p.a[0], Y = y - p.a[1], Z = z - p.a[2], q = Math.hypot(X, Z) - p.R; return Math.hypot(q, Y) - p.r; }
  let X = x - p.a[0], Y = y - p.a[1], Z = z - p.a[2];
  const x1 = X * p.cy + Z * p.sy, z1 = -X * p.sy + Z * p.cy, x2 = x1 * p.cp + Y * p.sp, y2 = -x1 * p.sp + Y * p.cp, y3 = y2 * p.cr + z1 * p.sr, z3 = -y2 * p.sr + z1 * p.cr;
  const r = p.r, a = x2 / r[0], b = y3 / r[1], c = z3 / r[2], k0 = Math.sqrt(a * a + b * b + c * c), k1 = Math.sqrt(a * a / (r[0] * r[0]) + b * b / (r[1] * r[1]) + c * c / (r[2] * r[2]));
  return k1 < 1e-9 ? -Math.min(...r) : k0 * (k0 - 1) / k1;
}
function field(A, x, y, z) { let d = 9; for (let i = 0; i < A.length; i++) { const p = A[i], e = dist(p, x, y, z), k = p.k, h = Math.max(k - Math.abs(d - e), 0) / k; d = Math.min(d, e) - h * h * k * .25; } return d; }
function tint(A, x, y, z, ny, out, pat) {
  let r = 0, g = 0, b = 0, w = 0;
  for (const p of A) { const q = Math.exp(-dist(p, x, y, z) / .009), u = p.be ? io((-ny - .05) / .6) : 0, c = p.c, e = p.be || c; let pc = null; if (p.pt && pat) { const v = pat[0] * smooth(.1, .5, Math.sin(x * 30 + Math.sin(y * 11 + z * 9) * 1.3) - .15) + pat[1] * smooth(.62, .7, noise2(x * pat[3] + 5, y * pat[3] * .9 + z * pat[3] + 40)); pc = clamp(v) * p.pt * (1 - u * .7); }
    if (pc) { const P2 = pat[2], a0 = lerp(lerp(c[0], e[0], u), P2[0], pc), a1 = lerp(lerp(c[1], e[1], u), P2[1], pc), a2 = lerp(lerp(c[2], e[2], u), P2[2], pc); w += q; r += q * a0; g += q * a1; b += q * a2; continue; }
    w += q; r += q * (c[0] + (e[0] - c[0]) * u); g += q * (c[1] + (e[1] - c[1]) * u); b += q * (c[2] + (e[2] - c[2]) * u); }
  out[0] = r / w; out[1] = g / w; out[2] = b / w;
}
/* march from "from" toward "to" until outside the skin */
function surface(A, from, to) { const d = to.map((v, i) => v - from[i]), l = Math.hypot(...d), u = d.map(v => v / l); let s = 0; for (let i = 0; i < 60; i++) { const e = field(A, from[0] + u[0] * s, from[1] + u[1] * s, from[2] + u[2] * s); if (e > -.0015) break; s += Math.max(.003, -e * .7); } return { p: from.map((v, i) => v + u[i] * s), u }; }
function skin(A, cell, pat) {
  let lo = [9, 9, 9], hi = [-9, -9, -9];
  for (const p of A) { const R = p.y === 0 ? Math.max(p.ra, p.rb) : p.y === 2 ? p.R + p.r : Math.max(...p.r); for (const q of p.y === 0 ? [p.a, p.b] : [p.a]) for (let i = 0; i < 3; i++) { lo[i] = Math.min(lo[i], q[i] - R); hi[i] = Math.max(hi[i], q[i] + R); } }
  const n = lo.map((v, i) => Math.ceil((hi[i] - v) / cell) + 5), o = lo.map(v => v - 2 * cell), [nx, ny, nz] = n, F = new Float32Array(nx * ny * nz).fill(1), B = 6, half = B * cell * .5, R = half * 1.74;
  for (let bz = 0; bz < nz; bz += B) for (let by = 0; by < ny; by += B) for (let bx = 0; bx < nx; bx += B) {
    const X = o[0] + bx * cell + half, Y = o[1] + by * cell + half, Z = o[2] + bz * cell + half; let m = 9; const D = A.map(p => { const e = dist(p, X, Y, Z); if (e < m) m = e; return e; });
    if (m > R * 1.5 + .05) continue;
    const S = A.filter((p, i) => D[i] < m + 2.4 * R + p.k);
    for (let k = bz; k < Math.min(nz, bz + B); k++) for (let j = by; j < Math.min(ny, by + B); j++) for (let i = bx; i < Math.min(nx, bx + B); i++) F[i + nx * (j + ny * k)] = field(S, o[0] + i * cell, o[1] + j * cell, o[2] + k * cell);
  }
  const id = new Int32Array(nx * ny * nz).fill(-1), pos = [], idx = [], sx = 1, sY = nx, sz = nx * ny, C = [0, sx, sY, sx + sY, sz, sx + sz, sY + sz, sx + sY + sz], Ed = [[0, 1], [2, 3], [4, 5], [6, 7], [0, 2], [1, 3], [4, 6], [5, 7], [0, 4], [1, 5], [2, 6], [3, 7]];
  for (let k = 0; k < nz - 1; k++) for (let j = 0; j < ny - 1; j++) for (let i = 0; i < nx - 1; i++) {
    const q = i + nx * (j + ny * k); let mask = 0; for (let c = 0; c < 8; c++) if (F[q + C[c]] < 0) mask |= 1 << c; if (!mask || mask === 255) continue;
    let x = 0, y = 0, z = 0, m = 0;
    for (const [a, b] of Ed) { if ((mask >> a & 1) === (mask >> b & 1)) continue; const fa = F[q + C[a]], u = fa / (fa - F[q + C[b]]); x += (a & 1) + ((b & 1) - (a & 1)) * u; y += (a >> 1 & 1) + ((b >> 1 & 1) - (a >> 1 & 1)) * u; z += (a >> 2) + ((b >> 2) - (a >> 2)) * u; m++; }
    id[q] = pos.length / 3; pos.push(o[0] + (i + x / m) * cell, o[1] + (j + y / m) * cell, o[2] + (k + z / m) * cell);
  }
  const quad = (a, b, c, d, f) => { if (a < 0 || b < 0 || c < 0 || d < 0) return; f ? idx.push(a, b, c, a, c, d) : idx.push(a, c, b, a, d, c); };
  for (let k = 1; k < nz - 1; k++) for (let j = 1; j < ny - 1; j++) for (let i = 1; i < nx - 1; i++) {
    const q = i + nx * (j + ny * k), f = F[q] < 0;
    if (f !== F[q + sx] < 0) quad(id[q - sY - sz], id[q - sz], id[q], id[q - sY], f);
    if (f !== F[q + sY] < 0) quad(id[q - sx - sz], id[q - sx], id[q], id[q - sz], f);
    if (f !== F[q + sz] < 0) quad(id[q - sx - sY], id[q - sY], id[q], id[q - sx], f);
  }
  const N = new Float32Array(pos.length), K = new Float32Array(pos.length), c = [0, 0, 0], e = .006;
  for (let v = 0; v < pos.length; v += 3) {
    const x = pos[v], y = pos[v + 1], z = pos[v + 2], S = A.filter(p => dist(p, x, y, z) < .14);
    let a = field(S, x + e, y, z) - field(S, x - e, y, z), b = field(S, x, y + e, z) - field(S, x, y - e, z), d = field(S, x, y, z + e) - field(S, x, y, z - e); const l = Math.hypot(a, b, d) || 1; a /= l; b /= l; d /= l;
    N[v] = a; N[v + 1] = b; N[v + 2] = d; tint(S.length ? S : A, x, y, z, b, c, pat); K[v] = c[0]; K[v + 1] = c[1]; K[v + 2] = c[2];
  }
  const G = new THREE.BufferGeometry(); G.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); G.setAttribute("normal", new THREE.BufferAttribute(N, 3)); G.setAttribute("color", new THREE.BufferAttribute(K, 3)); G.setIndex(idx); return G;
}

/* ---------------------------------------------------------------- a living creature in the scene */
const HATS = {
  crown: () => merge([part(new THREE.CylinderGeometry(1.02, .95, .42, 24, 1, true), "#f0b429", mat4(0, .2, 0)), ...Array.from({ length: 7 }, (_, i) => part(new THREE.ConeGeometry(.2, .42, 6), "#ffcf4a", mat4(Math.cos(i * .8976) * .98, .55, Math.sin(i * .8976) * .98))), ...Array.from({ length: 7 }, (_, i) => part(new THREE.SphereGeometry(.08, 8, 6), i % 2 ? "#e0384a" : "#4aa0e8", mat4(Math.cos(i * .8976) * 1.02, .22, Math.sin(i * .8976) * 1.02)))]),
  helmet: () => merge([part(new THREE.SphereGeometry(1.16, 28, 16, 0, 6.29, 0, 1.75), "#8f9aa8", mat4(0, -.12, 0), "#d5dde6"), part(new THREE.TorusGeometry(1.14, .09, 8, 28), "#6c7684", mat4(0, .08, 0, 1, 1, 1, Math.PI / 2)), part(new THREE.CylinderGeometry(.05, .3, .5, 10), "#c23a3a", mat4(0, 1.2, 0))]),
  hardhat: () => merge([part(new THREE.SphereGeometry(1.12, 28, 14, 0, 6.29, 0, 1.6), "#f2b31c", mat4(0, .02, 0), "#ffd34a"), part(new THREE.CylinderGeometry(1.42, 1.42, .08, 28), "#f2b31c", mat4(.14, .06, 0))]),
  cap: () => merge([part(new THREE.SphereGeometry(1.1, 28, 14, 0, 6.29, 0, 1.6), "#3b6fd0", mat4(0, .04, 0)), part(new THREE.CylinderGeometry(.8, .8, .08, 24), "#2c55a8", mat4(.8, .1, 0, 1, 1, .9))]),
  straw: () => merge([part(new THREE.CylinderGeometry(1.95, 2.05, .08, 32), "#dcb566", mat4(0, .1, 0)), part(new THREE.CylinderGeometry(.75, 1.02, .75, 24), "#e8c67c", mat4(0, .45, 0)), part(new THREE.CylinderGeometry(1.04, 1.05, .16, 24), "#a8432f", mat4(0, .2, 0))]),
  tophat: () => merge([part(new THREE.CylinderGeometry(1.6, 1.6, .08, 32), "#20222a", mat4(0, .1, 0)), part(new THREE.CylinderGeometry(1.0, .95, 1.3, 28), "#262932", mat4(0, .72, 0)), part(new THREE.CylinderGeometry(1.0, 1.0, .22, 28), "#a8323a", mat4(0, .26, 0))]),
  wizard: () => merge([part(new THREE.CylinderGeometry(1.8, 1.85, .08, 32), "#4a3a8a", mat4(0, .1, 0)), part(new THREE.ConeGeometry(1.0, 2.3, 24), "#5a48a8", mat4(-.1, 1.2, 0, 1, 1, 1, 0, 0, .1)), part(new THREE.CylinderGeometry(1.0, 1.05, .2, 24), "#e8b83a", mat4(0, .24, 0))]),
  turban: () => merge([0, 1, 2, 3].map(i => part(new THREE.TorusGeometry(.92 - i * .16, .3, 10, 28), i % 2 ? "#e07a2c" : "#f0913c", mat4(0, .1 + i * .26, 0, 1, 1, 1, Math.PI / 2 + .12 * (i % 2 ? 1 : -1))))),
  headband: () => part(new THREE.TorusGeometry(1.03, .1, 8, 28), "#c8323a", mat4(0, .3, 0, 1, 1, 1, Math.PI / 2 - .1)),
  bubble: () => part(new THREE.SphereGeometry(1.5, 28, 20), "#dff2ff", mat4(0, -.1, 0)),
  halo: () => part(new THREE.TorusGeometry(.8, .07, 8, 32), "#ffe27a", mat4(0, 1.05, 0, 1, 1, 1, Math.PI / 2)) };
class Creature {
  constructor(cell = .02) {
    this.cell = cell; this.g = new THREE.Group();
    this.mat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .62 });
    this.mesh = new THREE.Mesh(new THREE.BufferGeometry(), this.mat); this.mesh.castShadow = this.mesh.receiveShadow = true; this.mesh.frustumCulled = false; this.g.add(this.mesh);
    const M = (c, r, o = {}) => new THREE.MeshStandardMaterial({ color: c, roughness: r, ...o }), ball = Creature.ball || (Creature.ball = new THREE.SphereGeometry(1, 24, 16)); this.iris = M("#5a3214", .2);
    this.eyes = [0, 1].map(() => { const e = new THREE.Group(), white = new THREE.Mesh(ball, M("#ffffff", .15)), iris = new THREE.Mesh(ball, this.iris), pup = new THREE.Mesh(ball, M("#050505", .1)), hi = new THREE.Mesh(ball, new THREE.MeshBasicMaterial({ color: "#ffffff" })); iris.scale.set(.62, .62, .3); iris.position.z = .78; pup.scale.set(.38, .38, .2); pup.position.z = .97; hi.scale.setScalar(.14); hi.position.set(.2, .25, 1.12); e.add(white, iris, pup, hi); this.g.add(e); return e; });
    this.brows = [0, 1].map(() => { const b = new THREE.Mesh(Creature.bar || (Creature.bar = new THREE.CapsuleGeometry(.13, .9, 4, 10).rotateZ(Math.PI / 2)), M("#2a1a10", .8)); this.g.add(b); return b; });
    this.mouth = new THREE.Mesh(new THREE.BufferGeometry(), M("#3a120e", .7)); this.mouth.frustumCulled = false; this.g.add(this.mouth);
    this.open = new THREE.Mesh(ball, M("#4a1216", .6)); this.g.add(this.open); this.hat = null; this.hatName = "";
  }
  wear(name) { if (name === this.hatName) return; if (this.hat) this.g.remove(this.hat); this.hat = null; this.hatName = name; if (!HATS[name]) return; this.hat = new THREE.Mesh(HATS[name](), name === "bubble" ? matte({ transparent: true, opacity: .28, roughness: .05, depthWrite: false }) : matte({ roughness: ["crown", "helmet"].includes(name) ? .3 : .75, metalness: ["crown", "helmet"].includes(name) ? .35 : 0, ...(name === "halo" ? { emissive: "#ffe27a", emissiveIntensity: 1 } : {}) })); this.hat.castShadow = name !== "bubble"; this.g.add(this.hat); }
  /* q: how it stands and moves (pose), plus blink, look: a point it looks at, feel, talk 0..1 */
  update(s, q) {
    const p = pose(s, q); this.p = p; this.s = s; this.mesh.geometry.dispose(); this.mesh.geometry = skin(p.A, this.cell, s.stripes + s.spots > .02 ? [s.stripes, s.spots, s.patC, s.spotF] : null);
    this.mat.metalness = s.metal * .3; this.mat.roughness = lerp(.62, .28, s.metal); this.iris.color.setRGB(...s.eyeC);
    const blink = q.blink ?? (((q.t + (q.seed || 0) * 1.7 + 1.3) % 3.1) < .13 ? 0 : 1), feel = q.feel || "", wide = feel === "scared" || feel === "surprised" ? 1.2 : 1, lid = feel === "angry" ? .78 : feel === "sad" || feel === "thinking" ? .84 : 1;
    this.eyes.forEach((e, i) => {
      const h = p.E[i], f = surface(p.A, h.from, h.to), r = Math.max(.0001, h.r * wide), d = i ? 1 : -1, n = V3(...f.u); e.position.set(...f.p.map((v, j) => v - f.u[j] * r * .42)); const look = n.clone(); if (q.look) look.lerp(V3(...q.look).sub(e.position).normalize(), .5);
      e.quaternion.setFromUnitVectors(V3(0, 0, 1), look.normalize()); { const m = new THREE.Matrix4().lookAt(look, V3(0, 0, 0), V3(0, 1, 0)); e.quaternion.setFromRotationMatrix(m); } e.scale.set(r, r * Math.max(.08, Math.min(blink, lid)), r);
      const b = this.brows[i], show = s.beak < .05 && s.hd[1] > .1 && s.eyeA < 60 && s.brow < .03; b.visible = show; if (!show) return;
      const up = feel === "surprised" || feel === "scared" ? .75 : feel === "angry" ? -.05 : feel === "sad" ? .35 : .3, tilt = feel === "angry" ? -.5 : feel === "sad" || feel === "scared" ? .4 : feel === "thinking" ? (i ? -.3 : .15) : 0;
      const at = surface(p.A, h.from, h.to.map((v, j) => v + p.mo.up[j] * (2.6 + up * 1.6) * r / Math.max(.05, V3(...p.mo.up).length()) * 2.4)); b.position.set(...at.p); const N = V3(...at.u), U = V3(...p.mo.up).normalize(), X = V3(0, 0, 0).crossVectors(U, N).normalize(), Y = V3(0, 0, 0).crossVectors(N, X); b.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(X, Y, N)); b.rotateZ(tilt * d); b.scale.set(r * 1.5, r * 1.3, r * .9); b.material.color.setRGB(...(s.hair > .3 || s.mane > .2 ? s.hairC : s.body).map(v => v * .55));
    });
    const w = p.mo.w, talk = q.talk || 0, smile = { happy: 1.5, proud: 1.2, sad: -1, scared: -.7, angry: -.9, surprised: .1, thinking: .15 }[feel] ?? 1; this.mouth.visible = w > .004; this.open.visible = w > .004 && (talk > .06 || feel === "surprised" || feel === "scared");
    if (w > .004) {
      const f0 = V3(...p.mo.from), n = V3(...p.mo.to).sub(f0).normalize(), xa = V3(0, 0, 0).crossVectors(V3(...p.mo.up).normalize(), n).normalize(), ya = V3(0, 0, 0).crossVectors(n, xa), base = surface(p.A, p.mo.from, p.mo.to), R = V3(...base.p).distanceTo(f0), pts = [];
      for (let i = 0; i <= 8; i++) { const u = i / 4 - 1, tgt = f0.clone().addScaledVector(n, R).addScaledVector(xa, u * w).addScaledVector(ya, u * u * w * .42 * smile); pts.push(V3(...surface(p.A, p.mo.from, tgt.sub(f0).multiplyScalar(4).add(f0).toArray()).p)); }
      this.mouth.geometry.dispose(); this.mouth.geometry = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 20, w * .1 + .001, 6);
      const o = Math.max(talk, feel === "surprised" || feel === "scared" ? .5 : 0); this.open.position.set(...base.p); this.open.position.addScaledVector(ya, w * .06); this.open.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(xa, ya, n)); this.open.scale.set(w * (.62 - o * .12), w * (.1 + o * .42), w * .14);
    }
    if (this.hat) { const [hx, hy, hz] = s.hd, big = 1 + .12 * Math.min(1, s.hair), c = V3(...p.hp(-hx * .1, hy * (this.hatName === "bubble" ? 0 : this.hatName === "helmet" ? .58 : .42), 0)), X = V3(...p.hp(1, 0, 0)).sub(V3(...p.H)), Y = V3(...p.hp(0, 1, 0)).sub(V3(...p.H)), Z = V3(0, 0, 0).crossVectors(X, Y); this.hat.position.copy(c); this.hat.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(X.normalize(), Y.normalize(), Z.normalize())); const k = this.hatName === "bubble" ? 1.05 : big; this.hat.scale.set(hx * k * 1.04, hy * k * .9, hz * k * 1.06); }
  }
}
