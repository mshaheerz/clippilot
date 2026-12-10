/* AI tools: shortcuts to the jobs that run on the PC (Whisper, Claude, OpenCV face check). */
import { html } from "../../vendor/preact-htm.js";
import { uid } from "../util.js";

export function AiTool({ proj, change, runJob, job, setTool, t }) {
  const busy = job && job.state === "running";
  const items = [
    ["Auto subtitles", "Writes what is said as subtitle lines (Whisper on your PC).", () => setTool("subs")],
    ["Face follow on every part", "On export the crop follows the speaker's face, or splits a stream's face-cam over the game.",
      () => change(p => p.clips.forEach(c => { c.mode = "face"; }))],
    ["Title and hashtags", "Claude writes a title, a short description and 12 hashtags from the video.", () => runJob("hashtags")],
    ["AI thumbnail", "Finds the sharpest frames with a clear face and writes big thumbnail text.", () => { setTool("thumb"); runJob("thumbnail", { step: "pick" }); }],
    ["Hook text", "Puts the title as big text on the first 3 seconds.",
      () => change(p => p.texts.push({ id: uid(), text: p.meta.title || p.name, start: 0, end: 3, style: "box", size: 72, x: 0.5, y: 0.18, color: "#FFFFFF", anim: "pop" }))],
    ["Subscribe end card", "A \"Follow for more\" card over the last 2.5 seconds.", () => change(p => p.elements.end_card = p.elements.end_card || "Follow for more")],
  ];
  return html`<div class="stack">
    ${items.map(([n, d, fn]) => html`<button class="ai-item" disabled=${busy} onClick=${fn}><b>${n}</b><span class="note">${d}</span></button>`)}
    <p class="note">All of this runs on this PC: no GPU and no paid image service needed. Claude is used through your Claude Code app.</p>
  </div>`;
}
