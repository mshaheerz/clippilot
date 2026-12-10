/* The editor screen: project state (undo/redo, autosave), selection, playback time, jobs. */
import { html, useState, useEffect, useRef, useCallback } from "../vendor/preact-htm.js";
import { api, toast, total, at, uid, clamp, Icon } from "./util.js";
import { Logo } from "./home.js";
import { Preview } from "./preview.js";
import { Timeline } from "./timeline.js";
import { Props } from "./props.js";
import { TOOLS } from "./tools/index.js";

const JOB_FIELDS = { subtitles: ["subs"], hashtags: ["meta"], thumbnail: ["thumb"], export: ["export"] };

export function Editor({ id }) {
  const [proj, setProj] = useState(null);
  const [media, setMedia] = useState({});
  const [tool, setTool] = useState("media");
  const [sel, setSel] = useState(null);           // {kind: clip|text|sub|audio, id}
  const [t, setT] = useState(0);                  // playhead (s)
  const [playing, setPlaying] = useState(false);
  const [job, setJob] = useState(null);
  const [saved, setSaved] = useState("saved");
  const hist = useRef({ undo: [], redo: [] });
  const saveTimer = useRef(null);
  const projRef = useRef(null);
  projRef.current = proj;

  const load = useCallback(async () => {
    const r = await api("/api/editor/project?id=" + id);
    setProj(r.project); setMedia(r.media);
    if (r.job && r.job.state === "running") pollJob();
    return r;
  }, [id]);
  useEffect(() => { load().catch(e => { toast(e.message, true); location.hash = "#home"; }); }, [load]);

  const save = useCallback(async () => {
    clearTimeout(saveTimer.current);
    const p = projRef.current;
    if (!p) return;
    setSaved("saving");
    try {
      const r = await api("/api/editor/project/save", { id, project: p });
      setProj(prev => ({ ...prev, updated: r.updated })); setSaved("saved");
    }
    catch (e) { setSaved("error"); toast("Not saved: " + e.message, true); }
  }, [id]);

  /* change(fn): copy, apply fn, remember for undo, autosave */
  const change = useCallback((fn, keepRedo = false) => {
    setProj(prev => {
      const next = structuredClone(prev);
      fn(next);
      hist.current.undo.push(JSON.stringify(prev));
      if (hist.current.undo.length > 100) hist.current.undo.shift();
      if (!keepRedo) hist.current.redo = [];
      return next;
    });
    setSaved("unsaved");
    clearTimeout(saveTimer.current);
    saveTimer.current = setTimeout(save, 900);
  }, [save]);

  const undo = () => {
    const u = hist.current.undo.pop();
    if (!u) return;
    hist.current.redo.push(JSON.stringify(projRef.current));
    setProj(JSON.parse(u)); setSaved("unsaved");
    clearTimeout(saveTimer.current); saveTimer.current = setTimeout(save, 900);
  };
  const redo = () => {
    const r = hist.current.redo.pop();
    if (!r) return;
    hist.current.undo.push(JSON.stringify(projRef.current));
    setProj(JSON.parse(r)); setSaved("unsaved");
    clearTimeout(saveTimer.current); saveTimer.current = setTimeout(save, 900);
  };

  /* Jobs (export, subtitles, hashtags, thumbnail): run on the PC, then reload only what they change. */
  const pollRef = useRef(false);
  async function pollJob() {
    if (pollRef.current) return;
    pollRef.current = true;
    try {
      for (;;) {
        const { job: j } = await api("/api/editor/job?id=" + id);
        setJob(j);
        if (j.state !== "running") {
          if (j.state === "failed") toast(j.error || "The job failed", true);
          const r = await api("/api/editor/project?id=" + id);
          setMedia(r.media);
          setProj(prev => {
            const next = structuredClone(prev);
            (JOB_FIELDS[j.action] || []).forEach(k => next[k] = r.project[k]);
            return next;
          });
          if (j.state === "done") toast({ export: "Exported: it's in Clips and ready to upload.", subtitles: "Subtitles added.",
            hashtags: "Title and hashtags written.", thumbnail: "Thumbnail ready." }[j.action] || "Done.");
          return j;
        }
        await new Promise(r => setTimeout(r, 1000));
      }
    } finally { pollRef.current = false; }
  }
  async function runJob(action, args = {}) {
    await save();
    try {
      await api("/api/editor/job", { id, action, args });
      setJob({ action, state: "running", step: "starting" });
      return await pollJob();
    } catch (e) { toast(e.message, true); }
  }

  /* timeline edits used by the toolbar and the keyboard */
  const edits = {
    split() {
      const a = at(projRef.current, t);
      if (!a || a.clip.freeze || a.local <= a.clip.in + 0.05 || a.local >= a.clip.out - 0.05) return toast("Move the playhead inside a video part to split.", true);
      change(p => {
        const c = p.clips[a.index];
        const b = { ...c, id: uid(), in: a.local };
        c.out = a.local;
        p.clips.splice(a.index + 1, 0, b);
      });
    },
    freeze() {
      const a = at(projRef.current, t);
      if (!a) return;
      change(p => {
        const c = p.clips[a.index];
        const fr = { ...c, id: uid(), in: a.local, out: a.local + 0.1, freeze: 2, fade_in: 0, fade_out: 0 };
        if (c.freeze || a.local <= c.in + 0.05) p.clips.splice(a.index, 0, fr);
        else if (a.local >= c.out - 0.05) p.clips.splice(a.index + 1, 0, fr);
        else { const b = { ...c, id: uid(), in: a.local }; c.out = a.local; p.clips.splice(a.index + 1, 0, fr, b); }
      });
    },
    duplicate() {
      if (!sel) return;
      change(p => {
        const list = { clip: p.clips, text: p.texts, sub: p.subs, audio: p.audio }[sel.kind];
        const i = list.findIndex(x => x.id === sel.id);
        if (i < 0) return;
        const copy = { ...list[i], id: uid() };
        if (sel.kind !== "clip") { const d = copy.end ? copy.end - copy.start : 0; copy.start = (copy.end || copy.start) + 0.1; if (copy.end) copy.end = copy.start + d; }
        list.splice(i + 1, 0, copy);
      });
    },
    remove() {
      if (!sel) return;
      change(p => {
        const key = { clip: "clips", text: "texts", sub: "subs", audio: "audio" }[sel.kind];
        p[key] = p[key].filter(x => x.id !== sel.id);
      });
      setSel(null);
    },
    move(dir) {
      if (!sel || sel.kind !== "clip") return;
      change(p => {
        const i = p.clips.findIndex(c => c.id === sel.id), j = i + dir;
        if (i < 0 || j < 0 || j >= p.clips.length) return;
        [p.clips[i], p.clips[j]] = [p.clips[j], p.clips[i]];
      });
    },
  };

  useEffect(() => {
    const key = e => {
      if (/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) return;
      if (e.key === " ") { e.preventDefault(); setPlaying(x => !x); }
      else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") { e.preventDefault(); e.shiftKey ? redo() : undo(); }
      else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "y") { e.preventDefault(); redo(); }
      else if (e.key === "s" || e.key === "S") edits.split();
      else if (e.key === "Delete" || e.key === "Backspace") edits.remove();
      else if (e.key === "ArrowLeft") setT(x => Math.max(0, x - (e.shiftKey ? 1 : 1 / 30)));
      else if (e.key === "ArrowRight") setT(x => Math.min(total(projRef.current), x + (e.shiftKey ? 1 : 1 / 30)));
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  });
  useEffect(() => {
    const flush = () => { if (saved !== "saved") save(); };
    window.addEventListener("beforeunload", flush);
    return () => window.removeEventListener("beforeunload", flush);
  }, [saved, save]);

  if (!proj) return html`<p class="boot">Opening the project…</p>`;
  const dur = total(proj);
  const Tool = TOOLS.find(x => x.key === tool);
  const ctx = { id, proj, media, setMedia, change, sel, setSel, t: clamp(t, 0, dur), setT, playing, setPlaying, job, runJob, save, edits, dur, setTool };
  const exportStale = proj.export && proj.export.at && proj.updated > proj.export.at;

  return html`<div class="ed">
    <header class="topbar">
      <a class="brand" href="#home" title="Back to Editing home" onClick=${() => save()}><${Logo} />ClipPilot</a>
      <span class="crumb">/</span>
      <label class="sr" for="pname">Project name</label>
      <input id="pname" class="name-input" value=${proj.name} onChange=${e => change(p => p.name = e.target.value || "Untitled")} />
      <span class=${"saved " + saved}>${{ saved: "Saved", saving: "Saving…", unsaved: "Unsaved", error: "Not saved" }[saved]}</span>
      <div class="top-actions">
        <button class="icon-btn" aria-label="Undo (Ctrl+Z)" title="Undo (Ctrl+Z)" onClick=${undo} disabled=${!hist.current.undo.length}><${Icon} name="undo" /></button>
        <button class="icon-btn" aria-label="Redo (Ctrl+Y)" title="Redo (Ctrl+Y)" onClick=${redo} disabled=${!hist.current.redo.length}><${Icon} name="redo" /></button>
        <label class="sr" for="canvas">Canvas size</label>
        <select id="canvas" class="input" value=${proj.canvas} onChange=${e => change(p => p.canvas = e.target.value)}>
          <option value="9:16">9:16 Shorts / Reels</option><option value="1:1">1:1 Square</option><option value="16:9">16:9 YouTube</option>
        </select>
        <button class="btn" onClick=${() => setTool("publish")}>Publish</button>
        <button class="btn primary" disabled=${job && job.state === "running"} onClick=${() => runJob("export")}>
          ${job && job.state === "running" && job.action === "export" ? `Exporting ${job.pct ? Math.round(job.pct) + "%" : "…"}` : exportStale ? "Export again" : "Export MP4"}</button>
      </div>
    </header>
    ${job && job.state === "running" ? html`<div class="jobbar"><span class="spin"></span>${job.step}${job.pct != null ? ` · ${Math.round(job.pct)}%` : ""}</div>` : null}
    <div class="ed-body">
      <nav class="rail" aria-label="Editor tools">
        ${TOOLS.map(x => html`<button class=${"rail-btn" + (tool === x.key ? " on" : "")} aria-pressed=${tool === x.key}
          onClick=${() => setTool(x.key)}><${Icon} name=${x.icon} /><span>${x.label}</span></button>`)}
      </nav>
      <aside class="toolpane" aria-label=${Tool.label}>
        <h2>${Tool.title || Tool.label}</h2>
        <${Tool.C} ...${ctx} />
      </aside>
      <section class="stage">
        <${Preview} ...${ctx} />
      </section>
      <aside class="propspane"><${Props} ...${ctx} /></aside>
    </div>
    <${Timeline} ...${ctx} />
  </div>`;
}
