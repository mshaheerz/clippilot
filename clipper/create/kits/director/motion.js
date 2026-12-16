/* Shared deterministic action state for image puppets and articulated 3D actors. */
"use strict";
const DirectorMotion = {
  speech(sc, lt) {
    const env = sc.envelope;
    if (env && env.values && env.values.length) { const f = Math.max(0, lt * env.hz), i = Math.floor(f); return lerp(env.values[i] || 0, env.values[i + 1] || 0, f - i); }
    if (lt < 0 || lt > (sc.speech_end || 0)) return 0;
    const words = sc.words || [], active = words.findIndex((w, i) => lt >= w.t && (i === words.length - 1 || lt < words[i + 1].t));
    return active < 0 ? 0 : Math.max(0, Math.sin((lt - words[active].t) * 22)) * .7;
  },
  state(sc, lt, dur) {
    const es = {}, three = S.world.view === "3d";
    for (const [id, entity] of Object.entries(S.world.entities)) if (entity.set === sc.set) {
      const e = { ...entity, id, expression: "neutral", pose: "idle", phase: 0, broken: false, fall: 0, heldBy: "", attachWeight: 1 };
      if (e.position) e.position = [...e.position]; es[id] = e;
    }
    const move = (e, to, k) => { if (three) e.position = e.position.map((v, i) => lerp(v, to[i], ease(k))); else { e.x = lerp(e.x, to[0], ease(k)); e.y = lerp(e.y, to[1], ease(k)); } };
    const apply = (a, k, current) => {
      const e = es[a.entity], target = es[a.target]; if (!e) return;
      if (a.type === "break") e.broken = k > .25;
      if (["move", "walk"].includes(a.type)) {
        const to = a.to || (target ? (three ? target.position.map((v, i) => i === 0 ? v - 1 : v) : [target.x - .12, target.y, 0]) : three ? [e.position[0] + 1.5, e.position[1], e.position[2]] : [Math.min(.85, e.x + .25), e.y, 0]);
        move(e, to, k);
      }
      if (a.type === "turn") e.rotation = lerp(e.rotation || 0, a.angle || 0, ease(k));
      if (three && a.type === "dip" && target) {
        const biscuit=Object.values(es).find(p=>p.kind==="biscuit");
        if(biscuit){const down=smooth(0,.4,k)-smooth(.65,1,k)*.5;biscuit.position=[target.position[0],target.position[1]+.36*target.scale+(.55-down*.5)*biscuit.scale,target.position[2]];biscuit.rotationX=90;biscuit.heldBy="";e.reachTo=[...biscuit.position];}
      }
      if(three && a.type==="break" && target){
        e.position=[target.position[0],target.position[1]+.36*target.scale+.35*e.scale,target.position[2]];e.rotationX=90;e.fall=k>.25?(k-.25)/.75:0;
        const actor=Object.values(es).filter(p=>p.kind==="actor").sort((a,b)=>Math.hypot(a.position[0]-e.position[0],a.position[2]-e.position[2])-Math.hypot(b.position[0]-e.position[0],b.position[2]-e.position[2]))[0];if(actor)actor.reachTo=[...e.position];
      }
      if (a.type === "pickup" && target) { target.heldBy = k > .55 ? e.id : ""; target.attachWeight = smooth(.55, .8, k); if (current) e.reach = target.id; }
      if (a.type === "place" && target) { target.heldBy = k < .7 ? e.id : ""; if (a.to && k >= .7) move(target, a.to, smooth(.7, 1, k)); if (current) e.reachTo = a.to; }
      if (current) {
        e.expression = a.expression || e.expression;
        if (k < 1 || ["sit", "talk", "reach", "point"].includes(a.type)) { e.pose = a.type; e.phase = k; }
        if (["reach", "point"].includes(a.type) && target) e.reach = target.id;
        if (a.type === "react") e.tilt = Math.sin(k * Math.PI) * (a.expression === "surprised" ? -.045 : .04);
      }
    };
    const previous = S.previous_scenes || S.scenes.slice(0, S.scenes.indexOf(sc));
    for (const prev of previous) for (const a of prev.actions || []) apply(a, 1, false);
    for (const [id, p] of Object.entries(sc.placements || {})) if (es[id]) { Object.assign(es[id], p); if (p.position) es[id].position = [...p.position]; if(p.position || p.x!==undefined || p.y!==undefined)es[id].heldBy=""; }
    const u = clamp(lt / Math.max(.01, dur));
    for (const a of sc.actions || []) if (u >= a.at) apply(a, clamp((u - a.at) / Math.max(.05, a.until - a.at)), true);
    for (const e of Object.values(es)) {
      e.mouthOpen = e.kind === "actor" && e.mouth?.enabled && (sc.speaker === e.id || e.pose === "talk") ? this.speech(sc, lt) : 0;
      if (!three && e.heldBy && es[e.heldBy]) { const owner = es[e.heldBy]; e.x = lerp(e.x, owner.x + .16 * owner.scale, e.attachWeight); e.y = lerp(e.y, owner.y - .20 * owner.scale, e.attachWeight); }
    }
    return es;
  }
};
