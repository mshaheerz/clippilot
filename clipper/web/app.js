/* ClipPilot web panel. Plain JS, no build step. Every text that comes from a video (titles,
   channels, log lines) is put on the page with textContent, never as HTML. */
"use strict";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];

function h(tag, props = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "text") el.textContent = v;
    else if (k === "style" && typeof v === "object") Object.assign(el.style, v);
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const c of kids.flat()) if (c !== null && c !== undefined && c !== false) el.append(c instanceof Node ? c : String(c));
  return el;
}

const ACTORS = { "yt-dlp": "#FF7A4D", "Whisper": "#8FB8FF", "Claude": "#E0A3FF", "Codex": "#7DE3D3", "Antigravity": "#F2D16B", "OpenCode": "#A5A8FF", "ffmpeg": "#7FD8A4",
  "YouTube API": "#FF6B6B", "Instagram API": "#F59AD8", "Facebook API": "#7FA8FF", "TikTok API": "#9DE5E5",
  "ClipPilot": "#A9B0BD", "Voice": "#F5C46B", "Renderer": "#7FD8A4", "Trends": "#FF9F43" };
const actorColor = a => ACTORS[a] || (/chat/i.test(a || "") ? "#F5C46B" : "#C3A6FF");
const PLAT_SHORT = { youtube: "YT", instagram: "IG", facebook: "FB", tiktok: "TT" };
const WEIGHT_ROWS = [
  ["weight_heatmap", "\"Most replayed\" graph"], ["weight_comments", "Timestamps in top comments"],
  ["weight_chat", "Chat replay spikes (streams)"], ["weight_loudness", "Loud moments (audio peaks)"],
  ["weight_laughter", "Laughter / cheering"], ["weight_scenes", "Fast cuts (scene changes)"]];
const PART_NAMES = { heatmap: "Most replayed", comments: "Comment timestamps", chat: "Chat spikes",
  loudness: "Loud moments", laughter: "Laughter / cheering", scenes: "Fast cuts", claude: "Claude's rating" };

const S = { tab: "dashboard", status: null, clips: [], clipsAt: 0, settings: null, srcDraft: null, setDraft: null,
  clipFilter: "all", clipSearch: "", logKind: "all", logs: null, wasRunning: null, cur: null,
  create: null, cScript: null, cJson: false, cDirty: false };
const TABS = ["dashboard", "clips", "create", "sources", "settings", "logs"];

/* ---------------------------------------------------------------- api */
async function api(path, body) {
  const opt = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json", "X-ClipPilot": "1" },
    body: JSON.stringify(body) };
  let r;
  try { r = await fetch(path, opt); } catch (e) { throw new Error("The panel isn't reachable (is ClipPilot still running? Double-click ClipPilot to start it)"); }
  let data = {};
  try { data = await r.json(); } catch (e) { /* not JSON */ }
  if (r.status === 401 && path !== "/api/login") { showLogin(); throw new Error(data.error || "Enter your PIN first."); }
  if (data.error === "Unknown run kind") throw new Error("This panel is older than its buttons: close ClipPilot and start it again.");
  if (!r.ok || data.ok === false) throw new Error(data.error || `${r.status} ${r.statusText}`);
  return data;
}

let toastTimer;
function toast(msg, bad = false) {
  const t = $("#toast");
  t.textContent = msg; t.className = "toast show" + (bad ? " bad" : "");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.className = "toast", bad ? 7000 : 4000);
}
const run = (fn) => async (...a) => { try { await fn(...a); } catch (e) { toast(e.message, true); } };

function confirmBox(title, text, yes = "OK") {
  const d = $("#confirmDlg");
  $("#cTitle").textContent = title; $("#cText").textContent = text; $("#cYes").textContent = yes;
  d.returnValue = "";
  d.showModal();
  return new Promise(res => d.addEventListener("close", () => res(d.returnValue === "yes"), { once: true }));
}

/* ---------------------------------------------------------------- time */
const pad = n => String(n).padStart(2, "0");
function dur(s) { s = Math.max(0, Math.floor(s)); return s >= 3600 ? `${Math.floor(s / 3600)}:${pad(Math.floor(s % 3600 / 60))}:${pad(s % 60)}` : `${Math.floor(s / 60)}:${pad(s % 60)}`; }
const clock = t => { const d = new Date(t * 1000); return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`; };
const trunc = (s, n) => (s || "").length > n ? s.slice(0, n - 1) + "…" : (s || "");

/* ---------------------------------------------------------------- tabs */
function go(tab) {
  S.tab = tab;
  $$(".tab[data-tab]").forEach(b => { b.classList.toggle("on", b.dataset.tab === tab); b.setAttribute("aria-selected", b.dataset.tab === tab); });
  $$(".page").forEach(p => p.hidden = p.dataset.page !== tab);
  if (location.hash !== "#" + tab) history.replaceState(null, "", "#" + tab);
  if (tab === "clips" || tab === "dashboard" || tab === "create") loadClips();
  if (tab === "create") loadCreate();
  if (tab === "sources" || tab === "settings") loadSettings();
  if (tab === "logs") loadLogs(true);
}

/* ---------------------------------------------------------------- status + run bar + feed */
async function poll() {
  let next = 4000;
  try {
    const st = await api("/api/status");
    S.status = st;
    renderRunbar(st); renderFeed(st); renderDaily(st); renderCreateRun(st);
    if (S.wasRunning && !st.running) { loadClips(true); if (S.settings) loadSettings(true); if (S.create) loadCreate(true); }
    S.wasRunning = st.running;
    next = st.running ? 1500 : 4000;
    if (S.tab === "logs") loadLogs();
    if ((S.tab === "dashboard" || S.tab === "clips" || S.tab === "create") && Date.now() - S.clipsAt > 30000) loadClips();
  } catch (e) { $("#runStep").textContent = e.message; next = 5000; }
  setTimeout(poll, next);
}

function renderRunbar(st) {
  if (S.loginWait && st.login_result) {
    S.loginWait = false; toast(st.login_result.text, !st.login_result.ok);
    if (S.settings) loadSettings(true).catch(() => {});
  }
  const p = st.progress || {}, sp = $("#runSpin"), bar = $("#runBar"), fill = $("#runBarFill");
  $("#stopBtn").hidden = !st.running;
  $$("#autoBtn, #clipNowBtn, #trendBtn, #topicBtn").forEach(b => b.disabled = st.running);
  const sn = $("#staleNote"); sn.hidden = !st.stale;
  sn.textContent = st.stale ? "ClipPilot was updated after this panel started, so some buttons may not work: close ClipPilot and start it again." : "";
  $$("#cWrite, #cBoth, #cMake, #cMakePost, #cTrend").forEach(b => b.disabled = st.running);
  if (st.running) {
    sp.className = "spin on";
    let actor = "ClipPilot", step, detail = "", pct = null;
    if (p.running) { actor = p.actor || "ClipPilot"; step = p.step || "working"; detail = p.detail || ""; pct = p.pct; }
    else if (/Connect|Reconnect/.test(st.label)) { step = st.label; detail = "finish the login in the browser window on the PC"; }
    else if (st.lock) { step = "a run is going"; detail = `started ${st.lock.started}`; }
    else { step = "starting"; detail = "updating yt-dlp, loading Python"; }
    $("#runActor").textContent = actor + ":"; $("#runActor").style.color = actorColor(actor);
    $("#runStep").textContent = " " + step + ((pct || 0) >= 100 ? "" : "…");
    $("#runDetail").textContent = (pct != null && pct < 100 ? `${Math.round(pct)}%` + (detail ? " · " : "") : "") + detail
      + (!st.own && p.running ? "  ·  started by the schedule or command line" : "");
    bar.hidden = false;
    bar.classList.toggle("indet", pct == null);
    fill.style.width = pct == null ? "" : Math.min(100, pct) + "%";
    const parts = [];
    if (p.running && p.step_started) parts.push(`Step ${dur(st.now - p.step_started)}`);
    const t0 = st.own_started || (st.run_start ? Date.parse(st.run_start) / 1000 : null);
    if (t0) parts.push(`Run ${dur(st.now - t0)}`);
    $("#runTime").textContent = parts.join(" · ");
  } else {
    bar.hidden = true;
    $("#runActor").textContent = ""; $("#runTime").textContent = "";
    if (p.step && !p.stale) {
      const bad = /error|no clips|stopped/i.test(p.step);
      sp.className = "spin " + (bad ? "bad" : "ok");
      $("#runStep").textContent = `Idle · last run: ${p.step}`;
      const when = new Date((p.updated || 0) * 1000);
      $("#runDetail").textContent = `ended ${when.toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}. Make clips below, or wait for the daily run.`;
    } else if (p.stale) {
      sp.className = "spin bad";
      $("#runStep").textContent = "Idle · the last run stopped unexpectedly";
      $("#runDetail").textContent = `its last step was: ${p.step}. See Logs.`;
    } else {
      sp.className = "spin";
      $("#runStep").textContent = "Idle"; $("#runDetail").textContent = "Make clips below, or wait for the daily run.";
    }
  }
  $("#queueNote").textContent = `Queue: ${st.queue} link${st.queue === 1 ? "" : "s"} waiting (clipped first by the next daily run) · Twitch and Kick links need the creator's permission`;
}

let feedSig = "";
function renderFeed(st) {
  const evs = st.events || [], p = st.progress || {};
  const sig = JSON.stringify([evs.length, evs.length && evs[evs.length - 1].t, p.detail, p.pct, p.running, st.running]);
  if (sig === feedSig) return;
  feedSig = sig;
  const box = $("#feed"), atEnd = box.scrollHeight - box.scrollTop - box.clientHeight < 40;
  box.replaceChildren();
  if (!evs.length) box.append(h("div", { class: "list-empty", text: "Nothing yet. Paste a link or press Auto-find today: each step shows up here as it happens (yt-dlp, Whisper, Claude, ffmpeg, the uploads)." }));
  evs.forEach((e, i) => {
    const last = i === evs.length - 1, live = last && p.running && !p.stale;
    const end = last ? (live ? st.now : e.t) : evs[i + 1].t;
    const failed = /^(FAILED|stopped)/.test(e.step || "");
    const a = e.actor || "ClipPilot";
    let stTxt, stCol;
    if (live) { stTxt = p.pct != null && p.pct < 100 ? `${Math.round(p.pct)}%` : "…"; stCol = "var(--accent)"; }
    else if (failed) { stTxt = "✗"; stCol = "var(--bad)"; }
    else { stTxt = "✓" + (!last ? " " + dur(end - e.t) : ""); stCol = "var(--ok)"; }
    const detail = live ? p.detail : e.detail;
    box.append(h("div", { class: "ev" },
      h("span", { class: "av", style: { background: actorColor(a) }, text: a[0].toUpperCase(), "aria-hidden": "true" }),
      h("div", { class: "body" },
        h("div", { class: "who" }, h("b", { style: { color: actorColor(a) }, text: a }), h("span", { text: clock(e.t) })),
        h("div", { class: "txt" }, (e.step || "") + (live && (p.pct || 0) < 100 ? "…" : ""), detail ? h("small", { text: trunc(detail, 220) }) : null)),
      h("span", { class: "st", style: { color: stCol }, text: stTxt })));
  });
  if (atEnd || st.running) box.scrollTop = box.scrollHeight;
}

function renderDaily(st) {
  const s = st.schedule || {};
  const el = $("#dailyText");
  if (!s.set_up) el.textContent = "Not set up. Turn it on in Settings.";
  else if (!s.enabled) el.textContent = `Off (would run at ${s.time}). Turn it on in Settings.`;
  else { el.replaceChildren(`Every day at ${s.time} · ${st.clips_per_day} clip${st.clips_per_day == 1 ? "" : "s"}`, h("br"), `Next: ${s.next || "-"}`); }
}

/* ---------------------------------------------------------------- make clips */
function bindMake() {
  $("#makeForm").addEventListener("submit", run(async ev => {
    ev.preventDefault();
    const url = $("#linkInput").value.trim();
    if (!url) { $("#linkInput").focus(); return toast("Paste a video link first.", true); }
    if (!await confirmBox("Clip this video now?", `${url}\n\nClipPilot downloads it, picks the best moment and makes a clip, then posts it per your Settings. This takes 5-20 minutes. Blocked channels are skipped. A video clipped before is cut again at a different moment (or skipped when every good moment is already a clip).`, "Clip it now")) return;
    await api("/api/run", { kind: "url", url });
    $("#linkInput").value = ""; toast("Started: watch Live activity."); poll1();
  }));
  $("#queueBtn").addEventListener("click", run(async () => {
    const url = $("#linkInput").value.trim();
    if (!url) { $("#linkInput").focus(); return toast("Paste a video link first.", true); }
    await api("/api/queue/add", { url });
    $("#linkInput").value = ""; toast("Added to the queue: the next daily run clips it first."); poll1();
    if (S.settings) loadSettings(true);
  }));
  $("#autoBtn").addEventListener("click", run(async () => {
    const cpd = S.status ? S.status.clips_per_day : 1;
    if (!await confirmBox("Find videos and make clips now?", `Searches for today's videos and makes ${cpd} clip(s), clipping queued links first, then posts them per your Settings. This can take 10-30 minutes.`, "Start")) return;
    await api("/api/run", { kind: "auto" });
    toast("Started: watch Live activity."); poll1();
  }));
  $("#trendBtn").addEventListener("click", run(async () => {
    if (!await confirmBox("Find what's trending and clip it?", "Ignores your topics and languages: looks at Google Trends (India), viral Kerala / India searches (most viewed this week) and your allowed creators, picks the hottest usable video and makes 1 clip, then posts it per your Settings. Blocked channels, ads, videos already used and (if on) the Creative Commons rule still apply. 10-30 minutes.", "Find trending")) return;
    await api("/api/run", { kind: "trending" });
    toast("Started: watch Live activity."); poll1();
  }));
  $("#topicForm").addEventListener("submit", run(async ev => {
    ev.preventDefault();
    const topic = $("#topicInput").value.trim(), nonCc = $("#nonCc").checked;
    if (topic.length < 3) { $("#topicInput").focus(); return toast("Type a subject first, e.g. a news story or trend.", true); }
    if (!await confirmBox(`Find a video about "${topic}" and clip it?`, "Searches recent videos about it (English + Malayalam, most viewed this week and newest), the AI keeps only the ones really about it, then 1 clip is made and posted per your Settings." + (nonCc ? "\n\nNon-Creative-Commons videos are allowed for this run: reposting them can get your channel a copyright strike." : ""), "Find & clip")) return;
    toast(`Starting Find & clip for "${topic}"…`);
    await api("/api/run", { kind: "topic", topic, include_non_cc: nonCc });
    $("#nonCc").checked = false; toast("Started: watch Live activity."); poll1();
  }));
  let cutsT = 0;
  $("#linkInput").addEventListener("input", () => {
    clearTimeout(cutsT);
    cutsT = setTimeout(async () => {
      const url = $("#linkInput").value.trim(), box = $("#cutsNote");
      if (!/^https?:\/\//.test(url)) { box.textContent = ""; return; }
      try {
        const r = await api("/api/cuts?url=" + encodeURIComponent(url));
        box.textContent = r.cuts.length ? `Already clipped ${r.cuts.length} time${r.cuts.length == 1 ? "" : "s"}: ` +
          r.cuts.map(c => `${dur(c.start)}-${dur(c.end)}${c.title ? ` (${c.title})` : ""}`).join(", ") +
          ". Clip it now cuts a different moment." : "";
      } catch (e) { box.textContent = ""; }
    }, 350);
  });
  $("#stopBtn").addEventListener("click", run(async () => {
    if (!await confirmBox("Stop the run?", "Stops the current run and everything it started (downloads, Whisper, ffmpeg). Clips already finished are kept.", "Stop run")) return;
    await api("/api/stop", {});
    toast("Stopped."); poll1();
  }));
}
const poll1 = () => setTimeout(async () => { try { const st = await api("/api/status"); S.status = st; renderRunbar(st); renderFeed(st); renderCreateRun(st); } catch (e) { /* next poll */ } }, 700);

/* ---------------------------------------------------------------- clips */
async function loadClips(force) {
  if (!force && Date.now() - S.clipsAt < 3000) return renderClips();
  S.clipsAt = Date.now();
  try { S.clips = (await api("/api/clips")).clips; } catch (e) { return; }
  renderClips();
}

function postChips(c, links = false) {
  if (!c.posts.length) return [h("span", { class: "chip", text: "Not posted" })];
  return c.posts.map(p => {
    const ok = p.status === "ok", label = `${PLAT_SHORT[p.platform] || p.platform} ${ok ? "✓" : "failed"}`;
    return links && ok && p.url ? h("a", { class: "chip ok", href: p.url, target: "_blank", rel: "noopener", text: label })
      : h("span", { class: "chip " + (ok ? "ok" : "bad"), text: label, title: p.error || "" });
  });
}
const scoreText = c => c.hype_score != null ? `Hype ${Math.round(c.hype_score)}` : c.score != null ? `Virality ${c.score}/10` : "";

function clipCard(c) {
  const img = h("img", { src: c.thumb, alt: "", loading: "lazy" });
  img.onerror = () => img.remove();
  return h("div", { class: "clip" },
    h("button", { class: "thumb", "aria-label": `Play: ${c.title}`, onclick: () => openPlayer(c) },
      img,
      c.hook ? h("span", { class: "hookcap", text: c.hook }) : null,
      h("span", { class: "play", "aria-hidden": "true" },
        svgPlay()),
      c.length ? h("span", { class: "len", text: dur(c.length) }) : null,
      c.hype_score != null ? h("span", { class: "hs", text: Math.round(c.hype_score) }) : null),
    h("div", { class: "t", text: c.title }),
    h("div", { class: "chips" }, c.created ? h("span", { class: "chip made", text: "Created" }) : null, postChips(c)),
    h("div", { class: "m", text: [c.date, c.channel, scoreText(c)].filter(Boolean).join(" · ") }));
}
function svgPlay() {
  const ns = "http://www.w3.org/2000/svg", s = document.createElementNS(ns, "svg");
  s.setAttribute("width", "44"); s.setAttribute("height", "44"); s.setAttribute("viewBox", "0 0 24 24");
  const c = document.createElementNS(ns, "circle"); c.setAttribute("cx", "12"); c.setAttribute("cy", "12"); c.setAttribute("r", "11"); c.setAttribute("fill", "rgba(0,0,0,.55)");
  const p = document.createElementNS(ns, "path"); p.setAttribute("d", "M10 8l6 4-6 4z"); p.setAttribute("fill", "#fff");
  s.append(c, p); return s;
}

function renderClips() {
  const latest = $("#latestClips");
  latest.replaceChildren(...(S.clips.length ? S.clips.slice(0, 3).map(clipCard)
    : [h("div", { class: "empty-big", text: "No clips yet." })]));
  const counts = { all: S.clips.length, waiting: 0, posted: 0, failed: 0, created: 0 };
  S.clips.forEach(c => { counts[c.state]++; if (c.created) counts.created++; });
  const names = { all: "All", waiting: "Waiting to publish", posted: "Posted", failed: "Failed", created: "Created" };
  const made = S.clips.filter(c => c.created);
  renderVideo(made);
  $("#createdClips").replaceChildren(...(made.length ? made.slice(0, 8).map(clipCard)
    : [h("div", { class: "empty-big", text: "Videos you make here show up here and in Clips." })]));
  const f = $("#clipFilters");
  f.replaceChildren(
    h("label", { for: "clipSearch", class: "sr", text: "Search clips" }),
    h("input", { id: "clipSearch", class: "input", placeholder: "Search title or channel…", value: S.clipSearch,
      oninput: e => { S.clipSearch = e.target.value; renderClipGrid(); } }),
    ...Object.keys(names).map(k => h("button", { class: "btn" + (S.clipFilter === k ? " on" : ""), text: `${names[k]} (${counts[k]})`,
      onclick: () => { S.clipFilter = k; renderClips(); } })));
  renderClipGrid();
}
function renderClipGrid() {
  const q = S.clipSearch.trim().toLowerCase();
  const list = S.clips.filter(c => (S.clipFilter === "all" || (S.clipFilter === "created" ? c.created : c.state === S.clipFilter))
    && (!q || (c.title + " " + c.channel + " " + c.source_title).toLowerCase().includes(q)));
  $("#allClips").replaceChildren(...(list.length ? list.map(clipCard) : [h("div", { class: "empty-big", text: "No clips here." })]));
}

function openPlayer(c) {
  S.cur = c;
  const v = $("#playerVideo");
  v.src = c.video;
  $("#pTitle").textContent = c.title;
  const meta = $("#pMeta");
  if (c.created) meta.replaceChildren([c.date, c.length ? dur(c.length) : "", "made in Create", c.topic ? `topic: ${trunc(c.topic, 80)}` : ""].filter(Boolean).join(" · "));
  else meta.replaceChildren([c.date, c.length ? dur(c.length) : ""].filter(Boolean).join(" · ") + " · from ",
    c.source_url ? h("a", { href: c.source_url, target: "_blank", rel: "noopener", text: c.source_title || "source" }) : (c.source_title || "?"),
    c.channel ? ` by ${c.channel}` : "");
  const hy = $("#pHype");
  hy.replaceChildren();
  if (c.hype_score != null) {
    hy.append(h("div", { class: "hype-score" }, h("b", { text: Math.round(c.hype_score) }), h("span", { class: "note", text: "hype score / 100" })));
    for (const [k, val] of Object.entries(c.hype_parts || {})) {
      hy.append(h("div", { class: "hbar" }, h("span", { text: PART_NAMES[k] || k }),
        h("div", { class: "tr" }, h("div", { style: { width: Math.max(2, Math.min(100, val)) + "%" } })), h("span", { text: Math.round(val) })));
    }
  } else if (c.score != null) hy.append(h("div", { class: "note", text: `Claude's virality rating: ${c.score}/10 (made before hype scores existed)` }));
  $("#pWhy").textContent = c.created ? "Created in ClipPilot with narration and animated scenes." : (c.signals.length ? `Picked because: ${c.signals.join(", ")}. ` : "") + (c.reason || "") + " Source credited in the description.";
  $("#pTags").replaceChildren(
    c.hashtags && c.hashtags.length ? h("div", {}, h("b", { text: "Hashtags: " }), h("span", { class: "hl", text: c.hashtags.join(" ") })) : "",
    c.yt_tags && c.yt_tags.length ? h("div", {}, h("b", { text: "YouTube search tags: " }), h("span", { class: "note", text: c.yt_tags.join(", ") })) : "",
    c.category ? h("div", {}, h("b", { text: "Category: " }), h("span", { class: "note", text: c.category })) : "");
  $("#pPosts").replaceChildren(...postChips(c, true));
  $("#pDownload").href = c.video + "?download=1";
  $("#pBlock").hidden = !c.channel || c.created;
  $("#pBlock").textContent = c.channel ? `Block ${trunc(c.channel, 28)}` : "Block this channel";
  $("#pPublish").textContent = c.posts.some(p => p.status === "ok") ? "Publish again" : "Publish";
  $("#pPublishNote").textContent = "";
  $("#player").showModal();
  v.play().catch(() => {});
}
async function publishClip(c) {
  const st = await ensureSettings();
  const on = st.platforms.filter(p => p.enabled).map(p => p.label);
  if (!st.config.upload || !on.length) { toast("Posting is off: turn on Post clips and a platform in Settings.", true); return false; }
  if (!await confirmBox("Publish this clip?", `Posts "${c.title}" to ${on.join(", ")}.\nYouTube privacy: ${st.config.privacy}.`, "Publish")) return false;
  await api("/api/clip/publish", { name: c.name });
  poll1();
  return true;
}
function bindPlayer() {
  const d = $("#player"), v = $("#playerVideo");
  d.addEventListener("close", () => { v.pause(); v.removeAttribute("src"); v.load(); });
  d.addEventListener("click", e => { if (e.target === d) d.close(); });
  $("#pClose").onclick = () => d.close();
  $("#pPublish").onclick = run(async () => {
    if (await publishClip(S.cur)) $("#pPublishNote").textContent = "Posting started: watch Live activity on the Dashboard.";
  });
  $("#pBlock").onclick = run(async () => {
    const ch = S.cur.channel;
    if (!await confirmBox("Block this channel?", `Never use videos from "${ch}" again?\n\nClips already made or posted are not touched.`, "Block")) return;
    const r = await api("/api/block", { channel: ch });
    toast(r.already ? `${ch} is already blocked.` : `Blocked: ${ch}`);
    if (S.settings) loadSettings(true);
  });
  $("#pDelete").onclick = run(async () => {
    if (!await confirmBox("Delete this clip?", `Moves "${S.cur.title}" out of the clips list (to output/_deleted/). Posts already made are not taken down. You can move the files back.`, "Delete")) return;
    await api("/api/clip/delete", { name: S.cur.name });
    d.close(); toast("Clip moved to output/_deleted/."); loadClips(true);
  });
}

/* ---------------------------------------------------------------- create */
const STYLE_NAMES = { mix: "Mix", illustrated: "Illustrated", motion: "Motion text", whiteboard: "Whiteboard",
  auto: "Auto (AI picks)", lowpoly: "3D Low-Poly", glow: "Flat Glow", sketch: "Sketchbook",
  map: "3D Map", pixel: "HD-2D Pixel", space: "Glossy Space", stick: "Stick Figures", vault: "Vault Game", director: "Director", story3d: "3D Story", toon: "Toon Story" };
const STYLE_NOTES = { mix: "The AI picks per scene", illustrated: "Flat cartoon scenes: places, people, weather",
  motion: "Big bold words, emoji, counters, colour", whiteboard: "Line drawings drawn by a pencil",
  auto: "The AI picks the style kit that suits the topic", lowpoly: "3D island world, trees, water, a little character, slow camera",
  glow: "Neon glowing icons on a dark background, bold captions", sketch: "Hand-drawn ink doodles on paper, marker highlights",
  map: "Tilted 3D relief map: pins drop, routes draw, the camera flies between places",
  pixel: "Pixel-art lantern town with bloom and depth blur, a pixel hero, RPG text windows",
  space: "Glossy rim-lit planets, glass orbs, warp jumps between scenes",
  stick: "A stick figure on a white page: points, shrugs, cheers, walks; wobbly hand-drawn lines",
  vault: "A 3D bank vault hides your topic's secret. The dial stops on three numbers the voice never says; viewers comment them",
  toon: "Cartoon short film with big-headed people, moonlit places, speaking faces and real sound effects: mystery, horror, folk tales",
  story3d: "Any story acted out in one 3D world: people, animals and things that walk, fight, build and change, with a film camera",
  director: "Build a film: reusable illustrated sets, actors, props, camera shots and actions" };
const KIT_KEYS = ["toon", "story3d", "director", "auto", "lowpoly", "glow", "sketch", "map", "pixel", "space", "stick", "vault"], CLASSIC_KEYS = ["mix", "illustrated", "motion", "whiteboard"];
const KIT_TYPES = ["title", "focus", "list", "compare", "stat", "journey", "outro"];
const KIT_TYPE_NAMES = { title: "Title / hook", focus: "Focus on a prop", list: "List", compare: "A vs B", stat: "Big number", journey: "Steps / path", outro: "Call to action" };
/* Vault Game: these scenes are always there, in this order; only the reveals can be added, removed or left out */
const VAULT_TYPE_NAMES = { hook: "Hook (plate on the door)", count: "Three numbers", watch: "Watch the dial", stop: "The dial stops", crack: "Inside the lock", reveal: "What is in the vault", cta: "Comment request" };
const CF_KEY = "clippilot.create.form";
function cForm() {
  if (!S.cForm) {
    let saved = {};
    try { saved = JSON.parse(localStorage.getItem(CF_KEY) || "{}"); } catch (e) { /* none */ }
    S.cForm = Object.assign({ topic: "", lang: "ml", voice: "", style: "mix", seconds: "auto", rate: "+0%", notes: "" }, saved);
    if (!saved.voices2) { if (/^ml-IN-\w+$/.test(S.cForm.voice)) S.cForm.voice = ""; S.cForm.voices2 = true; } // once: move on to the livelier default
    if (!saved.autoLength) { S.cForm.seconds = "auto"; S.cForm.autoLength = true; } // once: the story decides the length
  }
  return S.cForm;
}
function cKeep() { try { localStorage.setItem(CF_KEY, JSON.stringify(S.cForm)); } catch (e) { /* private mode */ } }

/* about how many AI tokens a look takes, and what they would cost (numbers from create/cost.py; an estimate, never a bill) */
function tokensFor(style, lang, seconds) {
  const C = (S.create || {}).costs, L = C && (C.looks[lang] || {})[style];
  if (!L) return null;
  const most = style === "vault" ? 60 : style === "director" ? 120 : 165, at = s => {
    s = Math.min(s, most);
    const read = L.read + C.check[0], write = L.write + C.check[1] + L.scene * s / C.scene_seconds + s * C.words_per_second[lang] * C.word_tokens[lang];
    return { tokens: read + write, dollars: C.price ? (read * C.price.in + write * C.price.out) / 1e6 : null };
  };
  return seconds === "auto" ? [at(30), at(most)] : [at(Number(seconds)), at(Number(seconds))];
}
const kTokens = n => n < 9500 ? (n / 1000).toFixed(1).replace(/\.0$/, "") + "k" : Math.round(n / 1000) + "k";
const cents = d => d < .995 ? Math.max(1, Math.round(d * 100)) + "¢" : "$" + d.toFixed(2);
const spanText = (e, show) => { const [a, b] = e.map(show); return a === b ? a : `${a} to ${b}`; };
function costNote(f) {
  const C = (S.create || {}).costs, e = tokensFor(f.style, f.lang, f.seconds);
  if (!e) return "";
  const t = `AI use for one video: about ${spanText(e, x => kTokens(x.tokens))} tokens`;
  const money = C.price ? `, about ${spanText(e, x => cents(x.dollars))} at ${C.price.name} API prices` : "";
  return t + money + (C.plan ? `. You use your ${C.plan} plan: nothing extra to pay, it counts toward the plan's limit.` : ".") + " An estimate; drawing the video uses no AI.";
}

/* what the chosen length means for the chosen look */
function lengthNote(f) {
  const auto = f.seconds === "auto", s = auto ? 0 : Number(f.seconds);
  if (f.style === "vault") return auto ? "The AI picks 2 to 8 facts for the vault: about 25 to 60 seconds." : s > 60 ? "Vault Game holds 8 facts at most, about a minute." : "";
  if (["story3d", "toon"].includes(f.style)) return (auto ? "The story decides: from 20 seconds to 2:45." : s > 120 ? "About 2:45. A YouTube Short ends at 3 minutes." : "") + " Every frame is a 3D picture: drawing takes longer than the video itself.";
  if (f.style === "director") return auto ? "The story decides: from 20 seconds to 2 minutes." : s > 120 ? "Director films are 2 minutes at most." : "";
  const slow = f.style === "lowpoly" && (auto || s > 60) ? " Low-Poly draws slowly: 10 to 20 minutes for each minute of video." : "";
  return (auto ? "The story decides: a quick fact stays short, a big story gets up to 2:45." : s > 120 ? "About 2:45. A YouTube Short ends at 3 minutes." : "") + slow;
}

/* the three steps: Idea -> Script -> Video */
const C_STEPS = ["idea", "script", "video"];
function cStep(step) {
  S.cStep = C_STEPS.includes(step) ? step : "idea";
  $$("[data-cstep]").forEach(b => { b.classList.toggle("on", b.dataset.cstep === S.cStep); b.setAttribute("aria-selected", String(b.dataset.cstep === S.cStep)); });
  $$("[data-cview]").forEach(v => v.hidden = v.dataset.cview !== S.cStep);
  lookStop();
  if (S.cStep !== "video") { const v = $("#cVideo video"); if (v) v.pause(); }
  if (S.create) renderCreate();
  if (S.status) renderCreateRun(S.status);
  renderVideo(S.clips.filter(c => c.created));
}
const C_RUNS = ["Write script", "Make video", "Write + make video", "Generate artwork", "Trending → Create"];
const C_STAGES = ["Script", "Voice", "Drawing", "Frame check", "Saved"];
function cStage(events) { // how far the run is, from the steps it has reported
  let at = 0;
  for (const e of events || []) {
    const t = e.step || "";
    const n = /video ready|finished: create/.test(t) ? 4 : /checking the (frames|film|shots)/.test(t) ? 3 : e.actor === "Renderer" ? 2 : e.actor === "Voice" ? 1 : 0;
    at = Math.max(at, n);
  }
  return at;
}
function renderCreateRun(st) {
  const p = st.progress || {}, on = st.running && C_RUNS.includes(st.label), writing = on && /Write script|Generate artwork/.test(st.label);
  const w = $("#cWriting"), box = $("#cProgress");
  w.hidden = !writing;
  if (writing) w.replaceChildren(h("span", { class: "spin on", "aria-hidden": "true" }), h("div", {},
    h("b", { text: st.label === "Write script" ? "Writing the new script" : "Generating artwork" }),
    h("div", { class: "note", text: [p.running && p.step, "what you see below stays until it is ready"].filter(Boolean).join(" · ") })));
  box.hidden = !on || writing;
  if (box.hidden) return;
  const at = cStage((st.events || []).filter(e => !st.own_started || e.t >= st.own_started)), pct = p.pct != null && p.pct < 100 ? ` ${Math.round(p.pct)}%` : "";
  box.replaceChildren(h("div", { class: "card" }, h("h2", { text: "Making your video" }),
    h("ol", { class: "c-stages" }, ...C_STAGES.map((name, i) => h("li", { class: i < at ? "done" : i === at ? "now" : "" }, h("span", { text: name }),
      h("div", { class: "note", text: i < at ? "Done" : i === at ? "Working" + pct : "Waiting" })))),
    h("div", { class: "note", text: p.running ? [p.step, trunc(p.detail, 160)].filter(Boolean).join(" · ") : "Starting…" })));
}

/* Video step: the newest created video with frames to jump to. Rebuilt only when that video or its posts change, so it never stops playing. */
function renderVideo(made) {
  const box = $("#cVideo"), c = made[0], tag = c ? c.name + JSON.stringify(c.posts) : "none";
  if (S.cStep !== "video" || box.dataset.tag === tag) return;
  box.dataset.tag = tag;
  if (!c) return box.replaceChildren(h("div", { class: "empty-big", text: "No videos made here yet. Write a script first, then press Make video." }));
  const v = h("video", { controls: true, playsinline: true, preload: "metadata", src: c.video, poster: c.thumb });
  const frames = h("div", { class: "c-frames" });
  box.replaceChildren(h("div", { class: "c-video" }, v, h("div", { class: "c-video-side" },
    h("div", { class: "note", text: "Newest finished video" }), h("h2", { class: "c-title", text: c.title }),
    h("div", { class: "chips" }, postChips(c, true)), h("div", { class: "note", text: [c.date, c.length && dur(c.length)].filter(Boolean).join(" · ") }),
    h("div", { class: "note", text: "Check the scenes" }), frames,
    h("div", { class: "seg-row" },
      h("button", { class: "btn primary", text: c.posts.some(p => p.status === "ok") ? "Publish again" : "Publish", onclick: run(async () => { if (await publishClip(c)) toast("Posting started: watch the bar at the top."); }) }),
      h("button", { class: "btn", text: "All details", onclick: () => { v.pause(); openPlayer(c); } }),
      h("a", { class: "btn", href: c.video + "?download=1", text: "Download" }),
      h("button", { class: "btn", text: "Change the script", onclick: () => cStep("script") }),
      h("button", { class: "btn", text: "New video", onclick: () => cStep("idea") })))));
  cFrames(c, v, frames).catch(() => { frames.previousSibling.hidden = true; });
}
async function cFrames(c, v, box) { // six stills, read from the file by a second, hidden player
  const g = h("video", { preload: "auto", src: c.video }); g.muted = true;
  const when = (name, act) => new Promise((ok, no) => { g.addEventListener(name, ok, { once: true }); g.addEventListener("error", no, { once: true }); if (act) act(); });
  await when("loadeddata");
  for (let i = 0; i < 6 && box.isConnected; i++) {
    const t = g.duration * (i + .5) / 6, pic = h("canvas", { width: 108, height: 192 });
    await when("seeked", () => { g.currentTime = t; });
    pic.getContext("2d").drawImage(g, 0, 0, 108, 192);
    box.append(h("button", { type: "button", "aria-label": `Go to ${dur(t)}`, onclick: () => { v.currentTime = t; v.pause(); } }, pic));
  }
  g.removeAttribute("src"); g.load();
}

async function loadCreate(force) {
  if (S.create && !force) return renderCreate();
  try { S.create = await api("/api/create"); } catch (e) { return; }
  const d = S.create.draft || {};
  if (d.script && (force || !S.cScript) && !S.cDirty) S.cScript = JSON.parse(JSON.stringify(d.script));
  if (!S.cStep) cStep("idea"); else renderCreate();
}

function renderCreate() {
  const f = cForm(), C = S.create;
  if (!C) return;
  const re = () => { cKeep(); renderCreate(); };
  const tp = $("#cTopic"), nt = $("#cNotes");
  if (document.activeElement !== tp) tp.value = f.topic;
  if (document.activeElement !== nt) nt.value = f.notes;
  tp.oninput = () => { f.topic = tp.value; cKeep(); };
  nt.oninput = () => { f.notes = nt.value; cKeep(); };
  seg($("#cLang"), [["ml", "Malayalam"], ["en", "English"]], f.lang, v => { f.lang = v; f.voice = ""; re(); });
  const voices = C.voices[f.lang] || [];
  if (!voices.some(v => v[0] === f.voice)) f.voice = voices.length ? voices[0][0] : "";
  renderVoices(voices, re);
  const isKit = KIT_KEYS.includes(f.style);
  lookCards($("#cKit"), [...KIT_KEYS.filter(k => C.styles.includes(k)).map(k => [k, STYLE_NAMES[k]]), ["classic", "Classic"]], isKit ? f.style : "classic",
    v => { f.style = v === "classic" ? (S.cClassic || "mix") : v; re(); });
  $("#cClassicRow").hidden = isKit;
  if (!isKit) S.cClassic = f.style;
  lookCards($("#cStyle"), CLASSIC_KEYS.filter(k => C.styles.includes(k)).map(k => [k, STYLE_NAMES[k] || k]), f.style, v => { f.style = v; re(); });
  lookPreview(f.style);
  renderDirectorTools();
  seg($("#cLen"), [["auto", "Auto"], [30, "30 s"], [45, "45 s"], [60, "60 s"], [90, "90 s"], [120, "2 min"], [165, "Max"]], f.seconds === "auto" ? "auto" : Number(f.seconds), v => { f.seconds = v; re(); });
  $("#cLenNote").textContent = lengthNote(f);
  $("#cRendererRow").hidden = f.style !== "story3d";
  if (!C.blender) f.renderer = "built-in";
  seg($("#cRenderer"), [["built-in", "Built in"], ["blender", "Blender"]], f.renderer || "built-in", v => {
    if (v === "blender" && !C.blender) { toast("Blender is not on this computer. Install it from blender.org (free), then restart ClipPilot.", true); return; }
    f.renderer = v; re();
  });
  $("#cRendererNote").textContent = f.renderer === "blender" ? "Softer light and shadows, but very slow: an hour or more for each minute of video." : C.blender ? "" : "Blender is optional: install it free from blender.org to choose it here.";
  $("#cCost").textContent = costNote(f);
  for (const b of $$("#cKit .look-card, #cStyle .look-card")) { // the cards are built once: only the figure changes
    const e = tokensFor(b.dataset.v === "classic" ? S.cClassic || "mix" : b.dataset.v, f.lang, f.seconds), t = $(".look-cost", b);
    if (t) t.textContent = e ? `≈ ${kTokens((e[0].tokens + e[1].tokens) / 2)} tokens` : "";
  }
  seg($("#cRate"), [["-10%", "Slower"], ["+0%", "Normal"], ["+10%", "Faster"]], f.rate, v => { f.rate = v; re(); });
  if (S.cStep === "idea") loadTrends();
  if (S.cStep === "script") renderScript(); // only when it is on screen: Director starts its stage there
}
/* trending topics as chips; read once per language, again with Refresh */
async function loadTrends(force) {
  const lang = cForm().lang, list = $("#cTrendList");
  if (!force && S.cTrends === lang) return;
  S.cTrends = lang;
  list.replaceChildren(h("span", { class: "note", text: "reading…" }));
  let items = [];
  try { items = (await api("/api/create/trends?lang=" + encodeURIComponent(lang))).items; }
  catch (e) { if (S.cTrends === lang) list.replaceChildren(h("span", { class: "note", text: "could not be read right now" })); if (force) toast(e.message, true); return; }
  if (S.cTrends !== lang) return; // the language changed meanwhile
  list.replaceChildren(...(items.length ? items.slice(0, 8).map(it => h("button", { type: "button", class: "chip", text: trunc(it.title, 48),
    title: [it.title, it.context, it.source, it.traffic && it.traffic + " searches"].filter(Boolean).join("\n"),
    onclick: () => { const f = cForm(); f.topic = it.title + (it.context ? ` (${it.context})` : ""); cKeep(); $("#cTopic").value = f.topic; $("#cTopic").focus(); } }))
    : [h("span", { class: "note", text: "nothing found" })]));
}

/* Look cards: a still of each style (/looks/<look>.jpg) that plays a short silent loop (/looks/<look>.mp4) while the mouse
   is on it or after a tap; the settings column shows the same look bigger. Made by scripts/look_previews.py.
   The cards are built once and only restyled after that, so a redraw never restarts a playing clip. */
const look = { card: null, broken: false };
const lookFile = key => key === "classic" ? "mix" : key;
const lookVideo = key => { const v = h("video", { loop: true, playsinline: true, preload: "auto", tabindex: "-1", "aria-hidden": "true", src: `/looks/${lookFile(key)}.mp4` }); v.muted = true; return v; };
function lookPreview(key, play) {
  const box = $("#cPreview"), tag = key + !!play;
  if (box.dataset.tag === tag) return;
  box.dataset.tag = tag;
  const img = h("img", { src: `/looks/${lookFile(key)}.jpg`, alt: "" }); img.onerror = () => img.remove();
  const v = play && !look.broken ? lookVideo(key) : null;
  if (v) v.onplaying = () => v.classList.add("ready");
  box.replaceChildren(...[img, v].filter(Boolean));
  if (v) v.play().catch(() => {});
  $("#cLookName").textContent = key === "classic" ? "Classic" : STYLE_NAMES[key] || key;
  $("#cStyleNote").textContent = key === "classic" ? "The original four: Mix, Illustrated, Motion text, Whiteboard" : STYLE_NOTES[key] || "";
}
function lookCards(el, options, value, onpick) {
  const tag = options.map(o => o[0]).join();
  if (el.dataset.tag !== tag) {
    el.dataset.tag = tag;
    el.replaceChildren(...options.map(([key, label]) => {
      const img = h("img", { src: `/looks/${lookFile(key)}.jpg`, alt: "", draggable: "false" });
      img.onerror = () => { img.remove(); lookBroken(); };
      const b = h("button", { type: "button", class: "look-card", role: "radio", "data-v": key, title: "" }, img, h("span", { class: "look-label" }, label, h("small", { class: "look-cost" })));
      b.onpointerenter = e => { if (e.pointerType === "mouse") lookPlay(b, true); };
      b.onpointerleave = e => { if (e.pointerType === "mouse") lookStop(); };
      b.onfocus = () => { if (b.matches(":focus-visible")) lookPlay(b, true); };
      b.onblur = lookStop;
      b.onclick = () => { el.onpick(key); lookPlay(b, true); };
      return b;
    }));
  }
  el.onpick = onpick;
  for (const b of el.children) { b.classList.toggle("on", b.dataset.v === value); b.setAttribute("aria-checked", String(b.dataset.v === value)); }
}
function lookBroken() { // a panel started before an update cannot serve the pictures: say so instead of blinking
  look.broken = true; lookStop();
  $("#cLookWarn").textContent = "The example videos need a restart: when no run is going, double-click the ClipPilot icon, then reload this page.";
}
function lookPlay(card, big) {
  if (look.broken || look.card === card) return;
  lookStop();
  look.card = card;
  const key = card.dataset.v, v = lookVideo(key);
  v.onerror = lookBroken;
  v.onplaying = () => v.classList.add("ready"); // the still stays visible until the clip really plays
  card.prepend(v); v.play().catch(() => {});
  if (big) lookPreview(key, true);
}
function lookStop() {
  if (look.card) { const v = look.card.querySelector("video"); if (v) { v.onerror = null; v.pause(); v.remove(); } look.card = null; }
  if (S.cForm && S.create) lookPreview(S.cForm.style);
}

/* voice service tabs, its API key box, and its voices with a ▶ example each */
const player = new Audio();
let playing = "";
player.addEventListener("ended", () => { playing = ""; if (S.create) renderCreate(); });
function renderVoices(voices, re) {
  const f = S.cForm, C = S.create, chosen = voices.find(v => v[0] === f.voice);
  const provs = C.providers.filter(p => voices.some(v => v[2] === p.id));
  if (!provs.some(p => p.id === S.cProv)) S.cProv = chosen ? chosen[2] : "edge";
  const own = chosen && provs.find(x => x.id === chosen[2]);
  $("#cVoiceNow").replaceChildren(...(chosen ? [h("button", { class: "btn voice-play", disabled: playing === "…" + f.voice, "aria-label": `Play ${chosen[1]}`,
    text: playing === f.voice ? "■" : playing === "…" + f.voice ? "…" : "▶", onclick: run(() => playVoice(f.voice, f.lang)) }),
    h("div", { class: "voice-name" }, h("div", { text: chosen[1] }), h("div", { class: "note", text: own ? own.label : "" })),
    h("button", { class: "link-btn", text: S.cVoices ? "Close" : "Change", "aria-expanded": String(!!S.cVoices), onclick: () => { S.cVoices = !S.cVoices; if (S.cVoices && own) S.cProv = own.id; renderCreate(); } })] : []));
  $("#cVoiceBox").hidden = !S.cVoices;
  const p = provs.find(x => x.id === S.cProv), locked = p.key && !p.optional && !p.has_key;
  seg($("#cProv"), provs.map(x => [x.id, x.label]), S.cProv, v => { S.cProv = v; renderCreate(); });
  $("#cProvNote").textContent = p.note + (chosen && chosen[2] !== p.id ? ` Chosen now: ${provs.find(x => x.id === chosen[2]).label}, ${chosen[1]}.` : "");
  const kb = $("#cKey");
  kb.hidden = !p.key;
  const tag = p.id + p.has_key;
  if (p.key && kb.dataset.tag !== tag) { // rebuilt only on a change, so a half-typed key survives a redraw
    kb.dataset.tag = tag;
    const inp = h("input", { class: "input", type: "password", autocomplete: "off", "aria-label": `${p.label} API key`,
      placeholder: p.has_key ? "Key saved. Paste a new one to replace it" : p.optional ? "Hugging Face token (optional)" : `${p.label} API key` });
    const save = value => run(async () => {
      const v = value === undefined ? inp.value.trim() : value;
      if (value === undefined && !v) { inp.focus(); return toast("Paste the key first.", true); }
      Object.assign(C, await api("/api/voice/key", { name: p.key, value: v }));
      toast(v ? "Key saved on this PC. Press ▶ on a voice to try it." : "Key removed."); renderCreate();
    });
    kb.replaceChildren(...(C.local ? [inp, h("button", { class: "btn", text: "Save key", onclick: save() }),
      p.has_key && h("button", { class: "link-btn", text: "Remove", onclick: save("") }),
      h("a", { class: "link-btn", href: p.url, target: "_blank", rel: "noopener", text: "Get a key" })].filter(Boolean)
      : [h("span", { class: "note", text: p.has_key ? "Key saved." : "Add the key on the PC itself." })]));
  }
  $("#cVoices").replaceChildren(...voices.filter(v => v[2] === p.id).map(([id, label]) => h("div", { class: "voice-row" + (id === f.voice ? " on" : "") },
    h("button", { class: "btn voice-play", disabled: locked || playing === "…" + id, "aria-label": `Play ${label}`,
      text: playing === id ? "■" : playing === "…" + id ? "…" : "▶", onclick: run(() => playVoice(id, f.lang)) }),
    h("button", { class: "voice-pick", role: "radio", "aria-checked": String(id === f.voice), disabled: locked, text: label,
      onclick: () => { f.voice = id; re(); } }),
    id === f.voice && h("span", { class: "note", text: "Chosen" }))));
}
async function playVoice(id, lang) {
  const stop = playing === id;
  player.pause(); playing = "";
  if (stop) return renderCreate();
  playing = "…" + id; renderCreate();
  try {
    const r = await api("/api/voice/sample", { voice: id, lang });
    if (playing !== "…" + id) return; // another one was pressed meanwhile
    player.src = r.url; await player.play(); playing = id;
  } catch (e) { if (playing === "…" + id) playing = ""; throw e; } finally { renderCreate(); }
}

/* 3D Story: what a scene shows, in a line */
function storyLine(s) {
  const plain = n => String(n).replace(/^x_/, "").replace(/_/g, " "), place = s.place && s.place.like || s.place || "", who = (s.actors || []).map(a => `${a.id}: ${[a.do || "stand", a.then].filter(Boolean).join(", then ")}${a.into ? " " + a.into : a.with ? " (" + plain(a.with) + ")" : ""}`);
  return [place + (s.time ? ", " + s.time : ""), ...who, ...(s.things || []).map(o => plain(o.name))].filter(Boolean).join(" · ");
}

/* text boxes as tall as their text */
function fit(e) { e.style.height = "auto"; e.style.height = e.scrollHeight + 2 + "px"; }
function fitAll(box) { requestAnimationFrame(() => $$("textarea.grow", box).forEach(fit)); }
function renderSum(sc) {
  const f = cForm(), C = S.create || {}, v = ((C.voices || {})[f.lang] || []).find(x => x[0] === f.voice), key = sc.kit || (CLASSIC_KEYS.includes(f.style) ? f.style : "mix");
  const img = h("img", { src: `/looks/${key}.jpg`, alt: "" }); img.onerror = () => img.remove();
  $("#cSum").replaceChildren(img, h("div", {}, h("b", { text: sc.kit ? STYLE_NAMES[key] || key : "Classic" }), h("div", { class: "note", text: v ? v[1] : "" })),
    h("button", { class: "link-btn", text: "Change", title: "Voice and speed apply to this script. A new look or language needs a new script.", onclick: () => cStep("idea") }));
}
function renderScript() {
  const sc = S.cScript, box = $("#cScript"), js = $("#cJson"), meta = $("#cMeta");
  $("#cActions").hidden = $("#cSide").hidden = !sc;
  $("#cJsonBtn").textContent = S.cJson ? "Back to the simple editor" : "Edit as JSON";
  if (!sc) { box.hidden = false; js.hidden = true; meta.replaceChildren(); box.replaceChildren(h("div", { class: "empty-big" }, h("div", { text: "No script yet." }), h("button", { class: "btn", text: "Start with an idea", onclick: () => cStep("idea") }))); return; }
  renderSum(sc);
  const d = (S.create && S.create.draft) || {};
  $("#cSaved").textContent = S.cDirty ? "Unsaved changes" : (d.edited ? `Saved ${d.edited.replace("T", " ")}` : d.written ? `Written ${d.written.replace("T", " ")}` : "");
  if (S.cJson) { box.hidden = true; meta.replaceChildren(); js.hidden = false; if (document.activeElement !== js) js.value = JSON.stringify(sc, null, 1); return; }
  box.hidden = false; js.hidden = true;
  const dirty = () => { S.cDirty = true; $("#cSaved").textContent = "Unsaved changes"; };
  if (sc.kit === "director") { renderDirector(sc, box, meta, dirty); return; }
  const inp = (val, ph, on, cls = "") => { const e = h("input", { class: "input " + cls, placeholder: ph, "aria-label": ph, oninput: ev => { on(ev.target.value); dirty(); } }); e.value = val || ""; return e; };
  const area = (val, ph, on, rows = 1, cls = "") => { const e = h("textarea", { class: "input area grow " + cls, rows, placeholder: ph, "aria-label": ph, oninput: ev => { on(ev.target.value); fit(e); dirty(); } }); e.value = val || ""; return e; };
  const field = (label, e) => h("label", { class: "c-field" }, h("span", { class: "note", text: label }), e);
  const kit = !!sc.kit, vault = sc.kit === "vault", story = ["story3d", "toon"].includes(sc.kit), last = sc.scenes.length - 1;
  const swap = (i, j) => { [sc.scenes[i], sc.scenes[j]] = [sc.scenes[j], sc.scenes[i]]; dirty(); renderScript(); };
  const tool = (text, label, off, on) => h("button", { class: "btn icon", text, "aria-label": label, title: label, disabled: off, onclick: on });
  const scenes = sc.scenes.map((s, i) => {
    const st = story ? h("div", { class: "note", text: storyLine(s) }) : vault ? h("div", { class: "note", text: VAULT_TYPE_NAMES[s.type] || VAULT_TYPE_NAMES.reveal }) : kit
      ? h("select", { class: "input", "aria-label": `Scene ${i + 1} type`, onchange: e => { s.type = e.target.value; dirty(); } },
        ...KIT_TYPES.map(k => h("option", { value: k, text: KIT_TYPE_NAMES[k] })))
      : h("select", { class: "input", "aria-label": `Scene ${i + 1} look`, onchange: e => { s.style = e.target.value; dirty(); } },
        ...["illustrated", "motion", "whiteboard"].map(k => h("option", { value: k, text: STYLE_NAMES[k] })));
    if (!vault && !story) st.value = kit ? (s.type || "focus") : (s.style || "illustrated");
    return h("article", { class: "scene" },
      h("div", { class: "n", text: i + 1 }),
      vault && s.type === "stop" ? h("div", { class: "cap note", text: "No title on this scene" }) : inp(s.caption, story ? "On-screen title (optional)" : "On-screen title", v => s.caption = v, "cap"),
      h("div", { class: "tools" }, st,
        vault ? null : tool("↑", `Move scene ${i + 1} up`, !i, () => swap(i, i - 1)),
        vault ? null : tool("↓", `Move scene ${i + 1} down`, i === last, () => swap(i, i + 1)),
        vault && s.type !== "reveal" ? null : tool("✕", `Remove scene ${i + 1}`, false, () => { sc.scenes.splice(i, 1); dirty(); renderScript(); })),
      area(s.narration, "What the voice says", v => s.narration = v, 1, "say"));
  });
  box.replaceChildren(...[ // replaceChildren would print null
    sc.trend ? h("div", { class: "trend-pick", text: `Trending: ${sc.trend}${sc.trend_why ? " | " + sc.trend_why : ""}` }) : null,
    h("div", { class: "row-between c-count" }, h("h2", { text: `${sc.scenes.length} scenes` }), h("span", { class: "note", text: "Click any text to change it. Words between *stars* are highlighted." })),
    h("div", { class: "scenes" }, ...scenes),
    h("button", { class: "btn c-add", text: "+ Add scene", onclick: () => { if (vault) sc.scenes.splice(Math.max(0, sc.scenes.findIndex(s => s.type === "cta")), 0, { type: "reveal", caption: "", narration: "", prop: "" }); else sc.scenes.push(story ? { ...JSON.parse(JSON.stringify(sc.scenes[last] || {})), caption: "", sub: "", narration: "", cue: "" } : kit ? { type: "focus", caption: "", narration: "", prop: "star" } : { style: "motion", caption: "", narration: "", motion: {} }); dirty(); renderScript(); } })].filter(Boolean));
  meta.replaceChildren(...[
    vault ? field("Secret numbers: three different digits, not 6 and 9 together", inp((sc.code || []).join(" "), "4 0 7", v => sc.code = (v.match(/\d/g) || []).map(Number))) : null,
    field("Title", area(sc.title, "Title", v => sc.title = v.replace(/\n/g, " "))),
    field("Description", area(sc.description, "Description", v => sc.description = v, 2)),
    field("Hashtags", inp((sc.hashtags || []).join(" "), "space separated", v => sc.hashtags = v.split(/[\s,#]+/).filter(Boolean))),
    field("Footer text (optional)", inp(sc.brand, "e.g. your channel name", v => sc.brand = v)),
    story ? h("div", { class: "note", text: "Characters: " + (Object.entries(sc.cast || {}).map(([k, c]) => k === c.kind ? k : `${k} (${c.kind})`).join(", ") || "none") + ". Who does what, places and things: Edit as JSON." }) : null,
    kit && !story ? h("div", { class: "note", text: `Palette ${sc.palette || "default"}${sc.kit_why ? " · " + sc.kit_why.replace(/\.$/, "") : ""}. Props, list items and numbers: Edit as JSON.` }) : null].filter(Boolean));
  fitAll(box); fitAll(meta);
}

function cScriptNow() {
  if (S.cJson) {
    try { S.cScript = JSON.parse($("#cJson").value); } catch (e) { throw new Error("The JSON has a mistake: " + e.message); }
  }
  const sc = S.cScript;
  if (!sc || !Array.isArray(sc.scenes) || !sc.scenes.some(s => (s.narration || "").trim())) throw new Error("The script needs at least one scene with narration.");
  return sc;
}

function bindCreate() {
  $$("[data-cstep]").forEach(b => b.addEventListener("click", () => cStep(b.dataset.cstep)));
  const body = extra => Object.assign({}, cForm(), directorJobWorld(), extra);
  $("#cWrite").addEventListener("click", run(async () => {
    if (S.cScript && S.cDirty && !await confirmBox("Write a new script?", "Your changes to the current script will be replaced.", "Write new")) return;
    await api("/api/create", body({ action: "script" }));
    S.cDirty = false; S.cJson = false; cStep("script"); poll1();
  }));
  $("#cBoth").addEventListener("click", run(async () => {
    if (!await confirmBox("Write and make the video?", "Your AI agent writes the script and ClipPilot makes the video straight away. Director can also generate missing artwork with your selected image creator. Publish it from Clips when you like it.", "Start")) return;
    await api("/api/create", body({ action: "both" }));
    S.cDirty = false; S.cJson = false; cStep("video"); poll1();
  }));
  const make = upload => run(async () => {
    const script = cScriptNow();
    if (upload && !await confirmBox("Make and post?", "Makes the video, then posts it to the platforms turned on in Settings (YouTube stays private unless you set Public).", "Make + post")) return;
    await api("/api/create", body({ action: "render", script, upload }));
    S.cDirty = false; cStep("video"); poll1();
  });
  $("#cMake").addEventListener("click", make(false));
  $("#cMakePost").addEventListener("click", make(true));
  $("#cSave").addEventListener("click", run(async () => {
    const r = await api("/api/create/draft", body({ script: cScriptNow() }));
    S.create.draft = r.draft; S.cDirty = false; renderScript(); toast("Script saved.");
  }));
  $("#cJsonBtn").addEventListener("click", run(async () => {
    if (S.cJson) cScriptNow();
    S.cJson = !S.cJson; renderScript();
  }));
  $("#cTrend").addEventListener("click", run(async () => {
    const f = cForm();
    if (!await confirmBox("Make a video from what's trending?", `ClipPilot reads today's trends and headlines, Claude picks the best topic for a ${f.lang === "ml" ? "Malayalam" : "English"} Short and writes an original script, then the video is made (about 3 minutes). It is NOT posted. The topic box is ignored; extra wishes and the look are used.`, "Start")) return;
    await api("/api/create", body({ action: "both", trending: true, topic: "" }));
    S.cDirty = false; S.cJson = false; cStep("video"); poll1();
  }));
  $("#cIdeas").addEventListener("click", () => loadTrends(true));
  $("#cJson").addEventListener("input", () => { S.cDirty = true; $("#cSaved").textContent = "Unsaved changes"; });
}

/* ---------------------------------------------------------------- settings data */
async function loadSettings(force) {
  if (S.settings && !force) return renderSettingsPages();
  S.settings = await api("/api/settings").catch(e => { toast(e.message, true); return S.settings; });
  if (!S.settings) return;
  if (!dirty("sources") || force) S.srcDraft = draftFrom(S.settings, "sources");
  if (!dirty("settings") || force) S.setDraft = draftFrom(S.settings, "settings");
  renderSettingsPages();
}
async function ensureSettings() { if (!S.settings) await loadSettings(true); return S.settings; }

const SRC_KEYS = ["discovery_mode", "languages", "search_topics", "exclude_keywords", "allowed_creators", ...WEIGHT_ROWS.map(r => r[0])];
const SET_KEYS = ["clips_per_day", "max_videos_per_run", "upload", "auto_upload", "privacy", "skip_promotional", "min_quality", "min_clip_score", "keep_stories", "story_max_seconds",
  "max_clips_per_channel", "channel_window_days", "creative_commons_only", "llm_model", "llm_fallback", "opencode_model"];
function draftFrom(st, which) {
  const c = JSON.parse(JSON.stringify(st.config));
  if (which === "sources") return Object.fromEntries(SRC_KEYS.map(k => [k, c[k]]));
  const d = Object.fromEntries(SET_KEYS.map(k => [k, c[k]]));
  st.platforms.forEach(p => d["platforms." + p.key] = p.enabled);
  d.schedule = { enabled: st.schedule.enabled, time: st.schedule.time };
  return d;
}
function diff(which) {
  const cur0 = which === "sources" ? S.srcDraft : S.setDraft;
  if (!S.settings || !cur0) return {};
  const base = draftFrom(S.settings, which), cur = which === "sources" ? S.srcDraft : S.setDraft, out = {};
  for (const k of Object.keys(cur)) if (JSON.stringify(cur[k]) !== JSON.stringify(base[k])) out[k] = cur[k];
  return out;
}
const dirty = which => Object.keys(diff(which)).length > 0;
function markDirty() {
  $("#sourcesSave").hidden = !dirty("sources");
  $("#settingsSave").hidden = !dirty("settings");
}
window.addEventListener("beforeunload", e => { if (S.settings && (dirty("sources") || dirty("settings"))) { e.preventDefault(); e.returnValue = ""; } });

function renderSettingsPages() { renderSources(); renderSettings(); markDirty(); }

function seg(el, options, value, onpick) {
  el.replaceChildren(...options.map(([v, label]) => h("button", { type: "button", class: v === value ? "on" : "", role: "radio",
    "aria-checked": String(v === value), text: label, onclick: () => onpick(v) })));
}
function toggle(el, on, onflip) { el.setAttribute("aria-pressed", String(!!on)); el.onclick = () => onflip(!on); }

/* ---------------------------------------------------------------- sources */
function renderSources() {
  const d = S.srcDraft, st = S.settings;
  if (!d) return;
  const re = () => { renderSources(); markDirty(); };
  seg($("#modeSeg"), [["topics", "Topics"], ["trending", "Trending"], ["both", "Both"]], d.discovery_mode, v => { d.discovery_mode = v; re(); });
  $("#modeNote").textContent = { topics: "Searches your topics (Creative Commons, upload window).",
    trending: "Most viewed this week + \"<topic> funny moments / reaction / heated\".", both: "Topics and trending together." }[d.discovery_mode] + " Ranked by views per hour, likes and comments.";
  // Languages: "All" or any mix; ticking a language clears All, ticking All clears the rest
  const langList = st.languages || [["en", "English"], ["ml", "Malayalam"]];
  const anyLang = d.languages.includes("all");
  const langBox = (k, l) => {
    const on = k === "all" ? anyLang : !anyLang && d.languages.includes(k);
    const cb = h("input", { type: "checkbox" });
    cb.checked = on;
    cb.onchange = () => {
      if (k === "all") d.languages = cb.checked ? ["all"] : [];
      else {
        const cur = d.languages.filter(x => x !== "all");
        d.languages = cb.checked ? langList.map(([x]) => x).filter(x => x === k || cur.includes(x)) : cur.filter(x => x !== k);
      }
      re();
    };
    return h("label", { class: "check lang-check" + (k === "all" ? " all" : "") }, cb, k === "all" ? "All languages" : l);
  };
  $("#langChips").replaceChildren(langBox("all"), ...langList.map(([k, l]) => langBox(k, l)));
  $("#langNote").className = "note" + (d.languages.length ? "" : " warn");
  $("#langNote").textContent = !d.languages.length ? "Tick at least one language, or All."
    : anyLang ? "The daily run clips source videos in any spoken language (titles stay in English, Malayalam for Malayalam videos)."
    : "The daily run only clips videos spoken in the ticked languages (checked from YouTube's tag and the title before download, then by listening).";
  $("#topicChips").replaceChildren(...(d.search_topics.length ? d.search_topics.map((t, i) => h("button", { type: "button", class: "chip",
    "aria-label": `Remove topic ${t}`, text: `${t} ✕`, onclick: () => { d.search_topics.splice(i, 1); re(); } }))
    : [h("span", { class: "note warn", text: "Add at least one topic." })]));
  const sw = $("#skipWords");
  if (document.activeElement !== sw) sw.value = d.exclude_keywords.join(", ");
  sw.oninput = () => { d.exclude_keywords = [...new Set(sw.value.replace(/\n/g, ",").split(",").map(x => x.trim().replace(/\s+/g, " ")).filter(Boolean))]; markDirty(); };
  $("#skipNote").textContent = st.ignored_skip_words.length ? "Ignored because they match your topics: " + st.ignored_skip_words.join(", ") : "";
  // queue
  const ql = $("#queueList");
  ql.replaceChildren(...(st.queue.length ? st.queue.map(q => h("div", { class: "list-row" },
    h("div", { class: "what" }, h("div", { text: q.url }), h("div", { class: "note", text: `${q.platform} · added ${q.added.replace("T", " ").slice(0, 16)}`
      + (q.platform === "twitch" || q.platform === "kick" ? " · needs the creator's permission" : "") })),
    h("button", { class: "btn", text: "Remove", onclick: run(async () => { const r = await api("/api/queue/remove", { id: q.id }); st.queue = r.queue; renderSources(); }) })))
    : [h("div", { class: "list-empty", text: "No links waiting." })]));
  // creators
  $("#creatorWarn").textContent = "⚠ " + st.creator_warning;
  const cp = $("#cPlat");
  if (!cp.options.length) st.creator_platforms.forEach(p => cp.append(h("option", { value: p, text: p })));
  $("#creatorList").replaceChildren(...(d.allowed_creators.length ? d.allowed_creators.map((c, i) => h("div", { class: "list-row" },
    h("div", { class: "what" }, h("div", { text: `${c.platform} / ${c.channel}` }), h("div", { class: "note", text: c.permission_note })),
    h("button", { class: "btn", text: "Remove", onclick: () => { d.allowed_creators.splice(i, 1); re(); } })))
    : [h("div", { class: "list-empty", text: "No creators yet: no Twitch / Kick / Rumble videos are used until you add some." })]));
  // blocked (saved right away)
  const bl = st.config.blocked_channels || [];
  $("#blockedList").replaceChildren(...(bl.length ? bl.map(b => h("div", { class: "list-row" },
    h("div", { class: "what", text: b }),
    h("button", { class: "btn", text: "Unblock", onclick: run(async () => {
      await api("/api/settings", { config: { blocked_channels: bl.filter(x => x !== b) } });
      toast(`Unblocked: ${b}`); loadSettings(true);
    }) }))) : [h("div", { class: "list-empty", text: "No blocked channels." })]));
  // weights
  $("#weightRows").replaceChildren(...WEIGHT_ROWS.map(([k, label]) => {
    const out = h("output", { text: Number(d[k]).toFixed(1) });
    return h("div", { class: "setrow" }, h("div", { text: label }), h("div", { class: "range" },
      h("input", { type: "range", min: "0", max: "3", step: "0.1", value: d[k], "aria-label": label,
        oninput: e => { d[k] = Math.round(parseFloat(e.target.value) * 10) / 10; out.textContent = d[k].toFixed(1); markDirty(); } }), out));
  }));
}
function bindSources() {
  $("#srcTopicForm").addEventListener("submit", e => {
    e.preventDefault();
    const t = $("#srcTopicInput").value.trim().replace(/\s+/g, " "), d = S.srcDraft;
    if (!t || !d) return;
    if (d.search_topics.some(x => x.toLowerCase() === t.toLowerCase())) return toast(`"${t}" is already a topic.`, true);
    d.search_topics.push(t); $("#srcTopicInput").value = ""; renderSources(); markDirty();
  });
  $("#queueForm").addEventListener("submit", run(async e => {
    e.preventDefault();
    const r = await api("/api/queue/add", { url: $("#queueInput").value.trim() });
    $("#queueInput").value = ""; S.settings.queue = r.queue; renderSources(); toast("Added to the queue.");
  }));
  $("#creatorForm").addEventListener("submit", e => {
    e.preventDefault();
    const d = S.srcDraft, plat = $("#cPlat").value, ch = $("#cChan").value.trim().replace(/^@/, ""), note = $("#cNote").value.trim().replace(/\s+/g, " ");
    if (!ch) return toast("Enter the creator's channel name.", true);
    if (!note) return toast("Write where the permission comes from (a link to their clipping policy, or a note like \"emailed OK on 2026-12-01\").", true);
    if (d.allowed_creators.some(c => c.platform === plat && c.channel.toLowerCase() === ch.toLowerCase())) return toast("Already in the list.", true);
    d.allowed_creators.push({ platform: plat, channel: ch, permission_note: note });
    $("#cChan").value = $("#cNote").value = ""; renderSources(); markDirty();
  });
  $("#blockForm").addEventListener("submit", run(async e => {
    e.preventDefault();
    const name = $("#blockInput").value.trim();
    if (!name) return;
    const r = await api("/api/block", { channel: name });
    $("#blockInput").value = ""; toast(r.already ? `${name} is already blocked.` : `Blocked: ${name}`); loadSettings(true);
  }));
  $("#saveSources").addEventListener("click", run(async () => {
    const ch = diff("sources");
    const r = await api("/api/settings", { config: ch });
    toast(r.done.length ? "Saved: " + r.done.join(", ") : "Nothing changed.");
    await loadSettings(true);
  }));
}

/* ---------------------------------------------------------------- settings */
function renderSettings() {
  const d = S.setDraft, st = S.settings;
  if (!d) return;
  const re = () => { renderSettings(); markDirty(); };
  toggle($("#schedOn"), d.schedule.enabled, v => { d.schedule.enabled = v; re(); });
  const tm = $("#schedTime");
  if (document.activeElement !== tm) tm.value = d.schedule.time;
  tm.oninput = () => { d.schedule.time = tm.value.trim(); markDirty(); };
  seg($("#countSeg"), [[1, "1"], [2, "2"], [3, "3"]], d.clips_per_day, v => { d.clips_per_day = v; re(); });
  num($("#maxVid"), d, "max_videos_per_run");
  const s = st.schedule;
  $("#schedStatus").textContent = !s.set_up ? "The daily run isn't set up yet: Save creates it." :
    `Last run: ${s.last || "-"} (${s.result})` + (s.enabled && s.next ? ` · next: ${s.next}` : "");
  toggle($("#uploadOn"), d.upload, v => { d.upload = v; re(); });
  toggle($("#autoUploadOn"), d.auto_upload !== false, v => { d.auto_upload = v; re(); });
  toggle($("#publicOn"), d.privacy === "public", v => { d.privacy = v ? "public" : "private"; re(); });
  $("#privateNote").textContent = st.private_note;
  $("#platformRows").replaceChildren(...st.platforms.map(p => {
    const t = h("button", { class: "toggle", "aria-label": p.label }), expired = /expired/.test(p.status);
    toggle(t, d["platforms." + p.key], v => { d["platforms." + p.key] = v; re(); });
    return h("div", { class: "setrow" },
      h("div", {}, h("div", { text: p.label }), h("div", { class: "note", text: p.status })),
      h("div", { class: "seg-row" },
        h("span", { class: "chip" + (p.connected ? " ok" : expired ? " bad" : ""), text: p.connected ? "Connected" : expired ? "Expired" : "Not set up" }),
        h("button", { class: "btn", text: p.connected || expired ? "Reconnect" : "Connect", onclick: () => connect(p) }),
        p.key === "youtube" && (p.connected || expired) ? h("button", { class: "btn danger", text: "Disconnect", onclick: () => disconnect(p) }) : "", t));
  }));
  toggle($("#skipAds"), d.skip_promotional, v => { d.skip_promotional = v; re(); });
  rng($("#minQ"), $("#minQv"), d, "min_quality");
  rng($("#minC"), $("#minCv"), d, "min_clip_score");
  toggle($("#storyOn"), d.keep_stories !== false, v => { d.keep_stories = v; re(); });
  num($("#storySec"), d, "story_max_seconds");
  num($("#chanMax"), d, "max_clips_per_channel");
  num($("#chanDays"), d, "channel_window_days");
  toggle($("#ccOn"), d.creative_commons_only, run(async v => {
    if (!v && !await confirmBox("Turn off Creative Commons only?", "Without this, ClipPilot may use videos that are NOT licensed for reuse.\n\nThat greatly raises the risk of copyright claims and strikes on your channel.", "Turn it off")) return;
    d.creative_commons_only = v; re();
  }));
  renderAgents(d, st, re);
  renderPhone();
}
const AGENT_TESTS = {};
function renderAgents(d, st, re) {
  const list = st.agents || [], name = k => (list.find(a => a.key === k) || {}).name || k;
  const opts = list.map(a => [a.key, a.name]);
  if (d.llm_model && !list.some(a => a.key === d.llm_model)) opts.push([d.llm_model, "API: " + d.llm_model.split("/").pop()]);
  seg($("#agentSeg"), opts, d.llm_model, v => { d.llm_model = v; if (d.llm_fallback === v) d.llm_fallback = ""; re(); });
  const main = list.find(a => a.key === d.llm_model);
  $("#agentNote").textContent = !main ? "AI Gateway model (key in .env)" :
    (main.installed ? "" : "Not installed on this PC: ") + (main.sees_images ? "also checks Create frames" : "Create frame check is skipped");
  seg($("#fallbackSeg"), [["", "None"], ...list.filter(a => a.key !== d.llm_model).map(a => [a.key, a.name])],
    d.llm_fallback || "", v => { d.llm_fallback = v; re(); });
  const oc = $("#opencodeModel");
  $("#opencodeRow").hidden = d.llm_model !== "opencode" && d.llm_fallback !== "opencode";
  if (document.activeElement !== oc) oc.value = d.opencode_model || "";
  oc.oninput = () => { d.opencode_model = oc.value.trim(); markDirty(); };
  $("#agentRows").replaceChildren(...list.map(a => {
    const t = AGENT_TESTS[a.key];
    const note = t === "busy" ? "Testing… (up to a minute or two)" :
      t ? (t.works ? `Works: answered "${t.reply}" in ${t.seconds} s` : `Didn't work: ${t.problem || "no answer"}`) :
      a.installed ? `Installed. If it isn't signed in yet: ${a.login}.` : `Not installed. ${a.install}, then ${a.login}.`;
    return h("div", { class: "setrow" },
      h("div", {}, h("div", { text: a.name + (a.key === d.llm_model ? " (main)" : a.key === d.llm_fallback ? " (backup)" : "") }),
        h("div", { class: "note" + (t && t !== "busy" && !t.works ? " warn" : ""), text: note })),
      h("div", { class: "seg-row" },
        h("span", { class: "chip" + (a.installed ? " ok" : ""), text: a.installed ? "Installed" : "Not found" }),
        h("button", { class: "btn", text: "Test", disabled: t === "busy" ? true : undefined,
          title: "Send a tiny prompt to check it answers",
          onclick: run(async () => {
            AGENT_TESTS[a.key] = "busy"; renderSettings();
            try { AGENT_TESTS[a.key] = await api("/api/ai/test", { agent: a.key }); }
            catch (e) { AGENT_TESTS[a.key] = { works: false, problem: e.message }; }
            renderSettings();
          }) })));
  }));
}
function num(el, d, k) {
  if (document.activeElement !== el) el.value = d[k];
  el.oninput = () => { const v = parseInt(el.value, 10); if (!isNaN(v)) { d[k] = v; markDirty(); } };
}
function rng(el, out, d, k) {
  el.value = d[k]; out.textContent = d[k];
  el.oninput = () => { d[k] = parseInt(el.value, 10); out.textContent = d[k]; markDirty(); };
}
function renderPhone() {
  const st = S.settings, ph = st.phone, box = $("#phoneBox");
  toggle($("#phoneOn"), ph.enabled, run(async v => {
    const pin = $("#pinInput").value.trim();
    const r = await api("/api/phone", { enabled: v, pin });
    $("#pinInput").value = "";
    toast(v ? "Phone access is on." : "Phone access is off.");
    await loadSettings(true);
  }));
  $("#phoneOn").disabled = $("#pinInput").disabled = !st.local;
  $("#pinNote").textContent = !st.local ? "Change this on the PC" : ph.has_pin ? "A PIN is set. Type a new one and flip the switch to change it." : "4 to 8 digits";
  box.replaceChildren();
  if (!ph.enabled) {
    box.append(h("div", { class: "note", text: "When on, the phone addresses and QR codes appear here." }));
    return;
  }
  const spot = (title, url, which, hint) => h("div", { class: "phone-spot" },
    h("img", { src: `/api/qr?for=${which}&t=${Date.now()}`, alt: `QR code: ${title}`, onerror: e => e.target.remove() }),
    h("div", {}, h("div", { class: "phone-title", text: title }), h("div", { class: "phone-url", text: url }),
      h("div", { class: "note", text: hint })));
  if (ph.listening && ph.url) box.append(spot("At home (same Wi-Fi)", ph.url, "lan", "Open this on your phone, or scan the code."));
  else box.append(h("div", { class: "note warn", text: ph.lan_error || "Not on Wi-Fi right now: the home address appears when the PC is on the network." }));
  const ts = ph.tailscale || {};
  if (ts.listening && ts.url) {
    box.append(spot("Anywhere (Tailscale)", ts.url, "tailscale",
      `Works from mobile data too, while Tailscale is on in the phone.${ts.ip_url && ts.ip_url !== ts.url ? " If the name doesn't open, try " + ts.ip_url : ""}`));
  } else {
    const steps = ts.installed
      ? ["Tailscale is installed on this PC but not connected: open Tailscale (icon near the clock) and log in."]
      : ["To open ClipPilot away from home (free):", "1. On this PC: install Tailscale from tailscale.com/download and log in.",
         "2. On your phone: install the Tailscale app and log in with the same account.", "3. Come back here: the Anywhere address appears within a minute."];
    box.append(h("div", { class: "phone-spot steps" }, h("div", { class: "phone-title", text: "Anywhere (Tailscale)" }),
      ...steps.map(t => h("div", { class: "note", text: t }))));
  }
  if (ph.firewall === false && st.local) {
    box.append(h("div", { class: "phone-spot steps" },
      h("div", { class: "note warn", text: "Windows Firewall may block the phone. Allow ClipPilot once (Windows asks for permission):" }),
      h("div", {}, h("button", { class: "btn", type: "button", onclick: run(async () => {
        const r = await api("/api/firewall", {}); toast(r.note || "Done."); setTimeout(() => loadSettings(true), 8000);
      }) }, "Allow in Windows Firewall")),
      h("details", {}, h("summary", { class: "note", text: "or run this in PowerShell as administrator" }),
        h("div", { class: "phone-url mono", text: ph.firewall_cmd }))));
  }
}
async function connect(p) {
  const local = S.settings.local;
  if (p.key === "instagram" || p.key === "facebook") return openMeta();
  const where = local ? "" : "\n\nThe login window opens on the PC, not on this phone.";
  const text = p.key === "youtube" ? "A browser window opens. Sign in with the Google account that owns your channel and allow access." + where
    : "A browser window opens. Log in to TikTok and allow access. Needs TIKTOK_CLIENT_KEY / TIKTOK_CLIENT_SECRET in .env (docs/TIKTOK-SETUP.md)." + where;
  if (!await confirmBox(`Connect ${p.label}`, text, "Open login")) return;
  try { await api("/api/connect", { platform: p.key }); toast("Login started: finish it in the browser window."); S.loginWait = true; poll1(); }
  catch (e) { toast(e.message, true); }
}
async function disconnect(p) {
  if (!await confirmBox(`Disconnect ${p.label}`, "ClipPilot forgets the sign-in on this PC, and uploads stop until you connect again. Your videos and channel are not touched.", "Disconnect")) return;
  try { await api("/api/disconnect", { platform: p.key }); toast("YouTube disconnected."); await loadSettings(true); }
  catch (e) { toast(e.message, true); }
}
function bindSettings() {
  $("#saveSettings").addEventListener("click", run(async () => {
    const ch = diff("settings"), body = { config: {} };
    for (const [k, v] of Object.entries(ch)) { if (k === "schedule") body.schedule = v; else body.config[k] = v; }
    const r = await api("/api/settings", body);
    toast(r.done.length ? "Saved: " + r.done.join(", ") : "Nothing changed.");
    await loadSettings(true);
  }));
  $$("[data-revert]").forEach(b => b.addEventListener("click", () => {
    if (b.dataset.revert === "sources") S.srcDraft = draftFrom(S.settings, "sources");
    else S.setDraft = draftFrom(S.settings, "settings");
    renderSettingsPages();
  }));
}

/* ---------------------------------------------------------------- meta connect */
function openMeta() {
  const d = $("#metaDlg");
  $("#metaTok").value = ""; $("#metaPage").hidden = true; $("#metaSave").hidden = true; $("#metaMsg").textContent = "";
  d.showModal();
}
function bindMeta() {
  $("#metaCancel").onclick = () => $("#metaDlg").close();
  $("#metaForm").addEventListener("submit", async e => {
    e.preventDefault();
    $("#metaMsg").textContent = "Checking the token…";
    try {
      const r = await api("/api/meta/pages", { token: $("#metaTok").value.trim() });
      const sel = $("#metaPage");
      sel.replaceChildren(...r.pages.map((p, i) => h("option", { value: i, text: `${p.name} - ` + (p.ig ? `Instagram @${p.ig}` : "no Instagram linked") })));
      sel.hidden = false; $("#metaSave").hidden = false; $("#metaMsg").textContent = "Pick the Page to post to, then Save.";
    } catch (err) { $("#metaMsg").textContent = "Couldn't connect: " + err.message; }
  });
  $("#metaSave").onclick = async () => {
    try {
      const r = await api("/api/meta/save", { index: parseInt($("#metaPage").value, 10) });
      $("#metaDlg").close(); toast("Connected: " + r.connected); loadSettings(true);
    } catch (err) { $("#metaMsg").textContent = "Couldn't save: " + err.message; }
  };
}

/* ---------------------------------------------------------------- logs */
let logBusy = false, logSig = "";
async function loadLogs(force) {
  if (logBusy) return;
  logBusy = true;
  try { S.logs = await api("/api/logs?n=5000"); renderLogs(force); } catch (e) { /* shown by poll */ } finally { logBusy = false; }
}
function logClass(l) {
  if (/ ERROR |Traceback|^\s+File "|^(\w+Error|Exception)\b/.test(l)) return "err";
  if (/ WARNING /.test(l)) return "warn";
  if (/ INFO (▶|â–¶) /.test(l)) return "step";
  if (/HTTP Request:/.test(l)) return "dim";
  return "";
}
function visibleLogLines() {
  if (!S.logs) return [];
  const q = $("#logFilter").value.trim().toLowerCase(), k = S.logKind;
  return S.logs.log.map(l => [l, logClass(l)]).filter(([l, c]) =>
    (k === "all" || (k === "steps" && c === "step") || (k === "errors" && (c === "err" || c === "warn")))
    && (!q || l.toLowerCase().includes(q)));
}
function renderLogs(force) {
  const all = S.logs ? S.logs.log : [];
  const errs = all.filter(l => logClass(l) === "err").length;
  seg($("#logKind"), [["all", "All"], ["steps", "Steps"], ["errors", `Errors (${errs})`]], S.logKind, v => { S.logKind = v; renderLogs(true); });
  const lines = visibleLogLines().slice(-3000);
  const sig = lines.length + "|" + (lines.length ? lines[lines.length - 1][0] : "") + "|" + S.logKind + $("#logFilter").value;
  if (sig === logSig && !force) return;
  logSig = sig;
  const box = $("#logBox");
  box.replaceChildren(...(lines.length ? lines.map(([l, c]) => h("div", { class: c, text: l.replace(/â–¶/g, "▶") }))
    : [h("div", { text: "(no matching lines)" })]));
  if ($("#logFollow").checked) box.scrollTop = box.scrollHeight;
}
async function copyText(text) {
  try { await navigator.clipboard.writeText(text); return true; } catch (e) {
    const ta = h("textarea", { style: { position: "fixed", left: "-9999px" } }); ta.value = text; document.body.append(ta); ta.select();
    const ok = document.execCommand("copy"); ta.remove(); return ok;
  }
}
function bindLogs() {
  $("#logFilter").addEventListener("input", () => renderLogs(true));
  $("#copyLog").onclick = run(async () => {
    const t = visibleLogLines().map(x => x[0].replace(/â–¶/g, "▶")).join("\n");
    toast(await copyText(t) ? `Copied ${t.split("\n").length} lines.` : "Couldn't copy.", false);
  });
  $("#copyHelp").onclick = run(async () => {
    if (!S.logs) await loadLogs(true);
    const st = S.status || {}, p = st.progress || {}, s = st.schedule || {};
    const errs = S.logs.log.filter(l => /ERROR|WARNING|Traceback/.test(l)).slice(-40);
    const text = ["ClipPilot help bundle " + new Date().toISOString(),
      `Run: ${st.running ? "running" : "idle"}; last step: ${p.actor || ""}: ${p.step || "-"} ${p.detail || ""}`,
      `Daily run: ${s.set_up ? (s.enabled ? "on at " + s.time : "off") : "not set up"}; last: ${s.last || "-"} (${s.result || "-"})`,
      "", "--- errors and warnings (last 40) ---", ...errs,
      "", "--- console of the last run started from the panel ---", ...(S.logs.run_out || []).slice(-60),
      "", "--- log (last 150 lines) ---", ...S.logs.log.slice(-150)].join("\n").replace(/â–¶/g, "▶");
    toast(await copyText(text) ? "Copied: paste it into your message to whoever helps you." : "Couldn't copy.");
  });
  $("#openLog").onclick = run(async () => { await api("/api/open-log", {}); toast("Opened the log file on the PC."); });
}

/* ---------------------------------------------------------------- login */
function showLogin() { $("#login").hidden = false; $("#loginPin").focus(); }
function bindLogin() {
  $("#loginForm").addEventListener("submit", async e => {
    e.preventDefault();
    try { await api("/api/login", { pin: $("#loginPin").value }); $("#login").hidden = true; $("#loginPin").value = ""; go(S.tab); }
    catch (err) { $("#loginMsg").textContent = err.message; }
  });
}

/* ---------------------------------------------------------------- start */
async function start() {
  $$(".tab[data-tab]").forEach(b => b.addEventListener("click", () => go(b.dataset.tab)));
  $$("[data-go]").forEach(b => b.addEventListener("click", () => go(b.dataset.go)));
  // the status bar sticks below the menu: on narrow screens the menu is a sticky bar of 1-2 rows
  const nav = $(".nav"), navH = () => document.documentElement.style.setProperty("--nav-h", (innerWidth <= 860 ? nav.offsetHeight : 0) + "px");
  new ResizeObserver(navH).observe(nav); addEventListener("resize", navH); navH();
  bindMake(); bindPlayer(); bindCreate(); bindSources(); bindSettings(); bindMeta(); bindLogs(); bindLogin();
  try {
    const w = await api("/api/whoami");
    if (!w.authed) showLogin();
  } catch (e) { /* poll shows it */ }
  const tab = (location.hash || "#dashboard").slice(1);
  go(TABS.includes(tab) ? tab : "dashboard");
  window.addEventListener("hashchange", () => {  // typed or bookmarked #page links
    const t = location.hash.slice(1);
    if (t !== S.tab && TABS.includes(t)) go(t);
  });
  poll();
}
start();
