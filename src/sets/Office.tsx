import { memo } from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { Bob } from "../characters/bob/Bob";
import { Batched } from "../lib/Batched";
import { AimedSpot, clamp01, type Vec3 } from "./kit";
import { Person } from "./people";
import { SetFrame, angleAt, keyCam, type Angle, type SetPreviewProps } from "./preview";
import { Thoughts } from "./screens";

// Shot 5 "Snap" — a flash of memory from his office: an open-plan floor at
// dusk under cold tube lights. Bob sits at his desk, fist clenched on a
// pencil; coworkers stand at the back, watching. Full body first, then a
// fast push in to the fist as the pencil snaps.
//
// Bob at the origin facing +z. Desk in front of him (z ~ 0.55), back wall
// with blinds behind him at z = -3.6; the camera looks back toward -z.

const BG = "#2a2d33";
const WALL = "#a7a9a6";
const FLOORC = "#5d5f62";
const SNAP_AT = 5.4; // s into the shot

const Box: React.FC<{ p: Vec3; s: Vec3; c: string; r?: number; m?: number; cast?: boolean; e?: string; ei?: number }> = ({
  p,
  s,
  c,
  r = 0.85,
  m = 0,
  cast = true,
  e,
  ei = 0,
}) => (
  <mesh position={p} castShadow={cast} receiveShadow>
    <boxGeometry args={s} />
    <meshStandardMaterial color={c} roughness={r} metalness={m} emissive={e ?? "#000000"} emissiveIntensity={ei} />
  </mesh>
);

/** A desk with a monitor (screen facing -z toward whoever sits at z < desk), keyboard and papers. */
const Desk: React.FC<{ p: Vec3; screen?: string }> = ({ p, screen = "#9fb6d8" }) => (
  <group position={p}>
    <Box p={[0, 0.74, 0]} s={[1.5, 0.04, 0.75]} c="#aaa59b" r={0.7} />
    {[-0.7, 0.7].map((x) => (
      <Box key={x} p={[x, 0.36, 0]} s={[0.04, 0.72, 0.7]} c="#6c6e72" m={0.4} r={0.5} />
    ))}
    {/* monitor */}
    <Box p={[0, 1.08, 0.25]} s={[0.62, 0.38, 0.03]} c="#1a1b1f" r={0.4} />
    <mesh position={[0, 1.08, 0.234]} rotation={[0, Math.PI, 0]}>
      <planeGeometry args={[0.57, 0.33]} />
      <meshBasicMaterial color={screen} toneMapped={false} />
    </mesh>
    <Box p={[0, 0.85, 0.27]} s={[0.05, 0.2, 0.04]} c="#2a2b30" />
    <Box p={[0, 0.765, 0.25]} s={[0.22, 0.015, 0.16]} c="#2a2b30" />
    {/* keyboard, papers, mug */}
    <Box p={[0.05, 0.77, 0.02]} s={[0.44, 0.02, 0.15]} c="#d8d8d4" r={0.7} />
    <Box p={[-0.45, 0.765, -0.05]} s={[0.22, 0.006, 0.3]} c="#efede6" r={1} cast={false} />
    <Box p={[-0.42, 0.771, -0.02]} s={[0.22, 0.006, 0.3]} c="#f6f4ee" r={1} cast={false} />
    <mesh position={[0.55, 0.81, 0.1]} castShadow>
      <cylinderGeometry args={[0.04, 0.035, 0.1, 14]} />
      <meshStandardMaterial color="#b23a2e" roughness={0.5} />
    </mesh>
  </group>
);

const Chair: React.FC<{ p: Vec3 }> = ({ p }) => (
  <group position={p}>
    <Box p={[0, 0.43, 0]} s={[0.5, 0.06, 0.5]} c="#24262b" />
    <Box p={[0, 0.78, -0.25]} s={[0.48, 0.6, 0.06]} c="#24262b" />
    <Box p={[0, 0.22, 0]} s={[0.05, 0.4, 0.05]} c="#55575c" m={0.6} r={0.4} />
  </group>
);

/** Cold tube light: an emissive panel (the light itself comes from the spots). */
const Tube: React.FC<{ p: Vec3 }> = ({ p }) => (
  <group position={p}>
    <Box p={[0, 0, 0]} s={[1.3, 0.05, 0.22]} c="#d6dbe0" />
    <mesh position={[0, -0.027, 0]} rotation={[Math.PI / 2, 0, 0]}>
      <planeGeometry args={[1.2, 0.16]} />
      <meshBasicMaterial color="#eef6ff" toneMapped={false} />
    </mesh>
  </group>
);

const OfficeStill: React.FC = memo(() => (
  <Batched once>
    <color attach="background" args={[BG]} />
    <fog attach="fog" args={[BG, 9, 22]} />
    <hemisphereLight args={["#cfd8e3", "#3a3c40", 0.9]} />
    <AimedSpot
      position={[0.4, 2.75, 0.6]}
      aim={[0, 0.8, 0.3]}
      angle={1.0}
      penumbra={0.7}
      intensity={16}
      distance={9}
      decay={2}
      color="#e8f1ff"
      castShadow
      shadow-mapSize={[1024, 1024]}
      shadow-bias={-0.0004}
    />
    <AimedSpot position={[-1.5, 2.75, -2.2]} aim={[-1.2, 0, -2.6]} angle={1.1} penumbra={0.8} intensity={14} distance={8} decay={2} color="#e8f1ff" />
    {/* floor, ceiling, walls */}
    <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
      <planeGeometry args={[14, 14]} />
      <meshStandardMaterial color={FLOORC} roughness={0.95} />
    </mesh>
    <mesh position={[0, 2.8, 0]} rotation={[Math.PI / 2, 0, 0]}>
      <planeGeometry args={[14, 14]} />
      <meshStandardMaterial color="#c4c6c4" roughness={1} />
    </mesh>
    <Box p={[0, 1.4, -3.6]} s={[14, 2.8, 0.1]} c={WALL} cast={false} />
    <Box p={[-3.6, 1.4, 0]} s={[0.1, 2.8, 14]} c={WALL} cast={false} />
    {/* window band with blinds on the back wall: dusk city behind */}
    <mesh position={[0.8, 1.55, -3.54]}>
      <planeGeometry args={[4.4, 1.5]} />
      <meshBasicMaterial color="#6c7894" toneMapped={false} />
    </mesh>
    {Array.from({ length: 14 }, (_, i) => (
      <Box key={i} p={[0.8, 0.86 + i * 0.105, -3.5]} s={[4.4, 0.05, 0.01]} c="#cfd0cc" r={0.7} cast={false} />
    ))}
    {[-1.4, 3.0].map((x) => (
      <Box key={x} p={[x, 1.55, -3.52]} s={[0.08, 1.6, 0.06]} c="#8d8f8e" cast={false} />
    ))}
    {/* tube lights */}
    {[
      [0.3, 2.76, 0.6],
      [0.3, 2.76, -1.6],
      [-2.2, 2.76, 0.6],
      [-2.2, 2.76, -1.6],
      [2.6, 2.76, -1.6],
    ].map((p, i) => (
      <Tube key={i} p={p as Vec3} />
    ))}
    {/* his desk and the next ones over */}
    <Desk p={[0, 0, 0.55]} />
    <Desk p={[-1.7, 0, 0.55]} screen="#b9c7d6" />
    <Desk p={[1.7, 0, 0.55]} screen="#8ea5c4" />
    <Chair p={[-1.7, 0, -0.05]} />
    <Chair p={[1.7, 0, -0.05]} />
    {/* low cubicle divider behind him */}
    <Box p={[0, 0.6, -1.0]} s={[5, 1.2, 0.06]} c="#6f7a86" r={1} />
    <Desk p={[-1.0, 0, -2.4]} screen="#a7b8cf" />
    <Desk p={[1.6, 0, -2.4]} screen="#a7b8cf" />
    {/* coworkers stand at the back, faceless, turned toward him */}
    <Person position={[-1.9, 0, -1.7]} rotation={[0, 0.35, 0]} h={1.76} top="#3b4152" bottom="#2a2d34" />
    <Person position={[-0.55, 0, -1.9]} rotation={[0, 0.1, 0]} h={1.68} top="#6a5e52" bottom="#30333a" skirt="#4a3a44" />
    <Person position={[1.3, 0, -1.65]} rotation={[0, -0.3, 0]} h={1.82} top="#2f3a3a" bottom="#25272c" tie />
  </Batched>
));

/* ---------------- preview ---------------- */

export type OfficeAngle = Angle;

// One continuous move: wide on the office (coworkers watching), creeping in
// while his thoughts swell over his head, then down onto the fist for the snap.
const OFFICE_CAM = keyCam([
  { t: 0, p: [1.9, 1.6, 3.3], l: [0, 1.25, 0], fov: 52 },
  { t: 2.6, p: [1.3, 1.45, 2.3], l: [0, 1.35, 0.1], fov: 50 },
  { t: 4.5, p: [0.9, 1.2, 1.55], l: [0.1, 0.98, 0.35], fov: 38 },
  { t: 5.35, p: [0.55, 1.02, 0.98], l: [0.15, 0.83, 0.43], fov: 30 },
  { t: 7, p: [0.5, 1.0, 0.9], l: [0.15, 0.84, 0.43], fov: 28 },
]);

export const OFFICE_ANGLES: OfficeAngle[] = [
  {
    label: "Shot 5 · Snap · his thoughts swell at his desk, push in to his fist, the pencil snaps",
    dur: 7,
    mood: 0,
    from: OFFICE_CAM(0),
    path: OFFICE_CAM,
  },
];

const smooth = (v: number) => {
  const k = clamp01(v);
  return k * k * (3 - 2 * k);
};

export const OfficePreview: React.FC<SetPreviewProps & { angles?: OfficeAngle[] }> = (props) => {
  const angles = props.angles ?? OFFICE_ANGLES;
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { angle, cam, mood, t, local } = angleAt(angles, frame, fps);
  // memory flash in, and a hit of white on the snap
  const flash = Math.max(
    interpolate(local, [0, 0.12], [0.9, 0], { extrapolateRight: "clamp" }),
    interpolate(local, [SNAP_AT, SNAP_AT + 0.04, SNAP_AT + 0.2], [0, 0.55, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
  );
  return (
    <AbsoluteFill>
      <SetFrame
        title="THE OFFICE"
        cam={cam}
        mood={mood}
        t={t}
        label={angle.label}
        background={BG}
        props={props}
        still={<OfficeStill />}
        moving={(offset) => {
          const m = angleAt(angles, frame, fps, offset);
          const snapped = m.local >= SNAP_AT;
          // the grip tightens (shoulder rides up a touch) before the snap
          const squeeze = smooth((m.local - 2.4) / 2.8);
          return {
            cam: m.cam,
            node: (
              <>
              <Thoughts
                head={[0, 1.3, 0.05]}
                k={Math.min(1, m.local / (SNAP_AT - 0.2))}
                t={m.t}
                kinds={["tie", "eye", "scribble", "tie", "eye"]}
                size={0.42}
                spread={0.75}
                pop={smooth((m.local - SNAP_AT) / 0.25)}
              />
              <Bob
                mood={m.mood}
                t={m.t}
                sit={1}
                reach={0.5 + 0.08 * squeeze}
                headPitch={0.3 + 0.1 * squeeze}
                hat="none"
                fist
                pencil={snapped ? "snapped" : "whole"}
                snap={smooth((m.local - SNAP_AT) / 0.18)}
              />
              </>
            ),
          };
        }}
      />
      {flash > 0.001 && <AbsoluteFill style={{ background: "#ffffff", opacity: flash }} />}
    </AbsoluteFill>
  );
};
