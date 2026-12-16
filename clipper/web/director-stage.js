/* Live staging, shot-local transforms and undo. No AI call is made while arranging. */
"use strict";
let directorStageReceiver = null;
const directorStageInput=(label,value,change,type="number",step="any")=>directorInput(label,value,change,type,step,true);
window.addEventListener("message", event => { if (directorStageReceiver) directorStageReceiver(event); });
function directorMonitor(film, dirty) {
  let state = S.directorStageState;
  if (!state || state.film !== film) state = S.directorStageState = {film,index:0,edit:true,tool:"move",scope:"shot",entity:"",history:[],future:[],pending:null};
  state.index = Math.min(state.index, film.scenes.length - 1);
  const three = film.world.view === "3d", iframe = h("iframe", {class:"director-preview",title:"Film shot preview",src:"/create-engine/director/index.html"});
  const note = h("div", {class:"note",text:"Preparing the set…"}), fields=h("div",{class:"director-grid"}), cameraFields=h("details",{},h("summary",{text:"Camera placement"}));
  let ready=false, pendingMessage=null, request=0;
  const send = data => { if(ready)iframe.contentWindow.postMessage(data,location.origin); else pendingMessage=data; };
  iframe.onload=()=>{ready=true;if(pendingMessage)send(pendingMessage);};
  const snapshot=()=>JSON.stringify(film);
  const remember=()=>{if(state.pending && state.pending!==snapshot()){state.history.push(state.pending);state.history=state.history.slice(-30);state.future=[];}state.pending=null;undo.disabled=!state.history.length;redo.disabled=!state.future.length;};
  const checkpoint=()=>{state.pending=snapshot();};
  const restore=(from,to)=>{if(!from.length)return;to.push(snapshot());S.cScript=JSON.parse(from.pop());state.film=S.cScript;dirty();renderScript();};
  const undo=h("button",{class:"btn",text:"Undo stage change",disabled:!state.history.length,onclick:()=>restore(state.history,state.future)});
  const redo=h("button",{class:"btn",text:"Redo",disabled:!state.future.length,onclick:()=>restore(state.future,state.history)});
  const sc=()=>film.scenes[state.index];
  const available=()=>Object.entries(film.world.entities).filter(([,e])=>e.set===sc().set).map(([id,e])=>[id,e.name||id]);
  if(!available().some(([id])=>id===state.entity))state.entity=available()[0]?.[0]||"";
  function currentEntity(){const base=film.world.entities[state.entity];return state.scope==="shot"?{...base,...(sc().placements[state.entity]||{})}:base;}
  async function load(index=state.index, edit=state.edit) {
    state.index=index;state.edit=edit;if(!available().some(([id])=>id===state.entity))state.entity=available()[0]?.[0]||"";const turn=++request;controls();
    try {
      const r=await api("/api/create/director/preview",{script:film,lang:cForm().lang});if(turn!==request)return;
      const shot=r.spec.scenes[index];send({type:"director-preview",spec:r.spec,shot:index,at:shot.start,duration:shot.end-shot.start,edit,tool:state.tool,scope:state.scope,entity:state.entity});
      note.textContent=edit?"Drag start positions. Choose Move, Scale, Rotate or Camera. Wheel changes camera zoom.":`Playing shot ${index+1} · silent preview; mouth timing is estimated until speech is generated.`;
    } catch(e){note.textContent=e.message;}
  }
  function update(patch,camera=false){checkpoint();if(camera)Object.assign(sc().camera,patch);else if(state.scope==="world")Object.assign(film.world.entities[state.entity],patch);else sc().placements[state.entity]={...(sc().placements[state.entity]||{}),...patch};dirty();remember();load();}
  function controls(){
    const e=currentEntity();fields.replaceChildren();cameraFields.replaceChildren(h("summary",{text:"Camera placement"}));
    selection.querySelector("select").replaceChildren(...available().map(([id,name])=>h("option",{value:id,text:name})));selection.querySelector("select").value=state.entity; shotPicker.querySelector("select").value=String(state.index);
    if(e){
      if(three)for(const [i,label]of[[0,"X"],[1,"Height"],[2,"Z depth"]])fields.append(directorStageInput(label,e.position?.[i]||0,value=>{const p=[...(currentEntity().position||[0,0,0])];p[i]=value;update({position:p});},"number",".1"));
      else for(const label of["x","y"])fields.append(directorStageInput(label.toUpperCase()+" (0–1)",e[label],value=>update({[label]:value}),"number",".01"));
      fields.append(directorStageInput("Scale",e.scale,value=>update({scale:value}),"number",".05"),directorStageInput(three?"Facing (degrees)":"Rotation (degrees)",e.rotation||0,value=>update({rotation:value}),"number","5"));
    }
    if(three)for(const[i,label]of[[0,"Camera X"],[1,"Camera height"],[2,"Camera Z"]])cameraFields.append(directorStageInput(label,sc().camera.position[i],value=>{const p=[...sc().camera.position];p[i]=value;update({position:p},true);},"number",".1"));
    cameraFields.append(directorStageInput("Camera zoom",sc().camera.zoom,value=>update({zoom:value},true),"number",".1"));
    if(three)cameraFields.append(directorStageInput("Field of view",sc().camera.fov,value=>update({fov:value},true),"number","1"));
  }
  const shotPicker=directorSelect("Shot",film.scenes.map((s,i)=>[String(i),`${i+1}. ${s.caption||s.id}`]),String(state.index),i=>load(Number(i),true));
  const selection=directorSelect("Actor / prop",available(),state.entity,id=>{state.entity=id;state.edit=true;send({type:"director-stage",edit:true,tool:state.tool,scope:state.scope,entity:id});controls();});
  const tools=directorSelect("Tool",[["move","Move object"],["scale","Scale object"],["rotate","Rotate object"],["camera",three?"Orbit camera":"Pan camera"]],state.tool,value=>{state.tool=value;state.edit=true;send({type:"director-stage",edit:true,tool:value,scope:state.scope,entity:state.entity});});
  const scope=directorSelect("Apply placement to",[["shot","This shot"],["world","Whole world"]],state.scope,value=>{state.scope=value;state.edit=true;send({type:"director-stage",edit:true,tool:state.tool,scope:value,entity:state.entity});controls();});
  const scrub=h("input",{type:"range",min:"0",max:"100",value:"0","aria-label":"Shot time",oninput:event=>send({type:"director-seek",fraction:Number(event.target.value)/100})});
  const element=h("section",{class:"director-monitor","aria-label":"Stage editor"},
    h("div",{class:"director-grid"},shotPicker,selection,tools,scope),
    h("div",{class:"seg-row"},h("button",{class:"btn",text:"Play shot",onclick:()=>load(state.index,false)}),h("button",{class:"btn",text:"Arrange shot",onclick:()=>load(state.index,true)}),undo,redo,
      h("button",{class:"btn",text:"Check / repair framing",onclick:run(async()=>{note.textContent="Checking every shot's framing…";const before=snapshot();const r=await api("/api/create/director/inspect",{script:film,lang:cForm().lang});if(before!==snapshot()){toast("The script changed during the check. Run it again to apply repairs.");return;}checkpoint();const byId=Object.fromEntries(r.script.scenes.map(s=>[s.id,s]));for(const s of film.scenes){s.camera=byId[s.id].camera;s.placements=byId[s.id].placements;}dirty();remember();renderScript();toast(r.report.remaining.length?"Some framing problems remain. Run the check again, or adjust the shot by hand.":"Framing checked"+(r.report.fixed_shots.length?`; adjusted ${r.report.fixed_shots.length} shot(s).`:"; no changes needed."));})})),
    iframe,h("label",{class:"director-field"},h("span",{class:"note",text:"Pause / scrub shot"}),scrub),note,fields,cameraFields);
  directorStageReceiver=event=>{
    if(event.origin!==location.origin||event.source!==iframe.contentWindow)return;
    const data=event.data;if(data?.type==="director-begin"){checkpoint();return;}
    if(data?.type==="director-select"){if(film.world.entities[data.entity]){state.entity=data.entity;controls();}return;}
    if(data?.type!=="director-change"||data.shot!==sc().id)return;
    const patch={};for(const key of data.camera?["position","center","zoom"]:["x","y","position","scale","rotation"]){
      const value=data.patch?.[key];if(Array.isArray(value)&&value.every(Number.isFinite))patch[key]=value;
      else if(Number.isFinite(value))patch[key]=value;
    }
    if(data.camera)Object.assign(sc().camera,patch);
    else if(film.world.entities[data.entity]){if(data.scope==="world")Object.assign(film.world.entities[data.entity],patch);else sc().placements[data.entity]={...(sc().placements[data.entity]||{}),...patch};}
    if(data.camera){const row=document.querySelector(`[data-director-shot="${sc().id}"] input[aria-label="Camera zoom"]`);if(row)row.value=sc().camera.zoom;}
    else if(data.scope==="world"){
      const row=document.querySelector(`[data-director-entity="${data.entity}"]`),e=film.world.entities[data.entity];
      if(row&&e){const values={"X":e.position?.[0],"Height":e.position?.[1],"Z depth":e.position?.[2],"X (0–1)":e.x,"Y (0–1)":e.y,"Scale":e.scale,"Rotation":e.rotation};for(const input of row.querySelectorAll("input")){const value=values[input.getAttribute("aria-label")];if(value!==undefined)input.value=value;}}
    }
    dirty();controls();if(data.commit)remember();
  };
  controls();queueMicrotask(()=>load());
  return {element,play:index=>load(index,false),edit:index=>load(index,true)};
}
