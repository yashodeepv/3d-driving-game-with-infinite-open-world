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
