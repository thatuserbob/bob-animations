import { useThree } from "@react-three/fiber";
import { ThreeCanvas } from "@remotion/three";
import { useLayoutEffect, useRef, type ReactNode } from "react";
import { AbsoluteFill, Easing, getRemotionEnvironment, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { z } from "zod";
import { CameraRig } from "../lib/CameraRig";
import { InkPass } from "../lib/InkPass";
import { MotionSamples, shutterOffsets, type Sample } from "../lib/MotionBlur";
import type { Vec3 } from "./kit";

// Set previews: one vertical (9:16) canvas that cuts between storyboard
// camera angles on a set, so the look can be judged before shots are built.

export const setPreviewSchema = z.object({
  labels: z.boolean(),
  safeZones: z.boolean(),
  ink: z.boolean(),
  /** Sub-frame samples per rendered frame (180 deg shutter). 1 = off.
   *  Studio preview always draws 1 so playback stays real-time. */
  motionBlur: z.number().int().min(1).max(16),
});
export type SetPreviewProps = z.infer<typeof setPreviewSchema>;
export const setPreviewDefaults: SetPreviewProps = { labels: true, safeZones: false, ink: true, motionBlur: 6 };

export type Cam = { p: Vec3; l: Vec3; fov: number; roll?: number; /** near clip (default 0.05; first-person shots need less) */ near?: number };

export type Angle = {
  label: string;
  /** seconds */
  dur: number;
  from: Cam;
  /** camera eases from -> to over the angle */
  to?: Cam;
  /** camera move curve: "track" = constant speed (locked to a walking subject),
   *  "drift" (default) = gentle constant move, still moving at both cuts (no settle, so cuts never hang),
   *  "motivated" = holds still for `delay` of the shot, then eases in and out (a tilt or pan with a reason) */
  move?: "track" | "drift" | "motivated";
  /** 0..1 of the shot to hold before a "motivated" move starts */
  delay?: number;
  mood: number | [number, number];
  /** Keyed camera for one continuous shot (overrides from/to): seconds into the shot -> camera. See `keyCam`. */
  path?: (sec: number) => Cam;
};

export type CamKey = Cam & { t: number };

/**
 * A camera that passes through keys at given times (seconds) on a Catmull-Rom
 * spline: velocity is continuous through every key, so the move never stops
 * and restarts between beats, and it is already moving at both ends of the shot.
 */
export const keyCam =
  (keys: CamKey[]) =>
  (sec: number): Cam => {
    const n = keys.length;
    if (sec <= keys[0].t) return keys[0];
    if (sec >= keys[n - 1].t) return keys[n - 1];
    let i = 0;
    while (i < n - 2 && sec > keys[i + 1].t) i++;
    const k0 = keys[Math.max(0, i - 1)];
    const k1 = keys[i];
    const k2 = keys[i + 1];
    const k3 = keys[Math.min(n - 1, i + 2)];
    const u = (sec - k1.t) / (k2.t - k1.t);
    const cr = (a: number, b: number, c: number, d: number) =>
      0.5 * (2 * b + (-a + c) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (-a + 3 * b - 3 * c + d) * u * u * u);
    const v3 = (f: (x: Cam) => Vec3): Vec3 => [0, 1, 2].map((j) => cr(f(k0)[j], f(k1)[j], f(k2)[j], f(k3)[j])) as unknown as Vec3;
    return {
      p: v3((x) => x.p),
      l: v3((x) => x.l),
      fov: cr(k0.fov, k1.fov, k2.fov, k3.fov),
      roll: cr(k0.roll ?? 0, k1.roll ?? 0, k2.roll ?? 0, k3.roll ?? 0),
      near: Math.min(k1.near ?? 0.05, k2.near ?? 0.05),
    };
  };

export type AngleCtx<A extends Angle> = {
  angle: A;
  index: number;
  /** 0..1 progress through this angle */
  k: number;
  /** seconds since this angle began */
  local: number;
  /** global seconds */
  t: number;
  mood: number;
};

export const anglesDuration = (angles: Angle[], fps: number) =>
  angles.reduce((s, a) => s + Math.round(a.dur * fps), 0);

const lerp3 = (a: Vec3, b: Vec3, k: number): Vec3 => [
  a[0] + (b[0] - a[0]) * k,
  a[1] + (b[1] - a[1]) * k,
  a[2] + (b[2] - a[2]) * k,
];

/**
 * Angle state at `frame + offset`. The angle itself is picked from the whole
 * frame, so motion-blur sub-frame samples never leak across a cut; only the
 * motion within the angle uses the offset.
 */
export function angleAt<A extends Angle>(angles: A[], frame: number, fps: number, offset = 0): AngleCtx<A> & { cam: Cam } {
  let start = 0;
  let index = angles.length - 1;
  for (let i = 0; i < angles.length; i++) {
    const len = Math.round(angles[i].dur * fps);
    if (frame < start + len) {
      index = i;
      break;
    }
    if (i < angles.length - 1) start += len;
  }
  const angle = angles[index];
  const len = Math.round(angle.dur * fps);
  const lf = frame - start + offset;
  const k = Math.min(1, Math.max(0, lf / Math.max(1, len - 1)));
  const mood = Array.isArray(angle.mood) ? angle.mood[0] + (angle.mood[1] - angle.mood[0]) * k : angle.mood;
  const ek =
    angle.move === "track"
      ? k
      : angle.move === "motivated"
        ? Easing.inOut(Easing.cubic)(Math.min(1, Math.max(0, (k - (angle.delay ?? 0)) / (1 - (angle.delay ?? 0)))))
        : k;
  const to = angle.to ?? angle.from;
  const cam: Cam = angle.path ? angle.path(lf / fps) : {
    p: lerp3(angle.from.p, to.p, ek),
    l: lerp3(angle.from.l, to.l, ek),
    fov: angle.from.fov + (to.fov - angle.from.fov) * ek,
    roll: (angle.from.roll ?? 0) + ((to.roll ?? 0) - (angle.from.roll ?? 0)) * ek,
  };
  return { angle, index, k, local: lf / fps, t: (frame + offset) / fps, mood, cam };
}

export function useAngle<A extends Angle>(angles: A[]): AngleCtx<A> & { cam: Cam } {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return angleAt(angles, frame, fps);
}

/** Where TikTok / Reels UI covers a 1080x1920 frame (approximate). */
const SafeZones: React.FC = () => {
  const box = (style: React.CSSProperties, text: string) => (
    <div
      style={{
        position: "absolute",
        background: "rgba(255,40,80,.22)",
        border: "2px dashed rgba(255,80,110,.8)",
        color: "white",
        font: "600 26px Inter, system-ui, sans-serif",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        textAlign: "center",
        ...style,
      }}
    >
      {text}
    </div>
  );
  return (
    <AbsoluteFill>
      {box({ left: 0, top: 0, width: 1080, height: 210 }, "top bar")}
      {box({ right: 0, top: 560, width: 150, height: 900 }, "buttons")}
      {box({ left: 0, bottom: 0, width: 1080, height: 440 }, "caption / username / music")}
    </AbsoluteFill>
  );
};

/** Studio preview runs the canvas on demand: one draw per Remotion frame,
 *  instead of R3F's default of redrawing the whole set on every screen refresh. */
const DrawOnFrame: React.FC<{ frame: number }> = ({ frame }) => {
  const invalidate = useThree((s) => s.invalidate);
  useLayoutEffect(() => invalidate(), [frame, invalidate]);
  return null;
};

export const SetFrame: React.FC<{
  title: string;
  cam: Cam;
  mood: number;
  t: number;
  label: string;
  background: string;
  props: SetPreviewProps;
  /** Whole scene, drawn with `cam` (no motion blur). */
  children?: ReactNode;
  /** Motion-blurred sets: what never moves, built once and shared by every sample. */
  still?: ReactNode;
  /** Motion-blurred sets: the moving part and its camera at `offset` frames from now. */
  moving?: (offset: number) => { cam: Cam; node: ReactNode };
}> = ({ title, cam, mood, t, label, background, props, children, still, moving }) => {
  const { width, height } = useVideoConfig();
  const frame = useCurrentFrame();
  const rendering = getRemotionEnvironment().isRendering;
  const registry = useRef<(Sample | undefined)[]>([]);
  const offsets = shutterOffsets(rendering ? props.motionBlur : 1);
  const fadeIn = interpolate(frame, [0, 6], [0, 1], { extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ backgroundColor: background }}>
      <ThreeCanvas
        width={width}
        height={height}
        shadows
        gl={{ antialias: false }}
        // Preview: draw only when the frame changes, at 1x pixels (the Studio
        // shows it scaled down anyway). Renders keep Remotion's own settings.
        {...(rendering ? {} : { frameloop: "demand" as const, dpr: 1 })}
      >
        <DrawOnFrame frame={frame} />
        <CameraRig position={cam.p} target={cam.l} fov={cam.fov} roll={cam.roll} near={cam.near} far={400} />
        {children}
        {still}
        {moving && (
          <MotionSamples
            offsets={offsets}
            registry={registry}
            render={(o) => {
              const m = moving(o);
              return (
                <>
                  <CameraRig position={m.cam.p} target={m.cam.l} fov={m.cam.fov} roll={m.cam.roll} near={m.cam.near} far={400} />
                  {m.node}
                </>
              );
            }}
          />
        )}
        <InkPass mood={mood} time={t} enabled={props.ink} samples={moving ? registry : undefined} />
      </ThreeCanvas>
      {props.safeZones && <SafeZones />}
      {props.labels && (
        <div
          style={{
            position: "absolute",
            left: 60,
            top: 250,
            right: 190,
            color: "#f3ece2",
            font: "600 30px Inter, system-ui, sans-serif",
            textShadow: "0 2px 8px rgba(0,0,0,.8)",
            opacity: fadeIn,
          }}
        >
          <div style={{ font: "800 44px Archivo, Inter, system-ui, sans-serif", letterSpacing: 1 }}>{title}</div>
          <div style={{ marginTop: 8 }}>{label}</div>
          <div style={{ marginTop: 6, fontSize: 24, opacity: 0.75 }}>mood {mood.toFixed(2)}</div>
        </div>
      )}
    </AbsoluteFill>
  );
};
