import { MeshReflectorMaterial, RoundedBox } from "@react-three/drei";
import { Bob, type BobProps } from "../characters/bob/Bob";
import { AimedSpot, Building, LightPool, lerp, mixHex, type Vec3 } from "./kit";
import { PlasticChair, kitengeTexture, laceTexture, textTexture, tileTexture } from "./nairobi";
import { SetFrame, angleAt, keyCam, type Angle, type Cam, type CamKey, type SetPreviewProps } from "./preview";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { Thoughts, kippyScreen, pageTexture, type ThoughtKind } from "./screens";
import { Particles, type Puff } from "./smoke";
import { useMemo } from "react";
import { FlatDoor, PendantBulb, UnderDoor, WallSwitch } from "./flat";
import { Person } from "./people";

// Shots 8-27 — Bob's flat, 6B. Room x in [-3, 3], z in [-2.5, 2.5], 2.7 m
// tall. Window on the back wall (city outside), couch on the left, drawer
// table beside it, mirror on the right wall. Front door in the front wall at
// x = -2.1 with its locks, the switch beside it, and one bare bulb hanging
// from the ceiling: no lamps. `mood` 0 -> 1 takes it from dark, gray and
// cold to warm bulb-lit paint.

const RW = 3;
const RD = 2.5;
const RH = 2.7;
const WIN = { x0: 0.4, x1: 2.4, y0: 0.85, y1: 2.35 };
/** Front door opening (front wall, z = RD). */
const DOOR = { x: -2.1, w: 0.98, h: 2.16 };
const SWITCH: Vec3 = [-1.3, 1.35, RD];
const BULB: Vec3 = [-0.6, RH, -0.5];

const Box: React.FC<{ pos: Vec3; size: Vec3; color: string; rough?: number; metal?: number; shadow?: boolean; rot?: Vec3 }> = ({
  pos,
  size,
  color,
  rough = 0.9,
  metal = 0,
  shadow = true,
  rot,
}) => (
  <mesh position={pos} rotation={rot} castShadow={shadow} receiveShadow>
    <boxGeometry args={size} />
    <meshStandardMaterial color={color} roughness={rough} metalness={metal} />
  </mesh>
);

const Soft: React.FC<{ pos: Vec3; size: Vec3; color: string; r?: number }> = ({ pos, size, color, r = 0.07 }) => (
  <RoundedBox args={size} radius={r} smoothness={4} position={pos} castShadow receiveShadow>
    <meshStandardMaterial color={color} roughness={0.95} />
  </RoundedBox>
);

/** The giants outside the window, standing in the streets below; `giants` 1 = towering, 0 = gone (people size). */
const GIANTS = [
  { x: -4, z: -30, h: 40, turn: 0.3 },
  { x: 5, z: -36, h: 46, turn: 0 },
  { x: 14, z: -28, h: 38, turn: -0.35 },
];

const Outside: React.FC<{ mood: number; lit: number; giants: number }> = ({ mood, lit, giants }) => {
  const glow = lerp(0.7, 1.7, mood) * lit;
  const base = mixHex("#1a1a20", mixHex("#5b606b", "#3a2c40", mood), lerp(0.25, 1, lit));
  return (
    <>
      <mesh position={[4, 10, -95]}>
        <planeGeometry args={[260, 120]} />
        <meshBasicMaterial color={mixHex("#0c0b10", mixHex("#69738a", "#2c1f3f", mood), lerp(0.15, 1, lit))} fog={false} />
      </mesh>
      {giants > 0.01 &&
        GIANTS.map((g, i) => (
          // shrinking to people size: they sink into the street as they shrink
          <Person key={i} position={[g.x, -12, g.z]} h={Math.max(1.8, g.h * giants)} color="#24262f" halo={0.9 * giants} rotation={[0, g.turn, 0]} headDown={0.45} />
        ))}
      {giants > 0.01 && <directionalLight position={[5, 40, -70]} intensity={1.2 * giants} color="#ffffff" />}
      {[
        [-6, -24, 9, 26, 10, "f0"],
        [5, -30, 12, 34, 12, "f1"],
        [16, -26, 8, 20, 10, "f2"],
        [-14, -40, 14, 44, 12, "f3"],
        [10, -50, 16, 52, 14, "f0"],
        [26, -44, 12, 30, 12, "f1"],
        [-2, -62, 18, 60, 16, "f2"],
      ].map(([x, z, w, h, d, seed], i) => (
        <Building
          key={i}
          position={[x as number, -12, z as number]}
          size={[w as number, h as number, d as number]}
          seed={seed as string}
          base={base}
          litRatio={0.34}
          glow={glow}
        />
      ))}
    </>
  );
};

export type RoomProps = {
  locks?: number;
  feet?: number;
  /** 0..1 door rattle from a knock */
  knock?: number;
  /** Where the stash box is: under the couch, in his hand, on the table shut, or open with the kit laid out. */
  stash?: "under" | "hand" | "table" | "open";
  /** 0..1 how far the box has slid out from under the couch */
  slide?: number;
  /** 0..1 lid of the box on the table */
  lid?: number;
  grinderOnTable?: boolean;
  bookOnTable?: boolean;
  /** joint resting on the ashtray */
  jointInAshtray?: boolean;
  /** 1 = city lit, 0 = the window goes dark */
  outside?: number;
  giants?: number;
};

export const LivingRoomSet: React.FC<{ t: number; mood: number; light: number } & RoomProps> = ({
  mood,
  light,
  locks = 0,
  feet = 0,
  knock = 0,
  stash = "open",
  slide = 0,
  lid = 1,
  grinderOnTable = true,
  bookOnTable = true,
  jointInAshtray = false,
  outside = 1,
  giants = 0,
}) => {
  const tiles = useMemo(() => tileTexture([3, 2.5]), []);
  const curtain = useMemo(() => kitengeTexture("curtain", [1, 2.5]), []);
  const lace = laceTexture();
  const wall = mixHex("#868a7e", "#9a5a4c", mood); // Kenyan flat: pale green paint -> bulb-warm
  const couch = mixHex("#7c706b", "#b5523b", mood);
  const wood = mixHex("#6a5443", "#7a4a34", mood);
  const cityLight = lerp(1.6, 0.6, mood) * lerp(0.15, 1, outside);
  const bulbI = lerp(6, 12, mood);
  return (
    <>
      <color attach="background" args={[mixHex("#69738a", "#2c1f3f", mood)]} />
      <fog attach="fog" args={[mixHex("#69738a", "#2c1f3f", mood), 20, 110]} />
      <hemisphereLight args={[mixHex("#8d96a8", "#d89a6a", mood), "#1d1820", lerp(0.35, 0.45, mood)]} />
      {/* cold city light through the window */}
      <AimedSpot
        position={[3.4, 4.2, -8]}
        aim={[0.6, 0, 0.6]}
        angle={0.32}
        penumbra={0.4}
        intensity={cityLight * 120}
        distance={30}
        decay={1.2}
        color="#9fb0d0"
        castShadow
        shadow-mapSize={[1024, 1024]}
        shadow-bias={-0.0004}
      />
      {/* the bulb hanging from the ceiling, on the wall switch */}
      <PendantBulb position={BULB} on={light} intensity={bulbI} drop={0.55} color="#ffbf78" />
      {light > 0.01 && <LightPool position={[BULB[0], RH - 0.01, BULB[2]]} rotation={[Math.PI / 2, 0, 0]} size={[2.2, 2.2]} color="#ffbf78" opacity={0.3 * light} />}

      {/* shell */}
      <mesh position={[0, -0.05, 0]} receiveShadow>
        <boxGeometry args={[RW * 2, 0.1, RD * 2]} />
        <meshStandardMaterial map={tiles} color={mixHex("#d8d4cc", "#f0c8a8", mood)} roughness={0.35} />
      </mesh>
      <Box pos={[0, RH + 0.05, 0]} size={[RW * 2, 0.1, RD * 2]} color={mixHex("#6d6a66", "#5e3c44", mood)} />
      <Box pos={[-RW - 0.05, RH / 2, 0]} size={[0.1, RH, RD * 2]} color={wall} />
      <Box pos={[RW + 0.05, RH / 2, 0]} size={[0.1, RH, RD * 2]} color={wall} />
      {/* front wall around the door opening */}
      <Box pos={[(-RW + DOOR.x - DOOR.w / 2) / 2, RH / 2, RD + 0.05]} size={[DOOR.x - DOOR.w / 2 + RW, RH, 0.1]} color={wall} />
      <Box pos={[(RW + DOOR.x + DOOR.w / 2) / 2, RH / 2, RD + 0.05]} size={[RW - DOOR.x - DOOR.w / 2, RH, 0.1]} color={wall} />
      <Box pos={[DOOR.x, (DOOR.h + RH) / 2, RD + 0.05]} size={[DOOR.w, RH - DOOR.h, 0.1]} color={wall} />
      {/* architrave */}
      {[-1, 1].map((sx) => (
        <Box key={sx} pos={[DOOR.x + sx * (DOOR.w / 2 + 0.04), DOOR.h / 2 + 0.02, RD - 0.015]} size={[0.08, DOOR.h + 0.04, 0.03]} color="#e0d6c2" />
      ))}
      <Box pos={[DOOR.x, DOOR.h + 0.04, RD - 0.015]} size={[DOOR.w + 0.16, 0.08, 0.03]} color="#e0d6c2" />
      {/* the flat's door from inside, its locks, and the landing light under it */}
      <FlatDoor position={[DOOR.x, 0, RD + 0.008 * knock]} rotation={[0, Math.PI, 0]} locks={locks} />
      <UnderDoor position={[DOOR.x, 0, RD]} rotation={[0, Math.PI, 0]} feet={feet} />
      <WallSwitch position={SWITCH} rotation={[0, Math.PI, 0]} on={light > 0.01 ? 1 : 0} />
      {/* doormat inside */}
      <Box pos={[DOOR.x, 0.006, RD - 0.4]} size={[0.8, 0.012, 0.5]} color={mixHex("#4a4038", "#6a4030", mood)} rough={1} shadow={false} />
      {/* back wall around the window */}
      <Box pos={[(-RW + WIN.x0) / 2, RH / 2, -RD - 0.05]} size={[WIN.x0 + RW, RH, 0.1]} color={wall} />
      <Box pos={[(WIN.x1 + RW) / 2, RH / 2, -RD - 0.05]} size={[RW - WIN.x1, RH, 0.1]} color={wall} />
      <Box pos={[(WIN.x0 + WIN.x1) / 2, WIN.y0 / 2, -RD - 0.05]} size={[WIN.x1 - WIN.x0, WIN.y0, 0.1]} color={wall} />
      <Box pos={[(WIN.x0 + WIN.x1) / 2, (WIN.y1 + RH) / 2, -RD - 0.05]} size={[WIN.x1 - WIN.x0, RH - WIN.y1, 0.1]} color={wall} />
      {/* window frame + mullions + sill */}
      {[
        [(WIN.x0 + WIN.x1) / 2, WIN.y0, WIN.x1 - WIN.x0 + 0.1, 0.06],
        [(WIN.x0 + WIN.x1) / 2, WIN.y1, WIN.x1 - WIN.x0 + 0.1, 0.06],
        [(WIN.x0 + WIN.x1) / 2, (WIN.y0 + WIN.y1) / 2, WIN.x1 - WIN.x0, 0.04],
      ].map(([x, y, w, h], i) => (
        <Box key={i} pos={[x, y, -RD - 0.02]} size={[w, h, 0.08]} color="#d9d2c4" />
      ))}
      {[WIN.x0, (WIN.x0 + WIN.x1) / 2, WIN.x1].map((x) => (
        <Box key={x} pos={[x, (WIN.y0 + WIN.y1) / 2, -RD - 0.02]} size={[0.05, WIN.y1 - WIN.y0, 0.08]} color="#d9d2c4" />
      ))}
      <Box pos={[(WIN.x0 + WIN.x1) / 2, WIN.y0 - 0.04, -RD + 0.06]} size={[WIN.x1 - WIN.x0 + 0.2, 0.04, 0.2]} color="#d9d2c4" />
      <Outside mood={mood} lit={outside} giants={giants} />
      {/* burglar-proof grille */}
      {Array.from({ length: 12 }, (_, i) => (
        <Box key={`gv${i}`} pos={[WIN.x0 + 0.08 + i * 0.167, (WIN.y0 + WIN.y1) / 2, -RD + 0.05]} size={[0.018, WIN.y1 - WIN.y0, 0.018]} color="#2b2b2e" rough={0.5} metal={0.6} />
      ))}
      {[0.28, 0.75, 1.22].map((y) => (
        <Box key={`gh${y}`} pos={[(WIN.x0 + WIN.x1) / 2, WIN.y0 + y, -RD + 0.05]} size={[WIN.x1 - WIN.x0, 0.025, 0.02]} color="#2b2b2e" rough={0.5} metal={0.6} />
      ))}
      {/* kitenge curtains, pulled to the sides */}
      {[WIN.x0 - 0.3, WIN.x1 + 0.3].map((cx) => (
        <group key={cx} position={[cx, 1.45, -RD + 0.14]}>
          {Array.from({ length: 5 }, (_, i) => (
            <mesh key={i} position={[-0.22 + i * 0.11, 0, (i % 2) * 0.04]} rotation={[0, (i % 2 ? 0.5 : -0.5), 0]} castShadow receiveShadow>
              <planeGeometry args={[0.13, 2.3]} />
              <meshStandardMaterial map={curtain} side={2} roughness={0.95} />
            </mesh>
          ))}
        </group>
      ))}
      <Box pos={[(WIN.x0 + WIN.x1) / 2, 2.62, -RD + 0.14]} size={[WIN.x1 - WIN.x0 + 1.3, 0.03, 0.03]} color="#b8a46a" metal={0.6} rough={0.4} />

      {/* rug */}
      <mesh position={[-1.3, 0.004, -0.9]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[2.6, 1.9]} />
        <meshStandardMaterial color={mixHex("#5d4a48", "#8a3b32", mood)} roughness={1} />
      </mesh>

      {/* Kenyan wooden sofa, cushions, crocheted doilies on the back and arms */}
      <group position={[-1.4, 0, -1.98]}>
        <Box pos={[0, 0.2, 0.05]} size={[2.2, 0.12, 0.85]} color={wood} rough={0.5} />
        {[-1, 1].flatMap((sx) => [-1, 1].map((sz) => <Box key={`l${sx}${sz}`} pos={[sx * 1.05, 0.1, 0.05 + sz * 0.38]} size={[0.07, 0.2, 0.07]} color={wood} rough={0.5} />))}
        <Box pos={[0, 0.65, -0.36]} size={[2.2, 0.8, 0.08]} color={wood} rough={0.5} />
        {[-1, 1].map((sx) => (
          <group key={sx}>
            <Box pos={[sx * 1.12, 0.45, 0.05]} size={[0.1, 0.5, 0.85]} color={wood} rough={0.5} />
            <Box pos={[sx * 1.12, 0.72, 0.05]} size={[0.16, 0.05, 0.9]} color={wood} rough={0.45} />
          </group>
        ))}
        {[-0.53, 0.53].map((x) => (
          <group key={x}>
            <Soft pos={[x, 0.36, 0.08]} size={[1.0, 0.2, 0.75]} color={couch} r={0.06} />
            <Soft pos={[x, 0.68, -0.24]} size={[1.0, 0.52, 0.18]} color={couch} r={0.06} />
            <mesh position={[x, 0.88, -0.14]} rotation={[-0.2, 0, 0]}>
              <planeGeometry args={[0.55, 0.34]} />
              <meshStandardMaterial map={lace} transparent alphaTest={0.3} side={2} color="#ffffff" roughness={0.9} />
            </mesh>
          </group>
        ))}
        {[-1, 1].map((sx) => (
          <mesh key={`d${sx}`} position={[sx * 1.12, 0.752, 0.15]} rotation={[-Math.PI / 2, 0, 0]}>
            <planeGeometry args={[0.24, 0.4]} />
            <meshStandardMaterial map={lace} transparent alphaTest={0.3} color="#ffffff" roughness={0.9} />
          </mesh>
        ))}
      </group>

      {/* the stash box hidden under the couch, beside his right knee; slides out to his hand */}
      {stash === "under" && (
        <group position={[-0.8, 0.04, -1.85 + 0.42 * slide]}>
          <Box pos={[0, 0, 0]} size={[0.2, 0.07, 0.13]} color="#5a3a24" rough={0.7} />
          <Box pos={[0, 0.037, 0]} size={[0.204, 0.008, 0.134]} color="#6a4630" rough={0.6} />
        </group>
      )}

      {/* side table with drawer */}
      <group position={[0.05, 0, -2.08]}>
        <Box pos={[0, 0.28, 0]} size={[0.48, 0.56, 0.44]} color={wood} rough={0.7} />
        <Box pos={[0, 0.42, 0.225]} size={[0.4, 0.14, 0.02]} color={mixHex("#5a4535", "#6a3c28", mood)} rough={0.7} />
        <Box pos={[0, 0.42, 0.245]} size={[0.08, 0.02, 0.02]} color="#b49a5a" metal={0.8} rough={0.3} />
        {/* radio on top */}
        <Box pos={[0, 0.63, 0.02]} size={[0.3, 0.14, 0.1]} color="#2a2a2e" rough={0.5} />
        <mesh position={[0.07, 0.63, 0.075]} rotation={[Math.PI / 2, 0, 0]}>
          <cylinderGeometry args={[0.04, 0.04, 0.005, 18]} />
          <meshStandardMaterial color="#555" roughness={0.6} />
        </mesh>
      </group>

      {/* coffee table + ritual props */}
      <group position={[-1.4, 0, -0.8]}>
        <Box pos={[0, 0.42, 0]} size={[1.15, 0.04, 0.6]} color={wood} rough={0.45} />
        {[-1, 1].flatMap((sx) => [-1, 1].map((sz) => <Box key={`${sx}${sz}`} pos={[sx * 0.52, 0.2, sz * 0.25]} size={[0.04, 0.4, 0.04]} color={wood} />))}
        {/* the stash box, out from under the couch: tin + grinder inside, papers and lighter laid out */}
        {(stash === "table" || stash === "open") && (
          <group position={[0.24, 0.475, 0.1]} rotation={[0, -0.25, 0]}>
            <Box pos={[0, 0, 0]} size={[0.2, 0.07, 0.13]} color="#5a3a24" rough={0.7} />
            <group position={[0, 0.035, -0.065]} rotation={[-1.9 * (stash === "open" ? lid : 0), 0, 0]}>
              <Box pos={[0, 0.004, 0.067]} size={[0.204, 0.008, 0.134]} color="#6a4630" rough={0.6} />
            </group>
            {stash === "open" && (
              <>
                <mesh position={[-0.05, 0.02, 0]} castShadow>
                  <cylinderGeometry args={[0.04, 0.04, 0.035, 24]} />
                  <meshStandardMaterial color="#b8bcc4" metalness={0.85} roughness={0.3} />
                </mesh>
                {grinderOnTable && (
                  <mesh position={[0.05, 0.025, 0]} castShadow>
                    <cylinderGeometry args={[0.035, 0.035, 0.055, 24]} />
                    <meshStandardMaterial color="#8f9299" metalness={0.8} roughness={0.35} />
                  </mesh>
                )}
              </>
            )}
          </group>
        )}
        {stash === "open" && lid > 0.6 && (
          <>
            {/* papers */}
            <Box pos={[-0.05, 0.444, -0.05]} size={[0.075, 0.006, 0.045]} color="#efe9df" rough={0.95} />
            {/* lighter */}
            <Box pos={[0.2, 0.476, -0.15]} size={[0.025, 0.07, 0.012]} color="#c94a3a" rough={0.4} />
          </>
        )}
        {/* sketchbook + pencil */}
        {bookOnTable && (
          <group position={[-0.32, 0.45, 0.02]} rotation={[0, 0.25, 0]}>
            <Box pos={[0, 0, 0]} size={[0.3, 0.018, 0.22]} color="#2a2430" rough={0.8} />
            <Box pos={[0, 0.01, 0]} size={[0.28, 0.004, 0.2]} color="#f4efe6" rough={1} shadow={false} />
            <Box pos={[0.05, 0.018, 0.12]} size={[0.16, 0.008, 0.008]} color="#e8b23a" rot={[0, 0.4, 0]} />
          </group>
        )}
        {/* chai: thermos flask, two cups on a lace doily */}
        <mesh position={[-0.42, 0.443, -0.15]} rotation={[-Math.PI / 2, 0, 0]}>
          <circleGeometry args={[0.16, 24]} />
          <meshStandardMaterial map={lace} transparent alphaTest={0.3} color="#ffffff" />
        </mesh>
        <mesh position={[-0.46, 0.6, -0.18]} castShadow>
          <cylinderGeometry args={[0.055, 0.06, 0.3, 18]} />
          <meshStandardMaterial color="#c8202a" roughness={0.35} metalness={0.2} />
        </mesh>
        <mesh position={[-0.46, 0.77, -0.18]} castShadow>
          <cylinderGeometry args={[0.035, 0.05, 0.05, 14]} />
          <meshStandardMaterial color="#e9e6df" roughness={0.4} />
        </mesh>
        {[-0.33, -0.27].map((x, i) => (
          <mesh key={x} position={[x + i * 0.04, 0.47, -0.08 - i * 0.08]} castShadow>
            <cylinderGeometry args={[0.035, 0.03, 0.07, 14]} />
            <meshStandardMaterial color="#f3efe6" roughness={0.3} />
          </mesh>
        ))}
        {/* ashtray */}
        <mesh position={[0.4, 0.45, -0.17]} castShadow>
          <cylinderGeometry args={[0.05, 0.045, 0.02, 20]} />
          <meshStandardMaterial color="#3d3a38" roughness={0.6} />
        </mesh>
        {jointInAshtray && (
          <group position={[0.4, 0.465, -0.17]} rotation={[0, 0.6, Math.PI / 2 - 0.12]}>
            <mesh>
              <cylinderGeometry args={[0.0045, 0.0065, 0.07, 10]} />
              <meshStandardMaterial color="#efe9df" roughness={0.9} />
            </mesh>
            <mesh position={[0, -0.036, 0]}>
              <sphereGeometry args={[0.005, 8, 6]} />
              <meshBasicMaterial color="#ff6a20" toneMapped={false} />
            </mesh>
          </group>
        )}
      </group>

      {/* wall clock + art + shelf + plant */}
      <group position={[-2.3, 2.05, -RD + 0.02]}>
        <mesh rotation={[Math.PI / 2, 0, 0]}>
          <cylinderGeometry args={[0.16, 0.16, 0.03, 32]} />
          <meshStandardMaterial color="#f1ece2" roughness={0.6} />
        </mesh>
        <Box pos={[0, 0.05, 0.02]} size={[0.012, 0.11, 0.005]} color="#222" shadow={false} />
        <Box pos={[0.04, 0, 0.02]} size={[0.08, 0.01, 0.005]} color="#222" shadow={false} />
      </group>
      {/* family photos */}
      {[[-1.75, 1.72, 0.32, 0.42], [-1.3, 1.8, 0.4, 0.3], [-0.85, 1.7, 0.28, 0.36]].map(([x, y, w, h], i) => (
        <group key={i}>
          <Box pos={[x, y, -RD + 0.02]} size={[w, h, 0.025]} color="#b8a46a" metal={0.5} rough={0.4} />
          <Box pos={[x, y, -RD + 0.035]} size={[w - 0.05, h - 0.05, 0.005]} color={mixHex("#8a8070", "#c9a070", mood)} shadow={false} />
          <mesh position={[x, y - h * 0.1, -RD + 0.04]}>
            <circleGeometry args={[Math.min(w, h) * 0.18, 16]} />
            <meshStandardMaterial color="#3a2a20" />
          </mesh>
        </group>
      ))}
      {/* wall calendar */}
      <mesh position={[-2.45, 1.3, -RD + 0.02]}>
        <planeGeometry args={[0.36, 0.52]} />
        <meshStandardMaterial map={textTexture(["2027", "JANUARY", "KARIBU NYUMBANI"], "#f2eee4", "#1e7a3c", 160, 230)} roughness={0.9} />
      </mesh>
      {/* wall unit: TV, glass display of cups and plates, drawers */}
      <group position={[-RW + 0.25, 0, 0.9]}>
        <Box pos={[0, 0.95, 0]} size={[0.45, 1.9, 1.9]} color={mixHex("#4a3426", "#5a3020", mood)} rough={0.45} />
        <Box pos={[0.2, 0.75, 0]} size={[0.06, 0.55, 1.75]} color="#1b1410" rough={0.5} />
        <mesh position={[0.26, 1.08, 0]} rotation={[0, Math.PI / 2, 0]}>
          <boxGeometry args={[1.0, 0.6, 0.06]} />
          <meshStandardMaterial color="#0b0c0e" roughness={0.2} metalness={0.4} />
        </mesh>
        <Box pos={[0.24, 1.6, 0]} size={[0.02, 0.5, 1.7]} color="#9aa7b0" rough={0.05} metal={0.3} />
        {Array.from({ length: 6 }, (_, j) => (
          <mesh key={j} position={[0.12, 1.45, -0.7 + j * 0.28]} castShadow>
            <cylinderGeometry args={[0.04, 0.035, 0.09, 12]} />
            <meshStandardMaterial color="#f3efe6" roughness={0.3} />
          </mesh>
        ))}
        {[-0.45, 0.45].map((z) => (
          <mesh key={z} position={[0.12, 1.72, z]} rotation={[0, Math.PI / 2, 0]}>
            <circleGeometry args={[0.12, 20]} />
            <meshStandardMaterial color="#e9e4d8" side={2} />
          </mesh>
        ))}
        {[-0.5, 0, 0.5].map((z) => (
          <Box key={z} pos={[0.23, 0.25, z]} size={[0.02, 0.32, 0.44]} color="#3a2a1e" rough={0.5} />
        ))}
      </group>
      <PlasticChair position={[2.1, 0, -0.55]} rotation={[0, -2.3, 0]} />
      <group position={[2.6, 0, -2.1]}>
        <mesh position={[0, 0.2, 0]} castShadow>
          <cylinderGeometry args={[0.18, 0.14, 0.4, 20]} />
          <meshStandardMaterial color="#8a5a40" roughness={0.8} />
        </mesh>
        {[[0, 0.75, 0, 0.3], [0.15, 0.6, 0.1, 0.22], [-0.12, 0.95, -0.05, 0.22], [0.05, 1.1, 0.08, 0.18]].map(([x, y, z, r], i) => (
          <mesh key={i} position={[x, y, z]} castShadow>
            <icosahedronGeometry args={[r, 1]} />
            <meshStandardMaterial color={mixHex("#4a5a48", "#5f7a3e", mood)} roughness={0.9} flatShading />
          </mesh>
        ))}
      </group>
      {/* coat hook by the door (left wall, front) */}
      <Box pos={[-RW + 0.03, 1.75, 2.0]} size={[0.04, 0.06, 0.5]} color="#3a2a20" />

      {/* mirror on the right wall, facing -x */}
      <group position={[RW - 0.01, 1.45, 0.6]} rotation={[0, -Math.PI / 2, 0]}>
        <Box pos={[0, 0, -0.01]} size={[0.82, 1.22, 0.03]} color="#5a3e2e" />
        <mesh position={[0, 0, 0.01]}>
          <planeGeometry args={[0.72, 1.12]} />
          <MeshReflectorMaterial resolution={1024} mirror={1} mixStrength={1} blur={[0, 0]} mixBlur={0} color="#c9ccd2" metalness={0.2} roughness={0.05} />
        </mesh>
      </group>
    </>
  );
};

/* ---------------- shots ---------------- */

// Every shot is one continuous move: a keyed camera (keyCam, last key past the
// cut so it never settles) and `state(sec)`, the whole scene at that second.
// Bob's hand targets (lips, joint tip, page, under the couch) come from an FK
// fit of his arm poses; the local points below are those results.

const sm = (v: number) => {
  const k = Math.min(1, Math.max(0, v));
  return k * k * (3 - 2 * k);
};
const seg = (t: number, a: number, b: number) => sm((t - a) / (b - a));
/** up over [a, a+0.15], back down over [b, b+0.3] */
const bump = (t: number, a: number, b: number) => seg(t, a, a + 0.15) * (1 - seg(t, b, b + 0.3));
const pulse = (t: number, at: number, w = 0.07) => (t < at ? 0 : Math.exp(-(t - at) / w));
const mix3 = (a: Vec3, b: Vec3, k: number): Vec3 => [lerp(a[0], b[0], k), lerp(a[1], b[1], k), lerp(a[2], b[2], k)];
const angDiff = (a: number, b: number) => {
  let d = b - a;
  while (d > Math.PI) d -= 2 * Math.PI;
  while (d < -Math.PI) d += 2 * Math.PI;
  return d;
};
const turn = (from: number, to: number, k: number) => from + angDiff(from, to) * k;
/** Bob-local point -> world, for Bob standing at `pos` turned `yaw`. */
const W = (pos: Vec3, yaw: number, l: Vec3): Vec3 => [
  pos[0] + l[0] * Math.cos(yaw) + l[2] * Math.sin(yaw),
  pos[1] + l[1],
  pos[2] - l[0] * Math.sin(yaw) + l[2] * Math.cos(yaw),
];
/** Walk a -> b over [t0, t1]: position, heading, metres walked (feet stay planted), gait blend. */
const stroll = (t: number, a: Vec3, b: Vec3, t0: number, t1: number) => {
  const d = Math.hypot(b[0] - a[0], b[2] - a[2]);
  const k = seg(t, t0, t1);
  return {
    pos: mix3(a, b, k),
    heading: Math.atan2(b[0] - a[0], b[2] - a[2]),
    dist: d * k,
    amount: sm((t - t0) / 0.25) * (1 - sm((t - t1 + 0.3) / 0.3)),
  };
};
const ext = (keys: CamKey[]) => keyCam(keys);

// places
const LEAN_DOOR: Vec3 = [DOOR.x, 0, RD - 0.34];
const AT_LOCKS: Vec3 = [-2.62, 0, 1.95];
const MID: Vec3 = [-0.5, 0, 0.35];
const AT_SWITCH: Vec3 = [-1.5, 0, 1.92];
const SEAT: Vec3 = [-1.1, 0, -1.78];
const SEAT_FRONT: Vec3 = [-1.1, 0, -1.25];
const AT_WINDOW: Vec3 = [1.4, 0, -1.85];
const AT_MIRROR: Vec3 = [2.5, 0, 0.75];
const ASHTRAY: Vec3 = [-1.0, 0.48, -0.97];
// Bob-local points (from the FK fit)
const EYE_STAND: Vec3 = [-0.006, 1.69, 0.1];
const MOUTH_STAND: Vec3 = [-0.004, 1.608, 0.129];
const TIP_LIPS_STAND: Vec3 = [-0.008, 1.587, 0.203];
const FLAME_STAND: Vec3 = [-0.005, 1.574, 0.203];
const TIP_LOW_STAND: Vec3 = [0.286, 0.93, 0.3];
const TIP_LOW_SIT: Vec3 = [0.295, 0.613, 0.334];
const PHONE_GLOW: Vec3 = [0.03, 1.47, 0.3];

const POV_EYE = W(AT_WINDOW, Math.PI, EYE_STAND);
const POV_TIP = W(AT_WINDOW, Math.PI, TIP_LIPS_STAND);
const POV_MOUTH = W(AT_WINDOW, Math.PI, MOUTH_STAND);
const POV_FLAME = W(AT_WINDOW, Math.PI, FLAME_STAND);
const pov = (t: number, l: Vec3, fov = 68): CamKey => ({ t, p: [POV_EYE[0], POV_EYE[1], POV_EYE[2]], l, fov, near: 0.01 });

/** An old bulb hesitates once before it holds; `s` = seconds since the switch. */
const bulbWake = (s: number) => (s < 0 ? 0 : s < 0.15 ? 0.55 : s < 0.3 ? 0.08 : s < 0.45 ? 0.8 : 1);

/** Bob's exhale: a soft cloud carried out from his mouth, then rising and curling. */
const exhale = (seed: string, t0: number, origin: Vec3, dir: Vec3, n = 40, dur = 1.3, size: [number, number] = [0.05, 0.5]): Puff => ({
  seed,
  t0,
  dur,
  origin,
  dir,
  n,
  life: 4.5,
  size,
  alpha: 0.26,
  rise: 0.07,
  spread: 0.06,
});
/** The thin ribbon off a burning tip. */
const wisp = (seed: string, t0: number, dur: number, origin: Vec3): Puff => ({
  seed,
  t0,
  dur,
  origin,
  dir: [0, 0.04, 0],
  n: Math.round(dur * 9),
  life: 2.4,
  size: [0.01, 0.09],
  alpha: 0.16,
  rise: 0.28,
  spread: 0.01,
});
const sparks = (seed: string, t0: number, origin: Vec3, n = 14): Puff => ({
  seed,
  t0,
  dur: 0,
  origin,
  dir: [0, 0.02, -0.02],
  n,
  life: 0.28,
  size: [0.008, 0.002],
  alpha: 1,
  rise: 0,
  spread: 0.025,
  gravity: 1.2,
  color: "#ffc46a",
  glow: true,
});

export type RoomState = RoomProps & {
  light: number;
  bob?: Omit<BobProps, "mood" | "t">;
  /** Kippy's chat on his phone: `on` brightness, `k` scroll */
  screen?: { on: number; k: number };
  /** the phone's cold light on his face */
  glow?: { pos: Vec3; i: number };
  thoughts?: { head: Vec3; k: number; kinds: ThoughtKind[]; pop?: number; calm?: boolean; size?: number; spread?: number };
  puffs?: Puff[];
  /** sketchbook page progress 0..1 */
  page?: number;
  /** a smoke veil over the whole frame (covers the move in and out of his eyes) */
  veil?: number;
};

export type RoomAngle = Angle & {
  state: (sec: number) => RoomState;
  /** draw without motion-blur samples (the mirror's reflection only works in the plain path) */
  noBlur?: boolean;
};

const shot = (label: string, dur: number, mood: Angle["mood"], path: (s: number) => Cam, state: RoomAngle["state"]): RoomAngle => ({
  label,
  dur,
  mood,
  from: path(0),
  path,
  state,
});

/* Act 2 · Home */

const H1 = shot(
  "Home · door shut, the locks, someone outside",
  9,
  0.08,
  ext([
    { t: 0, p: [-2.25, 1.45, -0.7], l: [-2.1, 1.3, 2.3], fov: 54 },
    { t: 2.2, p: [-2.2, 1.42, 0.3], l: [-2.15, 1.3, 2.3], fov: 50 },
    { t: 3.8, p: [-1.7, 1.4, 1.3], l: [-2.5, 1.3, 2.45], fov: 44 },
    { t: 5.4, p: [-1.85, 1.32, 1.62], l: [-2.5, 1.25, 2.45], fov: 40 },
    { t: 6.9, p: [-2.0, 0.55, 1.45], l: [-2.2, 0.2, 2.45], fov: 46 },
    { t: 9.6, p: [-2.12, 0.08, 1.15], l: [-2.1, 0.04, 2.5], fov: 48 },
  ]),
  (t) => {
    const w = stroll(t, LEAN_DOOR, AT_LOCKS, 2.2, 3.1);
    const knock = Math.min(1, pulse(t, 6.5) + pulse(t, 6.85) + pulse(t, 7.15));
    const startle = seg(t, 6.5, 6.75);
    return {
      light: 0,
      stash: "under",
      locks: t > 5.2 ? 3 : t > 4.5 ? 2 : t > 3.8 ? 1 : 0,
      feet: t > 5.9 ? 1 : 0,
      knock,
      bob: {
        position: w.pos,
        rotation: [0, Math.PI * (1 - seg(t, 2.1, 3.0)), 0],
        walk: w.dist,
        walkAmount: w.amount,
        lean: 0.12 * (1 - seg(t, 1.9, 2.5)) + 0.06 * startle * (1 - seg(t, 8, 9)),
        headPitch: lerp(-0.15, 0.1, seg(t, 2, 3)) + 0.3 * startle,
        headYaw: 0.15 * startle,
        hat: "fedora",
        fist: false,
        reach: 0.8 * seg(t, 3.0, 3.6) * (1 - seg(t, 7.6, 8.4)),
      },
    };
  },
);

const H2 = shot(
  "Alone · he walks in, lifts his phone: Kippy",
  9,
  0.12,
  ext([
    { t: 0, p: [1.9, 1.7, -1.7], l: [-1.9, 1.2, 1.6], fov: 60 },
    { t: 3.0, p: [1.4, 1.62, -1.5], l: [-0.5, 1.3, 0.4], fov: 52 },
    { t: 5.2, p: [0.55, 1.68, 0.6], l: [-0.5, 1.45, 0.1], fov: 46 },
    { t: 7.2, p: [0.05, 1.8, 0.95], l: [-0.55, 1.4, -0.08], fov: 38 },
    { t: 9.6, p: [-0.2, 1.82, 0.75], l: [-0.556, 1.4, -0.08], fov: 30 },
  ]),
  (t) => {
    const w = stroll(t, AT_LOCKS, MID, 0.3, 3.3);
    const yaw = t < 2 ? turn(0, w.heading, seg(t, 0, 0.7)) : turn(w.heading, Math.PI, seg(t, 3.0, 3.6));
    const on = seg(t, 4.5, 4.8);
    return {
      light: 0,
      stash: "under",
      locks: 3,
      screen: { on, k: seg(t, 4.8, 9) },
      glow: { pos: W(MID, Math.PI, PHONE_GLOW), i: on },
      bob: {
        position: w.pos,
        rotation: [0, yaw, 0],
        walk: w.dist,
        walkAmount: w.amount,
        headPitch: lerp(0.15, -0.12, seg(t, 3.2, 3.7)) + 0.45 * seg(t, 3.9, 4.8),
        hat: "fedora",
        fist: false,
        phone: seg(t, 3.8, 4.8),
      },
    };
  },
);

const H3 = shot(
  "Looking up · lit from below by the phone, he looks up into the dark",
  6,
  0.12,
  ext([
    { t: 0, p: [-0.42, 1.62, -0.55], l: [-0.5, 1.62, 0.2], fov: 38 },
    { t: 2.8, p: [-0.44, 1.66, -0.62], l: [-0.5, 1.88, 0.2], fov: 52 },
    { t: 6.8, p: [-0.46, 1.6, -0.42], l: [-0.5, 1.58, 0.2], fov: 36 },
  ]),
  (t) => {
    const on = 1 - seg(t, 4.2, 4.35);
    return {
      light: 0,
      stash: "under",
      locks: 3,
      screen: { on, k: 1 },
      glow: { pos: W(MID, Math.PI, PHONE_GLOW), i: on },
      thoughts: { head: [-0.5, 1.88, 0.32], k: Math.min(1, Math.max(0, (t - 1.6) / 2.8)), kinds: ["kippy", "scribble", "kippy", "eye"], pop: seg(t, 4.3, 4.7), size: 0.4, spread: 0.7 },
      bob: {
        position: MID,
        rotation: [0, Math.PI, 0],
        headPitch: 0.33 - 0.63 * seg(t, 1.4, 2.4) + 0.8 * seg(t, 4.6, 5.6),
        hat: "fedora",
        fist: false,
        phone: 1 - seg(t, 4.5, 5.5),
      },
    };
  },
);

/* Act 3 · The ritual */

const R1 = shot(
  "Switch · he crosses to the switch, the bulb wakes above him",
  6,
  [0.14, 0.2],
  ext([
    { t: 0, p: [0.6, 1.55, -0.6], l: [-0.7, 1.25, 0.7], fov: 52 },
    { t: 2.4, p: [-0.75, 1.45, 1.25], l: [-1.35, 1.32, 2.45], fov: 42 },
    { t: 3.8, p: [-0.6, 1.35, 0.3], l: [-1.3, 1.6, 1.6], fov: 50 },
    { t: 6.6, p: [-0.35, 1.2, -1.25], l: [-1.0, 1.9, 0.8], fov: 60 },
  ]),
  (t) => {
    const w = stroll(t, MID, AT_SWITCH, 0.3, 2.3);
    const yaw = t < 1.5 ? turn(Math.PI, w.heading, seg(t, 0, 0.7)) : t < 3 ? turn(w.heading, 0, seg(t, 1.9, 2.4)) : turn(0, Math.PI - 0.35, seg(t, 3.3, 4.4));
    return {
      light: bulbWake(t - 2.6),
      stash: "under",
      locks: 3,
      bob: {
        position: w.pos,
        rotation: [0, yaw, 0],
        walk: w.dist,
        walkAmount: w.amount,
        headPitch: 0.15 - 0.65 * seg(t, 3.5, 4.6),
        hat: "none",
        fist: false,
        reach: seg(t, 1.95, 2.55) * (1 - seg(t, 2.9, 3.5)),
      },
    };
  },
);

const GRIND_AT = 8.3;
const R2 = shot(
  "The stash · from under the couch, onto the table, grind",
  13,
  [0.18, 0.24],
  ext([
    { t: 0, p: [-0.4, 1.55, 1.0], l: [-1.4, 1.3, 1.6], fov: 52 },
    { t: 2.6, p: [-0.2, 1.45, -0.1], l: [-1.15, 1.0, -1.2], fov: 50 },
    { t: 4.8, p: [-0.3, 1.15, -0.65], l: [-0.95, 0.4, -1.55], fov: 46 },
    { t: 6.8, p: [-0.45, 1.3, -0.45], l: [-1.15, 0.65, -1.05], fov: 46 },
    { t: 9.0, p: [-0.65, 1.22, -0.75], l: [-1.1, 0.95, -1.45], fov: 40 },
    { t: 13.5, p: [-0.85, 1.15, -0.95], l: [-1.1, 0.96, -1.46], fov: 34 },
  ]),
  (t) => {
    const w = stroll(t, AT_SWITCH, SEAT_FRONT, 0.1, 3.2);
    const sitK = seg(t, 3.2, 4.0);
    const pos = t < 3.2 ? w.pos : mix3(SEAT_FRONT, SEAT, sitK);
    const yaw = t < 2.9 ? turn(Math.PI - 0.35, w.heading, seg(t, 0, 0.5)) : turn(w.heading, 0, seg(t, 2.9, 3.7));
    const down = seg(t, 4.3, 5.0) * (1 - seg(t, 5.5, 6.3));
    const lean = -0.95 * seg(t, 4.2, 5.0) * (1 - seg(t, 5.5, 6.3)) - 0.5 * seg(t, 5.5, 6.3) * (1 - seg(t, 7.2, 8.6)) - 0.15 * seg(t, 7.6, 8.2) * (1 - seg(t, 8.2, 8.8));
    const tau = Math.max(0, t - GRIND_AT);
    // short back-and-forth strokes; they loosen and quicken as the herb breaks down
    const twist = (0.5 + 0.45 * seg(tau, 0, 3)) * Math.sin(2 * Math.PI * (1.3 * tau + 0.06 * tau * tau));
    const stash = t < 5.4 ? "under" : t < 6.9 ? "hand" : t < 7.2 ? "table" : "open";
    return {
      light: 1,
      locks: 3,
      stash,
      slide: seg(t, 4.85, 5.4),
      lid: seg(t, 7.2, 7.6),
      grinderOnTable: t < 8.0,
      puffs: [{ seed: "crumbs", t0: 9.4, dur: 3.6, origin: W(SEAT, 0, [0, 0.93, 0.33]), dir: [0, 0, 0], n: 9, life: 0.45, size: [0.007, 0.007], alpha: 0.9, rise: 0, spread: 0.03, gravity: 4, color: "#5d5a34" }],
      bob: {
        position: pos,
        rotation: [0, yaw, 0],
        walk: t < 3.3 ? w.dist : undefined,
        walkAmount: w.amount,
        sit: sitK,
        lean,
        headPitch: 0.15 + 0.55 * down + 0.4 * seg(t, 5.5, 6.5),
        hat: "none",
        fist: false,
        reachDown: down,
        box: stash === "hand",
        reach: 0.8 * seg(t, 6.1, 6.8) * (1 - 0.55 * seg(t, 6.9, 7.4)) * (1 - seg(t, 7.6, 8.0)),
        hands: seg(t, 7.7, 8.3),
        handsItem: "grinder",
        twist,
      },
    };
  },
);

const R3 = shot(
  "Roll · seal · before: rolled between his thumbs, licked, sealed, then he just looks at it",
  12,
  [0.22, 0.28],
  ext([
    { t: 0, p: [-1.12, 1.9, -1.0], l: [-1.1, 0.98, -1.44], fov: 42 },
    { t: 4.0, p: [-0.95, 1.62, -0.95], l: [-1.1, 1.0, -1.45], fov: 40 },
    { t: 5.8, p: [-1.6, 1.32, -1.2], l: [-1.1, 1.12, -1.7], fov: 40 },
    { t: 7.6, p: [-1.75, 1.18, -1.05], l: [-1.1, 1.0, -1.6], fov: 40 },
    { t: 12.6, p: [-0.7, 1.25, 0.05], l: [-1.15, 0.85, -1.6], fov: 44 },
  ]),
  (t) => {
    // thumbs and forefingers roll it back and forth to shape it, then tuck and roll it up from the crutch end
    const shape = 0.5 * Math.sin(2 * Math.PI * 1.2 * t) * (1 - seg(t, 2.6, 4.4));
    const rollUp = 2.0 * seg(t, 2.6, 4.4);
    const press = 0.15 * Math.sin(2 * Math.PI * 2.5 * t) * bump(t, 6.5, 7.0);
    const tip = 2.5 * seg(t, 7.0, 7.5);
    const hold = t > 8.0;
    return {
      light: 1,
      locks: 3,
      stash: "open",
      bob: {
        position: SEAT,
        sit: 1,
        hat: "none",
        fist: false,
        hands: 1 - seg(t, 7.6, 8.3),
        handsItem: "joint",
        twist: shape + rollUp + press + tip,
        lick: seg(t, 4.6, 5.3) * (1 - seg(t, 6.3, 6.9)),
        headPitch: 0.5 - 0.45 * seg(t, 4.5, 5.2) + 0.4 * seg(t, 6.4, 7.0),
        // the lick runs along the glue strip: his head sweeps along the paper, not the hands
        headYaw: lerp(-0.2, 0.2, seg(t, 5.3, 6.1)) * seg(t, 5.0, 5.3) * (1 - seg(t, 6.1, 6.5)),
        holding: hold,
        raise: 0.1,
        lit: 0,
        lean: 0.15 * seg(t, 7.8, 9.0),
      },
    };
  },
);

/* Act 4 · First puff — first person at the window, then out of his eyes */

const FLICK1 = 1.8;
const FLICK2 = 2.6;
const P1 = shot(
  "Flick · first puff: his own hands, the city outside",
  10,
  [0.32, 0.42],
  ext([
    pov(0, [1.41, 1.2, -2.6]),
    pov(3, [1.41, 1.24, -2.6]),
    pov(6, [1.41, 1.32, -2.6]),
    pov(8, [1.4, 1.45, -2.6]),
    pov(10.6, [1.38, 1.64, -2.6]),
  ]),
  (t) => ({
    light: 1,
    locks: 3,
    stash: "open",
    giants: 1,
    puffs: [
      sparks("spark1", FLICK1, POV_FLAME),
      sparks("spark2", FLICK2, POV_FLAME, 8),
      wisp("toast", 3.0, 2.6, POV_TIP),
      exhale("small1", 5.2, POV_MOUTH, [0, 0.03, -0.18], 10, 0.4, [0.03, 0.2]),
      exhale("big1", 8.0, POV_MOUTH, [0, 0.1, -0.32]),
      wisp("ember1", 5.6, 4.4, POV_TIP),
    ],
    bob: {
      position: AT_WINDOW,
      rotation: [0, Math.PI, 0],
      hat: "none",
      hideHead: true,
      holding: true,
      lips: 1,
      lighter: seg(t, 0.3, 1.3) * (1 - seg(t, 5.6, 6.4)),
      // thumb rolls the wheel: the first flick only sparks, the second catches; flame held under the tip while he toasts it
      flame: (t > FLICK1 && t < FLICK1 + 0.07 ? 0.8 : 0) + seg(t, FLICK2, FLICK2 + 0.08) * (1 - seg(t, 5.3, 5.5)) * (0.9 + 0.1 * Math.sin(t * 23)),
      lit: seg(t, 3.0, 4.6),
      ember: 0.8 * bump(t, 4.6, 5.0) + 0.8 * bump(t, 5.4, 5.8) + 1.6 * bump(t, 6.4, 7.6),
    },
  }),
);

const P2_CUT = 5.6;
const P2_POV = ext([pov(0, [1.38, 1.64, -2.6]), pov(6, [1.36, 1.68, -2.6])]);
const P2_OUT = ext([
  { t: P2_CUT, p: [0.35, 1.66, -2.3], l: [1.4, 1.55, -1.85], fov: 44 },
  { t: 11.6, p: [0.5, 1.62, -2.15], l: [1.4, 1.55, -1.85], fov: 40 },
]);
const P2 = shot(
  "They shrink · shoulders drop: through the smoke the giants shrink to people size",
  11,
  [0.45, 0.56],
  (s) => (s < P2_CUT ? P2_POV(s) : P2_OUT(s)),
  (t) => {
    const out = t >= P2_CUT;
    return {
      light: 1,
      locks: 3,
      stash: "open",
      giants: 1 - 0.95 * seg(t, 0.6, 4.8),
      veil: seg(t, 4.8, 5.5) * (1 - seg(t, 5.7, 6.5)),
      puffs: [exhale("big1b", -2.0, POV_MOUTH, [0, 0.1, -0.32]), exhale("big2", 1.8, POV_MOUTH, [0.05, 0.08, -0.3], 30), wisp("ember2", 0, 11, out ? W(AT_WINDOW, Math.PI, TIP_LOW_STAND) : POV_TIP)],
      bob: {
        position: AT_WINDOW,
        rotation: [0, Math.PI, 0],
        hat: "none",
        hideHead: !out,
        holding: true,
        lips: 1 - seg(t, 3.2, 4.2),
        raise: 0.15,
        ember: 0.3,
        headPitch: -0.05,
      },
    };
  },
);

/* Act 5 · The hush */

const U1_CUT = 5.6;
const U1_POV = ext([pov(0, [1.41, 1.36, -2.6]), pov(6, [1.4, 1.55, -2.6])]);
const U1_OUT = ext([
  { t: U1_CUT, p: [2.3, 1.55, 2.3], l: [-1.2, 0.85, -1.7], fov: 58 },
  { t: 12.6, p: [1.2, 1.33, 1.1], l: [-1.2, 0.85, -1.7], fov: 58 },
]);
const U1 = shot(
  "The second puff · the window goes dark · warm",
  12,
  0.6,
  (s) => (s < U1_CUT ? U1_POV(s) : U1_OUT(s)),
  (t) => {
    const out = t >= U1_CUT;
    return {
      light: 1,
      locks: 3,
      stash: "open",
      outside: out ? seg(t, 6.0, 9.0) : 1 - seg(t, 2.2, 4.2),
      veil: seg(t, 4.9, 5.5) * (1 - seg(t, 5.7, 6.5)),
      puffs: out ? [wisp("warm", U1_CUT, 7, W(SEAT, 0, TIP_LOW_SIT))] : [wisp("ember3", 0, 6, POV_TIP), exhale("big3", 4.2, POV_MOUTH, [0, 0.12, -0.32], 48, 1.6)],
      bob: out
        ? { position: SEAT, sit: 1, hat: "none", holding: true, raise: 0.25, ember: 1, headPitch: -0.1 }
        : { position: AT_WINDOW, rotation: [0, Math.PI, 0], hat: "none", hideHead: true, holding: true, lips: 1, ember: 2.2 * bump(t, 0.6, 3.4) },
    };
  },
);

const U2: RoomAngle = { noBlur: true, ...shot(
  "Mirror · he looks at himself kindly, a small nod",
  7,
  0.95,
  ext([
    { t: 0, p: [0.6, 1.75, 1.75], l: [3.0, 1.5, 0.55], fov: 44 },
    { t: 3.5, p: [0.88, 1.735, 1.58], l: [3.0, 1.5, 0.57], fov: 44 },
    { t: 7.8, p: [1.25, 1.72, 1.35], l: [3.0, 1.5, 0.6], fov: 44 },
  ]),
  (t) => ({
    light: 1,
    locks: 3,
    stash: "open",
    bob: {
      position: AT_MIRROR,
      rotation: [0, Math.PI / 2, 0],
      hat: "none",
      headPitch: -0.05 + 0.16 * Math.sin(Math.PI * Math.min(1, Math.max(0, (t - 4.2) / 1.0))),
    },
  }),
) };

const FLOAT_AT: Vec3 = [1.4, 0, -1.9];
const U3 = shot(
  "Float · warm city lights, he just breathes",
  9,
  1,
  ext([
    { t: 0, p: [-0.4, 1.45, 1.9], l: [1.4, 1.45, -3.5], fov: 58 },
    { t: 9.8, p: [0.25, 1.5, 1.0], l: [1.4, 1.5, -3.5], fov: 58 },
  ]),
  () => ({
    light: 1,
    locks: 3,
    stash: "open",
    puffs: [wisp("float", -1, 10, W(FLOAT_AT, Math.PI, TIP_LOW_STAND)), exhale("float-breath", 3.0, W(FLOAT_AT, Math.PI, MOUTH_STAND), [0, 0.08, -0.25], 30, 1.6)],
    bob: { position: FLOAT_AT, rotation: [0, Math.PI, 0], hat: "none", holding: true, raise: 0.15, ember: 0.6 },
  }),
);

/* Act 6 · The sketchbook */

export const SKETCH_XFADE = { at: 14.8, dur: 1.4 };
const S1 = shot(
  "An idea · drawing it · the page becomes the film",
  18,
  1,
  ext([
    { t: 0, p: [-1.1, 1.27, -1.12], l: [-1.1, 1.22, -1.8], fov: 34 },
    { t: 2.6, p: [-0.8, 1.32, -1.0], l: [-1.15, 1.08, -1.65], fov: 46 },
    { t: 4.3, p: [-0.7, 1.4, -0.55], l: [-1.5, 0.7, -1.1], fov: 52 },
    { t: 6.0, p: [-0.55, 1.4, -1.0], l: [-1.1, 0.75, -1.5], fov: 44 },
    { t: 8.5, p: [-0.5, 1.32, -1.6], l: [-1.1, 0.62, -1.5], fov: 40 },
    { t: 12.5, p: [-0.75, 1.1, -1.56], l: [-1.1, 0.6, -1.48], fov: 32 },
    { t: 15.0, p: [-0.92, 0.95, -1.52], l: [-1.1, 0.58, -1.48], fov: 24 },
    { t: 18.6, p: [-0.98, 0.88, -1.5], l: [-1.1, 0.58, -1.48], fov: 22 },
  ]),
  (t) => ({
    light: 1,
    locks: 3,
    stash: "open",
    jointInAshtray: true,
    bookOnTable: t < 5.0,
    page: Math.min(1, Math.max(0, (t - 6) / 8.5)),
    thoughts: { head: [-1.1, 1.52, -1.8], k: Math.min(1, Math.max(0, (t - 2.0) / 2.4)), kinds: ["spark"], pop: seg(t, 4.3, 4.8), calm: true, size: 0.3, spread: 0.6 },
    puffs: [wisp("ashtray", -1, 19, ASHTRAY)],
    bob: {
      position: SEAT,
      sit: 1,
      hat: "none",
      fist: false,
      headYaw: -0.5 * seg(t, 1.2, 2.4) * (1 - seg(t, 5.0, 5.8)),
      headPitch: 0.1 + 0.5 * seg(t, 1.2, 2.4) - 0.05 * seg(t, 5, 6),
      lean: -0.45 * seg(t, 3.6, 4.4) * (1 - seg(t, 5.0, 5.8)) - 0.1 * seg(t, 5, 5.8),
      reach: 0.7 * seg(t, 3.7, 4.5) * (1 - seg(t, 4.9, 5.4)),
      draw: seg(t, 5.0, 6.0),
      drawT: Math.max(0, t - 6),
    },
  }),
);

export const LIVINGROOM_ANGLES: RoomAngle[] = [H1, H2, H3, R1, R2, R3, P1, P2, U1, U2, U3, S1];

/* ---------------- preview ---------------- */

const RoomMoving: React.FC<{ s: RoomState; mood: number; t: number; local: number }> = ({ s, mood, t, local }) => (
  <>
    {s.bob && (
      <Bob
        mood={mood}
        t={t}
        phoneScreen={s.screen ? kippyScreen(s.screen.k, s.screen.on) : undefined}
        page={s.page !== undefined ? pageTexture(s.page) : undefined}
        {...s.bob}
      />
    )}
    {s.glow && s.glow.i > 0.01 && <pointLight position={s.glow.pos} color="#a9c8ff" intensity={0.5 * s.glow.i} distance={1.4} decay={2} />}
    {s.thoughts && <Thoughts t={t} {...s.thoughts} />}
    {s.puffs && <Particles puffs={s.puffs} t={local} />}
  </>
);

/** Smoke filling the lens: soft overlapping clouds. */
const Veil: React.FC<{ v: number; mood: number }> = ({ v, mood }) => {
  const c = mixHex("#bfc2c6", "#e2b9a0", mood);
  return (
    <AbsoluteFill
      style={{
        opacity: v,
        background: `radial-gradient(circle at 30% 40%, ${c} 0%, transparent 55%), radial-gradient(circle at 70% 60%, ${c} 0%, transparent 55%), radial-gradient(circle at 50% 50%, ${c}ee 20%, ${c}aa 70%)`,
        filter: "blur(30px)",
      }}
    />
  );
};

export const LivingRoomPreview: React.FC<SetPreviewProps & { angles?: RoomAngle[] }> = (props) => {
  const angles = props.angles ?? LIVINGROOM_ANGLES;
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { angle, cam, mood, t, local } = angleAt(angles, frame, fps);
  const st = angle.state(local);
  return (
    <AbsoluteFill>
      <SetFrame
        title="HOME"
        cam={cam}
        mood={mood}
        t={t}
        label={angle.label}
        background="#2c1f3f"
        props={props}
        still={<LivingRoomSet t={t} mood={mood} {...st} />}
        moving={angle.noBlur ? undefined : (offset) => {
          const m = angleAt(angles, frame, fps, offset);
          return { cam: m.cam, node: <RoomMoving s={m.angle.state(m.local)} mood={m.mood} t={m.t} local={m.local} /> };
        }}
      >
        {angle.noBlur && <RoomMoving s={st} mood={mood} t={t} local={local} />}
      </SetFrame>
      {(st.veil ?? 0) > 0.001 && <Veil v={st.veil!} mood={mood} />}
    </AbsoluteFill>
  );
};
