# Troubleshooting

Look at the log first: control panel → Dashboard, or `data/clipper.log`.

**"Access blocked: … has not completed the Google verification process"**
The Google account you signed in with is not a test user. Add it: Google Cloud console →
OAuth consent screen / Google Auth Platform → Audience → Test users. See [YOUTUBE-SETUP.md](YOUTUBE-SETUP.md).

**Uploads worked, then stopped after about a week (`invalid_grant`, `Token has been expired or revoked`)**
The app is in Testing mode, which ends the sign-in after 7 days. Press **Reconnect YouTube**,
or publish the app once (Audience → Publish app) so it stops happening.

**Uploaded videos are private**
Expected for new API projects; publish them in YouTube Studio. See "Two Google limits" in
[YOUTUBE-SETUP.md](YOUTUBE-SETUP.md).

**"Claude Code CLI not found" / "claude failed"**
Install Claude Code and run `claude` once to sign in ([AI-SETUP.md](AI-SETUP.md)). On Linux,
run `./schedule.sh` again afterwards so the cron job knows where `claude` is.

**"no suitable videos found today"**
Add more or broader topics, set `upload_window: year`, or lower `min_views`.
Malayalam Creative Commons videos are rarer than English ones.

**"no clips produced"**
The videos found had too little speech or the wrong language. It tries again tomorrow
with new videos. Add more topics if it keeps happening.

**YouTube download errors (`Sign in to confirm you're not a bot`, `HTTP Error 403`, `nsig`)**
YouTube changes often. Each run updates yt-dlp automatically; also make sure Deno is installed
(`deno --version`). If it keeps happening from a server or VPN, YouTube is blocking that address:
run it from home.

**Captions show boxes instead of letters (Linux)**
Install the fonts: `sudo apt install fonts-noto-core fonts-dejavu-core`.

**The scheduled run did not happen**
- Windows: Task Scheduler → **AI YouTube Clipper** → History. The PC must be logged in.
- Linux: `crontab -l` must show two lines ending in `# ai-youtube-clipper`, and the cron
  service must be running (`systemctl status cron`, or `cronie` on Fedora/Arch).
