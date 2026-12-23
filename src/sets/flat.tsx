import type { ThreeElements } from "@react-three/fiber";
import { random } from "remotion";
import * as THREE from "three";
import { LightPool, type Vec3 } from "./kit";
import { canvasTex, textTexture } from "./nairobi";

// Pieces of a Nairobi walk-up rental (an ordinary estate): sand-plaster and
// cut-stone textures, terrazzo stair treads, the flat's steel door with its
// stack of locks, the outer steel grille gate, a plastic wall switch and a
// bare bulb hanging from the ceiling on its flex. Seeded, frame-pure.

type GroupProps = Omit<ThreeElements["group"], "children">;
const R = (s: string) => random(s);

const texCache = new Map<string, THREE.Texture>();
const tex = (key: string, repeat: [number, number], make: () => THREE.Texture) => {
  let base = texCache.get(key);
  if (!base) texCache.set(key, (base = make()));
  const t = base.clone();
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(...repeat);
  t.needsUpdate = true;
  return t;
};

/** Tan sand-textured exterior plaster (one tile = 4 m). */
export const plasterTexture = (repeat: [number, number], base = "#b89a76") =>
  tex(`plaster|${base}`, repeat, () =>
    canvasTex(256, 256, (x) => {
      x.fillStyle = base;
      x.fillRect(0, 0, 256, 256);
      for (let i = 0; i < 5000; i++) {
        const v = R(`pl${i}`);
        x.fillStyle = v < 0.5 ? `rgba(60,40,20,${0.05 + R(`pa${i}`) * 0.08})` : `rgba(255,240,215,${0.04 + R(`pa${i}`) * 0.07})`;
        x.fillRect(R(`px${i}`) * 256, R(`py${i}`) * 256, 1 + R(`ps${i}`) * 2, 1 + R(`pt${i}`) * 2);
      }
      // rain streaks and grime under sills
      for (let i = 0; i < 30; i++) {
        x.fillStyle = `rgba(50,35,25,${0.04 + R(`ps2${i}`) * 0.06})`;
        x.fillRect(R(`sx${i}`) * 256, R(`sy${i}`) * 256, 2 + R(`sw${i}`) * 4, 30 + R(`sh${i}`) * 80);
      }
    }),
  );

/** Machine-cut Nairobi stone blocks (40 x 20 cm), grey-brown. One tile = 2.4 x 1.6 m. */
export const stoneTexture = (repeat: [number, number]) =>
  tex("stone", repeat, () =>
    canvasTex(256, 256, (x) => {
      x.fillStyle = "#5d5248";
      x.fillRect(0, 0, 256, 256);
      const rows = 8;
      const cols = 6;
      const bh = 256 / rows;
      const bw = 256 / cols;
      for (let r = 0; r < rows; r++)
        for (let c = -1; c < cols; c++) {
          const off = r % 2 ? bw / 2 : 0;
          const v = R(`st${r}-${c}`);
          const tone = 92 + v * 38;
          x.fillStyle = `rgb(${tone + 8},${tone - 2},${tone - 14})`;
          x.fillRect(c * bw + off + 2, r * bh + 2, bw - 4, bh - 4);
          // chisel pitting
          for (let k = 0; k < 40; k++) {
            x.fillStyle = `rgba(30,25,20,${R(`sp${r}${c}${k}`) * 0.25})`;
            x.fillRect(c * bw + off + 3 + R(`sx${r}${c}${k}`) * (bw - 6), r * bh + 3 + R(`sy${r}${c}${k}`) * (bh - 6), 2, 2);
          }
        }
    }),
  );

/** Terrazzo: cement with stone chips (stair treads, landings). One tile = 1 m. */
export const terrazzoTexture = (repeat: [number, number], base = "#a49a8c") =>
  tex(`terrazzo|${base}`, repeat, () =>
    canvasTex(256, 256, (x) => {
      x.fillStyle = base;
      x.fillRect(0, 0, 256, 256);
      const chips = ["#6b6258", "#d8d0c2", "#3d3833", "#8a6a50", "#efe8dc"];
      for (let i = 0; i < 1400; i++) {
        x.fillStyle = chips[Math.floor(R(`tz${i}`) * chips.length)];
        const s = 1 + R(`tzs${i}`) * 4;
        x.fillRect(R(`tzx${i}`) * 256, R(`tzy${i}`) * 256, s, s * (0.6 + R(`tza${i}`) * 0.8));
      }
    }),
  );

/** Wet rutted murram (red-brown earth) with gravel. One tile = 4 m. */
export const dirtTexture = (repeat: [number, number]) =>
  tex("dirt", repeat, () =>
    canvasTex(256, 256, (x) => {
      x.fillStyle = "#4a3a2e";
      x.fillRect(0, 0, 256, 256);
      for (let i = 0; i < 260; i++) {
        x.fillStyle = `rgba(${R(`dr${i}`) < 0.5 ? "30,22,16" : "110,84,62"},${0.12 + R(`da${i}`) * 0.2})`;
        x.beginPath();
        x.ellipse(R(`dx${i}`) * 256, R(`dy${i}`) * 256, 4 + R(`dw${i}`) * 18, 2 + R(`dh${i}`) * 8, R(`do${i}`) * 3, 0, Math.PI * 2);
        x.fill();
      }
      for (let i = 0; i < 1800; i++) {
        x.fillStyle = R(`gc${i}`) < 0.5 ? "#7a7068" : "#2a221c";
        x.fillRect(R(`gx${i}`) * 256, R(`gy${i}`) * 256, 1 + R(`gs${i}`) * 2, 1 + R(`gs${i}`) * 2);
      }
    }),
  );

/* ---------------- the flat's front door (inside face) ---------------- */

const Chain: React.FC<{ engaged: number }> = ({ engaged }) => (
  <group>
    {Array.from({ length: 9 }, (_, i) => {
      const k = i / 8;
      const sag = (1 - engaged) * Math.sin(k * Math.PI) * 0.12;
      return (
        <mesh key={i} position={[0.3 + k * 0.2, 1.52 + k * 0.04 * engaged - sag - (1 - engaged) * k * 0.06, 0.045]} rotation={[0, 0, i % 2 ? 0 : Math.PI / 2]}>
          <torusGeometry args={[0.011, 0.003, 6, 12]} />
          <meshStandardMaterial color="#b8b2a3" metalness={0.85} roughness={0.3} />
        </mesh>
      );
    })}
  </group>
);

/**
 * Steel flat door seen from inside: grille panels, knob, deadbolt thumb turn,
 * padlock hasp and a chain. Hinge-less (shut). Origin bottom centre, faces +z.
 * `locks`: 0 none, 1 chain, 2 + deadbolt, 3 + padlock.
 */
export const FlatDoor: React.FC<GroupProps & { locks?: number }> = ({ locks = 0, ...rest }) => (
  <group {...rest}>
    <mesh position={[0, 1.08, -0.02]} castShadow receiveShadow>
      <boxGeometry args={[0.96, 2.13, 0.05]} />
      <meshStandardMaterial color="#2d3a30" roughness={0.45} metalness={0.6} />
    </mesh>
    {[0.55, 1.55].map((y) => (
      <group key={y}>
        <mesh position={[0, y, 0.008]}>
          <boxGeometry args={[0.7, 0.75, 0.012]} />
          <meshStandardMaterial color="#26322a" roughness={0.5} metalness={0.6} />
        </mesh>
        {Array.from({ length: 5 }, (_, i) => (
          <mesh key={i} position={[-0.28 + i * 0.14, y, 0.02]}>
            <boxGeometry args={[0.02, 0.72, 0.02]} />
            <meshStandardMaterial color="#3a4a3e" roughness={0.4} metalness={0.7} />
          </mesh>
        ))}
      </group>
    ))}
    {/* padlock hasp + shackle (on at locks >= 3) */}
    <mesh position={[0.4, 1.15, 0.04]}>
      <boxGeometry args={[0.06, 0.1, 0.02]} />
      <meshStandardMaterial color="#c9ad64" metalness={0.9} roughness={0.25} />
    </mesh>
    {locks >= 3 && (
      <mesh position={[0.4, 1.08, 0.05]} rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[0.025, 0.006, 6, 14, Math.PI]} />
        <meshStandardMaterial color="#d8d4cc" metalness={0.9} roughness={0.2} />
      </mesh>
    )}
    {/* knob + rose */}
    <mesh position={[0.38, 1.0, 0.03]} rotation={[Math.PI / 2, 0, 0]}>
      <cylinderGeometry args={[0.03, 0.03, 0.01, 20]} />
      <meshStandardMaterial color="#b49a5a" metalness={0.85} roughness={0.3} />
    </mesh>
    <mesh position={[0.38, 1.0, 0.07]}>
      <sphereGeometry args={[0.032, 20, 14]} />
      <meshStandardMaterial color="#c9ad64" metalness={0.9} roughness={0.25} />
    </mesh>
    {/* deadbolt thumb turn: vertical = locked */}
    <mesh position={[0.38, 1.3, 0.03]} rotation={[Math.PI / 2, 0, 0]}>
      <cylinderGeometry args={[0.035, 0.035, 0.012, 20]} />
      <meshStandardMaterial color="#b49a5a" metalness={0.85} roughness={0.3} />
    </mesh>
    <mesh position={[0.38, 1.3, 0.045]} rotation={[0, 0, locks >= 2 ? 0 : Math.PI / 2]}>
      <boxGeometry args={[0.012, 0.045, 0.02]} />
      <meshStandardMaterial color="#c9ad64" metalness={0.9} roughness={0.25} />
    </mesh>
    <mesh position={[0.52, 1.56, 0.03]}>
      <boxGeometry args={[0.03, 0.12, 0.012]} />
      <meshStandardMaterial color="#b8b2a3" metalness={0.85} roughness={0.3} />
    </mesh>
    <Chain engaged={locks >= 1 ? 1 : 0} />
  </group>
);

/**
 * Landing light leaking under the door into the room, and two feet outside
 * blocking it. Origin: floor at the door's centre, room on +z.
 */
export const UnderDoor: React.FC<GroupProps & { leak?: number; feet?: number }> = ({ leak = 1, feet = 0, ...rest }) => (
  <group {...rest}>
    <mesh position={[0, 0.004, -0.45]} rotation={[-Math.PI / 2, 0, 0]}>
      <planeGeometry args={[1.0, 0.8]} />
      <meshBasicMaterial color="#ffe8c2" toneMapped={false} />
    </mesh>
    <mesh position={[0, 0.008, -0.002]}>
      <boxGeometry args={[0.96, 0.012, 0.004]} />
      <meshBasicMaterial color="#fff1d6" toneMapped={false} transparent opacity={leak} />
    </mesh>
    <LightPool position={[0, 0.003, 0.32]} rotation={[-Math.PI / 2, 0, 0]} size={[1.6, 0.9]} color="#ffd9a0" opacity={0.75 * leak} />
    {feet > 0 &&
      [-0.16, 0.17].map((x) => (
        <group key={x}>
          <mesh position={[x, 0.05, -0.22]}>
            <boxGeometry args={[0.11, 0.1, 0.3]} />
            <meshStandardMaterial color="#09080b" />
          </mesh>
          <mesh position={[x * 1.3, 0.004, 0.35]} rotation={[-Math.PI / 2, 0, 0]}>
            <planeGeometry args={[0.13, 0.7]} />
            <meshBasicMaterial color="#000000" transparent opacity={0.75 * feet} depthWrite={false} />
          </mesh>
        </group>
      ))}
  </group>
);

/* ---------------- outside the flat: timber door + steel grille ---------------- */

/**
 * The flat seen from the landing: varnished timber door, number painted
 * above it, and the outer steel grille gate in front. Origin bottom centre,
 * faces +z. `open` swings the grille out (0..1).
 */
export const LandingDoor: React.FC<GroupProps & { label: string; open?: number; grille?: string }> = ({ label, open = 0, grille = "#3a1f22", ...rest }) => (
  <group {...rest}>
    <mesh position={[0, 1.05, -0.04]} castShadow receiveShadow>
      <boxGeometry args={[0.92, 2.1, 0.05]} />
      <meshStandardMaterial color="#6a3f24" roughness={0.55} />
    </mesh>
    {[0.55, 1.5].map((y) => (
      <mesh key={y} position={[0, y, -0.012]}>
        <boxGeometry args={[0.7, 0.7, 0.01]} />
        <meshStandardMaterial color="#5a341d" roughness={0.6} />
      </mesh>
    ))}
    <mesh position={[0.36, 1.0, 0.0]}>
      <sphereGeometry args={[0.03, 16, 12]} />
      <meshStandardMaterial color="#c9ad64" metalness={0.9} roughness={0.25} />
    </mesh>
    {/* frame */}
    {[-1, 1].map((s) => (
      <mesh key={s} position={[s * 0.5, 1.07, -0.03]} castShadow>
        <boxGeometry args={[0.08, 2.2, 0.1]} />
        <meshStandardMaterial color="#e0d6c2" roughness={0.8} />
      </mesh>
    ))}
    <mesh position={[0, 2.21, -0.03]}>
      <boxGeometry args={[1.08, 0.08, 0.1]} />
      <meshStandardMaterial color="#e0d6c2" roughness={0.8} />
    </mesh>
    {/* flat number painted on the wall above */}
    <mesh position={[0, 2.42, -0.075]}>
      <planeGeometry args={[0.34, 0.2]} />
      <meshStandardMaterial map={textTexture([label], "#e7dfcf", "#7a1f1f", 170, 100)} roughness={0.9} />
    </mesh>
    {/* grille gate, hinged on the left */}
    <group position={[-0.47, 0, 0.06]} rotation={[0, -open * 1.6, 0]}>
      <group position={[0.47, 0, 0]}>
        {[0.04, 1.05, 2.08].map((y) => (
          <mesh key={y} position={[0, y, 0]} castShadow>
            <boxGeometry args={[0.94, 0.04, 0.03]} />
            <meshStandardMaterial color={grille} roughness={0.5} metalness={0.5} />
          </mesh>
        ))}
        {Array.from({ length: 9 }, (_, i) => (
          <mesh key={i} position={[-0.45 + i * 0.1125, 1.06, 0]} castShadow>
            <boxGeometry args={[0.018, 2.06, 0.018]} />
            <meshStandardMaterial color={grille} roughness={0.5} metalness={0.5} />
          </mesh>
        ))}
        {/* padlock on the grille */}
        <mesh position={[0.42, 1.02, 0.04]} castShadow>
          <boxGeometry args={[0.05, 0.06, 0.025]} />
          <meshStandardMaterial color="#c9ad64" metalness={0.9} roughness={0.25} />
        </mesh>
      </group>
    </group>
  </group>
);

/* ---------------- switch + bulb ---------------- */

/** White plastic one-gang rocker switch. Faces +z. `on` tips the rocker. */
export const WallSwitch: React.FC<GroupProps & { on?: number }> = ({ on = 0, ...rest }) => (
  <group {...rest}>
    <mesh position={[0, 0, 0.005]} castShadow>
      <boxGeometry args={[0.086, 0.086, 0.01]} />
      <meshStandardMaterial color="#efece4" roughness={0.35} />
    </mesh>
    <mesh position={[0, 0, 0.013]} rotation={[(on > 0.5 ? -1 : 1) * 0.16, 0, 0]}>
      <boxGeometry args={[0.03, 0.05, 0.01]} />
      <meshStandardMaterial color="#f7f5f0" roughness={0.3} />
    </mesh>
    {/* grubby finger marks around it */}
    <mesh position={[0, 0, 0.0005]}>
      <planeGeometry args={[0.16, 0.16]} />
      <meshBasicMaterial color="#000000" transparent opacity={0.07} depthWrite={false} />
    </mesh>
  </group>
);

/**
 * Bare bulb on its flex from a ceiling rose. Origin at the ceiling; hangs
 * `drop` metres. `on` 0..1 lights the bulb and the room.
 */
export const PendantBulb: React.FC<GroupProps & { on?: number; drop?: number; color?: string; intensity?: number; shadows?: boolean }> = ({
  on = 0,
  drop = 0.55,
  color = "#ffcf8a",
  intensity = 9,
  shadows = true,
  ...rest
}) => (
  <group {...rest}>
    <mesh position={[0, -0.015, 0]}>
      <cylinderGeometry args={[0.045, 0.05, 0.03, 20]} />
      <meshStandardMaterial color="#efece4" roughness={0.4} />
    </mesh>
    <mesh position={[0, -drop / 2, 0]}>
      <cylinderGeometry args={[0.004, 0.004, drop, 6]} />
      <meshStandardMaterial color="#efece4" roughness={0.5} />
    </mesh>
    <mesh position={[0, -drop - 0.03, 0]}>
      <cylinderGeometry args={[0.018, 0.02, 0.06, 14]} />
      <meshStandardMaterial color="#e9e4d8" roughness={0.4} />
    </mesh>
    <mesh position={[0, -drop - 0.1, 0]} userData={{ noBatch: true }}>
      <sphereGeometry args={[0.035, 20, 14]} />
      <meshStandardMaterial color="#f4efe2" emissive={color} emissiveIntensity={on * 3} roughness={0.2} toneMapped={on < 0.5} />
    </mesh>
    {on > 0.01 && (
      <pointLight
        position={[0, -drop - 0.16, 0]}
        color={color}
        intensity={intensity * on}
        distance={12}
        decay={1.5}
        castShadow={shadows}
        shadow-mapSize={[1024, 1024]}
        shadow-bias={-0.002}
      />
    )}
  </group>
);

/** Cream metal electricity meter box with a little window. Faces +z. */
export const MeterBox: React.FC<GroupProps> = (props) => (
  <group {...props}>
    <mesh castShadow>
      <boxGeometry args={[0.26, 0.34, 0.12]} />
      <meshStandardMaterial color="#d9d2c0" roughness={0.6} metalness={0.3} />
    </mesh>
    <mesh position={[0, 0.05, 0.061]}>
      <planeGeometry args={[0.14, 0.1]} />
      <meshStandardMaterial color="#1d2a24" roughness={0.1} emissive="#2fd06a" emissiveIntensity={0.15} />
    </mesh>
  </group>
);

/** Steel window grille with the diamond motif common on Nairobi flats. Faces +z, centred. */
export const DiamondGrille: React.FC<GroupProps & { w: number; h: number; color?: string }> = ({ w, h, color = "#e9e6df", ...rest }) => {
  const bars = Math.max(3, Math.round(w / 0.12));
  return (
    <group {...rest}>
      {Array.from({ length: bars + 1 }, (_, i) => (
        <mesh key={i} position={[-w / 2 + (i / bars) * w, 0, 0]}>
          <boxGeometry args={[0.014, h, 0.014]} />
          <meshStandardMaterial color={color} roughness={0.5} metalness={0.4} />
        </mesh>
      ))}
      {[-h / 2, h / 2].map((y) => (
        <mesh key={y} position={[0, y, 0]}>
          <boxGeometry args={[w, 0.02, 0.016]} />
          <meshStandardMaterial color={color} roughness={0.5} metalness={0.4} />
        </mesh>
      ))}
      {/* centre diamond */}
      <mesh position={[0, 0, 0.01]} rotation={[0, 0, Math.PI / 4]}>
        <torusGeometry args={[Math.min(w, h) * 0.2, 0.008, 4, 4]} />
        <meshStandardMaterial color={color} roughness={0.5} metalness={0.4} />
      </mesh>
    </group>
  );
};

export type { Vec3 };
