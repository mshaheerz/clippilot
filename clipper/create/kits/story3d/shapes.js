/* 3D Story kit: small helpers for building smooth, vertex-coloured shapes. Global three.js (../vendor). */
"use strict";
const V3 = (x, y, z) => new THREE.Vector3(x, y, z);
const io = t => { t = clamp(t); return t * t * (3 - 2 * t); };
const lin = h => [1, 3, 5].map(i => Math.pow(parseInt(h.slice(i, i + 2), 16) / 255, 2.2));  /* "#rrggbb" -> linear rgb */
const h2 = (x, y) => { const s = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return s - Math.floor(s); };
const noise2 = (x, y) => { const i = Math.floor(x), j = Math.floor(y), u = io(x - i), v = io(y - j); return lerp(lerp(h2(i, j), h2(i + 1, j), u), lerp(h2(i, j + 1), h2(i + 1, j + 1), u), v); };
const fbm = (x, y, o = 5) => { let s = 0, a = .5; for (let i = 0; i < o; i++) { s += a * noise2(x, y); x = x * 2.03 + 17; y = y * 2.03 + 9; a *= .5; } return s; };
const mixC = (a, b, k) => new THREE.Color(a).lerp(new THREE.Color(b), k);
const mat4 = (x, y, z, sx = 1, sy = sx, sz = sx, rx = 0, ry = 0, rz = 0) => new THREE.Matrix4().compose(V3(x, y, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(rx, ry, rz)), V3(sx, sy, sz));
const matte = (o = {}) => new THREE.MeshStandardMaterial({ roughness: .85, vertexColors: true, ...o });
/* a geometry with a colour that runs from c (bottom) to c2 (top), moved by m */
function part(g, c, m, c2) {
  g = g.index ? g.toNonIndexed() : g.clone(); if (m) g.applyMatrix4(m); g.computeBoundingBox(); g.deleteAttribute("uv");
  const p = g.attributes.position, n = p.count, K = new Float32Array(n * 3), a = new THREE.Color(c), b = new THREE.Color(c2 || c), q = new THREE.Color(), y0 = g.boundingBox.min.y, y1 = g.boundingBox.max.y;
  for (let i = 0; i < n; i++) { q.copy(a).lerp(b, (p.getY(i) - y0) / (y1 - y0 + 1e-6)); K[i * 3] = q.r; K[i * 3 + 1] = q.g; K[i * 3 + 2] = q.b; }
  g.setAttribute("color", new THREE.BufferAttribute(K, 3)); return g;
}
function merge(L) { const G = new THREE.BufferGeometry(); for (const k of ["position", "normal", "color"]) { const A = new Float32Array(L.reduce((s, g) => s + g.attributes[k].array.length, 0)); let o = 0; for (const g of L) { A.set(g.attributes[k].array, o); o += g.attributes[k].array.length; } G.setAttribute(k, new THREE.BufferAttribute(A, 3)); } return G; }
/* a ball with soft bumps (leaves, rocks); d < 3: facets, for chipped stone */
function lump(r, seed, amt = .22, d = 3) {
  const g = new THREE.IcosahedronGeometry(r, d < 3 ? d : 4), p = g.attributes.position, n = g.attributes.normal, v = V3(0, 0, 0), f = ({ x, y, z }) => 1 + amt * (Math.sin(x * 4 + seed) * Math.sin(y * 5 + seed * 2) * Math.sin(z * 4.5 + seed * 3) + .2 * Math.sin(x * 9 + seed) * Math.sin(y * 8.5) * Math.sin(z * 9.5 + seed));
  const at = w => { const u = w.normalize(); return u.multiplyScalar(f(u)); };
  for (let i = 0; i < p.count; i++) {
    v.set(p.getX(i), p.getY(i), p.getZ(i)).normalize();
    const t1 = (Math.abs(v.y) < .9 ? V3(0, 1, 0) : V3(1, 0, 0)).cross(v).normalize(), t2 = V3(0, 0, 0).crossVectors(v, t1), o = at(v.clone());
    if (d >= 3) { const N = at(v.clone().addScaledVector(t1, .03)).sub(o).cross(at(v.clone().addScaledVector(t2, .03)).sub(o)).normalize(); if (N.dot(v) < 0) N.negate(); n.setXYZ(i, N.x, N.y, N.z); }
    p.setXYZ(i, o.x * r, o.y * r, o.z * r);
  }
  if (d < 3) g.computeVertexNormals(); return g;
}
const ico = (seed, r, a, b, m, am) => part(lump(r, seed, am), a, m, b);
const pole = (a, b, r1, r2, n = 9) => { const A = V3(...a), B = V3(...b), g = new THREE.CylinderGeometry(r2, r1, A.distanceTo(B), n, 1), q = new THREE.Quaternion().setFromUnitVectors(V3(0, 1, 0), B.clone().sub(A).normalize()); g.applyMatrix4(new THREE.Matrix4().compose(A.add(B).multiplyScalar(.5), q, V3(1, 1, 1))); return g; };
/* a box with soft edges, like a toy */
function softBox(w, h, d) {
  const g = new THREE.BoxGeometry(w, h, d, 4, 4, 4), p = g.attributes.position, n = g.attributes.normal, r = Math.min(.09, .22 * Math.min(w, h, d)), H = [w / 2 - r, h / 2 - r, d / 2 - r], E = [w / 2, h / 2, d / 2];
  for (let i = 0; i < p.count; i++) { const q = [p.getX(i), p.getY(i), p.getZ(i)].map((v, k) => { const s = Math.round((v / E[k] + 1) * 2); return s === 0 ? -E[k] : s === 4 ? E[k] : s === 1 ? -H[k] : s === 3 ? H[k] : 0; }), c = q.map((v, k) => clamp(v, -H[k], H[k])), N = V3(...q.map((v, k) => v - c[k])); if (N.lengthSq() < 1e-9) continue; N.normalize(); p.setXYZ(i, c[0] + N.x * r, c[1] + N.y * r, c[2] + N.z * r); n.setXYZ(i, N.x, N.y, N.z); }
  return g;
}
/* a leaf / blade that bends along dr(u) */
const leaf = (L, w, dr) => { const V = [], n = 6, q = u => { const k = w * Math.sin(Math.PI * Math.min(1, .12 + u * .88)); return [[u * L, dr(u), -k], [u * L, dr(u) + .02, 0], [u * L, dr(u), k]]; }; for (let i = 0; i < n; i++) for (const s of [0, 1]) { const A = q(i / n), B = q((i + 1) / n); V.push(...A[s], ...A[s + 1], ...B[s], ...A[s + 1], ...B[s + 1], ...B[s]); } const G = new THREE.BufferGeometry(); G.setAttribute("position", new THREE.Float32BufferAttribute(V, 3)); G.computeVertexNormals(); return G; };
const TIME = { value: 0 };
/* plants move in the wind and are lit from above on both sides */
const sway = (m, k, top) => { m.onBeforeCompile = s => { s.uniforms.uT = TIME; s.vertexShader = "uniform float uT;\n" + s.vertexShader.replace("#include <begin_vertex>", `#include <begin_vertex>
 vec3 o = instanceMatrix[3].xyz; float w = pow(max(0., position.y) / ${top.toFixed(2)}, 1.6) * ${k.toFixed(3)}; transformed.x += sin(uT * 1.7 + o.x * .6 + o.z * .4) * w; transformed.z += cos(uT * 1.3 + o.x * .5) * w * .6;`); s.fragmentShader = s.fragmentShader.replace("#include <normal_fragment_begin>", "vec3 normal = normalize(vNormal); vec3 nonPerturbedNormal = normal; float faceDirection = 1.;"); }; m.customProgramCacheKey = () => `sway${k}/${top}`; return m; };
const SOFT_DOT = (() => { const c = document.createElement("canvas"); c.width = c.height = 128; const x = c.getContext("2d"), g = x.createRadialGradient(64, 64, 0, 64, 64, 64); g.addColorStop(0, "rgba(255,255,255,1)"); g.addColorStop(.35, "rgba(255,255,255,.45)"); g.addColorStop(1, "rgba(255,255,255,0)"); x.fillStyle = g; x.fillRect(0, 0, 128, 128); return new THREE.CanvasTexture(c); })();
/* what models.js of the Low-Poly kit needs: its props are plain lists of solids, built here with soft shapes */
const P = { accent: "#f08a3c", trunk: "#7a4f30", rock: "#8a857c" }, MODELS = {};
function mesh() { return new THREE.Group(); }
