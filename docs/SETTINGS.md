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
| `upload_window` | month | How recent source videos must be: `week`, `month` or `year`. |
| `min_views` | 20000 | Ignore videos with fewer views. |
| `min_video_minutes` / `max_video_minutes` | 3 / 40 | Length of source videos to consider. |
| `candidates_per_topic` | 15 | Search results looked at per topic. |
| `clip_min_seconds` / `clip_max_seconds` | 30 / 59 | Length of each Short (under 60 s so YouTube treats it as a Short). |
| ● `upload` | true | Upload to YouTube, or only save clips to `output/`. |
| ● `privacy` | private | `public` or `private`. See the note about private uploads in [YOUTUBE-SETUP.md](YOUTUBE-SETUP.md). |
| `publish_spacing_hours` | 6 | When public, the 2nd clip of the day is scheduled this many hours after the 1st. |
| `category_id` | "24" | YouTube category (24 = Entertainment, 22 = People & Blogs, 27 = Education, 28 = Science & Technology). |
| `default_tags` | shorts, clips, viral | Tags added to every upload. |
| `llm_model` | claude-code | Which AI to use. See [AI-SETUP.md](AI-SETUP.md). |
| `whisper_model` | base | Speech model for English: `tiny`, `base`, `small`, `medium`. |

Schedule (run time, on/off) is not in `config.yaml`: it lives in Windows Task Scheduler or
cron, and the control panel changes it for you.

## Malayalam clips

With `ml` on, every topic is also searched with "malayalam" added (you can also add topics
written in Malayalam). Titles, headline and description are written in Malayalam script.
Malayalam clips have the headline and credit but **no word-by-word captions**, because
speech-to-text cannot write Malayalam reliably yet. Internally the speech is translated to
English so the AI can pick the best moments.
