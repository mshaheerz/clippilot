/* Physical film sets, joint hierarchies, two-bone arm IK and movable cameras. */
"use strict";
const Director3D = (() => {
  let renderer, scene, camera, nodes = {}, images = {}, grid, activeSet, weather;
  const V = (a = [0, 0, 0]) => new THREE.Vector3(...a), rad = d => d * Math.PI / 180;
  const material = color => new THREE.MeshStandardMaterial({ color, roughness: .75, metalness: .06 });
  function mesh(geometry, color, parent, pos = [0, 0, 0], scale) {
    const m = new THREE.Mesh(geometry, typeof color === "string" ? material(color) : color); m.position.copy(V(pos));
    if (scale) m.scale.copy(V(scale)); m.castShadow = true; m.receiveShadow = true; parent.add(m); return m;
  }
  function box(parent, size, pos, color) { return mesh(new THREE.BoxGeometry(...size), color, parent, pos); }
  function ball(parent, size, pos, color) { return mesh(new THREE.SphereGeometry(1, 20, 14), color, parent, pos, size); }
  function cylinder(parent, radius, height, pos, color) { return mesh(new THREE.CylinderGeometry(radius, radius, height, 20), color, parent, pos); }
  function joint(parent, pos) { const g = new THREE.Group(); g.position.copy(V(pos)); parent.add(g); return g; }
  function makeActor(e) {
    const root = new THREE.Group(), body = joint(root, [0, 0, 0]);
    // The waist turns around the hips; torso keeps the old body coordinates for arm reach.
    const waist = joint(body, [0, 1.28, 0]), torso = joint(waist, [0, -1.28, 0]);
    ball(torso, [.43, .65, .25], [0, 1.84, 0], e.shirt);
    cylinder(torso, .13, .3, [0, 2.46, 0], e.skin);
    const head = joint(torso, [0, 2.83, 0]), robe = e.outfit === "robe";
    ball(head, [.39, .46, .34], [0, 0, 0], e.skin);
    if (e.hair_style !== "bald") ball(head, [.40, .22, .35], [0, .31, -.035], e.hair);
    if (e.hair_style === "long") { ball(head, [.41, .5, .2], [0, -.05, -.22], e.hair); ball(head, [.3, .45, .12], [0, -.5, -.26], e.hair); }
    if (e.hair_style === "bun") ball(head, [.17, .17, .17], [0, .5, -.2], e.hair);
    if (e.beard) { ball(head, [.27, .24, .14], [0, -.36, .2], e.hair); ball(head, [.16, .035, .05], [0, -.145, .33], e.hair); }
    const gold = "#d8b25a", wear = e.headwear;
    if (wear === "crown") { cylinder(head, .37, .16, [0, .42, 0], gold); for (let i = 0; i < 6; i++) mesh(new THREE.ConeGeometry(.08, .24, 8), gold, head, [Math.sin(i * Math.PI / 3) * .3, .6, Math.cos(i * Math.PI / 3) * .3]); }
    if (wear === "turban") { ball(head, [.46, .24, .42], [0, .34, 0], e.color); ball(head, [.3, .2, .3], [0, .5, 0], e.color); }
    if (wear === "hat") { cylinder(head, .62, .05, [0, .34, 0], e.color); cylinder(head, .34, .34, [0, .5, 0], e.color); }
    if (wear === "helmet") { ball(head, [.44, .36, .41], [0, .25, -.02], "#8d989e"); box(head, [.07, .34, .05], [0, .08, .4], "#8d989e"); }
    if (wear === "hood") ball(head, [.47, .55, .4], [0, .06, -.12], e.color);
    const brows = {}, corners = {};
    for (const side of [-1, 1]) {
      ball(head, [.075, .13, .065], [side * .38, -.01, 0], e.skin);
      ball(head, [.092, .1, .055], [side * .135, .04, .305], "#fff7e7");
      ball(head, [.042, .055, .025], [side * .135, .035, .353], "#302c29");
      const brow = box(head, [.18, .028, .035], [side * .135, .19, .31], e.hair); brow.rotation.z = side * -.07; brows[side] = brow;
      corners[side] = ball(head, [.035, .022, .022], [side * .115, -.205, .305], "#502d2c");
    }
    ball(head, [.075, .085, .07], [0, -.055, .35], e.skin);
    const mouth = ball(head, [.115, .018, .025], [0, -.205, .306], "#502d2c");
    const arms = {};
    for (const [name, side] of [["L", -1], ["R", 1]]) {
      const upper = joint(torso, [side * .43, 2.21, 0]);
      ball(upper, [.17, .25, .18], [0, -.1, 0], e.shirt);
      cylinder(upper, robe ? .13 : .105, .57, [0, -.285, 0], robe ? e.shirt : e.skin);
      const lower = joint(upper, [0, -.57, 0]);
      ball(lower, [.115, .115, .115], [0, 0, 0], e.skin);
      cylinder(lower, .085, .55, [0, -.275, 0], e.skin);
      const hand = joint(lower, [0, -.57, 0]); ball(hand, [.11, .145, .075], [0, -.03, 0], e.skin);
      arms[name] = { upper, lower, hand, side };
    }
    const legs = {}, cloth = robe ? e.shirt : e.trousers;
    const skirt = robe ? mesh(new THREE.CylinderGeometry(.33, .52, 1.25, 20), e.shirt, body, [0, .78, 0]) : null;
    for (const [name, side] of [["L", -1], ["R", 1]]) {
      const thigh = joint(body, [side * .21, 1.28, 0]); cylinder(thigh, .15, .61, [0, -.305, 0], cloth);
      const shin = joint(thigh, [0, -.61, 0]); cylinder(shin, .125, .56, [0, -.28, 0], cloth);
      ball(shin, [.17, .11, .28], [0, -.57, .10], "#252b2f"); legs[name] = { thigh, shin };
    }
    root.userData.rig = { body, waist, torso, head, mouth, brows, corners, arms, legs, skirt }; return root;
  }
  function model(e) {
    if (e.kind === "actor") return makeActor(e);
    const g = new THREE.Group(), color = e.color;
    if (e.kind === "table") {
      box(g, [3.3, .18, 1.65], [0, 1.18, 0], color);
      for (const x of [-1.3, 1.3]) for (const z of [-.57, .57]) cylinder(g, .075, 1.12, [x, .56, z], "#37494a");
    } else if (e.kind === "cup") {
      mesh(new THREE.CylinderGeometry(.25, .21, .4, 28, 1, true), color, g, [0, .2, 0]);
      cylinder(g, .23, .025, [0, .365, 0], "#aa683b");
      const handle = mesh(new THREE.TorusGeometry(.15, .035, 8, 24), color, g, [.28, .22, 0]); handle.rotation.y = Math.PI / 2;
    } else if (e.kind === "biscuit") {
      const upper=joint(g,[0,0,0]),lower=joint(g,[0,0,0]);
      box(upper,[.35,.065,.25],[0,.035,-.125],color);box(lower,[.35,.065,.25],[0,.035,.125],color);
      for (const x of [-.09, .09]) for (const z of [-.15, -.05, .15]) cylinder(z<0?upper:lower, .012, .003, [x, .069, z], "#8c5d36");g.userData.lower=lower;
    } else if (e.kind === "tin") {
      cylinder(g, .3, .65, [0, .325, 0], color); cylinder(g, .32, .06, [0, .68, 0], "#c6a66b");
    } else if (e.kind === "plant") {
      mesh(new THREE.CylinderGeometry(.28, .21, .45, 20), "#b56f4d", g, [0, .225, 0]);
      for (let i = 0; i < 7; i++) {
        const angle = i * 2.4, leaf = ball(g, [.13, .55, .05], [Math.sin(angle) * .28, .85 + i * .04, Math.cos(angle) * .28], color);
        leaf.rotation.z = Math.sin(angle) * .65; leaf.rotation.y = angle;
      }
    } else if (e.kind === "model" || DirectorProps[e.kind]) {
      const parts = e.kind === "model" ? e.parts : DirectorProps[e.kind].map(([shape, size, position, rotation, c]) => ({ shape, size, position, rotation, color: c === "$" ? color : c }));
      for (const p of parts) {
        let geo;
        if (p.shape === "sphere") geo = new THREE.SphereGeometry(.5, 20, 14);
        else if (p.shape === "cylinder") geo = new THREE.CylinderGeometry(.5, .5, 1, 20);
        else if (p.shape === "cone") geo = new THREE.ConeGeometry(.5, 1, 20);
        else if (p.shape === "torus") geo = new THREE.TorusGeometry(.35, .12, 8, 24);
        else geo = new THREE.BoxGeometry(1, 1, 1);
        const glow = p.color.startsWith("glow:");
        const m = mesh(geo, glow ? new THREE.MeshBasicMaterial({ color: p.color.slice(5) }) : p.color, g, p.position, p.size); if (glow) { m.castShadow = false; (g.userData.glow ||= []).push(m); } m.rotation.set(...p.rotation.map(rad));
      }
    } else if (e.asset && images[e.asset]) {
      const texture = new THREE.Texture(images[e.asset]); texture.colorSpace = THREE.SRGBColorSpace; texture.needsUpdate = true;
      const m = new THREE.MeshStandardMaterial({ map: texture, transparent: true, side: THREE.DoubleSide, roughness: 1, alphaTest: .08 });
      mesh(new THREE.PlaneGeometry(1.4, 1.4), m, g, [0, .7, 0]);
    }
    if (g.userData.glow) { const top = g.userData.glow[0].position, l = new THREE.PointLight("#ffb066", 14, 9); l.position.set(top.x, top.y + .5, top.z + .3); g.add(l); g.userData.lamp = l; }
    return g;
  }
  function armIK(rig, name, goal) {
    const a = rig.arms[name], shoulder = a.upper.position.clone(), delta = goal.clone().sub(shoulder);
    const distance = clamp(delta.length(), .08, 1.10), direction = delta.normalize();
    const pole = new THREE.Vector3(a.side, 0, .4); pole.addScaledVector(direction, -pole.dot(direction)).normalize();
    const along = distance / 2, bend = Math.sqrt(Math.max(0, .57 ** 2 - along ** 2));
    const elbow = shoulder.clone().addScaledVector(direction, along).addScaledVector(pole, bend);
    const end = shoulder.clone().addScaledVector(direction, distance), down = new THREE.Vector3(0, -1, 0);
    a.upper.quaternion.setFromUnitVectors(down, elbow.clone().sub(shoulder).normalize());
    const lowerQ = new THREE.Quaternion().setFromUnitVectors(down, end.sub(elbow).normalize());
    a.lower.quaternion.copy(a.upper.quaternion).invert().multiply(lowerQ);
  }
  function animateActor(g, e, es, t) {
    const r = g.userData.rig, m = e.motion ? DirectorMotion.named(e.motion) : null, old = e.age === "elder";
    r.body.position.y = Math.sin(t * 1.8) * .012; r.body.rotation.set(0, 0, 0); r.waist.rotation.set(old ? .16 : 0, 0, 0); r.head.rotation.set(0, 0, 0);
    for (const a of Object.values(r.arms)) { a.upper.rotation.set(0, 0, a.side * -.06); a.lower.rotation.set(0, 0, 0); }
    for (const l of Object.values(r.legs)) { l.thigh.rotation.set(0, 0, 0); l.shin.rotation.set(0, 0, 0); }
    if (e.pose === "walk" || e.pose === "run") {
      const run = e.pose === "run", pace = run ? 14 : old ? 5.5 : 9, stride = Math.sin(t * pace) * (run ? .95 : old ? .3 : .55);
      if (run) { r.waist.rotation.x += .22; r.arms.L.lower.rotation.x = r.arms.R.lower.rotation.x = -1.4; }
      r.legs.L.thigh.rotation.x = stride; r.legs.R.thigh.rotation.x = -stride;
      r.legs.L.shin.rotation.x = Math.max(0, -stride) * 1.2; r.legs.R.shin.rotation.x = Math.max(0, stride) * 1.2;
      r.arms.L.upper.rotation.x = -stride * .6; r.arms.R.upper.rotation.x = stride * .6;
      r.body.position.y += Math.abs(Math.sin(t * pace)) * (run ? .13 : .045);
    }
    if (e.pose === "wave") { r.arms.L.upper.rotation.z = -2.3; r.arms.L.lower.rotation.z = -.3 + Math.sin(e.phase * Math.PI * 8) * .35; }
    if (e.pose === "nod") r.head.rotation.x = Math.sin(e.phase * Math.PI * 4) * .18;
    if (e.pose === "dance") { r.body.rotation.z = Math.sin(t * 6) * .12; r.arms.L.upper.rotation.z = -1.3 + Math.sin(t * 6) * .3; r.arms.R.upper.rotation.z = 1.3 + Math.sin(t * 6) * .3; }
    if (m) {
      r.body.rotation.x += rad(m.lean); r.body.rotation.z += rad(m.tilt); r.body.position.y += m.rise;
      r.waist.rotation.x += rad(m.bend); r.waist.rotation.y += rad(m.twist); r.head.rotation.x += rad(m.head_nod); r.head.rotation.y += rad(m.head_turn);
      for (const [a, v] of [[r.arms.L, m.arm_l], [r.arms.R, m.arm_r]]) { a.upper.rotation.x -= rad(v[0]); a.upper.rotation.z += a.side * rad(v[1]); a.lower.rotation.x -= rad(v[2]); }
      for (const [l, v] of [[r.legs.L, m.leg_l], [r.legs.R, m.leg_r]]) { l.thigh.rotation.x -= rad(v[0]); l.shin.rotation.x += rad(v[1]); }
    }
    if (r.skirt) { const swing = Math.max(Math.abs(r.legs.L.thigh.rotation.x), Math.abs(r.legs.R.thigh.rotation.x)); r.skirt.visible = swing < .7; r.skirt.scale.z = 1 + swing * .6; }
    const mood = { happy: [.03, .12, .04], sad: [.02, .28, -.035], angry: [-.05, -.4, -.025], surprised: [.07, 0, 0] }[e.expression] || [0, .07, 0];
    for (const side of [-1, 1]) { r.brows[side].position.y = .19 + mood[0]; r.brows[side].rotation.z = -side * mood[1]; r.corners[side].position.y = -.205 + mood[2]; }
    if (e.expression === "curious") r.head.rotation.z = .1;
    if (e.expression === "sad") r.head.rotation.x += .15;
    if (e.expression === "surprised") r.head.rotation.x -= .08;
    r.mouth.scale.y = .018 * (1 + (e.mouthOpen || 0) * 7); r.mouth.scale.x = .115 * (1 - (e.mouthOpen || 0) * .2);
    g.updateMatrixWorld(true);
    const held = Object.values(es).some(p => p.heldBy === e.id);
    // Bend down for things below the waist.
    const low = e.reachTo || e.reach && es[e.reach]?.position;
    if (low && ["pickup", "place"].includes(e.pose) && low[1] - e.position[1] < 1.1 * e.scale && !m) {
      const dip = Math.sin(clamp(e.phase) * Math.PI); r.waist.rotation.x += dip * .95; r.body.position.y -= dip * .42;
      for (const l of Object.values(r.legs)) { l.thigh.rotation.x -= dip * .75; l.shin.rotation.x += dip * 1.35; }
      g.updateMatrixWorld(true);
    }
    const armBusy = m && Math.abs(m.arm_r[0]) + Math.abs(m.arm_r[1]) > 12; e.armBusy = armBusy;
    let goal;
    if (held && !armBusy) goal = V([.6, 1.8, .65]);
    if (e.reach && es[e.reach] && (!held || e.pose === "pickup" && e.phase < .7)) goal = r.torso.worldToLocal(V(es[e.reach].position).add(V([0, .12, 0])));
    if (e.reachTo) goal = r.torso.worldToLocal(V(e.reachTo));
    if (goal) armIK(r, "R", goal);
  }
  function load(spec, art) {
    images = art;
    if (!renderer) {
      renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true, alpha: false });
      renderer.outputColorSpace = THREE.SRGBColorSpace; renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    }
    if (scene) scene.traverse(o => { o.geometry?.dispose(); const ms = Array.isArray(o.material) ? o.material : [o.material]; for (const m of ms) { m?.map?.dispose(); m?.dispose(); } });
    renderer.setSize(spec.interactive ? 540 : W, spec.interactive ? 960 : H, false);
    const set = spec.world.sets[spec.scenes[0].set], sky = set.sky || "#182c32", power = set.sun_power ?? 1;
    scene = new THREE.Scene(); scene.background = new THREE.Color(sky); scene.fog = new THREE.Fog(sky, 18, 45);
    camera = new THREE.PerspectiveCamera(42, W / H, .08, 100); nodes = {};
    scene.add(new THREE.HemisphereLight("#c0dadd", "#343b37", 1.6 * (.35 + .65 * power)));
    const key = new THREE.DirectionalLight(set.sun || "#ffe1ad", 3.1 * power); key.position.set(-4, 8, 6); key.castShadow = true;
    key.shadow.mapSize.set(1024, 1024); Object.assign(key.shadow.camera, { left: -8, right: 8, top: 8, bottom: -8 }); key.shadow.bias = -.001; scene.add(key);
    const rim = new THREE.DirectionalLight("#8cc5d4", 1.8); rim.position.set(4, 5, -5); scene.add(rim);
    activeSet=spec.scenes[0].set;
    const floor = mesh(new THREE.PlaneGeometry(80, 80), set.floor, scene); floor.rotation.x = -Math.PI / 2; floor.castShadow = false;
    if (set.architecture === "room") {
      box(scene, [12, 6, .2], [0, 3, -4.3], set.wall);
      for (const px of [-4.5, -1.5, 1.5, 4.5]) { box(scene, [.04, 3.5, .1], [px, 2.1, -4.15], "#b09161"); }
      box(scene, [12, .08, .08], [0, .4, -4.1], "#b09161");
      if (set.background && art[set.background]) {
        const texture = new THREE.Texture(art[set.background]); texture.colorSpace = THREE.SRGBColorSpace; texture.needsUpdate = true;
        mesh(new THREE.PlaneGeometry(2.1, 3.7), new THREE.MeshStandardMaterial({ map: texture, roughness: 1 }), scene, [0, 2.5, -4.16]);
      } else {
        for (let i = 0; i < 3; i++) { const glow = new THREE.PointLight("#ffcb80", 8, 8); glow.position.set((i - 1) * 3.5, 4.1, -3.6); scene.add(glow); ball(scene, [.13, .13, .13], [glow.position.x, 4.1, -3.8], new THREE.MeshBasicMaterial({color:"#ffdf9e"})); }
      }
    }
    if (set.architecture === "courtyard") for (let i = 0; i < 7; i++) { const plant = model({kind:"plant",color:"#4b795b"}); plant.position.set((i - 3) * 1.6, 0, -3); plant.scale.setScalar(1.8); scene.add(plant); }
    weather = null;
    if (set.weather === "rain" || set.weather === "snow") {
      const rain = set.weather === "rain", m = rain ? new THREE.LineBasicMaterial({ color: "#b9d5d8", transparent: true, opacity: .45 }) : new THREE.PointsMaterial({ color: "#ffffff", size: .09 });
      const n = rain ? 500 : 420, geo = new THREE.BufferGeometry(); geo.setAttribute("position", new THREE.BufferAttribute(new Float32Array(n * (rain ? 6 : 3)), 3));
      weather = rain ? new THREE.LineSegments(geo, m) : new THREE.Points(geo, m); weather.frustumCulled = false; weather.userData = { rain, n }; scene.add(weather);
    }
    grid = new THREE.GridHelper(20, 20, "#d7ba7a", "#567478"); grid.position.y = .008; grid.visible = false; scene.add(grid);
    for (const [id, e] of Object.entries(spec.world.entities)) {
      const g = model(e); g.userData.entity = id; scene.add(g); nodes[id] = g;
    }
  }
  function fallWeather(t) {
    if (!weather) return;
    const { rain, n } = weather.userData, p = weather.geometry.attributes.position.array, speed = rain ? 9 : 1.1;
    for (let i = 0; i < n; i++) {
      const x = (i * 7.13) % 18 - 9 + (rain ? 0 : Math.sin(t + i) * .3), z = (i * 3.71) % 14 - 6, y = 9 - (i * 1.37 + t * speed) % 9;
      if (rain) p.set([x, y, z, x - .03, y + .4, z], i * 6); else p.set([x, y, z], i * 3);
    }
    weather.geometry.attributes.position.needsUpdate = true;
  }
  function draw(sc, lt, dur, t, stage = false) {
    if(sc.set!==activeSet)load({...S,scenes:[sc]},images);
    const es = DirectorMotion.state(sc, lt, dur);
    for (const [id, g] of Object.entries(nodes)) {
      const e = es[id]; g.visible = !!e; if (!e) continue;
      g.position.copy(V(e.position)); g.scale.setScalar(e.scale); g.rotation.set(rad(e.rotationX||0), rad(e.rotation || 0), rad(e.spin || 0));
      if (g.userData.glow && (e.kind === "fire" || e.kind === "torch")) { const f = 1 + Math.sin(t * 11) * .09 + Math.sin(t * 17 + 1) * .06; for (const m of g.userData.glow) { m.userData.h ??= m.scale.y; m.scale.y = m.userData.h * f; } g.userData.lamp.intensity = 14 * f; }
      if(g.userData.lower){g.userData.lower.visible=!e.broken||e.fall<.65;g.userData.lower.position.z=e.broken?e.fall*.8:0;}
      if (e.kind === "actor") animateActor(g, e, es, t);
    }
    fallWeather(t); scene.updateMatrixWorld(true);
    for (const [id, e] of Object.entries(es)) if (e.heldBy && nodes[e.heldBy]?.userData.rig) {
      const hand = nodes[e.heldBy].userData.rig.arms.R.hand.getWorldPosition(new THREE.Vector3());
      nodes[id].position.lerpVectors(V(e.position), hand, e.attachWeight); nodes[id].rotation.z = -.15;
      // While the arm swings, the object follows the hand instead of staying upright.
      if (es[e.heldBy].armBusy) nodes[id].quaternion.copy(nodes[e.heldBy].userData.rig.arms.R.hand.getWorldQuaternion(new THREE.Quaternion())).multiply(new THREE.Quaternion().setFromAxisAngle(V([1, 0, 0]), Math.PI / 2));
    }
    const cam = sc.camera, target = es[cam.target], u = clamp(lt / dur);
    const look = cam.look_at ? V(cam.look_at) : target ? V(target.position).add(V([0, target.kind === "actor" ? 1.7 * target.scale : .3, 0])) : V([0, 1.4, 0]);
    let pos = V(cam.position || [7, 5, 11]), zoom = cam.zoom;
    if (cam.move === "push") zoom *= lerp(1, 1.12, ease(u)); if (cam.move === "pull") zoom *= lerp(1.12, 1, ease(u));
    if (cam.move === "orbit") pos.sub(look).applyAxisAngle(V([0, 1, 0]), lerp(-.18, .18, ease(u))).add(look);
    if (cam.move === "pan") look.x += lerp(-.35, .35, ease(u));
    camera.position.copy(pos.sub(look).divideScalar(zoom).add(look)); camera.fov = cam.fov || 42; camera.lookAt(look); camera.updateProjectionMatrix(); camera.updateMatrixWorld(true);
    grid.visible = stage; renderer.render(scene, camera);
    return { es, image: renderer.domElement };
  }
  function bounds(es) {
    const out = [];
    for (const [id, e] of Object.entries(es)) {
      const g = nodes[id]; if (!g || !g.visible) continue;
      const b = new THREE.Box3().setFromObject(g), points = [];
      for (const x of [b.min.x, b.max.x]) for (const y of [b.min.y, b.max.y]) for (const z of [b.min.z, b.max.z]) points.push(V([x, y, z]).project(camera));
      out.push({id, kind:e.kind, position:e.position, x:(Math.min(...points.map(p=>p.x))+1)/2, y:(1-Math.max(...points.map(p=>p.y)))/2,
        w:(Math.max(...points.map(p=>p.x))-Math.min(...points.map(p=>p.x)))/2, h:(Math.max(...points.map(p=>p.y))-Math.min(...points.map(p=>p.y)))/2,
        behind:points.every(p=>p.z>1 || p.z< -1)});
    }
    return out;
  }
  function groundPoint(x, y, height = 0) {
    const ray = new THREE.Raycaster(); ray.setFromCamera(new THREE.Vector2(x * 2 - 1, 1 - y * 2), camera);
    const point = new THREE.Vector3(); return ray.ray.intersectPlane(new THREE.Plane(V([0, 1, 0]), -height), point) ? point.toArray() : null;
  }
  return { load, draw, bounds, groundPoint };
})();
