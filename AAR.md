# After Action Reviews

## 2026-12-29: graphics overhaul

Commit range: 4eafbd5..052711c

1. What was supposed to happen?
   Add twelve graphics effects to the game: procedural noise, normal maps,
   roughness maps, ambient occlusion, HDRI sky, soft shadows, planar reflection,
   subsurface scattering, particles, volumetric light, motion blur, color grade.

2. What actually happened?
   All twelve were added in index.html and ran without errors in car, bike, open
   world, city and emulated touch tests. The HDR sky is generated live, not a
   photo, and subsurface scattering is a fast approximation. Frame time on an
   Apple M5 at 1280x720 went from about 3-5 ms to about 5.5 ms, and is about
   11 ms at Retina density. East-west roads, invisible before, now show up.
   No real phone was tested.

3. Why were there differences?
   Went well: before/after and effect on/off screenshots exposed the invisible
   roads (faces wound downward), washed-out daylight, and ambient occlusion that
   was too weak and had a seam from sampling depth at texel corners.
   Went wrong: a slow npm install kept running in the background and overwrote
   the test script, and early timing runs took too long. Retina first measured
   17.5 ms, over the 60 fps budget, until the pixel ratio was capped at 1.5.

4. What can we do differently next time?
   Sustain: compare each effect on and off, and view its raw buffer when the
   difference is hard to see. Take an aerial shot whenever roads change.
   Improve: measure Retina frame time from the first version, make sure
   background jobs have ended before reusing their folder, keep test runs short,
   and test on a real phone before calling mobile done.

## 2026-12-29: Blender car and trees, rebuilt roads

Commit range: 6e3dbf5..6aa85ee

1. What was supposed to happen?
   Replace the box car with one modelled in Blender, make the roads feel real,
   and model the trees in Blender too.

2. What actually happened?
   The car, two broadleaf trees, a pine, a saguaro and a shrub are now built by
   Blender scripts. Roads were rebuilt with wear, repairs, paint, shoulders,
   guardrails and junctions, plus kerbs and lamps downtown. Tests ran without
   errors. All 4,147 plants measured sit within 0.35 m of the drawn ground.
   Frame time on an Apple M5 at Retina density rose from about 11 to 14 ms.
   The bike, rocks and buildings are still simple shapes, guardrails and lamps
   have no collision, and no real phone was tested.

3. Why were there differences?
   Went well: close-up, aerial and measured checks found problems that the
   driving view hid. Scripted models could be corrected and rebuilt in seconds.
   Went wrong: the previous round added effects on top of crude models, so the
   game still did not look real. Dirt roads first drew as asphalt because two
   materials shared a cached shader. Tree trunks were invisible because glTF
   flips the texture's vertical axis. Plants floated because a height lookup
   reused a shared object.

4. What can we do differently next time?
   Sustain: check each model close up in the game, and measure placement
   instead of judging it by eye.
   Improve: fix models before adding effects, give each patched material its
   own shader cache key, check texture direction on the first export, and test
   on a real phone. Next candidates: the bike and rider, rocks and buildings.

## 2026-12-29: Vehicle physics

Commit range: 4aa098b..6b9e4c1

1. What was supposed to happen?
   Fix the driving physics, which felt bad, for both the car and the bike.

2. What actually happened?
   The handling code was replaced with a sprung vehicle model. On a flat test
   track the car went from 4.5 g to about 1.3 g in corners, from 1.4 s to 2.7 s
   for 0-100 km/h, and from 10 m to 27 m to stop from 100 km/h. Top speed rose
   from about 180 to 230 km/h. Guardrails and lamp posts became solid. Ten
   simulated minutes of random driving gave no invalid numbers, no sinking
   through the ground and no driving into buildings. Frame time stayed at about
   12 ms. Manual air tricks, a gamepad, a real phone and the feel by hand were
   not tested.

3. Why were there differences?
   Went well: measuring the old handling first turned "bad" into numbers, and
   the same bench then caught two faults: curved ramps had lost their backflip
   and the bike lost tyre contact at full lean. Jumps on real ramps showed the
   bike wiping out with hands off, because levelling gave up at steep angles.
   Went wrong: the first random-driving run called the world streamer with the
   wrong arguments, so there was little scenery to hit and it had to be rerun.
   Too many test pages at once overloaded the computer and timed out. The
   recent AAR entries were not reviewed before this work began.

4. What can we do differently next time?
   Sustain: measure before changing, and keep one bench for old and new.
   Improve: read the AAR before starting, check that a test really exercises
   the world, run at most two test pages at a time, take timings alone, and
   have a person drive it before calling the feel done. Still open: a real
   phone, a gamepad, manual tricks, and a modelled bike and rider.

## 2026-12-29: Menu, bike, rocks and city

Commit range: 16a43e9..02b7016

1. What was supposed to happen?
   Fix the menu, remove the shiny collectables so the player can just drive,
   and replace the block bike. Then fix the weak spots left over: bike smoke,
   page size, rocks and buildings.

2. What actually happened?
   One menu now covers start and pause. Orbs, checkpoints and glowing ice
   crystals are gone, and nitro recharges by itself. The bike and rider, six
   rocks and ten buildings were modelled in Blender. The page file went from
   3.2 MB in the first bike build to 1.2 MB, about 0.8 MB to download. Menu,
   driving, crash and jump tests passed, and the 4,485 plants and rocks measured
   sit on the ground. City frames rose from about 11 to 14 ms on an Apple M5;
   the countryside is unchanged. A real phone and a gamepad were not tested,
   and the handlebars and the rider's hands do not turn with the front wheel.

3. Why were there differences?
   Went well: preview renders and close-up shots in the game caught faults
   early, and old and new versions were timed back to back. Compressing the
   models removed the cost of the extra detail.
   Went wrong: the bike's true wheelbase made it wipe out on landings, so the
   physics kept its wider one. The first bike build doubled the page size
   before anyone measured it. The first rock texture looked like cracked mud.
   The facade shader failed at first because packed colours have four parts,
   not three. The city costs more because each window is worked out per pixel.

4. What can we do differently next time?
   Sustain: preview in Blender first, then check close up in the game, and
   rerun the handling bench after any change of size.
   Improve: measure download size with every new model, treat ice crystals and
   other glowing scenery as collectables when asked to remove them, and test on
   a real phone. Next candidates: a cheaper city shader for reflections, and
   handlebars that steer.

## 2026-12-30: Dense scenery, on-screen-only rendering

Commit range: c7c023b..097bba7

1. What was supposed to happen?
   Make the countryside full instead of sparse and repeated, and draw only what
   is on screen to save processing and memory.

2. What actually happened?
   About 78,000 plants and stones now stand around the car in a meadow, up from
   about 2,000, plus grass. There are 14 plant and 9 rock models, and every copy
   is reshaped. Only 2 to 12 percent is drawn in a frame. In 48 test views the
   picture matched drawing everything, pixel for pixel. On an Apple M5 at Retina
   size, city frames went from about 14.4 to 13.6 ms, valleys rose from 10 to
   12.4 ms and open meadows from 11 to 15.4 ms. Scenery memory rose from 14 to
   46 MB and the download from 0.8 to 1.1 MB. Menu, handling, jump, crash and
   placement tests passed. A real phone was not tested; its emulated mode went
   from 2.8 to 4.1 ms.

3. Why were there differences?
   Went well: comparing the culled picture with the full one caught long shadows
   going missing at low sun, which no screenshot had shown. Switching parts off
   one at a time showed where frame time went.
   Went wrong: the first version was not full enough for the player, because
   density was judged against the old scene instead of a real forest. Processing
   and memory went up in the countryside, not down: culling pays for most of the
   added plants but not all of them.

4. What can we do differently next time?
   Sustain: test culling by comparing pixels, and time old and new back to back.
   Improve: judge fullness from ordinary spots on the road and show the player a
   picture before polishing. Next candidates: flat picture stand-ins for far
   trees, hiding trees behind other trees, and a real phone test.
