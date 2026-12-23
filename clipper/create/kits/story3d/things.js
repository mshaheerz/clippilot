/* 3D Story kit: objects. Three sources, one look: THINGS below (made for this kit), the ~120 solid lists of the
   Low-Poly kit (../lowpoly/models.js: SOLIDS) and the things the AI builds from solids for one video (spec.models).
   story3d.py reads the names in THINGS from this file (one "  name: " per line).
   A thing stands on y 0, looks to +z and is about [height] units high; a person is 1.85. */
"use strict";
const _spin = (n, f) => Array.from({ length: n }, (_, i) => f(i / n * 6.283, i)).flat();
const _roof = (y, r, h, a, b, n = 40) => { const g = new THREE.CylinderGeometry(Math.max(.03, r * .25), r, h, n, 3), p = g.attributes.position; for (let i = 0; i < p.count; i++) { const q = Math.atan2(p.getZ(i), p.getX(i)), k = 1 + .035 * Math.sin(q * 23 + y * 9) + .02 * Math.sin(q * 41); p.setX(i, p.getX(i) * k); p.setZ(i, p.getZ(i) * k); } g.computeVertexNormals(); return part(g, a, mat4(0, y, 0), b); };
const bx = (w, h, d, x, y, z, a, b, r) => part(softBox(w, h, d), a, mat4(x, y, z, 1, 1, 1, ...(r || [0, 0, 0])), b || a);
const cy = (r1, r2, h, x, y, z, a, b, r) => part(new THREE.CylinderGeometry(r2, r1, h, 22), a, mat4(x, y, z, 1, 1, 1, ...(r || [0, 0, 0])), b || a);
const bl = (r, x, y, z, a, b, sx = 1, sy = 1, sz = 1) => part(new THREE.SphereGeometry(r, 22, 16), a, mat4(x, y, z, sx, sy, sz), b || a);
const cn = (r, h, x, y, z, a, b, r2, n = 22) => part(new THREE.ConeGeometry(r, h, n), a, mat4(x, y, z, 1, 1, 1, ...(r2 || [0, 0, 0])), b || a);
const tr = (R, r, x, y, z, a, rot) => part(new THREE.TorusGeometry(R, r, 10, 32), a, mat4(x, y, z, 1, 1, 1, ...(rot || [0, 0, 0])));
const GLOW = {};  /* name -> [geometry, colour, strength] list: the parts that give light */
/* name: [height, () => geometry] */
const THINGS = {
  /* nature */
  tree: [4.2, () => merge([part(pole([0, 0, 0], [.1, 2.4, 0], .22, .13), "#5e3f28", null, "#7a5638"), part(pole([.06, 1.5, 0], [.8, 2.5, .2], .09, .05), "#6b4a30"), ico(1, 1.15, "#2f6a2c", "#74b544", mat4(0, 3.2, 0)), ico(2, .85, "#2f6a2c", "#7dbf4a", mat4(.95, 2.75, .25)), ico(3, .8, "#2a6129", "#6cab40", mat4(-.85, 2.7, -.1)), ico(4, .75, "#35722f", "#8acb52", mat4(.1, 4.05, .1))])],
  jungletree: [6.6, () => merge([part(pole([0, 0, 0], [.25, 5.4, 0], .34, .17), "#4f3825", null, "#7d5c3e"), ico(5, 1.6, "#1f5526", "#4f9438", mat4(.25, 5.9, 0, 1.25, .8, 1.2)), ico(6, 1.1, "#235c29", "#5ba23e", mat4(1.4, 5.1, .4, 1.2, .75, 1.1)), ico(7, 1.05, "#1f5526", "#569c3b", mat4(-1.15, 5.0, .2, 1.2, .75, 1.1))])],
  acacia: [3.4, () => merge([part(pole([0, 0, 0], [.15, 1.6, 0], .16, .11), "#6b4a30"), part(pole([.15, 1.55, 0], [1, 2.7, .1], .1, .05), "#6b4a30"), part(pole([.15, 1.55, 0], [-.75, 2.7, -.1], .1, .05), "#6b4a30"), ico(8, 1, "#5a7a30", "#a3b84c", mat4(.1, 3, 0, 2.0, .34, 1.7)), ico(9, .8, "#557430", "#97ae48", mat4(1.3, 2.75, .3, 1.4, .3, 1.2))])],
  palm: [4, () => merge([...[0, 1, 2, 3].map(i => part(pole([i * i * .05, i * .8, 0], [(i + 1) ** 2 * .05, (i + 1) * .8 + .03, 0], .15 - i * .015, .125 - i * .015), i % 2 ? "#8a6844" : "#967350")), ..._spin(11, a => part(leaf(1.9, .2, u => .55 * u - 1.35 * u * u), "#2f7a38", mat4(.8, 3.2, 0, 1, 1, 1, 0, a, 0), "#79bd4c")), bl(.11, .9, 3.08, .1, "#6a4526"), bl(.11, .72, 3.08, -.1, "#6a4526")])],
  pine: [4.2, () => merge([part(pole([0, 0, 0], [0, 1.1, 0], .17, .13), "#5e3f28"), ...[0, 1, 2, 3].map(i => part(new THREE.ConeGeometry(1.25 - i * .27, 1.35, 18, 1), i % 2 ? "#1f5a38" : "#23633c", mat4(0, 1.3 + i * .72, 0), "#4c9a58"))])],
  deadtree: [3.2, () => merge([part(pole([0, 0, 0], [.1, 1.9, 0], .2, .12), "#5a4a40", null, "#7a685a"), part(pole([.1, 1.8, 0], [.8, 2.9, .1], .09, .03), "#6a584a"), part(pole([.1, 1.7, 0], [-.7, 2.6, 0], .08, .03), "#6a584a"), part(pole([.05, 1.2, 0], [-.6, 1.6, .2], .06, .02), "#6a584a"), part(pole([.1, 1.9, 0], [.1, 3.2, -.1], .07, .02), "#6a584a")])],
  bush: [1, () => merge([ico(11, .5, "#2f6a2c", "#7dbf4a", mat4(0, .4, 0)), ico(12, .4, "#2f6a2c", "#74b544", mat4(.45, .3, .1)), ico(13, .38, "#2a6129", "#6cab40", mat4(-.42, .3, .05))])],
  flower: [1.1, () => merge([part(pole([0, 0, 0], [0, .9, 0], .03, .025), "#4d8a34"), ..._spin(7, a => bl(.13, Math.cos(a) * .19, .95, Math.sin(a) * .19, "#ff7fa8", "#ffb0c8", 1, .45, 1)), bl(.12, 0, .98, 0, "#ffd23e"), part(leaf(.5, .09, u => .5 * u - .4 * u * u), "#3f8a34", mat4(0, .3, 0)), part(leaf(.45, .09, u => .5 * u - .4 * u * u), "#3f8a34", mat4(0, .4, 0, 1, 1, 1, 0, 2.8))])],
  sprout: [.6, () => merge([ico(3, .3, "#6a4a30", "#7a5636", mat4(0, 0, 0, 1.2, .4, 1.2)), part(pole([0, 0, 0], [0, .4, 0], .025, .02), "#5aa03c"), part(leaf(.34, .1, u => .5 * u - .3 * u * u), "#5ab03c", mat4(0, .38, 0)), part(leaf(.34, .1, u => .5 * u - .3 * u * u), "#6ac04a", mat4(0, .38, 0, 1, 1, 1, 0, 3.1))])],
  rock: [.9, () => ico(12, .6, "#6d6a66", "#a9a49a", mat4(0, .3, 0, 1.2, .8, 1), .3)],
  boulder: [1, () => ico(31, .55, "#77716a", "#b5ada0", mat4(0, .42, 0, 1.05, 1, 1), .16)],
  mountain: [9, () => merge([ico(41, 4.5, "#5d6470", "#8d95a0", mat4(0, 0, 0, 1.1, 1.7, 1), .3), ico(41, 4.52, "#eef4fa", "#ffffff", mat4(0, 4.4, 0, .5, .74, .46), .3)])],
  cloud: [1.6, () => merge([0, 1, 2, 3, 4].map(i => ico(20 + i, .6, "#d0dbe8", "#ffffff", mat4(i * .66 - 1.3, .8 + Math.sin(i * 2) * .15, Math.cos(i * 3) * .3, 1 + .5 * Math.sin(i * .8 + .4)), .12)))],
  crystal: [1.8, () => merge([[0, 0, 0, 1.7, 0], [.4, 0, .1, 1.1, -.35], [-.4, 0, 0, 1.2, .3], [.1, 0, .4, .8, .1], [-.2, 0, -.35, .9, .2]].map(([x, y, z, h, r]) => part(new THREE.CylinderGeometry(.0, .2, h, 6), "#4a8ae8", mat4(x, h / 2, z, 1, 1, 1, r * .5, 0, r), "#b8f0ff")))],
  meteor: [1.4, () => ico(51, .7, "#4a4038", "#8a7464", mat4(0, .7, 0), .35)],
  bone: [.5, () => merge([cy(.07, .07, .9, 0, .15, 0, "#efe8d6", null, [0, 0, 1.57]), ...[-.45, .45].flatMap(x => [bl(.12, x, .22, .06, "#f6f0e2"), bl(.12, x, .1, -.06, "#f6f0e2")])])],
  skull: [1, () => merge([bl(.42, 0, .58, 0, "#e8e0cc", "#fbf6ea", 1, .95, 1.1), bx(.42, .26, .36, 0, .2, .16, "#e8e0cc"), bl(.12, -.17, .55, .36, "#2a2420"), bl(.12, .17, .55, .36, "#2a2420"), cn(.06, .12, 0, .4, .45, "#2a2420")])],
  egg: [1, () => bl(.42, 0, .52, 0, "#e8dcc0", "#fffaf0", 1, 1.25, 1)],
  nest: [.6, () => merge([tr(.5, .16, 0, .16, 0, "#8a6238", [1.57, 0, 0]), tr(.46, .12, 0, .3, 0, "#a87a48", [1.57, 0, 0]), bl(.17, .14, .34, .05, "#f4ecd8", null, 1, 1.25, 1), bl(.17, -.14, .34, .1, "#e4f0f4", null, 1, 1.25, 1), bl(.17, 0, .34, -.16, "#f4ecd8", null, 1, 1.25, 1)])],
  /* homes and buildings */
  hut: [2.6, () => merge([..._spin(10, (a, i) => i === 2 ? [part(pole([Math.cos(a) * 1.05, 0, Math.sin(a) * 1.05], [Math.cos(a) * 1.05, 1.15, Math.sin(a) * 1.05], .05, .045), "#7a5230")] : [part(pole([Math.cos(a) * 1.05, 0, Math.sin(a) * 1.05], [Math.cos(a) * 1.05, 1.15, Math.sin(a) * 1.05], .05, .045), "#7a5230"), ...[0, 1, 2, 3].map(k => { const b = a + .6283; return part(pole([Math.cos(a) * 1.05, .14 + k * .28, Math.sin(a) * 1.05], [Math.cos(b) * 1.05, .14 + k * .28, Math.sin(b) * 1.05], .125, .125), k % 2 ? "#c79a62" : "#b98a54"); })]), ...[0, 1, 2, 3, 4].map(k => _roof(1.3 + k * .27, 1.5 - k * .29, .42, "#a87a34", "#e6c06a"))])],
  house: [3.4, () => merge([bx(2.6, 1.7, 2.1, 0, .85, 0, "#e8d8b8", "#f6ead0"), part(new THREE.ConeGeometry(2.1, 1.4, 4).rotateY(Math.PI / 4), "#9c4030", mat4(0, 2.4, 0, 1.05, 1, .9), "#d0644a"), bx(.55, 1.05, .1, -.5, .53, 1.06, "#6a4228"), bx(.6, .55, .1, .6, 1.0, 1.06, "#8fd0f5"), bx(.7, .08, .16, .6, .68, 1.08, "#ffffff"), bx(.3, .9, .3, .8, 2.7, -.3, "#8a5a48")])],
  tharavad: [3.2, () => merge([bx(4.2, .25, 2.4, 0, .12, 0, "#8a7a6a"), bx(3.6, 1.3, 1.7, 0, .9, -.15, "#f2e8d0", "#fffaf0"), ...[-1.8, -.9, 0, .9, 1.8].map(x => cy(.07, .06, 1.3, x, .9, 1.0, "#6a3f24")), part(new THREE.ConeGeometry(2.5, 1.2, 4).rotateY(Math.PI / 4), "#8a3a26", mat4(0, 2.12, 0, 1.45, 1, .85), "#c4603c"), part(new THREE.ConeGeometry(1.1, .8, 4).rotateY(Math.PI / 4), "#8a3a26", mat4(0, 2.75, 0, 1.4, 1, .8), "#d0704a"), bx(.6, 1.0, .1, 0, .75, .72, "#5a3420"), bx(.45, .45, .1, -1, .95, .72, "#5a3420"), bx(.45, .45, .1, 1, .95, .72, "#5a3420")])],
  tower: [9, () => merge([bx(2.2, 8.4, 2.2, 0, 4.2, 0, "#8fa6bd", "#c4d6e8"), ...[0, 1, 2, 3, 4, 5, 6, 7, 8, 9].flatMap(j => [-.7, -.23, .23, .7].flatMap(x => [bx(.3, .45, .06, x, .8 + j * .78, 1.1, (j * 7 + x * 10 | 0) % 3 ? "#ffe2a0" : "#4a6078"), bx(.06, .45, .3, 1.1, .8 + j * .78, x, (j * 5 + x * 10 | 0) % 3 ? "#4a6078" : "#ffe2a0")])), cy(.05, .02, 1.2, 0, 9, 0, "#889")])],
  oldtemple: [4, () => merge([bx(5, .3, 3.2, 0, .15, 0, "#cfc4ac"), bx(4.6, .3, 2.8, 0, .45, 0, "#ddd2ba"), ...[-1.9, -1.14, -.38, .38, 1.14, 1.9].flatMap(x => [1.1, -1.1].map(z => cy(.19, .16, 2, x, 1.6, z, "#e4dac4", "#f6efde"))), bx(4.6, .35, 2.8, 0, 2.75, 0, "#d8ccb2"), part(SOLID_PRISM(), "#d0c4aa", mat4(0, 3.4, 0, 4.7, .95, 2.9), "#f0e8d4")])],
  monument: [5, () => merge([bx(1.6, .5, 1.6, 0, .25, 0, "#b8a888"), part(new THREE.CylinderGeometry(.32, .55, 3.6, 4).rotateY(Math.PI / 4), "#c4b28c", mat4(0, 2.3, 0), "#e8dab4"), part(new THREE.ConeGeometry(.33, .5, 4).rotateY(Math.PI / 4), "#f0c040", mat4(0, 4.35, 0))])],
  statue: [3, () => merge([bx(1.3, .7, 1.3, 0, .35, 0, "#8a8a86"), cy(.34, .2, 1.1, 0, 1.25, 0, "#b4b4ae"), bl(.32, 0, 1.75, 0, "#b4b4ae", null, 1.1, .8, .8), bl(.2, 0, 2.2, 0, "#c0c0ba"), part(pole([.28, 1.85, 0], [.6, 2.6, .1], .08, .07), "#b4b4ae"), part(pole([-.28, 1.85, 0], [-.45, 1.25, .15], .08, .07), "#b4b4ae")])],
  gate: [4, () => merge([-1.4, 1.4].flatMap(x => [bx(.7, 3.2, .8, x, 1.6, 0, "#a89a80", "#cfc2a6"), part(new THREE.ConeGeometry(.6, .7, 4).rotateY(Math.PI / 4), "#8a4030", mat4(x, 3.55, 0), "#c0604a")]).concat([bx(3.6, .5, .7, 0, 2.95, 0, "#b4a688")]))],
  wall: [1.8, () => merge([bx(4, 1.4, .6, 0, .7, 0, "#9a8f7c", "#bfb39a"), ...[-1.6, -.8, 0, .8, 1.6].map(x => bx(.45, .4, .6, x, 1.6, 0, "#b4a890"))])],
  well: [2, () => merge([cy(.75, .75, .7, 0, .35, 0, "#8a8680", "#a8a298"), cy(.6, .6, .04, 0, .7, 0, "#2c4a6a"), part(pole([-.65, .6, 0], [-.65, 1.8, 0], .06, .06), "#7a5230"), part(pole([.65, .6, 0], [.65, 1.8, 0], .06, .06), "#7a5230"), part(new THREE.ConeGeometry(1.05, .6, 4).rotateY(Math.PI / 4), "#9c4030", mat4(0, 2.0, 0), "#d0644a")])],
  grave: [1.2, () => merge([bx(.8, 1.0, .22, 0, .5, 0, "#7a7e84", "#a4a8ae"), cy(.4, .4, .22, 0, 1.0, 0, "#a4a8ae", null, [1.57, 0, 0]), ico(3, .5, "#5a4632", "#6a5238", mat4(0, 0, .5, 1.1, .35, 1.2))])],
  throne: [2.6, () => merge([bx(1.3, .3, 1.2, 0, .15, 0, "#8a1f2e"), bx(1.1, .35, .9, 0, .6, 0, "#c89a2c"), bx(1.0, .16, .85, 0, .84, .03, "#a82a3a"), bx(1.1, 1.7, .2, 0, 1.6, -.42, "#d8a834", "#f4cc58"), bx(.8, 1.2, .1, 0, 1.55, -.3, "#a82a3a"), bx(.16, .4, .85, -.52, 1.05, 0, "#d8a834"), bx(.16, .4, .85, .52, 1.05, 0, "#d8a834"), bl(.13, -.45, 2.55, -.42, "#ffd860"), bl(.13, .45, 2.55, -.42, "#ffd860"), bl(.17, 0, 2.6, -.42, "#e0384a")])],
  stage: [.5, () => merge([cy(1.9, 1.8, .3, 0, .15, 0, "#8a5a34", "#b07a48"), tr(1.82, .06, 0, .3, 0, "#f0c040", [1.57, 0, 0])])],
  /* fire, light, sky */
  campfire: [1.2, () => merge([..._spin(5, a => part(pole([Math.cos(a) * .4, .04, Math.sin(a) * .4], [0, .26, 0], .055, .045), "#5a3a22")), ..._spin(9, (a, i) => ico(i, .11, "#6a665e", "#9a958a", mat4(Math.cos(a) * .52, .05, Math.sin(a) * .52)))])],
  torch: [1.1, () => merge([part(pole([0, 0, 0], [0, .75, 0], .04, .055), "#7a5230"), cy(.08, .09, .16, 0, .78, 0, "#3a2a20")])],
  sun: [3, () => bl(1.3, 0, 1.5, 0, "#ffb52a", "#ffe27a")],
  moon: [2.4, () => ico(61, 1.2, "#c4c4c0", "#f0eee4", mat4(0, 1.2, 0), .05)],
  star: [1.4, () => merge(_spin(5, a => part(pole([0, .7, 0], [Math.sin(a) * .65, .7 + Math.cos(a) * .65, 0], .24, .01, 4), "#ffc42e", null, "#ffe88a")))],
  portal: [3, () => merge([tr(1.2, .16, 0, 1.4, 0, "#7a5ae8"), tr(1.0, .06, 0, 1.4, 0.02, "#c8b4ff")])],
  bulb: [1.6, () => merge([bl(.5, 0, 1.05, 0, "#ffe28a", "#fff6cc"), cy(.22, .26, .22, 0, .5, 0, "#c0c6cc"), cy(.2, .2, .16, 0, .34, 0, "#8a9098")])],
  bomb: [1.2, () => merge([bl(.5, 0, .5, 0, "#22252c", "#4a505c"), cy(.13, .13, .16, 0, 1.0, 0, "#5a606c"), part(pole([0, 1.05, 0], [.2, 1.3, 0], .025, .02), "#c8a878")])],
  /* tools, weapons, small things */
  stoneaxe: [1, () => merge([part(pole([0, 0, 0], [0, .85, 0], .035, .04), "#8a5a32"), part(lump(.17, 9, .25, 2), "#4c5058", mat4(.08, .74, 0, 1.15, .85, .45), "#9aa2ac"), tr(.05, .018, 0, .7, 0, "#e0c088", [1.57, 0, 0]), tr(.05, .018, 0, .78, 0, "#e0c088", [1.57, 0, 0])])],
  spear: [2.2, () => merge([part(pole([0, 0, 0], [0, 1.9, 0], .028, .024), "#8a5a32"), cn(.08, .34, 0, 2.05, 0, "#8a929c", "#d8e0e8", null, 6)])],
  sword: [1.3, () => merge([bx(.11, 1.0, .035, 0, .75, 0, "#b8c2ce", "#f0f4f8"), bx(.36, .07, .09, 0, .25, 0, "#d8a834"), cy(.035, .035, .24, 0, .12, 0, "#6a3a24"), bl(.05, 0, 0, 0, "#d8a834")])],
  shield: [1.1, () => merge([cy(.55, .55, .08, 0, .55, 0, "#a8323a", "#d0504a", [1.57, 0, 0]), tr(.54, .05, 0, .55, 0, "#c8ccd4"), bl(.13, 0, .55, .06, "#e0b040", null, 1, 1, .6)])],
  hammer: [1, () => merge([part(pole([0, 0, 0], [0, .8, 0], .035, .04), "#a8743f"), bx(.42, .2, .2, 0, .85, 0, "#6a727e", "#9aa4b0")])],
  shovel: [1.4, () => merge([part(pole([0, .3, 0], [0, 1.3, 0], .03, .03), "#a8743f"), bx(.28, .38, .04, 0, .18, 0, "#7a828e", "#a8b2be"), bx(.2, .05, .05, 0, 1.32, 0, "#a8743f")])],
  scroll: [1, () => merge([bx(.7, .8, .03, 0, .5, 0, "#ecdcb0", "#f8eccc"), cy(.06, .06, .84, 0, .92, 0, "#c8a468", null, [0, 0, 1.57]), cy(.06, .06, .84, 0, .08, 0, "#c8a468", null, [0, 0, 1.57]), ...[.3, .42, .54, .66].map(y => bx(.48, .025, .035, 0, y, .003, "#8a6a40"))])],
  book: [.5, () => merge([bx(.8, .1, .6, 0, .05, 0, "#a83238"), bx(.74, .12, .56, .02, .14, 0, "#f6f0e0"), bx(.8, .06, .6, 0, .23, 0, "#c04048")])],
  letter: [.7, () => merge([bx(.9, .6, .03, 0, .3, 0, "#f4ecd8", "#fffaf0"), bl(.08, 0, .32, .03, "#c8323a", null, 1, 1, .4)])],
  map: [1, () => merge([bx(1.2, .8, .03, 0, .5, 0, "#e4cc94", "#f0dcac"), part(pole([-.4, .3, .03], [-.05, .6, .03], .015, .015), "#c8323a"), part(pole([-.05, .6, .03], [.35, .45, .03], .015, .015), "#c8323a"), bl(.05, .38, .45, .03, "#c8323a")])],
  key: [1, () => merge([tr(.2, .06, 0, .78, 0, "#e0a82c"), bx(.08, .6, .06, 0, .32, 0, "#e0a82c"), bx(.22, .07, .06, .1, .08, 0, "#e0a82c"), bx(.16, .07, .06, .08, .22, 0, "#e0a82c")])],
  coin: [1, () => merge([cy(.45, .45, .1, 0, .5, 0, "#e8a82a", "#ffd45a", [1.57, 0, 0]), cy(.3, .3, .13, 0, .5, 0, "#ffd45a", null, [1.57, 0, 0])])],
  goldpile: [.9, () => merge([ico(5, .7, "#c88a1c", "#ffd45a", mat4(0, .1, 0, 1.2, .8, 1), .15), ..._spin(12, (a, i) => cy(.13, .13, .04, Math.cos(a) * (.5 + (i % 3) * .14), .22 + (i % 4) * .1, Math.sin(a) * (.5 + (i % 3) * .14), "#ffd45a", null, [.4 * (i % 3), 0, .5 * (i % 2)]))])],
  wheel: [1.3, () => merge([tr(.55, .08, 0, .62, 0, "#8a5a32"), cy(.12, .12, .2, 0, .62, 0, "#6a4224", null, [1.57, 0, 0]), ..._spin(8, a => part(pole([0, .62, 0], [Math.cos(a) * .52, .62 + Math.sin(a) * .52, 0], .035, .035), "#a8743f"))])],
  cart: [1.6, () => merge([bx(2.0, .5, 1.0, 0, .85, 0, "#a8743f", "#c08c54"), ...[-.62, .62].flatMap(z => [tr(.48, .07, -.1, .5, z, "#6a4224"), ..._spin(6, a => part(pole([-.1, .5, z], [-.1 + Math.cos(a) * .45, .5 + Math.sin(a) * .45, z], .03, .03), "#8a5a32"))]), part(pole([1, .8, .35], [2.0, .65, .3], .04, .035), "#8a5a32"), part(pole([1, .8, -.35], [2.0, .65, -.3], .04, .035), "#8a5a32")])],
  basket: [.8, () => merge([cy(.36, .46, .5, 0, .25, 0, "#b88a4c", "#d8ac6c"), tr(.46, .045, 0, .5, 0, "#a87a40", [1.57, 0, 0]), ..._spin(6, (a, i) => bl(.14, Math.cos(a) * .22, .55, Math.sin(a) * .22, ["#d8383a", "#f0a02c", "#7ab03c"][i % 3])), bl(.15, 0, .62, 0, "#f0c040")])],
  pot: [1, () => merge([bl(.45, 0, .45, 0, "#9c5230", "#c87848", 1, .95, 1), cy(.24, .3, .16, 0, .9, 0, "#b4663c"), tr(.28, .05, 0, .98, 0, "#c87848", [1.57, 0, 0])])],
  bread: [.5, () => merge([bl(.4, 0, .2, 0, "#b87434", "#e0a45c", 1.3, .6, .8), ...[-.2, 0, .2].map(x => bx(.05, .05, .4, x, .42, 0, "#f0cc90", null, [0, .4, 0]))])],
  boat: [2.6, () => merge([part(HULL(), "#7a4a28", null, "#b07a48"), part(pole([0, .3, 0], [0, 2.5, 0], .05, .04), "#6a4224"), part(SAIL(), "#f4ecd8", mat4(.06, .7, 0), "#ffffff")])],
  snakeboat: [2, () => merge([part(HULL(4.5, .42), "#3a2418", null, "#6a4428"), part(pole([-3.9, .5, 0], [-5.2, 1.9, 0], .16, .06), "#4a2e1c", null, "#d8a834"), ...Array.from({ length: 9 }, (_, i) => part(pole([-2.8 + i * .7, .5, .35], [-3.0 + i * .7, .05, 1.0], .025, .03), "#c89a5c"))])],
  rocket: [4, () => merge([cy(.5, .52, 2.2, 0, 1.7, 0, "#e4e8ee", "#ffffff"), cn(.52, 1.0, 0, 3.3, 0, "#d03a34", "#f06a54"), ..._spin(3, a => bx(.5, .9, .08, Math.cos(a) * .62, .8, Math.sin(a) * .62, "#d03a34", null, [0, -a, 0])), bl(.2, 0, 2.2, .44, "#5ab4e8", null, 1, 1, .4), cy(.36, .26, .4, 0, .45, 0, "#5a626e")])],
  satellite: [1.8, () => merge([bx(.6, .8, .6, 0, .9, 0, "#d8b04a", "#f0d070"), bx(1.3, .5, .05, -1.05, .9, 0, "#2a4a8a", "#4a78c8"), bx(1.3, .5, .05, 1.05, .9, 0, "#2a4a8a", "#4a78c8"), part(new THREE.SphereGeometry(.4, 20, 10, 0, 6.29, 0, 1.2), "#e4e8ee", mat4(0, 1.6, 0, 1, 1, 1, Math.PI, 0, 0))])],
  cannon: [1.3, () => merge([part(pole([-.6, .6, 0], [1.0, 1.0, 0], .24, .17, 20), "#33363e", null, "#5a606c"), bl(.25, -.62, .6, 0, "#33363e"), ...[-.36, .36].map(z => tr(.38, .07, -.1, .42, z, "#7a4a28")), bx(1.2, .16, .4, -.4, .4, 0, "#8a5a32")])],
  atom: [2, () => merge([bl(.26, 0, 1, 0, "#e8503a", "#ff8a6a"), ...[0, 1.05, 2.1].map(a => tr(.85, .03, 0, 1, 0, "#5ab4f0", [1.2, a, 0])), bl(.1, .85, 1, 0, "#ffd45a"), bl(.1, -.4, 1.7, .2, "#ffd45a"), bl(.1, -.4, .35, -.2, "#ffd45a")])],
  dna: [2.6, () => merge(Array.from({ length: 16 }, (_, i) => { const a = i * .42, y = .15 + i * .155, x = Math.cos(a) * .42, z = Math.sin(a) * .42; return [bl(.095, x, y, z, "#3a8ae0"), bl(.095, -x, y, -z, "#e84a6a"), part(pole([x, y, z], [-x, y, -z], .025, .025), "#e8ecf2")]; }).flat())],
  brain: [1.4, () => merge([ico(71, .5, "#d87a8a", "#f8b4bc", mat4(-.2, .7, 0, .75, .85, 1.1), .3), ico(72, .5, "#d87a8a", "#f8b4bc", mat4(.2, .7, 0, .75, .85, 1.1), .3), bl(.16, 0, .25, -.2, "#c86a7a")])],
  lamp: [2.4, () => merge([cy(.26, .22, .08, 0, .04, 0, "#5a4632"), cy(.035, .035, 1.7, 0, .9, 0, "#7a5a3c"), part(new THREE.CylinderGeometry(.24, .42, .5, 24), "#ffe2a0", mat4(0, 1.95, 0), "#fff4d0")])],
  globe: [1.1, () => merge([cy(.24, .18, .1, 0, .05, 0, "#6a4224"), cy(.03, .03, .2, 0, .2, 0, "#c8963a"), bl(.38, 0, .68, 0, "#3a8ad0", "#6ab4ec"), ico(4, .2, "#4a9a3c", "#7ac05a", mat4(.12, .78, .22)), ico(6, .18, "#4a9a3c", "#7ac05a", mat4(-.18, .56, .22)), tr(.44, .025, 0, .68, 0, "#e0b040")])],
  flask: [1, () => merge([cn(.36, .62, 0, .32, 0, "#4ad08a", "#c8f4e0"), cy(.09, .09, .38, 0, .72, 0, "#dff4f8"), tr(.1, .025, 0, .92, 0, "#ffffff", [1.57, 0, 0])])],
  microscope: [1.2, () => merge([bx(.6, .1, .5, 0, .05, 0, "#33404e"), part(pole([.18, .1, 0], [.24, .8, 0], .07, .06), "#4a5a6c"), part(pole([-.12, .35, 0], [.06, 1.1, 0], .09, .08), "#e8eef4"), bx(.4, .05, .3, -.1, .3, 0, "#22303c"), part(pole([.06, 1.08, 0], [.12, 1.2, 0], .06, .06), "#22303c")])],
  telescope: [1.8, () => merge([..._spin(3, a => part(pole([Math.cos(a) * .5, 0, Math.sin(a) * .5], [0, 1.0, 0], .035, .04), "#7a5a3c")), part(pole([-.6, .85, 0], [.7, 1.55, 0], .1, .17, 20), "#c8963a", null, "#f0cc6a")])],
  gear: [1.2, () => merge([tr(.38, .13, 0, .6, 0, "#8a96a4"), ..._spin(8, a => bx(.2, .2, .22, Math.cos(a) * .54, .6 + Math.sin(a) * .54, 0, "#a4b0be", null, [0, 0, a])), cy(.12, .12, .2, 0, .6, 0, "#5a6674", null, [1.57, 0, 0])])],
  bow: [1.4, () => merge([part(new THREE.TorusGeometry(.62, .035, 10, 30, 2.6), "#8a5a32", mat4(-.3, .7, 0, 1, 1, 1, 0, 0, -1.3)), part(pole([-.13, .12, 0], [-.13, 1.28, 0], .009, .009), "#f0e8d8")])],
  bucket: [.7, () => merge([cy(.24, .32, .5, 0, .25, 0, "#8a96a4", "#b4c0cc"), cy(.29, .29, .02, 0, .47, 0, "#4aa8dc")])],
  ladder: [3, () => merge([...[-.28, .28].map(x => part(pole([x, 0, .3], [x, 2.9, -.3], .045, .04), "#a8743f")), ...Array.from({ length: 8 }, (_, i) => part(pole([-.28, .3 + i * .35, .3 - (.3 + i * .35) / 2.9 * .6], [.28, .3 + i * .35, .3 - (.3 + i * .35) / 2.9 * .6], .03, .03), "#c08c54"))])],
  drum: [.9, () => merge([cy(.34, .34, .6, 0, .4, 0, "#a8323a", "#c8484a"), cy(.36, .36, .06, 0, .72, 0, "#f4ecd8"), cy(.36, .36, .06, 0, .1, 0, "#e0b040")])],
  guitar: [1.5, () => merge([bl(.32, 0, .34, 0, "#c0722c", "#e0954a", 1, 1, .35), bl(.24, 0, .74, 0, "#d08038", "#e8a45a", 1, 1, .42), bx(.09, .75, .06, 0, 1.15, .06, "#4a2e1c"), bx(.15, .2, .05, 0, 1.55, .06, "#33200f"), bl(.09, 0, .6, .1, "#2a1a10", null, 1, 1, .4)])],
  virus: [1.4, () => merge([bl(.42, 0, .7, 0, "#4aa84c", "#7ad06a"), ...Array.from({ length: 22 }, (_, i) => { const u = 1 - 2 * (i + .5) / 22, a = i * 2.4, r = Math.sqrt(1 - u * u); return [part(pole([Math.cos(a) * r * .4, .7 + u * .4, Math.sin(a) * r * .4], [Math.cos(a) * r * .6, .7 + u * .6, Math.sin(a) * r * .6], .025, .025), "#d8484a"), bl(.06, Math.cos(a) * r * .62, .7 + u * .62, Math.sin(a) * r * .62, "#f0605a")]; }).flat()])],
  mirror: [2, () => merge([part(new THREE.TorusGeometry(.6, .08, 12, 40), "#d8a834", mat4(0, 1.15, 0, .8, 1.15, 1)), part(new THREE.CylinderGeometry(.58, .58, .03, 40), "#bfe0f0", mat4(0, 1.15, 0, .8, 1, 1.15, 1.571, 0, 0), "#eefaff"), cy(.35, .3, .12, 0, .06, 0, "#b88a2c"), cy(.05, .05, .35, 0, .3, 0, "#b88a2c")])],
  cage: [2.2, () => merge([cy(.8, .8, .1, 0, .05, 0, "#4a4e58"), cy(.8, .8, .08, 0, 1.7, 0, "#4a4e58"), cn(.8, .45, 0, 1.95, 0, "#5a606c"), ..._spin(14, a => cy(.03, .03, 1.65, Math.cos(a) * .74, .88, Math.sin(a) * .74, "#6a717e"))])],
  diamond: [1, () => merge([part(new THREE.CylinderGeometry(.3, .5, .25, 8), "#9ae4ff", mat4(0, .8, 0), "#ffffff"), part(new THREE.ConeGeometry(.5, .68, 8), "#3ab0f0", mat4(0, .34, 0, 1, 1, 1, Math.PI, 0, 0), "#a8ecff")])],
  medicine: [1, () => merge([cy(.28, .28, .6, 0, .3, 0, "#e07a2c", "#f09a4a"), cy(.3, .3, .2, 0, .7, 0, "#ffffff"), bx(.4, .3, .5, 0, .3, .04, "#ffffff")])],
  tooth: [1.2, () => merge([bl(.4, 0, .75, 0, "#f8f8f4", "#ffffff", 1, .85, .85), part(pole([-.18, .6, 0], [-.24, .05, 0], .17, .06), "#f4f0e6"), part(pole([.18, .6, 0], [.24, .05, 0], .17, .06), "#f4f0e6")])],
  arrowup: [2, () => merge([bx(.4, 1.1, .3, 0, .55, 0, "#3aa84c", "#5ac86a"), part(new THREE.ConeGeometry(.6, .8, 4).rotateY(Math.PI / 4), "#4ab85c", mat4(0, 1.5, 0, 1, 1, .5), "#7ae08a")])],
  question: [2, () => merge([part(new THREE.TorusGeometry(.42, .14, 12, 28, 4.2), "#f0a02c", mat4(0, 1.45, 0, 1, 1, 1, 0, 0, -1.4)), part(pole([.03, 1.05, 0], [.03, .62, 0], .14, .14, 16), "#f0a02c"), bl(.16, .03, .25, 0, "#f0a02c")])],
};
function SOLID_PRISM() { const s = new THREE.Shape(); s.moveTo(-.5, -.5); s.lineTo(.5, -.5); s.lineTo(0, .5); const g = new THREE.ExtrudeGeometry(s, { depth: 1, bevelEnabled: false }); g.translate(0, 0, -.5); return g; }
function HULL(L = 1.5, w = .55) { const g = new THREE.SphereGeometry(1, 28, 14, 0, 6.29, 1.57, 1.57); g.scale(L, .55, w); g.translate(0, .55, 0); const d = new THREE.CylinderGeometry(1, 1, .04, 28); d.scale(L * .97, 1, w * .95); d.translate(0, .5, 0); const a = g.toNonIndexed(), b = d.toNonIndexed(), G = new THREE.BufferGeometry(); for (const k of ["position", "normal"]) { const A = new Float32Array(a.attributes[k].array.length + b.attributes[k].array.length); A.set(a.attributes[k].array); A.set(b.attributes[k].array, a.attributes[k].array.length); G.setAttribute(k, new THREE.BufferAttribute(A, 3)); } return G; }
function SAIL() { const g = new THREE.PlaneGeometry(1.2, 1.6, 10, 10), p = g.attributes.position; for (let i = 0; i < p.count; i++) { const y = p.getY(i) / 1.6 + .5, x = (p.getX(i) / 1.2 + .5) * (1 - y * .85); p.setXYZ(i, x * 1.2, y * 1.6, Math.sin(x * 3) * .22); } g.computeVertexNormals(); const a = g.toNonIndexed(), b = a.clone(); b.scale(1, 1, 1); const n = a.attributes.position.count, G = new THREE.BufferGeometry(); for (const k of ["position", "normal"]) { const A = new Float32Array(n * 6), s = a.attributes[k].array; A.set(s); for (let i = 0; i < n; i += 3) for (let j = 0; j < 3; j++) for (let c = 0; c < 3; c++) A[n * 3 + (i + j) * 3 + c] = s[(i + 2 - j) * 3 + c] * (k === "normal" ? -1 : 1); G.setAttribute(k, new THREE.BufferAttribute(A, 3)); } return G; }

/* a list of solids [shape, size, pos, colour, rot, glow] -> {geo, glow: geo | null} */
const NAT = { ...NATURAL, a: "#f08a3c", b: "#e8604a", c: "#f8f6f0" };
function solidsGeo(list) {
  const plain = [], light = [];
  for (const [shape, size, pos, col, rot, glow] of list) {
    const c = /^#[0-9a-f]{6}$/i.test(col) ? col : NAT[col] || NAT.a, r = (rot || [0, 0, 0]).map(v => v * Math.PI / 180), [w, h, d] = size;
    const g = shape === "cyl" ? new THREE.CylinderGeometry(.5, .5, 1, 24) : shape === "cone" ? new THREE.ConeGeometry(.5, 1, 24) : shape === "ball" ? new THREE.SphereGeometry(.5, 22, 16) : shape === "pyr" ? new THREE.ConeGeometry(Math.SQRT1_2, 1, 4).rotateY(Math.PI / 4) : shape === "prism" ? SOLID_PRISM() : shape === "ring" ? new THREE.TorusGeometry(.4, .1, 10, 28) : softBox(w, h, d);
    (glow > .25 ? light : plain).push(part(g, mix(c, "#000000", .1), shape === "box" || !["cyl", "cone", "ball", "pyr", "prism", "ring"].includes(shape) ? mat4(...pos, 1, 1, 1, ...r) : mat4(...pos, w, h, d, ...r), mix(c, "#ffffff", .08)));
  }
  return { geo: plain.length ? merge(plain) : null, glow: light.length ? merge(light) : null };
}
const SHINY = new Set(["sword", "shield", "coin", "goldpile", "key", "crown", "trophy", "helmet", "rocket", "satellite", "car", "bus", "robot", "crystal", "ring", "diamond", "treasure"]), LIT = { sun: 1.6, star: .8, bulb: 1, portal: 1.4, crystal: .35, moon: 1.7, coin: .15 };
const FLAMES = { campfire: [0, .22, 0, 1.5], torch: [0, .92, 0, .75], fire: [0, .1, 0, 2.2] };
const _thingCache = new Map();
/* a mesh group for one thing, its feet on y 0, centred; userData: {h, w} its size */
function makeThing(name) {
  if (!_thingCache.has(name)) {
    const own = (S.models || {})[name]; let geo = null, glow = null, height = 0;
    if (own) ({ geo, glow } = solidsGeo(own.solids.map(s => [s.shape, s.size, s.pos, s.color, s.rot, 0])));
    else if (THINGS[name]) { geo = THINGS[name][1](); height = THINGS[name][0]; }
    else if (SOLIDS[name]) ({ geo, glow } = solidsGeo(SOLIDS[name]()));
    else if (name === "earth") geo = null;
    else ({ geo } = solidsGeo([["ball", [1, 1, 1], [0, .5, 0], "a"]]));
    const box = new THREE.Box3(); for (const g of [geo, glow]) if (g) { g.computeBoundingBox(); box.union(g.boundingBox); }
    const mid = box.getCenter(V3(0, 0, 0)), size = box.getSize(V3(0, 0, 0)); if (!height && name !== "earth") for (const g of [geo, glow]) if (g) g.translate(-mid.x, -box.min.y, -mid.z);
    _thingCache.set(name, { geo, glow, w: Math.max(size.x, .2), h: Math.max(size.y, .2), d: size.z });
  }
  const c = _thingCache.get(name), G = new THREE.Group(), own = (S.models || {})[name];
  if (name === "earth") { const e = earthBall(); e.scale.setScalar(1.5); e.position.y = 1.5; G.add(e); G.userData = { h: 3, w: 3, earth: e }; return G; }
  if (c.geo) { const m = new THREE.Mesh(c.geo, matte({ roughness: SHINY.has(name) ? .3 : .78, metalness: SHINY.has(name) ? .25 : 0, side: ["palm", "sprout", "flower"].includes(name) ? THREE.DoubleSide : THREE.FrontSide, ...(LIT[name] ? { emissive: new THREE.Color(name === "sun" ? "#ffa52a" : name === "portal" ? "#7a5af0" : name === "crystal" ? "#4a90ff" : name === "moon" ? "#e8e4c8" : "#ffc84a"), emissiveIntensity: LIT[name] } : {}) })); m.castShadow = !["sun", "moon", "star"].includes(name); m.receiveShadow = true; G.add(m); }
  if (c.glow) G.add(new THREE.Mesh(c.glow, new THREE.MeshBasicMaterial({ vertexColors: true })));
  if (FLAMES[name]) { const [x, y, z, k] = FLAMES[name], f = makeFlame(); f.position.set(x, y, z); f.scale.setScalar(k); G.add(f); G.userData.flame = f; }
  Object.assign(G.userData, { h: name === "campfire" ? 1.1 : c.h, w: c.w });
  /* usual size in the world: models of the Low-Poly kit and drawn ones are all about 3 high */
  G.userData.k = own ? clamp(own.height || 1.6, .2, 14) / c.h : THINGS[name] && !REAL[name] ? 1 : (REAL[name] || 1.3) / c.h;
  return G;
}
/* how high the ~3 unit models of the Low-Poly kit really stand (a person is 1.85) */
const REAL = { bone: .3, bones: .5, pot: .6, flask: .5, globe: .8, gear: .7, stoneaxe: .8, coin: .6, key: .6, book: .3, bread: .3, letter: .5, flower: .8, medicine: .5, microscope: .7, drum: .7, bamboo: 4, cactus: 2.4, mushroom: .7, plant: 1.1, volcano: 9, island: 3, desert: 2, waterfall: 5, snowman: 1.6, planet: 3, airport: 3, controltower: 6, runway: 1, plane: 2.6, city: 8, skyscraper: 11, hospital: 4.5, school: 3.6, factory: 4.5, bridge: 3, castle: 6, temple: 4.5, mosque: 5, church: 5, tajmahal: 5.5, pyramid: 6, lighthouse: 6, tent: 1.8, windmill: 5, windturbine: 7, shop: 3, stadium: 4, stairs: 2, door: 2.2, fence: 1, brick: .6, wood: .7, signpost: 1.8, car: 1.35, bus: 2.4, truck: 2.2, train: 2.6, rickshaw: 1.7, tractor: 1.9, bicycle: 1.1, ship: 4, submarine: 2.2, helicopter: 2.4, balloon: 5, ufo: 2, crowd: 1.8, bell: 1, heart: 1.1, apple: .5, cake: .7, burger: .5, coffee: .5, food: .5, suitcase: .8, gift: .8, box: .8, treasure: .8, trophy: .8, crown: .38, chair: 1.1, table: .95, bed: 1, laptop: .5, phone: 1, tv: 1.4, camera: .6, clock: 1, lock: .7, battery: .9, lantern: .7, candle: .6, flag: 2.6, pin: 1.6, umbrella: 1.3, hourglass: 1.1, anchor: 1.4, banknote: .4, football: .4, butterfly: .5, spider: .5, ant: .4, octopus: 1.2, bat: .5 };
function makeFlame() { const G = new THREE.Group(); G.userData.f = [0, 1, 2, 3].map(i => { const m = new THREE.Mesh(lump(.12, i + 3, .1, 2), new THREE.MeshBasicMaterial({ color: ["#ff6a1a", "#ff9a2a", "#ffc84a", "#fff0a0"][i], transparent: true, opacity: .92, depthWrite: false })); m.renderOrder = 3 + i; G.add(m); return m; }); return G; }
function animFlame(G, t) { G.userData.f.forEach((f, i) => { const k = 1 - i * .2, w = Math.sin(t * (11 + i * 3) + i); f.position.set(Math.sin(t * 7 + i * 2) * .025, .2 + i * .015, .01 * i + Math.cos(t * 6 + i) * .02); f.scale.set(k * (1 + w * .08), k * (2 + Math.sin(t * 13 + i * 1.7) * .4), k); }); }
