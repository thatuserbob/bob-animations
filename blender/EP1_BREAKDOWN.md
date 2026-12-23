# Episode 1 — Blender build breakdown

The Remotion render (`out/ep1-v1.mp4`) is the **animatic**: timing, cameras and staging are locked. Blender rebuilds each shot with real animation, physics and lighting.

## Files in this folder

| File | What |
|---|---|
| `bob.glb` | Bob as 18 rigid parts in rest pose; each part's origin is its joint pivot. Hats hidden. |
| `bob-joints.json` | Joint table (rest pose) for building the armature. |
| `ep1-animatic.json` | Every shot: camera per frame; for Acts 2–6 also Bob's position, facing and pose values per frame. |
| `import_animatic.py` | `blender --python blender/import_animatic.py` builds scene "Ep1": shot cameras bound to markers, Bob on his path, pose curves as reference, the mp4 in an "Animatic Ref" scene. |

Regenerate after changing shots: `node tools/export-bob-glb.mjs`, `node tools/export-animatic.mjs`.

## Foundations (before any shot)

1. **Bob rig.** Merge the parts into one mesh, remesh the joins, build the armature from `bob-joints.json` and add **finger bones** (3 per finger + thumb), a face rig (brows, lids, mouth corners: the mood face), and a hoodie collar/neck. Rigify human meta-rig fitted to the joints is the fast path.
2. **Mocap pipeline.** Retarget onto the rig: library clips (walk, sit down, stand, turn) plus **your own phone recordings** for anything specific (the Nairobi walk, leaning on the door, the stash reach). A phone-video-to-mocap tool works for body; hands get keyed by hand.
3. **Sims.** Hoodie = cloth sim (or a corrective-shape rig if cloth is too slow). Smoke = Mantaflow gas or a cheap sprite/VDB setup. Rain for Act 1.
4. **Sets.** Rebuild room, stairwell, entrance and street at the same coordinates (three.js Y-up → Blender: x, −z, y) so the animatic cameras line up. Real materials, bevelled edges, textures.
5. **Look.** EEVEE Next for speed (Cycles for hero shots), AgX colour. Keep the cold → warm mood shift: light colour + grade driven by the `mood` column in the camera data.

## Shot by shot

Method key: **MC** mocap body · **HK** hand-keyed (mostly hands/face) · **SIM** physics · **CAM** animatic camera as is.

| # | Shot | Len | Bob | Physics / FX | Reference to record |
|---|---|---|---|---|---|
| 1 | The gray city | 4.0 | MC walk, head down | rain, wet ground, crowd | walk home in rain |
| 2 | Glances, his thoughts | 7.0 | MC walk | rain, thought clouds (2D cards) | — |
| 3 | The giants | 4.0 | MC walk | giants (scaled crowd) | — |
| 4 | Snap | 7.0 | HK grip tightening, pencil snap | pencil break (rigid body) | squeeze + snap a pencil, close |
| 5 | Quit | 4.5 | MC stop, HK phone lift | phone screen | stop and check phone |
| 6 | The lane | 4.0 | MC walk | floodlight, boss shadow | — |
| 7 | Two shadows | 2.5 | MC walk (top-down) | shadows | — |
| 8 | The gate | 8.5 | MC slow-down, HK card tap + push | wicket swing (hinge) | tap card, push a gate |
| 9 | No lift | 4.0 | MC stop, look up | — | — |
| 10 | Climb | 4.5 | MC stairs | — | stair climb, tired |
| 11 | Sixth floor | 4.5 | MC last steps | boss shadow on wall | — |
| 12 | Door shut, locks, knock | 9.0 | MC lean + turn, HK chain/deadbolt/padlock | door rattle on knocks, chain swing (SIM) | lean on door, lock up |
| 13 | Alone, Kippy | 9.0 | MC walk + stop, HK phone | phone light on face | walk in, lift phone |
| 14 | Looking up | 6.0 | HK face: look up, lock phone, head down | screen off | close-up face reference |
| 15 | Switch, the bulb wakes | 6.0 | MC walk, HK press | bulb flicker + swing on flex (SIM) | press a switch |
| 16 | The stash, grind | 13.0 | MC sit, reach under couch; HK box, lid, grinder twists | crumbs (particles) | **under-couch reach + grinder**: film this |
| 17 | Roll, seal, before | 12.0 | HK fingers: roll, tuck, lick sweep, seal, twist | paper bend (shape keys) | **rolling + sealing**: close-up video |
| 18 | Flick, first puff | 10.0 | HK first person: lighter, flicks, toast, pulls | sparks, flame, ember glow, smoke (SIM) | **lighter flick + toasting**: POV video |
| 19 | They shrink, shoulders drop | 11.0 | HK breath, shoulders drop | smoke veil, giants shrink | — |
| 20 | Second puff, warm | 12.0 | HK inhale, then sitting | window lights out, smoke | — |
| 21 | Mirror | 7.0 | HK small nod | mirror reflection | — |
| 22 | Float | 9.0 | HK breathing, idle | smoke wisps, warm city | — |
| 23 | An idea, the page becomes the film | 18.0 | MC lean + reach, HK drawing (fingers) | page drawn on (animated texture), dissolve to shot 1 | **drawing in a sketchbook on lap** |
| 24 | Black | 2.0 | — | ember fades | — |

The bold references matter most: they are the finger-heavy shots where realism comes from real hands. Once the reels/YouTube MCP is in, pull reference clips for 16–18 and 23 too.

## Order of work

1. Rig + one test: shot 15 (walk, press, bulb). Short, tests mocap, hands and lights.
2. Room set, then Acts 2–3 (shots 12–17).
3. Act 4–5 (smoke sim heavy).
4. Act 6.
5. Act 1 (street crowd and rain: the biggest sets) last.
6. Cut in DaVinci with the animatic as a guide track; audio pass after picture.
