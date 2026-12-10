/* Elements: channel watermark, progress bar, end card (drawn the same way on export). */
import { html } from "../../vendor/preact-htm.js";

export function ElementsTool({ proj, change }) {
  const el = proj.elements;
  return html`<div class="stack">
    <label class="field"><span>Channel watermark (small text at the bottom)</span>
      <input class="input" maxlength="60" placeholder="e.g. KERALA KAALAM" value=${el.watermark}
        onChange=${e => change(p => p.elements.watermark = e.target.value)} /></label>
    <label class="check"><input type="checkbox" checked=${el.progress_bar}
      onChange=${e => change(p => p.elements.progress_bar = e.target.checked)} /> Progress bar at the bottom (keeps people watching)</label>
    <label class="field"><span>End card (last 2.5 seconds)</span>
      <input class="input" maxlength="80" placeholder="e.g. Follow for part 2" value=${el.end_card}
        onChange=${e => change(p => p.elements.end_card = e.target.value)} /></label>
    <p class="note">Big words on top of the video are in Text; captions of the speech are in Subtitles.</p>
  </div>`;
}
