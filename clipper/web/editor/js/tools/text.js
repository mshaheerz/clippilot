/* Text: add a heading / subheading / body text at the playhead; list of the texts. */
import { html } from "../../vendor/preact-htm.js";
import { uid, fmt } from "../util.js";
import { STYLE_NAMES } from "../props.js";

const PRESETS = [
  ["Add heading", { size: 96, style: "outline", y: 0.2, anim: "pop" }, "big"],
  ["Add subheading", { size: 64, style: "box", y: 0.3, anim: "fade" }, "mid"],
  ["Add body text", { size: 44, style: "plain", y: 0.75, anim: "none" }, "small"],
];

export function TextTool({ proj, change, t, dur, setSel }) {
  function add(opt) {
    const id = uid();
    change(p => p.texts.push({ id, text: "Your text", start: +t.toFixed(2), end: +Math.min(t + 3, Math.max(dur, t + 0.5)).toFixed(2),
      x: 0.5, color: "#FFFFFF", ...opt }));
    setSel({ kind: "text", id });
  }
  return html`<div class="stack">
    ${PRESETS.map(([l, o, c]) => html`<button class=${"preset " + c} onClick=${() => add(o)}>${l}</button>`)}
    <div class="label">Quick styles</div>
    <div class="grid2">${STYLE_NAMES.slice(0, 4).map(([v, l]) => html`<button class=${`tile tx-prev tx-${v}`}
      onClick=${() => add({ size: 72, style: v, y: 0.25, anim: "pop" })}>${l}</button>`)}</div>
    <p class="note">Malayalam works too (Nirmala UI font). Texts are added at the playhead for 3 seconds.</p>
    ${proj.texts.length ? html`<div class="label">On this video</div>` : null}
    ${proj.texts.map(x => html`<button class="list-item" key=${x.id} onClick=${() => setSel({ kind: "text", id: x.id })}>
      <span class="note">${fmt(x.start)}</span> ${x.text}</button>`)}
  </div>`;
}
