/* Audio: background music from your uploads; volume of the video's own sound is per part (Properties). */
import { html, useState, useEffect } from "../../vendor/preact-htm.js";
import { uploadFile, toast, fmt } from "../util.js";
import { loadLibrary, addToProject } from "./media.js";
import { Slider } from "../props.js";

export function AudioTool({ proj, change, setMedia, setSel }) {
  const [lib, setLib] = useState(null);
  const [up, setUp] = useState(null);
  const load = () => loadLibrary().then(l => setLib(l.filter(m => m.kind === "audio"))).catch(e => toast(e.message, true));
  useEffect(() => { load(); }, []);
  async function onFile(e) {
    const f = e.target.files[0];
    e.target.value = "";
    if (!f) return;
    try { await uploadFile(f, setUp); } catch (err) { toast(err.message, true); }
    setUp(null); load();
  }
  return html`<div class="stack">
    <label class="btn primary">${up === null ? "Upload music" : `Uploading ${Math.round(up * 100)}%`}
      <input type="file" accept="audio/*" hidden onChange=${onFile} /></label>
    <p class="note">Use music you have the rights to. YouTube's audio library is a safe source.</p>
    ${lib && lib.length ? html`<div class="label">Your music</div>` : null}
    ${(lib || []).map(m => html`<div class="list-item row" key=${m.id}><span class="grow">♪ ${m.name}</span>
      <span class="note">${fmt(m.duration, false)}</span><button class="btn sm primary" onClick=${() => addToProject(change, setMedia, m)}>Add</button></div>`)}
    ${proj.audio.length ? html`<div class="label">On this video</div>` : null}
    ${proj.audio.map(a => html`<div class="card-mini" key=${a.id}>
      <button class="link" onClick=${() => setSel({ kind: "audio", id: a.id })}>Music from ${fmt(a.start)}</button>
      <${Slider} label="Volume" value=${a.volume} min="0" max="1.5" onChange=${v => change(p => { const o = p.audio.find(x => x.id === a.id); if (o) o.volume = v; })}
        show=${v => Math.round(v * 100) + "%"} />
      <label class="check"><input type="checkbox" checked=${a.duck} onChange=${e => change(p => { const o = p.audio.find(x => x.id === a.id); if (o) o.duck = e.target.checked; })} />
        Lower it when someone speaks</label>
    </div>`)}
  </div>`;
}
