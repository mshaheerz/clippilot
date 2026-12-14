# Troubleshooting

Look at the panel first: the activity bar and Dashboard feed show which step is running or
failed (✗), and the **Logs** tab has the full log (`data/clipper.log`) and, for runs started
from the panel, the console output with any Python error (`data/panel_run.log`).

**The web panel doesn't open / "This site can't be reached"**
Double-click **ClipPilot** (or `ClipPilot.bat`) again; it starts the panel or opens the one that
is already running. Still nothing: run `.venv\Scripts\python -m clipper.webpanel` in the ClipPilot folder
to see the error. If port 8765 is used by another program, start it with `--port 8800`.

**The phone can't open the panel**
- Phone access must be on (Settings → Phone access, set on the PC) and the phone on the same Wi-Fi.
- Windows Firewall: the first time, Windows asks whether Python may use the network. Allow
  **Private networks**. If you clicked Cancel, open Windows Security → Firewall & network
  protection → Allow an app through firewall → tick **Private** for Python (`pythonw.exe` in
  the ClipPilot `.venv` folder).
- The Wi-Fi network must be set to **Private** in Windows (Settings → Network → Wi-Fi → your network).
- The PC's address can change after a router restart: use the address / QR code the panel shows now.
- No QR code: run `.venv\Scripts\pip install -r requirements.txt` once (it adds `qrcode`).
- Forgot the PIN: set a new one on the PC, or delete `data/web_panel.json`.

**The same video was clipped twice**
The daily search never picks a used video again: it is remembered in four places (database,
`data/used_videos.txt`, the `.json` next to each clip, and the clip's file name). A link you paste
or queue again IS clipped again, on purpose, but at a different moment: every cut is kept in the
`cuts` table of `data/clipper.db` and new clips stay at least 5 seconds away from old ones.

**Clips from ads or boring videos**
Keep "Skip ads / product promotions" on and raise "Min video quality" in Settings → Quality filters.
`scripts\windows\run_daily.bat --discover-only` lists what would be picked and why the others were skipped.

**"Another ClipPilot run is already going" / Run now shows "Already running"**
Only one run at a time is allowed (schedule, panel or command line), so two runs never fight over
the CPU or the same files. Wait for it to finish. If the PC crashed mid-run the lock
(`data/run.lock`) is ignored automatically once that process is gone.

**The panel says a step is running but nothing changes for a long time**
Whisper (speech to text) and Claude can take several minutes; the timers keep counting while they
work. If the timer passes about 20 minutes on one step with no change, the run probably died:
check the Logs tab. The panel then shows "the last run stopped unexpectedly".

**"Access blocked: … has not completed the Google verification process"**
The Google account you signed in with is not a test user. Add it: Google Cloud console →
OAuth consent screen / Google Auth Platform → Audience → Test users. See [YOUTUBE-SETUP.md](YOUTUBE-SETUP.md).

**Uploads worked, then stopped after about a week ("YouTube sign-in expired", `invalid_grant`)**
Usually the app is in Testing mode, which ends the sign-in after 7 days. Press **Reconnect** on YouTube in Settings,
or publish the app once (Audience → Publish app) so it stops happening.

**Uploaded videos are private**
Expected for new API projects; publish them in YouTube Studio. See "Two Google limits" in
[YOUTUBE-SETUP.md](YOUTUBE-SETUP.md).

**"Claude Code CLI not found" / "claude failed"**
Install Claude Code and run `claude` once to sign in ([AI-SETUP.md](AI-SETUP.md)). On Linux,
save the daily run time again in Settings (or run `scripts/linux/schedule.sh`) so the cron job knows where `claude` is.

**"no suitable videos found today"**
Add more or broader topics, set `upload_window: year`, or lower `min_views`.
Malayalam Creative Commons videos are rarer than English ones.

**"no clips produced"**
Every video tried was rejected (too little speech, wrong language, Claude's quality / ad check,
or no clip scored high enough). A run tries up to `max_videos_per_run` videos (default 6) before
giving up; raise it in the Sources tab, add topics, or lower `min_quality` / `min_clip_score`.

**Videos on my topics are never picked**
Check the Sources tab: skip words that clash with your topics are ignored automatically and
listed there. Other skip words (e.g. `minecraft`) still apply unless the video's title/tags
contain its own topic. Run `--discover-only` to see why each video was skipped.

**`cannot import name 'progress' from 'clipper.common'` (uploads failed)**
Happened when ClipPilot was updated while a run was going: the run loaded an uploader written
for the new version hours later. Fixed: every run now loads all its code at start. Just run again.

**Clips from a channel I don't want (lies, hate speech, …)**
Add it to **Blocked channels** (Sources tab), or right-click one of its clips on the Dashboard →
Block this channel. Clips already made or posted are not removed: delete those yourself in
`output/` and YouTube Studio.

**No "Most replayed" / comment / chat signals**
Small or new videos have no Most-replayed graph, many have no timestamp comments, and Twitch
removed chat replay downloads for most VODs. Then the sound / picture signals (loud moments,
laughter / cheering, fast cuts) are used as a hint, and the transcript (or, for Twitch / Kick,
the creator's top clips of the week). The log says which signals were used.

**"Clip it now" says "all good moments already clipped" / the channel is blocked**
A video you clipped before is cut again at the next best moment. When every good moment is already
a clip, the run says "all good moments already clipped (N cuts)" and lists the earlier cuts. While
you paste a link, the panel shows "Already clipped N times" with those cuts. Blocked channels are
never used. The reason is shown in the panel and the log.

**Find & clip: "nothing about ... under Creative Commons"**
Most news and trending videos are not Creative Commons. Try other words, or tick "Include non-CC
videos (at your own risk)" for that one run: reposting someone else's video can get your channel a
copyright strike.

**YouTube download errors (`Sign in to confirm you're not a bot`, `HTTP Error 403`, `nsig`)**
The bot check usually means too many requests in a short time: ClipPilot waits and tries again (up to
about 4 minutes), keeps the video for a later run, and stops after two refused videos. Leave a few hours
before the next run. Otherwise: YouTube changes often. Each run updates yt-dlp automatically; also make sure Deno is installed
(`deno --version`). If it keeps happening from a server or VPN, YouTube is blocking that address:
run it from home.

**Captions show boxes instead of letters (Linux)**
Install the fonts: `sudo apt install fonts-noto-core fonts-dejavu-core`.

**The scheduled run did not happen**
- Windows: Task Scheduler → **ClipPilot** → History. The PC must be logged in.
- Linux: `crontab -l` must show two lines ending in `# clippilot`, and the cron
  service must be running (`systemctl status cron`, or `cronie` on Fedora/Arch).
