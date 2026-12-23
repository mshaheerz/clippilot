# Settings (`config.yaml`)

Most of these can be changed in the control panel (marked ●). The others are for fine-tuning:
edit `config.yaml` with any text editor. Comments (`# ...`) are fine to keep.

| Setting | Default | Meaning |
|---|---|---|
| ● `search_topics` | podcast motivation, … | What to search YouTube for. The best videos across all topics are used. |
| ● `exclude_keywords` | minecraft, music video, … | Skip videos whose title or tags contain any of these. **Your topics win**: a skip word that is (part of) one of your topics (or of the trending searches) is ignored, and a video whose title/tags contain the topic it was found for is not skipped for a generic skip word. Ad/promotion filters always apply. The Sources tab shows which skip words are ignored. |
| ● `blocked_channels` | empty | Never use videos from these channels: a channel name, @handle, channel link or channel ID (UC...). Checked before anything is downloaded, for every source. An @handle also blocks videos that tag it in the title (the person as a guest). In the panel: Sources tab, or right-click a clip on the Dashboard → Block this channel. |
| `exclude_description_keywords` | courtesy | Skip videos whose description contains these ("courtesy" usually means re-used TV footage). |
| ● `languages` | `[en, ml]` | Spoken languages to clip: `en` English, `ml` Malayalam, or both `[en, ml]`. |
| `whisper_model_ml` | small | Speech model for Malayalam (bigger = better but slower). |
| `ml_max_minutes` | 15 | Only the first N minutes of a Malayalam video are used (speech-to-text is slow on a normal CPU). |
| ● `clips_per_day` | 2 | Shorts made per run (1-3). |
| ● `creative_commons_only` | true | Only use videos the creator marked "Creative Commons". Keep this on. |
| ● `skip_promotional` | true | Skip ads / product promotions: sales words + phone/WhatsApp in the description, ad words in the title, and Claude's check. |
| ● `min_quality` | 6 | Claude rates each video 1-10 (from its title/description, then from the transcript); lower ones are skipped. 0 = off. |
| ● `min_clip_score` | 7 | Clips Claude scores below this (1-10) are dropped. 0 = off. |
| ● `keep_stories` | true | A video that tells one story (cartoon story, horror tale, short film) becomes one Short with the beginning, the middle and the ending, joined from several parts, instead of one cut-out moment. The AI decides if it is a story; other videos work as before. If the story can't be fitted, a single moment is used. |
| ● `story_max_seconds` | 170 | The longest such a Short may be (30-175; YouTube allows 3 minutes). YouTube blocks a Short over 60 seconds worldwide while it has a copyright claim: use 59 to stay under that. |
| `story_max_minutes` | 20 | Longer videos are never told whole (Malayalam: also not over `ml_max_minutes`). |
| ● `max_clips_per_channel` | 2 | At most this many clips from one channel within `channel_window_days` (counted from the database and the clips in `output/`). Also: at most one video per channel per run. 0 = no limit. Replaces the old `channel_cooldown_days`; if only that old key is set, it is used as the window. |
| `channel_window_days` | 7 | The window for `max_clips_per_channel`. |
| `widen_search` | true | When fewer usable videos are found than needed, search a second time, wider: your topics over the last year plus everyday queries in your languages (e.g. Malayalam comedy, vlogs, interviews), still Creative Commons only. Use your own list instead with `extra_queries: [...]`. `--discover-only` lists why every candidate was skipped. |
| ● `discovery_mode` | both | `topics` = search your topics; `trending` = per topic the most viewed videos of this week plus "<topic> funny moments / reaction / heated"; `both` = all. Candidates are ranked by **velocity**: views per hour, boosted by like and comment ratios. |
| `hype_queries` | funny moments, reaction, heated | Words added to each topic for the trending searches. |
| ● `max_videos_per_run` | 6 | If Claude rejects a video (or it has too little speech / wrong language), the next one is tried, until `clips_per_day` clips are made or this many videos were tried. |
| ● `weight_heatmap` | 1.0 | Viewer signal: YouTube's "Most replayed" graph. 0 = off. |
| ● `weight_comments` | 0.6 | Viewer signal: timestamps people write in the top ~200 comments ("3:42 💀"), weighted by likes and emoji. 0 = off. |
| ● `weight_chat` | 0.8 | Viewer signal: chat replay of streams: messages per 10 s and emote bursts (LUL, KEKW, OMEGALUL, W, 💀). 0 = off. |
| ● `weight_loudness` | 0.4 | Sound signal: sudden loud moments (shouting, a crash), compared with the 30 s around them. Measured on this PC with ffmpeg. 0 = off. |
| ● `weight_laughter` | 0.5 | Sound signal: laughter / cheering / applause (loud, noise-like sound for 1 s or more). A heuristic: big explosions or engines can also count. 0 = off. |
| ● `weight_scenes` | 0.3 | Picture signal: fast cutting (scene changes per 20 s). Downloads a tiny 144p copy of the video; 0 = off, skips that download. |
| `comment_limit` / `hype_windows` | 200 / 4 | How many top comments are read; how many hype windows are given to Claude. |
| ● `allowed_creators` | empty | Creators on Twitch / Kick / YouTube / Rumble you have permission to clip. See below. |
| `creator_items` | 8 | Clips / streams looked at per allowed creator and list. |
| `upload_window` | month | How recent source videos must be: `week`, `month` or `year`. |
| `min_views` | 20000 | Ignore videos with fewer views. |
| `min_video_minutes` / `max_video_minutes` | 3 / 40 | Length of source videos to consider. |
| `candidates_per_topic` | 15 | Search results looked at per topic. |
| `clip_min_seconds` / `clip_max_seconds` | 30 / 59 | Length of each Short (under 60 s so YouTube treats it as a Short). |
| ● `upload` | true | Master switch: post clips (to the platforms switched on below), or only save them to `output/`. |
| ● `auto_upload` | true | Off: new clips are still made but are not posted; they wait in the Editing page's inbox, where each platform has its own Upload button. |
| ● `privacy` | private | YouTube: `public` or `private`. See the note about private uploads in [YOUTUBE-SETUP.md](YOUTUBE-SETUP.md). |
| `publish_spacing_hours` | 6 | When public, the 2nd clip of the day is scheduled this many hours after the 1st. |
| `category_id` | "24" | YouTube category (24 = Entertainment, 22 = People & Blogs, 27 = Education, 28 = Science & Technology). |
| `default_tags` | shorts, clips, viral | YouTube tags added to every upload. |
| ● `platforms` | YouTube on, others off | Where clips are posted. See below. |
| `llm_model` | claude-code | Which AI to use: claude-code, codex, antigravity, opencode or an AI Gateway model id. See [AI-SETUP.md](AI-SETUP.md). |
| `llm_fallback` | "" | Backup agent when the main one fails (claude-code, codex, antigravity, opencode; empty = none). |
| `opencode_model` | "" | Model OpenCode uses, as provider/model (e.g. opencode/big-pickle). Empty = OpenCode's default. |
| `whisper_model` | base | Speech model for English: `tiny`, `base`, `small`, `medium`. |
| `reframe` | auto | `auto`: a clip with a face is cropped to 9:16 following the speaker; a stream with a small face-cam at the side becomes face-cam on top, gameplay below; clips or stretches without a face (gameplay, screen recordings, graphics) keep the blurred-background frame. `blur`: always the blurred frame. |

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

## How moments are picked (hype signals)

The goal is views, not "valuable" content. For each video ClipPilot first looks at where real
viewers reacted, combines the signals (with the weights above) into a hype score for every
second, and gives Claude the best 30-59 s windows together with the transcript:

1. **Most replayed** graph (YouTube shows it on popular videos).
2. **Comment timestamps**: "2:41 💀💀" in the top comments, weighted by likes and emoji.
3. **Chat replay spikes** for streams (YouTube live replays; Twitch/Kick where available).
4. **Loud moments**, 5. **laughter / cheering** and 6. **fast cuts**, measured from the video
   itself with ffmpeg + numpy (no AI models, nothing uploaded, a few seconds per video).

When viewer signals (1-3) exist, every clip **must overlap one of the top 3 windows** (at least 10 s): the
answer is checked, Claude is asked once more if it picked elsewhere, and if it still misses,
ClipPilot cuts the hottest window itself, trimmed to sentence boundaries.
With only sound / picture signals (4-6), the windows are a hint: Claude prefers them but may
pick a clearly better moment elsewhere. With no signals at all, Claude reads the transcript
alone and may pick anywhere.

Every clip then gets a **hype score from 0 to 100**. Each signal counts half its average
and half its peak inside the clip (100 = the video's hottest second), weighted like above.
Together the signals make 70 % of the score and Claude's virality 30 %; with no signals the
score is the virality × 10. The panel's clip player shows the score and each part. When
there are several clips, the higher score goes first. Claude scores every clip for
scroll-stopping potential (hook in the first 2 seconds, surprise, drama, humor, energy, payoff)
and returns `hook_strength` and `virality` (1-10) with a reason; `min_clip_score` applies to
`virality`. The ad filter and `min_quality` still apply. The log and the panel feed show which
signals were used for each clip.

## Allowed creators (Twitch, Kick, YouTube, Rumble)

> **Only add creators who allow clipping**: a public clipping policy, a clipping program, or
> their written permission. Reposting anyone else's streams can get your channels struck.

The list is **empty by default**, so nothing is taken from these platforms until you add
someone (Sources tab in the control panel, or `config.yaml`):

```yaml
allowed_creators:
- platform: twitch            # twitch | kick | youtube | rumble
  channel: somestreamer
  permission_note: https://example.com/their-clipping-policy
```

An entry without `permission_note` is ignored. For each creator ClipPilot lists their top clips
of the last 7 days and their recent streams (yt-dlp). Short clips are used whole (Claude may
trim them); long streams are only used around chat / viewer spikes, and only those parts are
downloaded. The language and Creative Commons filters do not apply to these creators (you have
their permission), the ad filter does. Every clip credits the creator and links the original.

## Malayalam clips

With `ml` on, every topic is also searched with "malayalam" added (you can also add topics
written in Malayalam). Titles, headline and description are written in Malayalam script.
Malayalam clips have the headline and credit but **no word-by-word captions**, because
speech-to-text cannot write Malayalam reliably yet. Internally the speech is translated to
English so the AI can pick the best moments.
