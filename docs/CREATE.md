# Create: original animated Shorts

**Director mode** adds reusable film sets, generated image assets, actors and editable
camera shots beside the existing looks. Start with **Director → Kitchen, illustrated** under *Try an example*.
See [Director mode](DIRECTOR.md) for image generation, world reuse and shot controls.

The **Create** page makes **your own** Shorts and Reels: a voice tells a short story or facts,
and animated scenes illustrate it. Classic looks and style kits draw the artwork by code;
Director can use generated or imported images in reusable film sets.

- **Classic looks need no footage:** their pictures are drawn locally. Director uses saved image assets.
- **Choose your writing agent and voice:** free Edge voices and local rendering need no API key.
  Image generation uses the selected provider's available tool and usage limits; paid voices are optional.
- **Clipping is not touched:** the daily run, the queue and the clip settings work as before.

## How to make one

The page has three steps at the top: **Idea**, **Script** and **Video**. The column on the
right stays in view while you scroll and holds the main button of each step.

1. Open ClipPilot and go to **Create**. It opens on **Idea**:
   - **What is the video about?**: type a topic, for example *A school day in 90s Kerala* or
     *Why octopuses are so smart*, or click one of the **Trending now** topics under the box.
     Leave it empty and the AI picks one.
   - **Look**: one card per style; hover a card (on a phone: tap it) and its example video plays,
     also bigger in the right column. See the table below.
   - Right column: **Language** (voice, captions and title), **Voice** (the chosen one with ▶ to
     hear it; **Change** opens every service, its voices and its key box, see *Voices* below),
     **Length** (Auto, or 30 seconds to about 2:45, see *Length* below), and under *Speaking speed and extra wishes* the speed and
     wishes such as *funny tone* or *footer text KERALA KAALAM*.
2. Click **Write script**. The page moves to **Script** and shows a note while the AI writes; in
   about a minute the script appears. Each scene is one row: on-screen title, what the voice says,
   its scene type, and buttons to move it up or down or remove it. Text boxes grow with the text.
   The right column has the title, description, hashtags and footer. **Edit as JSON** shows
   everything, including what is drawn in each scene. **Change** next to the look goes back to
   Idea: voice and speed apply to this script, a new look or language needs a new script.
3. Click **Make video**. The page moves to **Video** and shows the steps (script, voice, drawing,
   frame check, saved). It takes about 1-2 minutes.
4. The finished video plays there, with six stills to jump to, **Publish**, **All details**,
   **Download**, **Change the script** and **New video**. It is also under **Created videos** and
   in **Clips** with a **Created** label. Publishing goes to the platforms turned on in Settings,
   and YouTube stays private unless you chose Public.

**Write + make video** does steps 3 and 4 in one go, without the chance to edit.

## Length

**Auto** (the default) lets the story decide: the AI first lists what has to happen, then gives each
event its own scene. A quick fact stays around 20-35 seconds, a list or explainer 35-60, a story
60-100, and a life story, history or mystery goes up to about 2:45. Pick 30 s to **Max** to set it yourself.

- A YouTube Short ends at 3 minutes. When the voice runs over that, ClipPilot reads the script once more,
  a little faster (up to 25%). If that is not enough it stops **before** drawing and asks you to remove a scene.
- Director films go up to 2 minutes. Vault Game holds 2 to 8 facts, about a minute at most.
- Drawing time grows with the length. 3D Low-Poly needs 10-20 minutes per minute of video on a laptop
  without a graphics card; the other looks need about 1-5.
- Over one minute, YouTube blocks a Short that has a copyright claim. Create's own voice, pictures and
  sounds are fine; be careful when you add music in the editor.

## What the AI costs

Every look card shows about how many **AI tokens** one video takes, and the right column adds what they would cost. With an agent app
(Claude Code, Codex ...) you pay nothing extra: the tokens count toward your plan's limit. The dollar figure is what the same tokens
cost with an API key. It is an estimate for the chosen language and length: the script, new pictures or 3D things, and the look at three
finished frames. An agent app also sends its own start-up text and may think longer, which is not counted. Malayalam takes several
times more tokens for the words than English. Drawing the video and the free Edge voice use no AI.

## Trending → Create

**Let the AI pick a trend and make the video** (under the topic box) makes a video about something people are searching for right now, in
one click:

1. ClipPilot reads today's **Google Trends (India)** top searches and the top **Google News**
   headlines (Malayalam or English, matching your language). This is free and needs no key.
2. Claude picks the one topic that makes the best Short for a general audience: a curiosity,
   explainer, fun facts or nostalgia angle. It never picks deaths, accidents, crimes, disasters,
   court cases, politics, religion disputes, health scares or private people. It writes an
   **original** script with its own angle, not a retelling of an article or another creator's
   video, and sticks to well-known facts.
3. The video is made as usual and is **not posted**. The bar at the top shows what was found,
   which trend Claude picked and why. The script card shows it too, and you can still edit the
   script and click **Make video** again.

**Trending now** under the topic box shows today's trends as small buttons (hover one for its
headline and search count). Click one to put it in the topic box, then **Write script** as usual.
**Refresh** reads them again.
**Make video + post (private)** makes the video and posts it right away.

## Voices

| Service | Cost | Key | Good to know |
|---|---|---|---|
| **Microsoft Edge** | free | none | *Livelier* Midhun / Sobhana: slightly faster and higher, with storyteller pauses. Midhun, livelier is the Malayalam default. |
| **IndicF5** (Malayalam only) | free | optional `HF_TOKEN` | Copies the tone of a short sample clip. Your script text goes to AI4Bharat's public Hugging Face demo, which has a daily limit and can be busy. The sample speakers are Tamil, Kannada and Marathi, so the accent can be slightly off. |
| **Sarvam Bulbul** | ₹20 (v4 Flash) or ₹30 (v3) per 10,000 characters, ₹100 free | `SARVAM_API_KEY` | Made for Indian languages. Audio may be used commercially, the free credit included. |
| **ElevenLabs** (Eleven v4) | by plan | `ELEVENLABS_API_KEY` | The free plan is not for commercial use and needs "elevenlabs.io" in the title; paid plans include a commercial licence. |

Prices checked 2026-12-12. Paste a key in the box under the service and click **Save key** (only on the PC
itself); it goes into `.env` and is never shown again. The first ▶ on a Sarvam or ElevenLabs voice makes its
example with your key (about 170 characters of credit), then it is kept in `data/create/samples/`.

If the chosen voice fails during a video (no credit, daily limit, no internet), the whole video is read by the free
Edge voice instead, and the finished message says so. IndicF5 and Sarvam send no word times, so there the
highlighted word is an estimate. The IndicF5 sample clips in `clipper/create/voices/` come from
[AI4Bharat/IndicF5](https://github.com/AI4Bharat/IndicF5) (MIT).

## The looks

| Look | What you see | Good for |
|---|---|---|
| **Illustrated** | Flat vector scenes with a gently moving camera: sky at dawn, day, dusk, night, rain or a storm; fields, paddy, water, a city or a room. Palms, houses, a school, people walking with bags or umbrellas, birds, boats, buses, kites and emoji objects. | stories, nostalgia, places, everyday life |
| **Motion text** | The narration's words pop in big and bold as they are spoken, on a moving colour background, with a big emoji, a counter (0 → 206), a progress bar or a list. | facts, numbers, tips, lists |
| **Whiteboard** | A line drawing that Claude designs for the scene, drawn stroke by stroke with a pencil. | explaining how something works |
| **Mix** | Claude picks the best look for each scene. | most topics |

All looks show the scene title in a card at the top and the spoken words as subtitles. The
word being spoken is highlighted.

### Style kits (new)

Under **Look** the panel also offers seven polished style kits and **Auto (AI picks)**; **Classic**
keeps the four looks above.

| Kit | What you see | Good for |
|---|---|---|
| **3D Low-Poly** | A flat-shaded low-poly island built with three.js: hills, trees, rocks, water, clouds, mountains, a sky gradient with fog and warm light, a little character; props stand on a pedestal and the camera glides between scenes. Palettes: meadow, golden, dusk, night, snow, desert. | nature, places, animals, history, stories |
| **Flat Glow** | Dark gradient, neon icons that draw themselves on with a glow, cards, rings, a moving grid, bold kinetic captions. Palettes: cyber, sunset, aqua, lime, royal. | tech, money, numbers, space |
| **Sketchbook** | Paper texture, wobbly ink lines drawn on stroke by stroke, marker highlights, sticky notes, handwritten captions; the camera slides along the page between scenes. Palettes: classic, warm, mint. | explainers, tips, how-to, habits |
| **3D Map** | A tilted 3D relief map of an invented land (drawn by code: coast, contour lines, hill shading, forests, mountains, grid; three.js), clouds drifting over it. Pins with the prop drop on places, routes draw themselves with a little plane, a flight arc for A vs B, rings for numbers; the camera flies from place to place. Palettes: parchment, atlas, midnight. No real borders are shown. | journeys, routes, history, geography, "where is" |
| **HD-2D Pixel** | A pixel-art town street (dithered sky, roofs, lit windows that flicker, lantern strings) drawn at 360x640 and scaled up with hard pixels, then tilt-shift blur, lantern bloom, bokeh; a pixel hero, props as pixel sprites, RPG text windows and a menu with a blinking cursor for lists. Palettes: lantern, dawn, forest, snow. | festivals, culture, stories, nostalgia |
| **Glossy Space** | Painted nebula, parallax stars, glossy rim-lit planets (gas bands, craters, ice, rings) that turn, glass orbs for the props, frosted glass cards, a warp jump between scenes. Palettes: deep, ember, aurora. | space, science, big numbers |
| **Stick Figures** | A white page with "boiling" hand-drawn lines; a stick figure that blinks and breathes and points, shrugs, cheers, walks, holds up a sign with the number, waves; a whiteboard with ticks for lists; one accent colour. Palettes: classic, blue, sunny. | funny everyday situations, life lessons, tips |

The AI only fills a small spec: per scene a **type** (title, focus, list, compare, stat, journey, outro),
a headline (one `*key*` word is highlighted), the narration, a **prop** from the shared library
(`clipper/create/kits/icons.js` + `props.js`: 265 props such as bamboo, airport, plane, train, elephant, temple,
coconut, phone, trophy…, about 450 word aliases; about 110 of them have a real 3D model in Low-Poly, `lowpoly/models.js`) and, for lists / A vs B / steps / numbers, its items or number. ClipPilot checks it and
replaces anything odd with safe defaults. List items and steps appear when the voice says them.

**Movement that follows the story.** For every picture scene the AI also picks what *happens*: one of 17 actions for
one picture (drop, grow, fall, fly, run, burst, multiply, vanish, shake…) or 6 for two pictures (one hits, chases,
throws, meets, circles or turns into the other), and the word of the narration at which it strikes. The little character
(Low-Poly, Pixel, Stick) runs in, watches and reacts: cheers, jumps, hides, hangs its head. ClipPilot adds the camera:
a cut about every 2.5 seconds between phrases (wide, middle, close-up, tilted, low, high; pushing in, pulling back,
gliding, rolling), a shake when something hits, and 8 ways to change scenes besides the look's own. Lists, steps, A vs B
and numbers each have two ways to be shown, used in turn. Neighbouring scenes never repeat an action, a camera move or a
change of scene, and the same script always gives the same video. The Classic looks get the camera and the scene changes.
To change it by hand: **Edit as JSON**, `"move"`, `"with"` (second picture), `"cue"` (the word) and `"feel"`; all names
are in `clipper/create/moves.py`.

**Pictures the library does not have.** When the story needs something else (a pangolin, a snake boat), Claude draws
it: one more AI call per video, up to 6 pictures, in the same style and colours as the library. The drawing is
plain data (shapes and colours), checked number by number, never run as code; if it does not work out, the closest
library picture is used. Turn it off with `create_custom_props: false` in `config.yaml`.

After a kit video is drawn, 3 stills (start, middle, end) and a 6-frame contact sheet are saved in
`output/stills/`; when `llm_model` is the Claude Code CLI, Claude looks at the stills and the result is
kept in the video's `.json` (`create.quality`; turn off with `create_ai_check: false`).

### 3D Story (any story, acted out)

**3D Story** films your story in one 3D world built by code: characters who walk, talk, fight, build things or turn into something
else, places they travel through, and a film camera that cuts and moves. It fits any topic: history, a folk tale, science, a day in a life.

- The AI picks a **cast** (59 animals and creatures, 36 kinds of people, each in your colours), a **place** for every scene (30 outdoors,
  15 rooms, or the Earth from space, zooming in on the real spot), time of day, weather, and what everyone does at which word.
- About 170 things are ready made. When the story needs another one ("snake boat", "clay oven"), the AI builds it from simple shapes,
  up to 6 in a video. Turn that off with `create_custom_props: false`.
- One character can turn into another before your eyes (fish to frog, monkey to man), and the hero can travel on to the next place without a cut.
- In the script each scene shows a line with who does what. Edit the words there; change characters, places and actions under **Edit as JSON**.
- Drawing needs the graphics chip and up to 3 browsers at once, and takes several times as long as the video lasts.

**Blender (optional).** With [Blender](https://www.blender.org/download/) 4.2 or newer on the computer (free), **Drawn by** offers it for this
look: the same film with softer light and shadows, but very slow. ClipPilot finds a normal installation by itself; for another
place set `blender_path` in `config.yaml`. If Blender fails, the built-in renderer makes the video.

### Vault Game (a video people play)

**Vault Game** is a whole video format, not only a look: one 3D camera flight over a bank vault door.

1. The voice says what is locked inside (your topic) and "watch the dial".
2. The dial stops three times, each time on one number the voice **never says**.
3. The camera dives into the lock, the door swings open, and the facts about your topic appear in a gold frame.
4. The last plates ask viewers to comment the three numbers. Whoever missed one has to watch again.

Choose it under **Look**, type a topic and write the script as usual. In the script you can edit every line and
picture, add or remove what is in the vault (at least one reveal), and set the **Secret numbers** yourself. They are three different digits, never 6 and 9
together; left empty, ClipPilot picks them. The finished message and the video's `.json` (`create.answer`) tell you the answer.

- The dial stops exactly on the voice's words, and it spins too fast to read at every other moment.
- No other digit is shown anywhere (a digit on a plate becomes a word or is left out), so write numbers as words.
- Sound effects (dial ticks, lock, door) and a quiet music pulse are made by code for each video.
- Only promise viewers something ("I'll send you the guide") if you will really do it: say so under **Extra wishes**.
- Palettes: steel, gold, emerald. **Auto** never picks this format. It is drawn with the PC's own graphics chip.
- After rendering, Claude checks a frame of each of the three stops (`output/stills/`).

## What it uses

| Part | Tool | Cost |
|---|---|---|
| Script, scenes, title, hashtags | Claude (the same as for clips: `llm_model` in config.yaml) | your Claude plan |
| Trending topics | Google Trends daily RSS (India) + Google News RSS | free |
| Voice + a time for every word (default) | [edge-tts](https://github.com/rany2/edge-tts) (Microsoft Edge read-aloud voices, internet needed) | free |
| Drawing every frame | `clipper/create/engine/` (classic looks) or `clipper/create/kits/<kit>/` (style kits; three.js r159 vendored for 3D, software WebGL) in headless Chrome/Edge through Playwright | free |
| Video file | ffmpeg (1080×1920, 30 fps, H.264 + AAC) | free |

On a laptop without a graphics card (Ryzen 7 4800U), a 45-second Short takes about 75 seconds to
draw, and about 2.5 minutes including Claude's script.

## Files

- `output/<date>_c<n>_<id>.mp4`: the video. Its `.json` has `"created": true`, the title,
  description, and the job and script used.
- `data/create/draft.json`: the last script, the one shown in the panel (personal, never
  committed).
- `data/create/job.json`: the last job the panel started.

## Command line

```
python -m clipper.main --create job.json --no-upload
```

`job.json`:

```json
{"action": "both", "topic": "Why octopuses are so smart", "lang": "en", "style": "mix",
 "seconds": "auto", "voice": "en-US-AndrewNeural", "rate": "+0%", "notes": "", "upload": false}
```

`seconds` is `"auto"` or a number from 15 to 165. `action` can be:
- `script`: writes `data/create/draft.json` only.
- `render`: makes the video from `"script"` in the job, or from the draft.
- `both`: writes the script and makes the video.

## If something goes wrong

- **"no Chrome/Edge found"**: install Google Chrome, or run
  `.venv\Scripts\python -m playwright install chromium`. On Linux, `install.sh` does this for you.
- **"the voice service failed"**: the Edge voices need the internet. ClipPilot tries 3 times.
  Run it again later.
- **Malayalam letters look wrong (Linux)**: install `fonts-noto-core` (Debian/Ubuntu) or
  `google-noto-sans-malayalam-fonts` (Fedora). `install.sh` does this. Windows uses Nirmala UI.
- A scene looks odd: change it in **Edit as JSON**, for example move an item (`x`, `y`, `scale`),
  change `time` to `night` or switch the look. Then click **Make video** again.

## Ideas inspired by other projects

The pipeline (script → voice with word timings → captions → render) follows the shape of
open-source Shorts makers like MoneyPrinterTurbo, ShortGPT and short-video-maker. Instead of
stock footage, the pictures are drawn by code, as in Remotion- or three.js-based Shorts
templates. That keeps every frame original and needs no API key.
