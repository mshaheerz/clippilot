/* Director mode UI. Uses the same checked world and canvas engine as the export. */
"use strict";
function directorJobWorld() {
  const f = cForm();
  return f.style === "director" && f.reuse_world && (S.directorWorld || S.cScript?.kit === "director")
    ? { world: S.directorWorld || S.cScript.world } : {};
}
function directorSelect(label, options, value, change) {
  const select = h("select", { class: "input", "aria-label": label, onchange: e => change(e.target.value) },
    ...options.map(([key, name]) => h("option", { value: key, text: name })));
  select.value = value; return h("label", { class: "director-field" }, h("span", { class: "note", text: label }), select);
}
function directorInput(label, value, change, type = "text", step = "any", commitOnBlur = false) {
  const input = h("input", { class: "input", type, step, "aria-label": label,
    [commitOnBlur ? "onchange" : "oninput"]: e => change(type === "number" ? Number(e.target.value) : e.target.value) });
  input.value = value ?? ""; return h("label", { class: "director-field" }, h("span", { class: "note", text: label }), input);
}
function renderDirectorTools() {
  const box = $("#cDirectorTools"), f = cForm(); box.hidden = f.style !== "director";
  if (box.hidden) return;
  const re = () => { cKeep(); renderCreate(); };
  const providers = S.create.image_providers || [];
  const picker = directorSelect("Artwork made by", providers.map(p => [p.key, p.name + (!p.installed ? " (not installed)" : "")]), f.image_provider || "manual", v => { f.image_provider = v; re(); });
  for (const option of picker.querySelectorAll("option")) option.disabled = !providers.find(p => p.key === option.value)?.installed;
  const saved = directorSelect("World", [["", "Current / create a new world"], ...(S.create.worlds || []).map(w => [w.id, w.name])], f.world_id || "", async key => {
    try { S.directorWorld = key ? (await api("/api/create/director/world?id=" + encodeURIComponent(key))).world : null; f.world_id = key; f.reuse_world = !!key; re(); } catch (e) { toast(e.message); }
  });
  const check = h("input", { type: "checkbox", onchange: e => { f.reuse_world = e.target.checked; cKeep(); } }); check.checked = !!f.reuse_world;
  const repair = h("input", {type:"checkbox",onchange:e=>{f.auto_repair=e.target.checked;cKeep();}});repair.checked=f.auto_repair!==false;
  const openDemo = view => run(async () => {
    if (S.cDirty && !await confirmBox("Open example?", "Unsaved script changes will be replaced.", "Open example")) return;
    const r=await api("/api/create/director/demo",{lang:f.lang,view});S.cScript=r.script;S.cDirty=true;S.cJson=false;S.directorWorld=null;S.directorStageState=null;f.world_id="";f.director_mode=view;cKeep();cStep("script");
  });
  box.replaceChildren(h("div", { class: "director-tools" },
    h("div", { class: "director-row" },
      directorSelect("Film type",[["2d","Illustrated 2.5D"],["3d","3D film set"]],f.director_mode||"2d",v=>{f.director_mode=v;cKeep();}), saved, picker),
    h("div", { class: "director-row" },
      h("label", { class: "director-check" }, check, "Reuse this world's sets and actors"),
      h("label",{class:"director-check"},repair,"Check framing and repair visual problems")),
    h("div",{class:"director-row"},h("span",{class:"note",text:"Try an example:"}),h("button",{class:"link-btn",text:"Kitchen, illustrated",onclick:openDemo("2d")}),h("button",{class:"link-btn",text:"Film set, 3D",onclick:openDemo("3d")}),
      h("span", { class: "note", text: "New worlds need generated or imported images." }))));
}
const DIRECTOR_TABS = ["Shot", "Actions", "World", "Film"];
function renderDirector(film, box, side, saved) {
  let later = 0;
  // every edit shows up on the stage a moment later
  const dirty = () => { saved(); clearTimeout(later); later = setTimeout(() => { if (monitor.element.isConnected) monitor.refresh(); }, 700); };
  const world = film.world, sets = Object.entries(world.sets).map(([id, s]) => [id, s.name || id]);
  const change = fn => v => { fn(v); dirty(); };
  const area = (label, value, fn, rows = 2) => { const e = h("textarea", { class: "input area", rows, "aria-label": label, oninput: ev => { fn(ev.target.value); dirty(); } }); e.value = value || ""; return h("label", { class: "director-field" }, h("span", { class: "note", text: label }), e); };
  const monitor=directorMonitor(film,saved,()=>drawSide()), three=world.view==="3d";
  const assets = Object.entries(world.assets).map(([id, a]) => {
    const file = h("input", { type: "file", accept: "image/png,image/jpeg,image/webp", hidden: true,
      onchange: run(async e => {
        const chosen = e.target.files[0]; if (!chosen) return;
        if (chosen.size > 10000000) throw new Error("Use an image smaller than 10 MB.");
        const data = await new Promise((resolve, reject) => { const reader = new FileReader(); reader.onload = () => resolve(reader.result.split(",")[1]); reader.onerror = reject; reader.readAsDataURL(chosen); });
        const r = await api("/api/create/director/import", {...cForm(), script: cScriptNow(), asset_id: id, image: data});
        S.cScript = r.script; S.create.draft = r.draft; S.cDirty = false; renderScript(); toast("Image saved to this world.");
      }) });
    return h("div", { class: "director-asset" },
      a.ref ? h("img", { src: "/create-assets/" + a.ref, alt: id + " artwork", loading: "lazy" }) : h("div", { class: "director-missing", text: "Artwork needed" }),
      h("b", { text: id }), h("span", { class: "note", text: a.kind === "actor" ? (a.grid === 2 ? "Actor · four expressions" : "Actor · one expression") : a.kind }),
      area("Image brief", a.prompt, v => a.prompt = v),
      h("div", { class: "seg-row" }, h("button", { class: "btn", text: "Import image", onclick: () => file.click() }),
        h("button", { class: "btn", text: a.ref ? "Generate from brief" : "Generate image", onclick: run(async () => {
          await api("/api/create", {...cForm(), action: "assets", script: cScriptNow(), asset_id: id}); S.cDirty = false; toast("Generating this image. Saved art stays available until the replacement succeeds."); poll1();
        }) })), file);
  });
  const entities = Object.entries(world.entities).map(([id, e]) => h("details", { class: "director-entity", "data-director-entity":id },
    h("summary", { text: `${e.name || id} · ${e.kind}`, title: id }),
    directorInput("Name",e.name,change(v=>e.name=v)),
    h("div", { class: "director-grid" }, ...(three?[0,1,2].map((n)=>directorInput(["X","Height","Z depth"][n],e.position[n],change(v=>e.position[n]=v),"number",".1")):[directorInput("X (0–1)",e.x,change(v=>e.x=v),"number",".01"),directorInput("Y (0–1)",e.y,change(v=>e.y=v),"number",".01")]),
      directorInput("Scale",e.scale,change(v=>e.scale=v),"number",".05"),directorInput("Rotation",e.rotation||0,change(v=>e.rotation=v),"number","5"),
      ...(e.kind==="actor"&&three?["shirt","skin","hair","trousers"].map(k=>directorInput(k,e[k],change(v=>e[k]=v),"color")):[]),
      ...(e.kind==="actor"&&three?[["Hair style","hair_style",["short","long","bun","bald"]],["Headwear","headwear",["none","crown","turban","hat","helmet","hood"]],["Outfit","outfit",["plain","robe"]],["Age","age",["adult","elder"]]].map(([label,key,list])=>directorSelect(label,list.map(v=>[v,v]),e[key]||list[0],change(v=>e[key]=v))).concat(directorSelect("Beard",[["no","no"],["yes","yes"]],e.beard?"yes":"no",change(v=>e.beard=v==="yes"))):[]),
      ...(e.kind!=="actor"&&e.kind!=="model"&&three?[directorInput("Colour",e.color,change(v=>e.color=v),"color")]:[])),
    e.kind==="actor"&&!three?h("details",{},h("summary",{text:"Mouth placement for dialogue"}),
      directorSelect("Mouth animation",[["off","Off"],["on","Follow speech"]],e.mouth?.enabled?"on":"off",change(v=>{e.mouth={...(e.mouth||{x:.5,y:.37,width:.075}),enabled:v==="on"};})),
      ...["x","y","width"].map(k=>directorInput("Mouth "+k,e.mouth?.[k]??(k==="x"?.5:k==="y"?.37:.075),change(v=>{e.mouth={...(e.mouth||{enabled:false,x:.5,y:.37,width:.075}),[k]:v};}),"number",".01"))):null,
    h("button",{class:"link-btn",text:"Remove from set",onclick:()=>{
      const history=S.directorStageState;if(history){history.history.push(JSON.stringify(film));history.future=[];}
      delete world.entities[id];for(const sc of film.scenes){sc.actions=sc.actions.filter(a=>a.entity!==id&&a.target!==id);delete sc.placements[id];if(sc.speaker===id)sc.speaker="";if(sc.camera.target===id)sc.camera.target="set";}dirty();renderScript();
    }})));
  let addKind="actor";
  const addEntity=h("div",{class:"director-grid"},directorSelect("Add to set",(three?["actor","table","plant","tree","bush","rock","mountain","cloud","house","door","boat","horse","chair","throne","bed","grave","lamp","fire","sword","staff","torch","crown","book","cup","biscuit","tin","model"]:["actor","table","cup","biscuit","tin","plant"]).map(v=>[v,v]),addKind,v=>addKind=v),h("button",{class:"btn",text:"Add actor / prop",onclick:()=>{
    const id=addKind+"_"+Date.now().toString(36),e={name:"New "+addKind,kind:addKind,set:sets[0][0],asset:"",x:.5,y:.75,position:[0,0,1],scale:1,rotation:0,layer:4,color:"#498682",skin:"#b77d54",hair:"#241e1b",shirt:"#498682",trousers:"#253445",mouth:{enabled:three,x:.5,y:.37,width:.075}};
    if(addKind==="model")e.parts=[{shape:"box",size:[1,1,1],position:[0,.5,0],rotation:[0,0,0],color:e.color}];
    if(addKind==="actor"&&!three){const asset=id+"_art";world.assets[asset]={kind:"actor",grid:2,prompt:"Transparent 2x2 expression sheet of a new original character, same scale in every cell: neutral, curious, surprised, sad, no text. "+world.art};e.asset=asset;}
    world.entities[id]=e;dirty();renderScript();
  }}));
  const shotParts = i => { const sc = film.scenes[i];
    const available = Object.entries(world.entities).filter(([, e]) => e.set === sc.set).map(([id, e]) => [id, e.name || id]);
    const actions = sc.actions.map((a, j) => h("div", { class: "director-action" },
      h("div", { class: "director-grid" },
        directorSelect("Actor / prop", available, a.entity, change(v => a.entity = v)),
        directorSelect("Action", ["idle", "walk", "move", "turn", "reach", "dip", "break", "react", "point", "wave", "nod", "dance", "sit", "stand", "pickup", "place", "talk", "run", "jump", "climb", "swim", "kneel", "bow", "fall", "fight", "swing", "throw", "hug", "ride", "cheer", "cry", "perform"].map(v => [v, v]), a.type, v => {a.type=v;dirty();drawSide();}),
        directorSelect("Target", [["", "None"], ...available], a.target || "", change(v => a.target = v)),
        directorSelect("Expression", ["neutral", "curious", "surprised", "sad", "happy", "angry"].map(v => [v, v]), a.expression, change(v => a.expression = v)),
        directorInput("Start (0–1)", a.at, change(v => a.at = v), "number", ".05"),
        directorInput("End (0–1)", a.until, change(v => a.until = v), "number", ".05"),
        ...(["walk","move","place","run","throw"].includes(a.type)||a.to&&["jump","climb","swim","fight","perform"].includes(a.type)?[0,1,...(three?[2]:[])].map(n=>directorInput("Destination "+["X",three?"height":"Y","Z"][n],a.to?.[n]??(three?world.entities[a.entity].position?.[n]||0:world.entities[a.entity][n?"y":"x"]),change(v=>{a.to=a.to||[...(three?world.entities[a.entity].position:[world.entities[a.entity].x,world.entities[a.entity].y,0])];a.to[n]=v;}),"number",three?".1":".01")):[]),
        ...(a.type==="turn"?[directorInput("Turn to degrees",a.angle||0,change(v=>a.angle=v),"number","5")]:[])),
      a.type==="perform"?h("div",{class:"note",text:`Custom gesture written for this story, ${(a.keys||[]).length} poses. Edit the poses under Edit as JSON.`}):null,
      h("button", { class: "link-btn", text: "Remove action", onclick: () => { sc.actions.splice(j, 1); dirty(); drawSide(); } })));
    const move = to => { const [x] = film.scenes.splice(i, 1); film.scenes.splice(to, 0, x); saved(); monitor.select(to); renderScript(); };
    return { shot: h("article", { class: "director-shot", "data-director-shot":sc.id },
      directorInput("On-screen line", sc.caption, change(v => sc.caption = v)), area("Narration", sc.narration, v => sc.narration = v, 3),
      area("Direction / intention", sc.direction, v => sc.direction = v),
      directorSelect("Speaking character",[["","Offscreen narrator"],...available.filter(([id])=>world.entities[id].kind==="actor")],sc.speaker||"",change(v=>sc.speaker=v)),
      h("div", { class: "director-grid" }, directorSelect("Set", sets, sc.set, v => { sc.set = v; sc.actions = []; sc.placements = {}; sc.camera.target = "set"; dirty(); drawSide(); }),
        directorSelect("Camera target", [["set", "Whole set"], ...available], sc.camera.target, change(v => sc.camera.target = v)),
        directorInput("Camera zoom", sc.camera.zoom, change(v => sc.camera.zoom = v), "number", ".1"),
        directorSelect("Camera move", ["static", "push", "pull", "pan",...(three?["orbit"]:[])].map(v => [v, v]), sc.camera.move, change(v => sc.camera.move = v)),
        directorSelect("Framing",[["full","Keep subject in frame"],["detail","Allow close-up cropping"]],sc.camera.framing||"full",change(v=>sc.camera.framing=v)),
        directorInput("Minimum seconds", sc.seconds, change(v => sc.seconds = v), "number", ".1")),
      h("div", { class: "seg-row" },
        h("button", { class: "btn", text: "← Earlier", disabled: !i, onclick: () => move(i - 1) }),
        h("button", { class: "btn", text: "Later →", disabled: i === film.scenes.length - 1, onclick: () => move(i + 1) }),
        h("button", { class: "btn", text: "Duplicate", onclick: () => addShot(i, false) }),
        h("button", { class: "btn", text: "Remove", disabled: film.scenes.length === 1, onclick: () => { film.scenes.splice(i, 1); saved(); monitor.select(Math.max(0, i - 1)); renderScript(); } }))),
      actions: h("div", { class: "director-actions" }, ...(actions.length ? actions : [h("div", { class: "note", text: "Nobody moves in this shot yet." })]),
        h("button", { class: "btn", text: "+ Add action", disabled: !available.length, onclick: () => { sc.actions.push({entity: available[0][0], type: "idle", target: "", expression: "neutral", at: 0, until: 1}); dirty(); drawSide(); } })) };
  };
  function addShot(after, blank) {
    const copy = JSON.parse(JSON.stringify(film.scenes[after])); copy.id = "shot_" + Date.now().toString(36);
    if (blank) { copy.narration = ""; copy.caption = ""; copy.actions = []; }
    film.scenes.splice(after + 1, 0, copy); saved(); monitor.select(after + 1); renderScript();
  }
  const filmTab = h("div", { class: "director-film" },
    directorInput("Film title", film.title, change(v => film.title = v)), area("Description", film.description, v => film.description = v, 4),
    directorInput("Hashtags", film.hashtags.join(" "), change(v => film.hashtags = v.split(/[\s,#]+/).filter(Boolean))),
    directorInput("Footer (optional)", film.brand, change(v => film.brand = v)),
    h("div", { class: "note", text: "Making the video again reuses unchanged voices and shots." }));
  const worldTab = h("div", { class: "director-film" },
    directorInput("World name", world.name, change(v => world.name = v)), area("Art direction", world.art, v => world.art = v, 3),
    h("details", { open: true }, h("summary", { text: `Actors and props (${entities.length})` }), ...entities, addEntity),
    three ? h("details",{},h("summary",{text:"Places: sky, light and weather"}),...Object.entries(world.sets).map(([id,s])=>h("div",{class:"director-entity"},h("b",{text:s.name||id}),
      h("div",{class:"director-grid"},directorInput("Sky",s.sky||"#182c32",change(v=>s.sky=v),"color"),directorInput("Sunlight",s.sun||"#ffe1ad",change(v=>s.sun=v),"color"),directorInput("Brightness (0.1–1.5)",s.sun_power??1,change(v=>s.sun_power=v),"number",".1"),
        directorInput("Floor",s.floor,change(v=>s.floor=v),"color"),directorSelect("Weather",["none","rain","snow"].map(v=>[v,v]),s.weather,change(v=>s.weather=v)))))) : null,
    assets.length ? h("details", {}, h("summary", { text: `Artwork (${assets.length})` }), h("div", { class: "director-assets" }, ...assets)) : null);
  const tabs = h("div", { class: "seg director-tabs", role: "tablist" }), body = h("div");
  function drawSide() {
    const tab = DIRECTOR_TABS.includes(S.directorTab) ? S.directorTab : "Shot", i = monitor.index();
    seg(tabs, DIRECTOR_TABS.map(t => [t, t]), tab, t => { S.directorTab = t; drawSide(); });
    const parts = tab === "Shot" || tab === "Actions" ? shotParts(i) : null;
    body.replaceChildren(...[parts ? h("b", { class: "director-which", text: `Shot ${i + 1} of ${film.scenes.length}` }) : null,
      tab === "Shot" ? parts.shot : tab === "Actions" ? parts.actions : tab === "World" ? worldTab : filmTab].filter(Boolean));
  }
  side.replaceChildren(tabs, body);
  box.replaceChildren(monitor.element);
  monitor.onadd = () => addShot(film.scenes.length - 1, true);
  drawSide();
}
window.addEventListener("message", event => { if (event.origin === location.origin && event.data?.type === "director-error") toast(event.data.message); });
