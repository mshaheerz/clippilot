/* Title, description and hashtags (Claude writes them; you edit). */
import { html, useState } from "../../vendor/preact-htm.js";

export function TagsTool({ proj, change, runJob, job }) {
  const [add, setAdd] = useState("");
  const [rewrite, setRewrite] = useState(false);
  const m = proj.meta;
  const busy = job && job.state === "running";
  const addTag = () => {
    const t = add.replace(/^#/, "").replace(/[^\p{L}\p{N}_]/gu, "");
    if (t) change(p => { if (!p.meta.hashtags.includes(t)) p.meta.hashtags.push(t); });
    setAdd("");
  };
  return html`<div class="stack">
    <label class="field"><span>Title <i class="note">${m.title.length}/100</i></span>
      <input class="input" maxlength="100" value=${m.title} onChange=${e => change(p => p.meta.title = e.target.value)} /></label>
    <label class="field"><span>Description</span>
      <textarea class="input" rows="3" value=${m.description} onChange=${e => change(p => p.meta.description = e.target.value)}></textarea></label>
    <div class="row-between"><span class="label">Hashtags (tap one to remove)</span></div>
    <div class="chips">${m.hashtags.map(h => html`<button class="chip-btn" key=${h} aria-label=${"Remove #" + h}
      onClick=${() => change(p => p.meta.hashtags = p.meta.hashtags.filter(x => x !== h))}>#${h} ✕</button>`)}</div>
    <form class="row" onSubmit=${e => { e.preventDefault(); addTag(); }}>
      <label class="sr" for="addtag">Add a hashtag</label>
      <input id="addtag" class="input grow" placeholder="Add a hashtag" value=${add} onInput=${e => setAdd(e.target.value)} />
      <button class="btn">Add</button></form>
    <label class="check"><input type="checkbox" checked=${rewrite} onChange=${e => setRewrite(e.target.checked)} /> Also rewrite the title and description</label>
    <button class="btn primary" disabled=${busy} onClick=${() => runJob("hashtags", { rewrite })}>
      ${busy && job.action === "hashtags" ? "Claude is writing…" : "Generate with AI"}</button>
    <p class="note">YouTube shows the first 3 hashtags above the title; Facebook and TikTok use them in the caption. Empty tags like #viral are left out.</p>
  </div>`;
}
