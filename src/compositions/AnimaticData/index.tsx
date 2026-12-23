import { EP1_SHOTS, shotFrames } from "../Episode1/shots";
import { ENTRANCE_ANGLES } from "../../sets/Entrance";
import { LIVINGROOM_ANGLES, type RoomAngle } from "../../sets/LivingRoom";
import { OFFICE_ANGLES } from "../../sets/Office";
import { angleAt, type Angle } from "../../sets/preview";
import { STAIRWELL_ANGLES } from "../../sets/Stairwell";
import { STREET_ANGLES } from "../../sets/Street";

// Dev-only: the whole Episode 1 animatic as data for Blender. Computed by the
// real shot code inside the bundle and handed out through calculateMetadata,
// so tools/export-animatic.mjs can read it with selectComposition.

const SETS: Record<string, Angle[]> = {
  street: STREET_ANGLES,
  office: OFFICE_ANGLES,
  entrance: ENTRANCE_ANGLES,
  stairwell: STAIRWELL_ANGLES,
  room: LIVINGROOM_ANGLES,
};

const r = (v: number) => Math.round(v * 10000) / 10000;
const r3 = (v: readonly number[]) => v.map(r);

/** Numbers and short strings from Bob's per-frame props (textures dropped). */
const bobProps = (b: Record<string, unknown>) =>
  Object.fromEntries(
    Object.entries(b).flatMap(([k, v]): [string, unknown][] =>
      typeof v === "number" ? [[k, r(v)]] : typeof v === "boolean" || typeof v === "string" ? [[k, v]] : Array.isArray(v) ? [[k, r3(v as number[])]] : [],
    ),
  );

export const buildAnimaticData = (fps: number) => {
  let start = 0;
  const shots = EP1_SHOTS.map((shot, i) => {
    const frames = shotFrames(shot, fps);
    const out: Record<string, unknown> = { n: i + 1, name: shot.name, act: shot.act + 1, start, frames, set: shot.src?.set, angle: shot.src?.angle, cam: shot.cam, action: shot.action };
    start += frames;
    const angles = shot.src && SETS[shot.src.set];
    if (!angles) return out;
    const a = { ...angles[shot.src!.angle], dur: shot.dur };
    const cams: number[][] = [];
    const bob: unknown[] = [];
    const scene: unknown[] = [];
    for (let f = 0; f < frames; f++) {
      const m = angleAt([a], f, fps);
      cams.push([...r3(m.cam.p), ...r3(m.cam.l), r(m.cam.fov), r(m.cam.roll ?? 0), r(m.cam.near ?? 0.05), r(m.mood)]);
      if (shot.src!.set === "room") {
        const st = (a as RoomAngle).state(m.local);
        const { bob: b, puffs: _p, thoughts: _t, screen: _s, glow: _g, ...rest } = st;
        bob.push(b ? bobProps(b as Record<string, unknown>) : null);
        scene.push(bobProps(rest as Record<string, unknown>));
      }
    }
    out.camera = { columns: ["px", "py", "pz", "lx", "ly", "lz", "fovV", "roll", "near", "mood"], frames: cams };
    if (bob.length) {
      out.bob = bob;
      out.scene = scene;
    }
    return out;
  });
  return { fps, width: 1080, height: 1920, coords: "three.js Y-up metres; Blender = (x, -z, y)", fovNote: "fovV = vertical field of view in degrees", totalFrames: start, shots };
};

export const AnimaticData: React.FC = () => null;
