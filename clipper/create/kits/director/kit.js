/* Reusable 2.5D film set. All poses are pure functions of the shot and local time. */
"use strict";
let art = {}, previewAnimation = 0, lastProjection = [], lastCamera = null;
const expIndex = { neutral: 0, happy: 0, angry: 0, curious: 1, surprised: 2, sad: 3 };
function rounded(x, X, Y, w, h, r, fill) { x.beginPath(); x.roundRect(X, Y, w, h, r); x.fillStyle = fill; x.fill(); }
function entitySize(e) { return e.kind === "actor" ? [720, 720] : e.kind === "table" ? [1400, 460] : e.kind === "cup" ? [200, 170] : e.kind === "biscuit" ? [65, 112] : [180, 200]; }
function sprite(x, e, expression) {
  const im = art[e.asset], a = S.world.assets[e.asset];
  if (!im) return;
  const grid = a.grid || 1, idx = grid === 2 ? expIndex[expression] || 0 : 0;
  const sw = im.width / grid, sh = im.height / grid, [w, h] = entitySize(e);
  x.drawImage(im, idx % grid * sw, Math.floor(idx / grid) * sh, sw, sh, -w / 2, -h, w, h);
  if (e.mouthOpen > .03 && e.mouth?.enabled) {
    x.fillStyle = "#542d2b"; x.beginPath(); x.ellipse((e.mouth.x - .5) * w, -h + e.mouth.y * h, w * e.mouth.width / 2, 1 + e.mouthOpen * 12, 0, 0, Math.PI * 2); x.fill();
  }
}
function steam(x, t, surface = 160) {
  x.save(); x.strokeStyle = "rgba(245,224,186,.35)"; x.lineWidth = 2;
  for (let j = 0; j < 3; j++) { x.beginPath(); for (let k = 0; k < 30; k++) { const py = -surface - 18 - k * 3.5, px = (j - 1) * 25 + Math.sin(k / 6 + t * 1.6 + j) * 12; k ? x.lineTo(px, py) : x.moveTo(px, py); } x.stroke(); } x.restore();
}
function propDraw(x, e, t, broken, fall) {
  if (e.asset) {
    if (e.kind === "biscuit" && broken) {
      const im = art[e.asset], [w, h] = entitySize(e);
      x.drawImage(im, 0, 0, im.width, im.height / 2, -w / 2, -h, w, h / 2);
      if (fall > 0 && fall < .72) { x.save(); if (e.waterline !== undefined) { x.beginPath(); x.rect(-1000, -2000, 2000, 2000 + e.waterline); x.clip(); } x.translate(fall * 12, fall * 170); x.rotate(fall * .4); x.globalAlpha = 1 - smooth(.45, .72, fall); x.drawImage(im, 0, im.height / 2, im.width, im.height / 2, -w / 2, -h / 2, w, h / 2); x.restore(); }
    } else sprite(x, e, "neutral");
    if (e.kind === "cup") steam(x, t, e.surface);
    return;
  }
  if (e.kind === "table") {
    const wood = x.createLinearGradient(0, 0, 0, 300); wood.addColorStop(0, "#805337"); wood.addColorStop(1, "#372720");
    rounded(x, -760, 0, 1520, 105, 24, wood); rounded(x, -740, 60, 1480, 95, 10, "#382720");
    for (const a of [-600, 540]) rounded(x, a, 110, 90, 470, 4, "#342620");
    x.save(); x.globalAlpha = .15; x.strokeStyle = "#f6bb79"; x.lineWidth = 2;
    for (let j = 0; j < 14; j++) { x.beginPath(); x.moveTo(-750, 8 + j * 6); x.bezierCurveTo(-200, j * 7 + 10, 200, j * 7 - 5, 750, j * 6 + 10); x.stroke(); } x.restore();
  } else if (e.kind === "cup") {
    x.fillStyle = "rgba(0,0,0,.22)"; x.beginPath(); x.ellipse(0, 15, 145, 28, 0, 0, Math.PI * 2); x.fill();
    x.lineWidth = 20; x.strokeStyle = "#aac4ba"; x.beginPath(); x.ellipse(101, -90, 45, 43, 0, 0, Math.PI * 2); x.stroke();
    const g = x.createLinearGradient(-90, 0, 100, 0); g.addColorStop(0, "#436c68"); g.addColorStop(.45, "#b7d2bd"); g.addColorStop(1, "#6f9b8e");
    x.beginPath(); x.moveTo(-100, -160); x.bezierCurveTo(-102, -40, -75, 5, 0, 5); x.bezierCurveTo(75, 5, 102, -40, 100, -160); x.fillStyle = g; x.fill();
    x.beginPath(); x.ellipse(0, -160, 100, 28, 0, 0, Math.PI * 2); x.fillStyle = "#c3d6bd"; x.fill();
    x.beginPath(); x.ellipse(0, -160, 87, 20, 0, 0, Math.PI * 2); x.fillStyle = "#9d5e2e"; x.fill();
    x.strokeStyle = "rgba(245,224,186,.4)"; x.lineWidth = 3;
    for (let j = 0; j < 3; j++) { x.beginPath(); for (let k = 0; k < 30; k++) { const py = -190 - k * 4, px = (j - 1) * 32 + Math.sin(k / 6 + t * 1.6 + j) * 14; k ? x.lineTo(px, py) : x.moveTo(px, py); } x.stroke(); }
  } else if (e.kind === "biscuit") {
    const piece = (y, h) => { rounded(x, -33, y, 66, h, 7, "#bd8745"); x.strokeStyle = "#e8b56b"; x.lineWidth = 3; x.stroke(); x.fillStyle = "#85552f"; for (let j = 0; j < 6; j++) { const py = -98 + Math.floor(j / 2) * 32; if (py >= y && py <= y + h) { x.beginPath(); x.arc(j % 2 ? 14 : -14, py, 3.2, 0, Math.PI * 2); x.fill(); } } };
    piece(-112, broken ? 54 : 112);
    if (broken && fall > 0 && fall < .72) { x.save(); if (e.waterline !== undefined) { x.beginPath(); x.rect(-1000, -2000, 2000, 2000 + e.waterline); x.clip(); } x.translate(fall * 12, fall * 170); x.rotate(fall * .4); x.globalAlpha = 1 - smooth(.45, .72, fall); piece(-54, 54); x.restore(); }
  } else if (e.kind === "tin") {
    const g = x.createLinearGradient(-75, 0, 80, 0); g.addColorStop(0, "#183e43"); g.addColorStop(.5, "#397073"); g.addColorStop(1, "#102c32");
    rounded(x, -80, -160, 160, 160, 12, g); rounded(x, -85, -173, 170, 25, 8, "#b28a4f");
    x.strokeStyle = "#c19b5a"; x.lineWidth = 3; x.strokeRect(-58, -129, 116, 98);
    x.beginPath(); x.ellipse(0, -81, 26, 31, .3, 0, Math.PI * 2); x.stroke();
  } else if (e.kind === "plant") {
    rounded(x, -55, -100, 110, 100, [8, 8, 30, 30], "#9c5a3e");
    x.fillStyle = "#365d4b"; for (let i = 0; i < 7; i++) { x.beginPath(); x.ellipse(Math.sin(i * 2) * 55, -120 - i * 12, 24, 65, Math.sin(i) * .8, 0, Math.PI * 2); x.fill(); }
  }
}
function shotState(sc, lt, dur) {
  const u = clamp(lt / dur), es = DirectorMotion.state(sc, lt, dur);
  const arms = [];
  for (const a of sc.actions) {
    if (u < a.at) continue;
    const k = clamp((u - a.at) / Math.max(.05, a.until - a.at)), e = es[a.entity], target = es[a.target];
    e.expression = a.expression;
    if (a.type === "react") e.tilt = Math.sin(k * Math.PI) * (a.expression === "surprised" ? -.045 : .04);
    if (a.type === "dip" && target) {
      const b = Object.values(es).find(p => p.kind === "biscuit");
      if (b) { b.x = target.x; const down = smooth(0, .4, k) - smooth(.65, 1, k) * .5; const surface = target.y * H - target.surface * target.scale; b.y = (surface - 140 * b.scale + down * 168 * b.scale) / H; arms.push([e, b.x * W + 28 * b.scale, b.y * H - 112 * b.scale]); }
    }
    if (["reach", "point"].includes(a.type) && target) arms.push([e, lerp(e.x * W + 130, target.x * W, ease(k)), lerp(e.y * H - 250, target.y * H - 170, ease(k))]);
    if (a.type === "wave") arms.push([e, e.x * W + (260 + Math.sin(k * Math.PI * 8) * 35) * e.scale, e.y * H - 590 * e.scale]);
    if (a.type === "break") { if (target) { e.x = target.x; e.y = target.y - (target.surface * target.scale + 50 * e.scale) / H; e.waterline = (target.y * H - target.surface * target.scale - e.y * H) / e.scale; } e.broken = k > .25; e.fall = k > .25 ? (k - .25) / .75 : 0; }
  }
  for (const e of Object.values(es)) if (e.kind === "actor" && (e.reach || e.reachTo)) {
    const target = es[e.reach]; if (target && !arms.some(([a]) => a === e)) arms.push([e, target.x * W, target.y * H - 60 * target.scale]);
  }
  const actor = Object.values(es).find(e => e.kind === "actor"), biscuit = Object.values(es).find(e => e.kind === "biscuit");
  if (actor && biscuit && !arms.some(([e]) => e === actor)) arms.push([actor, biscuit.x * W + 28 * biscuit.scale, biscuit.y * H - 112 * biscuit.scale]);
  return { es, arms };
}
function drawArm(x, e, hx, hy, gripOnly = false) {
  const sx = e.x * W + 245 * e.scale, sy = e.y * H - 85 * e.scale;
  x.save();
  if (gripOnly) { x.beginPath(); x.arc(hx, hy, 45 * e.scale, 0, Math.PI * 2); x.clip(); }
  const im = art[e.hand_asset];
  if (im) {
    const ax = im.width * .12, ay = im.height * .55, gx = im.width * .94, gy = im.height * .47;
    const scale = Math.hypot(hx - sx, hy - sy) / Math.hypot(gx - ax, gy - ay);
    x.translate(sx, sy); x.rotate(Math.atan2(hy - sy, hx - sx) - Math.atan2(gy - ay, gx - ax)); x.scale(scale, scale); x.drawImage(im, -ax, -ay);
  } else {
    const skin = x.createLinearGradient(sx - 25, sy, hx + 25, hy); skin.addColorStop(0, "#714c37"); skin.addColorStop(.6, "#a57550"); skin.addColorStop(1, "#bd8b61");
    x.strokeStyle = skin; x.lineWidth = 32 * e.scale; x.lineCap = "round"; x.beginPath(); x.moveTo(sx, sy); x.quadraticCurveTo((sx + hx) / 2 + 25, sy - 60, hx, hy); x.stroke();
    x.fillStyle = "#b4805b"; x.beginPath(); x.ellipse(hx, hy, 21 * e.scale, 15 * e.scale, -.3, 0, Math.PI * 2); x.fill();
  }
  x.restore();
}
function camera2D(sc, state, u) {
  const cam = sc.camera, target = state.es[cam.target];
  let zoom = cam.zoom;
  if (cam.move === "push") zoom *= lerp(1, 1.12, ease(u));
  if (cam.move === "pull") zoom *= lerp(1.1, 1, ease(u));
  let cx = target ? target.x * W : W / 2, cy = target ? target.y * H - (target.kind === "actor" ? 440 * target.scale : 100 * target.scale) : H / 2;
  if (cam.center) { cx = cam.center[0] * W; cy = cam.center[1] * H; }
  if (cam.move === "pan") cx += lerp(-65, 65, ease(u));
  cx = clamp(cx, W / (2 * zoom), W - W / (2 * zoom)); cy = clamp(cy, H / (2 * zoom), H - H / (2 * zoom));
  return {cx, cy, zoom};
}
function drawWorld(x, sc, lt, dur, t) {
  const set = S.world.sets[sc.set], bg = art[set.background], state = shotState(sc, lt, dur), u = clamp(lt / dur);
  const {cx, cy, zoom} = camera2D(sc, state, u); lastCamera = {cx, cy, zoom};
  lastProjection = Object.values(state.es).map(e => { const [w, h] = entitySize(e); return {id:e.id, kind:e.kind, x:(e.x * W - w * e.scale / 2 - cx) * zoom / W + .5, y:(e.y * H - h * e.scale - cy) * zoom / H + .5, w:w * e.scale * zoom / W, h:h * e.scale * zoom / H}; });
  x.save(); x.translate(W / 2, H / 2); x.scale(zoom, zoom); x.translate(-cx, -cy);
  const ratio = Math.max(W / bg.width, H / bg.height); x.drawImage(bg, (W - bg.width * ratio) / 2, (H - bg.height * ratio) / 2, bg.width * ratio, bg.height * ratio);
  // Deterministic window rain; kept behind actors and the table.
  if (set.weather === "rain") { x.save(); x.beginPath(); x.rect(0, 140, W * .31, 980); x.clip(); x.strokeStyle = "rgba(185,213,212,.24)"; x.lineWidth = 2; for (let j = 0; j < 70; j++) { const px = (j * 67.3) % 360, py = (j * 137 + t * 420) % 1250; x.beginPath(); x.moveTo(px, py); x.lineTo(px - 5, py + 28); x.stroke(); } x.restore(); }
  for (const e of Object.values(state.es).sort((a, b) => a.layer - b.layer)) {
    x.save(); x.translate(e.x * W, e.y * H); x.scale(e.scale, e.scale); x.rotate((e.rotation || 0) * Math.PI / 180);
    if (e.kind === "actor") { const m = e.motion ? DirectorMotion.named(e.motion) : null; x.translate(0, Math.sin(t * 1.8) * 3 + (e.pose === "walk" ? Math.abs(Math.sin(t * 9)) * -8 : e.pose === "run" ? Math.abs(Math.sin(t * 14)) * -22 : 0) - (m ? m.rise * 145 : 0)); x.rotate((m ? (m.lean + m.bend * .35 + m.tilt) * Math.PI / 180 : 0) + (e.tilt || 0) + (e.pose === "nod" ? Math.sin(e.phase * Math.PI * 4) * .035 : e.pose === "dance" ? Math.sin(t * 6) * .06 : 0)); sprite(x, e, e.expression); }
    else propDraw(x, e, t, e.broken, e.fall);
    x.restore();
    if (e.kind === "actor") for (const [actor, hx, hy] of state.arms) if (actor === e) drawArm(x, e, hx, hy);
  }
  for (const [e, hx, hy] of state.arms) drawArm(x, e, hx, hy, true);
  // Splash follows the broken piece into the tea, not a random decorative effect.
  for (const e of Object.values(state.es)) if (e.fall > .35 && e.fall < .85) {
    const target = Object.values(state.es).find(a => a.kind === "cup");
    if (target) { const k = (e.fall - .35) * 2; x.strokeStyle = `rgba(221,173,103,${1 - k})`; x.lineWidth = 3; x.beginPath(); x.ellipse(target.x * W, target.y * H - target.surface * target.scale, 30 + k * 55, 6 + k * 12, 0, 0, Math.PI * 2); x.stroke(); }
  }
  x.restore();
}
// Export reads every frame back. Keep one CPU raster backend from the first frame
// rather than letting Chrome switch backends after several JPEG readbacks.
document.getElementById("c").getContext("2d", { willReadFrequently: true });
setupKit({
  async load(spec) {
    art = {};
    await Promise.all(Object.entries(spec.world.assets).map(([key, a]) => new Promise((resolve, reject) => {
      const im = new Image(); im.onload = () => { art[key] = im; resolve(); }; im.onerror = () => reject(new Error("Could not load art: " + key)); im.src = a.src;
    })));
    if (spec.world.view === "3d") Director3D.load(spec, art);
  },
  draw(x, t) {
    const { sc, lt, dur } = sceneAt(t); x.shadowColor = "transparent"; x.shadowBlur = 0; x.shadowOffsetX = 0; x.shadowOffsetY = 0;
    x.fillStyle = "#172b2c"; x.fillRect(0, 0, W, H);
    if (S.world.view === "3d") { const view = Director3D.draw(sc, lt, dur, t, DirectorStage.editing); x.drawImage(view.image, 0, 0, W, H); lastProjection = Director3D.bounds(view.es); }
    else drawWorld(x, sc, lt, dur, t);
    const shade = x.createLinearGradient(0, 0, 0, H); shade.addColorStop(0, "rgba(4,14,16,.48)"); shade.addColorStop(.2, "transparent"); shade.addColorStop(.73, "transparent"); shade.addColorStop(1, "rgba(4,14,16,.7)"); x.fillStyle = shade; x.fillRect(0, 0, W, H);
    if (sc.caption) { const fit = fitText(x, sc.caption, 900, 2, 58, 38, FONT_UI, "600"); setFont(x, fit.px, FONT_UI, "600"); x.fillStyle = "#f5e5ca"; x.textAlign = "center"; x.textBaseline = "top"; x.shadowColor = "#000"; x.shadowBlur = 14; fit.lines.forEach((line, j) => x.fillText(line, W / 2, 160 + j * fit.px * 1.25)); x.shadowBlur = 0; }
    if (S.subtitles) drawCaption(x, captionAt(sc, lt), W / 2, 1650, { family: FONT_UI, px: 66, minPx: 46, maxW: 870, fill: "#f7f0e2", active: "#f3c781", stroke: "#152222", strokeW: 8, pop: false, futureAlpha: .65 });
    if (S.brand) { setFont(x, 24, FONT_UI, "600"); x.textAlign = "center"; x.fillStyle = "#b9c9c2"; x.fillText(S.brand, W / 2, 1820); }
    DirectorStage.overlay(x, lastProjection);
  }
});
// Same engine in the panel and on export. Only accept messages from the panel's own origin.
window.directorInspect = t => { window.seek(t); return lastProjection; };
window.directorCamera = () => lastCamera;
window.directorProjection = () => lastProjection;
