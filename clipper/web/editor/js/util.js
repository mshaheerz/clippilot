/* Small shared helpers: API calls, upload, time format, ids, toast. */
import { html } from "../vendor/preact-htm.js";

export async function api(path, body) {
  const opt = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json", "X-ClipPilot": "1" },
    body: JSON.stringify(body) };
  let r;
  try { r = await fetch(path, opt); } catch (e) { throw new Error("The panel isn't reachable (is ClipPilot still running?)"); }
  let data = {};
  try { data = await r.json(); } catch (e) { /* not JSON */ }
  if (r.status === 401) { location.href = "/"; throw new Error("Enter your PIN first."); }
  if (r.status === 404 && path.startsWith("/api/editor")) throw new Error(data.error || "This panel is older than the editor: close ClipPilot and start it again.");
  if (!r.ok || data.ok === false) throw new Error(data.error || `${r.status} ${r.statusText}`);
  return data;
}

/* Upload one file with progress (0..1). Resolves {id, info}. */
export function uploadFile(file, onProgress) {
  return new Promise((resolve, reject) => {
    const x = new XMLHttpRequest();
    x.open("POST", "/api/editor/upload");
    x.setRequestHeader("X-ClipPilot", "1");
    x.setRequestHeader("X-Filename", encodeURIComponent(file.name));
    x.upload.onprogress = e => e.lengthComputable && onProgress && onProgress(e.loaded / e.total);
    x.onload = () => {
      let d = {};
      try { d = JSON.parse(x.responseText); } catch (e) { /* */ }
      if (x.status === 200 && d.ok) resolve(d); else reject(new Error(d.error || `Upload failed (${x.status})`));
    };
    x.onerror = () => reject(new Error("Upload failed: the panel isn't reachable"));
    x.send(file);
  });
}

export const fmt = (t, ms = true) => {
  t = Math.max(0, t || 0);
  const m = Math.floor(t / 60), s = t - m * 60;
  return `${m}:${(ms ? s.toFixed(1) : Math.floor(s).toString()).padStart(ms ? 4 : 2, "0")}`;
};
export const uid = () => Math.random().toString(36).slice(2, 10);
export const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
export const clipDur = c => c.freeze ? c.freeze : Math.max(0, (c.out - c.in) / (c.speed || 1));
export const total = p => (p.clips || []).reduce((a, c) => a + clipDur(c), 0);
export const CANVAS = { "9:16": [1080, 1920], "1:1": [1080, 1080], "16:9": [1920, 1080] };
export const PLATFORMS = [["youtube", "YouTube", "#FF4D4D"], ["facebook", "Facebook", "#4D8BFF"], ["tiktok", "TikTok", "#E8EAF0"]];

/* Clip that plays at timeline time t: {clip, index, start, local} */
export function at(p, t) {
  let s = 0;
  const cs = p.clips || [];
  for (let i = 0; i < cs.length; i++) {
    const d = clipDur(cs[i]);
    if (t < s + d || i === cs.length - 1) {
      const c = cs[i];
      const local = c.freeze ? c.in : Math.min(c.out, c.in + Math.max(0, t - s) * (c.speed || 1));
      return { clip: c, index: i, start: s, local };
    }
    s += d;
  }
  return null;
}

let toastTimer;
export function toast(msg, bad = false) {
  const t = document.getElementById("toast");
  t.textContent = msg; t.className = "toast show" + (bad ? " bad" : "");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.className = "toast", bad ? 6000 : 3000);
}

/* Stroke icons (24x24 paths) */
const ICONS = {
  media: "M12 16V4M6 10l6-6 6 6M4 20h16", ai: "M12 3l2 5 5 2-5 2-2 5-2-5-5-2 5-2z", text: "M5 5h14M12 5v14",
  subs: "M3 5h18v14H3zM7 14h4M13 14h4", elements: "M4 4h7v7H4zM14 7.5a3.5 3.5 0 1 0 7 0a3.5 3.5 0 1 0-7 0M4 20l3.5-6 3.5 6z",
  audio: "M9 18V5l12-2v13M3 18a3 3 0 1 0 6 0a3 3 0 1 0-6 0M15 16a3 3 0 1 0 6 0a3 3 0 1 0-6 0", thumb: "M3 5h18v14H3zM3 16l5-5 4 4 3-3 6 6",
  tags: "M4 9h16M4 15h16M10 3L8 21M16 3l-2 18", publish: "M12 3v12M7 8l5-5 5 5M5 21h14",
  undo: "M9 14L4 9l5-5M4 9h10a6 6 0 0 1 0 12h-3", redo: "M15 14l5-5-5-5M20 9H10a6 6 0 0 0 0 12h3",
  play: "M7 4l13 8-13 8z", pause: "M7 4h4v16H7zM14 4h4v16h-4z", back: "M15 18l-6-6 6-6",
  split: "M12 3v18M5 8l-3 4 3 4M19 8l3 4-3 4", freeze: "M12 2v20M2 12h20M5 5l14 14M19 5L5 19", copy: "M8 8h12v12H8zM4 16V4h12",
  trash: "M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3", left: "M15 18l-6-6 6-6", right: "M9 18l6-6-6-6",
};
export const Icon = ({ name, size = 20 }) => html`<svg aria-hidden="true" width=${size} height=${size} viewBox="0 0 24 24" fill="none"
  stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d=${ICONS[name] || ""} /></svg>`;
