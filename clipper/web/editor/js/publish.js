/* One Upload button + status per platform (YouTube, Facebook, TikTok). Posting one never touches
   the others. Used in the inbox rows and in the editor's Publish tool. */
import { html, useState, useEffect } from "../vendor/preact-htm.js";
import { api, toast, PLATFORMS } from "./util.js";

let platformInfo = null;  // /api/settings platforms: enabled + connected
export async function loadPlatforms() {
  if (!platformInfo) {
    const st = await api("/api/settings");
    platformInfo = Object.fromEntries(st.platforms.map(p => [p.key, p]));
  }
  return platformInfo;
}

/* Wait until the run that posts the clip has finished. */
async function waitForRun() {
  for (let i = 0; i < 900; i++) {
    await new Promise(r => setTimeout(r, 2000));
    try { const st = await api("/api/status"); if (!st.running) return st; } catch (e) { /* keep waiting */ }
  }
}

export function PlatformCards({ clip, posts = [], compact = false, onDone, disabled = "" }) {
  const [info, setInfo] = useState(platformInfo);
  const [busy, setBusy] = useState("");
  useEffect(() => { loadPlatforms().then(setInfo).catch(() => {}); }, []);
  const byPlat = Object.fromEntries(posts.map(p => [p.platform, p]));

  async function post(key, label) {
    if (busy) return;
    setBusy(key);
    try {
      await api("/api/clip/publish", { name: clip, platform: key });
      toast(`Uploading to ${label}…`);
      await waitForRun();
      onDone && await onDone();
    } catch (e) { toast(e.message, true); }
    setBusy("");
  }

  return html`<div class=${compact ? "plats compact" : "plats"}>
    ${PLATFORMS.map(([key, label, color]) => {
      const p = byPlat[key], ok = p && p.status === "ok", failed = p && p.status !== "ok";
      const pi = info && info[key];
      const status = busy === key ? "Uploading…" : ok ? "Uploaded" : failed ? "Failed" : "Not uploaded";
      const cls = busy === key ? "busy" : ok ? "ok" : failed ? "bad" : "";
      const note = pi && !pi.connected ? "Not connected: connect it in Settings first" : failed ? p.error : "";
      if (compact) return html`<div class="plat-mini">
        <span class=${"chip " + cls} title=${note || status}><i style=${{ background: color }}></i>${label}: ${status}</span>
        ${ok ? (p.url ? html`<a class="btn sm" href=${p.url} target="_blank" rel="noopener">Open</a>` : null)
          : html`<button class="btn sm primary" disabled=${!!busy || !!disabled} title=${disabled || note}
              onClick=${() => post(key, label)}>${failed ? "Retry" : "Upload"}</button>`}
      </div>`;
      return html`<div class="plat-card">
        <div class="plat-head"><i style=${{ background: color }}></i><b>${label}</b><span class=${"chip " + cls}>${status}</span></div>
        <div class="note">${note || (pi ? pi.status : "")}</div>
        ${ok && p.url ? html`<a class="btn" href=${p.url} target="_blank" rel="noopener">Open on ${label}</a>` : null}
        ${!ok ? html`<button class="btn primary" disabled=${!!busy || !!disabled} title=${disabled}
            onClick=${() => post(key, label)}>${busy === key ? "Uploading…" : failed ? `Retry ${label}` : `Upload to ${label}`}</button>` : null}
      </div>`;
    })}
  </div>`;
}
