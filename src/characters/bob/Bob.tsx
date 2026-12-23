import type { ThreeElements } from "@react-three/fiber";
import { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { cancelRender, continueRender, delayRender } from "remotion";
import { gait, strideFor } from "../../lib/gait";
import { type BobParts, getLoadedBobParts, loadBobParts } from "./mesh";

// Bob, ported from the character sheet. Every pose value is a pure function
// of the props, so pass `t = frame / fps` (quantised if animating on twos).

export type BobHat = "fedora" | "beanie" | "none";

export type BobProps = Omit<ThreeElements["group"], "children"> & {
  /** 0 = tense (outside), 1 = hushed (second puff). Drives face, posture, hands. */
  mood: number;
  /** Seconds. Drives breathing, blinks and idle head drift. */
  t: number;
  hat?: BobHat;
  /** Joint in his right hand. */
  holding?: boolean;
  /** 0..1 how far the holding arm is raised to his mouth. Default follows mood. */
  raise?: number;
  /** Extra ember brightness, 0..1+ (puffs). */
  ember?: number;
  /** 0 = joint not lit yet (no ember), 1 = burning. */
  lit?: number;
  /** Metres walked so far (drives a real gait; feet stay planted). Omit to stand. */
  walk?: number;
  /** 0..1 blend into the walk cycle. */
  walkAmount?: number;
  headYaw?: number;
  headPitch?: number;
  /** Fists clench below this mood. Override with `fist`. */
  fist?: boolean;
  /** 0..1 blend into sitting. Seat surface at `seatHeight` (m). */
  sit?: number;
  seatHeight?: number;
  /** Extra back lean in radians (positive = leans back), e.g. against a door. */
  lean?: number;
  /** 0..1 right arm reaches forward at chest height (tap a card reader, press a switch). */
  reach?: number;
  /** Access card in the right hand. */
  card?: boolean;
  /** 0..1 right hand brings a phone up in front of his chest, screen to his face. */
  phone?: number;
  /** What the phone screen shows (a CanvasTexture). Dark glass when omitted. */
  phoneScreen?: THREE.Texture;
  /** Pencil gripped in the right fist: "whole", or "snapped" in two. */
  pencil?: "whole" | "snapped";
  /** 0..1 how far the pencil halves have bent apart after the snap. */
  snap?: number;
  /** 0..1 both hands meet in front of his chest (grinding, rolling). */
  hands?: number;
  /** What the two hands hold. */
  handsItem?: "grinder" | "joint";
  /** Radians: the hands twist against each other (grinder top, joint roll). */
  twist?: number;
  /** 0..1 the two hands lift the joint to his lips (lick and seal). */
  lick?: number;
  /** 0..1 (seated, with `holding`) the joint's end goes to his lips. */
  lips?: number;
  /** 0..1 left hand brings a lighter up to the joint tip (use with `holding` + `raise`). */
  lighter?: number;
  /** Lighter flame 0..1+ (a single-frame value near 1 reads as a spark). */
  flame?: number;
  /** 0..1 seated drawing pose: sketchbook on his thighs, left hand holds it, right hand draws. */
  draw?: number;
  /** Seconds of drawing: drives the small pencil strokes. */
  drawT?: number;
  /** Page texture of the sketchbook on his lap (shown when `draw` > 0). */
  page?: THREE.Texture;
  /** Tin of herb in the right hand. */
  tin?: boolean;
  /** Small wooden stash box in the right hand. */
  box?: boolean;
  /** 0..1 (seated, with `lean` about -0.95) right hand reaches down beside his knee, under the couch. */
  reachDown?: number;
  /** First-person shots: the head is not drawn, so a camera at his eyes sees his own hands. */
  hideHead?: boolean;
};

const L = (a: number, b: number, k: number) => a + (b - a) * k;
const clamp01 = (v: number) => Math.min(1, Math.max(0, v));

/* ---------- loading ---------- */

const useBobParts = () => {
  const [parts, setParts] = useState<BobParts | null>(getLoadedBobParts);
  const [handle] = useState(() =>
    getLoadedBobParts() ? null : delayRender("Loading Bob mesh"),
  );
  const done = useRef(false);
  useEffect(() => {
    if (handle === null) return;
    let live = true;
    loadBobParts()
      .then((p) => {
        if (live) setParts(p);
        if (!done.current) {
          done.current = true;
          continueRender(handle);
        }
      })
      .catch((err) => cancelRender(err));
    return () => {
      live = false;
    };
  }, [handle]);
  return parts;
};

/* ---------- shared materials / small geometry ---------- */

let eyeTex: THREE.CanvasTexture | null = null;
const getEyeTexture = () => {
  if (eyeTex) return eyeTex;
  const c = document.createElement("canvas");
  c.width = 256;
  c.height = 128;
  const x = c.getContext("2d")!;
  x.fillStyle = "#d8d0c2";
  x.fillRect(0, 0, 256, 128);
  const g = x.createRadialGradient(64, 64, 2, 64, 64, 22);
  g.addColorStop(0, "#050302");
  g.addColorStop(0.3, "#0a0503");
  g.addColorStop(0.36, "#3a1f0f");
  g.addColorStop(0.85, "#24120a");
  g.addColorStop(1, "#0e0805");
  x.fillStyle = g;
  x.beginPath();
  x.ellipse(64, 64, 22, 22, 0, 0, Math.PI * 2);
  x.fill();
  eyeTex = new THREE.CanvasTexture(c);
  eyeTex.colorSpace = THREE.SRGBColorSpace;
  return eyeTex;
};

const BEAD_COLORS = ["#161616", "#a82a24", "#2a6e3a", "#e8e4dc"];
const BEADS_PER_ROW = 18;

const useSharedBits = () =>
  useMemo(() => {
    const mat = (roughness: number, extra?: THREE.MeshStandardMaterialParameters) =>
      new THREE.MeshStandardMaterial({
        vertexColors: true,
        roughness,
        metalness: 0,
        ...extra,
      });
    return {
      skin: mat(0.62, { emissive: 0x0c0402 }),
      cloth: mat(0.95),
      jean: mat(0.88),
      shoe: mat(0.55),
      hat: mat(0.8),
      hair: mat(1),
      eye: new THREE.MeshStandardMaterial({ map: getEyeTexture(), roughness: 0.12 }),
      lid: new THREE.MeshStandardMaterial({ color: 0x5a3826, roughness: 0.62, emissive: 0x0c0402 }),
      brow: new THREE.MeshStandardMaterial({ color: 0x17110f, roughness: 1 }),
      string: new THREE.MeshStandardMaterial({ color: 0xdcd8d0, roughness: 0.8 }),
      paper: new THREE.MeshStandardMaterial({ color: 0xefe9df, roughness: 0.9 }),
      beads: BEAD_COLORS.map(
        (c) => new THREE.MeshStandardMaterial({ color: c, roughness: 0.3 }),
      ),
      beadGeo: new THREE.SphereGeometry(0.0055, 10, 8),
      eyeGeo: new THREE.SphereGeometry(0.0122, 32, 20),
      lidGeo: new THREE.SphereGeometry(0.0136, 32, 12, 0, Math.PI * 2, 0, Math.PI / 2),
      lowLidGeo: new THREE.SphereGeometry(0.0133, 32, 12, 0, Math.PI * 2, 0, Math.PI / 2),
      stringGeo: new THREE.CylinderGeometry(0.0035, 0.0035, 0.12, 6),
      jointGeo: new THREE.CylinderGeometry(0.0045, 0.0065, 0.07, 10),
      emberGeo: new THREE.SphereGeometry(0.005, 8, 6),
      brows: ([-1, 1] as const).map(
        (s) =>
          new THREE.TubeGeometry(
            new THREE.CatmullRomCurve3([
              new THREE.Vector3(0, 0, 0),
              new THREE.Vector3(s * 0.018, 0.005, -0.003),
              new THREE.Vector3(s * 0.036, 0.001, -0.013),
            ]),
            16,
            0.0026,
            6,
            false,
          ),
      ),
    };
  }, []);

/* ---------- face: soft vertex offsets driven by mood ---------- */

type Region = { idx: number[]; w: number[]; fn: (m: number) => [number, number, number] };

const useFaceHead = (base: THREE.BufferGeometry | undefined, mood: number) => {
  const rig = useMemo(() => {
    if (!base) return null;
    const geo = base.clone();
    const bp = (base.attributes.position.array as Float32Array).slice();
    const regions: Region[] = [];
    const region = (c: [number, number, number], r: number, fn: Region["fn"]) => {
      const idx: number[] = [];
      const w: number[] = [];
      for (let i = 0; i < bp.length; i += 3) {
        const dx = bp[i] - c[0];
        const dy = bp[i + 1] - c[1];
        const dz = bp[i + 2] - c[2];
        const d2 = (dx * dx + dy * dy + dz * dz) / (r * r);
        if (d2 < 1 && bp[i + 2] > 0) {
          idx.push(i);
          w.push((1 - d2) ** 2);
        }
      }
      regions.push({ idx, w, fn });
    };
    for (const s of [-1, 1]) {
      // mouth corners: press (tense) -> lift into a smile (hushed)
      region([s * 0.025, -0.0575, 0.088], 0.017, (m) => [
        s * L(-0.0008, 0.0022, m),
        L(-0.0016, 0.0034, m),
        L(0, -0.0014, m),
      ]);
      // cheeks lift
      region([s * 0.04, -0.03, 0.068], 0.022, (m) => [0, 0.0022 * m, 0.0008 * m]);
      // inner brows knit
      region([s * 0.016, 0.033, 0.09], 0.014, (m) => [
        s * L(-0.0012, 0, m),
        L(-0.0028, 0.0008, m),
        L(0.0012, 0, m),
      ]);
    }
    // lower lip
    region([0, -0.0645, 0.087], 0.012, (m) => [0, L(0.0012, 0, m), L(0.0006, 0, m)]);
    return { geo, bp, regions };
  }, [base]);

  useEffect(() => () => rig?.geo.dispose(), [rig]);

  // Applied during render so the frame being captured always has the right face.
  const key = Math.round(clamp01(mood) * 400);
  useMemo(() => {
    if (!rig) return;
    const m = key / 400;
    const attr = rig.geo.attributes.position as THREE.BufferAttribute;
    const a = attr.array as Float32Array;
    a.set(rig.bp);
    for (const r of rig.regions) {
      const v = r.fn(m);
      for (let k = 0; k < r.idx.length; k++) {
        const i = r.idx[k];
        const w = r.w[k];
        a[i] += v[0] * w;
        a[i + 1] += v[1] * w;
        a[i + 2] += v[2] * w;
      }
    }
    attr.needsUpdate = true;
  }, [rig, key]);

  return rig?.geo;
};

/* ---------- component ---------- */

const Part: React.FC<
  { geometry: THREE.BufferGeometry; material: THREE.Material; mirror?: boolean } & Omit<
    ThreeElements["mesh"],
    "geometry" | "material"
  >
> = ({ geometry, material, mirror, ...rest }) => (
  <mesh
    geometry={geometry}
    material={material}
    scale={mirror ? [-1, 1, 1] : 1}
    castShadow
    receiveShadow
    {...rest}
  />
);

export const Bob: React.FC<BobProps> = ({
  mood,
  t,
  hat = "fedora",
  holding = false,
  raise,
  ember = 0,
  lit = 1,
  walk,
  walkAmount = 1,
  headYaw = 0,
  headPitch = 0,
  fist,
  sit = 0,
  seatHeight = 0.45,
  lean = 0,
  reach = 0,
  card = false,
  phone = 0,
  phoneScreen,
  pencil,
  snap = 0,
  hands = 0,
  handsItem,
  twist = 0,
  lick = 0,
  lips = 0,
  lighter = 0,
  flame = 0,
  draw = 0,
  drawT = 0,
  page,
  tin = false,
  box = false,
  reachDown = 0,
  hideHead = false,
  ...groupProps
}) => {
  const parts = useBobParts();
  const S = useSharedBits();
  const m = clamp01(mood);
  const headGeo = useFaceHead(parts?.head, m);
  const emberMat = useMemo(
    () => new THREE.MeshBasicMaterial({ color: 0xff5a1a, toneMapped: false }),
    [],
  );
  if (!parts || !headGeo) return null;

  const wa = walk === undefined ? 0 : clamp01(walkAmount);
  // Real gait (see lib/gait.ts). Tense Bob takes shorter steps, swings his
  // arms less and hunches more.
  const g = gait(walk ?? 0, {
    thigh: 0.44,
    shin: 0.405,
    ankleH: 0.09,
    hipW: 0.09,
    stride: strideFor(1.8, L(0.86, 1, m)),
    arm: L(0.16, 0.3, m),
    lean: L(0.07, 0.03, m),
  });

  // breathing + posture
  const br = Math.sin(t * (1.7 - 0.8 * m)) * (0.6 + 0.6 * m);
  const chestScale: [number, number, number] = [1 + br * 0.006, 1 + br * 0.008, 1 + br * 0.01];
  const st = clamp01(sit);
  const standTorsoX = L(0.1, -0.05, m);
  const torsoX = L(standTorsoX, standTorsoX * 0.4 + g.torsoX, wa) - st * 0.22 - lean;
  const torsoZ = L(0, 0.025, m);
  const torsoYaw = wa * g.torsoYaw;
  const pelvisY = L(L(0.985, g.hipY + 0.05, wa), seatHeight + 0.09, st);
  const pelvisX = wa * g.x;
  const pelvisYaw = wa * g.yaw;
  const pelvisRoll = wa * g.roll;
  const headRot: [number, number, number] = [
    L(0.1, -0.14, m) + headPitch + wa * g.headX,
    L(Math.sin(t * 0.7) * 0.03, Math.sin(t * 0.3) * 0.07, m) * (1 - wa * 0.7) + headYaw - pelvisYaw - torsoYaw,
    L(0, 0.05, m) - pelvisRoll,
  ];
  const blink = Math.sin(t * 0.7) > 0.985 ? 1.3 : 0;

  const legs = ([-1, 1] as const).map((s, i) => {
    const w = g.legs[i];
    const standZ = s * L(0.015, 0.045, m);
    const hipZ = L(L(standZ, w.hipZ, wa), standZ + s * 0.06, st);
    return {
      s,
      hip: [L(L(-standTorsoX * 0.35, w.hipX, wa), -1.5, st), 0, hipZ] as const,
      knee: L(wa * w.kneeX, 1.45, st),
      ankZ: -hipZ - pelvisRoll,
      ankX: L(wa * w.ankleX, 0, st),
    };
  });

  const holdK = clamp01(raise ?? (m - 0.25) / 0.75);
  const fistDefault = fist ?? m < 0.42;
  const emberG = 0.3 + 0.4 * Math.max(0, Math.sin(t * 1.2)) + ember * 0.3;
  emberMat.color.setRGB(1, Math.min(1, emberG), 0.08);

  const arms = ([-1, 1] as const).map((s) => {
    const ga = g.arms[s > 0 ? 1 : 0];
    const swing = wa * ga.shX;
    let sh: [number, number, number] = [L(-0.1, 0.04, m) * (1 - wa) + swing - st * 0.35, 0, s * L(0.07, 0.17, m)];
    let el: [number, number, number] = [L(L(-0.42, -0.14, m), ga.elX + L(-0.22, 0, m), wa) - st * 0.7, 0, 0];
    let wr: [number, number, number] = [0, 0, 0];
    let isFist = fistDefault;
    const holds = s > 0 && holding;
    if (holds) {
      const k = holdK;
      sh = [L(-0.1, -0.5, k) + swing * (1 - k), 0, L(0.07, 0.32, k)];
      el = [L(-0.42, -1.95, k), L(0, -0.5, k), 0];
      wr = [L(0, 0.25, k), L(0, 1.1, k), 0];
      isFist = false;
    }
    const rk = s > 0 ? clamp01(reach) : 0;
    if (rk > 0) {
      // ease in/out so the arm lifts like a real reach, not linearly
      const e = rk * rk * (3 - 2 * rk);
      sh = [L(sh[0], -1.2, e), L(sh[1], 0.15, e), L(sh[2], 0.12, e)];
      el = [L(el[0], -0.45, e), L(el[1], 0, e), 0];
      wr = [L(wr[0], 0.1, e), L(wr[1], -0.2, e), L(wr[2], 0, e)];
      if (e > 0.2) isFist = false;
    }
    const pk = s > 0 ? clamp01(phone) : 0;
    if (pk > 0) {
      // forearm folds up, hand turns the screen toward his face
      const e = pk * pk * (3 - 2 * pk);
      sh = [L(sh[0], -0.75, e), L(sh[1], 0, e), L(sh[2], -0.1, e)];
      el = [L(el[0], -1.55, e), L(el[1], 0, e), L(el[2], -0.35, e)];
      wr = [L(wr[0], 0.3, e), L(wr[1], 0, e), L(wr[2], 0, e)];
      if (e > 0.15) isFist = false;
    }
    // Seated poses below were solved with a small FK fit (hands to lips, joint tip, page).
    const V3 = (v: [number, number, number], e: number, to: [number, number, number]): [number, number, number] => [
      L(v[0], to[0], e),
      L(v[1], to[1], e),
      L(v[2], to[2], e),
    ];
    const hk = clamp01(hands);
    if (hk > 0) {
      // both forearms fold in so the palms meet over his lap; `lick` lifts them to his lips
      const e = hk * hk * (3 - 2 * hk);
      const lk = clamp01(lick);
      const up = lk * lk * (3 - 2 * lk);
      const tw = Math.sin(twist) * 0.12;
      sh = V3(sh, e, [L(-0.64, -1.17, up), s * L(0.04, 0.09, up), -s * L(0.08, 0.21, up)]);
      el = V3(el, e, [L(-1.47, -2.16, up), s * L(0.01, 0.12, up), -s * L(0.47, 0.51, up)]);
      wr = V3(wr, e, [L(0.14, 0.29, up) + s * tw, -s * 0.2 + s * tw * 2, s * 0.02]);
      if (e > 0.15) isFist = false;
    }
    const lp = holds ? clamp01(lips) : 0;
    if (lp > 0) {
      // the joint's end at his lips
      const e = lp * lp * (3 - 2 * lp);
      sh = V3(sh, e, [-1.42, -0.38, -0.22]);
      el = V3(el, e, [-2.31, 0.14, -0.36]);
      wr = V3(wr, e, [0.62, 1.51, 0.35]);
    }
    const lt = s < 0 ? clamp01(lighter) : 0;
    if (lt > 0) {
      // left hand brings the lighter flame under the joint tip
      const e = lt * lt * (3 - 2 * lt);
      sh = V3(sh, e, [-0.81, 0.01, 0.09]);
      el = V3(el, e, [-2.1, -0.43, 0.56]);
      wr = V3(wr, e, [0.11, 0, 0.02]);
      isFist = true;
    }
    const rd = s > 0 ? clamp01(reachDown) : 0;
    if (rd > 0) {
      const e = rd * rd * (3 - 2 * rd);
      sh = V3(sh, e, [-0.73, -0.18, 0.16]);
      el = V3(el, e, [-0.03, 0, 0]);
      wr = V3(wr, e, [0.33, 0, 0]);
      isFist = false;
    }
    const dk = clamp01(draw);
    if (dk > 0) {
      // sketchbook on his thighs: left hand pins its edge, right hand draws small strokes
      const e = dk * dk * (3 - 2 * dk);
      const sx = s > 0 ? Math.sin(drawT * 9) * 0.04 + Math.sin(drawT * 2.3) * 0.07 : 0;
      const sy = s > 0 ? Math.sin(drawT * 6.1 + 1) * 0.05 : 0;
      sh = V3(sh, e, s > 0 ? [-0.41 + sy, -0.07, -0.07 + sx] : [-0.28, -0.02, -0.13]);
      el = V3(el, e, s > 0 ? [-0.44, -0.12, -0.4] : [-0.69, 0.09, 0.5]);
      wr = V3(wr, e, s > 0 ? [-0.19, 0, 0] : [-0.15, 0, 0]);
      isFist = s > 0;
    }
    if (s > 0 && (tin || box)) isFist = false;
    if (s > 0 && (pencil || (dk > 0.3 && !holding))) isFist = true;
    return { s, shY: 0.43 + L(0.02, -0.01, m), sh, el, wr, isFist, holds };
  });

  return (
    <group {...groupProps}>
      <group position={[pelvisX, pelvisY, 0]} rotation={[0, pelvisYaw, pelvisRoll]}>
        <Part geometry={parts.pelvis} material={S.jean} />

        {legs.map((g) => (
          <group key={g.s} position={[g.s * 0.09, -0.05, 0]} rotation={[...g.hip]}>
            <Part geometry={parts.thigh} material={S.jean} />
            <group position={[0, -0.44, 0]} rotation={[g.knee, 0, 0]}>
              <Part geometry={parts.shin} material={S.jean} />
              <group position={[0, -0.405, 0]} rotation={[g.ankX, 0, g.ankZ]}>
                <Part geometry={parts.shoeR} material={S.shoe} mirror={g.s < 0} />
              </group>
            </group>
          </group>
        ))}

        {draw > 0.05 && (
          <group position={[0, 0.04, 0.3]} rotation={[-0.25, 0, 0]} scale={Math.min(1, draw * 1.5)}>
            <mesh castShadow receiveShadow>
              <boxGeometry args={[0.3, 0.018, 0.22]} />
              <meshStandardMaterial color="#2a2430" roughness={0.8} />
            </mesh>
            <mesh position={[0, 0.0095, 0]} rotation={[-Math.PI / 2, 0, Math.PI]} receiveShadow>
              <planeGeometry args={[0.28, 0.2]} />
              {page ? <meshStandardMaterial map={page} roughness={1} /> : <meshStandardMaterial color="#f4efe6" roughness={1} />}
            </mesh>
          </group>
        )}

        <group rotation={[torsoX, torsoYaw, torsoZ - pelvisRoll * 0.6]}>
          <group scale={chestScale}>
            <Part geometry={parts.hoodie} material={S.cloth} />
            {/* neck: fills the collar opening, which read as a black hole in close-ups */}
            <mesh position={[0, 0.6, 0.0]} material={S.lid} castShadow>
              <cylinderGeometry args={[0.052, 0.06, 0.18, 16]} />
            </mesh>
            {[-1, 1].map((s) => (
              <mesh
                key={s}
                geometry={S.stringGeo}
                material={S.string}
                position={[s * 0.032, 0.43, 0.112]}
                rotation={[0.1, 0, 0]}
                castShadow
              />
            ))}

            {/* head */}
            <group position={[0, 0.69, 0.005]} rotation={headRot} visible={!hideHead}>
              <Part geometry={headGeo} material={S.skin} />
              <Part geometry={parts.hair} material={S.hair} />
              {([-1, 1] as const).map((s, i) => (
                <group key={s}>
                  <group position={[s * 0.032, 0.008, 0.068]}>
                    <mesh geometry={S.eyeGeo} material={S.eye} rotation={[L(0.05, -0.08, m), 0, 0]} />
                    <mesh geometry={S.lidGeo} material={S.lid} rotation={[L(-0.42, 0.05, m) + blink, 0, 0]} />
                    <mesh geometry={S.lowLidGeo} material={S.lid} rotation={[Math.PI + 0.88, 0, 0]} />
                  </group>
                  <group position={[s * 0.012, 0.034, 0.091]} rotation={[0, 0, s * L(-0.18, 0.05, m)]}>
                    <mesh geometry={S.brows[i]} material={S.brow} />
                  </group>
                </group>
              ))}
              {hat === "fedora" && (
                <group position={[0, 0.06, -0.012]} rotation={[-0.08, 0, 0]}>
                  <Part geometry={parts.fedora} material={S.hat} />
                </group>
              )}
              {hat === "beanie" && (
                // The sheet sat this at the head origin, which put its front rim
                // inside the head in front of the eyeballs. Lifted onto the forehead.
                <group position={[0, 0.042, -0.006]} scale={1.04}>
                  <Part geometry={parts.beanie} material={S.cloth} />
                </group>
              )}
            </group>

            {/* arms */}
            {arms.map((a) => (
              <group key={a.s} position={[a.s * 0.2, a.shY, -0.01]} rotation={a.sh}>
                <Part geometry={parts.upperArm} material={S.cloth} />
                <group position={[0, -0.29, 0]} rotation={a.el}>
                  <Part geometry={parts.foreArm} material={S.cloth} />
                  <group position={[0, -0.228, 0]} rotation={a.wr}>
                    <Part
                      geometry={a.isFist ? parts.fistR : parts.handR}
                      material={S.skin}
                      mirror={a.s < 0}
                    />
                    {[0, 1].map((row) =>
                      Array.from({ length: BEADS_PER_ROW }, (_, i) => {
                        const ang = (i / BEADS_PER_ROW) * Math.PI * 2;
                        return (
                          <mesh
                            key={`${row}-${i}`}
                            geometry={S.beadGeo}
                            material={S.beads[(i + row) % 4]}
                            position={[Math.cos(ang) * 0.028, -0.022 - row * 0.011, Math.sin(ang) * 0.03]}
                            castShadow
                          />
                        );
                      }),
                    )}
                    {card && a.s > 0 && (
                      <group position={[0.02, -0.1, 0.02]} rotation={[0.2, Math.PI / 2, 0]}>
                        <mesh castShadow>
                          <boxGeometry args={[0.055, 0.085, 0.004]} />
                          <meshStandardMaterial color="#e9e6df" roughness={0.4} />
                        </mesh>
                        <mesh position={[0, 0.02, 0.0025]}>
                          <planeGeometry args={[0.045, 0.015]} />
                          <meshStandardMaterial color="#1e7a3c" roughness={0.5} />
                        </mesh>
                      </group>
                    )}
                    {a.s > 0 && phone > 0 && (
                      <group position={[-0.005, -0.085, 0.03]} rotation={[0, 0, Math.PI]}>
                        <mesh castShadow>
                          <boxGeometry args={[0.072, 0.15, 0.009]} />
                          <meshStandardMaterial color="#17171c" roughness={0.35} metalness={0.3} />
                        </mesh>
                        <mesh position={[0, 0, 0.0047]}>
                          <planeGeometry args={[0.064, 0.138]} />
                          {phoneScreen ? (
                            <meshBasicMaterial map={phoneScreen} toneMapped={false} />
                          ) : (
                            <meshStandardMaterial color="#0b0c10" roughness={0.1} />
                          )}
                        </mesh>
                      </group>
                    )}
                    {a.s > 0 && pencil && (
                      <group position={[0.0, -0.075, 0.01]} rotation={[0, 0, Math.PI / 2]}>
                        {[-1, 1].map((side) => {
                          const broken = pencil === "snapped";
                          const bend = broken ? side * (0.3 + 0.6 * clamp01(snap)) : 0;
                          return (
                            <group key={side} position={[side * (broken ? 0.006 : 0), 0, 0]} rotation={[0, bend, 0]}>
                              <mesh position={[side * 0.045, 0, 0]} rotation={[0, 0, Math.PI / 2]} castShadow>
                                <cylinderGeometry args={[0.0045, 0.0045, 0.09, 6]} />
                                <meshStandardMaterial color="#e8b23a" roughness={0.6} />
                              </mesh>
                              {side > 0 && (
                                <mesh position={[0.1, 0, 0]} rotation={[0, 0, -Math.PI / 2]}>
                                  <coneGeometry args={[0.0045, 0.02, 6]} />
                                  <meshStandardMaterial color="#d9b48a" roughness={0.8} />
                                </mesh>
                              )}
                            </group>
                          );
                        })}
                      </group>
                    )}
                    {a.s > 0 && tin && (
                      <mesh position={[-0.01, -0.09, 0.035]} rotation={[Math.PI / 2, 0, 0]} castShadow>
                        <cylinderGeometry args={[0.055, 0.055, 0.04, 24]} />
                        <meshStandardMaterial color="#b8bcc4" metalness={0.85} roughness={0.3} />
                      </mesh>
                    )}
                    {a.s > 0 && box && (
                      <group position={[-0.01, -0.12, 0.02]}>
                        <mesh castShadow>
                          <boxGeometry args={[0.2, 0.07, 0.13]} />
                          <meshStandardMaterial color="#5a3a24" roughness={0.7} />
                        </mesh>
                        <mesh position={[0, 0.037, 0]}>
                          <boxGeometry args={[0.204, 0.008, 0.134]} />
                          <meshStandardMaterial color="#6a4630" roughness={0.6} />
                        </mesh>
                      </group>
                    )}
                    {a.s > 0 && hands > 0.3 && handsItem === "grinder" && (
                      <group position={[-0.045, -0.1, 0.03]} rotation={[0, 0, Math.PI / 2]}>
                        <mesh castShadow>
                          <cylinderGeometry args={[0.035, 0.035, 0.03, 24]} />
                          <meshStandardMaterial color="#8f9299" metalness={0.8} roughness={0.35} />
                        </mesh>
                        <group position={[0, 0.03, 0]} rotation={[0, twist, 0]}>
                          <mesh castShadow>
                            <cylinderGeometry args={[0.036, 0.036, 0.028, 12]} />
                            <meshStandardMaterial color="#a2a5ac" metalness={0.8} roughness={0.3} />
                          </mesh>
                        </group>
                      </group>
                    )}
                    {a.s > 0 && hands > 0.3 && handsItem === "joint" && (
                      <group position={[-0.05, -0.1, 0.03]} rotation={[twist, 0, Math.PI / 2]}>
                        <mesh geometry={S.jointGeo} material={S.paper} castShadow scale={[1.1, 1.3, 1.1]} />
                      </group>
                    )}
                    {a.s < 0 && lighter > 0.05 && (
                      <group position={[0, -0.09, 0.02]}>
                        <mesh castShadow>
                          <boxGeometry args={[0.024, 0.07, 0.013]} />
                          <meshStandardMaterial color="#c94a3a" roughness={0.4} />
                        </mesh>
                        {flame > 0.02 && (
                          <mesh position={[0, -0.05 - 0.012 * flame, 0]} rotation={[Math.PI, 0, 0]} scale={[0.6 + 0.4 * flame, 0.5 + 0.8 * flame, 0.6 + 0.4 * flame]}>
                            <coneGeometry args={[0.008, 0.035, 10]} />
                            <meshBasicMaterial color="#ffc46a" toneMapped={false} transparent opacity={0.9} />
                          </mesh>
                        )}
                        {flame > 0.02 && <pointLight position={[0, -0.07, 0.03]} color="#ffa040" intensity={0.6 * flame} distance={1.6} decay={2} />}
                      </group>
                    )}
                    {a.s > 0 && draw > 0.3 && !holding && (
                      <group position={[0.0, -0.08, 0.02]} rotation={[0.6, 0, 0.3]}>
                        <mesh rotation={[0, 0, 0]} castShadow>
                          <cylinderGeometry args={[0.0042, 0.0042, 0.15, 6]} />
                          <meshStandardMaterial color="#e8b23a" roughness={0.6} />
                        </mesh>
                      </group>
                    )}
                    {a.holds && (
                      <group position={[-0.012, -0.1, 0.03]} rotation={[0, 0, 1.3]}>
                        <mesh geometry={S.jointGeo} material={S.paper} castShadow />
                        {lit > 0.02 && (
                          <mesh
                            geometry={S.emberGeo}
                            material={emberMat}
                            position={[0, -0.036, 0]}
                            scale={(1 + ember * 0.4) * Math.min(1, lit)}
                          />
                        )}
                      </group>
                    )}
                  </group>
                </group>
              </group>
            ))}
          </group>
        </group>
      </group>
    </group>
  );
};
