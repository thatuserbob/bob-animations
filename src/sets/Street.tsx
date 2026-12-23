import { memo, useMemo } from "react";
import { Batched } from "../lib/Batched";
import { random, useCurrentFrame, useVideoConfig } from "remotion";
import { Bob } from "../characters/bob/Bob";
import { Building, Rain, clamp01, type FacadeStyle, type Vec3 } from "./kit";
import {
  Boda,
  Bollard,
  Car,
  Gantry,
  Kerb,
  LeafyTree,
  Matatu,
  MaizeRoaster,
  MamaMboga,
  MedianLight,
  MitumbaRack,
  Mkokoteni,
  MpesaKiosk,
  NewsStand,
  Palm,
  Pine,
  RoundTower,
  ShoeShine,
  ShopRow,
  SmokieCart,
  Stall,
  paverTexture,
} from "./nairobi";
import { Crowd, Person, type PersonProps } from "./people";
import { Thoughts, quitScreen, type ThoughtKind } from "./screens";
import * as THREE from "three";
import { SetFrame, angleAt, type Angle, type SetPreviewProps } from "./preview";

// ACT 1 — the gray city, as Nairobi's CBD on a drizzly late afternoon.
// A palm-lined avenue running along z. Traffic keeps LEFT: the carriageway at
// x < 0 runs toward -z, the one at x > 0 toward +z.

const SKY = "#a3a9b2";
const MED = 1.4; // median half-width
const ROAD = 7.2; // carriageway width
const KERB = MED + ROAD; // 8.6
const WALK = 3.8; // sidewalk width
const FACADE = KERB + WALK; // 12.4
export const BOB_X = 10.3; // Bob's line on the right-hand sidewalk
const Z_MAX = 90;
const Z_MIN = -175;
const LEN = Z_MAX - Z_MIN;
const ZC = (Z_MAX + Z_MIN) / 2;

const wrap = (v: number, min: number, max: number) => {
  const span = max - min;
  return ((((v - min) % span) + span) % span) + min;
};
const r = (k: string) => random(k);
// Bob's corridor on the right sidewalk: keep kerb-side clutter out of his shots
const clearOfBob = (s: number, z: number) => s > 0 && z > -16 && z < 20;
const pick = <T,>(a: readonly T[], k: string) => a[Math.floor(r(k) * a.length)];

/* ---------------- layout (deterministic) ---------------- */

type B = { pos: Vec3; size: Vec3; style: FacadeStyle; base: string; accent: string; seed: string; side: 1 | -1; zTop: number; w: number; shops: boolean };

const STYLES: { style: FacadeStyle; p: number; h: [number, number]; bases: string[] }[] = [
  { style: "brise", p: 0.3, h: [22, 42], bases: ["#8c8a86", "#9a968e", "#7f7d7a"] },
  { style: "stone", p: 0.22, h: [9, 15], bases: ["#cdbf9f", "#d8cdb4", "#c2b08e"] },
  { style: "bands", p: 0.2, h: [15, 30], bases: ["#d9d4c8", "#c9c4ba", "#e2ddd2"] },
  { style: "grid", p: 0.16, h: [14, 28], bases: ["#a7a197", "#8e8a83", "#b3aa9a"] },
  { style: "glass", p: 0.12, h: [45, 75], bases: ["#5f7f8a"] },
];

const BUILDINGS: B[] = (() => {
  const out: B[] = [];
  for (const side of [-1, 1] as const) {
    let z = Z_MAX;
    let i = 0;
    while (z > Z_MIN) {
      const k = (s: string) => r(`nb${side}-${i}-${s}`);
      if (k("gap") < 0.1) {
        z -= 7; // side street
        i++;
        continue;
      }
      let u = k("style");
      const st = STYLES.find((s) => (u -= s.p) < 0) ?? STYLES[0];
      const w = st.style === "stone" ? 10 + k("w") * 10 : 12 + k("w") * 12;
      const d = 12 + k("d") * 8;
      const setback = st.style === "glass" ? 9 : 0;
      const h = st.h[0] + k("h") * (st.h[1] - st.h[0]);
      out.push({
        pos: [side * (FACADE + setback + d / 2), 0, z - w / 2],
        size: [d, h, w],
        style: st.style,
        base: pick(st.bases, `nb${side}-${i}-b`),
        accent: pick(["#b8402e", "#d8a531", "#2f6db0", "#7d8c3a", "#a8323e"], `nb${side}-${i}-a`),
        seed: `n${Math.floor(k("seed") * 3)}`,
        side,
        zTop: z,
        w,
        shops: st.style !== "glass",
      });
      z -= w + 0.2;
      i++;
    }
  }
  return out;
})();

// Nairobi CBD crowd palette: office wear, hoodies, bright scarves and prints.
const TOPS = ["#24262c", "#1f2b44", "#e8e6e0", "#5a5d63", "#4c5238", "#5a1f28", "#c8202a", "#d2691e", "#2a2a2e", "#3d4b63", "#7a6a55", "#0f5a5a"];
const BOTTOMS = ["#1d1f25", "#2c2f38", "#2a3346", "#4a4038", "#1a1a1a", "#56585e"];
const SKINS = ["#3b2419", "#4a2f22", "#5a3a28", "#2e1d15", "#6b4430", "#43291d"];
const UMBRELLAS = ["#1c3f8f", "#c8202a", "#111111", "#2a7a3c", "#e0b02c", "#6a2b86", "#1d1d22"];
const SCARVES = ["#e8641c", "#c8202a", "#2c5aa0", "#e0b02c", "#7a2a6a"];

type Walker = PersonProps & { x: number; z0: number; dir: 1 | -1; speed: number; d0: number };
const CROWD: Walker[] = Array.from({ length: 72 }, (_, i) => {
  const k = (s: string) => r(`nw${i}-${s}`);
  const left = k("side") < 0.5;
  // right sidewalk keeps Bob's line (x ~ 10.3) clear
  const xr = k("x") < 0.45 ? 8.95 + k("xx") * 0.75 : 10.95 + k("xx") * 1.1;
  const h = 1.56 + k("h") * 0.32;
  const woman = k("w") < 0.45;
  return {
    x: left ? -(8.95 + k("xx") * 3.0) : xr,
    z0: Z_MIN + 20 + k("z") * (LEN - 40),
    dir: k("dir") < 0.5 ? 1 : -1,
    speed: 1.05 + k("v") * 0.5,
    d0: k("d0") * 10,
    h,
    pace: 0.92 + k("pace") * 0.16,
    top: pick(TOPS, `nw${i}t`),
    bottom: pick(BOTTOMS, `nw${i}b`),
    skin: pick(SKINS, `nw${i}s`),
    skirt: woman && k("sk") < 0.55 ? pick(["#1d1f25", "#5a1f28", "#2c5aa0", "#d2691e"], `nw${i}sk`) : undefined,
    scarf: woman && k("sc") < 0.4 ? pick(SCARVES, `nw${i}sc`) : undefined,
    umbrella: k("u") < 0.35 ? pick(UMBRELLAS, `nw${i}u`) : undefined,
    backpack: k("bp") < 0.2 ? pick(["#2a7a3c", "#1d1d22", "#3a3d46", "#7a2a2a"], `nw${i}bp`) : undefined,
    bag: k("bg") < 0.25 ? pick(["#3a2a20", "#111", "#8a5a3a"], `nw${i}bg`) : undefined,
    tie: !woman && k("tie") < 0.15,
    headDown: k("hd") * 0.25,
  };
});

const LANE_X = [-(MED + 1.8), -(MED + 5.4), MED + 1.8, MED + 5.4];
const LANE_V = [-9, -6, 9, 6];
type Vehicle = { kind: "matatu" | "car" | "taxi" | "boda"; lane: number; z0: number; speed: number; seed: string; color: string };
const VEHICLES: Vehicle[] = LANE_X.flatMap((_, li) =>
  Array.from({ length: 6 }, (_, j) => {
    const k = (s: string) => r(`veh${li}-${j}-${s}`);
    const kerbLane = li % 2 === 1;
    const u = k("kind");
    const kind: Vehicle["kind"] = kerbLane
      ? u < 0.5 ? "matatu" : u < 0.7 ? "boda" : u < 0.85 ? "taxi" : "car"
      : u < 0.15 ? "matatu" : u < 0.35 ? "boda" : u < 0.55 ? "taxi" : "car";
    return {
      kind,
      lane: li,
      z0: Z_MIN + (j / 6) * (LEN + 60) + k("jit") * 8,
      speed: LANE_V[li],
      seed: `veh${li}-${j}`,
      color: pick(["#e9e6df", "#2b2f36", "#8a8d93", "#5a1f28", "#1f2b44", "#c9c4b8"], `veh${li}-${j}-c`),
    };
  }),
);

/* ---------------- the set ---------------- */

// Vendors along both sidewalks. Static positions; only the maize roasters
// animate (smoke), so they are drawn with the moving set.
type Vendor = { kind: "kiosk" | "cart" | "maize" | "mboga" | "mitumba" | "shine" | "news"; s: 1 | -1; i: number; z: number; x: number; mutura: boolean };
const VENDORS: Vendor[] = ([-1, 1] as const).flatMap((s) =>
  Array.from({ length: 11 }, (_, i): Vendor | null => {
    const z = Z_MAX - 12 - i * 22 - r(`kz${s}${i}`) * 8;
    const k = r(`kind${s}${i}`);
    const atWall = s * (FACADE - 1.0);
    const atKerb = s * (KERB + 1.35);
    if (k < 0.2) return { kind: "kiosk", s, i, z, x: atWall, mutura: false };
    if (k < 0.47 && clearOfBob(s, z)) return null;
    if (k < 0.34) return { kind: "cart", s, i, z, x: atKerb, mutura: false };
    if (k < 0.47) return { kind: "maize", s, i, z, x: atKerb, mutura: k > 0.41 };
    if (k < 0.62) return { kind: "mboga", s, i, z, x: atWall, mutura: false };
    if (k < 0.74) return { kind: "mitumba", s, i, z, x: atWall + s * 0.2, mutura: false };
    if (k < 0.86) return { kind: "shine", s, i, z, x: atWall, mutura: false };
    if (clearOfBob(s, z)) return null;
    return { kind: "news", s, i, z, x: atKerb, mutura: false };
  }).filter((v): v is Vendor => v !== null),
);
const face = (s: number): Vec3 => [0, s > 0 ? -Math.PI / 2 : Math.PI / 2, 0];

/** Everything on the street that never moves. Memoised: React skips it every
 *  frame, and <Batched once> folds it into a few hundred instanced draws. */
const StreetStatic: React.FC = memo(() => {
  const paverMap = useMemo(() => paverTexture([WALK / 2, LEN / 2]), []);
  return (
    <>
      {/* road: two wet carriageways */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, ZC]} receiveShadow>
        <planeGeometry args={[KERB * 2, LEN]} />
        <meshStandardMaterial color="#2e3034" roughness={0.16} metalness={0.2} />
      </mesh>
      {[-1, 1].flatMap((s) =>
        Array.from({ length: Math.floor(LEN / 7) }, (_, i) => (
          <mesh key={`${s}-${i}`} position={[s * (MED + ROAD / 2), 0.004, Z_MAX - i * 7]} rotation={[-Math.PI / 2, 0, 0]}>
            <planeGeometry args={[0.13, 3]} />
            <meshStandardMaterial color="#d8d4c8" roughness={0.5} />
          </mesh>
        )),
      )}
      {/* zebra crossing */}
      {Array.from({ length: 12 }, (_, i) => (
        <mesh key={`zb${i}`} position={[-KERB + 0.7 + i * 1.45, 0.005, -46]} rotation={[-Math.PI / 2, 0, 0]}>
          <planeGeometry args={[0.7, 3.2]} />
          <meshStandardMaterial color="#e6e2d8" roughness={0.5} />
        </mesh>
      ))}

      {/* median: raised, grass, palms, tall white lights */}
      <mesh position={[0, 0.12, ZC]} receiveShadow>
        <boxGeometry args={[MED * 2, 0.24, LEN]} />
        <meshStandardMaterial color="#3f5232" roughness={1} />
      </mesh>
      {[-1, 1].map((s) => (
        <Kerb key={`mk${s}`} length={LEN} position={[s * (MED - 0.05), 0, ZC]} />
      ))}
      {Array.from({ length: Math.floor(LEN / 13) }, (_, i) => {
        const z = Z_MAX - 6 - i * 13;
        return i % 2 === 0 ? (
          <Palm key={`p${i}`} seed={`palm${i}`} h={8 + r(`ph${i}`) * 4} position={[0, 0.24, z]} />
        ) : (
          <MedianLight key={`ml${i}`} position={[0, 0.24, z]} />
        );
      })}

      {/* sidewalks: brick pavers, painted kerbs, bollards, trees, stalls */}
      {[-1, 1].map((s) => (
        <group key={`sw${s}`}>
          <mesh position={[s * (KERB + WALK / 2), 0.1, ZC]} receiveShadow>
            <boxGeometry args={[WALK, 0.2, LEN]} />
            <meshStandardMaterial map={paverMap} roughness={0.32} metalness={0.05} />
          </mesh>
          <Kerb length={LEN} position={[s * (KERB + 0.05), 0, ZC]} />
          {Array.from({ length: Math.floor(LEN / 3.2) }, (_, i) => {
            const z = Z_MAX - 1 - i * 3.2;
            return r(`bol${s}${i}`) < 0.7 && !clearOfBob(s, z) ? <Bollard key={i} position={[s * (KERB + 0.4), 0.2, z]} /> : null;
          })}
          {Array.from({ length: Math.floor(LEN / 22) }, (_, i) => {
            const z = Z_MAX - 9 - i * 22 + (s > 0 ? 7 : 0);
            const k = r(`tree${s}${i}`);
            if (clearOfBob(s, z)) return null;
            if (k < 0.35) return <Pine key={i} seed={`pine${s}${i}`} h={12 + k * 10} position={[s * (KERB + 1.0), 0.2, z]} />;
            if (k < 0.85)
              return (
                <LeafyTree key={i} seed={`leafy${s}${i}`} h={6.5 + k * 3} bloom={k > 0.7 ? "#7d5aa8" : undefined} position={[s * (KERB + 1.0), 0.2, z]} />
              );
            return null;
          })}
          {Array.from({ length: 6 }, (_, i) => {
            const z = Z_MAX - 30 - i * 38 - r(`stz${s}${i}`) * 10;
            return <Stall key={`st${i}`} seed={`stall${s}${i}`} position={[s * (FACADE - 1.1), 0.2, z]} rotation={face(s)} />;
          })}
        </group>
      ))}
      {VENDORS.map(({ kind, s, i, z, x }) => {
        const key = `v${s}${i}`;
        const at = { position: [x, 0.2, z] as Vec3, rotation: face(s) };
        if (kind === "kiosk") return <MpesaKiosk key={key} seed={`kiosk${s}${i}`} {...at} />;
        if (kind === "cart") return <SmokieCart key={key} seed={`cart${s}${i}`} {...at} />;
        if (kind === "mboga") return <MamaMboga key={key} seed={`mboga${s}${i}`} {...at} />;
        if (kind === "mitumba") return <MitumbaRack key={key} seed={`mitumba${s}${i}`} {...at} />;
        if (kind === "shine") return <ShoeShine key={key} seed={`shine${s}${i}`} {...at} />;
        if (kind === "news") return <NewsStand key={key} seed={`news${s}${i}`} {...at} />;
        return null;
      })}

      {/* buildings + shopfronts */}
      {BUILDINGS.map((b, i) => (
        <group key={i}>
          <Building position={b.pos} size={b.size} seed={b.seed} base={b.base} style={b.style} accent={b.accent} litRatio={0.18} glow={0.55} />
          {b.shops && (
            <ShopRow
              seed={`shop${i}`}
              length={b.w}
              position={[b.side * FACADE, 0.2, b.side < 0 ? b.zTop - b.w : b.zTop]}
              rotation={[0, b.side > 0 ? Math.PI : 0, 0]}
            />
          )}
        </group>
      ))}

      {/* skyline down the avenue */}
      <RoundTower position={[-34, 0, -250]} />
      <Building position={[30, 0, -235]} size={[22, 80, 22]} seed="n1" base="#5f7f8a" style="glass" glow={0.4} />
      <Building position={[-70, 0, -220]} size={[26, 55, 22]} seed="n2" base="#8c8a86" style="brise" glow={0.4} />

      <Gantry span={ROAD} position={[-KERB, 0, -44]} red />
      <Gantry span={ROAD} position={[MED, 0, -49]} red={false} />
    </>
  );
});

export const StreetSet: React.FC<{
  t: number;
  giants?: number;
  giantsZ?: number;
  rain?: boolean;
  rainCenter?: Vec3;
  /** Camera z (looking -z): crowd beyond ~160 m ahead or 30 m behind is skipped. */
  viewZ?: number;
  /** "still": sky, lights and everything fixed; "moving": traffic, crowd,
   *  rain (for motion-blur samples); "all" (default): both. */
  part?: "all" | "still" | "moving";
}> = ({ t, giants = 0, giantsZ = -14, rain = true, rainCenter = [0, 6, 0], viewZ, part = "all" }) => {
  // Far cut sits deep in the fog so walkers never visibly pop in.
  const near = (z: number) => viewZ === undefined || (z < viewZ + 30 && z > viewZ - 160);
  const still = part !== "moving";
  const moving = part !== "still";
  return (
    <>
      {still && <StreetStill />}
      {moving && (
        <StreetMoving t={t} giants={giants} giantsZ={giantsZ} rain={rain} rainCenter={rainCenter} near={near} />
      )}
    </>
  );
};

const StreetStill: React.FC = memo(() => (
  <>
    <color attach="background" args={[SKY]} />
    <fog attach="fog" args={[SKY, 30, 330]} />
    <hemisphereLight args={["#dfe3ea", "#4a453f", 1.7]} />
    <directionalLight
      position={[-30, 60, 25]}
      intensity={0.9}
      color="#eef1f5"
      castShadow
      shadow-mapSize={[2048, 2048]}
      shadow-camera-left={-22}
      shadow-camera-right={22}
      shadow-camera-top={30}
      shadow-camera-bottom={-30}
      shadow-camera-far={160}
      shadow-bias={-0.0005}
      shadow-radius={6}
    />

    <Batched once>
      <StreetStatic />
    </Batched>
  </>
));

const VehicleBody: React.FC<{ v: Vehicle }> = memo(({ v }) => {
  if (v.kind === "matatu") return <Matatu seed={v.seed} />;
  if (v.kind === "boda") return <Boda seed={v.seed} />;
  return <Car color={v.kind === "taxi" ? "#f0c419" : v.color} taxi={v.kind === "taxi"} />;
});

const StreetMoving: React.FC<{ t: number; giants: number; giantsZ: number; rain: boolean; rainCenter: Vec3; near: (z: number) => boolean }> = ({
  t,
  giants,
  giantsZ,
  rain,
  rainCenter,
  near,
}) => (
  <>
    <Batched>
      {VENDORS.filter((v) => v.kind === "maize").map(({ s, i, z, x, mutura }) => (
        <MaizeRoaster key={`m${s}${i}`} seed={`maize${s}${i}`} t={t} mutura={mutura} position={[x, 0.2, z]} rotation={face(s)} />
      ))}

      {/* a mkokoteni pushed along the kerb lane on each side */}
      {[-1, 1].map((s) => (
        <Mkokoteni
          key={`mk${s}`}
          seed={`mk${s}`}
          walk={t * 0.9}
          position={[s * (KERB - 1.0), 0, wrap(-20 * s - s * 0.9 * t, Z_MIN + 10, Z_MAX - 10)]}
          rotation={[0, s > 0 ? Math.PI : 0, 0]}
        />
      ))}

      {/* traffic: few enough to always draw, so nothing pops at a cull line.
          Bodies are memoised; only the wrapping group moves each frame. */}
      {VEHICLES.map((v, i) => {
        const z = wrap(v.z0 + v.speed * t, Z_MIN - 30, Z_MAX + 30);
        const x = LANE_X[v.lane] + (v.kind === "boda" ? 0.9 : 0);
        return (
          <group key={i} position={[x, 0, z]} rotation-y={v.speed < 0 ? Math.PI : 0}>
            <VehicleBody v={v} />
          </group>
        );
      })}
    </Batched>

    {/* people: posed in plain JS straight into shared instanced meshes */}
    <Crowd
      people={CROWD.flatMap(({ x, z0, dir, speed, d0, ...look }) => {
        const z = wrap(z0 + dir * speed * t, Z_MIN + 10, Z_MAX - 10);
        if (!near(z)) return [];
        return [{ ...look, position: [x, 0.2, z] as Vec3, rotation: [0, dir > 0 ? 0 : Math.PI, 0] as Vec3, walk: d0 + speed * t }];
      })}
    />

    {giants > 0 &&
      [
        { x: 1.0, h: 24, turn: 0.25, dz: 0 },
        { x: 6.8, h: 27, turn: 0, dz: -5 },
        { x: 13.0, h: 23, turn: -0.3, dz: 2 },
      ].map((g, i) => (
        <Person
          key={`g${i}`}
          position={[g.x, 0, giantsZ + g.dz]}
          h={g.h * (0.85 + 0.15 * giants)}
          color="#24262f"
          halo={0.9 * giants}
          rotation={[0, g.turn, 0]}
          headDown={0.35}
        />
      ))}
    {giants > 0 && <directionalLight position={[5, 40, giantsZ - 40]} intensity={1.2 * giants} color="#ffffff" />}

    {rain && <Rain t={t} center={rainCenter} size={[24, 14, 30]} count={3200} opacity={0.32} />}
  </>
);

/* ---------------- preview ---------------- */

type BobAt = { z: number; walk?: number; headPitch?: number; phone?: number; screen?: THREE.Texture };
export type StreetAngle = Angle & {
  giants?: number;
  /** Bob's own thoughts swell above his head over the shot */
  thoughts?: ThoughtKind[];
  bob: (local: number, k: number) => BobAt;
};

const SPEED = 1.3;
const walkFrom = (z0: number) => (local: number) => ({ z: z0 - local * SPEED, walk: local * SPEED, headPitch: 0.22 });
/** distance Bob covers in an angle of `dur` seconds (tracking cameras move with him) */
const D = (dur: number) => dur * SPEED;

const smooth = (v: number) => {
  const k = clamp01(v);
  return k * k * (3 - 2 * k);
};

// Shot 6 "Quit": he walks toward camera, slows to a stop, the phone buzzes and he lifts it.
const QUIT_Z0 = 9;
const QUIT_STOP = 1.8; // s, standing still from here
const quitDist = (local: number) => {
  const a = Math.min(local, 1.2);
  const b = Math.min(Math.max(local - 1.2, 0), QUIT_STOP - 1.2);
  return SPEED * (a + b - (b * b) / (2 * (QUIT_STOP - 1.2)));
};
const QUIT_ZS = QUIT_Z0 - quitDist(QUIT_STOP);

export const STREET_ANGLES: StreetAngle[] = [
  {
    label: "Shot 1 · The gray city · wide, slow drift right",
    dur: 4,
    mood: 0,
    from: { p: [-4, 9.5, 31], l: [4, 4, -30], fov: 64 },
    to: { p: [3, 7.8, 24], l: [8, 3.6, -30], fov: 62 },
    bob: walkFrom(14),
  },
  {
    label: "Shot 2 · Glances · tracking with Bob, his thoughts swell above him",
    move: "track",
    dur: 7,
    thoughts: ["eye", "giants", "scribble", "tie", "leaf"],
    mood: 0,
    from: { p: [BOB_X - 1.1, 1.55, 2 - 3.1], l: [BOB_X + 0.1, 1.4, 2], fov: 50 },
    to: { p: [BOB_X - 1.1, 1.75, 2 - D(7) - 3.2], l: [BOB_X + 0.1, 1.75, 2 - D(7)], fov: 56 },
    bob: walkFrom(2),
  },
  {
    label: "Shot 3 · Whispers · over the shoulder",
    move: "track",
    dur: 4.5,
    mood: 0,
    from: { p: [BOB_X + 0.65, 1.95, 2 + 2.0], l: [BOB_X - 0.6, 1.45, 2 - 10], fov: 48 },
    to: { p: [BOB_X + 0.6, 1.95, 2 - D(4.5) + 1.6], l: [BOB_X - 0.6, 1.45, 2 - D(4.5) - 10], fov: 48 },
    bob: walkFrom(2),
  },
  {
    label: "Shot 4 · The giants · low angle, slow push up",
    dur: 4,
    mood: 0,
    giants: 1,
    from: { p: [BOB_X + 0.5, 0.5, -1.2], l: [BOB_X - 2.2, 6, -16], fov: 72 },
    to: { p: [BOB_X + 0.4, 0.62, -1.9], l: [BOB_X - 2.2, 11, -16], fov: 72 },
    bob: () => ({ z: -4.2, headPitch: -0.55 }),
  },
  {
    label: "Shot 6 · Quit · he stops, lifts his phone; push in over his shoulder",
    dur: 4.5,
    mood: 0,
    move: "motivated",
    delay: 0.42,
    from: { p: [BOB_X - 0.8, 1.6, QUIT_ZS - 2.8], l: [BOB_X, 1.3, QUIT_ZS], fov: 50 },
    to: { p: [BOB_X - 0.58, 2.05, QUIT_ZS - 0.02], l: [BOB_X - 0.04, 1.4, QUIT_ZS - 0.38], fov: 36 },
    bob: (local, k) => {
      const ph = smooth((local - 1.3) / 0.9);
      return {
        z: QUIT_Z0 - quitDist(local),
        walk: local < QUIT_STOP ? quitDist(local) : undefined,
        headPitch: 0.22 + 0.3 * ph,
        phone: ph,
        screen: quitScreen(k, local > 0.9 ? 1 : 0),
      };
    },
  },
];

export const StreetPreview: React.FC<SetPreviewProps & { angles?: StreetAngle[] }> = (props) => {
  const angles = props.angles ?? STREET_ANGLES;
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { angle, cam, mood, t } = angleAt(angles, frame, fps);
  return (
    <SetFrame
      title="THE GRAY CITY"
      cam={cam}
      mood={mood}
      t={t}
      label={angle.label}
      background={SKY}
      props={props}
      still={<StreetSet t={0} part="still" />}
      moving={(offset) => {
        // same angle, `offset` frames later: camera, traffic, crowd, rain and Bob
        const m = angleAt(angles, frame, fps, offset);
        const b = m.angle.bob(m.local, m.k);
        return {
          cam: m.cam,
          node: (
            <>
              <StreetSet
                part="moving"
                t={m.t}
                giants={m.angle.giants ?? 0}
                giantsZ={-22}
                viewZ={m.cam.p[2]}
                rainCenter={[m.cam.p[0], 6, m.cam.p[2] - 10]}
              />
              <Bob
                mood={clamp01(m.mood)}
                t={m.t}
                position={[BOB_X, 0.2, b.z]}
                rotation={[0, Math.PI, 0]}
                walk={b.walk}
                headPitch={b.headPitch}
                hat="fedora"
                fist={!b.phone}
                phone={b.phone}
                phoneScreen={b.screen}
              />
              {m.angle.thoughts && <Thoughts head={[BOB_X, 0.2 + 1.9, b.z]} k={m.k} t={m.t} kinds={m.angle.thoughts} />}
            </>
          ),
        };
      }}
    />
  );
};
