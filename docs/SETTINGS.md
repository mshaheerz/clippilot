# Settings (`config.yaml`)

Most of these can be changed in the control panel (marked ●). The others are for fine-tuning:
edit `config.yaml` with any text editor. Comments (`# ...`) are fine to keep.

| Setting | Default | Meaning |
|---|---|---|
| ● `search_topics` | podcast motivation, … | What to search YouTube for. The best videos across all topics are used. |
| ● `exclude_keywords` | gameplay, music video, … | Skip videos whose title or tags contain any of these. |
| `exclude_description_keywords` | courtesy | Skip videos whose description contains these ("courtesy" usually means re-used TV footage). |
| ● `languages` | `[en, ml]` | Spoken languages to clip: `en` English, `ml` Malayalam, or both `[en, ml]`. |
| `whisper_model_ml` | small | Speech model for Malayalam (bigger = better but slower). |
| `ml_max_minutes` | 15 | Only the first N minutes of a Malayalam video are used (speech-to-text is slow on a normal CPU). |
| ● `clips_per_day` | 2 | Shorts made per run (1-3). |
| ● `creative_commons_only` | true | Only use videos the creator marked "Creative Commons". Keep this on. |
| ● `skip_promotional` | true | Skip ads / product promotions: sales words + phone/WhatsApp in the description, ad words in the title, and Claude's check. |
| ● `min_quality` | 6 | Claude rates each video 1-10 (from its title/description, then from the transcript); lower ones are skipped. 0 = off. |
| ● `min_clip_score` | 7 | Clips Claude scores below this (1-10) are dropped. 0 = off. |
| ● `channel_cooldown_days` | 7 | Don't use the same channel again within this many days (also: at most one video per channel per run). 0 = off. |
| `upload_window` | month | How recent source videos must be: `week`, `month` or `year`. |
| `min_views` | 20000 | Ignore videos with fewer views. |
| `min_video_minutes` / `max_video_minutes` | 3 / 40 | Length of source videos to consider. |
| `candidates_per_topic` | 15 | Search results looked at per topic. |
| `clip_min_seconds` / `clip_max_seconds` | 30 / 59 | Length of each Short (under 60 s so YouTube treats it as a Short). |
| ● `upload` | true | Master switch: post clips (to the platforms switched on below), or only save them to `output/`. |
| ● `privacy` | private | YouTube: `public` or `private`. See the note about private uploads in [YOUTUBE-SETUP.md](YOUTUBE-SETUP.md). |
| `publish_spacing_hours` | 6 | When public, the 2nd clip of the day is scheduled this many hours after the 1st. |
| `category_id` | "24" | YouTube category (24 = Entertainment, 22 = People & Blogs, 27 = Education, 28 = Science & Technology). |
| `default_tags` | shorts, clips, viral | YouTube tags added to every upload. |
| ● `platforms` | YouTube on, others off | Where clips are posted. See below. |
| `llm_model` | claude-code | Which AI to use. See [AI-SETUP.md](AI-SETUP.md). |
| `whisper_model` | base | Speech model for English: `tiny`, `base`, `small`, `medium`. |

## Platforms

```yaml
platforms:
  youtube:   {enabled: true}
  instagram: {enabled: false, share_to_feed: true, ig_user_id: "", extra_hashtags: [reels]}
  facebook:  {enabled: false, page_id: "", extra_hashtags: [reels]}
  tiktok:    {enabled: false, privacy: SELF_ONLY, extra_hashtags: [fyp]}
```

| Setting | Meaning |
|---|---|
| ● `enabled` | Post to this platform (control panel → Settings → Platforms). |
| `share_to_feed` | Instagram: also show the Reel on your profile grid. |
| `ig_user_id` / `page_id` | Normally empty: `--connect-meta` saves them in `data/meta.json`. Set only to override. |
| `privacy` | TikTok: `SELF_ONLY` (only you; the only option before TikTok audits your app), `MUTUAL_FOLLOW_FRIENDS`, `FOLLOWER_OF_CREATOR`, `PUBLIC_TO_EVERYONE`. |
| `extra_hashtags` | Added to the AI hashtags on that platform. |

Captions are built from the AI title, description and hashtags plus a credit line, within each
platform's limit (Instagram 2200 characters / 30 hashtags, TikTok 2200). Logins and secrets are
never in `config.yaml`: they are in `.env` and `data/` (both gitignored). Setup:
[Instagram + Facebook](INSTAGRAM-FACEBOOK-SETUP.md), [TikTok](TIKTOK-SETUP.md).

Schedule (run time, on/off) is not in `config.yaml`: it lives in Windows Task Scheduler or
cron, and the control panel changes it for you.

## Malayalam clips

With `ml` on, every topic is also searched with "malayalam" added (you can also add topics
written in Malayalam). Titles, headline and description are written in Malayalam script.
Malayalam clips have the headline and credit but **no word-by-word captions**, because
speech-to-text cannot write Malayalam reliably yet. Internally the speech is translated to
English so the AI can pick the best moments.
