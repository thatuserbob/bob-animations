import type { ThreeElements } from "@react-three/fiber";
import { useEffect, useLayoutEffect, useRef } from "react";
import * as THREE from "three";
import { InstancePool } from "../lib/Batched";
import { gait, strideFor } from "../lib/gait";
import type { Vec3 } from "./kit";

// Faceless city people for crowds, coworkers, the giants and the boss shadow.
// Two-bone legs and arms driven by the same biomechanical gait as Bob, so
// feet plant and the body rides over them. Built at 1.75 m, scaled to `h`.

type GroupProps = Omit<ThreeElements["group"], "children">;

const mats = new Map<string, THREE.Material>();
const mat = (color: string, shadowOnly = false) => {
  const k = `${color}|${shadowOnly}`;
  let m = mats.get(k);
  if (!m) {
    m = new THREE.MeshStandardMaterial({
      color,
      roughness: 0.85,
      ...(shadowOnly ? { colorWrite: false, depthWrite: false } : {}),
    });
    mats.set(k, m);
  }
  return m;
};
const halos = new Map<number, THREE.Material>();
const haloMat = (o: number) => {
  const k = Math.round(o * 50) / 50;
  let m = halos.get(k);
  if (!m) {
    m = new THREE.MeshBasicMaterial({ color: "#ffffff", side: THREE.BackSide, transparent: true, opacity: k, toneMapped: false, fog: false });
    halos.set(k, m);
  }
  return m;
};

const geos = new Map<string, THREE.BufferGeometry>();
const cap = (r: number, len: number) => {
  const k = `c${r}|${len}`;
  let g = geos.get(k);
  if (!g) {
    g = new THREE.CapsuleGeometry(r, Math.max(0.001, len - 2 * r), 4, 12);
    geos.set(k, g);
  }
  return g;
};
const ball = new THREE.SphereGeometry(1, 16, 12);
const box = new THREE.BoxGeometry(1, 1, 1);
const canopy = new THREE.ConeGeometry(0.52, 0.22, 10, 1, true);
const skirtGeo = new THREE.CylinderGeometry(0.17, 0.26, 0.5, 14, 1, true);

const THIGH = 0.44;
const SHIN = 0.42;
const ANKLE = 0.07;
const STAND_HIP = THIGH + SHIN + ANKLE;

export type PersonProps = GroupProps & {
  h?: number;
  /** Metres walked (world units). Omit to stand. */
  walk?: number;
  /** Stride multiplier: <1 shuffles, >1 strides out. */
  pace?: number;
  top?: string;
  bottom?: string;
  skin?: string;
  shoes?: string;
  /** Sets top and bottom at once (silhouettes). */
  color?: string;
  skirt?: string;
  scarf?: string;
  umbrella?: string;
  backpack?: string;
  bag?: string;
  shoulders?: number;
  tie?: boolean;
  halo?: number;
  /** cast shadows (default true); off for distant crowd to save the shadow pass */
  cast?: boolean;
  shadowOnly?: boolean;
  headTurn?: number;
  /** Head down (rain, phone). */
  headDown?: number;
};

/** One drawn body part: world-ish matrix relative to the person's parent. */
export type PersonPart = { geo: THREE.BufferGeometry; mat: THREE.Material; m: THREE.Matrix4; cast: boolean; receive: boolean };

const stickGeo = new THREE.CylinderGeometry(0.008, 0.008, 1.05, 6);
const umbrellaMats = new Map<string, THREE.Material>();
const umbrellaMat = (color: string, canopy: boolean) => {
  let m = umbrellaMats.get(color);
  if (!m) {
    m = new THREE.MeshStandardMaterial(canopy ? { color, roughness: 0.5, side: THREE.DoubleSide } : { color });
    umbrellaMats.set(color, m);
  }
  return m;
};

const _p = new THREE.Vector3();
const _q = new THREE.Quaternion();
const _e = new THREE.Euler();
const _s = new THREE.Vector3();
const local = (pos: Vec3 = [0, 0, 0], rot: Vec3 = [0, 0, 0], scale: Vec3 = [1, 1, 1]) =>
  new THREE.Matrix4().compose(_p.set(...pos), _q.setFromEuler(_e.set(...rot)), _s.set(...scale));

/**
 * Pose a person as a flat list of parts, each matrix relative to `root`
 * (the person's placement incl. position/rotation). Pure function of props,
 * so a whole crowd can be posed without building any React elements.
 */
export function posePerson(
  {
    h = 1.75,
    walk,
    pace = 1,
    color,
    top = color ?? "#3a3d46",
    bottom = color ?? "#2c2f38",
    skin = color ?? "#4a2f22",
    shoes = color ?? "#16161a",
    skirt,
    scarf,
    umbrella,
    backpack,
    bag,
    shoulders = 1,
    tie,
    halo = 0,
    cast = true,
    shadowOnly,
    headTurn = 0,
    headDown = 0,
  }: Omit<PersonProps, keyof GroupProps>,
  root: THREE.Matrix4,
  out: PersonPart[],
) {
  const s = h / 1.75;
  const walking = walk !== undefined;
  const g = gait(walking ? walk / s : 0, {
    thigh: THIGH,
    shin: SHIN,
    ankleH: ANKLE,
    hipW: 0.09,
    stride: strideFor(1.75, pace),
    arm: umbrella ? 0.22 : 0.3,
  });
  const hipY = walking ? g.hipY : STAND_HIP - 0.005;

  // group(...) mirrors a JSX <group>: returns the child frame
  const group = (parent: THREE.Matrix4, pos?: Vec3, rot?: Vec3, scale?: Vec3) => new THREE.Matrix4().multiplyMatrices(parent, local(pos, rot, scale));
  const seg = (parent: THREE.Matrix4, geo: THREE.BufferGeometry, c: string, pos?: Vec3, rot?: Vec3, scale: Vec3 = [1, 1, 1]) => {
    out.push({ geo, mat: mat(c, shadowOnly), m: group(parent, pos, rot, scale), cast, receive: !shadowOnly });
    if (halo > 0) out.push({ geo, mat: haloMat(halo), m: group(parent, pos, rot, [scale[0] * 1.12, scale[1] * 1.05, scale[2] * 1.12]), cast: false, receive: false });
  };

  const body = group(root, undefined, undefined, [s, s, s]);
  const pelvis = group(body, [walking ? g.x : 0, hipY, 0], [0, walking ? g.yaw : 0, walking ? g.roll : 0]);
  seg(pelvis, cap(0.13, 0.34), bottom, [0, 0.03, 0], [0, 0, Math.PI / 2], [1, 1, 0.85]);
  ([-1, 1] as const).forEach((side, i) => {
    const L = g.legs[i];
    const hip = group(pelvis, [side * 0.09, 0, 0], walking ? [L.hipX, 0, L.hipZ] : [0, 0, side * 0.02]);
    seg(hip, cap(0.075, THIGH + 0.06), bottom, [0, -THIGH / 2, 0]);
    const knee = group(hip, [0, -THIGH, 0], [walking ? L.kneeX : 0, 0, 0]);
    seg(knee, cap(0.058, SHIN + 0.04), bottom, [0, -SHIN / 2, 0]);
    const ankle = group(knee, [0, -SHIN, 0], [walking ? L.ankleX : 0, 0, walking ? -L.hipZ : 0]);
    seg(ankle, box, shoes, [0, -ANKLE / 2 + 0.005, 0.05], undefined, [0.095, ANKLE, 0.26]);
  });
  if (skirt) seg(pelvis, skirtGeo, skirt, [0, -0.2, 0]);

  const trunk = group(pelvis, undefined, [walking ? g.torsoX : 0.02, walking ? g.torsoYaw : 0, walking ? -g.roll * 0.6 : 0]);
  seg(trunk, cap(0.17, 0.6), top, [0, 0.33, 0], undefined, [1.12 * shoulders, 1, 0.68]);
  seg(trunk, cap(0.05, 0.14), skin, [0, 0.66, 0.0]);
  const head = group(trunk, [0, 0.79, 0.01], [headDown + (walking ? g.headX : 0), headTurn - (walking ? g.yaw + g.torsoYaw : 0), 0]);
  seg(head, ball, skin, undefined, undefined, [0.095, 0.12, 0.105]);
  if (scarf) seg(head, ball, scarf, [0, 0.02, -0.01], undefined, [0.108, 0.125, 0.115]);
  if (tie) seg(trunk, box, "#5a1d22", [0, 0.38, 0.12], [0.1, 0, 0], [0.05, 0.34, 0.015]);
  if (backpack) seg(trunk, box, backpack, [0, 0.36, -0.15], undefined, [0.3, 0.38, 0.14]);

  ([-1, 1] as const).forEach((side, i) => {
    const A = g.arms[i];
    const holdsUmbrella = !!umbrella && side < 0;
    const shX = holdsUmbrella ? -0.55 : walking ? A.shX : 0.03;
    const elX = holdsUmbrella ? -1.45 : walking ? A.elX : -0.12;
    const shoulder = group(trunk, [side * 0.215 * shoulders, 0.55, 0], [shX, 0, side * 0.07]);
    seg(shoulder, cap(0.052, 0.32), top, [0, -0.15, 0]);
    const elbow = group(shoulder, [0, -0.3, 0], [elX, 0, 0]);
    seg(elbow, cap(0.045, 0.28), top, [0, -0.13, 0]);
    seg(elbow, ball, skin, [0, -0.29, 0], undefined, [0.04, 0.05, 0.045]);
    if (bag && side > 0) seg(elbow, box, bag, [0, -0.42, 0], undefined, [0.09, 0.2, 0.3]);
  });
  if (umbrella) {
    const u = group(trunk, [-0.16, 0.42, 0.3], [0.08, 0, 0.04]);
    out.push({ geo: stickGeo, mat: umbrellaMat("#202024", false), m: group(u, [0, 0.5, 0]), cast, receive: false });
    out.push({ geo: canopy, mat: umbrellaMat(umbrella, true), m: group(u, [0, 1.02, 0]), cast, receive: false });
  }
}

const IDENTITY = new THREE.Matrix4();

/** A single person as plain meshes (vendors, giants, close-ups). */
export const Person: React.FC<PersonProps> = (props) => {
  const { position, rotation, scale, h, walk, pace, color, top, bottom, skin, shoes, skirt, scarf, umbrella, backpack, bag, shoulders, tie, halo, cast, shadowOnly, headTurn, headDown, ...rest } = props;
  const parts: PersonPart[] = [];
  posePerson({ h, walk, pace, color, top, bottom, skin, shoes, skirt, scarf, umbrella, backpack, bag, shoulders, tie, halo, cast, shadowOnly, headTurn, headDown }, IDENTITY, parts);
  return (
    <group position={position} rotation={rotation} scale={scale} {...rest}>
      {parts.map((p, i) => (
        <mesh key={i} geometry={p.geo} material={p.mat} matrix={p.m} matrixAutoUpdate={false} castShadow={p.cast} receiveShadow={p.receive} />
      ))}
    </group>
  );
};

export type CrowdMember = Omit<PersonProps, keyof GroupProps> & { position: Vec3; rotation?: Vec3 };

/**
 * Many walkers drawn as shared InstancedMeshes, posed in plain JS each frame:
 * no React element per limb, so a 70-person crowd costs a few dozen draws and
 * almost no React work.
 */
export const Crowd: React.FC<{ people: CrowdMember[] }> = ({ people }) => {
  const ref = useRef<THREE.Group>(null);
  const pool = useRef<InstancePool | null>(null);
  useLayoutEffect(() => {
    if (!ref.current) return;
    const p = (pool.current ??= new InstancePool(ref.current, false));
    const parts: PersonPart[] = [];
    for (const { position, rotation = [0, 0, 0] as Vec3, ...look } of people) posePerson(look, local(position, rotation), parts);
    p.begin();
    for (const x of parts) p.add(`${x.geo.uuid}${x.mat.uuid}${x.cast ? 1 : 0}${x.receive ? 1 : 0}`, x.geo, x.mat, x.cast, x.receive, x.m);
    p.end();
  });
  useEffect(
    () => () => {
      pool.current?.dispose();
      pool.current = null;
    },
    [],
  );
  return <group ref={ref} />;
};
