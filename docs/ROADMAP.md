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
2. **Phone-friendly web page** with the same controls as the control panel, reachable on home Wi-Fi.

## Run without your PC on (planned)

Run it on a small Linux cloud server (2-4 CPU cores, about 4-8 GB RAM) with `install.sh` +
`schedule.sh`. Combined with the Telegram bot, nothing needs to stay on at home.
Note: YouTube often blocks downloads from cloud servers, so this needs testing first.

## Other ideas

- More languages (Hindi, Tamil, Arabic, …): mainly search terms, fonts and AI title rules.
- Better Malayalam captions with a Malayalam-trained speech model.
- Pick the thumbnail frame and add a title card.
