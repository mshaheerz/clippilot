/* The editor talks to the export engine; stage guides never enter exported frames. */
"use strict";
const DirectorStage = (() => {
  let editing = false, tool = "move", scope = "shot", index = 0, time = 0, selected = "", drag = null, queue = Promise.resolve();
  const canvas = document.getElementById("c"); canvas.style.touchAction = "none";
  const send = data => { if (location.protocol !== "file:") parent.postMessage(data, location.origin); };
  const point = event => { const r = canvas.getBoundingClientRect(); return {x:(event.clientX-r.left)/r.width,y:(event.clientY-r.top)/r.height}; };
  const redraw = () => { if (S) window.seek(time); };
  const shot = () => S.scenes[index];
  // A short drag near the horizon covers many metres: keep things in front of a room's back wall (z -4.3, 12 wide).
  const limits = () => S.world.sets[shot().set]?.architecture === "room" ? [[-5.6,5.6],[0,20],[-3.9,8]] : [[-20,20],[0,20],[-20,20]];
  const change = (entity, patch, commit = false, camera = false) => {
    if (camera) Object.assign(shot().camera, patch);
    else if (scope === "world") Object.assign(S.world.entities[entity], patch);
    else shot().placements[entity] = {...(shot().placements[entity] || {}), ...patch};
    send({type:"director-change", shot:shot().id, entity, scope, patch, camera, commit}); redraw();
  };
  canvas.addEventListener("pointerdown", event => {
    if (!editing || !S) return;
    const p = point(event), sc = shot();
    let hit = selected;
    if (tool !== "camera") {
      const boxes = window.directorProjection().filter(b => p.x>=b.x && p.x<=b.x+b.w && p.y>=b.y && p.y<=b.y+b.h);
      boxes.sort((a,b)=>a.w*a.h-b.w*b.h); if (boxes.length) hit = boxes[0].id;
      if (!hit || !S.world.entities[hit]) return;
      selected = hit; send({type:"director-select",entity:hit});
    }
    const e = DirectorMotion.state(sc, time-sc.start, sc.end-sc.start)[hit];
    drag = {p, entity:hit, base:e ? JSON.parse(JSON.stringify(e)) : null, camera:JSON.parse(JSON.stringify(sc.camera)), point3:S.world.view==="3d" && e ? Director3D.groundPoint(p.x,p.y,e.position[1]) : null, cam2:window.directorCamera()};
    canvas.setPointerCapture(event.pointerId); send({type:"director-begin"}); event.preventDefault(); redraw();
  });
  canvas.addEventListener("pointermove", event => {
    if (!drag || !editing) return;
    const p = point(event), dx = p.x-drag.p.x, dy = p.y-drag.p.y, base = drag.base;
    if (tool === "camera") {
      if (S.world.view === "3d") {
        const es = DirectorMotion.state(shot(),0,shot().end-shot().start), target = es[drag.camera.target];
        const look = drag.camera.look_at || (target ? [target.position[0],target.position[1]+(target.kind==="actor"?1.7*target.scale:.3),target.position[2]] : [0,1.4,0]);
        const v = drag.camera.position.map((n,i)=>n-look[i]), dist = Math.hypot(...v), yaw = Math.atan2(v[0],v[2])+dx*Math.PI*2, pitch = clamp(Math.asin(v[1]/dist)+dy*Math.PI,-1.2,1.2);
        change("",{position:[look[0]+Math.sin(yaw)*Math.cos(pitch)*dist,look[1]+Math.sin(pitch)*dist,look[2]+Math.cos(yaw)*Math.cos(pitch)*dist]},false,true);
      } else {
        const c = drag.cam2; change("",{center:[clamp(c.cx/W-dx/c.zoom),clamp(c.cy/H-dy/c.zoom)]},false,true);
      }
    } else if (tool === "scale") change(drag.entity,{scale:clamp(base.scale*Math.exp(-dy*3),.1,3)});
    else if (tool === "rotate") change(drag.entity,{rotation:clamp((base.rotation||0)+dx*360,-360,360)});
    else if (S.world.view === "3d") {
      const q = Director3D.groundPoint(p.x,p.y,base.position[1]);
      if (q && drag.point3) change(drag.entity,{position:q.map((n,i)=>clamp(base.position[i]+n-drag.point3[i],...limits()[i]))});
    } else change(drag.entity,{x:clamp(base.x+dx/drag.cam2.zoom),y:clamp(base.y+dy/drag.cam2.zoom)});
  });
  const end = () => { if (drag) { send({type:"director-change",shot:shot().id,entity:drag.entity,scope,patch:{},camera:tool==="camera",commit:true}); drag=null; } };
  canvas.addEventListener("pointerup",end); canvas.addEventListener("pointercancel",end);
  canvas.addEventListener("wheel",event=>{
    if (!editing || !S) return; event.preventDefault(); send({type:"director-begin"});
    change("",{zoom:clamp(shot().camera.zoom*Math.exp(-event.deltaY*.001),S.world.view==="3d"?.35:1,3.8)},true,true);
  },{passive:false});
  async function message(data) {
    if (data.type === "director-preview") {
      cancelAnimationFrame(previewAnimation); editing=!!data.edit; index=data.shot||0; tool=data.tool||"move"; scope=data.scope||"shot"; selected=data.entity||"";
      await window.loadSpec({...data.spec,interactive:true});
      const sc=shot(); time=data.at??sc.start;
      if (editing || data.paused) redraw();
      else { const start=performance.now(),at=time,duration=data.duration||sc.end-sc.start; let last=0;
        const frame=now=>{ if(now-last>60){time=at+((now-start)/1000)%duration;redraw();last=now;} previewAnimation=requestAnimationFrame(frame); };previewAnimation=requestAnimationFrame(frame);
      }
      send({type:"director-ready",shot:sc.id});
    } else if (data.type === "director-stage") { editing=!!data.edit;tool=data.tool||tool;scope=data.scope||scope;selected=data.entity??selected;cancelAnimationFrame(previewAnimation);redraw(); }
    else if (data.type === "director-seek" && S) { cancelAnimationFrame(previewAnimation); time=shot().start+clamp(data.fraction)*(shot().end-shot().start-.001); redraw(); }
  }
  window.addEventListener("message",event=>{
    if(event.origin!==location.origin || event.source!==parent || !event.data?.type?.startsWith("director-"))return;
    queue=queue.then(()=>message(event.data)).catch(e=>send({type:"director-error",message:e.message}));
  });
  return {
    get editing(){return editing;},
    overlay(x, boxes) {
      if(!editing)return; x.save();x.lineWidth=3;x.setLineDash([9,6]);x.strokeStyle="rgba(246,208,127,.45)";x.strokeRect(70,120,W-140,H-330);x.setLineDash([]);
      for(const b of boxes){if(b.id!==selected)continue;x.strokeStyle="#f4c979";x.strokeRect(b.x*W,b.y*H,b.w*W,b.h*H);x.fillStyle="#12292f";x.fillRect(b.x*W,b.y*H-35,Math.max(120,b.id.length*20),35);setFont(x,24,FONT_UI);x.fillStyle="#ffe5b5";x.textAlign="left";x.textBaseline="top";x.fillText(b.id,b.x*W+5,b.y*H-32);}
      x.restore();
    }
  };
})();
