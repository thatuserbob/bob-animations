import { BufferAttribute, BufferGeometry } from "three";
import { staticFile } from "remotion";

// Bob's sculpt, exported from the character sheet artifact as one binary blob
// (public/bob/bob.bin) plus an index (public/bob/bob.json). Per part:
// positions are int16 quantised into the part's bounding box, normals int8,
// vertex colours uint8 (sRGB), indices uint16 or uint32.

export const BOB_PART_NAMES = [
  "head",
  "hair",
  "handR",
  "fistR",
  "hoodie",
  "upperArm",
  "foreArm",
  "pelvis",
  "thigh",
  "shin",
  "shoeR",
  "fedora",
  "beanie",
] as const;

export type BobPartName = (typeof BOB_PART_NAMES)[number];
export type BobParts = Record<BobPartName, BufferGeometry>;

type Vec3 = [number, number, number];
type PartMeta = {
  vc: number;
  ic: number;
  big: boolean;
  mn: Vec3;
  mx: Vec3;
  p: number;
  n: number;
  c: number;
  i: number;
};

const srgbToLinear = (c: number) =>
  c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;

const decodePart = (buf: ArrayBuffer, p: PartMeta): BufferGeometry => {
  const q = new Int16Array(buf, p.p, p.vc * 3);
  const pos = new Float32Array(p.vc * 3);
  for (let i = 0; i < pos.length; i++) {
    const a = i % 3;
    pos[i] = ((q[i] + 32768) / 65535) * (p.mx[a] - p.mn[a]) + p.mn[a];
  }
  // Colours were authored for display space; convert so three's colour
  // management (linear working space) reproduces them.
  const c8 = new Uint8Array(buf, p.c, p.vc * 3);
  const col = new Float32Array(p.vc * 3);
  for (let i = 0; i < col.length; i++) col[i] = srgbToLinear(c8[i] / 255);

  const g = new BufferGeometry();
  g.setAttribute("position", new BufferAttribute(pos, 3));
  g.setAttribute(
    "normal",
    new BufferAttribute(new Int8Array(buf, p.n, p.vc * 3), 3, true),
  );
  g.setAttribute("color", new BufferAttribute(col, 3));
  g.setIndex(
    new BufferAttribute(
      p.big
        ? new Uint32Array(buf, p.i, p.ic)
        : new Uint16Array(buf, p.i, p.ic),
      1,
    ),
  );
  g.computeBoundingSphere();
  return g;
};

let loaded: BobParts | null = null;
let pending: Promise<BobParts> | null = null;

export const getLoadedBobParts = () => loaded;

export const loadBobParts = (): Promise<BobParts> => {
  if (loaded) return Promise.resolve(loaded);
  pending ??= (async () => {
    const [metaRes, binRes] = await Promise.all([
      fetch(staticFile("bob/bob.json")),
      fetch(staticFile("bob/bob.bin")),
    ]);
    if (!metaRes.ok || !binRes.ok) throw new Error("Could not fetch Bob mesh");
    const meta = (await metaRes.json()) as { parts: Record<string, PartMeta> };
    const buf = await binRes.arrayBuffer();
    const parts = {} as BobParts;
    for (const name of BOB_PART_NAMES) {
      const p = meta.parts[name];
      if (!p) throw new Error(`Bob mesh is missing part "${name}"`);
      parts[name] = decodePart(buf, p);
    }
    loaded = parts;
    return parts;
  })().catch((err) => {
    pending = null;
    throw err;
  });
  return pending;
};
