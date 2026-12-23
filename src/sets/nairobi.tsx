import type { ThreeElements } from "@react-three/fiber";
import { useMemo } from "react";
import { random } from "remotion";
import * as THREE from "three";
import { Person } from "./people";
import type { Vec3 } from "./kit";

// Street dressing for Nairobi's CBD, from walking-tour footage and photos:
// graffiti matatus, yellow taxis, boda bodas, hawker stalls under big
// umbrellas, painted shop signboards and awnings, palms + pines + leafy
// trees, white bollards, black-and-white kerbs and interlocking brick pavers.
// Signs and liveries are invented: no real brands.

type GroupProps = Omit<ThreeElements["group"], "children">;
const R = (seed: string) => random(seed);
const pick = <T,>(arr: readonly T[], seed: string) => arr[Math.floor(R(seed) * arr.length)];

const canvasTex = (w: number, h: number, draw: (x: CanvasRenderingContext2D) => void, repeat?: [number, number]) => {
  const c = document.createElement("canvas");
  c.width = w;
  c.height = h;
  draw(c.getContext("2d")!);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  if (repeat) {
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.repeat.set(...repeat);
  }
  return t;
};
const texCache = new Map<string, THREE.Texture>();
const cached = (key: string, make: () => THREE.Texture) => {
  let t = texCache.get(key);
  if (!t) {
    t = make();
    texCache.set(key, t);
  }
  return t;
};

/* ---------------- ground ---------------- */

/** Interlocking brick pavers (sidewalks). 1 tile = 2 m. */
export const paverTexture = (repeat: [number, number]) => {
  const base = cached("pavers", () =>
    canvasTex(256, 256, (x) => {
      x.fillStyle = "#5e4a42";
      x.fillRect(0, 0, 256, 256);
      const cols = ["#6b5249", "#5a4640", "#74594d", "#55443f", "#666062"];
      for (let r = 0; r < 16; r++)
        for (let c = 0; c < 8; c++) {
          const off = r % 2 ? 16 : 0;
          x.fillStyle = cols[Math.floor(R(`pv${r}-${c}`) * cols.length)];
          x.fillRect(c * 32 + off + 1, r * 16 + 1, 30, 14);
        }
    }),
  );
  const t = base.clone();
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(...repeat);
  t.needsUpdate = true;
  return t;
};

/** Kerb painted in black/white blocks. Runs along z. */
export const Kerb: React.FC<GroupProps & { length: number }> = ({ length, ...rest }) => {
  const tex = useMemo(() => {
    const t = cached("kerb", () =>
      canvasTex(64, 8, (x) => {
        x.fillStyle = "#ece9e2";
        x.fillRect(0, 0, 64, 8);
        x.fillStyle = "#1b1b1d";
        x.fillRect(32, 0, 32, 8);
      }),
    ).clone();
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.repeat.set(length / 2, 1);
    t.needsUpdate = true;
    return t;
  }, [length]);
  return (
    <group {...rest}>
      <mesh position={[0, 0.1, 0]} rotation={[0, Math.PI / 2, 0]} receiveShadow castShadow>
        <boxGeometry args={[length, 0.2, 0.22]} />
        <meshStandardMaterial map={tex} roughness={0.7} />
      </mesh>
    </group>
  );
};

/* ---------------- signboards + shopfronts ---------------- */

// Invented Kenyan shop names (no real businesses): [name, what they sell].
const SIGNS = [
  ["MAMA NJERI", "GROCERIES & CEREALS"],
  ["KINYOZI", "SHAVE · FADE · DESIGN"],
  ["WANJIKU", "SALON & KINYOZI"],
  ["OTIENO", "HARDWARE LTD"],
  ["KAMAU & SONS", "WHOLESALERS"],
  ["AKINYI", "BOUTIQUE"],
  ["DUKA LA DAWA", "CHEMIST"],
  ["BARAKA", "ELECTRONICS"],
  ["NEEMA", "BEAUTY PARLOUR"],
  ["KIBE", "HOTEL & BUTCHERY"],
  ["MUTUA", "PHOTO STUDIO"],
  ["WAMBUI", "TAILORING"],
  ["RIZIKI", "GENERAL SHOP"],
  ["UPENDO", "CYBER & PRINTING"],
  ["AMANI", "BOOKSHOP"],
  ["FUNDI WA SIMU", "PHONE REPAIR"],
  ["MTUMBA CORNER", "BEI POA · FRESH BALES"],
  ["MOTURAAA", "MUTURA · SMOKIE · NYAMA"],
  ["CHAPATI CORNER", "CAFE"],
  ["MANDAZI", "BAKERY"],
  ["NYAMA CHOMA", "JOINT"],
  ["WAFULA", "SHOES"],
  ["CHEPKOECH", "OPTICIANS"],
  ["OMONDI", "TRAVEL & TOURS"],
  ["MWANGI", "UNIFORMS"],
  ["SHUJAA", "FOREX BUREAU"],
  ["M-PESA", "AGENT · DEPOSIT · WITHDRAW"],
  ["M-PESA", "AIRTIME · SIM REGISTRATION"],
  ["MAMA MBOGA", "FRESH VEGETABLES"],
  ["SMOKIE PASUA", "& MAYAI"],
] as const;
const MPESA_GREEN = "#3fa535";
const SIGN_COLS = [
  ["#c8202a", "#ffffff"], ["#f2c230", "#1a1a1a"], ["#1d4f9c", "#ffffff"], ["#1e7a3c", "#ffffff"],
  ["#ffffff", "#c8202a"], ["#e8641c", "#ffffff"], ["#6a2b86", "#ffffff"], ["#111111", "#f2c230"],
] as const;

const signTex = (text: string, bg: string, fg: string) =>
  cached(`sign|${text}|${bg}`, () =>
    canvasTex(512, 110, (x) => {
      const [name, sub] = text.split("|");
      x.fillStyle = bg;
      x.fillRect(0, 0, 512, 110);
      x.strokeStyle = "rgba(0,0,0,.25)";
      x.lineWidth = 6;
      x.strokeRect(3, 3, 506, 104);
      x.fillStyle = fg;
      x.textAlign = "center";
      x.textBaseline = "middle";
      x.font = "900 50px Archivo, Impact, Arial Black, sans-serif";
      x.fillText(name, 256, sub ? 42 : 56, 480);
      if (sub) {
        x.font = "800 26px Archivo, Impact, Arial Black, sans-serif";
        x.fillText(sub, 256, 86, 470);
      }
    }),
  );

const edge = new THREE.MeshStandardMaterial({ color: "#222222", roughness: 0.8 });
const signMatCache = new Map<string, THREE.Material[]>();
const signMats = (text: string, bg: string, fg: string) => {
  const k = `${text}|${bg}|${fg}`;
  let m = signMatCache.get(k);
  if (!m) {
    const t = signTex(text, bg, fg);
    const face = new THREE.MeshStandardMaterial({ map: t, emissive: "#ffffff", emissiveMap: t, emissiveIntensity: 0.18, roughness: 0.6 });
    m = [edge, edge, edge, edge, face, edge];
    signMatCache.set(k, m);
  }
  return m;
};

const boardTex = (text: string, bg: string, fg: string) =>
  cached(`board|${text}|${bg}`, () =>
    canvasTex(256, 180, (x) => {
      const [a, b] = text.split("|");
      x.fillStyle = bg;
      x.fillRect(0, 0, 256, 180);
      x.fillStyle = "#ffffff";
      x.fillRect(8, 8, 240, 164);
      x.fillStyle = bg;
      x.fillRect(14, 14, 228, 152);
      x.fillStyle = fg;
      x.textAlign = "center";
      x.textBaseline = "middle";
      x.font = "900 34px Archivo, Impact, Arial Black, sans-serif";
      x.fillText(a, 128, 62, 225);
      x.font = "800 22px Archivo, Impact, Arial Black, sans-serif";
      x.fillText(b ?? "", 128, 118, 225);
    }),
  );
const boardCache = new Map<string, THREE.Material[]>();
const boardMats = (text: string, bg: string, fg: string) => {
  const k = `${text}|${bg}`;
  let m = boardCache.get(k);
  if (!m) {
    const t = boardTex(text, bg, fg);
    const face = new THREE.MeshStandardMaterial({ map: t, emissive: "#ffffff", emissiveMap: t, emissiveIntensity: 0.15, roughness: 0.6 });
    m = [edge, edge, edge, edge, face, edge];
    boardCache.set(k, m);
  }
  return m;
};

/**
 * Ground-floor shops along a facade. Local frame: facade plane at x = 0,
 * street toward +x, shops run along z from 0 to `length`.
 */
export const ShopRow: React.FC<GroupProps & { length: number; seed: string; floorH?: number }> = ({ length, seed, floorH = 4, ...rest }) => {
  const shops = useMemo(() => {
    const out: { z: number; w: number; text: string; bg: string; fg: string; awning: string | null; lit: number; open: boolean; till: number; airtime: boolean }[] = [];
    let z = 0.3;
    let i = 0;
    while (z < length - 2) {
      const w = Math.min(length - z - 0.3, 3 + R(`${seed}w${i}`) * 3);
      const sign = pick(SIGNS, `${seed}t${i}`);
      const [bg, fg] = sign[0] === "M-PESA" ? [MPESA_GREEN, "#ffffff"] : pick(SIGN_COLS, `${seed}c${i}`);
      out.push({
        z,
        w,
        text: sign.join("|"),
        till: R(`${seed}till${i}`) < 0.45 ? 100000 + Math.floor(R(`${seed}tn${i}`) * 899999) : 0,
        airtime: R(`${seed}air${i}`) < 0.2,
        bg,
        fg,
        awning: R(`${seed}a${i}`) < 0.45 ? pick(["#b8312a", "#1f5aa8", "#e0b02c", "#2d7a46", "#e7e2d6"], `${seed}ac${i}`) : null,
        lit: 0.5 + R(`${seed}l${i}`) * 0.8,
        open: R(`${seed}o${i}`) < 0.75,
      });
      z += w + 0.25;
      i++;
    }
    return out;
  }, [length, seed]);
  return (
    <group {...rest}>
      {/* plinth / columns band */}
      <mesh position={[0.05, floorH / 2, length / 2]} receiveShadow>
        <boxGeometry args={[0.1, floorH, length]} />
        <meshStandardMaterial color="#3a3836" roughness={0.9} />
      </mesh>
      {shops.map((s, i) => (
        <group key={i} position={[0, 0, s.z + s.w / 2]}>
          {/* shop interior glow */}
          <mesh position={[0.11, 1.35, 0]} rotation={[0, Math.PI / 2, 0]}>
            <planeGeometry args={[s.w - 0.3, 2.5]} />
            <meshStandardMaterial
              color={s.open ? "#f1dcb4" : "#4a4c52"}
              emissive={s.open ? "#ffd8a0" : "#000000"}
              emissiveIntensity={s.open ? s.lit : 0}
              roughness={0.4}
            />
          </mesh>
          {!s.open && (
            <mesh position={[0.12, 1.35, 0]} rotation={[0, Math.PI / 2, 0]}>
              <planeGeometry args={[s.w - 0.3, 2.5]} />
              <meshStandardMaterial color="#6b6e74" metalness={0.6} roughness={0.5} />
            </mesh>
          )}
          {/* signboard */}
          <mesh position={[0.18, 3.05, 0]} rotation={[0, Math.PI / 2, 0]} castShadow material={signMats(s.text, s.bg, s.fg)}>
            <boxGeometry args={[s.w - 0.1, 0.75, 0.06]} />
          </mesh>
          {/* Lipa na M-Pesa till board / airtime board beside the door */}
          {s.till > 0 && (
            <mesh position={[0.14, 1.55, s.w / 2 - 0.45]} rotation={[0, Math.PI / 2, 0]} material={boardMats(`LIPA NA M-PESA|BUY GOODS TILL NO. ${s.till}`, MPESA_GREEN, "#ffffff")}>
              <boxGeometry args={[0.6, 0.42, 0.03]} />
            </mesh>
          )}
          {s.airtime && (
            <mesh position={[0.14, 1.0, -s.w / 2 + 0.45]} rotation={[0, Math.PI / 2, 0]} material={boardMats("AIRTIME|SOLD HERE", "#f2c230", "#1a1a1a")}>
              <boxGeometry args={[0.55, 0.34, 0.03]} />
            </mesh>
          )}
          {/* awning */}
          {s.awning && (
            <mesh position={[0.75, 2.55, 0]} rotation={[0, 0, -0.32]} castShadow receiveShadow>
              <boxGeometry args={[1.5, 0.04, s.w - 0.1]} />
              <meshStandardMaterial color={s.awning} roughness={0.8} />
            </mesh>
          )}
        </group>
      ))}
    </group>
  );
};

/* ---------------- vehicles ---------------- */

const LIVERY_WORDS = ["MANZE", "MASTERPIECE", "GENGETONE", "SHUJAA", "MTAANI", "BABA YAO", "VUMA", "RIZIKI", "MAKANGA", "NI SISI", "SANYA", "KIBANDA"];
const LIVERY_BASE = ["#5b2a86", "#1f8f4e", "#1c5fbf", "#d8282d", "#f0c419", "#111111", "#e9e6df"];

const liveryTex = (seed: string) =>
  cached(`livery|${seed}`, () =>
    canvasTex(512, 160, (x) => {
      const base = pick(LIVERY_BASE, `${seed}b`);
      x.fillStyle = base;
      x.fillRect(0, 0, 512, 160);
      // spray blobs and stripes
      for (let i = 0; i < 9; i++) {
        x.fillStyle = pick(["#ff2e88", "#00d1ff", "#ffe600", "#7cff4f", "#ff7a00", "#ffffff", "#9b5bff"], `${seed}s${i}`);
        x.globalAlpha = 0.85;
        x.beginPath();
        const cx = R(`${seed}x${i}`) * 512;
        const cy = R(`${seed}y${i}`) * 160;
        x.ellipse(cx, cy, 30 + R(`${seed}r${i}`) * 90, 12 + R(`${seed}q${i}`) * 40, R(`${seed}a${i}`) * 3, 0, Math.PI * 2);
        x.fill();
      }
      x.globalAlpha = 1;
      for (let i = 0; i < 3; i++) {
        x.fillStyle = pick(["#ffffff", "#111111", "#ffe600", "#00d1ff"], `${seed}st${i}`);
        x.fillRect(0, 120 + i * 9, 512, 5);
      }
      // a faceless portrait silhouette, graffiti style
      x.fillStyle = "rgba(0,0,0,.75)";
      x.beginPath();
      x.ellipse(400, 70, 34, 44, 0, 0, Math.PI * 2);
      x.fill();
      x.fillRect(360, 100, 80, 60);
      // nickname
      x.font = "italic 900 58px Archivo, Impact, Arial Black, sans-serif";
      x.lineWidth = 10;
      x.strokeStyle = "#111";
      x.fillStyle = pick(["#ffffff", "#ffe600", "#7cff4f", "#00d1ff"], `${seed}f`);
      const word = pick(LIVERY_WORDS, `${seed}w`);
      x.strokeText(word, 20, 82, 340);
      x.fillText(word, 20, 82, 340);
    }),
  );

const Wheels: React.FC<{ zs: number[]; halfW: number; r?: number }> = ({ zs, halfW, r = 0.38 }) => (
  <>
    {zs.flatMap((z) =>
      [-1, 1].map((s) => (
        <mesh key={`${z}${s}`} position={[s * halfW, r, z]} rotation={[0, 0, Math.PI / 2]} castShadow>
          <cylinderGeometry args={[r, r, 0.26, 16]} />
          <meshStandardMaterial color="#121214" roughness={0.8} />
        </mesh>
      )),
    )}
  </>
);

const matatuCache = new Map<string, THREE.Material[]>();
const matatuMats = (seed: string) => {
  let m = matatuCache.get(seed);
  if (!m) {
    const side = new THREE.MeshStandardMaterial({ map: liveryTex(seed), roughness: 0.35, metalness: 0.2 });
    const end = new THREE.MeshStandardMaterial({ color: pick(LIVERY_BASE, `${seed}b`), roughness: 0.35 });
    m = [side, side, new THREE.MeshStandardMaterial({ color: "#d9d6cf", roughness: 0.6 }), edge, end, end];
    matatuCache.set(seed, m);
  }
  return m;
};

/** 33-seater matatu with graffiti sides and an underglow. Faces +z. */
export const Matatu: React.FC<GroupProps & { seed: string }> = ({ seed, ...rest }) => {
  const glow = pick(["#b04bff", "#00e1ff", "#ff2e88", "#3dff6a"], `${seed}g`);
  const L = 7.2;
  return (
    <group {...rest}>
      <mesh position={[0, 1.55, 0]} castShadow receiveShadow material={matatuMats(seed)}>
        <boxGeometry args={[2.3, 2.3, L]} />
      </mesh>
      {/* window band */}
      {[-1, 1].map((s) => (
        <mesh key={s} position={[s * 1.155, 2.05, -0.3]}>
          <boxGeometry args={[0.02, 0.75, L - 1.8]} />
          <meshStandardMaterial color="#14181e" roughness={0.1} metalness={0.5} />
        </mesh>
      ))}
      <mesh position={[0, 1.95, L / 2 + 0.01]} rotation={[-0.08, 0, 0]}>
        <boxGeometry args={[2.1, 1.05, 0.02]} />
        <meshStandardMaterial color="#14181e" roughness={0.1} metalness={0.5} />
      </mesh>
      {[-0.8, 0.8].map((x) => (
        <mesh key={x} position={[x, 0.75, L / 2 + 0.01]}>
          <boxGeometry args={[0.4, 0.16, 0.02]} />
          <meshBasicMaterial color="#fff6e0" toneMapped={false} />
        </mesh>
      ))}
      {[-0.85, 0.85].map((x) => (
        <mesh key={x} position={[x, 0.85, -L / 2 - 0.01]}>
          <boxGeometry args={[0.28, 0.2, 0.02]} />
          <meshBasicMaterial color="#ff2a1a" toneMapped={false} />
        </mesh>
      ))}
      <mesh position={[0, 0.3, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[2.6, L + 0.4]} />
        <meshBasicMaterial color={glow} transparent opacity={0.55} toneMapped={false} blending={THREE.AdditiveBlending} depthWrite={false} />
      </mesh>
      <Wheels zs={[2.4, -2.3]} halfW={1.0} r={0.45} />
    </group>
  );
};

/** Saloon car; yellow = taxi. Faces +z. */
export const Car: React.FC<GroupProps & { color: string; taxi?: boolean }> = ({ color, taxi, ...rest }) => (
  <group {...rest}>
    <mesh position={[0, 0.62, 0]} castShadow receiveShadow>
      <boxGeometry args={[1.75, 0.65, 4.4]} />
      <meshStandardMaterial color={color} roughness={0.3} metalness={0.45} />
    </mesh>
    <mesh position={[0, 1.15, -0.25]} castShadow>
      <boxGeometry args={[1.55, 0.5, 2.2]} />
      <meshStandardMaterial color="#15191f" roughness={0.12} metalness={0.6} />
    </mesh>
    {taxi && (
      <mesh position={[0, 0.7, 0]}>
        <boxGeometry args={[1.77, 0.08, 4.42]} />
        <meshStandardMaterial color="#111" />
      </mesh>
    )}
    {[-0.6, 0.6].map((x) => (
      <group key={x}>
        <mesh position={[x, 0.66, 2.21]}>
          <boxGeometry args={[0.34, 0.12, 0.02]} />
          <meshBasicMaterial color="#fff6e0" toneMapped={false} />
        </mesh>
        <mesh position={[x, 0.72, -2.21]}>
          <boxGeometry args={[0.3, 0.12, 0.02]} />
          <meshBasicMaterial color="#ff2a1a" toneMapped={false} />
        </mesh>
      </group>
    ))}
    <Wheels zs={[1.35, -1.35]} halfW={0.8} r={0.33} />
  </group>
);

/** Boda boda motorbike taxi with rider. Faces +z. */
export const Boda: React.FC<GroupProps & { seed: string }> = ({ seed, ...rest }) => {
  const body = pick(["#c8202a", "#111111", "#1d4f9c"], `${seed}b`);
  const vest = pick(["#e8ff3a", "#ff7a00", "#2a2a2a"], `${seed}v`);
  return (
    <group {...rest}>
      {[0.65, -0.65].map((z) => (
        <mesh key={z} position={[0, 0.32, z]} rotation={[0, Math.PI / 2, 0]} castShadow>
          <torusGeometry args={[0.28, 0.07, 8, 18]} />
          <meshStandardMaterial color="#111" roughness={0.8} />
        </mesh>
      ))}
      <mesh position={[0, 0.62, 0]} castShadow>
        <boxGeometry args={[0.3, 0.35, 1.2]} />
        <meshStandardMaterial color={body} roughness={0.4} metalness={0.3} />
      </mesh>
      <mesh position={[0, 0.85, -0.2]} castShadow>
        <boxGeometry args={[0.32, 0.12, 0.9]} />
        <meshStandardMaterial color="#1a1a1a" roughness={0.7} />
      </mesh>
      <mesh position={[0, 1.05, 0.62]} rotation={[0, 0, Math.PI / 2]}>
        <cylinderGeometry args={[0.02, 0.02, 0.75, 6]} />
        <meshStandardMaterial color="#222" metalness={0.6} />
      </mesh>
      <mesh position={[0, 0.85, 0.75]}>
        <boxGeometry args={[0.16, 0.1, 0.03]} />
        <meshBasicMaterial color="#fff6e0" toneMapped={false} />
      </mesh>
      {/* rider: torso, head + helmet, thighs forward, arms to bars */}
      <mesh position={[0, 1.3, -0.1]} rotation={[0.25, 0, 0]} castShadow>
        <capsuleGeometry args={[0.17, 0.3, 4, 10]} />
        <meshStandardMaterial color={vest} roughness={0.8} />
      </mesh>
      <mesh position={[0, 1.72, 0.0]} castShadow>
        <sphereGeometry args={[0.15, 14, 10]} />
        <meshStandardMaterial color="#1a1a1a" roughness={0.3} metalness={0.3} />
      </mesh>
      {[-1, 1].map((s) => (
        <group key={s}>
          <mesh position={[s * 0.13, 0.95, 0.15]} rotation={[Math.PI / 2 - 0.2, 0, 0]} castShadow>
            <capsuleGeometry args={[0.07, 0.38, 4, 8]} />
            <meshStandardMaterial color="#26282e" roughness={0.9} />
          </mesh>
          <mesh position={[s * 0.24, 1.25, 0.3]} rotation={[1.1, 0, 0]} castShadow>
            <capsuleGeometry args={[0.05, 0.45, 4, 8]} />
            <meshStandardMaterial color={vest} roughness={0.8} />
          </mesh>
        </group>
      ))}
    </group>
  );
};

/* ---------------- sidewalk life ---------------- */

/** Hawker stall: table of goods under a big umbrella, vendor standing. Faces +z. */
export const Stall: React.FC<GroupProps & { seed: string }> = ({ seed, ...rest }) => {
  const canopyCols = pick(
    [["#c8202a", "#f2f0ea"], ["#1d4f9c", "#f2c230"], ["#1e7a3c", "#f2f0ea"], ["#e8641c", "#3a2c7a"]] as const,
    `${seed}u`,
  );
  return (
    <group {...rest}>
      <mesh position={[0, 0.8, 0]} castShadow receiveShadow>
        <boxGeometry args={[1.5, 0.06, 0.8]} />
        <meshStandardMaterial color="#6a5240" roughness={0.8} />
      </mesh>
      {[-0.65, 0.65].flatMap((x) =>
        [-0.32, 0.32].map((z) => (
          <mesh key={`${x}${z}`} position={[x, 0.4, z]}>
            <boxGeometry args={[0.04, 0.8, 0.04]} />
            <meshStandardMaterial color="#3a2c22" />
          </mesh>
        )),
      )}
      {Array.from({ length: 10 }, (_, i) => (
        <mesh key={i} position={[-0.6 + (i % 5) * 0.3, 0.88, -0.18 + Math.floor(i / 5) * 0.34]} castShadow>
          <boxGeometry args={[0.24, 0.1 + R(`${seed}g${i}`) * 0.12, 0.26]} />
          <meshStandardMaterial color={pick(["#d8a23a", "#3b8a4a", "#c8302a", "#e9e4da", "#2c5aa0", "#7a4a8a"], `${seed}gc${i}`)} roughness={0.8} />
        </mesh>
      ))}
      <mesh position={[0, 1.25, 0]}>
        <cylinderGeometry args={[0.02, 0.02, 2.5, 6]} />
        <meshStandardMaterial color="#cfcac0" />
      </mesh>
      {[0, 1].map((k) => (
        <mesh key={k} position={[0, 2.45 + k * 0.005, 0]} rotation={[0, k * (Math.PI / 6), 0]} castShadow>
          <coneGeometry args={[1.25, 0.38, 6, 1, true]} />
          <meshStandardMaterial color={canopyCols[k]} roughness={0.6} side={THREE.DoubleSide} />
        </mesh>
      ))}
      <Person position={[0, 0, -0.75]} h={1.68} top={pick(["#c8202a", "#1d4f9c", "#e8641c", "#3a3d46"], `${seed}vt`)} bottom="#2c2f38" scarf={R(`${seed}sc`) < 0.5 ? "#e8641c" : undefined} />
    </group>
  );
};

/** Green M-Pesa agent kiosk with an attendant. Faces +z (window side). */
export const MpesaKiosk: React.FC<GroupProps & { seed: string }> = ({ seed, ...rest }) => (
  <group {...rest}>
    <mesh position={[0, 1.2, 0]} castShadow receiveShadow>
      <boxGeometry args={[1.8, 2.4, 1.3]} />
      <meshStandardMaterial color={MPESA_GREEN} roughness={0.6} />
    </mesh>
    <mesh position={[0, 1.45, 0.66]}>
      <boxGeometry args={[1.4, 0.8, 0.02]} />
      <meshStandardMaterial color="#e9f2e3" emissive="#fff3d6" emissiveIntensity={0.7} />
    </mesh>
    <mesh position={[0, 0.95, 0.8]} castShadow>
      <boxGeometry args={[1.6, 0.06, 0.32]} />
      <meshStandardMaterial color="#e8e6e0" />
    </mesh>
    <mesh position={[0, 2.65, 0.1]} castShadow material={signMats("M-PESA|AGENT · DEPOSIT · WITHDRAW", MPESA_GREEN, "#ffffff")}>
      <boxGeometry args={[2.0, 0.5, 0.06]} />
    </mesh>
    <mesh position={[0.92, 1.6, 0.2]} rotation={[0, Math.PI / 2, 0]} material={boardMats(`LIPA NA M-PESA|TILL NO. ${100000 + Math.floor(R(`${seed}k`) * 899999)}`, MPESA_GREEN, "#ffffff")}>
      <boxGeometry args={[0.7, 0.5, 0.03]} />
    </mesh>
    <Person position={[0, 0, 0]} h={1.66} top={pick(["#e8e6e0", MPESA_GREEN, "#24262c"], `${seed}p`)} skin={pick(["#3b2419", "#4a2f22", "#5a3a28"], `${seed}s`)} />
  </group>
);

/** Smokie pasua cart: glass display box on wheels. Faces +z. */
export const SmokieCart: React.FC<GroupProps & { seed: string }> = ({ seed, ...rest }) => (
  <group {...rest}>
    <mesh position={[0, 0.95, 0]} castShadow>
      <boxGeometry args={[1.1, 0.5, 0.6]} />
      <meshStandardMaterial color="#c8202a" roughness={0.4} metalness={0.2} />
    </mesh>
    <mesh position={[0, 1.38, 0]}>
      <boxGeometry args={[1.0, 0.36, 0.5]} />
      <meshStandardMaterial color="#e8d9b5" emissive="#ffcf8a" emissiveIntensity={0.5} transparent opacity={0.85} />
    </mesh>
    {[-0.4, 0.4].map((x) => (
      <mesh key={x} position={[x, 0.2, 0.32]} rotation={[0, 0, Math.PI / 2]} castShadow>
        <cylinderGeometry args={[0.2, 0.2, 0.06, 14]} />
        <meshStandardMaterial color="#1a1a1a" />
      </mesh>
    ))}
    <mesh position={[0, 1.8, 0]} material={boardMats("SMOKIE|PASUA · MAYAI", "#c8202a", "#ffffff")}>
      <boxGeometry args={[0.7, 0.45, 0.03]} />
    </mesh>
    <Person position={[0, 0, -0.65]} h={1.7} top={pick(["#e8e6e0", "#c8202a", "#1f2b44"], `${seed}t`)} />
  </group>
);

/** Newspaper vendor: papers laid out on a low rack. Faces +z. */
export const NewsStand: React.FC<GroupProps & { seed: string }> = ({ seed, ...rest }) => (
  <group {...rest}>
    <mesh position={[0, 0.55, 0]} rotation={[-0.5, 0, 0]} castShadow>
      <boxGeometry args={[1.4, 0.04, 0.8]} />
      <meshStandardMaterial color="#5a4636" />
    </mesh>
    {Array.from({ length: 8 }, (_, i) => (
      <mesh key={i} position={[-0.52 + (i % 4) * 0.35, 0.6 + Math.floor(i / 4) * 0.17, -0.1 - Math.floor(i / 4) * 0.28]} rotation={[-0.5, 0, 0]}>
        <boxGeometry args={[0.3, 0.01, 0.36]} />
        <meshStandardMaterial color={i % 3 === 0 ? "#e9e4d8" : i % 3 === 1 ? "#f0ece2" : "#d8d2c4"} emissive="#ffffff" emissiveIntensity={0.05} />
      </mesh>
    ))}
    <Person position={[0.9, 0, -0.3]} h={1.74} top={pick(["#3a3d46", "#5a1f28", "#4c5238"], `${seed}t`)} headDown={0.3} />
  </group>
);

/** Roast-maize vendor: charcoal jiko with glowing coals, cobs and smoke. */
export const MaizeRoaster: React.FC<GroupProps & { seed: string; t?: number; mutura?: boolean }> = ({ seed, t = 0, mutura = false, ...rest }) => (
  <group {...rest}>
    <mesh position={[0, 0.25, 0]} castShadow>
      <cylinderGeometry args={[0.28, 0.2, 0.5, 14]} />
      <meshStandardMaterial color="#3a3a3c" metalness={0.5} roughness={0.6} />
    </mesh>
    <mesh position={[0, 0.51, 0]} rotation={[-Math.PI / 2, 0, 0]}>
      <circleGeometry args={[0.26, 16]} />
      <meshBasicMaterial color="#ff6a1a" toneMapped={false} />
    </mesh>
    {Array.from({ length: 5 }, (_, i) => (
      <mesh key={i} position={[-0.18 + i * 0.09, 0.56, 0]} rotation={[Math.PI / 2, 0, 0]} castShadow>
        <capsuleGeometry args={[mutura ? 0.035 : 0.03, mutura ? 0.3 : 0.18, 4, 8]} />
        <meshStandardMaterial color={mutura ? (i % 2 ? "#4a2418" : "#5e2e1c") : i % 2 ? "#d9a63a" : "#b87a2a"} roughness={mutura ? 0.35 : 0.7} />
      </mesh>
    ))}
    {Array.from({ length: 6 }, (_, i) => {
      const k = (((t * 0.35 + i / 6) % 1) + 1) % 1;
      return (
        <mesh key={`s${i}`} position={[Math.sin(i * 2.1 + t) * 0.12 * k, 0.65 + k * 1.4, Math.cos(i * 1.7) * 0.08 * k]} scale={0.1 + k * 0.28}>
          <sphereGeometry args={[1, 10, 8]} />
          <meshStandardMaterial color="#d9d6d2" transparent opacity={0.28 * (1 - k)} depthWrite={false} />
        </mesh>
      );
    })}
    {mutura && (
      <mesh position={[0, 1.55, -0.2]} material={boardMats("MOTURAAA|MUTURA · SMOKIE", "#1a1a1a", "#f2c230")}>
        <boxGeometry args={[0.8, 0.5, 0.03]} />
      </mesh>
    )}
    <Person position={[0.1, 0, -0.55]} h={1.62} top={pick(["#5a1f28", "#2c5aa0", "#4c5238"], `${seed}t`)} skirt="#3a2c22" scarf={pick(["#e8641c", "#c8202a", "#e0b02c"], `${seed}s`)} headDown={0.35} />
  </group>
);

/** Mama mboga: low table of tomatoes, onions and sukuma, basins at her feet. */
export const MamaMboga: React.FC<GroupProps & { seed: string }> = ({ seed, ...rest }) => (
  <group {...rest}>
    <mesh position={[0, 0.5, 0]} castShadow receiveShadow>
      <boxGeometry args={[1.3, 0.05, 0.75]} />
      <meshStandardMaterial color="#6a5240" />
    </mesh>
    {[-0.6, 0.6].flatMap((x) => [-0.32, 0.32].map((z) => (
      <mesh key={`${x}${z}`} position={[x, 0.25, z]}>
        <boxGeometry args={[0.04, 0.5, 0.04]} />
        <meshStandardMaterial color="#3a2c22" />
      </mesh>
    )))}
    {Array.from({ length: 6 }, (_, i) => {
      const col = ["#c8302a", "#9a5a8a", "#2f6a2c", "#c8302a", "#d8a23a", "#2f6a2c"][i];
      return (
        <group key={i} position={[-0.45 + (i % 3) * 0.45, 0.56, -0.18 + Math.floor(i / 3) * 0.36]}>
          {Array.from({ length: 5 }, (_, j) => (
            <mesh key={j} position={[(j % 3) * 0.07 - 0.07, Math.floor(j / 3) * 0.06, (j % 2) * 0.06 - 0.03]} castShadow>
              <sphereGeometry args={[col === "#2f6a2c" ? 0.07 : 0.045, 8, 6]} />
              <meshStandardMaterial color={col} roughness={0.6} />
            </mesh>
          ))}
        </group>
      );
    })}
    {[-0.4, 0.3].map((x, i) => (
      <mesh key={x} position={[x, 0.08, 0.6]}>
        <cylinderGeometry args={[0.26, 0.2, 0.16, 16, 1, true]} />
        <meshStandardMaterial color={i ? "#2c5aa0" : "#c8202a"} side={THREE.DoubleSide} />
      </mesh>
    ))}
    <Person position={[0, 0, -0.75]} h={1.6} top={pick(["#d2691e", "#7a2a6a", "#1e7a3c"], `${seed}t`)} skirt={pick(["#c8202a", "#2c5aa0"], `${seed}k`)} scarf="#e0b02c" />
  </group>
);

/** Mkokoteni: two-wheeled handcart piled with sacks, a man pushing. Faces +z. */
export const Mkokoteni: React.FC<GroupProps & { seed: string; walk?: number }> = ({ seed, walk, ...rest }) => (
  <group {...rest}>
    <mesh position={[0, 0.75, 0.6]} rotation={[0.08, 0, 0]} castShadow receiveShadow>
      <boxGeometry args={[1.2, 0.06, 2.2]} />
      <meshStandardMaterial color="#7a5a3a" roughness={0.9} />
    </mesh>
    {[-0.66, 0.66].map((x) => (
      <mesh key={x} position={[x, 0.42, 0.9]} rotation={[0, 0, Math.PI / 2]} castShadow>
        <cylinderGeometry args={[0.42, 0.42, 0.1, 18]} />
        <meshStandardMaterial color="#1a1a1a" />
      </mesh>
    ))}
    {[-0.5, 0.5].map((x) => (
      <mesh key={x} position={[x, 0.82, -0.75]} rotation={[Math.PI / 2 - 0.12, 0, 0]}>
        <cylinderGeometry args={[0.025, 0.025, 0.8, 6]} />
        <meshStandardMaterial color="#5a3e28" />
      </mesh>
    ))}
    {Array.from({ length: 6 }, (_, i) => (
      <mesh key={i} position={[(i % 2) * 0.5 - 0.25, 0.98 + Math.floor(i / 4) * 0.35, 0.1 + (i % 3) * 0.55]} rotation={[0, i * 0.3, 0]} castShadow>
        <capsuleGeometry args={[0.2, 0.35, 4, 8]} />
        <meshStandardMaterial color={i % 3 ? "#e8e2cf" : "#c9b78a"} roughness={1} />
      </mesh>
    ))}
    <Person position={[0, 0, -1.25]} h={1.72} top={pick(["#4c5238", "#5a5d63", "#7a6a55"], `${seed}t`)} walk={walk} headDown={0.2} />
  </group>
);

/** Shoe shiner: footrest box, stool, polish tins. */
export const ShoeShine: React.FC<GroupProps & { seed: string }> = ({ seed, ...rest }) => (
  <group {...rest}>
    <mesh position={[0, 0.22, 0.35]} castShadow>
      <boxGeometry args={[0.4, 0.44, 0.35]} />
      <meshStandardMaterial color="#5a3e28" />
    </mesh>
    <mesh position={[0, 0.46, 0.35]}>
      <boxGeometry args={[0.14, 0.05, 0.28]} />
      <meshStandardMaterial color="#2a1e16" />
    </mesh>
    <mesh position={[0, 0.2, -0.25]} castShadow>
      <cylinderGeometry args={[0.18, 0.18, 0.4, 12]} />
      <meshStandardMaterial color="#c8202a" />
    </mesh>
    {[-0.3, -0.18].map((x, i) => (
      <mesh key={x} position={[x, 0.03, 0.2]}>
        <cylinderGeometry args={[0.04, 0.04, 0.03, 12]} />
        <meshStandardMaterial color={i ? "#111" : "#6a3a1a"} metalness={0.4} />
      </mesh>
    ))}
    <Person position={[0.6, 0, 0]} h={1.66} top={pick(["#3a3d46", "#1f2b44"], `${seed}t`)} headDown={0.4} />
  </group>
);

/** Mitumba: rack of second-hand clothes on hangers. Faces +z. */
export const MitumbaRack: React.FC<GroupProps & { seed: string }> = ({ seed, ...rest }) => (
  <group {...rest}>
    {[-0.9, 0.9].map((x) => (
      <mesh key={x} position={[x, 0.95, 0]}>
        <cylinderGeometry args={[0.025, 0.025, 1.9, 6]} />
        <meshStandardMaterial color="#8a8a8a" metalness={0.6} />
      </mesh>
    ))}
    <mesh position={[0, 1.85, 0]} rotation={[0, 0, Math.PI / 2]}>
      <cylinderGeometry args={[0.02, 0.02, 1.85, 6]} />
      <meshStandardMaterial color="#8a8a8a" metalness={0.6} />
    </mesh>
    {Array.from({ length: 9 }, (_, i) => (
      <mesh key={i} position={[-0.8 + i * 0.2, 1.45, 0]} rotation={[0, Math.PI / 2 - 0.25, 0]} castShadow>
        <boxGeometry args={[0.06, 0.75, 0.5]} />
        <meshStandardMaterial color={pick(["#c8202a", "#2c5aa0", "#e0b02c", "#1e7a3c", "#e8e6e0", "#7a2a6a", "#d2691e", "#111"], `${seed}c${i}`)} roughness={0.95} />
      </mesh>
    ))}
    <mesh position={[0, 2.15, 0]} material={boardMats("MTUMBA|CORNER", "#e0b02c", "#1a1a1a")}>
      <boxGeometry args={[0.8, 0.5, 0.03]} />
    </mesh>
    <Person position={[1.3, 0, 0.2]} h={1.75} top={pick(["#24262c", "#c8202a"], `${seed}t`)} />
  </group>
);

/* ---------------- trees, poles, landmarks ---------------- */

export const Palm: React.FC<GroupProps & { h?: number; seed: string }> = ({ h = 9, seed, ...rest }) => {
  const bend = (R(`${seed}b`) - 0.5) * 0.25;
  const segs = 6;
  return (
    <group {...rest} rotation={[0, R(`${seed}r`) * 6, 0]}>
      {Array.from({ length: segs }, (_, i) => {
        const y = (i + 0.5) * (h / segs);
        return (
          <mesh key={i} position={[Math.sin((i / segs) * 1.2) * bend * h * 0.3, y, 0]} castShadow>
            <cylinderGeometry args={[0.17 - i * 0.012, 0.2 - i * 0.012, h / segs + 0.05, 8]} />
            <meshStandardMaterial color="#6d6255" roughness={1} />
          </mesh>
        );
      })}
      <group position={[Math.sin(1.2) * bend * h * 0.3, h, 0]}>
        {Array.from({ length: 11 }, (_, i) => (
          <group key={i} rotation={[0, (i / 11) * Math.PI * 2, 0]}>
            <mesh position={[0, -0.25, 1.25]} rotation={[0.55 + R(`${seed}f${i}`) * 0.3, 0, 0]} castShadow>
              <boxGeometry args={[0.45, 0.03, 2.6]} />
              <meshStandardMaterial color={pick(["#3f5a35", "#4a6a3a", "#36502e"], `${seed}fc${i}`)} roughness={0.9} />
            </mesh>
          </group>
        ))}
      </group>
    </group>
  );
};

export const Pine: React.FC<GroupProps & { h?: number; seed: string }> = ({ h = 14, seed, ...rest }) => (
  <group {...rest}>
    <mesh position={[0, h / 2, 0]} castShadow>
      <cylinderGeometry args={[0.18, 0.3, h, 8]} />
      <meshStandardMaterial color="#4a3e34" roughness={1} />
    </mesh>
    {Array.from({ length: 6 }, (_, i) => {
      const y = h * 0.35 + i * h * 0.11;
      const r = (1 - i / 7) * 2.6 * (0.8 + R(`${seed}p${i}`) * 0.4);
      return (
        <mesh key={i} position={[(R(`${seed}x${i}`) - 0.5) * 0.8, y, (R(`${seed}z${i}`) - 0.5) * 0.8]} scale={[r, 0.9, r]} castShadow>
          <icosahedronGeometry args={[1, 1]} />
          <meshStandardMaterial color={pick(["#2c3d2c", "#33452f", "#283a2a"], `${seed}c${i}`)} roughness={1} flatShading />
        </mesh>
      );
    })}
  </group>
);

export const LeafyTree: React.FC<GroupProps & { h?: number; seed: string; bloom?: string }> = ({ h = 8, seed, bloom, ...rest }) => (
  <group {...rest}>
    <mesh position={[0, h * 0.35, 0]} castShadow>
      <cylinderGeometry args={[0.16, 0.26, h * 0.7, 8]} />
      <meshStandardMaterial color="#4b3d31" roughness={1} />
    </mesh>
    {Array.from({ length: 7 }, (_, i) => {
      const a = (i / 7) * Math.PI * 2 + R(`${seed}a${i}`);
      const rr = 1.2 + R(`${seed}r${i}`) * 1.3;
      return (
        <mesh key={i} position={[Math.cos(a) * rr, h * (0.72 + R(`${seed}y${i}`) * 0.25), Math.sin(a) * rr]} scale={1.3 + R(`${seed}s${i}`) * 0.9} castShadow>
          <icosahedronGeometry args={[1, 1]} />
          <meshStandardMaterial
            color={bloom && R(`${seed}b${i}`) < 0.55 ? bloom : pick(["#3e5a36", "#456a3a", "#38512f"], `${seed}c${i}`)}
            roughness={1}
            flatShading
          />
        </mesh>
      );
    })}
  </group>
);

export const Bollard: React.FC<GroupProps> = (props) => (
  <group {...props}>
    <mesh position={[0, 0.45, 0]} castShadow>
      <cylinderGeometry args={[0.1, 0.13, 0.9, 12]} />
      <meshStandardMaterial color="#ebe8e1" roughness={0.6} />
    </mesh>
  </group>
);

/** Tall white double-arm light pole for the median. */
export const MedianLight: React.FC<GroupProps & { on?: number; light?: boolean }> = ({ on = 1, light = false, ...rest }) => (
  <group {...rest}>
    <mesh position={[0, 5, 0]} castShadow>
      <cylinderGeometry args={[0.09, 0.16, 10, 10]} />
      <meshStandardMaterial color="#dedbd3" roughness={0.6} />
    </mesh>
    {[-1, 1].map((s) => (
      <group key={s}>
        <mesh position={[s * 0.8, 9.8, 0]} rotation={[0, 0, Math.PI / 2 + s * 0.15]}>
          <cylinderGeometry args={[0.05, 0.05, 1.7, 6]} />
          <meshStandardMaterial color="#dedbd3" roughness={0.6} />
        </mesh>
        <mesh position={[s * 1.6, 9.6, 0]}>
          <boxGeometry args={[0.6, 0.14, 0.3]} />
          <meshStandardMaterial color="#cfccc4" emissive="#fff1d0" emissiveIntensity={0.5 * on} />
        </mesh>
        {light && <pointLight position={[s * 1.6, 9.3, 0]} color="#ffe6c0" intensity={60 * on} distance={26} decay={1.5} />}
      </group>
    ))}
  </group>
);

/** Round civic tower with fins and a saucer cap, for the skyline. */
export const RoundTower: React.FC<GroupProps & { h?: number }> = ({ h = 105, ...rest }) => {
  const fins = useMemo(
    () =>
      cached("tower-fins", () =>
        canvasTex(
          256,
          256,
          (x) => {
            x.fillStyle = "#b3a796";
            x.fillRect(0, 0, 256, 256);
            for (let i = 0; i < 16; i++) {
              x.fillStyle = "#6e665c";
              x.fillRect(i * 16 + 10, 0, 4, 256);
            }
            for (let r = 0; r < 16; r++) {
              x.fillStyle = "rgba(30,34,40,.55)";
              x.fillRect(0, r * 16 + 4, 256, 7);
            }
          },
          [6, 8],
        ),
      ),
    [],
  );
  return (
    <group {...rest}>
      <mesh position={[0, h / 2, 0]} castShadow>
        <cylinderGeometry args={[7, 7.5, h, 40]} />
        <meshStandardMaterial map={fins} roughness={0.9} />
      </mesh>
      <mesh position={[0, h + 1.5, 0]}>
        <cylinderGeometry args={[10, 7, 3, 40]} />
        <meshStandardMaterial color="#9b8f80" roughness={0.9} />
      </mesh>
      <mesh position={[0, h + 3.5, 0]}>
        <cylinderGeometry args={[3, 9.5, 2, 40]} />
        <meshStandardMaterial color="#8d8276" roughness={0.9} />
      </mesh>
      <mesh position={[0, 6, 0]}>
        <cylinderGeometry args={[14, 14, 12, 40]} />
        <meshStandardMaterial color="#9a8c78" roughness={1} />
      </mesh>
    </group>
  );
};

/** Traffic-light gantry spanning the carriageway. */
export const Gantry: React.FC<GroupProps & { span: number; red?: boolean }> = ({ span, red = true, ...rest }) => (
  <group {...rest}>
    {[0, span].map((x) => (
      <mesh key={x} position={[x, 3.2, 0]} castShadow>
        <cylinderGeometry args={[0.1, 0.12, 6.4, 8]} />
        <meshStandardMaterial color="#d9d6ce" />
      </mesh>
    ))}
    <mesh position={[span / 2, 6.2, 0]} rotation={[0, 0, Math.PI / 2]}>
      <cylinderGeometry args={[0.09, 0.09, span, 8]} />
      <meshStandardMaterial color="#d9d6ce" />
    </mesh>
    {[span * 0.3, span * 0.7].map((x) => (
      <group key={x} position={[x, 5.6, 0]}>
        <mesh>
          <boxGeometry args={[0.35, 1.0, 0.3]} />
          <meshStandardMaterial color="#e9c62f" />
        </mesh>
        {[0.3, 0, -0.3].map((y, i) => (
          <mesh key={y} position={[0, y, 0.16]}>
            <circleGeometry args={[0.1, 12]} />
            <meshBasicMaterial color={i === 0 ? (red ? "#ff2a1a" : "#3a1410") : i === 2 ? (red ? "#0f2a14" : "#3dff6a") : "#3a2f10"} toneMapped={false} />
          </mesh>
        ))}
      </group>
    ))}
  </group>
);

export { canvasTex };
export type { Vec3 };

/* ---------------- Kenyan home textures ---------------- */

/** Ceramic floor tiles; one texture tile = 4 x 4 floor tiles. */
export const tileTexture = (repeat: [number, number], a = "#c9b9a0", b = "#bfae94") => {
  const base = cached(`tiles|${a}|${b}`, () =>
    canvasTex(256, 256, (x) => {
      for (let r = 0; r < 4; r++)
        for (let c = 0; c < 4; c++) {
          x.fillStyle = (r + c) % 2 ? a : b;
          x.fillRect(c * 64, r * 64, 64, 64);
          x.fillStyle = "rgba(255,255,255,.08)";
          x.fillRect(c * 64 + 6, r * 64 + 6, 30, 3);
        }
      x.strokeStyle = "rgba(60,50,40,.45)";
      x.lineWidth = 2;
      for (let i = 0; i <= 4; i++) {
        x.beginPath(); x.moveTo(i * 64, 0); x.lineTo(i * 64, 256); x.stroke();
        x.beginPath(); x.moveTo(0, i * 64); x.lineTo(256, i * 64); x.stroke();
      }
    }),
  );
  const t = base.clone();
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(...repeat);
  t.needsUpdate = true;
  return t;
};

/** Kitenge print for curtains and throws. */
export const kitengeTexture = (seed: string, repeat: [number, number] = [2, 3]) => {
  const base = cached(`kitenge|${seed}`, () =>
    canvasTex(256, 256, (x) => {
      const pal = pick(
        [["#c8202a", "#f2c230", "#1d1d1d", "#2c5aa0"], ["#1e7a3c", "#f2c230", "#6a2b86", "#f2eee4"], ["#e8641c", "#1f2b44", "#f2c230", "#0f5a5a"]] as const,
        `${seed}p`,
      );
      x.fillStyle = pal[0];
      x.fillRect(0, 0, 256, 256);
      for (let r = 0; r < 4; r++)
        for (let c = 0; c < 4; c++) {
          const cx = c * 64 + 32;
          const cy = r * 64 + 32;
          x.fillStyle = pal[1];
          x.beginPath(); x.arc(cx, cy, 24, 0, Math.PI * 2); x.fill();
          x.fillStyle = pal[2];
          x.beginPath(); x.arc(cx, cy, 15, 0, Math.PI * 2); x.fill();
          x.fillStyle = pal[3];
          for (let k = 0; k < 8; k++) {
            const a = (k / 8) * Math.PI * 2;
            x.beginPath(); x.arc(cx + Math.cos(a) * 20, cy + Math.sin(a) * 20, 4, 0, Math.PI * 2); x.fill();
          }
          x.fillStyle = pal[3];
          x.fillRect(c * 64, r * 64 + 62, 64, 2);
        }
    }),
  );
  const t = base.clone();
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(...repeat);
  t.needsUpdate = true;
  return t;
};

/** White crocheted lace (sofa doilies, table mats). */
export const laceTexture = () =>
  cached("lace", () =>
    canvasTex(256, 256, (x) => {
      x.clearRect(0, 0, 256, 256);
      x.strokeStyle = "#f6f3ec";
      x.fillStyle = "rgba(246,243,236,.9)";
      x.lineWidth = 3;
      for (let rr = 20; rr < 128; rr += 18) {
        x.beginPath(); x.arc(128, 128, rr, 0, Math.PI * 2); x.stroke();
      }
      for (let k = 0; k < 24; k++) {
        const a = (k / 24) * Math.PI * 2;
        x.beginPath(); x.moveTo(128, 128); x.lineTo(128 + Math.cos(a) * 124, 128 + Math.sin(a) * 124); x.stroke();
        x.beginPath(); x.arc(128 + Math.cos(a) * 118, 128 + Math.sin(a) * 118, 7, 0, Math.PI * 2); x.fill();
      }
    }),
  );

/** Black plastic rooftop water tank. */
export const WaterTank: React.FC<GroupProps> = (props) => (
  <group {...props}>
    <mesh position={[0, 1.0, 0]} castShadow>
      <cylinderGeometry args={[0.85, 0.9, 2.0, 18]} />
      <meshStandardMaterial color="#1a1b1d" roughness={0.55} />
    </mesh>
    {[0.3, 0.9, 1.5].map((y) => (
      <mesh key={y} position={[0, y, 0]}>
        <torusGeometry args={[0.89, 0.03, 6, 24]} />
        <meshStandardMaterial color="#111" />
      </mesh>
    ))}
    <mesh position={[0, 2.05, 0]}>
      <cylinderGeometry args={[0.3, 0.3, 0.12, 14]} />
      <meshStandardMaterial color="#111" />
    </mesh>
  </group>
);

export const Dish: React.FC<GroupProps> = (props) => (
  <group {...props}>
    <mesh rotation={[-0.9, 0, 0]}>
      <sphereGeometry args={[0.45, 16, 8, 0, Math.PI * 2, 0, 0.7]} />
      <meshStandardMaterial color="#d9d6cf" side={THREE.DoubleSide} />
    </mesh>
  </group>
);

/** Coil of razor wire along x. */
export const RazorWire: React.FC<GroupProps & { length: number }> = ({ length, ...rest }) => (
  <group {...rest}>
    {Array.from({ length: Math.floor(length / 0.35) }, (_, i) => (
      <mesh key={i} position={[-length / 2 + i * 0.35, 0, 0]} rotation={[0, Math.PI / 2 + 0.3, 0]}>
        <torusGeometry args={[0.22, 0.008, 4, 14]} />
        <meshStandardMaterial color="#9a9ca0" metalness={0.8} roughness={0.35} />
      </mesh>
    ))}
  </group>
);

/** Red plastic chair. Faces +z. */
export const PlasticChair: React.FC<GroupProps & { color?: string }> = ({ color = "#c8202a", ...rest }) => (
  <group {...rest}>
    <mesh position={[0, 0.44, 0]} castShadow>
      <boxGeometry args={[0.46, 0.04, 0.44]} />
      <meshStandardMaterial color={color} roughness={0.35} />
    </mesh>
    <mesh position={[0, 0.72, -0.21]} rotation={[-0.12, 0, 0]} castShadow>
      <boxGeometry args={[0.44, 0.52, 0.04]} />
      <meshStandardMaterial color={color} roughness={0.35} />
    </mesh>
    {[-0.2, 0.2].flatMap((x) => [-0.19, 0.19].map((z) => (
      <mesh key={`${x}${z}`} position={[x, 0.22, z]} rotation={[z * 0.3, 0, -x * 0.3]}>
        <cylinderGeometry args={[0.025, 0.03, 0.46, 6]} />
        <meshStandardMaterial color={color} roughness={0.35} />
      </mesh>
    )))}
  </group>
);

/** Flat text texture (calendar, doormat, notices). */
export const textTexture = (lines: string[], bg: string, fg: string, w = 256, h = 160) =>
  cached(`text|${lines.join("/")}|${bg}`, () =>
    canvasTex(w, h, (x) => {
      x.fillStyle = bg;
      x.fillRect(0, 0, w, h);
      x.fillStyle = fg;
      x.textAlign = "center";
      x.textBaseline = "middle";
      lines.forEach((l, i) => {
        x.font = `${i === 0 ? 900 : 700} ${i === 0 ? h * 0.28 : h * 0.13}px Archivo, Impact, Arial Black, sans-serif`;
        x.fillText(l, w / 2, h * (lines.length === 1 ? 0.5 : 0.32 + i * 0.22), w - 16);
      });
    }),
  );
