/* Shared deterministic action state for image puppets and articulated 3D actors. */
"use strict";
// Body poses over time. Angles in degrees; forward / out / bend are positive. Arms are [forward, out, elbow],
// legs are [forward, knee]. lean tips the whole body from the feet, bend is the waist, rise lifts the body in metres.
const POSE_CHANNELS = [["lean", 1], ["twist", 1], ["tilt", 1], ["rise", 1], ["bend", 1], ["head_nod", 1], ["head_turn", 1], ["arm_l", 3], ["arm_r", 3], ["leg_l", 2], ["leg_r", 2]];
const DIRECTOR_MOVES = {
  sit: { hold: true, keys: [{ t: 0, rise: -.55, leg_l: [75, 63], leg_r: [75, 63] }] },
  ride: { hold: true, keys: [{ t: 0, rise: -.55, leg_l: [70, 75], leg_r: [70, 75], arm_l: [45, 0, 35], arm_r: [45, 0, 35] }] },
  kneel: { hold: true, keys: [{ t: 0, rise: -.6, leg_l: [90, 90], leg_r: [0, 90], head_nod: 10 }] },
  bow: { keys: [{ t: 0 }, { t: .4, bend: 50, head_nod: 15 }, { t: .7, bend: 50, head_nod: 15 }, { t: 1 }] },
  jump: { keys: [{ t: 0 }, { t: .2, rise: -.3, bend: 20, leg_l: [45, 85], leg_r: [45, 85], arm_l: [-40, 10, 10], arm_r: [-40, 10, 10] }, { t: .5, rise: 1.1, leg_l: [25, 45], leg_r: [5, 40], arm_l: [60, 110, 10], arm_r: [60, 110, 10] }, { t: .85, rise: -.25, bend: 15, leg_l: [40, 78], leg_r: [40, 78] }, { t: 1 }] },
  fall: { hold: true, keys: [{ t: 0 }, { t: .35, rise: -.3, bend: 20, leg_l: [40, 80], leg_r: [40, 80], arm_l: [30, 50, 20], arm_r: [30, 50, 20] }, { t: .8, lean: 90, rise: .28, arm_l: [150, 25, 25], arm_r: [130, 35, 45] }, { t: 1, lean: 88, rise: .28, arm_l: [150, 25, 25], arm_r: [130, 35, 45], head_turn: 50 }] },
  fight: { loops: 3, keys: [{ t: 0, bend: 10, arm_l: [55, 8, 110], arm_r: [55, 8, 110], leg_l: [20, 20], leg_r: [-18, 15] }, { t: .25, bend: 14, twist: -28, arm_l: [55, 8, 110], arm_r: [92, 0, 5], leg_l: [25, 25], leg_r: [-20, 12] }, { t: .5, bend: 10, arm_l: [55, 8, 110], arm_r: [55, 8, 110], leg_l: [20, 20], leg_r: [-18, 15] }, { t: .75, bend: 14, twist: 28, arm_l: [92, 0, 5], arm_r: [55, 8, 110], leg_l: [25, 25], leg_r: [-20, 12] }, { t: 1, bend: 10, arm_l: [55, 8, 110], arm_r: [55, 8, 110], leg_l: [20, 20], leg_r: [-18, 15] }] },
  swing: { keys: [{ t: 0 }, { t: .35, twist: 30, arm_r: [165, 15, 35], leg_l: [18, 12] }, { t: .55, twist: -30, bend: 22, arm_r: [45, -10, 5], leg_l: [25, 25], leg_r: [-20, 8] }, { t: .75, twist: -25, bend: 18, arm_r: [40, -10, 5], leg_l: [20, 20], leg_r: [-15, 8] }, { t: 1 }] },
  throw: { keys: [{ t: 0 }, { t: .3, twist: 35, arm_r: [-50, 30, 60], leg_l: [20, 10] }, { t: .5, twist: -30, bend: 20, arm_r: [120, 0, 5], leg_l: [25, 20] }, { t: .7, twist: -25, bend: 15, arm_r: [70, 0, 10] }, { t: 1 }] },
  hug: { hold: true, keys: [{ t: 0, bend: 10, head_turn: 20, arm_l: [78, -8, 45], arm_r: [78, -8, 45] }] },
  cheer: { loops: 3, keys: [{ t: 0, arm_l: [10, 130, 25], arm_r: [10, 130, 25] }, { t: .5, rise: .3, head_nod: -15, arm_l: [10, 165, 5], arm_r: [10, 165, 5], leg_l: [10, 25], leg_r: [10, 25] }, { t: 1, arm_l: [10, 130, 25], arm_r: [10, 130, 25] }] },
  cry: { hold: true, loops: 4, keys: [{ t: 0, bend: 18, head_nod: 28, arm_l: [70, -12, 135], arm_r: [70, -12, 135] }, { t: .5, bend: 25, head_nod: 34, rise: -.04, arm_l: [70, -12, 135], arm_r: [70, -12, 135] }, { t: 1, bend: 18, head_nod: 28, arm_l: [70, -12, 135], arm_r: [70, -12, 135] }] },
  climb: { loops: 4, keys: [{ t: 0, arm_l: [165, 5, 10], arm_r: [110, 5, 70], leg_l: [10, 20], leg_r: [80, 100] }, { t: .5, arm_l: [110, 5, 70], arm_r: [165, 5, 10], leg_l: [80, 100], leg_r: [10, 20] }, { t: 1, arm_l: [165, 5, 10], arm_r: [110, 5, 70], leg_l: [10, 20], leg_r: [80, 100] }] },
  swim: { loops: 4, keys: [{ t: 0, lean: 80, rise: .3, head_nod: -35, arm_l: [170, 5, 5], arm_r: [10, 10, 5], leg_l: [15, 10], leg_r: [-15, 10] }, { t: .5, lean: 80, rise: .36, head_nod: -35, arm_l: [10, 10, 5], arm_r: [170, 5, 5], leg_l: [-15, 10], leg_r: [15, 10] }, { t: 1, lean: 80, rise: .3, head_nod: -35, arm_l: [170, 5, 5], arm_r: [10, 10, 5], leg_l: [15, 10], leg_r: [-15, 10] }] },
};
const DirectorMotion = {
  flat(key) { return POSE_CHANNELS.flatMap(([name, n]) => n === 1 ? [key[name] || 0] : Array.from({ length: n }, (_, i) => key[name]?.[i] || 0)); },
  sample(clip, k) {
    const keys = clip.keys || []; if (!keys.length) return null;
    const p = k >= 1 ? 1 : (k * (clip.loops || 1)) % 1;
    let i = keys.findIndex(key => key.t > p); if (i < 0) i = keys.length;
    if (!i) return this.flat(keys[0]); if (i === keys.length) return this.flat(keys[i - 1]);
    const a = this.flat(keys[i - 1]), b = this.flat(keys[i]), f = ease((p - keys[i - 1].t) / Math.max(.001, keys[i].t - keys[i - 1].t));
    return a.map((v, j) => lerp(v, b[j], f));
  },
  named(m) { const out = {}; let i = 0; for (const [name, n] of POSE_CHANNELS) { out[name] = n === 1 ? m[i] : m.slice(i, i + n); i += n; } return out; },
  turnTo(e, angle, w) { const from = e.rotation || 0; e.rotation = from + ((((angle - from) % 360) + 540) % 360 - 180) * w; },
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
      const from = three ? [...e.position] : null;
      if (["move", "walk", "run"].includes(a.type) || a.to && ["jump", "climb", "swim", "perform", "fight"].includes(a.type)) {
        const to = a.to || (target ? (three ? target.position.map((v, i) => i === 0 ? v - 1 : v) : [target.x - .12, target.y, 0]) : three ? [e.position[0] + 1.5, e.position[1], e.position[2]] : [Math.min(.85, e.x + .25), e.y, 0]);
        move(e, to, k);
        if (three && current && k < 1 && ["walk", "run", "jump", "swim"].includes(a.type) && Math.hypot(to[0] - from[0], to[2] - from[2]) > .05)
          this.turnTo(e, Math.atan2(to[0] - from[0], to[2] - from[2]) * 180 / Math.PI, smooth(0, .1, k) * (1 - smooth(.9, 1, k)));
      }
      if (three && target && target !== e && ["hug", "fight", "swing", "throw", "bow", "kneel"].includes(a.type))
        this.turnTo(e, Math.atan2(target.position[0] - e.position[0], target.position[2] - e.position[2]) * 180 / Math.PI, smooth(0, .25, k));
      if (a.type === "ride" && target) e.riding = target.id;
      if (a.type === "throw" && target) {
        target.heldBy = k < .5 ? e.id : "";
        if (k >= .5 && a.to) { const f = (k - .5) * 2, arc = Math.sin(f * Math.PI); target.position && (target.position = target.position.map((v, i) => lerp(i === 1 ? Math.max(v, 1.8) : v, a.to[i], f) + (i === 1 ? arc * 1.2 : 0))); if (!three) { target.x = lerp(target.x, a.to[0], f); target.y = lerp(target.y, a.to[1], f) - arc * .15; } target.spin = (1 - f) * 360; }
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
        // A held body pose (sitting, kneeling, lying) stays while the actor talks, waves or reaches.
        const clip = a.type === "perform" ? a : DIRECTOR_MOVES[a.type];
        if (clip) {
          const to = this.sample(clip, k);
          if (to) {
            const held = e.motion, base = held || to.map(() => 0);
            // A gesture that hardly moves the legs leaves a seated, kneeling or lying actor where they are; riders always stay seated.
            const lower = (_, i) => i === 0 || i === 3 || i >= 13, small = [30, 0, 0, .15], upper = held && a.type !== 'ride' && (e.riding || !clip.keys.some(key => this.flat(key).some((v, i) => lower(v, i) && Math.abs(v) > (small[i] || 5))));
            if (upper) for (let i = 0; i < to.length; i++) if (lower(0, i)) to[i] = base[i];
            const rest = upper ? base : to.map(() => 0), out = clip.hold ? 0 : smooth(.88, 1, k), w = a.at <= .02 && clip.hold && clip.keys.length === 1 ? 1 : smooth(0, .15, k); // already sitting when the shot opens
            e.motion = to.map((v, i) => lerp(lerp(base[i], v, w), rest[i], out)); if (!clip.hold && k >= 1) e.motion = upper ? held : null;
          }
        } else if (e.motion && ["walk", "run", "dance", "stand"].includes(a.type)) { const w = smooth(0, .2, k); e.motion = w < 1 ? e.motion.map(v => v * (1 - w)) : null; }
        e.expression = a.expression || e.expression;
        if (k < 1 || ["talk", "reach", "point"].includes(a.type)) { e.pose = a.type; e.phase = k; }
        if (["reach", "point"].includes(a.type) && target) e.reach = target.id;
        if (a.type === "react") e.tilt = Math.sin(k * Math.PI) * (a.expression === "surprised" ? -.045 : .04);
      }
    };
    const positions = () => Object.fromEntries(Object.values(es).map(e => [e.id, three ? [...e.position] : [e.x, e.y]]));
    const ride = start => { for (const e of Object.values(es)) if (e.riding && es[e.riding]) { const now = es[e.riding], s = start[e.riding]; if (three) e.position = e.position.map((v, i) => v + now.position[i] - s[i]); else { e.x += now.x - s[0]; e.y += now.y - s[1]; } } };
    const previous = S.previous_scenes || S.scenes.slice(0, S.scenes.indexOf(sc));
    for (const prev of previous) { const start = positions(); for (const a of prev.actions || []) apply(a, 1, false); ride(start); for (const e of Object.values(es)) e.riding = ""; }
    for (const [id, p] of Object.entries(sc.placements || {})) if (es[id]) { Object.assign(es[id], p); if (p.position) es[id].position = [...p.position]; if(p.position || p.x!==undefined || p.y!==undefined)es[id].heldBy=""; }
    const start = positions();
    const u = clamp(lt / Math.max(.01, dur));
    for (const a of sc.actions || []) if (u >= a.at) apply(a, clamp((u - a.at) / Math.max(.05, a.until - a.at)), true);
    ride(start);
    for (const e of Object.values(es)) {
      e.mouthOpen = e.kind === "actor" && e.mouth?.enabled && (sc.speaker === e.id || e.pose === "talk") ? this.speech(sc, lt) : 0;
      if (!three && e.heldBy && es[e.heldBy]) { const owner = es[e.heldBy]; e.x = lerp(e.x, owner.x + .16 * owner.scale, e.attachWeight); e.y = lerp(e.y, owner.y - .20 * owner.scale, e.attachWeight); }
    }
    return es;
  }
};
