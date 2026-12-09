# Roadmap

## More platforms (done)

Clips can now go to **Instagram Reels**, **Facebook Page Reels** and **TikTok** as well as YouTube
Shorts, each with its own on/off switch (see [Instagram + Facebook](INSTAGRAM-FACEBOOK-SETUP.md),
[TikTok](TIKTOK-SETUP.md)). Next steps here:

- TikTok audit so posts can be public (until then TikTok only allows private `SELF_ONLY` posts).
- Spread Instagram/Facebook/TikTok posts over the day like YouTube's `publish_spacing_hours`.
- Retry a failed platform post on the next run.

## Phone control (planned)

The clipping itself needs a real computer: downloading, speech-to-text and video rendering
take 10-30 minutes of full CPU. That is too heavy for a phone (iPhone does not allow it at all;
Android only through Termux, slowly and with battery and background limits). So the plan is to
**control** it from the phone, while it keeps running on a PC or server:

1. **Telegram bot (first choice)**, works on any phone with nothing to install:
   - message when clips are uploaded, with the links, and when something fails
   - `/status`, `/run`, `/clips`, `/pause`, `/resume`, change topics and languages by chat
   - optional "approve before upload": the bot sends the clip, you tap ✅ to upload or ❌ to skip
2. **Phone-friendly web page** with the same controls as the control panel, reachable on home
   Wi-Fi: **done**, the web panel with phone access ([WEB-PANEL.md](WEB-PANEL.md)).

## Run without your PC on (planned)

Run it on a small Linux cloud server (2-4 CPU cores, about 4-8 GB RAM) with `install.sh` +
`scripts/linux/schedule.sh`. Combined with the Telegram bot, nothing needs to stay on at home.
Note: YouTube often blocks downloads from cloud servers, so this needs testing first.

## Viral moments + more sources (done)

Viewer signals (Most replayed, comment timestamps, chat spikes), virality scoring by Claude,
trending discovery, and allow-listed Twitch / Kick / YouTube / Rumble creators.
Still open:
- Twitch chat replay: Twitch stopped serving most VOD chat to tools; ClipPilot falls back to the
  creator's top clips of the week. A Twitch API (Helix) client ID would allow better clip lists.
- Kick: yt-dlp cannot list a channel's clips, so Kick's web API is tried (often blocked by
  Cloudflare); single Kick clip / VOD links work with `--video`.
- Learn from our own results: feed back which clips got the most views per platform.

## Other ideas

- More languages (Hindi, Tamil, Arabic, …): mainly search terms, fonts and AI title rules.
- Better Malayalam captions with a Malayalam-trained speech model.
- Pick the thumbnail frame and add a title card.
