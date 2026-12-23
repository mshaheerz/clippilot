/* 3D Story, optional Blender render: the page still decides everything (who stands where, camera, light); it hands each
   moment to Blender as meshes and gets a picture back, over which it draws the titles and captions as always.
   exportFrame(t) -> {head: JSON text, data: base64}; composeFrame(t, jpeg, q) -> the finished frame as a JPEG data URL.
   Only what is new is sent: geometry and scattered copies stay in Blender until a frame no longer uses them. */
"use strict";
const BL = { sent: new Map(), now: null, last: null, t: 0 };
window.exportFrame = t => {
  let out = null; SHOOT = (scene, E, sun, uw) => { out = collect(scene, E, sun, uw); };
  try { window.seek(t); } finally { SHOOT = null; }
  return out;
};
window.composeFrame = async (t, jpeg, q) => {
  const im = new Image(); im.src = jpeg; await im.decode(); BL.last = BL.now || im; BL.now = im; BL.t = t;
  PICTURE = at => Math.abs(at - BL.t) < 1e-6 ? BL.now : BL.last; /* a change of scene also needs the frame before */
  try { window.seek(t); return document.getElementById("c").toDataURL("image/jpeg", q || .92); } finally { PICTURE = null; }
};
function collect(scene, E, sunDir, uw) {
  scene.updateMatrixWorld(true); cam.updateMatrixWorld(true);
  const parts = [], used = new Set(), geos = [], items = []; let at = 0;
  const put = a => { const b = new Uint8Array(a.buffer, a.byteOffset, a.byteLength), o = at; parts.push(b); at += b.length; return [o, a.length]; };
  const col = c => [c.r, c.g, c.b], tex = m => { if (!m) return null; const key = "tex" + m.uuid; used.add(key); if (!BL.sent.has(key)) { BL.sent.set(key, 1); geos.push({ key, image: m.image.toDataURL("image/png"), srgb: m.colorSpace === THREE.SRGBColorSpace }); } return key; };
  const geo = g => {
    const p = g.attributes.position, n = g.drawRange.count === Infinity ? p.count : Math.min(p.count, g.drawRange.count), key = g.uuid + "." + p.version + "." + n; used.add(key);
    if (!BL.sent.has(key)) { BL.sent.set(key, 1); const o = { key, pos: put(new Float32Array(p.array.slice(0, n * 3))) }; if (g.attributes.normal) o.nor = put(new Float32Array(g.attributes.normal.array)); if (g.attributes.color) o.col = put(new Float32Array(g.attributes.color.array.slice(0, n * 3))); if (g.attributes.uv) o.uv = put(new Float32Array(g.attributes.uv.array)); if (g.index) o.idx = put(new Uint32Array(g.index.array)); geos.push(o); }
    return key;
  };
  const walk = (o, seen) => {
    if (!o.visible) return; const m = o.material;
    if (o === skyM || o === starsM || !m) { /* the sky is made in Blender */ }
    else if (o === waterM) items.push({ water: 1, m: o.matrixWorld.toArray(), color: col(m.uniforms.sk.value), dark: m.uniforms.dk.value, under: uw ? 1 : 0 });
    else if (m.isShaderMaterial) { /* the air around the globe */ }
    else if (o.isPoints) { if (m.vertexColors && m.size < 1 && o.geometry.drawRange.count > 0 && scene === world) items.push({ dots: geo(o.geometry), size: m.size, m: o.matrixWorld.toArray(), glow: m.blending === THREE.AdditiveBlending ? 1 : 0 }); }
    else if (o.isMesh && o.geometry.attributes.position) {
      const it = { geo: geo(o.geometry), id: o.uuid, m: o.matrixWorld.toArray(), color: m.color ? col(m.color) : [1, 1, 1], vc: m.vertexColors ? 1 : 0, rough: m.roughness ?? 1, metal: m.metalness ?? 0, op: m.transparent ? m.opacity : 1, flat: m.isMeshBasicMaterial ? 1 : 0, two: m.side === THREE.DoubleSide ? 1 : 0, inside: m.side === THREE.BackSide ? 1 : 0, cast: o.castShadow ? 1 : 0 };
      if (m.emissive && m.emissiveIntensity > 0 && m.emissive.getHex()) it.emit = col(m.emissive).map(v => v * m.emissiveIntensity);
      if (m.emissiveMap) { it.lit = tex(m.emissiveMap); it.shine = Math.round(m.emissiveIntensity * 50) / 50; delete it.emit; } if (it.two && it.vc && o.isInstancedMesh) it.leaf = 1;
      if (m.map) { it.map = tex(m.map); it.alpha = m.transparent ? 1 : 0; }
      if (o.isInstancedMesh) { const n = o.count, key = o.uuid + "." + o.instanceMatrix.version + "." + n; if (!n) return; used.add(key); it.inst = key; if (!BL.sent.has(key)) { BL.sent.set(key, 1); geos.push({ key, mats: put(new Float32Array(o.instanceMatrix.array.slice(0, n * 16))), cols: o.instanceColor ? put(new Float32Array(o.instanceColor.array.slice(0, n * 3))) : null }); } }
      items.push(it);
    }
    for (const c of o.children) walk(c);
  };
  walk(scene);
  const drop = [...BL.sent.keys()].filter(k => !used.has(k)); drop.forEach(k => BL.sent.delete(k));
  const lights = []; scene.traverseVisible(o => { if (!o.isLight || !(o.intensity > 0)) return; const p = new THREE.Vector3().setFromMatrixPosition(o.matrixWorld), q = { type: o.type, color: col(o.color), power: o.intensity, pos: p.toArray(), shadow: o.castShadow ? 1 : 0 }; if (o.target) q.to = new THREE.Vector3().setFromMatrixPosition(o.target.matrixWorld).toArray(); if (o.groundColor) q.ground = col(o.groundColor); lights.push(q); });
  const sky = scene === world && skyM.visible ? { a: col(E.t), b: col(E.h), stars: E.stars > .1 ? 1 : 0 } : { flat: scene.background ? col(scene.background) : [0, 0, 0], stars: scene !== world || Math.max(...(scene.background ? col(scene.background) : [0])) < .02 ? 1 : 0 };
  const data = new Uint8Array(at); let o = 0; for (const b of parts) { data.set(b, o); o += b.length; }
  let s = ""; for (let i = 0; i < data.length; i += 32768) s += String.fromCharCode.apply(null, data.subarray(i, i + 32768));
  return { head: JSON.stringify({ geos, items, drop, lights, sky, fog: scene.fog ? { color: col(scene.fog.color), density: scene.fog.density } : null, exposure: R3.toneMappingExposure, cam: { m: cam.matrixWorld.toArray(), fov: cam.fov, near: cam.near } }), data: btoa(s) };
}
