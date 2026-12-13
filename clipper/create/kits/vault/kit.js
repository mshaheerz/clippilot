/* Vault Game: a bank vault door in macro, one camera flight (three.js, all shapes and textures made by code).
   Everything that moves comes from spec.vault (clipper/create/vault.py plan()): the dial's angle 120 times a second,
   the camera poses and the event times. With a real GPU every frame is the average of a few sub-frames (motion blur);
   with software WebGL it is one. No digit may appear anywhere except on the dial. */
"use strict";
const VAULT_PALETTES = {
  steel: { door: 0x66727a, dark: 0x2a3035, trim: 0xb08d4a, key: 0xcfe6f2, warm: 0xffc27a, room: 0xffd9a0, plate: "#ffc061", bg: 0x040608 },
  gold: { door: 0x8a6f3c, dark: 0x33291a, trim: 0xe0b860, key: 0xffe9c4, warm: 0xff9a4a, room: 0xffcf85, plate: "#ffe0a0", bg: 0x080503 },
  emerald: { door: 0x3f6b62, dark: 0x17302c, trim: 0xc8a55a, key: 0xd2fff0, warm: 0xffc27a, room: 0xd9ffe6, plate: "#9df5cf", bg: 0x020706 },
};
const COND = '"Bahnschrift Condensed","Bahnschrift","DIN Condensed","Barlow Condensed","Nirmala UI",' + FONT_UI;
const DIGITS = '"Bahnschrift","DIN Alternate","Barlow Condensed",Arial,sans-serif';
/* door radius, hinge x, dial centre y, window y, radius of the digits, the gold frame's z and y */
const D2R = Math.PI / 180, RD = 1.6, HX = -1.8, DY = .35, WY = .70, RN = WY - DY, FZ = -3, FY = .42;
const IVORY = "#f4ebd6", RED = "#ff4a36", GREEN = "#7df0a0";
let P, V3, EV, GL, CAM, SCN, SUB = 1, O = {}, ACC, AX, GLOW, GX;
const seg = (t, a, b) => clamp((t - a) / (b - a)), sm = k => k * k * (3 - 2 * k);
const ring = (t, a, f = 7, d = 9) => t < a ? 0 : Math.sin((t - a) * f * 2 * Math.PI) * Math.exp(-(t - a) * d);
const lit = (t, on, pop = .7) => t < on ? 0 : sm(seg(t, on, on + .05)) * (1 + pop * Math.exp(-(t - on) * 8));

/* ------------------------------------------------------------------ building blocks */
const std = (color, metalness, roughness, o = {}) => new THREE.MeshStandardMaterial({ color, metalness, roughness, ...o });
function add(parent, geo, mat, x = 0, y = 0, z = 0) { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); parent.add(m); return m; }
/* a box with soft edges, centred */
function rbox(parent, w, h, d, r, mat, x, y, z) {
  const s = new THREE.Shape(), a = w / 2 - r, b = h / 2 - r;
  s.moveTo(-a, -b); s.lineTo(a, -b); s.lineTo(a, b); s.lineTo(-a, b); s.closePath();
  const g = new THREE.ExtrudeGeometry(s, { depth: Math.max(.001, d - 2 * r), bevelEnabled: true, bevelThickness: r, bevelSize: r, bevelSegments: 3 });
  g.translate(0, 0, -Math.max(.001, d - 2 * r) / 2);
  return add(parent, g, mat, x, y, z);
}
const disc = (parent, r, h, mat, x, y, z, n = 64) => add(parent, new THREE.CylinderGeometry(r, r, h, n).rotateX(Math.PI / 2), mat, x, y, z);
function canvas(w, h, draw) { const c = document.createElement("canvas"); c.width = w; c.height = h; draw(c.getContext("2d"), w, h); return c; }
function tex(c) { const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = GL.capabilities.getMaxAnisotropy(); return t; }
function light(parent, color, i, x, y, z, dist) { const l = new THREE.PointLight(color, i, dist, 2); l.position.set(x, y, z); parent.add(l); return l; }

/* engraved words that can light up, and a dark metal plate with a brass rim that carries them */
function words(parent, text, x, y, z, w, h, color, lines = 1) {
  const ph = 300, pw = Math.round(ph * w / h);
  const c = canvas(pw, ph, g => {
    const ml = /[ഀ-ൿ]/.test(text), str = ml ? text : String(text).toUpperCase();
    /* one big line if it fits, else two; Malayalam letters reach further up and down */
    const one = ph * (ml ? .6 : .8), half = ph * (ml ? .36 : .46), f = fitText(g, str, pw * .94, 1, one, lines > 1 ? half : 40, COND);
    const two = lines > 1 && f.px <= half + 4 ? fitText(g, str, pw * .96, lines, half, 40, COND) : f;
    setFont(g, two.px, COND);
    g.fillStyle = "#fff"; g.textAlign = "center"; g.textBaseline = "middle";
    two.lines.forEach((l, i) => g.fillText(l, pw / 2, ph / 2 + (i - (two.lines.length - 1) / 2) * two.px * (ml ? 1.22 : 1.04) + two.px * .04));
  });
  const m = new THREE.MeshBasicMaterial({ map: tex(c), transparent: true, depthWrite: false, toneMapped: false });
  return { me: add(parent, new THREE.PlaneGeometry(w, h), m, x, y, z), m, base: new THREE.Color(color) };
}
function plate(parent, text, x, y, z, w, h, color, lines = 1) {
  const g = new THREE.Group(); g.position.set(x, y, z); parent.add(g);
  rbox(g, w, h, .03, .012, O.M.trim, 0, 0, 0); rbox(g, w - .04, h - .04, .03, .01, O.M.enamel, 0, 0, .008);
  return { g, ...words(g, text, 0, 0, .0245, w - .1, h - .06, color, lines) };
}
const shine = (w, k) => w.m.color.copy(w.base).multiplyScalar(lerp(.16, .95, Math.min(1, k)) + Math.max(0, k - 1) * .5);

/* ------------------------------------------------------------------ the world */
function environment() {
  const s = new THREE.Scene(); s.background = new THREE.Color(.01, .012, .015);
  for (const [w, h, c, p] of [[7, 4, [2.2, 2.4, 2.7], [-4, 5, 5]], [3, 1.5, [1.6, 1, .4], [5, -3, 4]], [1, 6, [1.8, 2, 2.3], [6, 1, 3]], [5, .8, [1.4, 1, .5], [0, 6, 3]], [.6, 5, [2, 2.2, 2.5], [-3, 2, 7]]]) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(...c), side: THREE.DoubleSide }));
    m.position.set(...p); m.lookAt(0, 0, 0); s.add(m);
  }
  const pm = new THREE.PMREMGenerator(GL), t = pm.fromScene(s, .03).texture; pm.dispose(); return t;
}

function buildDial(D) {
  disc(D, .52, .05, O.M.dark, 0, DY, .02, 96); add(D, new THREE.TorusGeometry(.50, .026, 14, 96), O.M.trim, 0, DY, .045);
  const g = O.dial = new THREE.Group(); g.position.set(0, DY, .05); D.add(g);
  const S2 = 1024, R = S2 / 2, RR = .47, at = (RN / RR) * R, px = 236;
  const rim = x => { x.fillStyle = "#0b0c0e"; x.beginPath(); x.arc(R, R, R, 0, 7); x.fill(); };
  const sharp = canvas(S2, S2, x => {
    rim(x); x.strokeStyle = "#d8d2c4";
    for (let i = 0; i < 50; i++) { const a = i * Math.PI / 25, big = i % 5 === 0, q = R - (big ? 34 : 22); x.lineWidth = big ? 8 : 4; x.beginPath(); x.moveTo(R + Math.sin(a) * (R - 5), R - Math.cos(a) * (R - 5)); x.lineTo(R + Math.sin(a) * q, R - Math.cos(a) * q); x.stroke(); }
    x.fillStyle = "#fbf3df"; x.font = `bold ${px}px ${DIGITS}`; x.textAlign = "center"; x.textBaseline = "alphabetic";
    /* digit d stands upright at the top when the dial is turned by d x 36 degrees */
    for (let d = 0; d < 10; d++) { x.save(); x.translate(R, R); x.rotate(d * 36 * D2R); x.fillText(String(d), 0, -at + px * .355); x.restore(); }
  });
  /* the same dial spinning too fast to read: the digits are a soft pale band */
  const blur = canvas(S2, S2, x => {
    rim(x);
    for (let i = 0; i < 60; i++) { const k = i / 59; x.strokeStyle = `rgba(251,243,223,${.30 * Math.pow(Math.sin(Math.PI * k), .6) * (.8 + .2 * Math.sin(i * 2.3))})`; x.lineWidth = px * .8 / 59 + 1; x.beginPath(); x.arc(R, R, at - px * .40 + k * px * .80, 0, 7); x.stroke(); }
    x.strokeStyle = "rgba(216,210,196,.35)"; x.lineWidth = 26; x.beginPath(); x.arc(R, R, R - 18, 0, 7); x.stroke();
  });
  const face = new THREE.CircleGeometry(RR, 128);
  const mk = (c, o) => { const t = tex(c); return new THREE.MeshStandardMaterial({ map: t, emissiveMap: t, emissive: 0xffffff, emissiveIntensity: .42, roughness: .6, metalness: .1, ...o }); };
  O.sharp = mk(sharp, {}); O.blur = mk(blur, { transparent: true, depthWrite: false });
  add(g, face, O.sharp, 0, 0, .004); O.blurMesh = add(D, face, O.blur, 0, DY, .058);
  disc(g, .20, .15, O.M.chrome, 0, 0, .08); disc(g, .18, .02, O.M.dark, 0, 0, .16);
  for (let i = 0; i < 28; i++) { const a = i * Math.PI / 14; rbox(g, .018, .022, .13, .004, O.M.light, .2 * Math.sin(a), .2 * Math.cos(a), .085).rotation.z = -a; }
  rbox(g, .024, .16, .014, .004, O.M.trim, 0, .085, .172);
  /* a smoked ring over every digit except the one in the window, the brass window and its red pointer */
  add(D, new THREE.RingGeometry(.22, .472, 96, 1, (90 + 17) * D2R, (360 - 34) * D2R), new THREE.MeshBasicMaterial({ color: 0x010203, transparent: true, opacity: .965, depthWrite: false }), 0, DY, .064);
  for (const [w, h, x, y] of [[.25, .022, 0, .125], [.25, .022, 0, -.125], [.022, .272, -.125, 0], [.022, .272, .125, 0]]) rbox(D, w, h, .03, .006, O.M.trim, x, WY + y, .08);
  const s = new THREE.Shape(); s.moveTo(-.04, .065); s.lineTo(.04, .065); s.lineTo(0, 0); s.closePath();
  add(D, new THREE.ExtrudeGeometry(s, { depth: .02, bevelEnabled: false }), std(0xff4a36, .1, .5, { emissive: 0xff2a16, emissiveIntensity: .3 }), 0, WY + .135, .08);
  O.winLight = light(D, 0xfff3d8, 0, 0, WY, .3, .8);
}

function buildDoor() {
  const hinge = O.door = new THREE.Group(); hinge.position.x = HX; O.out.add(hinge);
  const D = new THREE.Group(); D.position.x = -HX; hinge.add(D);
  add(D, new THREE.CylinderGeometry(RD, RD, .4, 128, 1, true).rotateX(Math.PI / 2), O.M.door, 0, 0, -.2);
  const brushed = tex(canvas(1024, 1024, (x, w) => {   /* turned steel: fine rings */
    x.fillStyle = "#c8c8c8"; x.fillRect(0, 0, w, w); const r = rnd(7);
    for (let i = 0; i < 700; i++) { x.strokeStyle = `rgba(${r() < .5 ? "0,0,0" : "255,255,255"},${.03 + r() * .07})`; x.lineWidth = .6 + r() * 1.6; x.beginPath(); x.arc(w / 2, w / 2, r() * w / 2, 0, 7); x.stroke(); }
  }));
  add(D, new THREE.CircleGeometry(RD, 128), std(P.door, .92, .46, { map: brushed }), 0, 0, 0);
  add(D, new THREE.CircleGeometry(RD, 96).rotateY(Math.PI), O.M.dark, 0, 0, -.4);
  add(D, new THREE.TorusGeometry(RD - .07, .05, 16, 128), O.M.light, 0, 0, 0); add(D, new THREE.TorusGeometry(1.24, .016, 12, 128), O.M.dark, 0, 0, .004);
  O.studs = [];
  for (let i = 0; i < 16; i++) { const a = (i + .5) * Math.PI / 8; O.studs.push(disc(D, .052, .1, O.M.light, 1.39 * Math.sin(a), 1.39 * Math.cos(a), .035, 24)); }
  const cap = t => (S.scenes.find(s => s.type === t) || {}).caption || "";
  O.count = plate(D, cap("count"), 0, 1.2, .02, 1.1, .2, P.plate); O.watch = words(D, cap("watch"), 0, 1.2, .0445, 1.0, .14, P.plate);
  O.lamps = [-.17, 0, .17].map(x => { disc(D, .045, .03, O.M.dark, x, .99, .015, 24); return add(D, new THREE.SphereGeometry(.03, 20, 14), new THREE.MeshBasicMaterial({ color: 0 }), x, .99, .034).material; });
  O.secret = plate(D, cap("hook"), 0, -.38, .02, 1.5, .3, IVORY);
  O.locked = plate(D, V3.locked, 0, -.655, .02, .66, .17, RED); O.open = words(D, cap("crack"), 0, -.655, .0445, .56, .11, GREEN);
  O.flagLight = light(D, RED, 0, 0, -.655, .4, 1.6);
  buildDial(D);
  const Hd = O.handle = new THREE.Group(); Hd.position.set(0, -1.06, .06); D.add(Hd); disc(D, .32, .03, O.M.dark, 0, -1.06, .012);
  disc(Hd, .075, .18, O.M.chrome, 0, 0, .04); add(Hd, new THREE.TorusGeometry(.235, .024, 14, 72), O.M.chrome, 0, 0, .1);
  for (let i = 0; i < 5; i++) {
    const a = i * Math.PI * .4, b = add(Hd, new THREE.CylinderGeometry(.017, .017, .235, 14), O.M.chrome, .118 * Math.sin(a), .118 * Math.cos(a), .1); b.rotation.z = -a;
    add(Hd, new THREE.SphereGeometry(.038, 18, 12), O.M.trim, .235 * Math.sin(a), .235 * Math.cos(a), .1);
  }
  O.bars = [-1, 1].map(s => { const b = rbox(D, .5, .11, .07, .02, O.M.light, s, .1, .03); b.userData.s = s; return b; });
}

function buildWall() {
  const t = tex(canvas(1024, 1024, (x, w) => {
    x.fillStyle = "#8a8a8a"; x.fillRect(0, 0, w, w); x.strokeStyle = "#3a3a3a"; x.lineWidth = 6;
    for (let i = 0; i <= 4; i++) { x.beginPath(); x.moveTo(i * 256, 0); x.lineTo(i * 256, w); x.moveTo(0, i * 256); x.lineTo(w, i * 256); x.stroke(); }
    x.fillStyle = "#c0c0c0"; for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) for (const a of [24, 232]) for (const b of [24, 232]) { x.beginPath(); x.arc(i * 256 + a, j * 256 + b, 7, 0, 7); x.fill(); }
  })); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(6, 6);
  add(O.out, new THREE.RingGeometry(RD + .035, 14, 128), std(0x3c464d, .55, .5, { map: t }), 0, 0, -.03);
  add(O.out, new THREE.TorusGeometry(RD + .14, .11, 20, 128), O.M.dark, 0, 0, -.02);
  add(O.out, new THREE.CylinderGeometry(RD + .035, RD + .035, 1.1, 96, 1, true).rotateX(Math.PI / 2), std(0x4a5258, .9, .45, { side: THREE.BackSide }), 0, 0, -.58);
  for (const y of [-.9, .9]) add(O.out, new THREE.CylinderGeometry(.11, .11, .44, 32), O.M.dark, HX - .03, y, .02);
}

function buildRoom() {
  const R = O.room = new THREE.Group(); O.out.add(R);
  const t = tex(canvas(1024, 1024, x => {   /* walls of deposit boxes */
    x.fillStyle = "#5a5142"; x.fillRect(0, 0, 1024, 1024); const w = 1024 / 6;
    for (let i = 0; i < 6; i++) for (let j = 0; j < 8; j++) {
      const a = i * w, b = j * 128, s = 120 + (hash(i + "." + j) % 30);
      x.fillStyle = `rgb(${s + 14},${s + 4},${s - 22})`; x.beginPath(); x.roundRect(a + 7, b + 7, w - 14, 114, 9); x.fill(); x.strokeStyle = "#352f25"; x.lineWidth = 3; x.stroke();
      x.fillStyle = "#e0c98c"; x.beginPath(); x.arc(a + w / 2, b + 48, 10, 0, 7); x.fill(); x.fillStyle = "#b3a37a"; x.fillRect(a + w / 2 - 28, b + 84, 56, 11);
    }
  })); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(4, 3);
  add(R, new THREE.BoxGeometry(5.4, 5, 4.2), std(0xa89a80, .5, .5, { map: t, side: THREE.BackSide, envMapIntensity: .35 }), 0, .3, -3.2);
  rbox(R, 1.66, 1.4, .6, .03, O.M.dark, 0, -1.0, FZ - .1); rbox(R, 1.76, .06, .7, .015, O.M.trim, 0, -.3, FZ - .1);
  /* the gold frame: it turns over to a new picture for every reveal */
  const F = O.frame = new THREE.Group(); F.position.set(0, FY, FZ); R.add(F);
  for (const [w, h, x, y] of [[1.46, .13, 0, .665], [1.46, .13, 0, -.665], [.13, 1.22, -.665, 0], [.13, 1.22, .665, 0]]) rbox(F, w, h, .14, .03, O.M.gold, x, y, 0);
  rbox(F, 1.24, 1.24, .05, .01, O.M.enamel, 0, 0, 0);
  const rv = S.scenes.filter(s => s.type === "reveal");
  O.pics = rv.map((s, i) => {
    const pic = tex(canvas(768, 768, x => {
      const g = x.createRadialGradient(384, 330, 40, 384, 384, 560); g.addColorStop(0, "#fff6df"); g.addColorStop(.6, "#f3dcae"); g.addColorStop(1, "#c79a55"); x.fillStyle = g; x.fillRect(0, 0, 768, 768);
      flatIcon(x, s.prop, 384, 388, 640, { a: "#e8743a", b: "#2f6fb5", c: "#ffffff" }, "#2b2118", 4.2, 1);
    }));
    const m = add(F, new THREE.PlaneGeometry(1.2, 1.2), new THREE.MeshStandardMaterial({ map: pic, color: 0x9a9a9a, emissiveMap: pic, emissive: 0xffffff, emissiveIntensity: .26, roughness: .9, envMapIntensity: .2 }), 0, 0, i % 2 ? -.032 : .032);
    if (i % 2) m.rotation.y = Math.PI;
    return m;
  });
  /* plates on the pedestal: the top one turns over with each reveal and ends as the request; then ? ? ? and the last line */
  const top = O.topPlate = new THREE.Group(); top.position.set(0, -.53, FZ + .24); R.add(top);
  rbox(top, 1.5, .4, .04, .014, O.M.trim, 0, 0, 0); rbox(top, 1.45, .35, .05, .012, O.M.enamel, 0, 0, 0);
  O.lines = [...rv.map(s => s.caption), (S.scenes.find(s => s.type === "cta") || {}).caption].map((c, i) => {
    const w = words(top, c || "", 0, 0, i % 2 ? -.029 : .029, 1.4, .31, i < rv.length ? IVORY : P.plate, 2);
    if (i % 2) w.me.rotation.x = Math.PI;
    return w;
  });
  rbox(R, 1.5, .3, .04, .014, O.M.enamel, 0, -.94, FZ + .22); rbox(R, 1.5, .26, .04, .014, O.M.enamel, 0, -1.27, FZ + .22);
  O.q = [-.32, 0, .32].map(x => words(R, "?", x, -.94, FZ + .25, .3, .27, IVORY)); O.close = words(R, V3.close, 0, -1.27, FZ + .25, 1.4, .2, P.plate);
  O.roomA = light(R, P.room, 0, 0, 2.2, -2.0, 9); O.roomB = light(R, P.room, 0, 0, .2, -4.8, 6);
  O.caseLight = light(R, 0xfff0d0, 0, -.7, 1.3, FZ + 1.5, 4.5); O.doorway = light(O.out, 0xffcf8a, 0, .5, .2, .6, 5);
  const r = rnd(5), q = []; for (let i = 0; i < 160; i++) q.push(-1.8 + r() * 3.6, -1.2 + r() * 3.2, -2.9 + r() * 1.5);
  O.dust = new THREE.Points(new THREE.BufferGeometry(), new THREE.PointsMaterial({ color: 0xffe2a8, size: .02, map: tex(canvas(32, 32, x => { const g = x.createRadialGradient(16, 16, 1, 16, 16, 16); g.addColorStop(0, "#fff"); g.addColorStop(1, "rgba(255,255,255,0)"); x.fillStyle = g; x.fillRect(0, 0, 32, 32); })), transparent: true, opacity: .55, depthWrite: false }));
  O.dust.geometry.setAttribute("position", new THREE.Float32BufferAttribute(q, 3)); R.add(O.dust);
}

/* inside the lock: three wheels, the fence that drops into their gates, the bolt it frees */
function buildLock() {
  const L = O.lock = new THREE.Group(); SCN.add(L);
  add(L, new THREE.BoxGeometry(1.8, 1.9, 2.6), std(0x57452f, .6, .5, { side: THREE.BackSide }), 0, 0, 0);
  const s = new THREE.Shape(), N = 420, r0 = .30;
  for (let i = 0; i <= N; i++) { const a = i / N * 2 * Math.PI, g = Math.min(a, 2 * Math.PI - a) < .17 ? r0 - .09 : r0; i ? s.lineTo(g * Math.sin(a), g * Math.cos(a)) : s.moveTo(0, g); }
  for (let i = 0; i < 5; i++) { const a = (i + .5) * Math.PI * .4, h = new THREE.Path(); h.absarc(.165 * Math.sin(a), .165 * Math.cos(a), .042, 0, 7, true); s.holes.push(h); }
  const geo = new THREE.ExtrudeGeometry(s, { depth: .07, bevelEnabled: true, bevelThickness: .008, bevelSize: .008, bevelSegments: 2 }).translate(0, 0, -.035);
  O.wheels = [-.17, 0, .17].map(x => { const p = new THREE.Group(); p.position.set(x, -.08, 0); p.rotation.y = Math.PI / 2; L.add(p); return add(p, geo, O.M.gold); });
  add(L, new THREE.CylinderGeometry(.035, .035, 1.7, 24).rotateZ(Math.PI / 2), O.M.light, 0, -.08, 0);
  O.fence = rbox(L, .6, .08, .075, .012, O.M.chrome, 0, .3, 0); O.bolt = rbox(L, .62, .16, .16, .025, O.M.chrome, 0, -.56, .05);
  for (const x of [-.46, .46]) rbox(L, .1, .34, .26, .02, O.M.dark, x, -.56, .05);
  O.lockLight = light(L, 0xffd7a0, 0, -.5, .7, .9, 4); O.lockRim = light(L, 0x9fd8ff, 0, .7, .1, .6, 3);
}

/* ------------------------------------------------------------------ what moves */
const angleAt = t => { const f = clamp(t * V3.rate, 0, V3.dial.length - 1.001), i = Math.floor(f); return lerp(V3.dial[i], V3.dial[i + 1], f - i); };
const speedAt = t => t < .01 ? 1500 : Math.abs(angleAt(t + .004) - angleAt(t - .004)) / .008;
function pose(t) {
  const inside = t >= EV.inside && t < EV.out - .1; O.out.visible = !inside; O.lock.visible = inside;
  const sp = speedAt(t), rest = EV.rests.findIndex(([a, b]) => t >= a && t < b);
  O.dial.rotation.z = angleAt(t) * D2R; O.blur.opacity = sm(seg(sp, 140, 620)); O.blurMesh.visible = O.blur.opacity > 0;
  O.winLight.intensity = .05 + (rest >= 0 ? .1 * lit(t, EV.rests[rest][0], .9) : 0);
  O.lamps.forEach((m, i) => { const on = lit(t, EV.stops[i], 1), count = Math.abs(t - EV.lamps[i] - .06) < .06; m.color.set(on ? GREEN : P.plate).multiplyScalar(on ? Math.min(1.6, on) : count ? 1.3 : .07); });
  shine(O.secret, .5 + .6 * lit(t, EV.secret));
  const w = sm(seg(t, EV.watch - .12, EV.watch)); shine(O.count, lit(t, EV.count)); shine(O.watch, lit(t, EV.watch));
  O.count.me.scale.y = Math.max(.001, 1 - w); O.count.me.visible = w < 1; O.watch.me.scale.y = Math.max(.001, w); O.watch.me.visible = w > 0;
  const op = sm(seg(t, EV.flag, EV.flag + .08));
  O.locked.me.visible = op < .5; O.locked.me.scale.y = Math.max(.001, 1 - 2 * op); O.open.me.visible = op >= .5; O.open.me.scale.y = Math.max(.001, 2 * op - 1);
  shine(O.locked, 1); shine(O.open, lit(t, EV.flag + .04)); O.flagLight.color.set(op < .5 ? RED : GREEN); O.flagLight.intensity = .12 + (op >= .5 ? .25 * lit(t, EV.flag) : 0);
  if (inside) {
    O.wheels.forEach((m, i) => { const a = EV.inside + .08 * i; m.rotation.z = [.2, -.3, 1.5][i] * (1 - sm(seg(t, a, a + .22))) + .03 * ring(t, a + .24, 8, 12); });
    O.fence.position.y = .3 - .078 * sm(seg(t, EV.fence, EV.fence + .06)) + .008 * ring(t, EV.fence + .06, 10, 16); O.bolt.position.x = .26 * sm(seg(t, EV.bolt, EV.bolt + .12));
    O.lockLight.intensity = 3.2; O.lockRim.intensity = 1.6;
  }
  O.bars.forEach(b => { b.position.x = b.userData.s * (1.0 - .16 * sm(seg(t, EV.out, EV.out + .16))); });
  O.studs.forEach((s, i) => { s.position.z = .035 - .06 * sm(seg(t, EV.out + .04 + i * .016, EV.out + .1 + i * .016)); });
  O.handle.rotation.z = -14 * (1 - Math.pow(1 - seg(t, ...EV.handle), 2.4));
  O.door.rotation.y = -(112 * sm(seg(t, ...EV.door)) + 2 * ring(t, EV.door[1], 3, 5)) * D2R;
  const lr = sm(seg(t, EV.door[0] + .03, EV.door[0] + .5)); O.room.visible = t > EV.door[0] - .05;
  O.roomA.intensity = 16 * lr; O.roomB.intensity = 4 * lr; O.doorway.intensity = 2.2 * lr; O.caseLight.intensity = 2.4 * lr;
  /* the frame and the plate turn over for each reveal, the plate once more for the request */
  const turns = EV.reveals.slice(1).map(a => a + .02);
  O.frame.rotation.y = Math.PI * turns.reduce((a, b) => a + sm(seg(t, b, b + .3)) + .02 * ring(t, b + .3, 4, 7), 0);
  const fi = turns.filter(a => t >= a + .15).length; O.pics.forEach((m, i) => { m.visible = i === fi; });
  const pt = [...turns, EV.cta - .2], pr = pt.reduce((a, b) => a + sm(seg(t, b, b + .24)), 0), li = pt.filter(a => t >= a + .12).length;
  O.topPlate.rotation.x = Math.PI * pr; O.topPlate.position.z = FZ + .24 + .2 * Math.abs(Math.sin(Math.PI * pr));
  O.lines.forEach((l, i) => { l.me.visible = i === li; shine(l, lit(t, i ? pt[i - 1] + .22 : EV.door[1])); });
  const ask = t > EV.cta - .25; O.q.forEach((q, i) => { q.me.visible = ask; shine(q, lit(t, EV.ask + i * .12, 1)); }); O.close.me.visible = ask; shine(O.close, lit(t, EV.close));  /* dark until then: the spoken words sit there */
  O.dust.position.y = Math.sin(t * .5) * .05 + t * .01;
}

const quad = u => 1 - (1 - u) * (1 - u);
const EASE = { snap: quad, whip: ease, dive: u => Math.pow(u, 1.8), fly: ease, out: outCubic, end: sm, stop: sm, look: sm, crash: outCubic, in: quad };
function held(i, t) {   /* a hold drifts on slowly, so the shot never freezes; the digit's rests stand still */
  const [a, , L, az, el, d, roll, kind] = V3.poses[i], dt = kind === "stop" ? 0 : Math.min(2.6, Math.max(0, t - a)) * (kind === "end" ? .5 : 1);
  return { L, az: az - Math.sign(az) * 4 * dt, el: el + .8 * dt, d: d * (1 - .035 * dt), roll: roll * (1 - .2 * dt) };
}
const halt = (n, b) => { let f = 1, r = 0; while (n) { f /= b; r += f * (n % b); n = Math.floor(n / b); } return r - .5; };
function shoot(t, j) {
  const ps = V3.poses; let i = 0; while (i < ps.length - 1 && t >= ps[i + 1][0] - ps[i + 1][1]) i++;
  const p = ps[i]; let c;
  if (!i || t >= p[0] || p[7] === "in") c = held(i, t);
  else {
    const A = held(i - 1, p[0] - p[1]), u = EASE[p[7]](seg(t, p[0] - p[1], p[0]));
    c = { L: A.L.map((v, k) => lerp(v, p[2][k], u)), az: lerp(A.az, p[3], u), el: lerp(A.el, p[4], u), d: lerp(A.d, p[5], u), roll: lerp(A.roll, p[6], u) };
  }
  if (i && p[7] !== "stop" && p[7] !== "dive") { const s = ring(t, p[0], 5, 13); c.roll += 1.6 * s * Math.sign(p[6] || 1); c.d *= 1 - .01 * s; }
  const a = c.az * D2R, e = c.el * D2R, L = new THREE.Vector3(...c.L);
  CAM.position.set(L.x + c.d * Math.sin(a) * Math.cos(e), L.y + c.d * Math.sin(e), L.z + c.d * Math.cos(a) * Math.cos(e));
  CAM.up.set(0, 1, 0).applyAxisAngle(L.clone().sub(CAM.position).normalize(), c.roll * D2R); CAM.lookAt(L);
  CAM.setViewOffset(W, H, SUB > 1 ? halt(j + 1, 2) : 0, 120 + (SUB > 1 ? halt(j + 1, 3) : 0), W, H);  /* the subject sits above the middle: captions and the app's buttons are below */
}

/* ------------------------------------------------------------------ the kit */
setupKit({
  load(spec) {
    V3 = spec.vault; EV = V3.ev; P = VAULT_PALETTES[spec.palette] || VAULT_PALETTES.steel;
    GL = new THREE.WebGLRenderer({ canvas: document.getElementById("gl"), antialias: true, preserveDrawingBuffer: true, powerPreference: "high-performance" });
    GL.setPixelRatio(1); GL.setSize(W, H, false); GL.toneMapping = THREE.ACESFilmicToneMapping; GL.toneMappingExposure = 1.4;
    const g = GL.getContext(), x = g.getExtension("WEBGL_debug_renderer_info");
    SUB = /swiftshader|llvmpipe|software|basic render/i.test(x ? g.getParameter(x.UNMASKED_RENDERER_WEBGL) : "") ? 1 : 4;
    SCN = new THREE.Scene(); SCN.background = new THREE.Color(P.bg); SCN.fog = new THREE.FogExp2(P.bg, .035); SCN.environment = environment();
    CAM = new THREE.PerspectiveCamera(50, W / H, .02, 60);
    O = { M: { door: std(P.door, .95, .48), dark: std(P.dark, .9, .5), light: std(0xa2aeb4, 1, .34), trim: std(P.trim, 1, .34), chrome: std(0xd5dde1, 1, .2), enamel: std(0x0a0c0e, .3, .4), gold: std(0xe0b04e, 1, .3) } };
    O.out = new THREE.Group(); SCN.add(O.out);
    buildWall(); buildDoor(); buildRoom(); buildLock();
    const key = new THREE.DirectionalLight(P.key, 2.2); key.position.set(-3, 3.4, 4); SCN.add(key);
    const rim = new THREE.DirectionalLight(P.warm, .8); rim.position.set(4, -2.5, 2); SCN.add(rim);
    light(O.out, P.warm, 5, -1.9, 1.8, 2.4, 6); light(O.out, P.key, 5, 1.8, -1.4, 2.4, 6);
    ACC = canvas(W, H, () => {}); AX = ACC.getContext("2d"); GLOW = canvas(W / 4, H / 4, () => {}); GX = GLOW.getContext("2d");
  },
  draw(x, t) {
    const moving = speedAt(t) > 60 || V3.poses.some((p, i) => i && t > p[0] - p[1] - .03 && t < p[0] + .05), n = SUB > 1 && moving ? SUB * 3 : SUB;
    for (let k = 0; k < n; k++) {
      const ts = n > 1 ? t + ((k + .5) / n - .5) * (moving ? .022 : .012) : t;
      pose(ts); shoot(ts, k); GL.render(SCN, CAM); AX.globalAlpha = 1 / (k + 1); AX.drawImage(GL.domElement, 0, 0);
    }
    x.drawImage(ACC, 0, 0);
    /* a soft glow round the brightest parts, then a vignette */
    GX.filter = "brightness(.62) contrast(2.6) blur(7px)"; GX.drawImage(ACC, 0, 0, W / 4, H / 4); GX.filter = "none";
    x.save(); x.globalCompositeOperation = "lighter"; x.globalAlpha = .32; x.drawImage(GLOW, 0, 0, W, H); x.restore();
    const v = x.createRadialGradient(W / 2, H * .45, H * .28, W / 2, H * .48, H * .68); v.addColorStop(0, "rgba(0,0,0,0)"); v.addColorStop(1, "rgba(0,0,0,.62)"); x.fillStyle = v; x.fillRect(0, 0, W, H);
    /* the spoken words, except where a plate says them or the dial must be read; a word with a digit is never shown */
    const { sc, lt } = sceneAt(t);
    if (["hook", "crack", "reveal", "cta"].includes(sc.type)) {
      const cap = captionAt(sc, lt); if (cap) cap.words = cap.words.filter(w => !/\d/.test(w.text));
      if (cap && cap.words.length) drawCaption(x, cap, W / 2, (sc.type === "reveal" ? 1600 : 1520) + (S.lang === "ml" ? 50 : 0), { family: COND, weight: "bold", px: S.lang === "ml" ? 74 : 96, minPx: 56, maxW: 900, upper: S.lang !== "ml", fill: "#ffffff", active: P.plate, stroke: "rgba(4,6,8,.9)", strokeW: 16, shadow: "rgba(0,0,0,.6)", futureAlpha: .4 });
    }
  },
});
