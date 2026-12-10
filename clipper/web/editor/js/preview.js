/* Live preview: plays the timeline part by part in one <video>, with text, subtitles and elements drawn
   on top as HTML (the export draws the same with ffmpeg + libass). Texts can be dragged into place. */
import { html, useState, useEffect, useRef } from "../vendor/preact-htm.js";
import { at, clipDur, clamp, fmt, CANVAS, Icon } from "./util.js";

const src = id => "/editor/media/" + encodeURIComponent(id);
const FIT = { fill: "cover", face: "cover", fit: "contain", blur: "contain" };

export function Preview({ proj, t, setT, playing, setPlaying, sel, setSel, change, dur }) {
  const vid = useRef(null), box = useRef(null), wrap = useRef(null), music = useRef({});
  const [w, setW] = useState(300);
  const [drag, setDrag] = useState(null);   // {id, x, y} while dragging a text
  const live = useRef({ t, proj, playing });
  live.current = { t, proj, playing };
  const cur = at(proj, t);
  const clip = cur && cur.clip;
  const [W, H] = CANVAS[proj.canvas];

  useEffect(() => {  // the biggest W:H box that fits
    const fit = () => {
      const el = wrap.current;
      if (!el) return;
      const ww = el.clientWidth - 28, wh = el.clientHeight - 28;
      setW(Math.max(80, Math.min(ww, wh * W / H)));
    };
    const ro = new ResizeObserver(fit);
    ro.observe(wrap.current);
    fit();
    return () => ro.disconnect();
  }, [W, H]);

  /* when paused: show the frame at t */
  useEffect(() => {
    const v = vid.current;
    if (!v || playing || !clip) return;
    const want = src(clip.media);
    if (!v.src.endsWith(want)) v.src = want;
    const go = () => { try { v.currentTime = cur.local; } catch (e) { /* not ready */ } };
    if (v.readyState >= 1) go(); else v.addEventListener("loadedmetadata", go, { once: true });
    Object.values(music.current).forEach(a => a && a.pause());
  }, [t, playing, clip && clip.media, clip && clip.in, clip && clip.out, proj.clips.length]);

  /* when playing: drive t from the video, step to the next part at the end of each */
  useEffect(() => {
    if (!playing) { vid.current && vid.current.pause(); return; }
    const v = vid.current;
    let raf, idx = -1, frozenAt = 0, stopped = false;
    if (live.current.t >= dur - 0.05) setT(0);

    function load(i, startT) {
      const p = live.current.proj, c = p.clips[i];
      idx = i;
      if (!c) { setPlaying(false); return; }
      const begin = p.clips.slice(0, i).reduce((a, x) => a + clipDur(x), 0);
      const local = c.freeze ? c.in : c.in + Math.max(0, startT - begin) * (c.speed || 1);
      const want = src(c.media);
      const start = () => {
        if (stopped) return;
        v.currentTime = local;
        v.playbackRate = c.speed || 1;
        v.volume = clamp(c.volume ?? 1, 0, 1);
        v.muted = !!c.mute;
        if (c.freeze) { v.pause(); frozenAt = performance.now() - Math.max(0, startT - begin) * 1000; }
        else v.play().catch(() => setPlaying(false));
      };
      if (!v.src.endsWith(want)) { v.src = want; v.addEventListener("loadedmetadata", start, { once: true }); }
      else start();
    }
    function tick() {
      const p = live.current.proj, c = p.clips[idx];
      if (c) {
        const begin = p.clips.slice(0, idx).reduce((a, x) => a + clipDur(x), 0);
        let nt, end = false;
        if (c.freeze) { nt = begin + (performance.now() - frozenAt) / 1000; end = nt >= begin + c.freeze; }
        else { nt = begin + (v.currentTime - c.in) / (c.speed || 1); end = v.currentTime >= c.out - 0.02 || v.ended; }
        if (end) { nt = begin + clipDur(c); if (idx + 1 < p.clips.length) load(idx + 1, nt); else { setT(nt); setPlaying(false); return; } }
        setT(nt);
        syncMusic(p, nt);
      }
      raf = requestAnimationFrame(tick);
    }
    const a = at(live.current.proj, live.current.t >= dur - 0.05 ? 0 : live.current.t);
    if (a) load(a.index, live.current.t >= dur - 0.05 ? 0 : live.current.t);
    raf = requestAnimationFrame(tick);
    return () => { stopped = true; cancelAnimationFrame(raf); v.pause(); Object.values(music.current).forEach(m => m && m.pause()); };
  }, [playing]);

  function syncMusic(p, nt) {
    for (const m of p.audio || []) {
      const el = music.current[m.id];
      if (!el) continue;
      const inside = nt >= m.start && nt < m.start + (m.out - m.in);
      el.volume = clamp(m.volume, 0, 1);
      if (inside && el.paused) { el.currentTime = m.in + (nt - m.start); el.play().catch(() => {}); }
      if (!inside && !el.paused) el.pause();
    }
  }

  /* drag a text on the picture */
  function down(e, tx) {
    e.preventDefault(); e.stopPropagation();
    setSel({ kind: "text", id: tx.id });
    const r = box.current.getBoundingClientRect();
    const move = ev => setDrag({ id: tx.id, x: clamp((ev.clientX - r.left) / r.width, 0, 1), y: clamp((ev.clientY - r.top) / r.height, 0, 1) });
    const up = ev => {
      window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up);
      const x = clamp((ev.clientX - r.left) / r.width, 0, 1), y = clamp((ev.clientY - r.top) / r.height, 0, 1);
      setDrag(null);
      if (Math.abs(x - tx.x) > 0.005 || Math.abs(y - tx.y) > 0.005) change(p => { const o = p.texts.find(z => z.id === tx.id); if (o) { o.x = +x.toFixed(3); o.y = +y.toFixed(3); } });
    };
    window.addEventListener("pointermove", move); window.addEventListener("pointerup", up);
  }

  const vstyle = clip ? {
    objectFit: FIT[clip.mode] || "cover",
    filter: `brightness(${1 + (clip.brightness || 0)}) contrast(${clip.contrast ?? 1}) saturate(${clip.saturation ?? 1})`,
    transform: `rotate(${clip.rotate || 0}deg) scale(${clip.flip_h ? -1 : 1}, ${clip.flip_v ? -1 : 1})`,
  } : {};
  const texts = (proj.texts || []).filter(x => t >= x.start && t < x.end);
  const sub = (proj.subs || []).find(x => t >= x.start && t < x.end);
  const el = proj.elements || {};

  return html`<div class="preview">
    <div class="canvas-wrap" ref=${wrap}>
      <div class="canvas" ref=${box} style=${{ width: w + "px", height: w * H / W + "px" }} onPointerDown=${() => clip && setSel({ kind: "clip", id: clip.id })}>
        ${clip ? html`<video ref=${vid} style=${vstyle} playsinline preload="auto"></video>` : html`<div class="empty-canvas">Add a video from Media</div>`}
        ${clip && clip.mode === "blur" ? html`<span class="badge">Blurred sides on export</span>` : null}
        ${clip && clip.mode === "face" ? html`<span class="badge">Face follow on export</span>` : null}
        ${texts.map(x => {
          const pos = drag && drag.id === x.id ? drag : x;
          return html`<div key=${x.id + ":" + x.start} class=${`tx tx-${x.style} anim-${x.anim}` + (sel && sel.id === x.id ? " selected" : "")}
            style=${{ left: pos.x * 100 + "%", top: pos.y * 100 + "%", fontSize: x.size * w / 1080 + "px",
              color: ["highlight", "neon"].includes(x.style) ? undefined : x.color }}
            onPointerDown=${e => down(e, x)}>${x.text}</div>`;
        })}
        ${sub ? html`<div class=${"sub sub-" + (proj.subs_style || "bold")} style=${{ fontSize: 70 * w / 1080 + "px" }}>${sub.text}</div>` : null}
        ${el.watermark ? html`<div class="wm" style=${{ fontSize: 34 * w / 1080 + "px" }}>${el.watermark}</div>` : null}
        ${el.end_card && t >= dur - 2.5 ? html`<div class="tx tx-box anim-pop" style=${{ left: "50%", top: "50%", fontSize: 76 * w / 1080 + "px" }}>${el.end_card}</div>` : null}
        ${el.progress_bar ? html`<div class="pbar" style=${{ width: (dur ? t / dur * 100 : 0) + "%" }}></div>` : null}
      </div>
    </div>
    ${(proj.audio || []).map(m => html`<audio key=${m.id} ref=${a => music.current[m.id] = a} src=${src(m.media)} preload="auto"></audio>`)}
    <div class="transport">
      <button class="icon-btn" aria-label="To start" onClick=${() => { setPlaying(false); setT(0); }}><${Icon} name="left" /></button>
      <button class="play-btn" aria-label=${playing ? "Pause (Space)" : "Play (Space)"} onClick=${() => setPlaying(!playing)}>
        <${Icon} name=${playing ? "pause" : "play"} size=${22} /></button>
      <button class="icon-btn" aria-label="To end" onClick=${() => { setPlaying(false); setT(dur); }}><${Icon} name="right" /></button>
      <span class="time">${fmt(t)} <span class="dim">/ ${fmt(dur)}</span></span>
    </div>
  </div>`;
}
