# bob-animations

Default home for Bob's own animations. Stack: **Remotion 4** (React video) + **Three.js** via `@remotion/three` / `@react-three/fiber` / `@react-three/drei`. TypeScript.

## Commands
- `npm run dev` — Remotion Studio (preview, scrub, tweak props)
- `npm run render -- <CompId> out/<name>.mp4` — render video
- `npm run still -- <CompId> out/<name>.png --frame=60` — render one frame (fast check)
- `npm run typecheck`
- `npm run upgrade` — bump all Remotion packages together

## Layout
- `src/Root.tsx` — registers every composition (group with `<Folder>`)
- `src/compositions/<Name>/index.tsx` — one folder per animation; export component + zod schema
- `src/lib/format.ts` — FPS and sizes (HD, VERTICAL, SQUARE)
- `src/lib/motion.ts` — easing/progress helpers
- `public/` — assets, load with `staticFile()`
- `out/` — renders (gitignored)

## Rules
- Animate from `useCurrentFrame()` only. Never `useFrame`, `clock`, `Date.now`, `Math.random` without seed (use `random(seed)` from remotion). Frames render out of order.
- 3D goes inside `<ThreeCanvas width height>` from `@remotion/three`, not raw R3F `<Canvas>`.
- Async assets (GLTF, textures, fonts): use `delayRender`/`continueRender` or drei loaders inside `<Suspense>`.
- Remotion packages must stay on one exact version (no `^`). zod version must match what Remotion asks for.
- GL renderer set to `swangle` in `remotion.config.ts`; `angle` fails here. Try `--gl=vulkan` for faster renders.
- After making a scene, render a still and look at it before calling it done.
