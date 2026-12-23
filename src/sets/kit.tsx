import type { ThreeElements } from "@react-three/fiber";
import { useEffect, useMemo } from "react";
import { random } from "remotion";
import * as THREE from "three";

// Shared building blocks for Bob's sets. Everything is deterministic: seeded
// with remotion's random() and animated from the `t` (seconds) prop.

export type Vec3 = [number, number, number];
type GroupProps = Omit<ThreeElements["group"], "children">;

export const clamp01 = (v: number) => Math.min(1, Math.max(0, v));
export const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
export const mixHex = (a: string, b: string, k: number) =>
  "#" + new THREE.Color(a).lerp(new THREE.Color(b), clamp01(k)).getHexString();
/** Value-noise flicker in 0..1, deterministic per seed. */
export const flicker = (seed: string, t: number, rate = 14) => {
  const i = Math.floor(t * rate);
  const f = t * rate - i;
  const a = random(`${seed}-${i}`);
  const b = random(`${seed}-${i + 1}`);
  return a + (b - a) * f;
};

/* ---------------- building facades ---------------- */

const TILE_W = 16; // metres covered by one texture tile
const TILE_H = 24;

type Facade = { map: THREE.CanvasTexture; emissive: THREE.CanvasTexture };
const facades = new Map<string, Facade>();

/**
 * grid:  plain punched windows
 * brise: 1970s concrete office block, deep window grid (Nairobi CBD)
 * bands: ribbon windows over coloured spandrel/balcony bands
 * glass: curtain-wall tower
 * stone: cream colonial ashlar with tall framed windows
 */
export type FacadeStyle = "grid" | "brise" | "bands" | "glass" | "stone";
const LAYOUT: Record<FacadeStyle, [number, number]> = {
  grid: [8, 8],
  brise: [12, 8],
  bands: [8, 8],
  glass: [16, 12],
  stone: [6, 6],
};

const makeFacade = (seed: string, base: string, litRatio: number, style: FacadeStyle, accent: string): Facade => {
  const S = 256;
  const [cols, rows] = LAYOUT[style];
  const cw = S / cols;
  const ch = S / rows;
  const a = document.createElement("canvas");
  const e = document.createElement("canvas");
  a.width = a.height = e.width = e.height = S;
  const x = a.getContext("2d")!;
  const y = e.getContext("2d")!;
  const R = (k: string) => random(`${seed}-${style}-${k}`);
  x.fillStyle = base;
  x.fillRect(0, 0, S, S);
  if (style === "glass") {
    const gr = x.createLinearGradient(0, 0, S, S);
    gr.addColorStop(0, "#5f7f8a");
    gr.addColorStop(0.5, "#3c5864");
    gr.addColorStop(1, "#6e8c96");
    x.fillStyle = gr;
    x.fillRect(0, 0, S, S);
  }
  if (style === "stone") {
    x.strokeStyle = "rgba(0,0,0,.10)";
    x.lineWidth = 1;
    for (let yy = 0; yy < S; yy += 7) {
      x.beginPath();
      x.moveTo(0, yy);
      x.lineTo(S, yy);
      x.stroke();
    }
  }
  y.fillStyle = "#000";
  y.fillRect(0, 0, S, S);
  const warm = ["#ffd9a0", "#ffe6c2", "#f2c98a", "#dfeaff", "#fff4dc"];
  const litCell = (r: number, c: number) => R(`w${r}-${c}`) < litRatio;
  const lightUp = (r: number, c: number, wx: number, wy: number, ww: number, wh: number) => {
    const col = warm[Math.floor(R(`c${r}-${c}`) * warm.length)];
    x.fillStyle = col;
    x.fillRect(wx, wy, ww, wh);
    y.fillStyle = col;
    y.globalAlpha = 0.45 + R(`b${r}-${c}`) * 0.55;
    y.fillRect(wx, wy, ww, wh);
    y.globalAlpha = 1;
  };
  const dark = (wx: number, wy: number, ww: number, wh: number, tint = "#1d2129") => {
    x.fillStyle = tint;
    x.fillRect(wx, wy, ww, wh);
    x.fillStyle = "rgba(190,205,225,.14)";
    x.fillRect(wx, wy, ww, wh * 0.3);
  };

  for (let r = 0; r < rows; r++) {
    if (style === "bands") {
      const band = r % 2 === 0 ? accent : base;
      x.fillStyle = band;
      x.fillRect(0, r * ch + ch * 0.62, S, ch * 0.38);
      x.fillStyle = "rgba(0,0,0,.25)";
      x.fillRect(0, r * ch + ch * 0.62, S, 2);
    }
    if (style === "stone" && r % 2 === 0) {
      x.fillStyle = "rgba(255,255,255,.18)";
      x.fillRect(0, r * ch, S, 4);
      x.fillStyle = "rgba(0,0,0,.18)";
      x.fillRect(0, r * ch + 4, S, 2);
    }
    for (let c = 0; c < cols; c++) {
      let wx: number, wy: number, ww: number, wh: number;
      if (style === "brise") {
        wx = c * cw + cw * 0.16;
        wy = r * ch + ch * 0.14;
        ww = cw * 0.68;
        wh = ch * 0.66;
        x.fillStyle = "rgba(0,0,0,.28)";
        x.fillRect(wx + ww, wy, cw * 0.06, wh); // fin shadow
      } else if (style === "bands") {
        wx = c * cw;
        wy = r * ch + ch * 0.08;
        ww = cw - 2;
        wh = ch * 0.52;
      } else if (style === "glass") {
        wx = c * cw + 1;
        wy = r * ch + 1;
        ww = cw - 2;
        wh = ch - 2;
      } else if (style === "stone") {
        wx = c * cw + cw * 0.32;
        wy = r * ch + ch * 0.18;
        ww = cw * 0.36;
        wh = ch * 0.62;
        x.fillStyle = "#efe8d8";
        x.fillRect(wx - 3, wy - 3, ww + 6, wh + 6);
      } else {
        wx = c * cw + cw * 0.22;
        wy = r * ch + ch * 0.2;
        ww = cw * 0.56;
        wh = ch * 0.55;
      }
      if (litCell(r, c)) lightUp(r, c, wx, wy, ww, wh);
      else if (style === "glass") {
        x.fillStyle = `rgba(20,35,45,${0.15 + R(`g${r}-${c}`) * 0.25})`;
        x.fillRect(wx, wy, ww, wh);
      } else dark(wx, wy, ww, wh);
    }
  }
  // weather streaks
  for (let i = 0; i < 46; i++) {
    x.fillStyle = `rgba(0,0,0,${0.03 + R(`s${i}`) * 0.07})`;
    x.fillRect(R(`sx${i}`) * S, R(`sy${i}`) * S, 2 + R(`sw${i}`) * 5, 20 + R(`sh${i}`) * 90);
  }
  const map = new THREE.CanvasTexture(a);
  const emissive = new THREE.CanvasTexture(e);
  for (const t of [map, emissive]) {
    t.colorSpace = THREE.SRGBColorSpace;
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.anisotropy = 4;
  }
  return { map, emissive };
};

export const getFacade = (seed: string, base = "#6c707b", litRatio = 0.28, style: FacadeStyle = "grid", accent = "#b8402e") => {
  const key = `${seed}|${base}|${litRatio}|${style}|${accent}`;
  let f = facades.get(key);
  if (!f) {
    f = makeFacade(seed, base, litRatio, style, accent);
    facades.set(key, f);
  }
  return f;
};

/**
 * A box building with window facades on its four sides. Origin at the
 * centre of its footprint, on the ground.
 */
export const Building: React.FC<
  GroupProps & {
    size: Vec3; // width (x), height (y), depth (z)
    seed: string;
    base?: string;
    litRatio?: number;
    /** Emissive strength of lit windows. */
    glow?: number;
    roof?: string;
    style?: FacadeStyle;
    accent?: string;
  }
> = ({ size, seed, base, litRatio, glow = 1, roof = "#2b2d33", style = "grid", accent = "#b8402e", ...rest }) => {
  const [w, h, d] = size;
  const mats = useMemo(() => {
    const f = getFacade(seed, base, litRatio, style, accent);
    const side = (span: number) => {
      const map = f.map.clone();
      const em = f.emissive.clone();
      for (const t of [map, em]) {
        t.repeat.set(span / TILE_W, h / TILE_H);
        t.needsUpdate = true;
      }
      return new THREE.MeshStandardMaterial({
        map,
        emissiveMap: em,
        emissive: new THREE.Color("#ffffff"),
        emissiveIntensity: glow,
        roughness: 0.92,
      });
    };
    const x = side(d);
    const z = side(w);
    const top = new THREE.MeshStandardMaterial({ color: roof, roughness: 1 });
    return [x, x, top, top, z, z];
  }, [seed, base, litRatio, w, h, d, roof, glow, style, accent]);
  useEffect(
    () => () => {
      for (const m of new Set(mats)) {
        m.map?.dispose();
        m.emissiveMap?.dispose();
        m.dispose();
      }
    },
    [mats],
  );
  return (
    <group {...rest}>
      <mesh position={[0, h / 2, 0]} material={mats} receiveShadow castShadow>
        <boxGeometry args={[w, h, d]} />
      </mesh>
    </group>
  );
};

/* ---------------- rain ---------------- */

export const Rain: React.FC<{
  t: number;
  center: Vec3;
  size: Vec3;
  count?: number;
  speed?: number;
  opacity?: number;
  color?: string;
}> = ({ t, center, size, count = 2500, speed = 9, opacity = 0.35, color = "#c9d2e0" }) => {
  const { geo, seeds } = useMemo(() => {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(new Float32Array(count * 6), 3));
    const seeds = Array.from({ length: count }, (_, i) => [random(`rx${i}`), random(`ry${i}`), random(`rz${i}`), 0.8 + random(`rs${i}`) * 0.4]);
    return { geo, seeds };
  }, [count]);
  const mat = useMemo(
    () => new THREE.LineBasicMaterial({ color, transparent: true, opacity, depthWrite: false }),
    [color, opacity],
  );
  useEffect(() => () => { geo.dispose(); mat.dispose(); }, [geo, mat]);

  const a = geo.attributes.position.array as Float32Array;
  const [cx, cy, cz] = center;
  const [sx, sy, sz] = size;
  // Drops live at fixed world x/z (tiled every sx/sz metres); the box only
  // decides which tile copy is drawn, so a moving camera sees them parallax
  // like real rain instead of sliding along with the lens.
  const tile = (v: number, c: number, span: number) => c - span / 2 + ((((v - (c - span / 2)) % span) + span) % span);
  for (let i = 0; i < count; i++) {
    const [rx, ry, rz, rs] = seeds[i];
    const x = tile(rx * sx, cx, sx);
    const z = tile(rz * sz, cz, sz);
    const fall = (ry * sy + t * speed * rs) % sy;
    const y = cy + sy / 2 - fall;
    a.set([x, y, z, x - 0.04, y - 0.38, z + 0.02], i * 6);
  }
  geo.attributes.position.needsUpdate = true;
  geo.computeBoundingSphere();
  return <lineSegments geometry={geo} material={mat} frustumCulled={false} />;
};

/* ---------------- street lamp ---------------- */

export const StreetLamp: React.FC<
  GroupProps & { on?: number; light?: boolean; color?: string; side?: 1 | -1; height?: number; intensity?: number; distance?: number }
> = ({ on = 1, light = true, color = "#dfe3ea", side = 1, height = 5.6, intensity = 30, distance = 22, ...rest }) => (
  <group {...rest}>
    <mesh position={[0, height / 2, 0]} castShadow>
      <cylinderGeometry args={[0.06, 0.09, height, 8]} />
      <meshStandardMaterial color="#25272c" roughness={0.6} metalness={0.4} />
    </mesh>
    <mesh position={[side * 0.55, height, 0]} rotation={[0, 0, Math.PI / 2]}>
      <cylinderGeometry args={[0.04, 0.04, 1.1, 6]} />
      <meshStandardMaterial color="#25272c" roughness={0.6} metalness={0.4} />
    </mesh>
    <mesh position={[side * 1.05, height - 0.08, 0]}>
      <boxGeometry args={[0.5, 0.12, 0.26]} />
      <meshStandardMaterial color="#202227" emissive={color} emissiveIntensity={0.15 * on} />
    </mesh>
    <mesh position={[side * 1.05, height - 0.15, 0]}>
      <boxGeometry args={[0.42, 0.02, 0.2]} />
      <meshBasicMaterial color={color} toneMapped={false} transparent opacity={0.25 + 0.75 * on} />
    </mesh>
    {light && on > 0.01 && (
      <pointLight position={[side * 1.05, height - 0.4, 0]} color={color} intensity={intensity * on} distance={distance} decay={1.6} />
    )}
  </group>
);

/* ---------------- soft light pool (fake bounce / spill) ---------------- */

let poolTex: THREE.CanvasTexture | null = null;
const getPoolTexture = () => {
  if (poolTex) return poolTex;
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const x = c.getContext("2d")!;
  const g = x.createRadialGradient(64, 64, 0, 64, 64, 64);
  g.addColorStop(0, "rgba(255,255,255,1)");
  g.addColorStop(0.4, "rgba(255,255,255,.45)");
  g.addColorStop(1, "rgba(255,255,255,0)");
  x.fillStyle = g;
  x.fillRect(0, 0, 128, 128);
  poolTex = new THREE.CanvasTexture(c);
  return poolTex;
};

/** Additive glow decal: light pools on floors, window glow, lamp halos. */
export const LightPool: React.FC<
  Omit<ThreeElements["mesh"], "children"> & { color?: string; opacity?: number; size?: [number, number] }
> = ({ color = "#ffffff", opacity = 0.5, size = [1, 1], ...rest }) => (
  <mesh {...rest}>
    <planeGeometry args={size} />
    <meshBasicMaterial
      map={getPoolTexture()}
      color={color}
      transparent
      opacity={opacity}
      blending={THREE.AdditiveBlending}
      depthWrite={false}
      toneMapped={false}
    />
  </mesh>
);

/* ---------------- spot light with a real target ---------------- */

/**
 * SpotLight aimed at a point. (R3F's `target-position` alone never updates the
 * target's world matrix because the target is not in the scene.)
 */
export const AimedSpot: React.FC<Omit<ThreeElements["spotLight"], "target"> & { aim: Vec3 }> = ({ aim, ...rest }) => {
  const target = useMemo(() => new THREE.Object3D(), []);
  return (
    <>
      <primitive object={target} position={aim} />
      <spotLight target={target} {...rest} />
    </>
  );
};
