# NEON HORIZON — INFINITE DRIFT 🏎

CLAUDE FABLE 5 test

A 3D open-world driving game in **a single HTML file**. The world is procedurally
generated and truly infinite — pick a direction and drive forever.

## Play

Just open `index.html` in a browser (double-click it, or):

```sh
open index.html
```

It needs an internet connection the first time (three.js loads from a CDN).
Press any key to start.

## Rides & worlds

Pick from the title screen (or via URL):

- **Car** 🏎 or **Bike** 🏍 — the bike is a neon café-racer with a rider that
  leans hard into every corner (`?vehicle=bike`).
- **Open** 🏔 or **City** 🌆 — the open world is endless wilderness and winding
  highways; the city is an infinite downtown of brick walk-ups, lofts and towers with rooms behind the windows,
  a tight street grid, and sidewalks (`?world=city`).

## The world

- **Infinite terrain**, streamed in chunks around you, with a floating-origin
  system so precision never degrades no matter how far you drive.
- **A winding highway network** — noise-bent roads with worn lane paint, tyre
  tracks, tar repairs, gravel shoulders, guardrails and marked junctions (kerbs,
  crosswalks and street lamps downtown), flattened into the landscape, crossing lakes on causeways and
  threading mountain passes.
- **Three biomes** that blend into each other: green meadows and deep forest,
  crimson dunes with saguaros, and snowfields with pines, falling snow, and
  snow-capped crags.
- **Groves, clearings and boulder fields**: noise decides where they go, every copy
  gets its own size, lean, tint and shape, and grass grows around the car. Only what
  is on screen (or casts a shadow or reflection there) is sent to the GPU; things
  behind you, behind a hill or too small to notice are skipped.
- **Mountains, lakes, and beaches** carved by ridged noise — crest a hill fast
  enough and you'll catch air.
- **A full day/night cycle**: synthwave sunsets, stars and moonlight, automatic
  headlights, and neon underglow after dark.
- **Surfaces with depth**: procedural noise drives matching normal, roughness and
  ambient-occlusion maps for turf, rock, sand, snow, tarmac, dirt and façades.
- **Planar reflections** on lakes and on rain-slick city streets.
- **Soft shadows** that blur with distance, **volumetric light** shafts and
  headlight beams, and **subsurface scattering** through foliage and snow.
- **Real glow**: HDR bloom post-processing makes the neon, headlights, nitro
  flames, shop signs, and sun genuinely radiate — strongest after dark.
- **A live HDR sky** with sun, moon and drifting clouds that blush pink at sunset.
  It is re-captured as an environment map, so it also lights and reflects in
  everything as the day passes.
- **Soft particles** (smoke, spray, sparks, nitro plume, snow, pollen, fireflies),
  **motion blur**, and a **color grade** that follows time of day and biome.
- **Animated water** with rolling waves and sun glitter on the lakes.

## The driving

- A real vehicle model: sprung wheels, weight transfer, tyres that grip, peak and
  slide, a six-speed gearbox, and less grip on dirt, sand and snow. Trees, rocks,
  walls, guardrails and lamp posts are solid, and off-centre hits spin you round.
- Drifting — hold **SPACE** while turning to slide,
  leaving skid marks and tire smoke. Long drifts bank score.
- **Nitro** recharges by itself; hold **SHIFT** for a flame-spitting boost with
  a cyan exhaust trail.
- **Neon jump ramps** appear along the roads — symmetric wedges you can hit
  from either direction, plus curved **kicker ramps** that fling you into a
  backflip. In the air, W/S flip and A/D barrel-roll; land clean rotations for
  big combo-multiplied points (over-rotate and you wipe out).
- **Nitro works mid-air** too — hold it off a jump for extra distance and to
  spin faster. Roads come in textured **asphalt** (grain, cracks, lane paint)
  and **dirt** (gravel with wheel ruts) varieties.
- No collectables, timers or targets: just drive.
- **Combo multiplier**: drifts, air and near misses chain into up to a ×8 score
  multiplier — crash hard and it resets.
- Air time and drift chains feed your score (best is saved locally).
- Procedural engine, wind, and skid audio synthesized live with WebAudio.
- **Gamepad support**: left stick steers, RT/LT gas & brake, A drift, X/RB
  nitro, Y camera, B rescue, Start pause.

## Controls

| Key | Action |
|---|---|
| WASD / Arrows | accelerate · brake/reverse · steer |
| SPACE | handbrake — hold to drift |
| SHIFT | nitro boost |
| C | cycle camera (chase / hood / cinematic) |
| R | rescue — teleport to the nearest road |
| M / P / H | mute · pause menu · show key hints |

## Mobile

Works on phones and tablets: touch devices get on-screen controls automatically
(steer arrows bottom-left; gas/brake/drift/nitro bottom-right; camera, rescue,
sound, and pause along the top) plus a lighter rendering preset. Landscape is
recommended, and "Add to Home Screen" gives you fullscreen.

To reach it from a phone, serve the folder on your network:

```sh
python3 -m http.server 8000
# then open http://<your-mac-ip>:8000 on the phone
```

Append `?touch=1` to any URL to force the touch UI on desktop for testing.

## Seeds

Every load generates a fresh world. The seed is shown on the title screen —
add `?seed=12345` to the URL to revisit or share a world.

## Graphics options

| URL parameter | Effect |
|---|---|
| `?quality=low` / `high` | preset (touch devices default to `low`) |
| `?off=ao,volumetric,reflection,motionblur,sss,grade` | switch off any of these effects |
| `?time=0.5` | start time: 0 sunrise, 0.25 noon, 0.5 sunset, 0.75 midnight |

Resolution drops automatically if the GPU cannot keep up.

## Models

The car, the bike with its rider, the vegetation, the rocks and the city
buildings are modelled by Python scripts in Blender. Each script
writes a `.glb` to `assets/` and embeds it in `index.html`, so the game stays one file:

```sh
blender -b --factory-startup -P tools/build_car.py
blender -b --factory-startup -P tools/build_bike.py
blender -b --factory-startup -P tools/build_trees.py
blender -b --factory-startup -P tools/build_rocks.py
blender -b --factory-startup -P tools/build_city.py
```

## Tech

No build step, no dependencies beyond three.js. Terrain height, biomes, and
road curvature all derive from deterministic hash-based value noise, so any
coordinate in the infinite world is reproducible from the seed. Chunks are
built incrementally within a per-frame time budget; scenery is merged into
single draw calls per chunk.
