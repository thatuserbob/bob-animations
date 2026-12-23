// Export Bob's sculpt (public/bob/bob.bin + bob.json) to a GLB for Blender.
// Rigid parts are laid out in the same rest hierarchy Bob.tsx uses (standing,
// arms down), each part its own node whose origin is its joint pivot, so a
// rig can be built straight from the node origins. Left limbs are baked
// mirrors of the right-side parts. Also writes the joint table as JSON.
//
//   node tools/export-bob-glb.mjs   ->  blender/bob.glb, blender/bob-joints.json
import fs from "node:fs";
import path from "node:path";

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const meta = JSON.parse(fs.readFileSync(path.join(root, "public/bob/bob.json"), "utf8")).parts;
const bin = fs.readFileSync(path.join(root, "public/bob/bob.bin"));
const buf = bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength);

const srgbToLinear = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const decode = (name, mirror = false) => {
  const p = meta[name];
  const q = new Int16Array(buf, p.p, p.vc * 3);
  const pos = new Float32Array(p.vc * 3);
  for (let i = 0; i < pos.length; i++) {
    const a = i % 3;
    pos[i] = ((q[i] + 32768) / 65535) * (p.mx[a] - p.mn[a]) + p.mn[a];
  }
  const n8 = new Int8Array(buf, p.n, p.vc * 3);
  const nor = new Float32Array(p.vc * 3);
  for (let i = 0; i < p.vc; i++) {
    const x = Math.max(-1, n8[i * 3] / 127), y = Math.max(-1, n8[i * 3 + 1] / 127), z = Math.max(-1, n8[i * 3 + 2] / 127);
    const l = Math.hypot(x, y, z) || 1;
    nor.set([x / l, y / l, z / l], i * 3);
  }
  const c8 = new Uint8Array(buf, p.c, p.vc * 3);
  const col = new Float32Array(p.vc * 3);
  for (let i = 0; i < col.length; i++) col[i] = srgbToLinear(c8[i] / 255);
  let idx = Uint32Array.from(p.big ? new Uint32Array(buf, p.i, p.ic) : new Uint16Array(buf, p.i, p.ic));
  if (mirror) {
    for (let i = 0; i < p.vc; i++) {
      pos[i * 3] = -pos[i * 3];
      nor[i * 3] = -nor[i * 3];
    }
    for (let i = 0; i < idx.length; i += 3) [idx[i + 1], idx[i + 2]] = [idx[i + 2], idx[i + 1]];
  }
  return { pos, nor, col, idx, vc: p.vc };
};

// rest hierarchy (metres, three.js Y-up), from Bob.tsx at mood 0.5 standing
const SH_Y = 0.435;
const NODES = [
  { name: "pelvis", part: "pelvis", parent: null, t: [0, 0.985, 0] },
  { name: "torso", part: "hoodie", parent: "pelvis", t: [0, 0, 0] },
  { name: "head", part: "head", parent: "torso", t: [0, 0.69, 0.005] },
  { name: "hair", part: "hair", parent: "head", t: [0, 0, 0] },
  { name: "fedora", part: "fedora", parent: "head", t: [0, 0.06, -0.012], hidden: true },
  { name: "beanie", part: "beanie", parent: "head", t: [0, 0.042, -0.006], hidden: true },
];
for (const [s, side] of [[1, "R"], [-1, "L"]]) {
  const m = s < 0;
  NODES.push(
    { name: `thigh.${side}`, part: "thigh", parent: "pelvis", t: [s * 0.09, -0.05, 0], mirror: m },
    { name: `shin.${side}`, part: "shin", parent: `thigh.${side}`, t: [0, -0.44, 0], mirror: m },
    { name: `foot.${side}`, part: "shoeR", parent: `shin.${side}`, t: [0, -0.405, 0], mirror: m },
    { name: `upperArm.${side}`, part: "upperArm", parent: "torso", t: [s * 0.2, SH_Y, -0.01], mirror: m },
    { name: `foreArm.${side}`, part: "foreArm", parent: `upperArm.${side}`, t: [0, -0.29, 0], mirror: m },
    { name: `hand.${side}`, part: "handR", parent: `foreArm.${side}`, t: [0, -0.228, 0], mirror: m },
  );
}
// NB "R" here is Bob.tsx's s = +1 arm, which sits on +x (viewer's right when he faces the camera).

const chunks = [];
let offset = 0;
const views = [], accessors = [], meshes = [], nodes = [];
const addView = (arr, target) => {
  const b = Buffer.from(arr.buffer, arr.byteOffset, arr.byteLength);
  const pad = (4 - (b.length % 4)) % 4;
  chunks.push(b, Buffer.alloc(pad));
  views.push({ buffer: 0, byteOffset: offset, byteLength: b.length, ...(target ? { target } : {}) });
  offset += b.length + pad;
  return views.length - 1;
};
const addAcc = (arr, type, ct, count, target, minmax) => {
  accessors.push({ bufferView: addView(arr, target), componentType: ct, count, type, ...(minmax ?? {}) });
  return accessors.length - 1;
};
const materials = [{ name: "bob_vertex_colour", pbrMetallicRoughness: { baseColorFactor: [1, 1, 1, 1], metallicFactor: 0, roughnessFactor: 0.75 } }];

const index = new Map(NODES.map((n, i) => [n.name, i]));
for (const n of NODES) {
  const g = decode(n.part, n.mirror);
  const mn = [Infinity, Infinity, Infinity], mx = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < g.vc; i++) for (let a = 0; a < 3; a++) {
    mn[a] = Math.min(mn[a], g.pos[i * 3 + a]);
    mx[a] = Math.max(mx[a], g.pos[i * 3 + a]);
  }
  const prim = {
    attributes: {
      POSITION: addAcc(g.pos, "VEC3", 5126, g.vc, 34962, { min: mn, max: mx }),
      NORMAL: addAcc(g.nor, "VEC3", 5126, g.vc, 34962),
      COLOR_0: addAcc(g.col, "VEC3", 5126, g.vc, 34962),
    },
    indices: addAcc(g.idx, "SCALAR", 5125, g.idx.length, 34963),
    material: 0,
  };
  meshes.push({ name: n.name, primitives: [prim] });
  nodes.push({ name: n.name, mesh: meshes.length - 1, translation: n.t, ...(n.hidden ? { extras: { hidden: true } } : {}) });
}
NODES.forEach((n, i) => {
  if (!n.parent) return;
  const p = nodes[index.get(n.parent)];
  (p.children ??= []).push(i);
});
const rootNode = nodes.length;
nodes.push({ name: "Bob", children: [index.get("pelvis")] });

const gltf = {
  asset: { version: "2.0", generator: "bob-animations/tools/export-bob-glb.mjs" },
  scene: 0,
  scenes: [{ name: "Bob", nodes: [rootNode] }],
  nodes, meshes, materials, accessors, bufferViews: views,
  buffers: [{ byteLength: offset }],
};
const json = Buffer.from(JSON.stringify(gltf));
const jpad = Buffer.alloc((4 - (json.length % 4)) % 4, 0x20);
const binBuf = Buffer.concat(chunks);
const total = 12 + 8 + json.length + jpad.length + 8 + binBuf.length;
const header = Buffer.alloc(12);
header.writeUInt32LE(0x46546c67, 0); header.writeUInt32LE(2, 4); header.writeUInt32LE(total, 8);
const jh = Buffer.alloc(8); jh.writeUInt32LE(json.length + jpad.length, 0); jh.writeUInt32LE(0x4e4f534a, 4);
const bh = Buffer.alloc(8); bh.writeUInt32LE(binBuf.length, 0); bh.writeUInt32LE(0x004e4942, 4);
fs.writeFileSync(path.join(root, "blender/bob.glb"), Buffer.concat([header, jh, json, jpad, bh, binBuf]));

// world-space joint pivots (rest pose), three.js Y-up metres
const world = {};
for (const n of NODES) {
  const p = n.parent ? world[n.parent] : [0, 0, 0];
  world[n.name] = [p[0] + n.t[0], p[1] + n.t[1], p[2] + n.t[2]];
}
const joints = Object.fromEntries(NODES.filter((n) => !["hair", "fedora", "beanie"].includes(n.name)).map((n) => [n.name, { parent: n.parent, head: world[n.name] }]));
joints["head"].tail = [0, world.head[1] + 0.2, 0.005];
fs.writeFileSync(path.join(root, "blender/bob-joints.json"), JSON.stringify({ units: "metres, three.js Y-up (Blender: x, -z, y)", joints }, null, 2));
console.log("wrote blender/bob.glb", (total / 1e6).toFixed(1), "MB,", NODES.length, "parts");
