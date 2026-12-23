# Act 1 build contract

Shared rules so separately built parts fit together. Story and shot plan: Bob, a quiet man in a black hoodie and beanie, walks home at rainy dusk through tight, busy downtown Nairobi, then a dark lane, a gate, and six floors of stairs. Stylised realism (DreamWorks-like). No ink outlines.

## Conventions
- Blender 5.0.1, headless, bpy only. Metres, Z up. 30 fps, 1080x1920 vertical.
- Scripts are deterministic: `random.Random(seed)`, never unseeded random. Animation is a function of the frame (keyframes or drivers), no live simulation.
- Every builder is an importable module in `blender/` with no work at import time, plus an `if __name__ == "__main__":` block that builds a demo and renders stills. Add `sys.path.insert(0, HERE)`.
- Use `material()` from `bob_lib.py`. Find shader nodes by `type`, not name. Read enum values instead of guessing them.
- Repeated things share mesh data (linked duplicates or collection instances). Keep it light: the machine has integrated graphics and 15 GB RAM.
- Each builder takes `detail="grey"` or `detail="full"`. **Grey first**: correct sizes, silhouettes and simple flat colours. Structure code so `full` can add materials, art and small props later. Only build grey now unless your task says otherwise.
- Matatus carry four real SACCO names, on the user's request (2026-12-23): Super Metro, Zuri, NICCO, Lopha, in their real colours, with plain lettering rather than traced logos. Everything else stays invented: no other real brands, building names or real people's faces. Kenyan street flavour is wanted: KINYOZI, MTUMBA CORNER, MOTURAAA, CHAPATI CORNER.

## Street coordinates
Bob walks along **x = 0 towards -Y**, on the walkway at **z = 0**. His left is +X, his right is -X. He starts near y = 12 and covers about 25 m.

| Zone | x | Notes |
|---|---|---|
| Shopfront face | 2.2 | Buildings behind it to x = 10, 3-6 floors |
| Hung goods, stall tables | 0.75 to 2.2 | Bags and clothes hang from the canopy edge |
| **Clear path** | -0.65 to 0.65 | Nothing static in here, 2.1 m headroom |
| Floor sellers | -1.6 to -0.7 | Heaps on sheets, low tables, sacks on pallets, cartons, price cards |
| Kerb with bollards | -1.7 | Road surface at z = -0.15 |
| Near lane, going -Y | -1.9 to -4.7 | Jammed nose to tail; centre line x = -3.3 |
| Boda gap | -4.7 to -5.7 | Bodas and walkers weave here |
| Far lanes, going +Y | -5.7 to -11 | Centre lines x = -7.0 and -9.7 |
| Far walkway and buildings | -11 to -14, face at -14 | Simpler |

The block runs from y = 18 to y = -42. Canopy over the walkway at z = 3.0, from x = 2.2 to x = -0.3. A side lane opens at y = -16 to y = -19 on the +X side (no shopfront there), where Bob leaves the street.

## Modules
| File | Main call |
|---|---|
| `set_street.py` | `build(scene, detail) -> Collection "Street"` (ground, shops, canopy, stalls, floor sellers, bollards, lamps, wires, far side) |
| `nganya.py` | `nganya(style, detail)`, `bus(...)`, `van(...)`, `boda(...)`, `mkokoteni(...)`: each returns a root Empty at ground level, centred, front facing -Y; `traffic(scene, detail)` places and animates the jam |
| `crowd.py` | `person(variant, detail)`, `pose(...)`, `walker(...)`, `crowd(scene, detail)`: faces kept in shadow |
| `set_lane.py` | `build(scene, detail) -> Collection "Lane"` |
| `set_stairs.py` | `build(scene, detail) -> Collection "Stairs"` |

## Working together
- Edit only your own files. Do not touch `bob_*.py`, `src/`, or another agent's module. Report a wanted contract change instead of making it.
- No downloads, no installs, no git commits, no paid or cloud services.
- One Blender process at a time per agent. Previews at 540x960 or smaller, EEVEE, 16 samples or fewer. Stop only processes you started.
- Put renders in `out/blender/act1/<module>/`. Look at your own stills with the Read tool and fix what is wrong before reporting.
- Report: what works, what does not, public functions with arguments, object and triangle counts, build time, and paths of the stills.
