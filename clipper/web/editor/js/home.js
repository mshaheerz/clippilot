/* Editing home: new project from your own video, the inbox of ClipPilot clips (each platform with
   its own Upload button and status), and your saved projects. */
import { html, useState, useEffect } from "../vendor/preact-htm.js";
import { api, uploadFile, toast, fmt } from "./util.js";
import { PlatformCards } from "./publish.js";

export function Home() {
  const [data, setData] = useState(null);
  const [filter, setFilter] = useState("waiting");
  const [canvas, setCanvas] = useState("9:16");
  const [up, setUp] = useState(null);  // upload progress 0..1

  const load = () => api("/api/editor/inbox").then(setData).catch(e => toast(e.message, true));
  useEffect(() => { load(); }, []);

  async function open(media, name) {
    try {
      const r = await api("/api/editor/project/new", { media, name, canvas });
      location.hash = "#p-" + r.id;
    } catch (e) { toast(e.message, true); }
  }
  async function onFiles(e) {
    const files = [...e.target.files];
    e.target.value = "";
    if (!files.length) return;
    const ids = [];
    try {
      for (const [i, f] of files.entries()) {
        const r = await uploadFile(f, x => setUp((i + x) / files.length));
        if (r.info && r.info.video) ids.push(r.id);
      }
    } catch (err) { toast(err.message, true); }
    setUp(null);
    if (ids.length) open(ids, files[0].name.replace(/\.[^.]+$/, ""));
    else if (files.length) toast("Saved to your media (audio only: add it in the editor's Audio tool).");
  }
  async function del(p) {
    if (!confirm(`Delete the project "${p.name}"? Its exported video stays in Clips.`)) return;
    await api("/api/editor/project/delete", { id: p.id }).catch(e => toast(e.message, true));
    load();
  }

  const clips = data ? data.clips.filter(c => filter === "all" || c.state !== "posted") : [];
  return html`<div class="home">
    <header class="topbar">
      <a class="brand" href="/" title="Back to the ClipPilot panel"><${Logo} />ClipPilot</a>
      <span class="crumb">/ Editing</span>
      <a class="btn ghost right" href="/#settings">Settings</a>
    </header>
    <main class="home-main">
      ${data && html`<div class=${"banner" + (data.auto_upload ? "" : " warn")}>
        <b>Auto upload is ${data.auto_upload ? "on" : "off"}.</b>
        ${data.auto_upload ? " New clips post by themselves, like before. Turn it off in Settings to check them here first."
          : " New clips wait here. Edit them, then press Upload for each platform."}
      </div>`}

      <section class="card new">
        <div>
          <h1>Edit a video</h1>
          <p class="note">Your own video or any ClipPilot clip: trim, split, text, subtitles, music, thumbnail, then upload.</p>
        </div>
        <div class="row">
          <label class="sr" for="cv">Canvas</label>
          <select id="cv" class="input" value=${canvas} onChange=${e => setCanvas(e.target.value)}>
            <option value="9:16">9:16 Shorts / Reels / TikTok</option><option value="1:1">1:1 Square</option>
            <option value="16:9">16:9 YouTube</option>
          </select>
          <label class="btn primary big">${up === null ? "Upload your video" : `Uploading ${Math.round(up * 100)}%`}
            <input type="file" accept="video/*,audio/*" multiple hidden onChange=${onFiles} disabled=${up !== null} /></label>
        </div>
      </section>

      <section class="card">
        <div class="row-between"><h2>Inbox: ClipPilot clips</h2>
          <div class="seg" role="radiogroup" aria-label="Show">
            ${[["waiting", "Not uploaded"], ["all", "All"]].map(([k, l]) => html`<button role="radio" aria-checked=${filter === k}
              class=${filter === k ? "on" : ""} onClick=${() => setFilter(k)}>${l}</button>`)}
          </div></div>
        ${!data ? html`<p class="note">Loading…</p>` : !clips.length ? html`<p class="note">Nothing here. New clips show up after a run.</p>` :
          clips.slice(0, 60).map(c => html`<div class="inbox-row" key=${c.name}>
            <img class="thumb" src=${c.thumb} alt="" loading="lazy" />
            <div class="what"><b>${c.title}</b>
              <div class="note">${c.length ? fmt(c.length, false) + " · " : ""}${c.date}${c.channel ? " · " + c.channel : ""}</div></div>
            <${PlatformCards} clip=${c.name} posts=${c.posts} compact onDone=${load} />
            <button class="btn" onClick=${() => open(["c_" + c.name], c.title)}>Edit</button>
          </div>`)}
      </section>

      <section class="card">
        <h2>Your projects</h2>
        ${!data ? null : !data.projects.length ? html`<p class="note">No projects yet.</p>` :
          data.projects.map(p => html`<div class="inbox-row" key=${p.id}>
            <div class="what"><b>${p.name}</b><div class="note">${p.canvas} · ${fmt(p.duration, false)} · edited ${(p.updated || "").replace("T", " ").slice(0, 16)}
              ${p.export && p.export.file ? " · exported" : ""}</div></div>
            <a class="btn primary" href=${"#p-" + p.id}>Open</a>
            <button class="btn ghost" onClick=${() => del(p)}>Delete</button>
          </div>`)}
      </section>
    </main>
  </div>`;
}

export const Logo = () => html`<svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#FF7A4D"
  stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="2" width="12" height="20" rx="3"/><path d="M10 9l5 3-5 3z"/></svg>`;
