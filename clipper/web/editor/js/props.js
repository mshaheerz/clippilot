/* Right-hand properties of what is selected: a video part (Transform, Animation, Adjust, Speed, Audio),
   a text, a subtitle line or a music track. Nothing selected: the project. */
import { html, useState } from "../vendor/preact-htm.js";
import { fmt } from "./util.js";

const Seg = ({ value, options, onPick, label }) => html`<div class="seg wrap" role="radiogroup" aria-label=${label}>
  ${options.map(([v, l]) => html`<button role="radio" aria-checked=${value === v} class=${value === v ? "on" : ""} onClick=${() => onPick(v)}>${l}</button>`)}
</div>`;

export const Slider = ({ label, value, min, max, step = 0.01, onChange, show }) => html`<label class="slider">
  <span>${label}<b>${show ? show(value) : value}</b></span>
  <input type="range" min=${min} max=${max} step=${step} value=${value} onChange=${e => onChange(+e.target.value)} />
</label>`;

const Num = ({ label, value, onChange, step = 0.1 }) => html`<label class="num"><span>${label}</span>
  <input class="input" type="number" step=${step} min="0" value=${(+value).toFixed(2)} onChange=${e => onChange(Math.max(0, +e.target.value || 0))} /></label>`;

export function Props(ctx) {
  const { proj, sel } = ctx;
  const list = sel && { clip: proj.clips, text: proj.texts, sub: proj.subs, audio: proj.audio }[sel.kind];
  const item = list && list.find(x => x.id === sel.id);
  if (!item) return html`<div class="props"><div class="props-title">Project</div>
    <p class="note">Click a part of the video, a text or a subtitle to change it. Space plays, S splits, Delete removes, Ctrl+Z undoes.</p>
    <p class="note">Length ${fmt(ctx.dur)} · ${proj.clips.length} part(s) · ${proj.texts.length} text(s) · ${proj.subs.length} subtitle line(s)</p>
  </div>`;
  const set = fn => ctx.change(p => { const l = { clip: p.clips, text: p.texts, sub: p.subs, audio: p.audio }[sel.kind]; const o = l.find(x => x.id === sel.id); if (o) fn(o); });
  if (sel.kind === "clip") return html`<${ClipProps} c=${item} set=${set} />`;
  if (sel.kind === "text") return html`<${TextProps} x=${item} set=${set} />`;
  if (sel.kind === "sub") return html`<div class="props"><div class="props-title">Subtitle line</div>
    <label class="field"><span>Text</span><textarea class="input" rows="3" value=${item.text} onChange=${e => set(o => o.text = e.target.value)}></textarea></label>
    <div class="row"><${Num} label="Start" value=${item.start} onChange=${v => set(o => o.start = Math.min(v, o.end - 0.1))} />
      <${Num} label="End" value=${item.end} onChange=${v => set(o => o.end = Math.max(v, o.start + 0.1))} /></div></div>`;
  return html`<div class="props"><div class="props-title">Music</div>
    <${Slider} label="Volume" value=${item.volume} min="0" max="1.5" onChange=${v => set(o => o.volume = v)} show=${v => Math.round(v * 100) + "%"} />
    <label class="check"><input type="checkbox" checked=${item.duck} onChange=${e => set(o => o.duck = e.target.checked)} /> Lower the music when someone speaks</label>
    <div class="row"><${Num} label="Starts at" value=${item.start} onChange=${v => set(o => o.start = v)} />
      <${Num} label="From (in file)" value=${item.in} onChange=${v => set(o => o.in = Math.min(v, o.out - 0.1))} /></div>
    <${Num} label="Until (in file)" value=${item.out} onChange=${v => set(o => o.out = Math.max(v, o.in + 0.1))} /></div>`;
}

const CLIP_TABS = ["Transform", "Animation", "Adjust", "Speed", "Audio"];

function ClipProps({ c, set }) {
  const [tab, setTab] = useState("Transform");
  return html`<div class="props">
    <div class="props-title">${c.freeze ? "Freeze frame" : "Video part"} <span class="note">${fmt(c.in)}–${fmt(c.out)}</span></div>
    <div class="tabs" role="tablist">${CLIP_TABS.map(x => html`<button role="tab" aria-selected=${tab === x} class=${tab === x ? "on" : ""} onClick=${() => setTab(x)}>${x}</button>`)}</div>
    ${tab === "Transform" && html`<div class="stack">
      <div class="grid2">${[["fill", "Fill"], ["fit", "Fit"], ["blur", "Fit + blur"], ["face", "Face follow"]].map(([v, l]) => html`
        <button class=${"tile" + (c.mode === v ? " on" : "")} aria-pressed=${c.mode === v} onClick=${() => set(o => o.mode = v)}>${l}</button>`)}</div>
      <p class="note">${{ fill: "Fills the frame, crops the sides.", fit: "Whole picture, black bars.", blur: "Whole picture over a blurred copy.",
        face: "Follows the speaker's face (or splits a face-cam) on export. 9:16 only." }[c.mode]}</p>
      <div class="label">Flip and rotate</div>
      <div class="row">
        <button class=${"btn" + (c.flip_h ? " on" : "")} aria-pressed=${c.flip_h} onClick=${() => set(o => o.flip_h = !o.flip_h)}>Flip ↔</button>
        <button class=${"btn" + (c.flip_v ? " on" : "")} aria-pressed=${c.flip_v} onClick=${() => set(o => o.flip_v = !o.flip_v)}>Flip ↕</button>
        <button class="btn" onClick=${() => set(o => o.rotate = ((o.rotate || 0) + 90) % 360)}>Rotate ${c.rotate || 0}°</button>
      </div></div>`}
    ${tab === "Animation" && html`<div class="stack">
      <${Slider} label="Fade in" value=${c.fade_in} min="0" max="3" step="0.1" onChange=${v => set(o => o.fade_in = v)} show=${v => v ? v.toFixed(1) + " s" : "off"} />
      <${Slider} label="Fade out" value=${c.fade_out} min="0" max="3" step="0.1" onChange=${v => set(o => o.fade_out = v)} show=${v => v ? v.toFixed(1) + " s" : "off"} />
      <p class="note">Fades to black and back (picture and sound). Text animations are on each text.</p></div>`}
    ${tab === "Adjust" && html`<div class="stack">
      <${Slider} label="Brightness" value=${c.brightness} min="-0.5" max="0.5" onChange=${v => set(o => o.brightness = v)} show=${v => Math.round(v * 100)} />
      <${Slider} label="Contrast" value=${c.contrast} min="0.5" max="2" onChange=${v => set(o => o.contrast = v)} show=${v => Math.round(v * 100) + "%"} />
      <${Slider} label="Saturation" value=${c.saturation} min="0" max="2" onChange=${v => set(o => o.saturation = v)} show=${v => Math.round(v * 100) + "%"} />
      <button class="btn ghost" onClick=${() => set(o => { o.brightness = 0; o.contrast = 1; o.saturation = 1; })}>Reset</button></div>`}
    ${tab === "Speed" && html`<div class="stack">
      ${c.freeze ? html`<${Slider} label="Hold for" value=${c.freeze} min="0.5" max="10" step="0.5" onChange=${v => set(o => o.freeze = v)} show=${v => v + " s"} />`
        : html`<${Seg} label="Speed" value=${c.speed} options=${[[0.5, "0.5×"], [0.75, "0.75×"], [1, "1×"], [1.25, "1.25×"], [1.5, "1.5×"], [2, "2×"]]}
          onPick=${v => set(o => o.speed = v)} />`}</div>`}
    ${tab === "Audio" && html`<div class="stack">
      <${Slider} label="Volume" value=${c.volume} min="0" max="2" onChange=${v => set(o => o.volume = v)} show=${v => Math.round(v * 100) + "%"} />
      <label class="check"><input type="checkbox" checked=${c.mute} onChange=${e => set(o => o.mute = e.target.checked)} /> Mute this part</label></div>`}
  </div>`;
}

export const STYLE_NAMES = [["outline", "Outline"], ["highlight", "Highlight"], ["box", "Label box"], ["neon", "Neon"], ["plain", "Plain"]];

function TextProps({ x, set }) {
  return html`<div class="props">
    <div class="props-title">Text</div>
    <label class="field"><span>Words</span><textarea class="input" rows="2" value=${x.text} onChange=${e => set(o => o.text = e.target.value)}></textarea></label>
    <div class="label">Style</div>
    <div class="grid2">${STYLE_NAMES.map(([v, l]) => html`<button class=${`tile tx-prev tx-${v}` + (x.style === v ? " on" : "")} aria-pressed=${x.style === v}
      onClick=${() => set(o => o.style = v)}>${l}</button>`)}</div>
    <${Slider} label="Size" value=${x.size} min="24" max="200" step="1" onChange=${v => set(o => o.size = v)} />
    <label class="field row"><span>Colour</span><input type="color" value=${x.color} onChange=${e => set(o => o.color = e.target.value.toUpperCase())} /></label>
    <div class="label">Animation</div>
    <${Seg} label="Animation" value=${x.anim} options=${[["none", "None"], ["fade", "Fade"], ["pop", "Pop"], ["slide", "Slide up"], ["zoom", "Zoom"]]} onPick=${v => set(o => o.anim = v)} />
    <div class="row"><${Num} label="Start" value=${x.start} onChange=${v => set(o => o.start = Math.min(v, o.end - 0.1))} />
      <${Num} label="End" value=${x.end} onChange=${v => set(o => o.end = Math.max(v, o.start + 0.1))} /></div>
    <p class="note">Drag the text on the picture to move it.</p>
  </div>`;
}
