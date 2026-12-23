import { Bob } from "../characters/bob/Bob";
import { LightPool, type Vec3 } from "./kit";
import { PlasticChair, textTexture, tileTexture } from "./nairobi";

let hallTiles: ReturnType<typeof tileTexture> | null = null;
const getHallTiles = () => (hallTiles ??= tileTexture([1.6, 4.4], "#b9ab96", "#ad9e88"));
import { SetFrame, type Angle, type SetPreviewProps, useAngle } from "./preview";

// Shots 8-10 — inside the front door. Narrow hallway, door in the wall at
// z = 0, hallway runs to +z. Light leaks under the door from the landing;
// two feet stop outside and block it.

const BG = "#141218";
const W = 1.6; // hallway width
const H = 2.6;
const LEN = 4.2;

const Wall: React.FC<{ pos: Vec3; size: Vec3; color?: string }> = ({ pos, size, color = "#8f8a78" }) => (
  <mesh position={pos} receiveShadow castShadow>
    <boxGeometry args={size} />
    <meshStandardMaterial color={color} roughness={0.95} />
  </mesh>
);

const Chain: React.FC<{ engaged: number }> = ({ engaged }) => {
  // chain from the door plate to the frame track; slack when off
  const links = 9;
  return (
    <group>
      {Array.from({ length: links }, (_, i) => {
        const k = i / (links - 1);
        const x = 0.3 + k * 0.2;
        const sag = (1 - engaged) * Math.sin(k * Math.PI) * 0.12;
        const y = 1.52 + k * (0.04 * engaged) - sag - (1 - engaged) * k * 0.06;
        return (
          <mesh key={i} position={[x, y, 0.045]} rotation={[0, 0, i % 2 ? 0 : Math.PI / 2]}>
            <torusGeometry args={[0.011, 0.003, 6, 12]} />
            <meshStandardMaterial color="#b8b2a3" metalness={0.85} roughness={0.3} />
          </mesh>
        );
      })}
    </group>
  );
};

export const HallwaySet: React.FC<{ t: number; feet?: number; locks?: number; leak?: number }> = ({
  feet = 0,
  locks = 3,
  leak = 1,
}) => (
  <>
    <color attach="background" args={[BG]} />
    <hemisphereLight args={["#5a6070", "#1a161c", 0.6]} />
    {/* faint fill so hardware reads in close-ups */}
    <pointLight position={[0.35, 1.7, 0.9]} color="#aab6cc" intensity={1.6} distance={2.5} decay={1.5} />
    {/* cold spill from the living room at the far end */}
    <pointLight position={[0, 1.9, LEN + 0.6]} color="#8ea2c8" intensity={6} distance={7} decay={1.6} castShadow shadow-mapSize={[1024, 1024]} />

    {/* shell */}
    <mesh position={[0, -0.05, LEN / 2]} receiveShadow>
      <boxGeometry args={[W, 0.1, LEN + 0.4]} />
      <meshStandardMaterial map={getHallTiles()} roughness={0.35} />
    </mesh>
    <Wall pos={[0, H + 0.05, LEN / 2]} size={[W, 0.1, LEN + 0.4]} color="#5d5955" />
    <Wall pos={[-W / 2 - 0.05, H / 2, LEN / 2]} size={[0.1, H, LEN + 0.4]} />
    <Wall pos={[W / 2 + 0.05, H / 2, LEN / 2]} size={[0.1, H, LEN + 0.4]} />
    {/* door wall with opening x in [-0.5, 0.5], y in [0, 2.15] */}
    <Wall pos={[-0.65, H / 2, -0.05]} size={[0.3, H, 0.1]} />
    <Wall pos={[0.65, H / 2, -0.05]} size={[0.3, H, 0.1]} />
    <Wall pos={[0, (2.15 + H) / 2, -0.05]} size={[1.0, H - 2.15, 0.1]} />
    {/* skirting */}
    {[-1, 1].map((s) => (
      <Wall key={s} pos={[s * (W / 2 - 0.01), 0.06, LEN / 2]} size={[0.02, 0.12, LEN]} color="#2d2622" />
    ))}

    {/* two-tone paint: darker dado band on the side walls */}
    {[-1, 1].map((sx) => (
      <mesh key={sx} position={[sx * (W / 2 - 0.001), 0.55, LEN / 2]} rotation={[0, -sx * Math.PI / 2, 0]}>
        <planeGeometry args={[LEN + 0.4, 1.1]} />
        <meshStandardMaterial color="#5e6b58" roughness={0.6} />
      </mesh>
    ))}
    {/* steel security door with grille panels */}
    <mesh position={[0, 0.015 + 1.065, -0.02]} castShadow receiveShadow>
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
    {/* padlock hasp, Nairobi-style extra lock */}
    <mesh position={[0.4, 1.15, 0.04]}>
      <boxGeometry args={[0.06, 0.1, 0.02]} />
      <meshStandardMaterial color="#c9ad64" metalness={0.9} roughness={0.25} />
    </mesh>
    <mesh position={[0.4, 1.08, 0.05]} rotation={[Math.PI / 2, 0, 0]}>
      <torusGeometry args={[0.025, 0.006, 6, 14, Math.PI]} />
      <meshStandardMaterial color="#d8d4cc" metalness={0.9} roughness={0.2} />
    </mesh>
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
    {/* chain track on the frame */}
    <mesh position={[0.52, 1.56, 0.03]}>
      <boxGeometry args={[0.03, 0.12, 0.012]} />
      <meshStandardMaterial color="#b8b2a3" metalness={0.85} roughness={0.3} />
    </mesh>
    <Chain engaged={locks >= 1 ? 1 : 0} />

    {/* landing light leaking under the door */}
    <mesh position={[0, 0.004, -0.45]} rotation={[-Math.PI / 2, 0, 0]}>
      <planeGeometry args={[1.0, 0.8]} />
      <meshBasicMaterial color="#ffe8c2" toneMapped={false} />
    </mesh>
    <mesh position={[0, 0.008, -0.002]}>
      <boxGeometry args={[0.96, 0.012, 0.004]} />
      <meshBasicMaterial color="#fff1d6" toneMapped={false} transparent opacity={leak} />
    </mesh>
    <LightPool position={[0, 0.003, 0.32]} rotation={[-Math.PI / 2, 0, 0]} size={[1.5, 0.75]} color="#ffd9a0" opacity={0.5 * leak} />
    {/* feet outside + their shadow fingers on the inside floor */}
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

    {/* KARIBU doormat */}
    <mesh position={[0, 0.006, 0.45]} rotation={[-Math.PI / 2, 0, 0]}>
      <planeGeometry args={[0.85, 0.5]} />
      <meshStandardMaterial map={textTexture(["KARIBU"], "#6a4a2a", "#d8c49a", 256, 150)} roughness={1} />
    </mesh>
    {/* shoe rack + shoes */}
    <mesh position={[-W / 2 + 0.16, 0.2, 0.95]} castShadow receiveShadow>
      <boxGeometry args={[0.3, 0.04, 0.8]} />
      <meshStandardMaterial color="#5a3e28" />
    </mesh>
    {[0.7, 0.9, 1.1, 1.25].map((z, i) => (
      <mesh key={z} position={[-W / 2 + 0.16, i % 2 ? 0.26 : 0.04, z]} castShadow>
        <boxGeometry args={[0.1, 0.07, 0.26]} />
        <meshStandardMaterial color={["#e8e6e0", "#1a1a1a", "#6a3a1a", "#c8202a"][i]} roughness={0.6} />
      </mesh>
    ))}
    <PlasticChair position={[W / 2 - 0.3, 0, 2.2]} rotation={[0, -Math.PI / 2, 0]} color="#2c5aa0" />
    {/* coat hooks, key shelf, switch */}
    <mesh position={[-W / 2 + 0.02, 1.75, 1.4]}>
      <boxGeometry args={[0.03, 0.08, 0.7]} />
      <meshStandardMaterial color="#3a2a20" />
    </mesh>
    {[1.15, 1.4, 1.65].map((z, i) => (
      <group key={z}>
        <mesh position={[-W / 2 + 0.07, 1.72, z]} rotation={[0, 0, Math.PI / 2]}>
          <cylinderGeometry args={[0.01, 0.01, 0.1, 8]} />
          <meshStandardMaterial color="#b49a5a" metalness={0.8} roughness={0.3} />
        </mesh>
        {i === 1 && (
          <mesh position={[-W / 2 + 0.12, 1.35, z]} castShadow>
            <boxGeometry args={[0.12, 0.75, 0.42]} />
            <meshStandardMaterial color="#3d3f48" roughness={0.95} />
          </mesh>
        )}
      </group>
    ))}
    <mesh position={[W / 2 - 0.15, 0.85, 1.1]} castShadow receiveShadow>
      <boxGeometry args={[0.28, 0.04, 0.6]} />
      <meshStandardMaterial color="#3a2a20" />
    </mesh>
    <mesh position={[W / 2 - 0.02, 1.2, 0.35]}>
      <boxGeometry args={[0.02, 0.12, 0.08]} />
      <meshStandardMaterial color="#d8d4cc" />
    </mesh>
  </>
);

/* ---------------- preview ---------------- */

type HallAngle = Angle & { bob?: boolean; feetAt?: number; locks: (k: number) => number };

export const HALLWAY_ANGLES: HallAngle[] = [
  {
    label: "Shot 8 · Door shut · inside, medium, door centre",
    dur: 3,
    mood: 0.08,
    bob: true,
    locks: () => 0,
    from: { p: [0.15, 1.45, 3.6], l: [0, 1.25, 0.2], fov: 56 },
    to: { p: [0.1, 1.4, 3.0], l: [0, 1.25, 0.2], fov: 56 },
  },
  {
    label: "Shot 9 · Locks · ECU on the door edge",
    dur: 3,
    mood: 0.08,
    locks: (k) => Math.min(3, Math.floor(k * 3.4)),
    from: { p: [0.08, 1.32, 0.55], l: [0.45, 1.3, 0.03], fov: 44 },
    to: { p: [0.12, 1.3, 0.5], l: [0.45, 1.22, 0.03], fov: 44 },
  },
  {
    label: "Shot 10 · Under the door · floor level",
    dur: 3.5,
    mood: 0.1,
    feetAt: 0.3,
    locks: () => 3,
    from: { p: [0.05, 0.06, 1.5], l: [0, 0.03, 0], fov: 46 },
    to: { p: [0.04, 0.055, 1.15], l: [0, 0.03, 0], fov: 46 },
  },
];

export const HallwayPreview: React.FC<SetPreviewProps> = (props) => {
  const { angle, cam, mood, t, k } = useAngle(HALLWAY_ANGLES);
  const feet = angle.feetAt !== undefined && k > angle.feetAt ? 1 : 0;
  return (
    <SetFrame title="THE DOOR" cam={cam} mood={mood} t={t} label={angle.label} background={BG} props={props}>
      <HallwaySet t={t} feet={feet} locks={angle.locks(k)} />
      {angle.bob && <Bob mood={mood} t={t} position={[0, 0, 0.34]} lean={0.12} headPitch={-0.15} hat="fedora" fist={false} />}
    </SetFrame>
  );
};
