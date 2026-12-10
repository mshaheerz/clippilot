/* Media: upload your own videos/music, or add ClipPilot clips; click Add to put one on the timeline. */
import { html, useState, useEffect } from "../../vendor/preact-htm.js";
import { api, uploadFile, toast, fmt, uid } from "../util.js";

export async function loadLibrary() { return (await api("/api/editor/library")).media; }

export function addToProject(change, setMedia, m) {
  if (m.kind === "audio") {
    change(p => p.audio.push({ id: uid(), media: m.id, start: 0, in: 0, out: m.duration || 30, volume: 0.3, duck: true }));
    toast("Added to the Audio track.");
  } else {
    change(p => p.clips.push({ id: uid(), media: m.id, in: 0, out: m.duration || 5, speed: 1, freeze: 0,
      mode: m.kind === "clip" || p.canvas !== "9:16" ? "fill" : "blur", flip_h: false, flip_v: false, rotate: 0,
      brightness: 0, contrast: 1, saturation: 1, volume: 1, mute: false, fade_in: 0, fade_out: 0 }));
    toast("Added at the end of the video track.");
  }
  setMedia(x => ({ ...x, [m.id]: { duration: m.duration, audio: m.audio !== false, video: m.kind !== "audio" } }));
}

export function MediaTool({ change, setMedia }) {
  const [lib, setLib] = useState(null);
  const [up, setUp] = useState(null);
  const [show, setShow] = useState("upload");
  const load = () => loadLibrary().then(setLib).catch(e => toast(e.message, true));
  useEffect(() => { load(); }, []);

  async function onFiles(e) {
    const files = [...e.target.files];
    e.target.value = "";
    for (const [i, f] of files.entries()) {
      try { await uploadFile(f, x => setUp((i + x) / files.length)); }
      catch (err) { toast(err.message, true); }
    }
    setUp(null); load();
  }
  async function remove(m) {
    if (!confirm(`Remove "${m.name}" from your media? Projects that use it can't export it any more.`)) return;
    await api("/api/editor/media/delete", { id: m.id }).catch(e => toast(e.message, true));
    load();
  }
  const items = (lib || []).filter(m => show === "upload" ? m.kind !== "clip" : m.kind === "clip");
  return html`<div class="stack">
    <label class="drop">
      <b>${up === null ? "Upload your own video or music" : `Uploading ${Math.round(up * 100)}%`}</b>
      <span class="note">MP4, MOV, MKV, WEBM · MP3, M4A, WAV</span>
      <input type="file" accept="video/*,audio/*" multiple hidden onChange=${onFiles} disabled=${up !== null} />
    </label>
    <div class="seg" role="radiogroup" aria-label="Show">
      ${[["upload", "My uploads"], ["clip", "ClipPilot clips"]].map(([k, l]) => html`<button role="radio" aria-checked=${show === k}
        class=${show === k ? "on" : ""} onClick=${() => setShow(k)}>${l}</button>`)}
    </div>
    ${!lib ? html`<p class="note">Loading…</p>` : !items.length ? html`<p class="note">Nothing here yet.</p>` : html`<div class="media-grid">
      ${items.map(m => html`<div class="media-item" key=${m.id}>
        ${m.kind === "clip" ? html`<img src=${m.thumb} alt="" loading="lazy" />`
          : m.kind === "audio" ? html`<div class="media-audio">♪</div>`
          : html`<video src=${"/editor/media/" + encodeURIComponent(m.id) + "#t=1"} preload="metadata" muted></video>`}
        <div class="media-name" title=${m.name}>${m.name}</div>
        <div class="media-foot"><span class="note">${fmt(m.duration, false)}</span>
          <button class="btn sm primary" onClick=${() => addToProject(change, setMedia, m)}>Add</button>
          ${m.kind !== "clip" ? html`<button class="btn sm ghost" aria-label=${"Remove " + m.name} onClick=${() => remove(m)}>✕</button>` : null}
        </div>
      </div>`)}
    </div>`}
  </div>`;
}
