# Director mode

Director makes a short film from a reusable world: sets, actors, props, camera shots
and timed actions. A world is either **illustrated 2.5D** (flat generated or imported
artwork) or a **3D film set** (jointed characters and simple models drawn by code). The existing style kits and clipping pipeline are
still available.

## Try the included film

1. Restart an idle ClipPilot panel with `ClipPilot.bat`, then open **Create**.
2. Choose the **Director** look, choose English or Malayalam, and under *Try an example*
   click **Kitchen, illustrated** (2.5D) or **Film set, 3D**. The page moves to **Script**.
3. The left side is the stage with a strip of shots under it; click a shot to open it.
   The right column has four tabs: **Shot** (lines, narration, direction, set, camera,
   order), **Actions** (who does what, when), **World** (actors, props, places, artwork)
   and **Film** (title, description, hashtags, footer).
4. **Play shot** loops the open shot silently using the same canvas engine as export;
   **Play film** plays every shot in turn. A change in the right column shows on the
   stage a moment later.
5. **Make video** adds the selected voice and real word timing. It does not upload.
   **Save changes** persists the draft and saves its world in the world library.

The example contains a generated Kerala kitchen background, transparent expression
sheet, hand layer and painted cup. It can render without an image-generation call. The artwork's
prompts and provenance are in `clipper/create/assets/kitchen/README.md`.

For a real creation run from a terminal, without replacing the panel's draft:

```powershell
.venv\Scripts\python scripts/director_demo.py --lang en
.venv\Scripts\python scripts/director_demo.py --lang ml
.venv\Scripts\python scripts/director_demo.py --lang en --view 3d
```

These commands write finished videos to `output/` and use the real creation cache;
they are not test commands. They never upload.

## Make another film or world

Choose Director and enter a topic and extra wishes as usual. **Write script** uses
your configured writing agent to plan concrete shots and define the necessary art.
The writing agent and **Artwork made by** are independent: Claude can direct while
Codex generates the artwork.

The AI plans the story first (what happens, when, where, with which objects) and builds
the sets, props and shots from that plan. It gets a neutral format guide, not the sample
film, and the names of your last few worlds so new stories look different. Tea, cups and
snacks are only used when your topic or wishes mention them; if they slip in, or the
script has a broken reference, ClipPilot asks for one rewrite. In 3D the AI builds the
story's own objects from simple shapes.

- **Import images / reuse saved art:** use the Import image button beside an asset.
  Colour PNG, JPEG and WebP are supported, up to 10 MB, 8192 px per edge and
  24 megapixels. Use transparent PNGs for actors and cutout props.
- **Codex image tool:** requires an installed, signed-in Codex CLI with its built-in
  image tool available. The adapter keeps login and ignores stale user model config.
  It requests the built-in tool only, collects the returned generated file and
  imports it into ClipPilot. No API key or automatic paid API fallback is used.
- **Antigravity image tool:** requires the `agy` CLI, signed in with Google. It is
  installed on this PC (1.5.31); a text test and one generated image (the cafe mural
  in the 3D example) worked on 2026-12-16.

In **World → Artwork**, press **Generate image** for missing art, or **Generate from brief** to request a
replacement. The previous image stays in use if generation fails. An unchanged
asset request made during a normal build can reuse saved art; explicitly generating
one asset requests a fresh result. New worlds need all their images before preview
or export. A whole-video build generates missing images when a generator is chosen.

To reuse a world, select it under **World** on the Idea step and enable **Reuse this world's sets
and actors**. With Current world selected, the same checkbox
uses the world in the open Director film. The AI receives compact world definitions
and writes new shots referencing their IDs; it does not receive the image pixels
inside the text prompt. Existing raster assets are reused.

## Arrange a shot on the stage

Press **Arrange** (a shot opens ready to arrange), then drag directly on the stage.

- **Move, Scale, Rotate, Camera** (buttons beside the stage): move, scale or rotate an
  actor/prop, or orbit the camera (3D) / pan it (2.5D). The mouse wheel changes the camera zoom.
- **Exact placement** (under the shot strip): pick the actor/prop and type positions.
- **Apply placement to** (in Exact placement): *This shot* changes only the open shot; *Whole world*
  changes the shared position that every shot starts from. A shot with its own
  placement keeps it.
- Exact numbers are below the monitor, with camera position and field of view under
  **Camera placement**. **Pause / scrub shot** shows any moment of the shot.
- **Undo / Redo** (beside the stage) keep the last 30 stage changes until the page reloads.
- In a room, dragging stops at the walls. Typed numbers are not limited by the walls.
- **Check / repair framing** looks at three moments of every shot and, where the
  subject is cut off, pulls the camera back or adjusts the placement. It makes at most
  two passes a click, so a very tight shot can need a few clicks. Shots set to
  *Allow close-up cropping* are left alone unless the subject is fully out of view.

## What is editable

- World name, shared art direction and each image brief.
- Actor/prop X and Y in 0–1 stage coordinates, scale and drawing layer.
- Per shot: narration, on-screen line, direction/intention, set, camera target,
  zoom (1–3.8), move (static/push/pull/pan) and minimum seconds.
- Actions and expressions, including their start and end fractions (0–1) within
  the shot. Narration can extend a shot beyond its minimum duration.
- Reorder, duplicate, add and remove shots. Full definitions, sets and per-shot
  placements can also be edited using **Edit as JSON**.

Direction/intention is a planning and review note. Actual animation is driven by
the structured action records; changing that note alone does not create a new move.

Actors can use one transparent image or a 2×2 expression sheet: neutral, curious,
surprised, sad in reading order. Keep the same scale and alignment in all cells.
Actions: idle, walk, run, move, turn, reach, react, point, wave, nod, bow, kneel, fall,
sit, stand, jump, climb, swim, fight, swing, throw, hug, ride, cheer, cry, dance, pickup,
place, talk, plus dip and break for the biscuit example. **perform** is a custom gesture the
AI writes for one story as a list of body poses (arms, legs, waist, head); edit it under
**Edit as JSON**. People face the way they walk. Sitting, kneeling, lying and riding last
until that actor walks, runs or stands. A picked-up prop stays in the hand across shots until it
is placed. In 3D the characters have jointed arms and legs; in 2.5D they are cutout
puppets, so body movement is limited to what the flat artwork allows.

3D worlds have a sky colour, sunlight colour, brightness and weather (rain or snow) per
place, under **Places** in the World section. Characters can have a hair style, beard,
headwear, robe and old age. Ready-made objects: tree, bush, rock, mountain, cloud, house,
door, boat, horse, chair, throne, bed, grave, lamp, fire, sword, staff, torch, crown, book;
anything else the AI builds from simple shapes.

Choose a **Speaking character** to move the mouth. On export it follows the loudness
of the real speech; the silent preview uses estimated word times. In 2.5D, also turn on
**Mouth placement for dialogue** for that actor and place the mouth on the artwork.

Not built: detailed or imported character models, fingers and detailed faces, and exact
lip sync (mouth shapes that match each sound). The 3D characters are simple and toy-like.
The rain overlay assumes a window at the left; choose no weather for other sets.
Generated artwork is flat, so camera zoom/pan cannot reveal unseen sides of objects.

## Saving and reuse

- `data/create/worlds/<world-id>.json`: reusable set, actor, prop and art definitions.
- `data/create/assets/`: imported/generated images named by content hash, with
  image request receipts. Original built-in example art lives in the source tree.
- `data/create/cache/voice/`: speech audio and word timing, keyed by text/voice/rate.
- `data/create/cache/shots/`: rendered segments keyed by the shot, relevant world
  assets, speech audio and renderer version. Camera-only edits reuse narration and
  the other shots. A changed shared asset invalidates shots using its set.
- Finished MP4 metadata includes `create.cached_shots`, the full script and world,
  and a visual-check result when an image-capable checker is enabled.

The caches survive restarts. There is no cache-cleanup control yet. Keep image
receipts/assets and worlds together when backing up `data/`. None of these personal
files should be committed.

With **Check framing and repair supported visual problems** on, framing is checked before
rendering. If the AI check of the finished film then reports a problem, ClipPilot tries
one camera/placement change and renders again; if that fails, the first video is kept.
Narration and artwork are never changed, so faulty artwork still needs a new image.
Preview timing is estimated, whereas export follows the generated voice. Review
the finished video for pacing, character consistency and prop interactions.

## Verification

```powershell
.venv\Scripts\python -m unittest discover -s tests -p "test_director*.py" -v
```

Director tests use temporary asset/world/cache folders and mocked services; the
canvas test uses the installed browser. They do not write to the real `data/`.
