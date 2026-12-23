import { memo, useMemo } from "react";
import { random, useCurrentFrame, useVideoConfig } from "remotion";
import * as THREE from "three";
import { Bob } from "../characters/bob/Bob";
import { Batched } from "../lib/Batched";
import { DiamondGrille, dirtTexture, plasterTexture, stoneTexture } from "./flat";
import { AimedSpot, LightPool, Rain, clamp01, flicker, type Vec3 } from "./kit";
import { Car, WaterTank } from "./nairobi";
import { Person } from "./people";
import { SetFrame, angleAt, keyCam, type Angle, type SetPreviewProps } from "./preview";

// Shot 7 — home, not yet. A Nairobi back lane at night in the drizzle, from
// Street View and photos of the area: rutted murram lane, cut-stone walk-ups
// with cream pilasters and terracotta window surrounds, leaning wooden poles
// carrying a tangle of wires. Bob's block is a newer tan sand-plaster one
// with stacked half-round balconies, white rails with a diamond motif and an
// open stair core. He walks in, taps his card at the cream steel gate, the
// wicket clicks open. A flickering pole floodlight behind him throws his
// shadow, and the boss's (who is never seen), up the lane.
//
// Lane runs along z (Bob walks toward -z), x in [-3, 3]. Facades at x = +-3.8
// behind a raised concrete plinth. The gate is in Bob's block at x = 3.8, z = 0.

const BG = "#1d2230";
const R = (s: string) => random(s);
const FACE = 3.8;
const FLOOR = 3.0;

const START: Vec3 = [0.2, 0, 15];
const END: Vec3 = [3.05, 0, 1.0];
const WALK_LEN = Math.hypot(END[0] - START[0], END[2] - START[2]);
const WALK_YAW = Math.atan2(END[0] - START[0], END[2] - START[2]);
const along = (u: number, back = 0): Vec3 => {
  const k = clamp01(u);
  const dx = (END[0] - START[0]) / WALK_LEN;
  const dz = (END[2] - START[2]) / WALK_LEN;
  return [START[0] + (END[0] - START[0]) * k - dx * back, 0, START[2] + (END[2] - START[2]) * k - dz * back];
};

type GroupProps = { position?: Vec3; rotation?: Vec3 };

const Box: React.FC<{ p: Vec3; s: Vec3; c: string; r?: number; m?: number; e?: string; ei?: number; cast?: boolean; rot?: Vec3 }> = ({
  p,
  s,
  c,
  r = 0.9,
  m = 0,
  e,
  ei = 0,
  cast = true,
  rot,
}) => (
  <mesh position={p} rotation={rot} castShadow={cast} receiveShadow>
    <boxGeometry args={s} />
    <meshStandardMaterial color={c} roughness={r} metalness={m} emissive={e ?? "#000000"} emissiveIntensity={ei} />
  </mesh>
);

/** A window pane: dark glass, or warm and lit behind a curtain. */
const Pane: React.FC<{ p: Vec3; w: number; h: number; lit: boolean; seed: string }> = ({ p, w, h, lit, seed }) => {
  const warm = ["#ffcf8a", "#ffe2b0", "#c8e0ff", "#ffb86b"][Math.floor(R(`${seed}c`) * 4)];
  return (
    <mesh position={p}>
      <planeGeometry args={[w, h]} />
      <meshStandardMaterial color={lit ? "#3a2a1c" : "#151a22"} emissive={lit ? warm : "#000000"} emissiveIntensity={lit ? 0.9 : 0} roughness={0.15} metalness={0.3} />
    </mesh>
  );
};

/**
 * Cut-stone walk-up (the older blocks lining the lane). Local frame: facade
 * on z = 0 facing +z, frontage along x from 0 to `w`.
 */
const WalkUp: React.FC<GroupProps & { w: number; floors: number; seed: string; trim?: string; band?: string; gateAt?: number }> = ({
  w,
  floors,
  seed,
  trim = "#b8492e",
  band = "#d9c8a2",
  gateAt,
  ...rest
}) => {
  const H = floors * 2.9 + 0.6;
  const stone = useMemo(() => stoneTexture([w / 2.4, H / 1.6]), [w, H]);
  const bays = Math.max(2, Math.floor(w / 3.2));
  const bw = w / bays;
  return (
    <group {...rest}>
      <mesh position={[w / 2, H / 2, -5]} castShadow receiveShadow>
        <boxGeometry args={[w, H, 10]} />
        <meshStandardMaterial map={stone} roughness={0.95} />
      </mesh>
      {/* cream floor bands + parapet */}
      {Array.from({ length: floors + 1 }, (_, f) => (
        <Box key={`b${f}`} p={[w / 2, f * 2.9 + (f === floors ? 0.45 : 0), 0.04]} s={[w, f === floors ? 0.3 : 0.22, 0.1]} c={band} />
      ))}
      {/* pilasters between bays */}
      {Array.from({ length: bays + 1 }, (_, i) => (
        <Box key={`p${i}`} p={[i * bw, H / 2, 0.05]} s={[0.42, H, 0.1]} c={band} />
      ))}
      {Array.from({ length: floors }, (_, f) =>
        Array.from({ length: bays }, (_, b) => {
          const cx = (b + 0.5) * bw;
          const y = f * 2.9 + 1.55;
          if (f === 0 && gateAt === b) {
            // pale blue steel gate with a diamond lattice top
            return (
              <group key={`w${f}${b}`} position={[cx, 0, 0.02]}>
                <Box p={[0, 0.95, 0]} s={[2.2, 1.9, 0.05]} c="#8fb3c4" r={0.5} m={0.4} />
                {Array.from({ length: 12 }, (_, k) => (
                  <Box key={k} p={[-1.0 + k * 0.18, 0.95, 0.035]} s={[0.03, 1.85, 0.02]} c="#7fa3b4" r={0.5} m={0.4} cast={false} />
                ))}
                <DiamondGrille position={[0, 2.25, 0.03]} w={2.2} h={0.7} color="#8fb3c4" />
              </group>
            );
          }
          const lit = R(`${seed}l${f}${b}`) < 0.4;
          return (
            <group key={`w${f}${b}`} position={[cx, y, 0]}>
              {/* terracotta surround */}
              <Box p={[0, 0.72, 0.06]} s={[1.5, 0.14, 0.08]} c={trim} />
              <Box p={[0, -0.72, 0.06]} s={[1.5, 0.14, 0.08]} c={trim} />
              <Box p={[-0.68, 0, 0.06]} s={[0.14, 1.3, 0.08]} c={trim} />
              <Box p={[0.68, 0, 0.06]} s={[0.14, 1.3, 0.08]} c={trim} />
              <Pane p={[0, 0, 0.02]} w={1.22} h={1.3} lit={lit} seed={`${seed}${f}${b}`} />
              {/* white small-pane frame */}
              {[-0.3, 0.3].map((x) => (
                <Box key={x} p={[x, 0, 0.035]} s={[0.03, 1.3, 0.02]} c="#e9e6df" cast={false} />
              ))}
              {[-0.22, 0.22].map((yy) => (
                <Box key={yy} p={[0, yy, 0.035]} s={[1.22, 0.03, 0.02]} c="#e9e6df" cast={false} />
              ))}
            </group>
          );
        }),
      )}
      {/* rooftop clutter: water tank, TV aerials */}
      <WaterTank position={[w * 0.3, H, -2]} />
      {[0.55, 0.8].map((k) => (
        <group key={k} position={[w * k, H, -1.5]}>
          <Box p={[0, 1.2, 0]} s={[0.03, 2.4, 0.03]} c="#6a6a6a" m={0.6} />
          {[1.8, 2.1, 2.35].map((y) => (
            <Box key={y} p={[0, y, 0]} s={[0.9 - (y - 1.8), 0.02, 0.02]} c="#6a6a6a" m={0.6} cast={false} />
          ))}
        </group>
      ))}
    </group>
  );
};

/** Stacked half-round balcony with white rails, diamond motif, terracotta edge. Origin: slab centre at the wall. */
const Balcony: React.FC<GroupProps> = (props) => {
  const r = 1.25;
  return (
    <group {...props}>
      <mesh castShadow receiveShadow>
        <cylinderGeometry args={[r, r, 0.16, 28, 1, false, -Math.PI / 2, Math.PI]} />
        <meshStandardMaterial color="#e6d8bc" roughness={0.9} />
      </mesh>
      <mesh>
        <cylinderGeometry args={[r + 0.03, r + 0.03, 0.2, 28, 1, true, -Math.PI / 2, Math.PI]} />
        <meshStandardMaterial color="#b8603a" roughness={0.85} side={THREE.DoubleSide} />
      </mesh>
      {/* rail: posts + top rail */}
      {Array.from({ length: 19 }, (_, i) => {
        const a = -Math.PI / 2 + (i / 18) * Math.PI;
        return <Box key={i} p={[Math.sin(a) * (r - 0.08), 0.55, Math.cos(a) * (r - 0.08)]} s={[0.02, 0.95, 0.02]} c="#ecebe6" m={0.3} r={0.5} />;
      })}
      {[0.5, 1.02].map((y) => (
        <mesh key={y} position={[0, y, 0]} rotation={[Math.PI / 2, 0, 0]}>
          <torusGeometry args={[r - 0.08, y > 1 ? 0.025 : 0.012, 6, 32, Math.PI]} />
          <meshStandardMaterial color="#ecebe6" roughness={0.5} metalness={0.3} />
        </mesh>
      ))}
      {/* diamond motif */}
      {[-0.9, 0, 0.9].map((a) => (
        <mesh key={a} position={[Math.sin(a) * (r - 0.06), 0.72, Math.cos(a) * (r - 0.06)]} rotation={[0, a, Math.PI / 4]}>
          <torusGeometry args={[0.13, 0.014, 4, 4]} />
          <meshStandardMaterial color="#b8603a" roughness={0.6} />
        </mesh>
      ))}
      {/* balcony door behind */}
      <Pane p={[0, 1.15, 0.02]} w={0.9} h={2.0} lit={false} seed="balc" />
    </group>
  );
};

/**
 * Bob's block: tan sand plaster, 7 storeys, frontage 14 m along local x from
 * -7 to 7, facade at z = 0 facing +z. Stair core open above the gate at
 * local x = -1.
 */
const HomeBlock: React.FC<GroupProps> = (props) => {
  const H = 7 * FLOOR + 0.8;
  const plaster = useMemo(() => plasterTexture([14 / 4, H / 4]), [H]);
  return (
    <group {...props}>
      {/* block mass, with a 4 m entry passage cut in behind the gate (local x -2.2..0.2) */}
      {[
        [-4.6, H / 2, -6, 4.8, H, 12],
        [3.6, H / 2, -6, 6.8, H, 12],
        [-1, (H + 2.6) / 2, -6, 2.4, H - 2.6, 12],
        [-1, 1.3, -8, 2.4, 2.6, 8],
      ].map(([x, y, z, w, h, d], i) => (
        <mesh key={i} position={[x, y, z]} castShadow receiveShadow>
          <boxGeometry args={[w, h, d]} />
          <meshStandardMaterial map={plaster} roughness={0.95} />
        </mesh>
      ))}
      {/* passage: tiled floor, maroon dado, the first steps at the far end */}
      <mesh position={[-1, 0.005, -2]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[2.4, 4]} />
        <meshStandardMaterial color="#8f877a" roughness={0.5} />
      </mesh>
      {[-2.19, 0.19].map((x) => (
        <mesh key={x} position={[x, 0.55, -2]} rotation={[0, x < -1 ? Math.PI / 2 : -Math.PI / 2, 0]}>
          <planeGeometry args={[4, 1.1]} />
          <meshStandardMaterial color="#6e2c28" roughness={0.6} />
        </mesh>
      ))}
      {Array.from({ length: 4 }, (_, i) => (
        <Box key={`ps${i}`} p={[-1.5, ((i + 1) * 0.167) / 2, -2.99 - i * 0.27]} s={[1.0, (i + 1) * 0.167, 0.27]} c="#a49a8c" />
      ))}
      <mesh position={[-1, 2.45, -2.6]} userData={{ noBatch: true }}>
        <sphereGeometry args={[0.04, 12, 8]} />
        <meshBasicMaterial color="#ffd79a" toneMapped={false} />
      </mesh>
      {/* terracotta floor bands */}
      {Array.from({ length: 7 }, (_, f) => (
        <Box key={f} p={[1.2, (f + 1) * FLOOR - 0.05, 0.03]} s={[11.6, 0.12, 0.06]} c="#a9573a" />
      ))}
      {/* balconies stacked, floors 1..6 */}
      {Array.from({ length: 6 }, (_, f) => (
        <Balcony key={f} position={[-4.6, (f + 1) * FLOOR, 0]} />
      ))}
      {/* stair core: an open dark slot with a rail and a bulb at every landing */}
      <mesh position={[-1, (H + FLOOR) / 2, 0.012]}>
        <planeGeometry args={[2.0, H - FLOOR - 0.6]} />
        <meshStandardMaterial color="#17130f" roughness={1} />
      </mesh>
      {Array.from({ length: 6 }, (_, f) => {
        const y = (f + 1) * FLOOR;
        return (
          <group key={f} position={[-1, y, 0.05]}>
            <Box p={[0, 0, 0]} s={[2.0, 0.16, 0.12]} c="#d8c8a8" />
            <Box p={[0, 1.0, 0]} s={[2.0, 0.04, 0.04]} c="#ecebe6" m={0.3} r={0.5} />
            {Array.from({ length: 9 }, (_, i) => (
              <Box key={i} p={[-0.9 + i * 0.225, 0.55, 0]} s={[0.018, 0.9, 0.018]} c="#ecebe6" m={0.3} r={0.5} cast={false} />
            ))}
            {/* half-landing slab seen through the slot */}
            <Box p={[0, 1.5, -0.8]} s={[1.8, 0.14, 1.2]} c="#2a2520" rot={[0.5, 0, 0]} cast={false} />
            <mesh position={[0.6, 2.55, -0.6]} userData={{ noBatch: true }}>
              <sphereGeometry args={[0.05, 12, 8]} />
              <meshBasicMaterial color="#ffd79a" toneMapped={false} />
            </mesh>
            <LightPool position={[0.6, 2.4, -0.3]} size={[1.6, 1.6]} color="#ffb860" opacity={0.35} />
          </group>
        );
      })}
      {/* windows with white square grilles */}
      {Array.from({ length: 7 }, (_, f) =>
        [2.3, 5.1].map((x) => (
          <group key={`${f}${x}`} position={[x, f * FLOOR + 1.6, 0]}>
            <Box p={[0, -0.78, 0.08]} s={[1.5, 0.08, 0.16]} c="#d8c8a8" />
            <Pane p={[0, 0, 0.015]} w={1.3} h={1.4} lit={R(`hb${f}${x}`) < 0.5} seed={`hb${f}${x}`} />
            <DiamondGrille position={[0, 0, 0.06]} w={1.3} h={1.4} color="#ecebe6" />
          </group>
        )),
      )}
      {/* ground floor: plaster wall, small barred window */}
      <group position={[3.7, 1.7, 0]}>
        <Pane p={[0, 0, 0.015]} w={1.0} h={0.8} lit={false} seed="gfw" />
        <DiamondGrille position={[0, 0, 0.05]} w={1.0} h={0.8} color="#d8c8a8" />
      </group>
      {/* gate frame + fixed left leaf (the wicket in the right leaf is animated) */}
      <group position={[-1, 0, 0.03]}>
        <Box p={[-1.28, 1.3, 0]} s={[0.16, 2.6, 0.2]} c="#c9b896" />
        <Box p={[1.28, 1.3, 0]} s={[0.16, 2.6, 0.2]} c="#c9b896" />
        <Box p={[0, 2.62, 0]} s={[2.72, 0.12, 0.2]} c="#c9b896" />
        <GateLeaf position={[-1.2, 0, 0.02]} w={1.2} />
        {/* right leaf around the wicket: strip above it */}
        <GateLeaf position={[0, 0, 0.02]} w={1.2} top />
        <DiamondGrille position={[0, 2.25, 0.03]} w={2.4} h={0.66} color="#e3d7bb" />
      </group>
      {/* little roof over the gate + light fitting */}
      <Box p={[-1, 2.95, 0.45]} s={[3.0, 0.08, 0.9]} c="#8a4a32" />
      <Box p={[-1, 2.78, 0.2]} s={[0.22, 0.14, 0.12]} c="#e9e4d8" />
      <WaterTank position={[3, H, -3]} />
      <WaterTank position={[-4, H, -8]} />
    </group>
  );
};

/** Cream sheet-steel gate leaf with vertical ribs. `top` = only the strip above a wicket. */
const GateLeaf: React.FC<GroupProps & { w: number; top?: boolean }> = ({ w, top = false, ...rest }) => (
  <group {...rest}>
    {top ? (
      <Box p={[w / 2, 1.99, 0]} s={[w, 0.08, 0.04]} c="#e3d7bb" r={0.5} m={0.4} />
    ) : (
      <>
        <Box p={[w / 2, 0.98, 0]} s={[w, 1.96, 0.04]} c="#e3d7bb" r={0.5} m={0.4} />
        {Array.from({ length: Math.round(w / 0.15) }, (_, i) => (
          <Box key={i} p={[0.08 + i * 0.15, 0.98, 0.025]} s={[0.025, 1.9, 0.015]} c="#d4c6a6" r={0.5} m={0.4} cast={false} />
        ))}
      </>
    )}
  </group>
);

/** The wicket door in the gate's right leaf, hinged on its left edge. Origin = hinge foot. */
const Wicket: React.FC<GroupProps & { open: number }> = ({ open, ...rest }) => (
  <group {...rest}>
    <group rotation={[0, open * 1.35, 0]}>
      <Box p={[0.6, 0.98, 0]} s={[1.18, 1.94, 0.04]} c="#e3d7bb" r={0.5} m={0.4} />
      {Array.from({ length: 7 }, (_, i) => (
        <Box key={i} p={[0.1 + i * 0.165, 0.98, 0.025]} s={[0.025, 1.88, 0.015]} c="#d4c6a6" r={0.5} m={0.4} cast={false} />
      ))}
      <Box p={[1.05, 1.0, 0.05]} s={[0.04, 0.16, 0.04]} c="#8a8a8a" m={0.8} r={0.3} />
    </group>
  </group>
);

/** Wooden electricity pole, leaning, with crossarm, insulators and a transformer. */
const Pole: React.FC<GroupProps & { h?: number; lean?: number; transformer?: boolean }> = ({ h = 9, lean = 0.06, transformer, ...rest }) => (
  <group {...rest}>
    <group rotation={[0, 0, lean]}>
      <mesh position={[0, h / 2, 0]} castShadow>
        <cylinderGeometry args={[0.09, 0.13, h, 10]} />
        <meshStandardMaterial color="#5a4632" roughness={1} />
      </mesh>
      <Box p={[0, h - 0.6, 0]} s={[0.12, 0.12, 2.0]} c="#4a3a2a" />
      {[-0.85, -0.3, 0.3, 0.85].map((z) => (
        <Box key={z} p={[0, h - 0.48, z]} s={[0.06, 0.14, 0.06]} c="#d8d8d0" cast={false} />
      ))}
      {transformer && <Box p={[0.35, h - 2.2, 0]} s={[0.5, 0.8, 0.5]} c="#6c7078" m={0.6} r={0.5} />}
      {/* posters stapled to the pole */}
      <Box p={[0.12, 2.0, 0]} s={[0.01, 0.4, 0.28]} c="#d8d2c0" cast={false} />
      <Box p={[0.12, 2.5, 0.05]} s={[0.01, 0.3, 0.22]} c="#c8302a" cast={false} />
    </group>
  </group>
);

/** A sagging wire between two points. */
const Wire: React.FC<{ a: Vec3; b: Vec3; sag?: number }> = ({ a, b, sag = 0.6 }) => {
  const geo = useMemo(() => {
    const mid = new THREE.Vector3((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 - sag, (a[2] + b[2]) / 2);
    const curve = new THREE.QuadraticBezierCurve3(new THREE.Vector3(...a), mid, new THREE.Vector3(...b));
    return new THREE.TubeGeometry(curve, 16, 0.012, 4, false);
  }, [a, b, sag]);
  return (
    <mesh geometry={geo}>
      <meshStandardMaterial color="#111" roughness={0.8} />
    </mesh>
  );
};

/** Everything that never moves. Memoised + batched once. */
const LaneStatic: React.FC = memo(() => {
  const dirt = useMemo(() => dirtTexture([6 / 4, 80 / 4]), []);
  const poleTop = (x: number, z: number, lean: number, h = 9): Vec3 => [x - Math.sin(lean) * (h - 0.5), h - 0.5, z];
  const P1 = { x: -2.7, z: 19, lean: -0.07 };
  const P2 = { x: -2.6, z: -6, lean: 0.05 };
  const P3 = { x: 2.8, z: -20, lean: -0.06 };
  return (
    <>
      {/* murram lane, ruts and puddles */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, -5]} receiveShadow>
        <planeGeometry args={[7.6, 80]} />
        <meshStandardMaterial map={dirt} roughness={0.75} />
      </mesh>
      {[-1.1, 1.0].map((x) => (
        <mesh key={x} rotation={[-Math.PI / 2, 0, 0]} position={[x, 0.004, -5]} receiveShadow>
          <planeGeometry args={[0.45, 80]} />
          <meshStandardMaterial color="#2c241d" roughness={0.5} />
        </mesh>
      ))}
      {Array.from({ length: 14 }, (_, i) => {
        const w = 0.6 + R(`pw${i}`) * 1.8;
        return (
          <mesh key={`pd${i}`} rotation={[-Math.PI / 2, 0, R(`pr${i}`) * 3]} position={[-2.2 + R(`px${i}`) * 4.4, 0.006, 26 - i * 4.6 - R(`pz${i}`) * 2]} receiveShadow>
            <circleGeometry args={[w / 2, 20]} />
            <meshStandardMaterial color="#2c313c" roughness={0.06} metalness={0} />
          </mesh>
        );
      })}
      {/* rubble + litter */}
      {Array.from({ length: 50 }, (_, i) => (
        <Box
          key={`rb${i}`}
          p={[(R(`rbx${i}`) < 0.5 ? -1 : 1) * (2.2 + R(`rbs${i}`) * 0.7), 0.05, 26 - R(`rbz${i}`) * 60]}
          s={[0.1 + R(`rbw${i}`) * 0.25, 0.06 + R(`rbh${i}`) * 0.12, 0.1 + R(`rbd${i}`) * 0.25]}
          c={["#7a746c", "#5c564e", "#9a948a", "#3a6ab0", "#c8c2b4"][Math.floor(R(`rbc${i}`) * 5)]}
          rot={[0, R(`rbr${i}`) * 3, 0]}
        />
      ))}
      {/* grass tufts along the plinths */}
      {Array.from({ length: 60 }, (_, i) => (
        <mesh key={`g${i}`} position={[(i % 2 ? -1 : 1) * (2.85 + R(`gx${i}`) * 0.2), 0.1, 26 - R(`gz${i}`) * 60]} castShadow>
          <coneGeometry args={[0.08 + R(`gs${i}`) * 0.08, 0.18 + R(`gh${i}`) * 0.2, 5]} />
          <meshStandardMaterial color={R(`gc${i}`) < 0.5 ? "#3d4a2a" : "#4a5a30"} roughness={1} />
        </mesh>
      ))}
      {/* raised concrete plinths (gap at Bob's gate) */}
      <Box p={[-3.4, 0.12, -5]} s={[0.8, 0.25, 80]} c="#8a8680" />
      <Box p={[3.4, 0.12, -23.2]} s={[0.8, 0.25, 43.6]} c="#8a8680" />
      <Box p={[3.4, 0.12, 18.5]} s={[0.8, 0.25, 34.2]} c="#8a8680" />
      <Box p={[3.4, 0.02, 0]} s={[0.8, 0.04, 2.8]} c="#77736c" />

      {/* right side: Bob's block between older walk-ups */}
      <HomeBlock position={[FACE, 0, 1]} rotation={[0, -Math.PI / 2, 0]} />
      <WalkUp position={[FACE, 0, -40]} rotation={[0, -Math.PI / 2, 0]} w={33.8} floors={5} seed="r1" />
      <WalkUp position={[FACE, 0, 8.2]} rotation={[0, -Math.PI / 2, 0]} w={25.8} floors={4} seed="r2" trim="#c25a7a" gateAt={2} />
      {/* left side */}
      <WalkUp position={[-FACE, 0, -2.6]} rotation={[0, Math.PI / 2, 0]} w={37} floors={5} seed="l1" gateAt={4} />
      <WalkUp position={[-FACE, 0, 11.8]} rotation={[0, Math.PI / 2, 0]} w={14} floors={2} seed="l2" band="#e0d3b0" trim="#9a6a40" />
      <WalkUp position={[-FACE, 0, 34]} rotation={[0, Math.PI / 2, 0]} w={22} floors={6} seed="l3" trim="#c25a7a" gateAt={1} />

      {/* poles + the wire tangle */}
      <Pole position={[P1.x, 0, P1.z]} lean={P1.lean} transformer />
      <Pole position={[P2.x, 0, P2.z]} lean={P2.lean} />
      <Pole position={[P3.x, 0, P3.z]} lean={P3.lean} />
      {[-0.85, -0.3, 0.3, 0.85].map((dz, i) => (
        <Wire key={`w1${i}`} a={[poleTop(P1.x, P1.z, P1.lean)[0], 8.5, P1.z + dz]} b={[poleTop(P2.x, P2.z, P2.lean)[0], 8.5, P2.z + dz]} sag={0.7 + i * 0.1} />
      ))}
      {[-0.6, 0.4].map((dz, i) => (
        <Wire key={`w2${i}`} a={[poleTop(P2.x, P2.z, P2.lean)[0], 8.5, P2.z + dz]} b={[poleTop(P3.x, P3.z, P3.lean)[0], 8.5, P3.z + dz]} sag={0.8 + i * 0.2} />
      ))}
      {/* service drops to the buildings */}
      {[
        [P1, [FACE, 6.5, 12]],
        [P1, [-FACE, 5.5, 16]],
        [P2, [FACE, 6.8, 2.5]],
        [P2, [FACE, 4.2, -3]],
        [P2, [-FACE, 4.8, -9]],
        [P3, [FACE, 5.5, -16]],
        [P3, [-FACE, 7.5, -24]],
      ].map(([p, b], i) => {
        const pp = p as typeof P1;
        return <Wire key={`d${i}`} a={[poleTop(pp.x, pp.z, pp.lean)[0], 8.2, pp.z]} b={b as Vec3} sag={0.5 + R(`ds${i}`) * 0.6} />;
      })}

      <Car color="#c9c4b8" position={[1.4, 0, -14]} rotation={[0, 0.06, 0]} />
    </>
  );
});

/* ---------------- still + moving ---------------- */

const LaneStill: React.FC = memo(() => (
  <>
    <color attach="background" args={[BG]} />
    <fog attach="fog" args={[BG, 16, 70]} />
    <hemisphereLight args={["#7a86a6", "#201c1a", 0.9]} />
    <directionalLight position={[-14, 30, -10]} intensity={0.35} color="#9fb0d8" />
    {/* bulb inside the entry passage */}
    <pointLight position={[FACE + 2.6, 2.3, 0]} color="#ffc27a" intensity={4} distance={6} decay={1.6} />
    {/* warm bulb over the gate */}
    <pointLight position={[FACE - 0.35, 2.6, 0]} color="#ffc27a" intensity={7} distance={8} decay={1.6} />
    <Batched once>
      <LaneStatic />
    </Batched>
  </>
));

/** Card reader on the gate pillar. Origin on the pillar face (faces -x in the world). */
const CardReader: React.FC<GroupProps & { granted: number }> = ({ granted, ...rest }) => (
  <group {...rest}>
    <Box p={[0, 0, 0.02]} s={[0.09, 0.13, 0.03]} c="#141518" r={0.3} m={0.4} />
    <mesh position={[0, 0.045, 0.036]}>
      <circleGeometry args={[0.008, 12]} />
      <meshBasicMaterial color={granted > 0.5 ? "#36ff7a" : "#ff3a2a"} toneMapped={false} />
    </mesh>
    <mesh position={[0, -0.01, 0.036]}>
      <circleGeometry args={[0.025, 20]} />
      <meshStandardMaterial color="#2a2c30" roughness={0.4} />
    </mesh>
    {granted > 0.5 && <pointLight position={[0, 0.045, 0.06]} color="#36ff7a" intensity={0.04} distance={0.35} decay={2} />}
  </group>
);

type LaneProps = { t: number; boss?: Vec3 | null; bossWalk?: number; granted?: number; open?: number; rainCenter: Vec3 };

const LaneMoving: React.FC<LaneProps> = ({ t, boss, bossWalk, granted = 0, open = 0, rainCenter }) => {
  const f = flicker("floodlight", t, 9);
  const on = f > 0.3 ? 0.75 + 0.25 * f : 0.1;
  return (
    <>
      {/* pole floodlight behind Bob, flickering */}
      <mesh position={[-2.0, 7.6, 19]}>
        <boxGeometry args={[0.35, 0.22, 0.3]} />
        <meshBasicMaterial color={on > 0.3 ? "#eef2ff" : "#40444c"} toneMapped={false} />
      </mesh>
      <AimedSpot
        position={[-1.9, 7.5, 18.8]}
        aim={[1.2, 0, 4]}
        angle={0.75}
        penumbra={0.5}
        intensity={260 * on}
        distance={45}
        decay={1.4}
        color="#dfe6f5"
        castShadow
        shadow-mapSize={[2048, 2048]}
        shadow-bias={-0.0004}
      />
      <CardReader position={[FACE - 0.135, 1.33, 1.28]} rotation={[0, -Math.PI / 2, 0]} granted={granted} />
      {/* wicket in the gate's right leaf: hinge at world z = 0, swings inward */}
      <Wicket position={[FACE - 0.05, 0, 0.01]} rotation={[0, -Math.PI / 2, 0]} open={open} />
      {boss && <Person position={boss} rotation={[0, WALK_YAW, 0]} h={1.98} shoulders={1.4} tie shadowOnly walk={bossWalk} />}
      <Rain t={t} center={rainCenter} size={[16, 12, 22]} count={2600} opacity={0.26} />
    </>
  );
};

/* ---------------- preview ---------------- */

const SPEED = 1.1;
/** Where Bob stands to tap the reader (on the gate pillar face, z 1.28, y 1.33). His card hand is on his -z side. */
const STAND: Vec3 = [3.1, 0, 1.58];
const FACE_GATE = Math.PI / 2;
const smooth = (x: number) => {
  const k = clamp01(x);
  return k * k * (3 - 2 * k);
};

/* ---------- the gate, as one continuous action ----------
 * Body mechanics (eyes lead, overlap, the hand drives the door):
 *  0.0-2.2  last steps up the lane, slowing; his head turns to the reader first (1.0-1.6)
 *  1.5-2.4  card hand comes up before he has fully stopped; body pivots to the gate on the last step
 *  2.5      tap, beep, light goes green
 *  2.8-4.4  same hand goes flat on the wicket and pushes; the door swings ahead of him as he steps in
 *  4.4-     arm drops, he walks on into the passage; the wicket swings shut behind him */
const G_STOP = 2.2;
const G_V = 1.1;
const G_DECEL = 1.0; // s of slowing before the stop
const G_APPROACH = G_V * (G_STOP - G_DECEL) + (G_V * G_DECEL) / 2;
const G_GO = 2.85; // first step through
const G_PATH: [number, number][] = (() => {
  // cubic from the reader spot, angling into the middle of the wicket, then straight into the passage
  const P = [
    [3.1, 1.58],
    [3.32, 1.25],
    [3.45, 0.7],
    [4.25, 0.62],
  ];
  const pts: [number, number][] = [];
  for (let i = 0; i <= 30; i++) {
    const u = i / 30;
    const v = 1 - u;
    const b = [v * v * v, 3 * v * v * u, 3 * v * u * u, u * u * u];
    pts.push([b.reduce((acc, w, j) => acc + w * P[j][0], 0), b.reduce((acc, w, j) => acc + w * P[j][1], 0)]);
  }
  pts.push([8, 0.62]);
  return pts;
})();
const G_LEN = G_PATH.slice(1).map((p, i) => Math.hypot(p[0] - G_PATH[i][0], p[1] - G_PATH[i][1]));
const gPathAt = (d: number) => {
  let s = Math.max(0, d);
  for (let i = 0; i < G_LEN.length; i++) {
    if (s <= G_LEN[i] || i === G_LEN.length - 1) {
      const k = Math.min(1, s / G_LEN[i]);
      const a = G_PATH[i];
      const b = G_PATH[i + 1];
      return { x: a[0] + (b[0] - a[0]) * k, z: a[1] + (b[1] - a[1]) * k, yaw: Math.atan2(b[0] - a[0], b[1] - a[1]) };
    }
    s -= G_LEN[i];
  }
  return { x: 8, z: 0.62, yaw: Math.PI / 2 };
};
const angDiff = (a: number, b: number) => {
  let d = b - a;
  while (d > Math.PI) d -= 2 * Math.PI;
  while (d < -Math.PI) d += 2 * Math.PI;
  return d;
};

const gateAt = (t: number) => {
  // approach: constant pace, then an even slow-down into the stop
  const tb = Math.max(0, Math.min(t, G_STOP) - (G_STOP - G_DECEL));
  const dApp = G_V * Math.min(t, G_STOP - G_DECEL) + G_V * (tb - (tb * tb) / (2 * G_DECEL));
  const dirX = Math.sin(WALK_YAW);
  const dirZ = Math.cos(WALK_YAW);
  const startX = STAND[0] - dirX * G_APPROACH;
  const startZ = STAND[2] - dirZ * G_APPROACH;
  // through: eases up to an unhurried 0.85 m/s
  const tg = Math.max(0, t - G_GO);
  const dIn = 0.85 * (tg - 0.5 * (1 - Math.exp(-tg / 0.5)) * 1);
  const inn = gPathAt(Math.max(0, dIn));
  const going = t > G_GO;
  const pos: Vec3 = going ? [inn.x, 0, inn.z] : [startX + dirX * dApp, 0, startZ + dirZ * dApp];
  // body yaw: walk heading -> faces the gate on the last step -> follows the path in
  const pivot = smooth((t - 1.6) / 0.8);
  const facing = WALK_YAW + angDiff(WALK_YAW, FACE_GATE) * pivot;
  const yaw = going ? FACE_GATE + angDiff(FACE_GATE, inn.yaw) * smooth(dIn / 0.4) : facing;
  // feet: walk distance keeps counting so the gait carries through the stop
  const walk = going ? G_APPROACH + dIn : dApp;
  const walkAmount = going ? smooth((t - G_GO) / 0.35) : 1 - smooth((t - (G_STOP - 0.35)) / 0.35);
  // head turns to the reader before the body does, then back to where he is going
  const look = smooth((t - 1.0) / 0.6) * (1 - pivot);
  const headYaw = 0.75 * look + (going ? -0.1 * smooth((t - G_GO) / 0.6) : 0);
  const headPitch = 0.12 - 0.08 * look;
  // one hand does it all: card up (overlaps the stop), tap, flat on the wicket, push, drop
  const reach = smooth((t - 1.5) / 0.85) * (1 - 0.2 * smooth((t - 2.6) / 0.3)) * (1 - smooth((t - 4.0) / 0.5));
  const card = t > 1.3 && t < 2.75;
  const granted = t > 2.5 ? 1 : 0;
  // the wicket opens under his hand: its free edge (1.18 m from the hinge at x 3.75) stays at his palm,
  // then carries on swinging once he lets go, and swings back shut once he is through
  const hand = pos[0] + 0.58 * reach;
  const byHand = Math.asin(clamp01((hand - 3.7) / 1.18)) / 1.35;
  const coast = smooth((t - 3.9) / 1.0) * 0.95;
  const open = Math.min(0.95, Math.max(byHand, coast)) * (1 - smooth((t - 6.4) / 1.1));
  return { pos, yaw, walk, walkAmount, headYaw, headPitch, reach, card, granted, open };
};

const GATE_CAM = keyCam([
  { t: 0, p: [0.7, 1.6, -1.2], l: [2.4, 1.3, 3.5], fov: 54 },
  { t: 2.4, p: [1.2, 1.5, -0.25], l: [3.3, 1.25, 1.4], fov: 48 },
  { t: 3.6, p: [1.25, 1.55, -0.1], l: [3.5, 1.25, 1.1], fov: 52 },
  { t: 5.0, p: [1.35, 1.55, 0.1], l: [4.3, 1.2, 0.75], fov: 48 },
  { t: 6.5, p: [1.4, 1.55, 0.15], l: [4.9, 1.15, 0.62], fov: 46 },
  { t: 8.5, p: [1.45, 1.55, 0.2], l: [5.2, 1.15, 0.62], fov: 46 },
]);

export type LaneAngle = Angle & { u0: number; scene?: "walk" | "gate"; boss?: boolean };

export const ENTRANCE_ANGLES: LaneAngle[] = [
  {
    label: "Shot 7 · The lane · wide, static, floodlight behind him",
    dur: 4,
    mood: 0,
    u0: 0,
    boss: true,
    from: { p: [-1.2, 1.9, 24], l: [1.4, 2.6, 2], fov: 56 },
  },
  {
    label: "Shot 7 alt · top-down, two shadows on the mud",
    dur: 2.5,
    mood: 0,
    u0: 0.3,
    boss: true,
    from: { p: [0.4, 13, 9.5], l: [0.4, 0, 9.4], fov: 58 },
    to: { p: [0.9, 12, 7.0], l: [0.9, 0, 6.9], fov: 58 },
  },
  {
    label: "Shot 7 alt · low, looking up his block",
    dur: 3.5,
    mood: 0,
    u0: 0.62,
    from: { p: [0.6, 0.45, 8.5], l: [4.4, 9, -1], fov: 70 },
    to: { p: [0.9, 0.5, 6.8], l: [4.4, 11, -1], fov: 70 },
  },
  {
    label: "Shot 7b · The gate · one move: he slows, finds the reader, taps, pushes the wicket and walks in",
    dur: 8.5,
    mood: [0.02, 0.04],
    u0: 0,
    scene: "gate",
    from: GATE_CAM(0),
    path: GATE_CAM,
  },
];

export const EntrancePreview: React.FC<SetPreviewProps & { angles?: LaneAngle[] }> = (props) => {
  const angles = props.angles ?? ENTRANCE_ANGLES;
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { angle, cam, mood, t } = angleAt(angles, frame, fps);
  return (
    <SetFrame
      title="HOME, NOT YET"
      cam={cam}
      mood={mood}
      t={t}
      label={angle.label}
      background={BG}
      props={props}
      still={<LaneStill />}
      moving={(offset) => {
        const m = angleAt(angles, frame, fps, offset);
        const a = m.angle;
        const lane = { t: m.t, rainCenter: [m.cam.p[0], 6, m.cam.p[2] - 8] as Vec3 };
        if (a.scene === "gate") {
          const g = gateAt(m.local);
          return {
            cam: m.cam,
            node: (
              <>
                <LaneMoving {...lane} granted={g.granted} open={g.open} />
                <Bob
                  mood={m.mood}
                  t={m.t}
                  position={g.pos}
                  rotation={[0, g.yaw, 0]}
                  walk={g.walk}
                  walkAmount={g.walkAmount}
                  headPitch={g.headPitch}
                  headYaw={g.headYaw}
                  hat="fedora"
                  fist={false}
                  reach={g.reach}
                  card={g.card}
                />
              </>
            ),
          };
        }
        const u = a.u0 + (m.local * SPEED) / WALK_LEN;
        const walking = u < 1;
        return {
          cam: m.cam,
          node: (
            <>
              <LaneMoving {...lane} boss={a.boss ? along(u, 2.6) : null} bossWalk={walking ? u * WALK_LEN : undefined} />
              <Bob mood={m.mood} t={m.t} position={along(u)} rotation={[0, WALK_YAW, 0]} walk={walking ? u * WALK_LEN : undefined} headPitch={0.3} hat="fedora" fist />
            </>
          ),
        };
      }}
    />
  );
};
