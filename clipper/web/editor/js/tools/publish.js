/* Publish: export the edit, then upload to each platform with its own button and status. */
import { html, useState, useEffect } from "../../vendor/preact-htm.js";
import { api, toast, fmt } from "../util.js";
import { PlatformCards } from "../publish.js";

export function PublishTool({ proj, runJob, job }) {
  const [posts, setPosts] = useState([]);
  const exp = proj.export || {};
  const busy = job && job.state === "running";
  const stale = exp.at && proj.updated > exp.at;
  const loadPosts = async () => {
    if (!exp.file) return;
    try {
      const r = await api("/api/clips");
      const c = r.clips.find(x => x.name === exp.file);
      setPosts(c ? c.posts : []);
    } catch (e) { toast(e.message, true); }
  };
  useEffect(() => { loadPosts(); }, [exp.file, exp.at]);
  return html`<div class="stack">
    <div class="card-mini">
      ${exp.file ? html`<b>Exported ${fmt(exp.duration || 0, false)} · ${(exp.at || "").replace("T", " ").slice(0, 16)}</b>
        <a class="link" href=${"/media/" + encodeURIComponent(exp.file + ".mp4") + "?download=1"}>Download the MP4</a>`
        : html`<b>Not exported yet</b>`}
      ${stale ? html`<span class="note warn">You changed the edit after exporting: export again before uploading.</span>` : null}
      <button class="btn primary" disabled=${busy} onClick=${() => runJob("export")}>
        ${busy && job.action === "export" ? `Exporting ${job.pct ? Math.round(job.pct) + "%" : "…"}` : exp.file ? "Export again" : "Export MP4"}</button>
    </div>
    ${exp.file ? html`<${PlatformCards} clip=${exp.file} posts=${posts} onDone=${loadPosts}
        disabled=${stale ? "Export again first" : busy ? "Wait for the export" : ""} />`
      : html`<p class="note">Export first; then YouTube, Facebook and TikTok each get their own Upload button and status.</p>`}
    <p class="note">The title, description and hashtags come from the Hashtags tool. YouTube uploads use your privacy setting (private until you publish in Studio).</p>
  </div>`;
}
