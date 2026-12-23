# bob-animations

Wordless short films about Bob, a quiet man in a black hoodie and beanie, set in Nairobi. Vertical, 1080x1920, 30 fps.

Two pipelines live here:

- **Remotion + Three.js** (`src/`): the animatic of episode 1.
- **Blender 5.0** (`blender/`): the realistic rebuild, scripted in Python and rendered with EEVEE. Thought bubbles are a separate 2D layer.

## Remotion

```sh
npm install
npm run dev
```

## Blender

```sh
cd blender
./safe_blender.sh -b bob_rig.blend --python bob_office.py      # build the office flashbacks
./render_safe.sh bob_office.blend <out dir> "1001,1002" 30 final
python3 ep1_thoughts.py <street frames> <office frames> film.mp4   # bubbles, transitions, final cut
```

`safe_blender.sh` runs one Blender at a time and stops it before memory runs out; it needs Linux with systemd. Python needs `numpy` and `Pillow`; `ffmpeg` must be installed.

Built scenes (`.blend`) and simulation caches are too heavy for git and are not included. The street scene needs them.

## Sources

- Body mesh, rig and shape targets: MakeHuman / MPFB (CC0), see `blender/makehuman/SOURCE.txt`
- Motion capture: CMU Graphics Lab, see `blender/mocap/README_CMU.txt`
