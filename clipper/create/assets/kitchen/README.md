# Kitchen example art

Generated with the built-in Codex image tool on 2026-12-15. The actor sheet uses the kitchen background as a style reference. Original images are copied into this directory; no external image service is needed to preview or render the example.

- `background.png`: portrait kitchen background plate.
- `actor.png`: transparent 2×2 expression sheet, neutral / curious / surprised / sad in reading order. The renderer preserves its alpha.
- `hand.png`: transparent forearm/hand layer, mapped from the elbow to the biscuit grip.
- `cup.png`: transparent painted ceramic cup, generated through the runtime image adapter.

## Hand prompt

Use case: illustration-story. Asset type: one transparent cutout sprite of a human right forearm and hand for 2.5D puppet animation. Supporting reference image shows the actor: match his medium brown skin, teal shirt and warm amber painterly lighting exactly. Draw ONLY one isolated right forearm extending horizontally from LEFT (elbow cut end) to RIGHT (hand), palm in side profile, thumb and index finger pinching together at the far right as if delicately holding the top corner of a thin biscuit; other fingers naturally curled. No actual biscuit or object. Slightly bent wrist. Include a small teal shirt sleeve cuff at the left elbow end. Anatomically convincing hand and visible distinct thumb/index fingers, not a mitten. A wide horizontal 3:1 composition, arm fills image length with 8% transparent margin. The elbow attachment should be near (12% width, 55% height), pinching finger grip near (88% width, 45% height). Cinematic textured gouache cutout art, subtle painted skin shading, same art style as reference. Genuinely transparent background, no background colour, no scene, no extra arms, no torso, no text, no labels, no shadow outside silhouette.

## Cup prompt

Generated through ClipPilot's Codex image adapter (built-in image tool, not API fallback).

Art direction: Warm amber and muted teal, Kerala evening kitchen.

Asset prompt: A single elegant teal ceramic tea cup with warm milk tea, isolated product cutout, painterly gouache cinematic animation art, no text, no people, no background, transparent if possible.

## Background prompt

Use case: illustration-story. Asset type: reusable background plate for a 2.5D animated short film, portrait 9:16. Create a beautifully art-directed Kerala home kitchen interior at monsoon dusk, cinematic painterly animation background with tactile gouache textures, muted teal plaster, warm amber pendant light, rain and tropical palms visible through a large wood-framed window on the left, wooden cupboards and a few copper vessels at the back, worn terracotta floor. Camera frontal at seated eye level. Leave the middle foreground open for an animated seated actor and separate table layer to be composited later. Background scenery only: no people, no characters, no table in the foreground, no cups, no biscuits, no text, no captions, no logos, no border. Strong atmospheric depth, sophisticated restrained film colour palette, subtle volumetric warm light against cool rainy window, coherent interior perspective. Fill the entire portrait image edge to edge.

## Actor prompt

Use case: illustration-story. Asset type: 2 by 2 expression sprite sheet on a genuinely transparent background for a 2.5D animated short film. Supporting reference image is STYLE ONLY: match its cinematic painterly Kerala monsoon kitchen art, muted teal and amber palette, tactile gouache texture. Draw the SAME original young adult Kerala man, short curly black hair, light moustache, medium brown skin, teal short-sleeve shirt, seated waist-up front view, in four equally sized square cells: top left relaxed pleasant, top right curious eyebrows raised, bottom left startled with wide eyes, bottom right disappointed looking down. Same actor identity, body scale, camera and outfit in every cell. EACH cell shows the entire head and torso with generous transparent padding, arms resting down at sides, no hands near face, no objects. Head and shoulders centred at the same position in each cell. Clean separate silhouette in each quadrant, with at least 8 percent transparent gutter around each actor. Flat transparent background, no grid lines, no labels, no text, no kitchen, no chair, no white matte, no shadows outside silhouette. Soft warm light from upper left, subtle cool fill. Raster production art for cutout animation, not a mockup.
