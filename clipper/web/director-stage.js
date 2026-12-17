/* Live staging, shot-local transforms and undo. No AI call is made while arranging. */
"use strict";
let directorStageReceiver = null;
const directorStageInput=(label,value,change,type="number",step="any")=>directorInput(label,value,change,type,step,true);
window.addEventListener("message", event => { if (directorStageReceiver) directorStageReceiver(event); });
function directorMonitor(film, dirty, onshot) {
  let state = S.directorStageState;
  if (!state || state.film !== film) state = S.directorStageState = {film,index:0,edit:true,tool:"move",scope:"shot",entity:"",history:[],future:[],pending:null,thumbs:{}};
  state.index = Math.min(state.index, film.scenes.length - 1);
  const three = film.world.view === "3d", iframe = h("iframe", {class:"director-preview",title:"Film shot preview",src:"/create-engine/director/index.html"});
  const note = h("div", {class:"note",text:"Preparing the set…"}), fields=h("div",{class:"director-grid"}), cameraFields=h("div",{class:"director-grid"});
  let ready=false, pendingMessage=null, request=0;
  const send = data => { if(ready)iframe.contentWindow.postMessage(data,location.origin); else pendingMessage=data; };
  iframe.onload=()=>{ready=true;if(pendingMessage)send(pendingMessage);};
  let filmTimer=0;
  async function playFilm(i){const seconds=await load(i,false);if(seconds&&iframe.isConnected)filmTimer=setTimeout(()=>{if(!iframe.isConnected)return;if(i+1<film.scenes.length)playFilm(i+1);else load(0,true);},seconds*1000+250);}
  // the strip of shots; a shot's picture is taken from the stage once it has been drawn there
  const stripBox=h("div",{class:"director-strip",role:"group","aria-label":"Shots"});
  function strip(){const at=stripBox.scrollLeft;stripBox.replaceChildren(...film.scenes.map((s,i)=>h("button",{type:"button",class:"director-thumb"+(i===state.index?" on":""),"aria-pressed":String(i===state.index),onclick:()=>load(i,true)},
    state.thumbs[s.id]?h("img",{src:state.thumbs[s.id],alt:""}):h("span",{class:"blank",text:i+1}),h("span",{text:`${i+1}. ${s.caption||"Shot"}`}))),
    h("button",{type:"button",class:"director-thumb add",text:"+ Add shot",onclick:()=>api_.onadd&&api_.onadd()}));stripBox.scrollLeft=at;}
  function photo(id,from=iframe){const c=from.contentDocument?.getElementById("c");if(!c||from===iframe&&!state.edit)return;try{const t=h("canvas",{width:108,height:192});t.getContext("2d").drawImage(c,0,0,108,192);state.thumbs[id]=t.toDataURL("image/jpeg",.8);strip();}catch(e){/* keep the number */}}
  function fillThumbs(spec){ // first opening: a hidden stage draws the other shots once, for the strip
    const todo=film.scenes.map((s,i)=>[s.id,i]).filter(([id])=>!state.thumbs[id]);if(state.filled||todo.length<2)return;state.filled=true;
    const f=h("iframe",{class:"director-hidden",tabindex:"-1","aria-hidden":"true",src:"/create-engine/director/index.html"});
    const done=()=>{window.removeEventListener("message",got);f.remove();};
    const next=()=>{const job=todo[0];if(!job||!element.isConnected)return done();const shot=spec.scenes[job[1]];f.contentWindow.postMessage({type:"director-preview",spec,shot:job[1],at:(shot.start+shot.end)/2,paused:true},location.origin);};
    const got=e=>{if(e.source!==f.contentWindow)return;if(e.data?.type==="director-error")return done();if(e.data?.type!=="director-ready")return;photo(todo.shift()[0],f);next();};
    window.addEventListener("message",got);f.onload=next;element.append(f);
  }
  const snapshot=()=>JSON.stringify(film);
  const remember=()=>{if(state.pending && state.pending!==snapshot()){state.history.push(state.pending);state.history=state.history.slice(-30);state.future=[];}state.pending=null;undo.disabled=!state.history.length;redo.disabled=!state.future.length;};
  const checkpoint=()=>{state.pending=snapshot();};
  const restore=(from,to)=>{if(!from.length)return;to.push(snapshot());S.cScript=JSON.parse(from.pop());state.film=S.cScript;dirty();renderScript();};
  const undo=h("button",{class:"btn",text:"Undo",disabled:!state.history.length,onclick:()=>restore(state.history,state.future)});
  const redo=h("button",{class:"btn",text:"Redo",disabled:!state.future.length,onclick:()=>restore(state.future,state.history)});
  const sc=()=>film.scenes[state.index];
  const available=()=>Object.entries(film.world.entities).filter(([,e])=>e.set===sc().set).map(([id,e])=>[id,e.name||id]);
  if(!available().some(([id])=>id===state.entity))state.entity=available()[0]?.[0]||"";
  function currentEntity(){const base=film.world.entities[state.entity];return state.scope==="shot"?{...base,...(sc().placements[state.entity]||{})}:base;}
  async function load(index=state.index, edit=state.edit) {
    clearTimeout(filmTimer);const other=state.index!==index;state.index=index;state.edit=edit;scrub.value=0;strip();if(other&&onshot)onshot();if(!available().some(([id])=>id===state.entity))state.entity=available()[0]?.[0]||"";const turn=++request;controls();
    try {
      const r=await api("/api/create/director/preview",{script:film,lang:cForm().lang});if(turn!==request)return null;
      const shot=r.spec.scenes[index];send({type:"director-preview",spec:r.spec,shot:index,at:shot.start,duration:shot.end-shot.start,edit,tool:state.tool,scope:state.scope,entity:state.entity});
      note.textContent=edit?"Drag start positions. Choose Move, Scale, Rotate or Camera. Wheel changes camera zoom.":`Playing shot ${index+1} · silent preview; mouth timing is estimated until speech is generated.`;
      fillThumbs(r.spec);return shot.end-shot.start;
    } catch(e){note.textContent=e.message;return null;}
  }
  function update(patch,camera=false){checkpoint();if(camera)Object.assign(sc().camera,patch);else if(state.scope==="world")Object.assign(film.world.entities[state.entity],patch);else sc().placements[state.entity]={...(sc().placements[state.entity]||{}),...patch};dirty();remember();load();}
  function controls(){
    const e=currentEntity();fields.replaceChildren();cameraFields.replaceChildren();
    selection.querySelector("select").replaceChildren(...available().map(([id,name])=>h("option",{value:id,text:name})));selection.querySelector("select").value=state.entity; 
    if(e){
      if(three)for(const [i,label]of[[0,"X"],[1,"Height"],[2,"Z depth"]])fields.append(directorStageInput(label,e.position?.[i]||0,value=>{const p=[...(currentEntity().position||[0,0,0])];p[i]=value;update({position:p});},"number",".1"));
      else for(const label of["x","y"])fields.append(directorStageInput(label.toUpperCase()+" (0–1)",e[label],value=>update({[label]:value}),"number",".01"));
      fields.append(directorStageInput("Scale",e.scale,value=>update({scale:value}),"number",".05"),directorStageInput(three?"Facing (degrees)":"Rotation (degrees)",e.rotation||0,value=>update({rotation:value}),"number","5"));
    }
    if(three)for(const[i,label]of[[0,"Camera X"],[1,"Camera height"],[2,"Camera Z"]])cameraFields.append(directorStageInput(label,sc().camera.position[i],value=>{const p=[...sc().camera.position];p[i]=value;update({position:p},true);},"number",".1"));
    cameraFields.append(directorStageInput("Camera zoom",sc().camera.zoom,value=>update({zoom:value},true),"number",".1"));
    if(three)cameraFields.append(directorStageInput("Field of view",sc().camera.fov,value=>update({fov:value},true),"number","1"));
  }
  const selection=directorSelect("Actor / prop",available(),state.entity,id=>{state.entity=id;state.edit=true;send({type:"director-stage",edit:true,tool:state.tool,scope:state.scope,entity:id});controls();});
  const tools=h("div",{class:"director-toolbar",role:"radiogroup","aria-label":"Stage tool"});
  const drawTools=()=>tools.replaceChildren(...[["move","Move"],["scale","Scale"],["rotate","Rotate"],["camera",three?"Camera orbit":"Camera pan"]].map(([key,name])=>h("button",{type:"button",class:"btn"+(state.tool===key?" on":""),role:"radio","aria-checked":String(state.tool===key),text:name,onclick:()=>{state.tool=key;state.edit=true;clearTimeout(filmTimer);send({type:"director-stage",edit:true,tool:key,scope:state.scope,entity:state.entity});drawTools();}})),undo,redo);
  drawTools();
  const scope=directorSelect("Apply placement to",[["shot","This shot"],["world","Whole world"]],state.scope,value=>{state.scope=value;state.edit=true;send({type:"director-stage",edit:true,tool:state.tool,scope:value,entity:state.entity});controls();});
  const scrub=h("input",{type:"range",min:"0",max:"100",value:"0","aria-label":"Shot time",oninput:event=>{clearTimeout(filmTimer);send({type:"director-seek",fraction:Number(event.target.value)/100});}});
  const element=h("section",{class:"director-monitor","aria-label":"Stage editor"},
    h("div",{class:"director-stage"},tools,iframe),
    h("div",{class:"director-transport"},h("button",{class:"btn",text:"Play shot",onclick:()=>load(state.index,false)}),h("button",{class:"btn",text:"Play film",onclick:()=>playFilm(0)}),h("button",{class:"btn",text:"Arrange",onclick:()=>load(state.index,true)}),scrub,
      h("button",{class:"btn",text:"Check / repair framing",onclick:run(async()=>{note.textContent="Checking every shot's framing…";const before=snapshot();const r=await api("/api/create/director/inspect",{script:film,lang:cForm().lang});if(before!==snapshot()){toast("The script changed during the check. Run it again to apply repairs.");return;}checkpoint();const byId=Object.fromEntries(r.script.scenes.map(s=>[s.id,s]));for(const s of film.scenes){s.camera=byId[s.id].camera;s.placements=byId[s.id].placements;}dirty();remember();renderScript();toast(r.report.remaining.length?"Some framing problems remain. Run the check again, or adjust the shot by hand.":"Framing checked"+(r.report.fixed_shots.length?`; adjusted ${r.report.fixed_shots.length} shot(s).`:"; no changes needed."));})})),
    note,stripBox,
    h("details",{class:"director-exact"},h("summary",{text:"Exact placement"}),h("div",{class:"director-grid"},selection,scope),fields,h("div",{class:"note",text:"Camera"}),cameraFields));
  directorStageReceiver=event=>{
    if(event.origin!==location.origin||event.source!==iframe.contentWindow)return;
    const data=event.data;if(data?.type==="director-ready"){photo(data.shot);return;}
    if(data?.type==="director-begin"){checkpoint();return;}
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
    dirty();controls();if(data.commit){remember();photo(sc().id);}
  };
  const api_={element,onadd:null,index:()=>state.index,select:i=>{state.index=i;},refresh:()=>{if(state.edit)load();else strip();}};
  strip();controls();queueMicrotask(()=>load(state.index,true));
  return api_;
}
