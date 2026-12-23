/* ClipPilot Create: movement shared by the looks (the plan comes from clipper/create/moves.py).
   MV.cam        the camera of a scene at lt: cuts, pushes, pans, tilts, shake when the action strikes
   MV.stage      acts out a scene with its one or two props (any drawing function)
   MV.solo       a list shown one item at a time;  MV.follow: a camera that goes to the item being spoken about
   MV.transition turns the last frame of one scene into the next scene
   Everything is a pure function of time. Uses nothing from common.js, so that the classic engine can load it too. */
"use strict";
const MV = (() => {
  const W = 1080, H = 1920, TAU = Math.PI * 2;
  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v)), lerp = (a, b, t) => a + (b - a) * t;
  const io = t => { t = clamp(t); return t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };
  const out = t => 1 - Math.pow(1 - clamp(t), 3), inn = t => Math.pow(clamp(t), 3);
  const back = t => { t = clamp(t); return 1 + 2.70158 * Math.pow(t - 1, 3) + 1.70158 * Math.pow(t - 1, 2); };
  const wob = (a, f = 16, d = 6) => a < 0 ? 0 : Math.exp(-d * a) * Math.cos(f * a);  /* a spring that rings out */
  const ran = (a, b = 0) => { let h = Math.imul(a + 7 | 0, 374761393) + Math.imul(b + 3 | 0, 668265263) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; };

  /* ---------------------------------------------------------------- camera */
  const FRAME = { wide: { z: 1 }, mid: { z: 1.14 }, close: { z: 1.42 }, tilt: { z: 1.24, r: .065 }, low: { z: 1.16, y: -46 }, high: { z: 1.08, y: 44 } };
  const STRIKES = { hit: 1, fall: .8, burst: 1, become: .5, meet: .6, grow: .4 };
  function shotAt(sc, lt, dur) {
    const s = sc.shots || []; let k = 0;
    while (k + 1 < s.length && lt >= s[k + 1].t) k++;
    if (!s.length) return null;
    const end = k + 1 < s.length ? s[k + 1].t : dur, len = Math.max(.4, end - s[k].t);
    return { ...s[k], k: clamp((lt - s[k].t) / len), age: lt - s[k].t, len, n: k };
  }
  /* shake after the action strikes (and when something heavy lands) */
  function shake(sc, lt) {
    const a = lt - (sc.act === "drop" ? .42 - (sc._pre || 0) : sc.act === "fall" ? (sc.hit || 0) + .5 : sc.hit || 0), p = sc.act === "drop" ? .7 : STRIKES[sc.act] || 0;
    if (!p || a < 0 || a > .6) return [0, 0, 0];
    const e = Math.exp(-7 * a) * p;
    return [Math.sin(a * 71) * 26 * e, Math.cos(a * 83) * 30 * e, Math.sin(a * 59) * .014 * e];
  }
  /* {x, y: where it looks away from the middle, z: zoom, r: roll}. free: false = text on screen, stay gentle */
  function cam(sc, lt, dur, free = true) {
    const s = shotAt(sc, lt, dur);
    if (!s) return { x: 0, y: 0, z: 1 + .03 * clamp(lt / dur), r: 0, shot: null };
    const f = FRAME[free ? s.frame : "wide"] || FRAME.wide, g = free ? 1 : .4, amt = Math.min(1, s.len / 2.6) * g, u = s.k - .5;
    const c = { x: 0, y: (f.y || 0) * g, z: f.z, r: (f.r || 0) * s.side, shot: s };
    switch (s.move) {
      case "push": c.z *= 1 + .13 * amt * s.k; break;
      case "pull": c.z *= 1 + .13 * amt * (1 - s.k); break;
      case "left": c.x -= u * 130 * amt; c.z *= 1 + .05 * g; break;
      case "right": c.x += u * 130 * amt; c.z *= 1 + .05 * g; break;
      case "up": c.y -= u * 110 * amt; c.z *= 1 + .05 * g; break;
      case "down": c.y += u * 110 * amt; c.z *= 1 + .05 * g; break;
      case "roll": if (free) c.r += u * .09 * amt * s.side; c.z *= 1 + .06 * amt * s.k; break;
      default: c.x += Math.sin(lt * .9) * 12 * g; c.y += Math.cos(lt * 1.1) * 10 * g; c.z *= 1 + .03 * g;
    }
    if (free) { const [a, b, r] = shake(sc, lt); c.x += a; c.y += b; c.r += r; if (STRIKES[sc.act]) c.z *= 1 + .07 * Math.max(0, wob(lt - (sc.hit || 0), 0, 5)); }
    else c.z *= 1 + pops(sc, lt) * .02;
    if (sc.type === "outro") { c.z = Math.min(c.z, 1.07); c.y *= .3; }  /* the button stays clear of the captions */
    c.strikes = sc.hit >= lt - s.age - .05 && sc.hit < lt - s.age + s.len;
    return c;
  }
  /* a small kick each time a list item is named */
  function pops(sc, lt) { return (sc._times || []).reduce((m, t) => lt >= t && lt < t + .5 ? Math.max(m, Math.exp(-8 * (lt - t))) : m, 0); }
  /* draw through the camera; (cx, cy) is the middle of the stage */
  function apply(x, c, cx = W / 2, cy = 880) {
    if (c.clip) { x.beginPath(); x.rect(0, 455, W, 900); x.clip(); }  /* zoomed in: keep off the headline and the captions */
    x.translate(cx, cy); x.rotate(c.r); x.scale(c.z, c.z); x.translate(-cx - c.x, -cy - c.y); }
  /* the same camera for a flat backdrop far behind: moves less and always covers the frame */
  function far(x, c, depth = .45) {
    const z = 1.02 + Math.abs(c.r) * 1.9 + Math.max(0, c.z - 1) * depth + .05, mx = (z - 1) * W / 2 - Math.abs(c.r) * H * .5, my = (z - 1) * H / 2 - Math.abs(c.r) * W * .5;
    x.translate(W / 2, H / 2); x.rotate(c.r); x.scale(z, z); x.translate(-W / 2 - clamp(c.x * depth, -Math.max(0, mx), Math.max(0, mx)), -H / 2 - clamp(c.y * depth, -Math.max(0, my), Math.max(0, my)));
  }
  /* goes to the item being spoken about (pts: [x, y] on the stage), then back to show everything */
  function follow(sc, lt, dur, pts, zoom, cx = W / 2, cy = 880) {
    const ts = sc._times || [], n = pts.length;
    let x = cx, y = cy, z = 1;
    const go = (at, tx, ty, tz, len = .55) => { const k = io((lt - at) / len); if (lt < at) return; x = lerp(x, tx, k); y = lerp(y, ty, k); z = lerp(z, tz, k); };
    for (let j = 0; j < n; j++) go((ts[j] ?? j) - .12, pts[j][0], pts[j][1], zoom);
    const last = (ts[n - 1] ?? n) + 1.5;
    if (dur - last > .6) go(last, cx, cy, 1, .7);
    return { x: x - cx, y: y - cy, z: z * (1 + pops(sc, lt) * .03), r: 0, clip: z > 1.02 };
  }
  /* how visible something at stage height py is: fades under the headline and the captions while zoomed in */
  function room(c, py, cy = 880) { const s = cy + (py - cy - c.y) * c.z; return c.z < 1.02 ? 1 : clamp((s - 400) / 120) * clamp((1420 - s) / 120); }

  /* ---------------------------------------------------------------- the actions */
  /* -> {a: [{p: 0 prop / 1 with, x, y, s, r, sx, sy, o}], fx: [{f, x, y, a: age}]}; 1 unit = the prop's size, y down, ground at .5 */
  function act(sc, lt, dur, t) {
    const h = (sc.hit ?? dur * .45) + (sc._pre || 0), a = lt - h, A = [], fx = [], add = (p, o = {}) => A.push({ p, x: 0, y: 0, s: 1, r: 0, sx: 1, sy: 1, o: 1, ...o });
    const pop = back(lt / .5), hop = (f = 9) => -Math.abs(Math.sin(t * f)) * .07;
    switch (sc.act) {
      case "drop": {
        const k = lt / .42, l = lt - .42, q = l > 0 ? wob(l, 20, 7) * .24 : 0;
        add(0, { y: k < 1 ? -2.6 * (1 - k * k) : -Math.abs(Math.sin(l * 9)) * .16 * Math.exp(-5 * l) + Math.max(0, q) * .5 + Math.sin(l * 1.6) * .012, sx: 1 + q, sy: 1 - q });
        fx.push({ f: "dust", x: 0, y: .5, a: l }); break;
      }
      case "bounce": { const p = (t % .62) / .62, u = Math.sin(p * Math.PI), q = Math.max(0, 1 - u * 4) * .13; add(0, { y: -u * .3 + q * .5, s: pop, sx: 1 + q, sy: 1 - q, r: Math.sin(t * Math.PI / .62) * .06 }); break; }
      case "spin": { const w = t * .9 + io((lt - h + .35) / .9) * TAU * 2, c = Math.cos(w); add(0, { s: pop * (1 + .1 * Math.max(0, wob(a - .5, 12))), sx: Math.sign(c || 1) * Math.max(.07, Math.abs(c)), y: Math.sin(t * 1.4) * .02 }); break; }
      case "shake": { const g = .25 + .75 * clamp((lt - h * .4) / Math.max(.3, h * .6)); add(0, { s: pop, x: Math.sin(t * 57) * .028 * g, y: Math.cos(t * 49) * .016 * g, r: Math.sin(t * 43) * .045 * g }); if (g > .7) fx.push({ f: "buzz", x: 0, y: 0, a: t }); break; }
      case "grow": add(0, { s: lerp(.42, 1.16, back(a / .55)) * pop, y: lerp(.28, 0, out(a / .5)) + Math.sin(t * 1.4) * .01 }); fx.push({ f: "ring", x: 0, y: 0, a }); break;
      case "shrink": add(0, { s: lerp(1.12, .36, back(a / .5)) * pop, y: lerp(0, .3, out(a / .5)) }); break;
      case "swing": { const r = Math.sin(t * 2.6) * .3; add(0, { s: pop, r, x: -Math.sin(r) * .5, y: (1 - Math.cos(r)) * -.5 }); break; }
      case "rise": add(0, { y: lerp(.55, -.22, io(lt / Math.max(1.6, dur * .85))) + Math.sin(t * 1.7) * .02, s: lerp(.8, 1.06, clamp(lt / dur)) * clamp(lt / .3, .6), r: Math.sin(t * 1.1) * .05 }); break;
      case "fall": { const d = sc.flip ? -1 : 1, k = inn(a / .5), l = a - .5, b = l > 0 ? wob(l, 15, 7) * .1 : 0; add(0, { s: pop, r: d * (Math.sin(t * 3) * .03 * (a < 0) + (k - b) * 1.5), x: d * k * .28, y: k * .24 }); fx.push({ f: "dust", x: d * .3, y: .5, a: l }); break; }
      case "fly": { const T = 2.5, q = Math.floor(lt / T), u = (lt % T) / T, d = q % 2 ? -1 : 1; add(0, { x: d * lerp(-1.75, 1.75, u), y: -.1 - Math.sin(u * Math.PI) * .32 + (q % 3) * .1, s: .78 + .25 * Math.sin(u * Math.PI), r: d * (u - .5) * .5 }); fx.push({ f: "speed", x: d * lerp(-1.75, 1.75, u), y: -.1 - Math.sin(u * Math.PI) * .32 + (q % 3) * .1, d, a: .2 }); break; }
      case "run": { const k = out(lt / .8), l = lt - .8, d = sc.flip ? -1 : 1; add(0, { x: d * lerp(-2, 0, k), y: l < 0 ? hop(14) : 0, r: l < 0 ? d * .12 : -d * .2 * Math.max(0, wob(l, 11, 5)) + Math.sin(t * 1.5) * .015 }); if (l < .1) fx.push({ f: "speed", x: d * lerp(-2, 0, k), y: .05, d, a: .2 }); fx.push({ f: "dust", x: d * .3, y: .5, a: l + .2 }); break; }
      case "beat": { const p = (t % .95) / .95, b = Math.exp(-14 * p) + .7 * Math.exp(-14 * Math.abs(p - .22)) * (p > .2); add(0, { s: pop * (.96 + .17 * b) }); fx.push({ f: "ring", x: 0, y: 0, a: p * .95 }); break; }
      case "burst": {
        if (a < 0) { const g = clamp((lt - h + 1) / 1); add(0, { s: pop * (1 + .22 * g), x: Math.sin(t * 60) * .02 * g, r: Math.sin(t * 52) * .03 * g }); break; }
        for (let j = 0; j < 9; j++) { const w = j / 9 * TAU + .3, k = out(a / .55), R = .5 + .28 * ran(j, 5); add(0, { x: Math.cos(w) * R * k * 1.05, y: Math.sin(w) * R * k * .95 + Math.sin(t * 1.6 + j) * .025, s: lerp(.6, .24 + .1 * ran(j, 2), k), r: k * (ran(j, 9) - .5) * 3 }); }
        fx.push({ f: "star", x: 0, y: 0, a }); break;
      }
      case "multiply": {
        const P = [[0, 0, .62], [-.52, .16, .44], [.52, .16, .44], [-.3, -.42, .36], [.3, -.42, .36], [-.74, -.26, .3], [.74, -.26, .3], [0, -.66, .3]], k0 = back(a / .4);
        for (let j = P.length - 1; j > 0; j--) { const k = back((a - .1 * j) / .4); if (a > .1 * j) add(0, { x: P[j][0] * k, y: P[j][1] * k + Math.sin(t * 2 + j) * .015, s: P[j][2] * Math.max(.01, k), r: Math.sin(t * 1.8 + j * 2) * .06 }); }
        add(0, { s: pop * lerp(1, .62, clamp(k0)), y: Math.sin(t * 2) * .012 }); break;
      }
      case "vanish": { const k = io(a / 1.1); add(0, { s: pop * (1 + .18 * k), y: Math.sin(t * 1.3) * .015 - k * .3, o: lerp(1, .1, k), r: k * .1 }); fx.push({ f: "motes", x: 0, y: 0, a }); break; }
      case "peek": {
        const up = back(lt / .45), duck = io((lt - h + .55) / .25), jump = back(a / .4), low = lerp(1.5, .62, clamp(up, 0, 1.1));
        add(0, { y: a > 0 ? lerp(1.45, 0, jump) : lerp(low, 1.5, duck), r: a > 0 ? wob(a, 14, 5) * .1 : Math.sin(t * 3) * .05, clip: a < .12 ? 1 : 0 }); if (a > 0) fx.push({ f: "dust", x: 0, y: .5, a }); break;
      }
      case "chase": { const T = 2.3, q = Math.floor(lt / T), u = (lt % T) / T, d = (q % 2 ? -1 : 1), x = d * lerp(-2.1, 2.1, u); add(1, { x: x + d * .48, y: hop(15) - .02, s: .56, r: d * .1 }); add(0, { x: x - d * .32, y: hop(12), s: .7, r: d * .16 }); fx.push({ f: "speed", x: x - d * .5, y: .05, d, a: .2 }); fx.push({ f: "dust", x: x - d * .7, y: .4, a: .12 + (t * 3 % 1) * .25 }); break; }
      case "hit": {
        const k = inn((lt - h + .55) / .55), f = clamp(a / .75);
        if (f < 1) add(1, { x: a < 0 ? .36 : .36 + f * 1.9, y: a < 0 ? Math.sin(t * 1.6) * .01 : -Math.sin(f * 2.4) * .75, r: a < 0 ? 0 : f * 7, s: .66 * back(lt / .4) });
        add(0, { x: a < 0 ? lerp(-.82, -.16, k) - Math.sin(clamp((lt - h + 1) / .45) * Math.PI) * .12 : lerp(-.16, 0, out((a - .3) / .5)), y: a < 0 && k > 0 ? hop(16) : 0, s: lerp(.72, .95, out((a - .3) / .5)), r: a < 0 ? k * .16 : .16 * Math.max(0, wob(a, 14, 5)) });
        fx.push({ f: "star", x: .12, y: 0, a }); if (k > 0 && a < 0) fx.push({ f: "speed", x: lerp(-.82, -.16, k), y: 0, d: 1, a: .2 }); break;
      }
      case "orbit": { const w = t * 1.9, z = Math.sin(w), m = { x: Math.cos(w) * .72, y: z * .2, s: (.36 + .09 * z) * pop, r: Math.sin(t * 2) * .1 }; if (z < 0) add(1, m); add(0, { s: .8 * pop, y: Math.sin(t * 1.2) * .015 }); if (z >= 0) add(1, m); break; }
      case "become": { const k = clamp((a + .22) / .44); if (k < .5) add(0, { s: pop * (1 + k * .3), sx: Math.max(.05, Math.cos(k * Math.PI)), x: Math.sin(t * 50) * .02 * clamp((lt - h + .8) / .6) }); else add(1, { s: 1 + .16 * wob(a, 13, 5), sx: Math.max(.05, -Math.cos(k * Math.PI)), y: Math.sin(t * 1.4) * .012 }); fx.push({ f: "flash", x: 0, y: 0, a }, { f: "star", x: 0, y: 0, a }); break; }
      case "meet": { const k = io((lt - h + .9) / .9), b = a > 0 ? Math.abs(Math.sin(a * 9)) * Math.exp(-4 * a) * .16 : 0; add(0, { x: lerp(-1.5, -.33, k) - b, y: k < 1 ? hop(11) : Math.sin(t * 3) * .015, s: .66, r: .05 }); add(1, { x: lerp(1.5, .33, k) + b, y: k < 1 ? hop(12) : -Math.sin(t * 3) * .015, s: .66, r: -.05 }); fx.push({ f: "ring", x: 0, y: 0, a }); break; }
      case "throw": {
        const T = 1.5, q = a < 0 ? 0 : Math.floor(a / T), b = a < 0 ? a : a - q * T, wind = Math.sin(clamp((b < 0 ? b + .4 : b - T + .4) / .4) * Math.PI / 2) * (b < 0 || b > T - .4);
        add(0, { x: -.42, s: .74 * pop, r: -.22 * wind + .24 * Math.max(0, wob(b, 10, 5)) * (a > 0) });
        const f = clamp(b / .85); if (a < 0 || b > .95) add(1, { x: -.08 - wind * .08, y: -.12, s: .38 * (a < 0 ? pop : back((b - .95) / .3)) }); else if (f < 1) add(1, { x: lerp(-.05, 1.7, f), y: -.12 - Math.sin(f * Math.PI * .85) * .75, s: .38 + f * .1, r: f * 9 });
        fx.push({ f: "star", x: 0, y: -.12, a: a > 0 ? b : -1, s: .5 }); break;
      }
      default: add(0, { s: pop, y: Math.sin(t * 1.3) * .03, r: Math.sin(t * .9) * .025 });
    }
    return { a: A, fx };
  }
  /* small effects drawn in the colour of the look */
  function effect(x, e, U, ink, hot) {
    const a = e.a, X = e.x * U, Y = e.y * U, g = x.globalAlpha;
    if (!(a > 0)) return;
    x.save(); x.lineCap = "round";
    if (e.f === "dust" && a < .7) { const k = a / .7; for (let j = 0; j < 8; j++) { const d = (j - 3.5) / 3.5; x.globalAlpha = g * .34 * (1 - k); x.fillStyle = ink; x.beginPath(); x.arc(X + d * U * (.2 + .5 * out(k)), Y - U * .1 * out(k) * ran(j), U * (.035 + .05 * k) * (.6 + ran(j, 3)), 0, TAU); x.fill(); } }
    if (e.f === "ring" && a < .6) { const k = a / .6; x.globalAlpha = g * .7 * (1 - k); x.strokeStyle = hot; x.lineWidth = U * .03 * (1 - k) + 1; x.beginPath(); x.arc(X, Y, U * (.4 + .5 * out(k)), 0, TAU); x.stroke(); }
    if (e.f === "star" && a < .42) { const k = a / .42, q = (e.s || 1) * U; x.globalAlpha = g * (1 - k); x.strokeStyle = hot; x.lineWidth = Math.max(1, q * .032 * (1 - k * .6)); for (let j = 0; j < 12; j++) { const w = j / 12 * TAU + .2, r0 = q * (.2 + .42 * out(k)), r1 = r0 + q * (j % 2 ? .13 : .24) * (1 - k * .5); x.beginPath(); x.moveTo(X + Math.cos(w) * r0, Y + Math.sin(w) * r0); x.lineTo(X + Math.cos(w) * r1, Y + Math.sin(w) * r1); x.stroke(); } }
    if (e.f === "flash" && a < .3) { const r = U * 1.1, f = x.createRadialGradient(X, Y, 0, X, Y, r); f.addColorStop(0, "rgba(255,255,255,.95)"); f.addColorStop(1, "rgba(255,255,255,0)"); x.globalAlpha = g * (1 - a / .3); x.fillStyle = f; x.fillRect(X - r, Y - r, r * 2, r * 2); }
    if (e.f === "speed") { x.strokeStyle = ink; x.lineWidth = Math.max(1, U * .016); for (let j = 0; j < 5; j++) { const y = Y + (j - 2) * U * .13, l = U * (.22 + .25 * ran(j, 4)), s = X - e.d * U * (.5 + .1 * ran(j, 8)); x.globalAlpha = g * .5; x.beginPath(); x.moveTo(s, y); x.lineTo(s - e.d * l, y); x.stroke(); } }
    if (e.f === "buzz") { x.strokeStyle = hot; x.lineWidth = Math.max(1, U * .02); for (const d of [-1, 1]) for (let j = 0; j < 2; j++) { const s = X + d * U * (.58 + j * .09 + .01 * Math.sin(a * 40)); x.globalAlpha = g * (.75 - j * .3); x.beginPath(); for (let q = 0; q <= 4; q++) x.lineTo(s + (q % 2 ? d * U * .03 : 0), Y + (q - 2) * U * .09); x.stroke(); } }
    if (e.f === "motes" && a < 2) for (let j = 0; j < 22; j++) { const b = a - ran(j, 6) * .6; if (b < 0 || b > 1.3) continue; const k = b / 1.3; x.globalAlpha = g * (1 - k) * .9; x.fillStyle = j % 3 ? hot : ink; x.beginPath(); x.arc(X + (ran(j) - .5) * U * .8 + Math.sin(b * 4 + j) * U * .05, Y + (ran(j, 1) - .5) * U * .8 - k * U * .6, U * .014 * (1 + ran(j, 2)), 0, TAU); x.fill(); }
    x.restore();
  }
  /* act the scene out around (cx, cy). draw(x, prop, size, k) draws a prop centred at 0,0; k = drawn-on 0..1 */
  const DUO = { chase: 1, hit: 1, orbit: 1, become: 1, meet: 1, throw: 1 };
  function stage(x, sc, lt, dur, t, cx, cy, U, draw, o = {}) {
    const { a, fx } = act(sc, lt, dur, t), m = o.mirror ? -1 : 1, ink = o.ink || "#ffffff", hot = o.hot || "#ffd84a";
    if (DUO[sc.act]) U *= .84;
    if (o.mirror) { a.forEach(p => { p.x *= -1; p.r *= -1; }); fx.forEach(e => { e.x *= -1; if (e.d) e.d *= m; }); }
    x.save(); x.translate(cx, cy);
    fx.filter(e => e.f === "speed" || e.f === "dust").forEach(e => effect(x, e, U, ink, hot));
    a.forEach(p => {
      if (p.s <= .01 || p.o <= .01) return;
      x.save();
      if (p.clip) { x.beginPath(); x.rect(-W, -H, W * 2, H + U * .5); x.clip(); }
      x.translate(p.x * U, p.y * U); x.rotate(p.r); x.scale(p.s * p.sx, p.s * p.sy); x.globalAlpha *= p.o;
      draw(x, p.p ? sc.with : sc.prop, U, clamp(lt / (o.drawn || .8)), p); x.restore();
    });
    fx.filter(e => e.f !== "speed" && e.f !== "dust").forEach(e => effect(x, e, U, ink, hot));
    x.restore();
  }

  /* ---------------------------------------------------------------- a list, one item at a time */
  /* -> [{j, x, y, s, r, o, age}] of the items on stage now: the newest one, and the last one on its way out */
  function solo(sc, lt) {
    const ts = sc._times || [], n = (sc.items || []).length; let j = -1;
    for (let k = 0; k < Math.min(4, n); k++) if (lt >= (ts[k] ?? k) - .15) j = k;
    if (j < 0) return [];
    const IN = [[-1, 0, -.5], [1, 0, .5], [0, 1, 0], [0, 0, 0]], at = (ts[j] ?? j) - .15, age = lt - at, d = IN[(j + (sc.items[0].text || "").length) % 4], e = IN[(j - 1 + (sc.items[0].text || "").length + 4) % 4], list = [];
    if (j > 0 && age < .3) { const k = inn(age / .3); list.push({ j: j - 1, x: (e[0] || e[1] ? -(d[0] || 1) : 0) * k * 1100, y: 0, s: 1 - .4 * k, r: -d[2] * k * .5, o: 1 - k, age: 9 }); }
    const k = back((age - .08) / .45);
    if (k > 0) list.push({ j, x: d[0] * (1 - k) * 900, y: d[1] * (1 - k) * 700, s: d[0] || d[1] ? 1 : Math.max(.01, k), r: d[2] * (1 - k) + Math.sin(age * 1.5) * .02, o: clamp(age / .15), age: age - .08 });
    return list;
  }

  /* ---------------------------------------------------------------- from one scene to the next */
  const LEN = { whip: .34, zoom: .4, push: .42, wipe: .5, iris: .5, flash: .3, spin: .42 };
  const length = name => LEN[name] || 0;
  /* cur is already drawn on x (canvas cv); prev = the last frame of the scene before. k 0..1, side -1|1 */
  let tmp = null;
  function transition(x, cv, prev, name, k, side, colour) {
    if (!tmp) { tmp = document.createElement("canvas"); tmp.width = W; tmp.height = H; }
    const c = tmp.getContext("2d", { alpha: false }); c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha = 1; c.drawImage(cv, 0, 0);
    x.save(); x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = 1;
    const e = io(k);
    if (name === "whip") {
      const v = Math.sin(k * Math.PI), n = 5;
      for (let q = 0; q < n; q++) { x.globalAlpha = 1 / (q + 1); const o = -side * (e * W + (q - n / 2) * 46 * v); x.drawImage(prev, o, 0); x.drawImage(tmp, o + side * W, 0); }
    } else if (name === "push") { const o = -side * e * H; x.drawImage(prev, 0, o); x.drawImage(tmp, 0, o + side * H); }
    else if (name === "zoom") {
      const at = (im, z, a) => { x.globalAlpha = a; x.drawImage(im, W / 2 - W * z / 2, H * .46 - H * .46 * z, W * z, H * z); };
      at(tmp, lerp(1.5, 1, out(k)), 1); if (k < .55) for (let q = 0; q < 3; q++) at(prev, 1 + inn(k / .55) * 1.6 + q * .05 * k, (1 - k / .55) / (q + 1));
    } else if (name === "wipe") {
      const o = lerp(-500, W + 500, e), edge = d => { x.beginPath(); if (side > 0) { x.moveTo(-600, 0); x.lineTo(o + d + 240, 0); x.lineTo(o + d - 240, H); x.lineTo(-600, H); } else { x.moveTo(W + 600, 0); x.lineTo(W - o - d - 240, 0); x.lineTo(W - o - d + 240, H); x.lineTo(W + 600, H); } x.closePath(); };
      x.drawImage(prev, 0, 0); edge(120); x.fillStyle = colour; x.fill(); edge(40); x.fillStyle = "#ffffff"; x.fill(); x.save(); edge(0); x.clip(); x.drawImage(tmp, 0, 0); x.restore();
    } else if (name === "iris") {
      const r = Math.pow(e, 1.4) * 1130; x.drawImage(prev, 0, 0); x.beginPath(); x.arc(W / 2, 880, r + 26 * (1 - e) + 8, 0, TAU); x.fillStyle = colour; x.fill(); x.save(); x.beginPath(); x.arc(W / 2, 880, r, 0, TAU); x.clip(); x.drawImage(tmp, 0, 0); x.restore();
    } else if (name === "flash") { if (k < .3) x.drawImage(prev, 0, 0); x.fillStyle = `rgba(255,255,255,${.8 * (k < .3 ? k / .3 : Math.pow(1 - (k - .3) / .7, 2))})`; x.fillRect(0, 0, W, H); }
    else if (name === "spin") {
      const first = k < .5, u = first ? inn(k * 2) : out(k * 2 - 1), im = first ? prev : tmp, v = first ? u : 1 - u;
      for (let q = 0; q < 4; q++) { const a = side * (first ? 1 : -1) * v * (.75 + q * .05), z = 1 + v * 1.1; x.globalAlpha = 1 / (q + 1); x.setTransform(1, 0, 0, 1, W / 2, H / 2); x.rotate(a); x.scale(z, z); x.drawImage(im, -W / 2, -H / 2); }
    }
    x.restore();
  }
  return { DUO, cam, shotAt, shake, apply, far, follow, room, act, effect, stage, solo, transition, length, pops, clamp, lerp, io, out, back, wob };
})();
