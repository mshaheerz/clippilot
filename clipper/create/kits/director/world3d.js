/* Physical film sets, joint hierarchies, two-bone arm IK and movable cameras. */
"use strict";
const Director3D = (() => {
  let renderer, scene, camera, nodes = {}, images = {}, grid, activeSet;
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
    ball(body, [.43, .65, .25], [0, 1.84, 0], e.shirt);
    cylinder(body, .13, .3, [0, 2.46, 0], e.skin);
    const head = joint(body, [0, 2.83, 0]);
    ball(head, [.39, .46, .34], [0, 0, 0], e.skin);
    ball(head, [.40, .22, .35], [0, .31, -.035], e.hair);
    for (const side of [-1, 1]) {
      ball(head, [.075, .13, .065], [side * .38, -.01, 0], e.skin);
      ball(head, [.092, .1, .055], [side * .135, .04, .305], "#fff7e7");
      ball(head, [.042, .055, .025], [side * .135, .035, .353], "#302c29");
      const brow = box(head, [.18, .028, .035], [side * .135, .19, .31], e.hair); brow.rotation.z = side * -.07;
    }
    ball(head, [.075, .085, .07], [0, -.055, .35], e.skin);
    const mouth = ball(head, [.115, .018, .025], [0, -.205, .306], "#502d2c");
    const arms = {};
    for (const [name, side] of [["L", -1], ["R", 1]]) {
      const upper = joint(body, [side * .43, 2.21, 0]);
      ball(upper, [.17, .25, .18], [0, -.1, 0], e.shirt);
      cylinder(upper, .105, .57, [0, -.285, 0], e.skin);
      const lower = joint(upper, [0, -.57, 0]);
      ball(lower, [.115, .115, .115], [0, 0, 0], e.skin);
      cylinder(lower, .085, .55, [0, -.275, 0], e.skin);
      const hand = joint(lower, [0, -.57, 0]); ball(hand, [.11, .145, .075], [0, -.03, 0], e.skin);
      arms[name] = { upper, lower, hand, side };
    }
    const legs = {};
    for (const [name, side] of [["L", -1], ["R", 1]]) {
      const thigh = joint(body, [side * .21, 1.28, 0]); cylinder(thigh, .15, .61, [0, -.305, 0], e.trousers);
      const shin = joint(thigh, [0, -.61, 0]); cylinder(shin, .125, .56, [0, -.28, 0], e.trousers);
      ball(shin, [.17, .11, .28], [0, -.57, .10], "#252b2f"); legs[name] = { thigh, shin };
    }
    root.userData.rig = { body, head, mouth, arms, legs }; return root;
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
    } else if (e.kind === "model") {
      for (const p of e.parts) {
        let geo;
        if (p.shape === "sphere") geo = new THREE.SphereGeometry(.5, 20, 14);
        else if (p.shape === "cylinder") geo = new THREE.CylinderGeometry(.5, .5, 1, 20);
        else if (p.shape === "cone") geo = new THREE.ConeGeometry(.5, 1, 20);
        else if (p.shape === "torus") geo = new THREE.TorusGeometry(.35, .12, 8, 24);
        else geo = new THREE.BoxGeometry(1, 1, 1);
        const m = mesh(geo, p.color, g, p.position, p.size); m.rotation.set(...p.rotation.map(rad));
      }
    } else if (e.asset && images[e.asset]) {
      const texture = new THREE.Texture(images[e.asset]); texture.colorSpace = THREE.SRGBColorSpace; texture.needsUpdate = true;
      const m = new THREE.MeshStandardMaterial({ map: texture, transparent: true, side: THREE.DoubleSide, roughness: 1, alphaTest: .08 });
      mesh(new THREE.PlaneGeometry(1.4, 1.4), m, g, [0, .7, 0]);
    }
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
    const r = g.userData.rig;
    r.body.position.y = Math.sin(t * 1.8) * .012; r.body.rotation.set(0, 0, 0); r.head.rotation.set(0, 0, 0);
    for (const a of Object.values(r.arms)) { a.upper.rotation.set(0, 0, a.side * -.06); a.lower.rotation.set(0, 0, 0); }
    for (const l of Object.values(r.legs)) { l.thigh.rotation.set(0, 0, 0); l.shin.rotation.set(0, 0, 0); }
    if (e.pose === "walk") {
      const stride = Math.sin(t * 9) * .55;
      r.legs.L.thigh.rotation.x = stride; r.legs.R.thigh.rotation.x = -stride;
      r.legs.L.shin.rotation.x = Math.max(0, -stride) * 1.2; r.legs.R.shin.rotation.x = Math.max(0, stride) * 1.2;
      r.arms.L.upper.rotation.x = -stride * .6; r.arms.R.upper.rotation.x = stride * .6;
      r.body.position.y += Math.abs(Math.sin(t * 9)) * .045;
    }
    if (e.pose === "wave") { r.arms.L.upper.rotation.z = -2.3; r.arms.L.lower.rotation.z = -.3 + Math.sin(e.phase * Math.PI * 8) * .35; }
    if (e.pose === "nod") r.head.rotation.x = Math.sin(e.phase * Math.PI * 4) * .18;
    if (e.pose === "dance") { r.body.rotation.z = Math.sin(t * 6) * .12; r.arms.L.upper.rotation.z = -1.3 + Math.sin(t * 6) * .3; r.arms.R.upper.rotation.z = 1.3 + Math.sin(t * 6) * .3; }
    if (e.pose === "sit") { r.body.position.y -= .55; for (const l of Object.values(r.legs)) { l.thigh.rotation.x = -1.3; l.shin.rotation.x = 1.1; } }
    if (e.expression === "curious") r.head.rotation.z = .1;
    if (e.expression === "sad") r.head.rotation.x += .15;
    if (e.expression === "surprised") r.head.rotation.x -= .08;
    r.mouth.scale.y = .018 * (1 + (e.mouthOpen || 0) * 7); r.mouth.scale.x = .115 * (1 - (e.mouthOpen || 0) * .2);
    g.updateMatrixWorld(true);
    const held = Object.values(es).some(p => p.heldBy === e.id);
    let goal;
    if (held) goal = V([.6, 1.8, .65]);
    if (e.reach && es[e.reach] && (!held || e.pose === "pickup" && e.phase < .7)) goal = g.worldToLocal(V(es[e.reach].position).add(V([0, .12, 0])));
    if (e.reachTo) goal = g.worldToLocal(V(e.reachTo));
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
    scene = new THREE.Scene(); scene.background = new THREE.Color("#182c32"); scene.fog = new THREE.Fog("#182c32", 18, 45);
    camera = new THREE.PerspectiveCamera(42, W / H, .08, 100); nodes = {};
    scene.add(new THREE.HemisphereLight("#c0dadd", "#343b37", 1.6));
    const key = new THREE.DirectionalLight("#ffe1ad", 3.1); key.position.set(-4, 8, 6); key.castShadow = true;
    key.shadow.mapSize.set(1024, 1024); Object.assign(key.shadow.camera, { left: -8, right: 8, top: 8, bottom: -8 }); key.shadow.bias = -.001; scene.add(key);
    const rim = new THREE.DirectionalLight("#8cc5d4", 1.8); rim.position.set(4, 5, -5); scene.add(rim);
    const set = spec.world.sets[spec.scenes[0].set];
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
    grid = new THREE.GridHelper(20, 20, "#d7ba7a", "#567478"); grid.position.y = .008; grid.visible = false; scene.add(grid);
    for (const [id, e] of Object.entries(spec.world.entities)) {
      const g = model(e); g.userData.entity = id; scene.add(g); nodes[id] = g;
    }
  }
  function draw(sc, lt, dur, t, stage = false) {
    if(sc.set!==activeSet)load({...S,scenes:[sc]},images);
    const es = DirectorMotion.state(sc, lt, dur);
    for (const [id, g] of Object.entries(nodes)) {
      const e = es[id]; g.visible = !!e; if (!e) continue;
      g.position.copy(V(e.position)); g.scale.setScalar(e.scale); g.rotation.set(rad(e.rotationX||0), rad(e.rotation || 0), 0);
      if(g.userData.lower){g.userData.lower.visible=!e.broken||e.fall<.65;g.userData.lower.position.z=e.broken?e.fall*.8:0;}
      if (e.kind === "actor") animateActor(g, e, es, t);
    }
    scene.updateMatrixWorld(true);
    for (const [id, e] of Object.entries(es)) if (e.heldBy && nodes[e.heldBy]?.userData.rig) {
      const hand = nodes[e.heldBy].userData.rig.arms.R.hand.getWorldPosition(new THREE.Vector3());
      nodes[id].position.lerpVectors(V(e.position), hand, e.attachWeight); nodes[id].rotation.z = -.15;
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
