/* AI thumbnail: best frames (sharp, clear face) + big text, made on this PC with ffmpeg. */
import { html, useState, useEffect } from "../../vendor/preact-htm.js";
import { api, toast } from "../util.js";
import { STYLE_NAMES } from "../props.js";

export function ThumbTool({ id, proj, change, runJob, job }) {
  const [data, setData] = useState(null);
  const [pick, setPick] = useState(null);
  const busy = job && job.state === "running";
  const load = () => api("/api/editor/thumbs?id=" + id).then(d => { setData(d); setPick(p => p || (d.candidates[0] && d.candidates[0].file)); }).catch(e => toast(e.message, true));
  useEffect(() => { load(); }, [proj.thumb.file, proj.thumb.text, job && job.state]);
  const th = proj.thumb;
  const stamp = proj.updated || "";
  return html`<div class="stack">
    <button class="btn" disabled=${busy} onClick=${() => runJob("thumbnail", { step: "pick" })}>
      ${busy && job.action === "thumbnail" ? "Looking at the frames…" : data && data.candidates.length ? "Pick new frames" : "Find the best frames"}</button>
    ${data && data.candidates.length ? html`<div class="thumb-grid">
      ${data.candidates.map(c => html`<button class=${"thumb-pick" + (pick === c.file ? " on" : "")} aria-pressed=${pick === c.file}
        onClick=${() => setPick(c.file)} title=${`Score ${Math.round(c.score * 100)}%`}>
        <img src=${`/editor/thumbs/${id}/${c.file}?v=${encodeURIComponent(stamp)}`} alt=${"Frame at " + c.t + " s"} />
        <span>${Math.round(c.score * 100)}%</span></button>`)}
    </div>` : html`<p class="note">The AI looks at 24 frames and keeps the 6 sharpest with a clear face.</p>`}
    <label class="field"><span>Thumbnail text (AI suggestion, edit freely)</span>
      <input class="input" maxlength="40" value=${th.text} onChange=${e => change(p => p.thumb.text = e.target.value)} /></label>
    <div class="grid2">${STYLE_NAMES.slice(0, 4).map(([v, l]) => html`<button class=${`tile tx-prev tx-${v}` + (th.style === v ? " on" : "")}
      onClick=${() => change(p => p.thumb.style = v)}>${l}</button>`)}</div>
    <button class="btn primary" disabled=${busy || !pick} onClick=${() => runJob("thumbnail", { step: "make", file: pick, text: th.text, style: th.style })}>
      Make thumbnail</button>
    ${data && data.final.length ? html`<div class="label">Your thumbnails</div>
      ${data.final.sort().map(f => html`<a href=${`/editor/thumbs/${id}/${f}`} download=${f} class="final-thumb">
        <img src=${`/editor/thumbs/${id}/${f}?v=${encodeURIComponent(stamp)}`} alt=${f} /><span class="note">${f.includes("16x9") ? "1280×720 (YouTube)" : "1080×1920 (Reels / TikTok cover)"} · tap to download</span></a>`)}` : null}
    <p class="note">YouTube does not let apps set a Shorts thumbnail yet: pick a frame in the YouTube app, or use the 16:9 one on normal videos.</p>
  </div>`;
}
