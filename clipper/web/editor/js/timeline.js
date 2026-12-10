/* Timeline: ruler + Text, Video, Subtitles and Audio tracks. Drag edges to trim, drag blocks to move,
   click the ruler to move the playhead. Toolbar: split, freeze frame, duplicate, delete, reorder, zoom. */
import { html, useState, useEffect, useRef } from "../vendor/preact-htm.js";
import { clipDur, clamp, fmt, Icon } from "./util.js";

const LABEL_W = 76;

export function Timeline({ proj, media, t, setT, setPlaying, sel, setSel, change, edits, dur }) {
  const wrap = useRef(null);
  const [fitW, setFitW] = useState(800);
  const [zoom, setZoom] = useState(1);
  const [drag, setDrag] = useState(null);  // {kind, id, mode: move|l|r, d: seconds}
  useEffect(() => {
    const ro = new ResizeObserver(() => wrap.current && setFitW(wrap.current.clientWidth - LABEL_W - 24));
    ro.observe(wrap.current);
    return () => ro.disconnect();
  }, []);
  const span = Math.max(dur, 5) * 1.05;
  const pps = Math.max(4, fitW / span * zoom);
  const width = span * pps;

  function startDrag(e, kind, item, mode) {
    e.stopPropagation(); e.preventDefault();
    setSel({ kind, id: item.id });
    setPlaying(false);
    const x0 = e.clientX;
    let d = 0;
    const move = ev => { d = (ev.clientX - x0) / pps; setDrag({ kind, id: item.id, mode, d }); };
    const up = () => {
      window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up);
      setDrag(null);
      if (Math.abs(d) > 0.02 && !(kind === "clip" && mode === "move")) change(p => apply(p, kind, item.id, mode, d, media));
    };
    window.addEventListener("pointermove", move); window.addEventListener("pointerup", up);
  }
  const shown = (kind, it) => drag && drag.kind === kind && drag.id === it.id ? applyOne(structuredClone(it), kind, drag.mode, drag.d, media) : it;

  function seek(e) {
    const r = e.currentTarget.getBoundingClientRect();
    setPlaying(false);
    setT(clamp((e.clientX - r.left) / pps, 0, dur));
  }
  function dragHead(e) {
    e.preventDefault(); e.stopPropagation(); setPlaying(false);
    const r = e.currentTarget.parentElement.getBoundingClientRect();
    const move = ev => setT(clamp((ev.clientX - r.left) / pps, 0, dur));
    const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
    window.addEventListener("pointermove", move); window.addEventListener("pointerup", up);
  }

  let x = 0;
  const vclips = proj.clips.map(c => { const s = shown("clip", c); const o = { c: s, start: x, d: clipDur(s) }; x += o.d; return o; });
  const step = pps > 60 ? 1 : pps > 25 ? 2 : pps > 10 ? 5 : 10;
  const ticks = [];
  for (let s = 0; s <= span; s += step) ticks.push(s);
  const isSel = (kind, id) => sel && sel.kind === kind && sel.id === id;
  const block = (kind, it, cls, label, left, w, handles = true) => html`<div key=${it.id}
      class=${`blk ${cls}` + (isSel(kind, it.id) ? " on" : "")} style=${{ left: left * pps + "px", width: Math.max(6, w * pps) + "px" }}
      onPointerDown=${e => startDrag(e, kind, it, "move")} title=${label}>
      ${handles ? html`<span class="h l" onPointerDown=${e => startDrag(e, kind, it, "l")}></span>` : null}
      <span class="blk-label">${label}</span>
      ${handles ? html`<span class="h r" onPointerDown=${e => startDrag(e, kind, it, "r")}></span>` : null}
    </div>`;

  return html`<section class="timeline" aria-label="Timeline" ref=${wrap}>
    <div class="tl-tools">
      <button class="tbtn" onClick=${edits.split} title="Split at the playhead (S)"><${Icon} name="split" size=${16} />Split</button>
      <button class="tbtn" onClick=${edits.freeze} title="Hold this frame for 2 s"><${Icon} name="freeze" size=${16} />Freeze</button>
      <button class="tbtn" onClick=${edits.duplicate} disabled=${!sel}><${Icon} name="copy" size=${16} />Duplicate</button>
      <button class="tbtn danger" onClick=${edits.remove} disabled=${!sel} title="Delete (Del)"><${Icon} name="trash" size=${16} />Delete</button>
      <button class="tbtn" onClick=${() => edits.move(-1)} disabled=${!sel || sel.kind !== "clip"} aria-label="Move part left"><${Icon} name="left" size=${16} /></button>
      <button class="tbtn" onClick=${() => edits.move(1)} disabled=${!sel || sel.kind !== "clip"} aria-label="Move part right"><${Icon} name="right" size=${16} /></button>
      <span class="time">${fmt(t)} / ${fmt(dur)}</span>
      <label class="zoom">Zoom <input type="range" min="0.5" max="8" step="0.1" value=${zoom} onInput=${e => setZoom(+e.target.value)} /></label>
    </div>
    <div class="tl-scroll">
      <div class="tl-inner" style=${{ width: width + LABEL_W + "px" }}>
        <div class="ruler" style=${{ marginLeft: LABEL_W + "px", width: width + "px" }} onPointerDown=${seek}>
          ${ticks.map(s => html`<span key=${s} style=${{ left: s * pps + "px" }}>${fmt(s, false)}</span>`)}
        </div>
        <div class="tracks">
          <div class="track"><span class="tl-label">Text</span><div class="lane" style=${{ width: width + "px" }}>
            ${(proj.texts || []).map(it => { const s = shown("text", it); return block("text", it, "b-text", "T " + it.text, s.start, s.end - s.start); })}
          </div></div>
          <div class="track tall"><span class="tl-label">Video</span><div class="lane" style=${{ width: width + "px" }}>
            ${vclips.map(({ c, start, d }) => block("clip", c, "b-video" + (c.freeze ? " frz" : ""),
              c.freeze ? `Freeze ${c.freeze}s` : `${fmt(c.in, false)}–${fmt(c.out, false)}${c.speed !== 1 ? ` · ${c.speed}×` : ""}`, start, d, !c.freeze))}
          </div></div>
          <div class="track"><span class="tl-label">Subtitles</span><div class="lane" style=${{ width: width + "px" }}>
            ${(proj.subs || []).map(it => { const s = shown("sub", it); return block("sub", it, "b-sub", it.text, s.start, s.end - s.start); })}
          </div></div>
          <div class="track"><span class="tl-label">Audio</span><div class="lane" style=${{ width: width + "px" }}>
            ${(proj.audio || []).map(it => { const s = shown("audio", it); return block("audio", it, "b-audio", "♪ Music", s.start, s.out - s.in); })}
          </div></div>
          <div class="playhead" style=${{ left: LABEL_W + t * pps + "px" }}><span class="ph-grip" onPointerDown=${dragHead}></span></div>
        </div>
      </div>
    </div>
  </section>`;
}

/* The change a drag makes (also used for the live outline while dragging). */
function applyOne(it, kind, mode, d, media) {
  if (kind === "clip") {
    const sp = it.speed || 1, max = (media[it.media] && media[it.media].duration) || it.out + 3600;
    if (mode === "l") it.in = clamp(it.in + d * sp, 0, it.out - 0.1);
    if (mode === "r") it.out = clamp(it.out + d * sp, it.in + 0.1, max);
    return it;
  }
  if (kind === "audio") {
    if (mode === "move") it.start = Math.max(0, it.start + d);
    if (mode === "l") { const nd = clamp(d, -it.in, it.out - it.in - 0.1); it.in += nd; it.start = Math.max(0, it.start + nd); }
    if (mode === "r") it.out = Math.max(it.in + 0.1, it.out + d);
    return it;
  }
  if (mode === "move") { const len = it.end - it.start; it.start = Math.max(0, it.start + d); it.end = it.start + len; }
  if (mode === "l") it.start = clamp(it.start + d, 0, it.end - 0.1);
  if (mode === "r") it.end = Math.max(it.start + 0.1, it.end + d);
  return it;
}

function apply(p, kind, id, mode, d, media) {
  const list = { clip: p.clips, text: p.texts, sub: p.subs, audio: p.audio }[kind];
  const i = list.findIndex(x => x.id === id);
  if (i >= 0) list[i] = applyOne(list[i], kind, mode, d, media);
}
