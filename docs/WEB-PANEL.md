# The web panel

ClipPilot's control panel runs in your browser. It's a small web server on your own computer
(Python only, nothing to install beyond `requirements.txt`), and nothing is sent to the internet.

| | Windows | Linux / macOS |
|---|---|---|
| Open it | double-click **ClipPilot** on the Desktop, or `ClipPilot.bat` | `./clippilot.sh` (keep the terminal open, or `./clippilot.sh &`) |
| Address | http://127.0.0.1:8765 | same |
| Other port | `ClipPilot.bat --port 8800` | `./clippilot.sh --port 8800` |

Opening it again while it already runs just opens the browser on the running panel. To stop it,
close its terminal on Linux. On Windows it runs without a window, so end `pythonw.exe` in Task
Manager, or just leave it running: it uses almost no CPU when idle.
The older window-style panel (`scripts/windows/control_panel.bat` / `scripts/linux/control_panel.sh`) still works and edits
the same settings.

## Pages

- **Dashboard**
  - The run bar shows what is happening right now: who is working (yt-dlp, Whisper, Claude,
    ffmpeg, YouTube API, …), the step, a progress bar and timers. **Stop** ends the run.
  - **Make clips** has these options:
    - **Clip it now**: paste a YouTube link (or a Twitch / Kick / Rumble link from an allowed
      creator) and only that video is clipped. Blocked channels are refused with the reason.
      A video clipped before is cut again at a **different** moment: while you paste, the panel
      shows "Already clipped N times" with the earlier cuts, and the run skips it with "all good
      moments already clipped (N cuts)" when nothing good is left.
    - **Add to queue**: queued links are used first in the next daily run, before the search
      (same re-cut rule).
    - **Auto-find today**: runs the normal daily search now (your topics and languages).
    - **🔥 Find trending**: ignores your topics and languages. Reads Google Trends (India) and
      viral Kerala / India searches (most viewed this week) plus your allowed creators, picks the
      hottest usable video and makes 1 clip. The feed says which video it picked and why.
    - **Find & clip**: type a subject (e.g. *Avengers: Doomsday*). Claude writes English and
      Malayalam search queries, recent and most-viewed videos are searched, Claude keeps only the
      ones really about it, and the best one is clipped (1 clip). If the Creative Commons rule
      leaves nothing, the feed says so: tick **Include non-CC videos (at your own risk)** to allow
      them for that one run (off by default, and it unticks itself).
    - All of them still skip blocked channels, ads and videos already used by the search.
  - The **live activity feed** has one line per step, with coloured avatars per tool.
  - **Latest clips** shows 9:16 cards. Click one to play it, see its **hype score**, and
    **Publish** a clip that is waiting (it stays private), or **Block channel**.
- **Clips**: every clip in `output/`, filterable by posted / waiting / failed and searchable by
  title or channel. Each one can be played in the browser, downloaded or deleted. A deleted clip is moved
  to `output/_deleted/<date>/`, not erased. The **Created** filter shows the videos made in Create.
- **Create**: make an original animated Short from a topic (Malayalam or English): Claude writes
  the script, you can edit it, and **Make video** draws it on your PC. Three steps: Idea, Script, Video.
  See [CREATE.md](CREATE.md).
- **Sources**
  - Discovery mode, languages and topics.
  - The link queue.
  - The weight of each hype signal (0 = off).
  - Allowed creators.
  - Blocked channels: blocking and the queue save at once.
- **Settings**
  - Daily run on/off and time (Windows Task Scheduler "ClipPilot" / cron).
  - Clips per day, videos per run, and at most N clips per channel per week.
  - Quality filters.
  - Platforms, with **Connect** / **Reconnect** (always a fresh sign-in) and **Disconnect** for YouTube.
  - Phone access.

  **Save** writes only the changed lines of `config.yaml` and keeps your comments.
- **Logs**: the full log, live, filtered by All / Steps / Errors. **Copy**, **Copy for help**
  (the run state, the last errors and the end of the log, ready to paste into a chat), and **Open file**.

The pages update by themselves: every 1.5 s during a run, every 4 s otherwise.

## Hype score (0-100)

Every clip gets a score showing how strongly people reacted at that moment. It is made from:

| Signal | Where it comes from |
|---|---|
| Most replayed | YouTube's "Most replayed" graph |
| Comments | timestamps in the top comments ("3:42 💀") |
| Chat | chat replay spikes of streams |
| Loud moments | sound much louder than the 30 s around it (ffmpeg, on this PC) |
| Laughter / cheering | loud, noise-like sound lasting a second or more (ffmpeg, on this PC) |
| Fast cuts | scene changes per 20 s, from a tiny 144p copy of the video |

Each signal counts half its average and half its peak inside the clip. The signals together
make up 70 % of the score, and Claude's virality rating (1-10) the other 30 %. The clip
player shows each part.

With viewer signals (the first three), every clip must land on one of the hottest windows.
Without them, the sound and picture signals are only a hint to Claude, because a loud
moment isn't always a good one. No AI models are used for these signals: only ffmpeg and
numpy. The extra work takes a few seconds per video.

## Phone access (optional)

Off by default: the panel only answers on this computer (127.0.0.1). The PC must be on (and
ClipPilot running) for the phone to reach it.

1. Settings → **Phone access** → switch it on and set a PIN of 4 to 8 digits. You can only
   change this on the computer itself, not from the phone.
2. If the box says Windows Firewall may block the phone, click **Allow in Windows Firewall** and
   say Yes in the Windows prompt (once). It adds the rule "ClipPilot panel (phone)": this port,
   home-network and Tailscale addresses only.
3. **At home:** the panel shows the Wi-Fi address (for example `http://192.168.0.20:8765`) and a
   QR code. Scan it with the phone, which must be on the same Wi-Fi.
4. **Anywhere (free, Tailscale):** install Tailscale on the PC (tailscale.com/download) and the
   Tailscale app on the phone, and log in with the same account on both. Within a minute the box
   shows an "Anywhere" address like `http://desktop-abc.tail1234.ts.net:8765` (or
   `http://100.x.y.z:8765`) and its QR code. It works on mobile data while Tailscale is on in the
   phone. Nothing is opened to the internet: only your own Tailscale devices can reach it.
5. Enter the PIN once. The phone stays signed in for 30 days, also across panel restarts. After 5
   wrong PINs, the panel waits a minute. A new PIN signs every phone out.

Only addresses on the home network or the Tailscale network may connect (others get "403").
Don't use phone access on public Wi-Fi. The PIN is stored hashed in `data/web_panel.json`
(sessions too, as hashes); delete that file to reset it.

## Tags and hashtags (every upload)

Claude writes these for every clip and created video. The player in the panel shows them before
you publish.

- **3-5 hashtags, the same on every platform:** one broad, two or three specific, and one for the
  language or region (e.g. `#malayalam`). Clips also get the creator's name, since fans search for
  it. Trending videos get the trend first, e.g. `#ipltrade`. Empty words like `#viral` and `#fyp`
  are dropped. YouTube ignores all hashtags on a video that has more than 15, and Instagram favours
  a few relevant ones.
- **YouTube search tags:** 8-12 keywords people really type, in Malayalam script and in
  English/Manglish spellings, plus the trend and the creator's name. Generic `default_tags` such
  as `viral` and `clips` are skipped. The total stays under YouTube's 500 characters.
- **Title:** the search words come first. There is no `#shorts` in the title, because a vertical
  video under 3 minutes is a Short anyway. `#shorts` goes at the end of the description's hashtag
  line.
- **Category:** Claude picks one (Sports, Gaming, Comedy, Education, …). It falls back to
  `category_id` in config.yaml.
