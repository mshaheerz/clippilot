/* Subtitles: Whisper writes them (on this PC), you fix words; style for the whole video. */
import { html, useState } from "../../vendor/preact-htm.js";
import { uid, fmt } from "../util.js";

export function SubsTool({ proj, change, runJob, job, t, setT, setSel }) {
  const [lang, setLang] = useState("auto");
  const busy = job && job.state === "running";
  const setLine = (id, text) => change(p => { const s = p.subs.find(x => x.id === id); if (s) s.text = text; });
  return html`<div class="stack">
    <label class="field"><span>Spoken language</span>
      <select class="input" value=${lang} onChange=${e => setLang(e.target.value)}>
        <option value="auto">Detect it</option><option value="en">English</option><option value="ml">Malayalam (slower, check the words)</option>
      </select></label>
    <button class="btn primary" disabled=${busy} onClick=${() => {
      if (proj.subs.length && !confirm("Replace the subtitles you have?")) return;
      runJob("subtitles", { lang: lang === "auto" ? "" : lang });
    }}>${busy && job.action === "subtitles" ? "Listening…" : "Auto subtitles"}</button>
    <div class="label">Style</div>
    <div class="seg" role="radiogroup" aria-label="Subtitle style">
      ${[["bold", "Bold"], ["box", "Box"], ["plain", "Plain"]].map(([v, l]) => html`<button role="radio" aria-checked=${proj.subs_style === v}
        class=${proj.subs_style === v ? "on" : ""} onClick=${() => change(p => p.subs_style = v)}>${l}</button>`)}
    </div>
    <button class="btn" onClick=${() => { const id = uid(); change(p => { p.subs.push({ id, start: +t.toFixed(2), end: +(t + 2).toFixed(2), text: "New line" }); p.subs.sort((a, b) => a.start - b.start); }); setSel({ kind: "sub", id }); }}>
      Add a line at ${fmt(t)}</button>
    ${proj.subs.length ? html`<div class="label">${proj.subs.length} lines (edit the words here)</div>` : html`<p class="note">No subtitles yet.</p>`}
    <div class="sub-list">
      ${proj.subs.map(s => html`<div class="sub-row" key=${s.id}>
        <button class="link" onClick=${() => { setT(s.start); setSel({ kind: "sub", id: s.id }); }}>${fmt(s.start)}</button>
        <input class="input" value=${s.text} aria-label=${"Subtitle at " + fmt(s.start)} onChange=${e => setLine(s.id, e.target.value)} />
      </div>`)}
    </div>
  </div>`;
}
