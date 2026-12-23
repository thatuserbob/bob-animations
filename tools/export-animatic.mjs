// Write the Episode 1 animatic (cameras per frame, Bob's per-frame props for the room acts) to blender/ep1-animatic.json.
//   node tools/export-animatic.mjs
import { bundle } from "@remotion/bundler";
import { selectComposition } from "@remotion/renderer";
import fs from "node:fs";
import path from "node:path";
const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const serveUrl = await bundle({ entryPoint: path.join(root, "src/index.ts"), publicDir: path.join(root, "public") });
const comp = await selectComposition({ serveUrl, id: "AnimaticData", inputProps: {} });
fs.writeFileSync(path.join(root, "blender/ep1-animatic.json"), JSON.stringify(comp.props.data));
const d = comp.props.data;
console.log("wrote blender/ep1-animatic.json:", d.shots.length, "shots,", d.totalFrames, "frames");
