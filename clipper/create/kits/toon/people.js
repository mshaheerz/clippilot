/* Toon Story kit, part 2: people and animals. A person is a big round head with a drawn face, a small body, jointed arms and
   legs. kind -> what it wears; the cast of the script may change colours, hair, hat, beard, glasses, clothes. */
"use strict";
const SKINS = { light: "#dba67e", tan: "#b87b50", brown: "#9a5f38", dark: "#6b4028", pale: "#a9c2c4", shadow: "#16141d" };
const HAIRS = { black: "#1d1a22", brown: "#4a2e1f", grey: "#8f8f96", white: "#dcdce0", red: "#8a3a1f", blonde: "#c99a4a" };
const PEOPLE = {
  man: { wear: "shirt", color: "teal", color2: "navy", hair: "black", style: "short", beard: "moustache" },
  woman: { wear: "saree", color: "red", color2: "gold", hair: "black", style: "bun", bindi: 1, lash: 1 },
  boy: { wear: "shirt", color: "yellow", color2: "blue", hair: "black", style: "short", size: .74, child: 1 },
  girl: { wear: "frock", color: "pink", color2: "white", hair: "black", style: "tails", size: .72, child: 1, lash: 1 },
  youngman: { wear: "shirt", color: "green", color2: "black", hair: "black", style: "curly", beard: "stubble" },
  youngwoman: { wear: "kurta", color: "purple", color2: "gold", hair: "black", style: "braid", lash: 1, bindi: 1 },
  oldman: { wear: "mundu", color: "white", color2: "white", hair: "white", style: "rim", beard: "moustache", old: 1 },
  oldwoman: { wear: "saree", color: "white", color2: "red", hair: "white", style: "bun", glasses: 1, old: 1, lash: 1 },
  postman: { wear: "uniform", color: "khaki", color2: "#94753f", hair: "grey", style: "rim", hat: "cap", beard: "moustache", bag: 1 },
  driver: { wear: "uniform", color: "khaki", color2: "#94753f", hair: "grey", style: "rim", beard: "moustache" },
  police: { wear: "uniform", color: "khaki", color2: "#94753f", hair: "black", style: "short", hat: "police", beard: "moustache" },
  watchman: { wear: "uniform", color: "#4a6a8c", color2: "navy", hair: "grey", style: "rim", hat: "cap", beard: "moustache", old: 1 },
  farmer: { wear: "bare", color: "#7a4a3a", color2: "white", hair: "black", style: "short", hat: "towel", beard: "stubble" },
  fisherman: { wear: "lungi", color: "blue", color2: "red", hair: "black", style: "curly", hat: "towel", beard: "beard" },
  shopkeeper: { wear: "mundu", color: "orange", color2: "white", hair: "black", style: "rim", beard: "moustache" },
  teacher: { wear: "saree", color: "green", color2: "yellow", hair: "black", style: "bun", glasses: 1, lash: 1, bindi: 1 },
  doctor: { wear: "coat", color: "white", color2: "navy", hair: "black", style: "short", glasses: 1 },
  nurse: { wear: "frock", color: "white", color2: "white", hair: "black", style: "bun", lash: 1 },
  priest: { wear: "bare", color: "white", color2: "gold", hair: "black", style: "knot", mark: 1 },
  monk: { wear: "robe", color: "orange", color2: "red", hair: "white", style: "long", beard: "long", old: 1, mark: 1 },
  businessman: { wear: "suit", color: "#2c3245", color2: "#2c3245", hair: "black", style: "short" },
  thief: { wear: "shirt", color: "black", color2: "black", hair: "black", style: "short", hat: "band", beard: "stubble", mask: 1 },
  bride: { wear: "saree", color: "red", color2: "gold", hair: "black", style: "long", hat: "veil", bindi: 1, lash: 1, jewel: 1 },
  king: { wear: "robe", color: "purple", color2: "gold", hair: "black", style: "long", hat: "crown", beard: "beard" },
  soldier: { wear: "uniform", color: "#5a6b3c", color2: "#46552e", hair: "black", style: "short", hat: "helmet" },
  ghost: { wear: "saree", color: "white", color2: "white", hair: "black", style: "wild", skin: "pale", ghost: 1, lash: 1 },
  ghostman: { wear: "mundu", color: "white", color2: "white", hair: "grey", style: "rim", skin: "pale", ghost: 1, beard: "moustache" },
  shadow: { wear: "robe", color: "#14121b", color2: "#14121b", hair: "black", style: "short", skin: "shadow", shadow: 1 },
};
const ANIMALS = {
  dog: { l: .52, r: .17, leg: .26, head: .2, ear: "flop", snout: .1, tail: "up", color: "#b98652", belly: "#ecd9b6" },
  cat: { l: .4, r: .125, leg: .18, head: .19, ear: "point", snout: .035, tail: "long", color: "#2b2733", eye: "#f2c63c" },
  cow: { l: .95, r: .33, leg: .5, head: .26, ear: "side", snout: .15, tail: "cow", horn: .16, color: "#e9e0d0", spots: "#7a4e30" },
  goat: { l: .55, r: .19, leg: .34, head: .18, ear: "side", snout: .1, tail: "stub", horn: .16, beard: 1, color: "#d8cbb4" },
  tiger: { l: .95, r: .27, leg: .36, head: .32, ear: "round", snout: .09, tail: "long", color: "#e08a2f", stripes: 1, belly: "#f6ead2", eye: "#f2d43c" },
  wolf: { l: .7, r: .2, leg: .38, head: .23, ear: "point", snout: .15, tail: "bush", color: "#5d626f", belly: "#b9bec8", eye: "#f2d43c" },
  elephant: { l: 1.35, r: .62, leg: .62, head: .5, ear: "fan", trunk: 1, tail: "cow", tusk: 1, color: "#77757f" },
  monkey: { l: .3, r: .15, leg: .24, head: .22, ear: "round", snout: .06, tail: "long", color: "#7a5638", belly: "#dcb890" },
  rat: { l: .22, r: .09, leg: .06, head: .1, ear: "round", snout: .05, tail: "long", color: "#6d6670" },
  crow: { bird: 1, r: .13, head: .1, beak: .11, color: "#1b1a24" },
  owl: { bird: 1, r: .17, head: .17, beak: .05, color: "#7d5a3a", owl: 1, belly: "#d8bf98", eye: "#f2c63c" },
  hen: { bird: 1, r: .16, head: .09, beak: .05, color: "#b0552e", comb: 1 },
  bat: { bird: 1, r: .1, head: .1, beak: 0, color: "#2a2533", bat: 1 },
  snake: { snake: 1, r: .07, head: .1, color: "#4b6a2f", belly: "#c9c07a" },
};

/* ------------------------------------------------ the drawn face */
/* f: wide, brow, lx, ly (look), mouth, smile, shut, tear; o: what the person is like. Drawn on a 768 grid. */
function drawFace(c, f, o) {
  const K = c.canvas.width / 768, line = "#0b0a14"; c.setTransform(K, 0, 0, K, 0, 0); c.clearRect(0, 0, 768, 768); c.lineCap = c.lineJoin = "round";
  const ey = o.child ? 330 : 292, ex = o.child ? 126 : 122, big = o.child ? 1.1 : 1;
  if (o.shadow) { for (const s of [-1, 1]) { c.fillStyle = "#fff6d8"; c.beginPath(); c.ellipse(384 + s * 105, 320, 46 + f.wide * 14, Math.max(3, (34 + f.wide * 26) * (1 - f.shut)), s * .25, 0, 7); c.fill(); } if (f.mouth > .1 || f.smile > .3) { c.strokeStyle = "#fff6d8"; c.lineWidth = 12 + f.mouth * 40; c.beginPath(); c.arc(384, 440, 130, .5, PI - .5); c.stroke(); } return; }
  if (o.mask) { c.fillStyle = "#17151d"; c.beginPath(); c.ellipse(384, ey, 262, 104, 0, 0, 7); c.fill(); }
  if (o.blush || o.child) { c.fillStyle = "rgba(214,84,70,.28)"; for (const s of [-1, 1]) { c.beginPath(); c.ellipse(384 + s * 205, ey + 130, 46, 30, 0, 0, 7); c.fill(); } }
  if (o.beard === "stubble") { c.fillStyle = "rgba(30,24,34,.3)"; for (let i = 0; i < 70; i++) { const a = .25 + 2.64 * (i / 69), q = 205 + (i * 37 % 60); c.beginPath(); c.arc(384 + Math.cos(a) * q * 1.05, 450 + Math.sin(a) * q * .95, 5, 0, 7); c.fill(); } }
  if (o.beard === "beard" || o.beard === "long") { c.fillStyle = o.hairC; c.strokeStyle = line; c.lineWidth = 9; c.beginPath(); c.moveTo(84, 380); c.bezierCurveTo(130, 520, 210, 520, 262, 520); c.bezierCurveTo(330, 480, 438, 480, 506, 520); c.bezierCurveTo(558, 520, 638, 520, 684, 380); c.lineTo(768, 420); c.lineTo(768, 768); c.lineTo(0, 768); c.lineTo(0, 420); c.closePath(); c.fill(); c.stroke(); }
  for (const s of [-1, 1]) {
    const x = 384 + s * ex, rx = (62 + f.wide * 10) * big, ry = (72 + f.wide * 20) * big * (1 - f.shut), low = f.angry || 0; c.lineWidth = 11; c.strokeStyle = line;
    if (ry < 10) { c.beginPath(); c.moveTo(x - 56, ey + 8); c.quadraticCurveTo(x, ey + (f.smile > .4 ? -30 : 28), x + 56, ey + 8); c.stroke(); }
    else {
      c.save(); c.fillStyle = o.ghost ? "#f4fbfa" : "#fbf6ea"; c.beginPath(); c.ellipse(x, ey, rx, ry, 0, 0, 7); c.fill(); c.clip(); const r = (o.child ? 38 : 33) - f.wide * 11, px = x + f.lx * 34, py = ey + 6 + f.ly * 34;
      { c.fillStyle = o.ghost ? "#8fb3b8" : "#15101a"; c.beginPath(); c.arc(px, py, r * (o.ghost ? .8 : 1), 0, 7); c.fill(); } if (!o.ghost) { c.fillStyle = "#fff"; c.beginPath(); c.arc(px - r * .35, py - r * .4, r * .3, 0, 7); c.fill(); }
      const lid = (o.old ? .4 : .26) * (1 - f.wide) + low * .2; if (lid > .03) { c.fillStyle = o.lidC; c.beginPath(); c.moveTo(x - 100, ey - ry - 12); c.lineTo(x + 100, ey - ry - 12); c.lineTo(x + 100, ey - ry + ry * 2 * lid * (1 - s * low * .7)); c.lineTo(x - 100, ey - ry + ry * 2 * lid * (1 + s * low * .7)); c.fill(); }
      c.restore(); c.beginPath(); c.ellipse(x, ey, rx, ry, 0, 0, 7); c.stroke();
    }
    if (o.lash) { c.lineWidth = 9; for (const q of [.25, .6]) { c.beginPath(); c.moveTo(x + s * rx * Math.cos(q), ey - ry * Math.sin(q)); c.lineTo(x + s * (rx + 26) * Math.cos(q), ey - (ry + 26) * Math.sin(q)); c.stroke(); } }
    if (!o.ghost || o.beard) { c.strokeStyle = o.browC; c.lineWidth = o.lash ? 15 : o.child ? 16 : 26; c.beginPath(); const by = ey - 104 - f.wide * 26 + low * 18; c.moveTo(x - s * 52, by - f.brow * 24); c.quadraticCurveTo(x, by - 16, x + s * 56, by + 10 + f.brow * 14); c.stroke(); }
    if (o.old || o.ghost) { c.strokeStyle = o.ghost ? "rgba(40,60,70,.6)" : o.lineC; c.lineWidth = o.ghost ? 14 : 7; c.beginPath(); c.arc(x, ey + (o.ghost ? 52 : 84), 48, .5, 2.6); c.stroke(); }
    if (o.glasses) { c.strokeStyle = "#1a1820"; c.lineWidth = 12; c.beginPath(); c.arc(x, ey, 92, 0, 7); c.stroke(); c.beginPath(); c.moveTo(x + s * 92, ey - 10); c.lineTo(x + s * 250, ey - 30); c.stroke(); }
    if (f.tear > .02) { c.fillStyle = "rgba(150,205,240,.9)"; c.strokeStyle = "#3a5a80"; c.lineWidth = 5; const q = (f.tearT || 0) + (s > 0 ? .5 : 0), y = ey + 88 + (q % 1) * 190; c.globalAlpha = f.tear * (1 - (q % 1) * .6); c.beginPath(); c.moveTo(x + s * 26, y - 30); c.quadraticCurveTo(x + s * 26 + 22, y + 6, x + s * 26, y + 14); c.quadraticCurveTo(x + s * 26 - 22, y + 6, x + s * 26, y - 30); c.fill(); c.stroke(); c.globalAlpha = 1; }
  }
  if (o.glasses) { c.strokeStyle = "#1a1820"; c.lineWidth = 12; c.beginPath(); c.arc(384, ey - 4, 34, PI + .3, -.3); c.stroke(); }
  if (o.bindi) { c.fillStyle = "#b3202a"; c.beginPath(); c.arc(384, ey - 92, 17, 0, 7); c.fill(); }
  if (o.mark) { c.fillStyle = "#e9dcb8"; for (const y of [-128, -106, -84]) c.fillRect(300, ey + y, 168, 11); c.fillStyle = "#b3202a"; c.beginPath(); c.arc(384, ey - 98, 13, 0, 7); c.fill(); }
  const my = o.child ? 575 : 598, m = f.mouth, sm = f.smile;
  if (m > .08) { c.fillStyle = "#3a0d14"; c.strokeStyle = line; c.lineWidth = 10; const w = lerp(36, 66, Math.min(1, m * 1.4)) * (1 + .3 * Math.max(0, sm)), h = 8 + m * 54; c.beginPath(); c.ellipse(384, my, w, h, 0, 0, 7); c.fill(); c.save(); c.clip(); c.fillStyle = "#f7f2e6"; c.fillRect(290, my - h - 24, 190, 24 + h * .5); c.fillStyle = "#b8434a"; c.beginPath(); c.ellipse(384, my + h * .8, w * .7, h * .5, 0, 0, 7); c.fill(); c.restore(); c.stroke(); }
  else { c.strokeStyle = line; c.lineWidth = 11; c.beginPath(); const w = 40 + Math.abs(sm) * 34; c.moveTo(384 - w, my - sm * 14); c.quadraticCurveTo(384, my + sm * 34 + 4, 384 + w, my - sm * 14); c.stroke(); if (o.lash && !o.ghost) { c.strokeStyle = "rgba(160,40,50,.75)"; c.lineWidth = 7; c.beginPath(); c.moveTo(384 - w * .7, my + 13 - sm * 6); c.quadraticCurveTo(384, my + sm * 34 + 16, 384 + w * .7, my + 13 - sm * 6); c.stroke(); } }
  if (["moustache", "beard", "long"].includes(o.beard)) { c.fillStyle = o.beard === "moustache" ? shade(o.hairC, o.hairC === HAIRS.black ? .06 : .12) : o.hairC; c.strokeStyle = line; c.lineWidth = 9; c.beginPath(); const q = 532 - m * 8; c.moveTo(384, q - 24); c.bezierCurveTo(450, q - 46, 516, q - 4, 548, q + 40); c.bezierCurveTo(500, q + 46, 430, q + 32, 384, q + 14); c.bezierCurveTo(338, q + 32, 268, q + 46, 220, q + 40); c.bezierCurveTo(252, q - 4, 318, q - 46, 384, q - 24); c.fill(); c.stroke(); }
  if (o.old && !o.beard) { c.strokeStyle = o.lineC; c.lineWidth = 7; for (const s of [-1, 1]) { c.beginPath(); c.arc(384 + s * 90, 560, 60, s > 0 ? -.6 : PI - .5, s > 0 ? .5 : PI + .6); c.stroke(); } }
}

/* ------------------------------------------------ building a person */
const _checks = (a, b) => tex(cv(256, 256, g => { g.fillStyle = a; g.fillRect(0, 0, 256, 256); for (let i = 0; i < 256; i += 32) { g.fillStyle = rgba(b, .55); g.fillRect(i, 0, 12, 256); g.fillRect(0, i, 256, 12); } }), [4, 1.4]);
function makePerson(spec) {
  const o = { ...PEOPLE[spec.kind] || PEOPLE.man, ...spec }, P = { o, root: new T3.Group(), person: true, size: o.size || 1 }, sk = SKINS[o.skin] || SKINS.brown, hc = HAIRS[o.hair] || col(o.hair, HAIRS.black), c1 = col(o.color), c2 = col(o.color2, "#26365f");
  P.look = { ...o, hairC: hc, browC: hc === HAIRS.black ? "#17141b" : shade(hc, .25), lidC: shade(sk, -.16), lineC: rgba(shade(sk, -.5), .6) };
  const T = { sk: toon(sk), c1: toon(c1), c2: toon(c2), dark: toon("#2a1c14"), hair: toon(hc) }, tilt = P.tilt = new T3.Group(), torso = P.torso = new T3.Group(), head = P.head = new T3.Group(); P.root.add(tilt); tilt.add(torso); torso.add(head); head.position.y = .5;
  const W0 = o.wear, bare = W0 === "bare", fem = o.lash && !o.child, body = lathe(fem ? [[0, 0], [.185, 0], [.2, .05], [.165, .18], [.185, .32], [.15, .44], [.1, .5], [0, .52]] : [[0, 0], [.2, 0], [.225, .06], [.215, .25], [.18, .42], [.12, .5], [0, .52]]);
  const topM = bare ? T.sk : W0 === "saree" ? T.c2 : T.c1; mesh(body, topM, torso, .018);
  const ring = (r, y, h, m, line = .006) => mesh(lathe([[r, y], [r + .012, y + .004], [r + .012, y + h - .004], [r, y + h]]), m, torso, line);
  if (["shirt", "mundu", "lungi", "uniform", "suit"].includes(W0)) { for (let i = 0; i < 3; i++) at(mesh(ball(.011, 8, 6), toon(shade(c1, -.5)), torso, 0), 0, .15 + i * .1, .229 - i * .015); for (const s of [-1, 1]) at(mesh(rbox(.12, .035, .03, .012), toon(shade(c1, .15)), torso, .006), s * .055, .475, .115, -.5, 0, s * -.5); }
  if (W0 === "uniform") { for (const s of [-1, 1]) at(mesh(rbox(.1, .09, .02, .01), T.c2, torso, .007), s * .1, .33, .178, -.2, s * .45, 0); ring(.222, .035, .05, toon("#3a2418")); at(mesh(rbox(.06, .05, .02, .008), toon("#d9b24a"), torso, .006), 0, .062, .243); }
  if (W0 === "suit") { const v = mesh(new T3.ConeGeometry(.075, .26, 3), toon("#efe9dc"), torso, .006); at(v, 0, .36, .165, PI - .16, 0, 0); at(mesh(rbox(.035, .2, .012, .006), toon("#a8262b"), torso, .005), 0, .34, .212, -.18, 0, 0); }
  if (W0 === "coat") { mesh(lathe([[.21, -.3], [.245, -.3], [.24, .06], [.225, .28], [.19, .42], [.14, .49]], 36), T.c1, torso, .014); at(mesh(donut(.1, .012, 6, 20, PI), toon("#3a3f4c"), torso, .005), 0, .44, .16, .4, 0, PI); }
  if (o.bag) { const st = mesh(donut(.265, .017, 6, 40), toon("#5a3820"), torso, .008); st.scale.set(.93, 1.12, .9); st.rotation.set(.75, PI / 2 - .35, 0, "YXZ"); st.position.y = .27; at(mesh(rbox(.3, .24, .11, .03, 3), toon("#7c5230"), torso, .014), -.27, .03, .06, 0, -1.2, 0); }
  if (spec.kind === "priest") at(mesh(donut(.235, .009, 5, 36), toon("#efe2b8"), torso, .004), 0, .27, 0, .7, PI / 2 - .3, 0);
  if (o.jewel || o.kind === "bride" || spec.kind === "king") for (const q of [[.105, .47], [.135, .41]]) at(mesh(donut(q[0], .012, 6, 26), toon("#e2b23e"), torso, .005), 0, q[1], .035, PI / 2 - .35, 0, 0);
  /* below the waist */
  const L0 = { mundu: .37, lungi: .33, bare: .27, saree: .4, robe: .4, kurta: .2, frock: .22 }[W0]; P.skirt = null;
  if (L0) {
    const m = W0 === "lungi" ? toon(0xffffff, { map: _checks(c2, "#f2e8d0") }) : W0 === "mundu" || bare ? toon(col(bare ? o.color2 === "gold" ? "white" : o.color2 : "white")) : T.c1, wide = W0 === "frock" ? .33 : W0 === "robe" ? .28 : .255, g = P.skirt = new T3.Group(); tilt.add(g);
    mesh(lathe([[.0, .05], [.205, .05], [.228, 0], [lerp(.228, wide, .6), -L0 * .6], [wide, -L0], [wide - .02, -L0]], 32), m, g, .017); if (W0 !== "lungi") mesh(lathe([[wide + .001, -L0 + .015], [wide + .008, -L0 + .015], [wide + .001, -L0 + .06]], 32), toon(W0 === "mundu" || bare ? "#c9962f" : c2), g, 0);
    if (W0 === "mundu" || W0 === "lungi" || bare) mesh(lathe([[.225, .0], [.243, .01], [.243, .06], [.22, .07]], 32), m, g, .008);
  }
  if (W0 === "saree") { const s = mesh(donut(.2, .032, 6, 36), T.c1, torso, .012); s.scale.set(1.02, 1.2, 3.1); at(s, 0, .26, 0, .1, 0, .62); at(mesh(rbox(.17, .5, .035, .015), T.c1, torso, .012), .13, .18, -.2, .12, 0, -.05); }
  if (W0 === "robe") { ring(.222, .03, .05, T.c2); at(mesh(rbox(.05, .4, .02, .01), T.c2, torso, .006), 0, .24, .215, -.12, 0, 0); }
  /* head */
  const hs = mesh(ball(.31, 44, 32), T.sk, head, .022); hs.position.y = .27; hs.scale.set(.98, 1.04, .95); for (const s of [-1, 1]) { at(mesh(ball(.07, 16, 12), T.sk, head, .016), s * .305, .25, 0).scale.set(.6, 1, .8); if (o.lash && !o.ghost) at(mesh(ball(.02, 10, 8), toon("#e2b23e"), head, .005), s * .325, .17, .03); }
  hairOf(o, head, T.hair, hc); head.traverse(m => { m.castShadow = false; }); hs.castShadow = true; hatOf(o, head, T, c1);
  if (o.beard === "long") { const b = mesh(new T3.ConeGeometry(.17, .42, 18), T.hair, head, .016); b.scale.z = .6; at(b, 0, -.1, .2, PI, 0, 0); }
  P.fc = cv(512, 512, () => {}); P.ft = tex(P.fc); const fm = new T3.Mesh(new T3.SphereGeometry(.3145, 36, 28, PI / 2 - 1, 2, .92, 1.55), toon(0xffffff, { map: P.ft, transparent: true })); fm.position.copy(hs.position); fm.scale.copy(hs.scale); fm.renderOrder = 2; head.add(fm);
  if (!o.shadow) { const n = mesh(ball(o.child || fem ? .032 : .045, 16, 12), toon(shade(sk, .06)), head, .01); n.position.set(0, .235, .312); n.scale.set(1, .85, .8); }
  /* limbs */
  const sleeve = bare ? T.sk : W0 === "saree" ? T.c2 : T.c1, long = ["coat", "suit", "robe", "kurta"].includes(W0), leg = L0 && W0 !== "kurta" ? T.sk : W0 === "kurta" ? T.c2 : o.color2 ? T.c2 : T.dark, seg = (m, r, l, p) => mesh(caps(r, l), m, p, .015), thin = fem || o.child ? .85 : 1;
  P.arm = [-1, 1].map(s => ({ s, u: seg(sleeve, .058 * thin, .17, torso), f: seg(long ? sleeve : T.sk, .045 * thin, .17, torso), h: mesh(ball(.062 * thin, 18, 14), T.sk, torso, .014), e: V3() }));
  if (o.lash && !o.ghost) P.arm.forEach(a => { const b = mesh(donut(.05, .012, 6, 18), toon("#e2b23e"), a.f, .004); at(b, 0, .1, 0, PI / 2, 0, 0); });
  P.leg = [-1, 1].map(s => ({ s, u: seg(leg, .072 * thin, .14, tilt), f: seg(leg, .062 * thin, .14, tilt), h: mesh(rbox(.125, .085, .22, .04, 3), ["mundu", "bare", "lungi", "saree", "robe"].includes(W0) ? T.sk : T.dark, tilt, .013) }));
  P.hold = [new T3.Group(), new T3.Group()]; P.hold.forEach(h => torso.add(h));
  if (o.ghost || o.shadow) P.root.traverse(m => { if (m.isMesh && m.parent && m !== fm) m.castShadow = false; });
  if (o.ghost) { const a = glow("#9fd6e6", 2.3, tilt, .3); a.position.set(0, .8, -.3); P.aura = a; }
  P.root.scale.setScalar(P.size); P.h = 1.56 * P.size + (o.hat && !["band", "towel", "none"].includes(o.hat) ? .1 : 0); P.w = .74 * P.size; P.headY = 1.21 * P.size; P.lastFace = ""; return P;
}
function hairOf(o, head, m, c) {
  const st = o.style, cap = (len, rx, r = .323) => { const h = mesh(new T3.SphereGeometry(r, 36, 20, 0, 6.3, 0, len), m, head, .017); h.position.set(0, .285, -.02); h.rotation.x = rx; h.scale.set(1.01, 1.05, .98); return h; }, ln = toon(shade(c, .16));
  if (o.hat === "none" || !o.hat || !["helmet"].includes(o.hat)) {
    if (st === "bald") return; if (st === "rim") { cap(1.62, -1.02); return; }
    cap(1.6, st === "short" ? -.62 : -.55);
    if (st === "short") for (let i = 0; i < 6; i++) { const h = mesh(new T3.ConeGeometry(.07, .15, 8), m, head, .012); at(h, -.16 + i * .064, .545 - Math.abs(i - 2.5) * .012, .16, 1.15, 0, .5 - i * .1); }
    if (st === "curly") for (let i = 0; i < 17; i++) { const a = i * 2.4, q = .1 + .24 * Math.sqrt(i / 17); at(mesh(ball(.09, 12, 9), m, head, .013), Math.cos(a) * q * 1.05, .62 - q * q * 1.7, Math.sin(a) * q - .04); }
    if (st === "bun") at(mesh(ball(.13, 18, 14), m, head, .016), 0, .5, -.27); if (st === "knot") at(mesh(ball(.09, 14, 10), m, head, .014), 0, .6, -.16);
    if (st === "tails") for (const s of [-1, 1]) { at(mesh(ball(.1, 16, 12), m, head, .015), s * .36, .3, -.05).scale.y = 1.5; at(mesh(ball(.035, 10, 8), toon("#c8322b"), head, .008), s * .31, .42, -.05); }
    if (st === "braid") for (let i = 0; i < 6; i++) at(mesh(ball(.075 - i * .006, 14, 10), m, head, .013), .27 + Math.sin(i * .6) * .03, .1 - i * .095, .06 + i * .012); if (st === "braid") at(mesh(ball(.03, 10, 8), toon("#2fae9a"), head, .007), .28, -.41, .12);
    if (st === "long" || st === "wild") { const b = mesh(rbox(.56, st === "wild" ? .85 : .6, .16, .08, 4), m, head, .016); at(b, 0, st === "wild" ? -.02 : .08, -.2); if (st === "wild") for (const s of [-1, 1]) for (let i = 0; i < 3; i++) at(mesh(caps(.045, .5 + i * .07), m, head, .011), s * (.3 - i * .055), .1 - i * .03, .1 + i * .07, .1, 0, s * (.03 + i * .05)); }
    if (["bun", "braid", "long", "tails", "wild"].includes(st)) at(mesh(cyl(.004, .004, .2, 4), ln, head, 0), 0, .575, .1, 1.1, 0, 0);
  } else cap(1.62, -.95);
}
function hatOf(o, head, T, c1) {
  const y = .465; switch (o.hat) {
    case "cap": case "police": { const c = o.hat === "police" ? toon("#b7955a") : T.c1, band = toon(o.hat === "police" ? "#2a1f4a" : "#7a1d18"); at(mesh(lathe([[.318, 0], [.325, .06], [.345, .13], [.31, .185], [.15, .215], [0, .22]]), c, head, .017), 0, y, -.02, -.1, 0, 0); at(mesh(lathe([[.322, 0], [.333, .004], [.337, .062], [.327, .066]]), band, head, .006), 0, y, -.02, -.1, 0, 0); at(mesh(new T3.CylinderGeometry(.33, .35, .022, 30, 1, false, -1.05, 2.1), toon("#2a1c14"), head, .01), 0, y + .003, .05, .2, 0, 0); at(mesh(ball(.035, 14, 10), toon("#e0b84c"), head, .008), 0, .535, .313); break; }
    case "towel": case "band": { const m = toon(o.hat === "band" ? "#a8262b" : "#efe4cc"); const t = mesh(donut(.315, o.hat === "band" ? .03 : .05, 10, 36), m, head, .012); at(t, 0, .46, -.02, PI / 2 - .12, 0, 0); t.scale.z = o.hat === "band" ? 1.6 : 1.1; at(mesh(rbox(.1, .16, .04, .02), m, head, .01), .3, .42, -.16, 0, .6, -.5); break; }
    case "turban": { const m = toon(col(o.color, "#c8322b")); for (let i = 0; i < 4; i++) at(mesh(donut(.31 - i * .055, .062, 10, 36), i % 2 ? toon(shade(col(o.color, "#c8322b"), .18)) : m, head, .012), 0, .45 + i * .062, -.02, PI / 2 - .1 + (i % 2) * .16, 0, 0); at(mesh(ball(.12, 14, 10), m, head, .01), 0, .63, -.02); break; }
    case "crown": { const g = toon("#e2b23e"); at(mesh(lathe([[.25, 0], [.275, .01], [.29, .14], [.265, .14]]), g, head, .012), 0, .5, -.02); for (let i = 0; i < 9; i++) { const a = i / 9 * 2 * PI; at(mesh(new T3.ConeGeometry(.05, .13, 6), g, head, .01), Math.sin(a) * .28, .69, Math.cos(a) * .28 - .02); at(mesh(ball(.022, 10, 8), toon(i % 2 ? "#c8322b" : "#2b8a86"), head, .005), Math.sin(a) * .295, .57, Math.cos(a) * .295 - .02); } break; }
    case "straw": at(mesh(lathe([[.0, .3], [.1, .28], [.24, .12], [.52, 0], [.5, -.012], [.2, .08]]), toon("#d5b368"), head, .014), 0, .47, -.02, -.08, 0, 0); break;
    case "helmet": { const h = mesh(new T3.SphereGeometry(.35, 32, 18, 0, 6.3, 0, 1.5), toon(o.color === "khaki" ? "#6b7a4a" : shade(col(o.color, "#5a6b3c"), -.1)), head, .016); at(h, 0, .32, -.02, -.12, 0, 0); break; }
    case "veil": { const m = T.c1, h = mesh(new T3.SphereGeometry(.355, 36, 20, 0, 6.3, 0, 1.62), m, head, .016); at(h, 0, .27, -.045, -.78, 0, 0); at(mesh(rbox(.6, .62, .12, .06, 4), m, head, .014), 0, .02, -.24); at(mesh(new T3.SphereGeometry(.359, 36, 4, 0, 6.3, 1.52, .11), T.c2, head, 0), 0, .27, -.045, -.78, 0, 0); break; }
  }
}
const _Y = V3(0, 1, 0), _q = V3();
function bone(m, a, b) { m.position.copy(a).lerp(b, .5); m.quaternion.setFromUnitVectors(_Y, _q.copy(b).sub(a).normalize()); }
/* two bones of length L from a to b, the joint pushed toward pole */
function ik(l, a, b, L, pole) { const d = b.clone().sub(a), n = clamp(d.length(), .06, L * 1.99); d.normalize(); const e = a.clone().addScaledVector(d, n), q = pole.clone().addScaledVector(d, -pole.dot(d)); if (q.lengthSq() < 1e-6) q.set(0, 0, 1); q.normalize(); const k = a.clone().lerp(e, .5).addScaledVector(q, Math.sqrt(Math.max(0, L * L - n * n / 4))); bone(l.u, a, k); bone(l.f, k, e); l.h.position.copy(e); return e; }

/* ------------------------------------------------ poses: plain numbers, so that two of them can be mixed */
const REST = { dx: 0, dz: 0, y: 0, yaw: 0, hip: .44, lean: 0, roll: 0, tilt: 0, hp: 0, hy: 0, hr: 0, lhx: -.31, lhy: .12, lhz: .08, rhx: .31, rhy: .12, rhz: .08, lfy: 0, lfz: 0, rfy: 0, rfz: 0, skirt: 1,
  wide: 0, brow: 0, lx: 0, ly: 0, mouth: 0, smile: 0, shut: 0, tear: 0, angry: 0, alpha: 1 };
const FEEL = { scared: { wide: .9, brow: .9, smile: -.7 }, angry: { angry: 1, brow: -1, smile: -.6 }, sad: { brow: .9, smile: -.9, ly: .3 }, happy: { smile: 1, brow: .15 }, surprised: { wide: 1, brow: .5, mouth: .35 }, calm: { smile: .25 }, sly: { smile: .7, angry: .55, brow: -.5 }, "": {} };
const legs = (p, w, a = .2, lift = .1) => { p.lfz = Math.sin(w) * a; p.rfz = -Math.sin(w) * a; p.lfy = Math.max(0, Math.cos(w)) * lift; p.rfy = Math.max(0, -Math.cos(w)) * lift; p.y = Math.abs(Math.sin(w)) * -.015; };
const hands = (p, l, r) => { if (l) [p.lhx, p.lhy, p.lhz] = l; if (r) [p.rhx, p.rhy, p.rhz] = r; };
/* what each action looks like. p: a pose to fill, a: seconds since it began, c: {t, way (+1 right, -1 left, 0 to the camera), near (where the partner is: -1, 0, 1), seat, seed} */
const ACTS = {
  stand: (p, a, c) => { p.lean = Math.sin(c.t * 1.9 + c.seed) * .008; p.y = 0; },
  walk: (p, a, c) => { const w = a * 7.5; legs(p, w); hands(p, [-.29, .13, .05 - Math.sin(w) * .15], [.29, .13, .05 + Math.sin(w) * .15]); p.roll = Math.sin(w) * .035; p.lean = .05; },
  run: (p, a, c) => { const w = a * 13; legs(p, w, .3, .19); hands(p, [-.24, .22, .16 - Math.sin(w) * .2], [.24, .22, .16 + Math.sin(w) * .2]); p.lean = .24; p.y = Math.abs(Math.cos(w)) * .07; },
  sneak: (p, a, c) => { const w = a * 4; legs(p, w, .17, .15); hands(p, [-.17, .33, .3], [.17, .3, .26]); p.lean = .26; p.hip = .37; p.hy = Math.sin(a * 1.7) * .5; p.lx = Math.sin(a * 1.7); },
  sit: (p, a, c) => { p.hip = c.seat || .17; const low = p.hip < .3; p.lfz = p.rfz = low ? .36 : .27; p.lfy = p.rfy = low ? 0 : 0; p.skirt = .6; hands(p, [-.17, .06, .26], [.17, .06, .26]); },
  kneel: (p, a, c) => { p.hip = .26; p.lfz = p.rfz = -.22; p.skirt = .72; hands(p, [-.2, .1, .2], [.2, .1, .2]); },
  sleep: (p, a, c) => { p.tilt = PI / 2; p.shut = 1; p.y = (c.seat || 0); p.lean = Math.sin(c.t * 1.4) * .012; hands(p, [-.2, .2, .2], [.1, .3, .25]); p.smile = 0; },
  fall: (p, a, c) => { const k = clamp(a / .55); p.tilt = (c.seed % 2 ? 1 : -1) * (PI / 2) * (k * k + (k === 1 ? .06 * Math.exp(-(a - .55) * 7) * Math.sin((a - .55) * 22) : 0)); hands(p, [-.45, .42, .15], [.45, .45, .15]); p.wide = 1 - clamp((a - .8) / .4); p.shut = clamp((a - .9) / .3); p.mouth = .4 * (1 - clamp((a - .8) / .4)); },
  crawl: (p, a, c) => { const w = a * 5; p.hip = .24; p.lean = 1.05; p.hp = -.85; p.lfz = -.3 + Math.sin(w) * .1; p.rfz = -.3 - Math.sin(w) * .1; p.skirt = .7; hands(p, [-.18, .52 + Math.sin(w) * .05, .3], [.18, .52 - Math.sin(w) * .05, .3]); },
  talk: (p, a, c) => { const g = smooth(0, .3, a); hands(p, null, [lerp(.31, .26, g), .12 + g * (.2 + .06 * Math.sin(a * 5.1)), .08 + g * (.22 + .04 * Math.sin(a * 3.7))]); p.hr = Math.sin(a * 2.6) * .05; p.hp = Math.sin(a * 5) * .03; p.talks = 1; },
  shout: (p, a, c) => { hands(p, [-.17, .56, .27], [.17, .56, .27]); p.hp = -.12; p.lean = -.06 + .03 * Math.sin(a * 17); p.mouth = .9; p.wide = .5; p.brow = .4; },
  whisper: (p, a, c) => { hands(p, null, [(c.near || 1) * .12 + .05, .56, .28]); p.lean = .1; p.hy = (c.near || 0) * .35; p.hr = -(c.near || 1) * .12; p.talks = 1; p.lx = c.near || 0; },
  point: (p, a, c) => { const g = outBack(a / .35), s = c.near || 1, h = [s * .5, .46 * g, .22]; if (s > 0) hands(p, null, h); else hands(p, h, null); p.lx = s * .8; p.hy = s * .3; },
  wave: (p, a, c) => { hands(p, null, [.36 + Math.sin(a * 9) * .08, .66 * outBack(a / .3), .12]); p.smile = .8; },
  look: (p, a, c) => { const q = Math.sin(a * 1.5); p.hy = q * .6; p.lx = q * .9; hands(p, null, [.17, .1 + .56 * smooth(0, .4, a), .27]); },
  lookback: (p, a, c) => { const g = smooth(.1, .6, a), s = c.near || (c.seed % 2 ? 1 : -1); p.hy = s * 1.15 * g; p.yaw = s * .55 * g; p.lx = s * g; p.wide = .5 * g; },
  lookup: (p, a, c) => { p.hp = -.36 * smooth(0, .4, a); p.ly = -.9; p.wide = .3; },
  read: (p, a, c) => { const g = smooth(0, .35, a); hands(p, [-.13, .12 + .17 * g, .3], [.13, .12 + .17 * g, .3]); p.hp = .2 * g; p.ly = .85 * g; p.lx = Math.sin(a * 2.2) * .4; p.both = 1; },
  write: (p, a, c) => { hands(p, [-.13, .2, .28], [.1 + Math.sin(a * 11) * .03, .24 + Math.sin(a * 7) * .015, .3]); p.hp = .25; p.ly = .85; p.lx = Math.sin(a * 2) * .3; },
  phone: (p, a, c) => { hands(p, null, [.33, .1 + .58 * smooth(0, .35, a), .1]); p.hr = -.09; p.talks = 1; p.ear = 1; },
  knock: (p, a, c) => { const s = c.near || 1, k = Math.max(0, Math.sin(a * 11)) * (a % 1.7 < .9 ? 1 : 0), h = [s * (.34 + k * .07), .45, .3]; if (s > 0) hands(p, null, h); else hands(p, h, null); p.hy = s * .5; p.lx = s * .6; p.yaw = s * .5; },
  open: (p, a, c) => { const s = c.near || 1, g = smooth(0, .8, a), h = [s * (.42 - .2 * g), .3, .28 + .1 * g]; if (s > 0) hands(p, null, h); else hands(p, h, null); p.lx = s; p.hy = s * .5; p.wide = .3; },
  give: (p, a, c) => { const g = smooth(0, .4, a); hands(p, null, [.31 - .12 * g + (c.near || 0) * .16 * g, .12 + .2 * g, .08 + .34 * g]); p.lx = (c.near || 0) * .7; },
  show: (p, a, c) => { const g = outBack(a / .35); hands(p, null, [.27, .12 + .36 * g, .28]); p.lx = .3; },
  cry: (p, a, c) => { p.tear = 1; p.shut = .55 + .2 * Math.sin(a * 3); p.brow = 1; p.smile = -1; p.lean = .1 + Math.sin(a * 9) * .015; p.hp = .16; hands(p, [-.13, .53, .29], [.31, .12, .08]); },
  laugh: (p, a, c) => { p.smile = 1; p.mouth = .5 + .25 * Math.abs(Math.sin(a * 11)); p.shut = 1; p.lean = -.09 + .04 * Math.sin(a * 11); hands(p, [-.14, .18, .25], [.14, .22, .25]); p.y = Math.abs(Math.sin(a * 11)) * .012; },
  scared: (p, a, c) => { const q = Math.sin(a * 34) * .006; hands(p, [-.12 + q, .48, .28], [.12 + q, .48, .28]); p.lean = -.09; p.roll = q * 2; p.wide = 1; p.brow = 1; p.smile = -.8; p.mouth = .18; p.lx = (c.near || 0) * .8; },
  hide: (p, a, c) => { const g = smooth(0, .5, a); p.hip = lerp(.44, .2, g); p.lfz = p.rfz = .12 * g; p.skirt = 1 - .4 * g; hands(p, [-.12, .5, .28], [.12, .5, .28]); p.hp = .1; p.wide = 1; p.brow = 1; p.lx = Math.sin(a * 2.4); p.smile = -.6; },
  freeze: (p, a, c) => { p.wide = 1; p.brow = .8; p.smile = -.5; hands(p, [-.33, .17, .12], [.33, .17, .12]); p.lean = -.05; },
  pray: (p, a, c) => { hands(p, [-.04, .36, .28], [.04, .36, .28]); p.shut = 1; p.hp = .14; },
  think: (p, a, c) => { hands(p, [-.05, .2, .26], [.09, .5, .31]); p.hr = .1; p.lx = .7; p.ly = -.6; },
  cheer: (p, a, c) => { const q = Math.abs(Math.sin(a * 7)); hands(p, [-.34, .72, .08], [.34, .72, .08]); p.y = q * .13; p.smile = 1; p.mouth = .45; },
  dance: (p, a, c) => { const q = Math.sin(a * 6); hands(p, [-.36, .45 + q * .25, .12], [.36, .45 - q * .25, .12]); p.roll = q * .12; p.hr = -q * .12; legs(p, a * 6, .08, .12); p.smile = 1; },
  eat: (p, a, c) => { const q = .5 + .5 * Math.sin(a * 4); hands(p, [-.14, .2, .28], [.08, lerp(.24, .54, q), .33]); p.mouth = q > .75 ? .3 : 0; p.ly = .4; },
  dig: (p, a, c) => { const q = Math.sin(a * 5); p.lean = .32 + q * .16; hands(p, [-.05, .2 + q * .12, .36], [.17, .32 + q * .16, .32]); p.hp = -.1; p.ly = .7; },
  push: (p, a, c) => { hands(p, [-.16, .36, .4], [.16, .36, .4]); p.lean = .26; legs(p, a * 5, .16, .05); p.shut = .35; },
  carry: (p, a, c) => { hands(p, [-.17, .2, .3], [.17, .2, .3]); p.lean = -.05; p.both = 1; },
  ride: (p, a, c) => { p.hip = c.seat || .5; p.lfz = p.rfz = .22; p.lfy = p.rfy = Math.max(0, (c.seat || .5) - .34); p.skirt = .6; hands(p, [-.2, .24, .37], [.2, .24, .37]); p.lean = .06; p.y = Math.sin(a * 9) * .008; },
  hug: (p, a, c) => { const s = c.near || 1; hands(p, [s > 0 ? .1 : -.42, .36, .28], [s > 0 ? .42 : -.1, .36, .28]); p.shut = 1; p.smile = .6; p.roll = -s * .1; },
  attack: (p, a, c) => { const k = a % .9, g = k < .3 ? -k / .3 : Math.min(1, (k - .3) / .1), s = c.near || 1; hands(p, null, [.3 - (s < 0 ? .3 * Math.max(0, g) : 0), .62 - .3 * Math.max(0, g), .1 + .32 * Math.max(0, g)]); p.lean = .16 * g; p.angry = 1; p.mouth = .5; },
  float: (p, a, c) => { p.y = .2 + Math.sin(c.t * 1.5 + c.seed) * .06; hands(p, [-.24, .1, .12], [.24, .1, .12]); p.lfz = p.rfz = -.09; p.lfy = p.rfy = .05; p.roll = Math.sin(c.t * .9) * .05; },
  reach: (p, a, c) => { const g = smooth(0, .7, a), q = Math.sin(a * 6) * .02; hands(p, [-.17, .12 + .32 * g + q, .08 + .36 * g], [.17, .12 + .34 * g - q, .08 + .36 * g]); p.lean = .08 * g; p.wide = .6; },
  appear: (p, a, c) => { p.alpha = smooth(0, .9, a); p.y = .16 * (1 - outCubic(a / .9)); },
  vanish: (p, a, c) => { p.alpha = 1 - smooth(0, .8, a); p.y = .2 * smooth(0, .8, a); },
  fly: (p, a, c) => { p.y = .12 + Math.sin(c.t * 2 + c.seed) * .06; p.lean = .5; hands(p, [-.4, .5, .1], [.4, .5, .1]); p.lfz = p.rfz = -.25; },
  jump: (p, a, c) => { const q = Math.abs(Math.sin(a * 5)); p.y = q * .3; hands(p, [-.36, .3 + q * .3, .1], [.36, .3 + q * .3, .1]); },
  rise: (p, a, c) => { p.y = -1.5 * (1 - outCubic(a / 1.8)); hands(p, [-.2, .5, .2], [.2, .5, .2]); },
};
const GOES = { walk: .85, run: 2.4, sneak: .45, crawl: .4, float: .35, fly: 1.2 };

/* put a mixed pose on a person */
function applyPose(P, p, x, z, t) {
  P.root.visible = p.alpha > .02; P.root.position.set(x + p.dx, p.y, z + p.dz); P.root.rotation.y = p.yaw;
  const s = Math.sin(Math.abs(p.tilt)); P.tilt.rotation.z = p.tilt; P.tilt.position.set(Math.sin(p.tilt) * .75, s * .24, 0);
  P.torso.position.y = p.hip; P.torso.rotation.set(p.lean, 0, p.roll); P.head.rotation.set(p.hp, p.hy, p.hr, "YXZ"); if (P.skirt) { P.skirt.position.y = p.hip; P.skirt.scale.y = p.skirt; P.skirt.rotation.x = p.skirt < .9 ? -.5 : 0; }
  P.leg.forEach(l => { const L = l.s < 0, e = ik(l, V3(l.s * .1, p.hip + .03, 0), V3(l.s * .11, .08 + (L ? p.lfy : p.rfy) - Math.min(0, p.y) * .5, L ? p.lfz : p.rfz), .21, V3(0, 0, 1)); l.h.position.set(e.x, e.y - .03, e.z + .045); l.h.rotation.x = 0; });
  P.arm.forEach((l, i) => { l.e = ik(l, V3(l.s * .2, .4, 0), i ? V3(p.rhx, p.rhy, p.rhz) : V3(p.lhx, p.lhy, p.lhz), .225, V3(l.s * .9, -.7, -.25)); P.hold[i].position.copy(l.e); });
  if (P.aura) P.aura.material.opacity = .3 * p.alpha;
  if (p.alpha < .99 || P.faded) { P.faded = p.alpha < .99; P.root.traverse(m => { if (!m.isMesh) return; if (!m.userData.own) { m.userData.own = 1; const was = m.material; m.material = was.clone(); m.material.onBeforeCompile = was.onBeforeCompile; m.material.customProgramCacheKey = was.customProgramCacheKey; m.userData.tr = was.transparent; } m.material.transparent = P.faded || m.userData.tr; m.material.opacity = p.alpha; }); }
  const b = (t + (P.seed % 100) / 23) % 3.1, blink = b < .16 ? Math.sin(b / .16 * PI) : 0, f = { ...p, shut: Math.max(p.shut, p.wide > .6 ? 0 : blink), tearT: t * .8 }, key = ["wide", "brow", "lx", "ly", "mouth", "smile", "shut", "tear", "angry"].map(k => Math.round((f[k] || 0) * 24)).join() + (f.tear > .02 ? t : "");
  if (key !== P.lastFace) { P.lastFace = key; drawFace(P.fc.getContext("2d"), f, P.look); P.ft.needsUpdate = true; }
}

/* ------------------------------------------------ animals */
function makeAnimal(spec) {
  const o = { ...ANIMALS[spec.kind], ...spec }, c = col(o.color), m = toon(c), dark = toon(shade(c, -.35)), light = toon(o.belly || shade(c, .35)), P = { o, root: new T3.Group(), animal: true, size: o.size || 1 }, g = P.tilt = new T3.Group(); P.root.add(g); P.look = { eye: o.eye || "#fbf6ea" };
  const eyes = (h, r, z, q) => { P.eyes = []; for (const s of [-1, 1]) { const w = mesh(ball(r, 14, 10), new T3.MeshBasicMaterial({ color: P.look.eye }), h, r * .16, false); at(w, s * q, r * .5, z); w.scale.z = .55; at(mesh(ball(r * .5, 10, 8), flat(0x0b0a14), w, 0, false), 0, 0, r * .85); P.eyes.push(w); } };
  if (o.snake) { P.snake = mesh(new T3.BufferGeometry(), m, g, 0); P.sink = new T3.Mesh(new T3.BufferGeometry(), ink(.013)); g.add(P.sink); const h = P.head = new T3.Group(); g.add(h); mesh(ball(o.head, 18, 14), m, h, .013).scale.set(.85, .7, 1.25); eyes(h, .03, .07, .055); const tg = P.tongue = mesh(rbox(.012, .006, .12, .003), flat(0xc8322b), h, 0); tg.position.set(0, -.02, .16); P.h = .7; P.w = .9; P.headY = .5; P.root.scale.setScalar(P.size); return P; }
  if (o.bird) {
    const b = mesh(ball(o.r, 20, 16), m, g, .013); b.scale.set(.9, .95, 1.25); b.position.y = o.r + (o.bat ? 0 : .12); P.body = b; if (o.belly) at(mesh(ball(o.r * .8, 16, 12), light, g, 0), 0, o.r + .1, o.r * .42); const h = P.head = new T3.Group(); h.position.set(0, o.r * 2 + (o.bat ? 0 : .12) + o.head * .35, o.r * .75); g.add(h); mesh(ball(o.head, 20, 16), m, h, .013); eyes(h, o.owl ? .06 : .032, o.head * .82, o.owl ? .068 : .05);
    if (o.beak) at(mesh(new T3.ConeGeometry(.032, o.beak, 10), toon(o.owl || o.comb ? "#e2a23a" : "#3a3844"), h, .008), 0, -.015, o.head + o.beak * .35, PI / 2 + .15, 0, 0); if (o.comb) for (let i = 0; i < 3; i++) at(mesh(ball(.03, 10, 8), toon("#c8322b"), h, .007), 0, o.head, -.03 + i * .035); if (o.owl || o.bat) for (const s of [-1, 1]) at(mesh(new T3.ConeGeometry(.04, .1, 8), m, h, .01), s * o.head * .6, o.head * .95, 0, 0, 0, -s * .3);
    P.wings = [-1, 1].map(s => { const w = new T3.Group(), len = o.bat ? .42 : o.r * 2.3; w.position.set(s * o.r * .75, o.r + .16, 0); const f = mesh(rbox(len, .025, o.r * 1.5, .012), dark, w, .01); f.position.x = s * len / 2; g.add(w); return { s, w }; }); at(mesh(rbox(o.r * .8, .02, o.r * 1.3, .01), dark, g, .009), 0, o.r + .1, -o.r * 1.5, .25, 0, 0);
    if (!o.bat) for (const s of [-1, 1]) rod(V3(s * .05, .14, 0), V3(s * .055, 0, .02), .011, toon("#d99a3a"), g, .005); P.h = o.r * 2 + .3 + o.head; P.w = o.r * 2.2; P.headY = P.h - o.head; P.root.scale.setScalar(P.size); return P;
  }
  /* four legs, looking along +z; bodies are turned by the pose */
  const y = o.leg + o.r * .8, b = mesh(caps(o.r, o.l * .7, 10, 22), m, g, .016); at(b, 0, y, 0, PI / 2, 0, 0); P.body = b;
  if (o.spots) for (let i = 0; i < 6; i++) { const a = i * 2.2, q = mesh(ball(o.r * .42, 14, 10), toon(o.spots), g, 0); at(q, Math.cos(a) * o.r * .72, y + Math.sin(a) * o.r * .55, -o.l * .4 + i * o.l * .16); }
  if (o.stripes) for (let i = 0; i < 6; i++) at(mesh(donut(o.r * 1.0, .022, 6, 26, PI * 1.25), toon("#201a1a"), g, 0), 0, y, -o.l * .42 + i * o.l * .17, 0, 0, -.4);
  const h = P.head = new T3.Group(); h.position.set(0, y + o.r * .75 + o.head * .5, o.l * .5 + o.r * .45); g.add(h); mesh(ball(o.head, 26, 20), m, h, .017).scale.set(1, .95, .92); rod(V3(0, y + o.r * .2, o.l * .35), h.position.clone().add(V3(0, -o.head * .3, -.02)), o.r * .55, m, g, .014, 14); eyes(h, o.head * .24, o.head * .8, o.head * .4);
  if (o.snout) { at(mesh(ball(o.head * .52, 18, 14), light, h, .012), 0, -o.head * .34, o.head * .72 + o.snout * .3).scale.set(1, .72, .7 + o.snout * 3); at(mesh(ball(o.head * .15, 12, 9), toon("#1c161c"), h, .006), 0, -o.head * .16, o.head * 1.05 + o.snout * 1.15); P.jaw = at(mesh(ball(o.head * .3, 14, 10), toon("#6b1f28"), h, .01), 0, -o.head * .62, o.head * .66 + o.snout * .3); P.jaw.scale.set(1, .3, 1); }
  for (const s of [-1, 1]) {
    if (o.ear === "point") at(mesh(new T3.ConeGeometry(o.head * .32, o.head * .72, 4), m, h, .013), s * o.head * .6, o.head * .95, -.02, 0, 0, -s * .28); if (o.ear === "round") at(mesh(ball(o.head * .33, 14, 10), m, h, .013), s * o.head * .75, o.head * .72, -.03).scale.z = .5; if (o.ear === "flop") at(mesh(ball(o.head * .36, 14, 10), dark, h, .013), s * o.head * .95, o.head * .2, 0, 0, 0, s * .2).scale.set(.45, 1.25, .8);
    if (o.ear === "side") at(mesh(ball(o.head * .34, 14, 10), dark, h, .012), s * o.head * 1.2, o.head * .3, 0, 0, 0, s * .25).scale.set(1.2, .5, .5); if (o.ear === "fan") at(mesh(ball(o.head * .85, 20, 14), m, h, .016), s * o.head * 1.35, .05, -.12, 0, s * -.35, 0).scale.set(.85, 1.1, .16);
    if (o.horn) at(mesh(new T3.ConeGeometry(o.horn * .24, o.horn, 10), toon("#d8ccb0"), h, .01), s * o.head * .55, o.head * 1.05, 0, -.15, 0, -s * .45); if (o.tusk) at(mesh(new T3.ConeGeometry(.045, .5, 10), toon("#f1ead6"), h, .011), s * .2, -.38, .5, 1.9, 0, 0);
  }
  if (o.beard) at(mesh(new T3.ConeGeometry(.04, .16, 8), light, h, .009), 0, -o.head * 1.05, o.head * .75, PI, 0, 0); if (o.trunk) P.trunk = [0, 1, 2, 3, 4, 5].map(i => mesh(ball(.17 - i * .017, 16, 12), m, h, .014));
  P.legs = [[-1, 1], [1, 1], [-1, -1], [1, -1]].map(([s, f]) => { const q = new T3.Group(); q.position.set(s * o.r * .58, y - o.r * .35, f * o.l * .36); const l = mesh(caps(o.r * .3, Math.max(.02, o.leg + o.r * .1), 6, 14), m, q, .013); l.position.y = -(o.leg + o.r * .45) / 2 + .03; g.add(q); return q; });
  const tl = P.tail = new T3.Group(); tl.position.set(0, y + o.r * .5, -o.l * .5 - o.r * .5); g.add(tl); const L = { up: .28, long: o.l * .8, cow: o.l * .55, stub: .08, bush: .4 }[o.tail] || .2; mesh(tube([V3(0, 0, 0), V3(0, o.tail === "cow" ? -.1 : .06, -L * .4), V3(0, o.tail === "cow" ? -L : L * .7, -L * .55)], o.tail === "bush" ? .07 : o.r * .13, 10), m, tl, .011); if (o.tail === "cow") at(mesh(ball(.05, 10, 8), dark, tl, .01), 0, -L, -L * .55);
  P.h = h.position.y + o.head * 1.25; P.w = Math.max(.6, o.l + o.r + o.head * 1.2); P.headY = h.position.y; P.root.scale.setScalar(P.size); return P;
}
function poseAnimal(P, act, a, c, x, z, p) {
  const o = P.o, t = c.t, go = GOES[act] || act === "chase", w = a * (act === "run" ? 14 : 8), sleep = act === "sleep" || act === "fall", sit = act === "sit", loud = act === "shout" || act === "attack" || act === "talk";
  P.root.visible = p.alpha > .02; P.root.position.set(x + p.dx, Math.max(-1.5, p.y), z + p.dz); P.root.rotation.y = p.yaw; P.tilt.rotation.set(0, 0, act === "fall" ? (PI / 2) * clamp(a / .4) : 0); P.tilt.position.y = act === "fall" ? .1 * clamp(a / .4) : 0;
  P.head.rotation.set((loud ? -.2 : 0) + (sleep ? .35 : 0) + (act === "eat" ? .5 + .15 * Math.sin(a * 8) : 0) + (act === "lookup" ? -.5 : 0), (act === "look" ? Math.sin(a * 1.6) * .7 : 0) - p.yaw * .55, Math.sin(t * 1.3 + c.seed) * .05); const b = (t + (P.seed % 100) / 19) % 3.6; P.eyes.forEach(e => e.scale.y = sleep ? .08 : b < .15 ? 1 - .9 * Math.sin(b / .15 * PI) : p.wide > .5 ? 1.25 : 1);
  if (o.snake) { const up = act === "attack" || act === "stand" || act === "look" || act === "rise" ? 1 : .3, pts = []; for (let i = 0; i <= 14; i++) { const u = i / 14; pts.push(V3(Math.sin(u * 9 + t * (go ? 7 : 1.4)) * .15 * (1 - u * .5), .07 + up * .45 * smooth(.62, 1, u), -.9 + u * 1.1 + (act === "attack" ? .25 * Math.max(0, Math.sin(a * 6)) * u : 0))); } const g = tube(pts, o.r, 40, 10); P.snake.geometry.dispose(); P.snake.geometry = g; P.sink.geometry = g; P.head.position.copy(pts[14]).add(V3(0, .02, .05)); P.tongue.visible = Math.sin(t * 9) > .2; return; }
  if (o.bird) { const fly = o.bat || act === "fly" || act === "float" || act === "run"; P.wings.forEach(({ s, w: q }) => { q.rotation.z = fly ? s * Math.sin(t * (o.bat ? 20 : 13) + c.seed) * .75 : -s * 1.35; }); P.root.position.y += fly ? 1.35 + Math.sin(t * 2 + c.seed) * .1 : act === "walk" ? Math.abs(Math.sin(w)) * .05 : 0; if (loud) P.head.position.z = o.r * .75 + .04 * Math.abs(Math.sin(a * 8)); return; }
  P.legs.forEach((l, i) => { const k = [0, PI, PI, 0][i]; l.rotation.x = go ? Math.sin(w + k) * (act === "run" ? .8 : .45) : sleep ? (i < 2 ? -1.4 : 1.4) : sit && i > 1 ? -1.2 : 0; }); if (go) P.root.position.y += Math.abs(Math.sin(w)) * (act === "run" ? .09 : .02); if (act === "jump") P.root.position.y += Math.abs(Math.sin(a * 5)) * .4;
  if (sit) { P.tilt.rotation.x = -.35; P.tilt.position.y = -.08; } if (act === "sleep") P.tilt.position.y = -o.leg * .8; P.tail.rotation.set(0, Math.sin(t * (o.tail === "up" ? 9 : 2) + c.seed) * .45, 0); if (P.jaw) P.jaw.scale.y = loud ? .3 + .9 * Math.abs(Math.sin(a * 9)) : .3;
  if (P.trunk) P.trunk.forEach((q, i) => { const k = i / 5, up = loud ? 1 : 0; q.position.set(Math.sin(t * 1.3 + i * .4) * .05 * i, -.12 - k * lerp(.85, -.25, up), .45 + Math.sin(k * 2.4) * lerp(.18, .6, up)); });
}
