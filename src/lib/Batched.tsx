import { useFrame } from "@react-three/fiber";
import { useEffect, useMemo, useRef, type ReactNode } from "react";
import * as THREE from "three";

// Draw-call batching for set dressing.
//
// The sets are built from thousands of small JSX meshes (bollards, palm
// fronds, crowd limbs, car parts). Each one is its own draw call, so wide
// shots ran at ~3,500 calls a frame and the Studio preview could not keep
// 30 fps. <Batched> leaves the JSX as written and, right before the frame is
// drawn, folds every mesh that shares a geometry shape and a material look
// into one InstancedMesh, hiding the originals. Calls drop to the number of
// distinct parts.
//
// `once`: the subtree never moves (memoised static set). It is baked a single
// time: geometry merged into one mesh per material (multi-material boxes are
// split per face), and all static shadow casters merged into a depth-only
// proxy so the shadow pass costs one or two draws. Without `once` the batch
// is rebuilt every frame as InstancedMeshes from the current transforms,
// which keeps it a pure function of the frame.
//
// Skipped (drawn as-is): transparent or multi-material meshes, meshes with
// children, custom shaders, lines/points, and anything with userData.noBatch.

/**
 * InstancedMeshes keyed by (geometry, material, shadow flags), refilled each
 * frame: begin(), add() every part, end(). Used by <Batched> and <Crowd>.
 */
export class InstancePool {
  private buckets = new Map<string, { mesh: THREE.InstancedMesh; n: number }>();
  constructor(private parent: THREE.Object3D, private ownsResources: boolean) {}

  begin() {
    for (const b of this.buckets.values()) b.n = 0;
  }

  add(key: string, geo: THREE.BufferGeometry, mat: THREE.Material, cast: boolean, receive: boolean, m: THREE.Matrix4) {
    let b = this.buckets.get(key);
    if (!b) {
      b = { mesh: this.make(this.ownsResources ? geo.clone() : geo, this.ownsResources ? mat.clone() : mat, 16, cast, receive), n: 0 };
      this.buckets.set(key, b);
    }
    if (b.n >= b.mesh.instanceMatrix.count) {
      const grown = this.make(b.mesh.geometry, b.mesh.material as THREE.Material, b.mesh.instanceMatrix.count * 2, cast, receive);
      grown.instanceMatrix.array.set(b.mesh.instanceMatrix.array);
      this.parent.remove(b.mesh);
      b.mesh.dispose();
      b.mesh = grown;
    }
    b.mesh.setMatrixAt(b.n++, m);
  }

  end() {
    for (const b of this.buckets.values()) {
      b.mesh.count = b.n;
      b.mesh.visible = b.n > 0;
      b.mesh.instanceMatrix.needsUpdate = true;
    }
  }

  dispose() {
    for (const b of this.buckets.values()) {
      this.parent.remove(b.mesh);
      if (this.ownsResources) {
        b.mesh.geometry.dispose();
        (b.mesh.material as THREE.Material).dispose();
      }
      b.mesh.dispose();
    }
    this.buckets.clear();
  }

  private make(geo: THREE.BufferGeometry, mat: THREE.Material, cap: number, cast: boolean, receive: boolean) {
    const mesh = new THREE.InstancedMesh(geo, mat, cap);
    mesh.castShadow = cast;
    mesh.receiveShadow = receive;
    mesh.frustumCulled = false;
    mesh.matrixAutoUpdate = false;
    this.parent.add(mesh);
    return mesh;
  }
}

export const geoKey = (g: THREE.BufferGeometry) => {
  const p = (g as THREE.BufferGeometry & { parameters?: unknown }).parameters;
  return p ? `${g.type}${JSON.stringify(p)}` : g.uuid;
};

const SIMPLE = new Set(["MeshStandardMaterial", "MeshBasicMaterial", "MeshLambertMaterial"]);
const FIELDS = [
  "color",
  "emissive",
  "emissiveIntensity",
  "roughness",
  "metalness",
  "map",
  "emissiveMap",
  "normalMap",
  "roughnessMap",
  "side",
  "flatShading",
  "toneMapped",
  "fog",
  "colorWrite",
  "depthWrite",
  "depthTest",
  "vertexColors",
  "alphaTest",
  "opacity",
  "blending",
  "wireframe",
] as const;

const matKeys = new WeakMap<THREE.Material, string | null>();
export const matKey = (m: THREE.Material): string | null => {
  if (matKeys.has(m)) return matKeys.get(m)!;
  let k: string | null;
  if (m.transparent || Object.prototype.hasOwnProperty.call(m, "onBeforeCompile")) k = null;
  else if (!SIMPLE.has(m.type)) k = m.uuid;
  else {
    const rec = m as unknown as Record<string, unknown>;
    k = m.type;
    for (const f of FIELDS) {
      const v = rec[f];
      k += "|" + (v instanceof THREE.Color ? v.getHexString() : v instanceof THREE.Texture ? v.uuid : String(v));
    }
  }
  // Materials are mutated in place when JSX props change; only cache for
  // shared/static materials keyed by identity, re-checking color each time
  // would cost more than it saves. Props on set materials are constant.
  matKeys.set(m, k);
  return k;
};

const canBatch = (o: THREE.Object3D): o is THREE.Mesh =>
  (o as THREE.Mesh).isMesh === true &&
  !(o as THREE.InstancedMesh).isInstancedMesh &&
  !(o as THREE.SkinnedMesh).isSkinnedMesh &&
  o.children.length === 0 &&
  !Array.isArray((o as THREE.Mesh).material) &&
  !o.userData.noBatch;


/* ---------- static merge ---------- */

type Piece = { geo: THREE.BufferGeometry; m: THREE.Matrix4; start: number; count: number };

const indexOf = (g: THREE.BufferGeometry) => {
  if (g.index) return g.index.array;
  const n = g.attributes.position.count;
  const a = new Uint32Array(n);
  for (let i = 0; i < n; i++) a[i] = i;
  return a;
};

/** Bake pieces into one indexed geometry in world space. */
const mergePieces = (pieces: Piece[], withShading: boolean) => {
  let nv = 0;
  let ni = 0;
  for (const p of pieces) {
    nv += p.geo.attributes.position.count;
    ni += p.count;
  }
  const pos = new Float32Array(nv * 3);
  const nor = withShading ? new Float32Array(nv * 3) : null;
  const uv = withShading ? new Float32Array(nv * 2) : null;
  const idx = new Uint32Array(ni);
  const v = new THREE.Vector3();
  const nm = new THREE.Matrix3();
  let vo = 0;
  let io = 0;
  for (const p of pieces) {
    const P = p.geo.attributes.position;
    const N = p.geo.attributes.normal;
    const U = p.geo.attributes.uv;
    nm.getNormalMatrix(p.m);
    const flip = p.m.determinant() < 0;
    for (let i = 0; i < P.count; i++) {
      v.fromBufferAttribute(P, i).applyMatrix4(p.m);
      pos.set([v.x, v.y, v.z], (vo + i) * 3);
      if (nor && N) {
        v.fromBufferAttribute(N, i).applyMatrix3(nm).normalize();
        nor.set([v.x, v.y, v.z], (vo + i) * 3);
      }
      if (uv && U) uv.set([U.getX(i), U.getY(i)], (vo + i) * 2);
    }
    const I = indexOf(p.geo);
    for (let k = 0; k < p.count; k += 3) {
      const a = I[p.start + k];
      const b = I[p.start + k + 1];
      const c = I[p.start + k + 2];
      idx[io++] = vo + a;
      idx[io++] = vo + (flip ? c : b);
      idx[io++] = vo + (flip ? b : c);
    }
    vo += P.count;
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  if (nor) g.setAttribute("normal", new THREE.BufferAttribute(nor, 3));
  if (uv) g.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
  g.setIndex(new THREE.BufferAttribute(idx, 1));
  g.computeBoundingSphere();
  return g;
};

/** Merge a static subtree into `dst`; returns the meshes it replaced. */
const bakeStatic = (root: THREE.Object3D, dst: THREE.Object3D) => {
  root.updateWorldMatrix(true, true);
  dst.updateWorldMatrix(true, false);
  const inv = dst.matrixWorld.clone().invert();
  const draw = new Map<string, { mat: THREE.Material; receive: boolean; pieces: Piece[] }>();
  const casters = new Map<THREE.Side, Piece[]>();
  const replaced: THREE.Mesh[] = [];

  const add = (o: THREE.Mesh, mat: THREE.Material, m: THREE.Matrix4, start: number, count: number) => {
    const piece = { geo: o.geometry, m, start, count };
    const key = `${matKey(mat)}#${o.receiveShadow ? 1 : 0}`;
    let d = draw.get(key);
    if (!d) draw.set(key, (d = { mat, receive: o.receiveShadow, pieces: [] }));
    d.pieces.push(piece);
    if (o.castShadow) {
      const side = mat.shadowSide ?? mat.side;
      let c = casters.get(side);
      if (!c) casters.set(side, (c = []));
      c.push(piece);
    }
  };

  const visit = (o: THREE.Object3D) => {
    if (!o.visible) return;
    const mesh = o as THREE.Mesh;
    if (mesh.isMesh && !(o as THREE.InstancedMesh).isInstancedMesh && !(o as THREE.SkinnedMesh).isSkinnedMesh && o.children.length === 0 && !o.userData.noBatch && mesh.geometry.attributes.position) {
      const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      if (mats.every((m) => matKey(m) !== null)) {
        const m = new THREE.Matrix4().multiplyMatrices(inv, o.matrixWorld);
        const total = mesh.geometry.index ? mesh.geometry.index.count : mesh.geometry.attributes.position.count;
        const dr = mesh.geometry.drawRange;
        if (Array.isArray(mesh.material)) {
          const groups = mesh.geometry.groups.length ? mesh.geometry.groups : [{ start: 0, count: total, materialIndex: 0 }];
          for (const g of groups) {
            const mat = mats[g.materialIndex ?? 0];
            if (mat) add(mesh, mat, m, g.start, Math.min(g.count, total - g.start));
          }
        } else {
          add(mesh, mats[0], m, dr.start, Math.min(dr.count, total - dr.start));
        }
        replaced.push(mesh);
        return;
      }
    }
    for (const c of o.children) visit(c);
  };
  visit(root);

  const made: THREE.Mesh[] = [];
  for (const { mat, receive, pieces } of draw.values()) {
    const mesh = new THREE.Mesh(mergePieces(pieces, true), mat.clone());
    mesh.receiveShadow = receive;
    mesh.matrixAutoUpdate = false;
    made.push(mesh);
  }
  // shadow casters: depth only, invisible in the colour pass
  for (const [side, pieces] of casters) {
    const proxy = new THREE.Mesh(
      mergePieces(pieces, false),
      new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false, side, fog: false }),
    );
    proxy.castShadow = true;
    proxy.matrixAutoUpdate = false;
    made.push(proxy);
  }
  for (const mesh of made) dst.add(mesh);
  for (const o of replaced) o.visible = false;
  return made;
};

export const Batched: React.FC<{ children: ReactNode; once?: boolean }> = ({ children, once = false }) => {
  const src = useRef<THREE.Group>(null);
  const out = useRef<THREE.Group>(null);
  const state = useRef({ pool: null as InstancePool | null, hidden: [] as THREE.Mesh[], baked: [] as THREE.Mesh[], done: false }).current;
  const tmp = useMemo(() => ({ m: new THREE.Matrix4(), inv: new THREE.Matrix4() }), []);

  useEffect(
    () => () => {
      state.pool?.dispose();
      state.pool = null;
      for (const m of state.baked) {
        m.geometry.dispose();
        (m.material as THREE.Material).dispose();
      }
      state.baked.length = 0;
    },
    [state],
  );

  useFrame(() => {
    const root = src.current;
    const dst = out.current;
    if (!root || !dst || state.done) return;
    if (once) {
      state.baked = bakeStatic(root, dst);
      state.done = true;
      return;
    }
    const pool = (state.pool ??= new InstancePool(dst, true));

    // un-hide last frame's batch so this pass sees the live tree
    for (const m of state.hidden) m.visible = true;
    state.hidden.length = 0;

    root.updateWorldMatrix(true, true);
    dst.updateWorldMatrix(true, false);
    tmp.inv.copy(dst.matrixWorld).invert();
    pool.begin();
    const visit = (o: THREE.Object3D) => {
      if (!o.visible) return;
      if (canBatch(o)) {
        const mk = matKey(o.material as THREE.Material);
        if (mk !== null) {
          const key = `${geoKey(o.geometry)}#${mk}#${o.castShadow ? 1 : 0}${o.receiveShadow ? 1 : 0}`;
          pool.add(key, o.geometry, o.material as THREE.Material, o.castShadow, o.receiveShadow, tmp.m.multiplyMatrices(tmp.inv, o.matrixWorld));
          o.visible = false;
          state.hidden.push(o);
          return;
        }
      }
      for (const c of o.children) visit(c);
    };
    visit(root);
    pool.end();
  }, -1);

  return (
    <>
      <group ref={src}>{children}</group>
      <group ref={out} />
    </>
  );
};
