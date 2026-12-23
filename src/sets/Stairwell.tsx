import { memo, useMemo } from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { Bob } from "../characters/bob/Bob";
import { Batched } from "../lib/Batched";
import { DiamondGrille, LandingDoor, MeterBox, terrazzoTexture } from "./flat";
import { AimedSpot, LightPool, type Vec3 } from "./kit";
import { frameTex } from "./screens";
import { textTexture } from "./nairobi";
import { SetFrame, angleAt, type Angle, type SetPreviewProps } from "./preview";

// Shot 8 — up the stairs. The stair core of a Nairobi walk-up: no lift, a
// U-shaped concrete stair with terrazzo treads climbing round a narrow well,
// maroon dado and cream walls, floor numbers painted at each landing, one
// bare bulb per landing. Two flats per floor behind timber doors and steel
// grilles. Bob lives on the 6th floor (flat 6B).
//
// Per floor f (floor level y = 3f): landing z in [-1.5, 0]; flight A climbs
// +z on the left (x < -0.3) to a half landing at z > 2.43; flight B climbs
// back -z on the right (x > 0.3) to the next floor. Well: x in [-0.3, 0.3].

const BG = "#120f0d";
const FLOOR = 3.0;
const TOP = 6; // Bob's floor
const RISE = FLOOR / 18;
const TREAD = 0.27;
const RUN = 9 * TREAD; // 2.43
const CORE_X = 1.4;
const Z_FRONT = -1.55;
const Z_BACK = 4.05;
const CREAM = "#e2d6bc";
const DADO = "#6e2c28";
const RAIL = "#3a1f22";
const ORD = ["GROUND", "1ST", "2ND", "3RD", "4TH", "5TH", "6TH"];

const Box: React.FC<{ p: Vec3; s: Vec3; c: string; r?: number; m?: number; rot?: Vec3; cast?: boolean }> = ({ p, s, c, r = 0.9, m = 0, rot, cast = true }) => (
  <mesh position={p} rotation={rot} castShadow={cast} receiveShadow>
    <boxGeometry args={s} />
    <meshStandardMaterial color={c} roughness={r} metalness={m} />
  </mesh>
);

/** One flight of 9 terrazzo steps + its sloping soffit and well-side balustrade. */
const Flight: React.FC<{ y0: number; x: number; dir: 1 | -1; railX: number }> = ({ y0, x, dir, railX }) => {
  const tz = useMemo(() => terrazzoTexture([1, 0.3]), []);
  const z0 = dir > 0 ? 0 : RUN;
  const slope = Math.atan2(FLOOR / 2, RUN);
  const len = Math.hypot(RUN, FLOOR / 2);
  return (
    <group>
      {Array.from({ length: 9 }, (_, i) => {
        const top = y0 + (i + 1) * RISE;
        const zc = z0 + dir * (i + 0.5) * TREAD;
        return (
          <group key={i}>
            {/* tread with a dark nosing strip */}
            <mesh position={[x, top - 0.02, zc]} receiveShadow castShadow>
              <boxGeometry args={[1.0, 0.04, TREAD + 0.02]} />
              <meshStandardMaterial map={tz} roughness={0.45} />
            </mesh>
            <Box p={[x, top - 0.03, zc + dir * (TREAD / 2 - 0.02)]} s={[1.0, 0.045, 0.04]} c="#3d3833" r={0.6} cast={false} />
            {/* riser */}
            <Box p={[x, top - RISE / 2 - 0.02, zc - dir * TREAD / 2]} s={[1.0, RISE, 0.03]} c="#8f877a" cast={false} />
            {/* baluster on the well side */}
            <Box p={[railX, top + 0.45, zc]} s={[0.018, 0.9, 0.018]} c={RAIL} m={0.5} r={0.5} />
          </group>
        );
      })}
      {/* soffit: the sloping concrete slab under the flight */}
      <Box p={[x, y0 + FLOOR / 4 - 0.18, RUN / 2]} s={[1.0, 0.16, len]} rot={[-dir * slope, 0, 0]} c="#cfc4ac" />
      {/* sloping handrail */}
      <Box p={[railX, y0 + FLOOR / 4 + 0.95, RUN / 2]} s={[0.05, 0.04, len + 0.1]} rot={[-dir * slope, 0, 0]} c={RAIL} m={0.5} r={0.45} />
      {/* sloping dado along the outer wall */}
      <mesh position={[x < 0 ? -CORE_X + 0.051 : CORE_X - 0.051, y0 + FLOOR / 4 + 0.5, RUN / 2]} rotation={[-dir * slope, x < 0 ? Math.PI / 2 : -Math.PI / 2, 0]}>
        <planeGeometry args={[len + 0.3, 1.1]} />
        <meshStandardMaterial color={DADO} roughness={0.6} />
      </mesh>
    </group>
  );
};

/** One floor of the core: landing, flights up to the next floor, doors, bulb. */
const Floor: React.FC<{ f: number }> = ({ f }) => {
  const y = f * FLOOR;
  const tz = useMemo(() => terrazzoTexture([2.8, 1.5]), []);
  const tzHalf = useMemo(() => terrazzoTexture([2.8, 1.6]), []);
  const climbs = f < TOP;
  return (
    <group>
      {/* floor landing slab (with ceiling underside for the floor below) */}
      <mesh position={[0, y - 0.075, (Z_FRONT + 0) / 2]} receiveShadow castShadow>
        <boxGeometry args={[CORE_X * 2, 0.15, -Z_FRONT]} />
        <meshStandardMaterial map={tz} roughness={0.45} />
      </mesh>
      {/* landing dado + painted floor number on the right wall */}
      {[-1, 1].map((s) => (
        <mesh key={s} position={[s * (CORE_X - 0.051), y + 0.55, (Z_FRONT + 0.4) / 2]} rotation={[0, -s * Math.PI / 2, 0]}>
          <planeGeometry args={[-Z_FRONT + 0.4, 1.1]} />
          <meshStandardMaterial color={DADO} roughness={0.6} />
        </mesh>
      ))}
      <mesh position={[CORE_X - 0.052, y + 1.75, -0.55]} rotation={[0, -Math.PI / 2, 0]}>
        <planeGeometry args={[0.7, 0.44]} />
        <meshStandardMaterial map={textTexture([`${f}`, `${ORD[f]} FLOOR`], CREAM, "#7a1f1f", 200, 126)} roughness={0.9} />
      </mesh>
      {/* front wall dado */}
      <mesh position={[0, y + 0.55, Z_FRONT + 0.051]}>
        <planeGeometry args={[CORE_X * 2, 1.1]} />
        <meshStandardMaterial color={DADO} roughness={0.6} />
      </mesh>
      {/* two flats per floor (ground floor: the entry passage instead) */}
      {f > 0 ? (
        <>
          <LandingDoor position={[-0.7, y, Z_FRONT + 0.1]} label={`${f}A`} />
          <LandingDoor position={[0.7, y, Z_FRONT + 0.1]} label={`${f}B`} />
          {/* doormats */}
          {[-0.7, 0.7].map((x) => (
            <Box key={x} p={[x, y + 0.006, Z_FRONT + 0.5]} s={[0.75, 0.012, 0.45]} c={x < 0 ? "#6a4a2a" : "#2c3e5a"} r={1} cast={false} />
          ))}
          <MeterBox position={[-CORE_X + 0.11, y + 1.75, -0.9]} rotation={[0, Math.PI / 2, 0]} />
          {/* shoes and slippers left outside 'A' */}
          {[0, 1, 2].map((i) => (
            <Box key={i} p={[-1.15 + i * 0.13, y + 0.035, Z_FRONT + 0.75 + (i % 2) * 0.05]} s={[0.09, 0.07, 0.26]} c={["#1a1a1a", "#c8202a", "#e8e6e0"][(i + f) % 3]} r={0.6} />
          ))}
        </>
      ) : (
        <mesh position={[0, y + 1.3, Z_FRONT + 0.06]}>
          <planeGeometry args={[2.2, 2.6]} />
          <meshStandardMaterial color="#0d0c10" emissive="#1d2436" emissiveIntensity={0.5} />
        </mesh>
      )}
      {/* bulb on a batten holder under the slab above */}
      <Box p={[0, y + FLOOR - 0.2, -0.75]} s={[0.1, 0.03, 0.1]} c="#e9e4d8" cast={false} />
      <mesh position={[0, y + FLOOR - 0.27, -0.75]} userData={{ noBatch: true }}>
        <sphereGeometry args={[0.04, 14, 10]} />
        <meshBasicMaterial color="#ffd79a" toneMapped={false} />
      </mesh>
      <pointLight position={[0, y + FLOOR - 0.35, -0.75]} color="#ffc98a" intensity={f === TOP ? 6 : 4} distance={7} decay={1.6} castShadow={f >= TOP - 1} shadow-mapSize={[1024, 1024]} shadow-bias={-0.002} />
      {/* well-edge rail across the landing */}
      <Box p={[0, y + 0.95, 0.02]} s={[0.66, 0.04, 0.05]} c={RAIL} m={0.5} r={0.45} />
      {[-0.2, 0, 0.2].map((x) => (
        <Box key={x} p={[x, y + 0.47, 0.02]} s={[0.018, 0.9, 0.018]} c={RAIL} m={0.5} r={0.5} />
      ))}

      {climbs && (
        <>
          <Flight y0={y} x={-0.8} dir={1} railX={-0.32} />
          {/* half landing */}
          <mesh position={[0, y + FLOOR / 2 - 0.075, (RUN + Z_BACK) / 2]} receiveShadow castShadow>
            <boxGeometry args={[CORE_X * 2, 0.15, Z_BACK - RUN]} />
            <meshStandardMaterial map={tzHalf} roughness={0.45} />
          </mesh>
          <Box p={[0, y + FLOOR / 2 + 0.95, RUN - 0.02]} s={[0.66, 0.04, 0.05]} c={RAIL} m={0.5} r={0.45} />
          {/* half-landing dado + grilled window to the night outside */}
          <mesh position={[0, y + FLOOR / 2 + 0.55, Z_BACK - 0.051]} rotation={[0, Math.PI, 0]}>
            <planeGeometry args={[CORE_X * 2, 1.1]} />
            <meshStandardMaterial color={DADO} roughness={0.6} />
          </mesh>
          <mesh position={[0, y + FLOOR / 2 + 1.75, Z_BACK - 0.06]} rotation={[0, Math.PI, 0]}>
            <planeGeometry args={[1.2, 0.95]} />
            <meshStandardMaterial color="#141a2a" emissive="#2a3550" emissiveIntensity={0.6} />
          </mesh>
          <DiamondGrille position={[0, y + FLOOR / 2 + 1.75, Z_BACK - 0.09]} rotation={[0, Math.PI, 0]} w={1.2} h={0.95} color={RAIL} />
          <mesh position={[0.55, y + FLOOR - 0.27, 3.6]} userData={{ noBatch: true }}>
            <sphereGeometry args={[0.035, 14, 10]} />
            <meshBasicMaterial color="#ffd79a" toneMapped={false} />
          </mesh>
          <pointLight position={[0.55, y + FLOOR - 0.35, 3.6]} color="#ffc98a" intensity={2.2} distance={5} decay={1.6} />
          <Flight y0={y + FLOOR / 2} x={0.8} dir={-1} railX={0.32} />
        </>
      )}
    </group>
  );
};

/** The whole core: never moves, so it is built once and batched. */
const CoreStatic: React.FC = memo(() => {
  const H = (TOP + 1) * FLOOR;
  return (
    <>
      {/* outer walls, cream above the dados */}
      <Box p={[-CORE_X - 0.05, H / 2, (Z_FRONT + Z_BACK) / 2]} s={[0.1, H, Z_BACK - Z_FRONT]} c={CREAM} />
      <Box p={[CORE_X + 0.05, H / 2, (Z_FRONT + Z_BACK) / 2]} s={[0.1, H, Z_BACK - Z_FRONT]} c={CREAM} />
      <Box p={[0, H / 2, Z_FRONT - 0.05]} s={[CORE_X * 2 + 0.2, H, 0.1]} c={CREAM} />
      <Box p={[0, H / 2, Z_BACK + 0.05]} s={[CORE_X * 2 + 0.2, H, 0.1]} c={CREAM} />
      {/* roof slab */}
      <Box p={[0, H + 0.08, (Z_FRONT + Z_BACK) / 2]} s={[CORE_X * 2 + 0.2, 0.16, Z_BACK - Z_FRONT + 0.2]} c="#bdb29a" />
      {Array.from({ length: TOP + 1 }, (_, f) => (
        <Floor key={f} f={f} />
      ))}
    </>
  );
});

const CoreStill: React.FC<{ boss?: number }> = memo(({ boss }) => (
  <>
    {boss !== undefined && (
      // a bulb on the stairs below: its light carries the boss's shadow up the wall to 6B
      // (projected through the spot's `map`, a gobo: see threejsresources /guides/shadows)
      <AimedSpot
        position={[0.75, TOP * FLOOR + 0.35, 3.4]}
        aim={[0.45, TOP * FLOOR + 1.5, Z_FRONT]}
        angle={0.55}
        penumbra={0.3}
        intensity={70}
        distance={14}
        decay={1.6}
        color="#ffcf98"
        map={bossGobo(boss)}
        castShadow
        shadow-mapSize={[1024, 1024]}
        shadow-bias={-0.0005}
      />
    )}
    <color attach="background" args={[BG]} />
    <hemisphereLight args={["#7a6a58", "#1a1410", 0.35]} />
    <Batched once>
      <CoreStatic />
    </Batched>
    {/* warm wash pooled on the 6th floor landing */}
    <LightPool position={[0, TOP * FLOOR + 0.004, -0.75]} rotation={[-Math.PI / 2, 0, 0]} size={[2.6, 2.2]} color="#ffc98a" opacity={0.2} />
  </>
));

/** Light cookie: warm light with the boss's silhouette (squared shoulders, tie) rising through it as `k` goes 0..1. */
const bossGobo = (k: number) =>
  frameTex(`boss-gobo|${k}`, 256, 256, (x) => {
    x.fillStyle = "#ffffff";
    x.fillRect(0, 0, 256, 256);
    // drawn in metres on the wall: the cone covers ~6 m across at the wall, so ~43 px/m,
    // centre of the texture = the aim point. Figure 2.5 m tall, feet on the landing
    // (1.5 m below the aim), left of the door; it rises up out of the stairwell.
    const e = k * k * (3 - 2 * k);
    x.save();
    x.translate(128 + 0.75 * 43, 128 + (1.5 + 2.6 * (1 - e)) * 43);
    x.scale(43, 43);
    x.fillStyle = "#000000";
    x.beginPath();
    x.ellipse(0, -2.3, 0.14, 0.18, 0, 0, Math.PI * 2); // head
    x.fill();
    x.fillRect(-0.07, -2.15, 0.14, 0.14); // neck
    x.beginPath(); // squared shoulders, jacket, legs
    x.moveTo(-0.42, -2.02);
    x.lineTo(0.42, -2.02);
    x.lineTo(0.36, -1.1);
    x.lineTo(0.2, -1.1);
    x.lineTo(0.18, 0);
    x.lineTo(0.03, 0);
    x.lineTo(0, -0.95);
    x.lineTo(-0.03, 0);
    x.lineTo(-0.18, 0);
    x.lineTo(-0.2, -1.1);
    x.lineTo(-0.36, -1.1);
    x.closePath();
    x.fill();
    x.fillStyle = "#4a4a4a"; // the tie, just readable inside the shadow
    x.beginPath();
    x.moveTo(-0.04, -2.02);
    x.lineTo(0.04, -2.02);
    x.lineTo(0.06, -1.55);
    x.lineTo(0, -1.47);
    x.lineTo(-0.06, -1.55);
    x.closePath();
    x.fill();
    x.restore();
  });

/* ---------------- Bob's route ---------------- */

/** Route: in from the ground-floor entry, up every floor, to the door of 6B. */
const FOOT: Vec3 = [-0.8, 0, -0.42];
const { ROUTE, MARKS } = (() => {
  const pts: Vec3[] = [[0.1, 0, Z_FRONT + 0.2], FOOT];
  const marks: number[] = [];
  for (let f = 0; f < TOP; f++) {
    const y = f * FLOOR;
    if (f > 0) pts.push([-0.8, y, -0.35]);
    marks[f] = pts.length; // index of the first-step point of floor f
    pts.push([-0.8, y, -0.05], [-0.8, y + FLOOR / 2, RUN], [-0.8, y + FLOOR / 2, 3.2], [0.8, y + FLOOR / 2, 3.2], [0.8, y + FLOOR / 2, RUN], [0.8, y + FLOOR, 0]);
    if (f < TOP - 1) pts.push([0.8, y + FLOOR, -0.35]);
  }
  pts.push([0.75, TOP * FLOOR, -0.75], [0.72, TOP * FLOOR, Z_FRONT + 0.62]);
  return { ROUTE: pts, MARKS: marks };
})();
const SEG = ROUTE.slice(1).map((p, i) => Math.hypot(p[0] - ROUTE[i][0], p[1] - ROUTE[i][1], p[2] - ROUTE[i][2]));
const TOTAL = SEG.reduce((a, b) => a + b, 0);
const distTo = (idx: number) => SEG.slice(0, idx).reduce((a, b) => a + b, 0);
/** Distance at the foot of the first flight, and at the first step of each floor's flight. */
const D_FOOT = distTo(1);
const D_FLIGHT = MARKS.map(distTo);
/** Distance along the route of the top step of the last flight. */
const TOP_STEP = (() => {
  let d = 0;
  for (let i = 0; i < SEG.length; i++) {
    if (ROUTE[i + 1][1] === TOP * FLOOR && ROUTE[i][1] < TOP * FLOOR) return d + SEG[i];
    d += SEG[i];
  }
  return TOTAL;
})();

const at = (d: number): Vec3 => {
  let s = Math.max(0, Math.min(TOTAL, d));
  for (let i = 0; i < SEG.length; i++) {
    if (s <= SEG[i] || i === SEG.length - 1) {
      const k = SEG[i] > 0 ? Math.min(1, s / SEG[i]) : 0;
      const a = ROUTE[i];
      const b = ROUTE[i + 1];
      return [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];
    }
    s -= SEG[i];
  }
  return ROUTE[ROUTE.length - 1];
};
/** Facing from the route ahead and behind, so turns at the landings are smooth. */
const yawAt = (dRaw: number) => {
  const d = Math.min(dRaw, TOTAL);
  const a = at(d - 0.35);
  const b = at(d + 0.35);
  return Math.atan2(b[0] - a[0], b[2] - a[2]);
};
/** Horizontal metres walked up to d (drives the gait). */
const walked = (d: number) => {
  let acc = 0;
  let s = Math.max(0, Math.min(TOTAL, d));
  for (let i = 0; i < SEG.length && s > 0; i++) {
    const k = Math.min(1, s / SEG[i]);
    acc += Math.hypot(ROUTE[i + 1][0] - ROUTE[i][0], ROUTE[i + 1][2] - ROUTE[i][2]) * k;
    s -= SEG[i];
  }
  return acc;
};

/* ---------------- preview ---------------- */

const SPEED = 0.75; // m/s along the stairs
export type StairAngle = Angle & { d0: number; /** stop walking here (look up) */ stopAt?: number; /** boss shadow follows this many metres behind */ boss?: boolean };

export const STAIRWELL_ANGLES: StairAngle[] = [
  {
    label: "Shot 8 · No lift · in off the street, he looks up, tilt to the 6th floor",
    dur: 4,
    mood: 0.04,
    d0: 0,
    stopAt: D_FOOT,
    move: "motivated",
    delay: 0.25,
    from: { p: [0.05, 0.45, 1.55], l: [-0.6, 1.05, -0.7], fov: 66 },
    to: { p: [0.05, 0.4, 1.45], l: [0.0, 20, 1.15], fov: 70, roll: 0.2 },
  },
  {
    label: "Shot 8a · First step · from behind, he starts up",
    dur: 3.5,
    mood: 0.04,
    d0: D_FOOT,
    from: { p: [-0.35, 1.55, -1.35], l: [-0.8, 1.2, 1.4], fov: 56 },
    to: { p: [-0.45, 1.75, -1.1], l: [-0.8, 1.8, 1.8], fov: 56 },
  },
  {
    label: "Shot 8b · Climb · top-down into the well, he spirals up",
    dur: 4.5,
    mood: 0.05,
    d0: D_FLIGHT[TOP - 1] - 0.2, // the last flights: nothing above them but the roof
    from: { p: [0.0, TOP * FLOOR + 2.55, 1.25], l: [0.0, 6, 1.2], fov: 62 },
    to: { p: [0.0, TOP * FLOOR + 2.5, 1.25], l: [0.0, 6, 1.2], fov: 58, roll: 0.4 },
  },
  {
    label: "Shot 8c · Sixth floor · off the last step to 6B, the boss shadow climbs the wall behind him",
    dur: 4.5,
    boss: true,
    mood: 0.06,
    d0: TOP_STEP - 0.4,
    from: { p: [-0.85, TOP * FLOOR + 1.75, 2.9], l: [0.5, TOP * FLOOR + 0.6, -1.2], fov: 50 },
    to: { p: [-0.8, TOP * FLOOR + 1.7, 2.6], l: [0.6, TOP * FLOOR + 0.8, -1.4], fov: 50 },
  },
];

export const StairwellPreview: React.FC<SetPreviewProps & { angles?: StairAngle[] }> = (props) => {
  const angles = props.angles ?? STAIRWELL_ANGLES;
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { angle, cam, mood, t, k } = angleAt(angles, frame, fps);
  return (
    <SetFrame
      title="SIXTH FLOOR"
      cam={cam}
      mood={mood}
      t={t}
      label={angle.label}
      background={BG}
      props={props}
      still={<CoreStill boss={angle.boss !== undefined ? Math.round(k * 45) / 45 : undefined} />}
      moving={(offset) => {
        const m = angleAt(angles, frame, fps, offset);
        const stop = m.angle.stopAt ?? TOTAL;
        const d = Math.min(stop, m.angle.d0 + m.local * SPEED);
        const arrived = d >= stop;
        // at a stop he tips his head back to look up the well
        const lookUp = m.angle.stopAt !== undefined ? Math.max(0, Math.min(1, (m.local - (stop - m.angle.d0) / SPEED - 0.2) / 0.8)) : 0;
        return {
          cam: m.cam,
          node: (
            <>
              <Bob mood={m.mood} t={m.t} position={at(d)} rotation={[0, yawAt(d), 0]} walk={arrived ? undefined : walked(d)} headPitch={0.15 - 0.75 * lookUp * lookUp * (3 - 2 * lookUp)} hat="fedora" fist={false} />
            </>
          ),
        };
      }}
    />
  );
};
