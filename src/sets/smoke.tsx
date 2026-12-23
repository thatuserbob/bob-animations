import { useEffect, useMemo } from "react";
import * as THREE from "three";
import { random } from "remotion";
import type { Vec3 } from "./kit";

// Seeded particles drawn as soft points: smoke puffs, ember wisps, lighter
// sparks, grinder crumbs. Every particle's state is a closed-form function of
// time (birth time from its index, drift from seeded random), so a frame can
// be rendered alone and motion-blur samples agree.

export type Puff = {
  seed: string;
  /** seconds: emission starts */
  t0: number;
  /** seconds of emission (0 = one burst) */
  dur: number;
  origin: Vec3;
  /** travel: direction x distance it carries before slowing */
  dir: Vec3;
  n: number;
  /** seconds each particle lives */
  life?: number;
  /** starting / end size in metres */
  size?: [number, number];
  /** peak opacity */
  alpha?: number;
  /** metres per second it rises */
  rise?: number;
  /** random spread in metres */
  spread?: number;
  color?: string;
  /** falls instead of drifting (crumbs, sparks) */
  gravity?: number;
  /** additive bright points (sparks) */
  glow?: boolean;
};

const vert = /* glsl */ `
attribute float aSize;
attribute float aAlpha;
varying float vAlpha;
uniform float uScale;
void main(){
  vec4 mv = modelViewMatrix * vec4(position, 1.);
  gl_Position = projectionMatrix * mv;
  gl_PointSize = aSize * uScale / max(0.01, -mv.z);
  vAlpha = aAlpha;
}`;

const frag = /* glsl */ `
uniform vec3 uColor;
uniform float uHard;
varying float vAlpha;
void main(){
  vec2 c = gl_PointCoord - .5;
  float d = length(c) * 2.;
  float a = mix(pow(max(0., 1. - d), 1.6), step(d, 1.), uHard);
  gl_FragColor = vec4(uColor, a * vAlpha);
}`;

const sm = (v: number) => {
  const k = Math.min(1, Math.max(0, v));
  return k * k * (3 - 2 * k);
};

/** Particle positions, sizes and alphas for one emitter at time `t`. */
export const puffState = (p: Puff, t: number) => {
  const life = p.life ?? 3;
  const [s0, s1] = p.size ?? [0.04, 0.35];
  const alpha = p.alpha ?? 0.3;
  const rise = p.rise ?? 0.08;
  const spread = p.spread ?? 0.05;
  const g = p.gravity ?? 0;
  const pos: number[] = [];
  const size: number[] = [];
  const al: number[] = [];
  for (let i = 0; i < p.n; i++) {
    const R = (k: string) => random(`${p.seed}-${i}-${k}`);
    const birth = p.t0 + (p.dur > 0 ? (p.dur * i) / p.n : R("b") * 0.06);
    const age = t - birth;
    const li = life * (0.7 + 0.6 * R("l"));
    if (age < 0 || age > li) continue;
    const u = age / li;
    // carried out fast, then slows (drag), then just rises and curls
    const carry = 1 - Math.exp(-age / 0.45);
    const jx = (R("x") - 0.5) * 2;
    const jy = (R("y") - 0.5) * 2;
    const jz = (R("z") - 0.5) * 2;
    const curl = Math.sin(age * (1.2 + R("c")) + R("p") * 6.28) * spread * 2 * u;
    const sp = spread * (0.4 + 2.2 * u);
    pos.push(
      p.origin[0] + p.dir[0] * carry * (0.8 + 0.4 * R("v")) + jx * sp + curl,
      p.origin[1] + p.dir[1] * carry * (0.8 + 0.4 * R("v")) + jy * sp * 0.6 + rise * age - 0.5 * g * age * age,
      p.origin[2] + p.dir[2] * carry * (0.8 + 0.4 * R("v")) + jz * sp + curl * 0.5,
    );
    size.push(s0 + (s1 - s0) * Math.pow(u, 0.6));
    al.push(alpha * sm(u / 0.08) * Math.pow(1 - u, 1.4));
  }
  return { pos, size, al };
};

const Emitter: React.FC<{ p: Puff; t: number }> = ({ p, t }) => {
  const mat = useMemo(
    () =>
      new THREE.ShaderMaterial({
        uniforms: { uColor: { value: new THREE.Color(p.color ?? "#d9d6d2") }, uScale: { value: 1 }, uHard: { value: p.glow ? 0.6 : 0 } },
        vertexShader: vert,
        fragmentShader: frag,
        transparent: true,
        depthWrite: false,
        blending: p.glow ? THREE.AdditiveBlending : THREE.NormalBlending,
      }),
    [p.color, p.glow],
  );
  const geo = useMemo(() => new THREE.BufferGeometry(), []);
  useEffect(
    () => () => {
      mat.dispose();
      geo.dispose();
    },
    [mat, geo],
  );
  const s = puffState(p, t);
  geo.setAttribute("position", new THREE.Float32BufferAttribute(s.pos, 3));
  geo.setAttribute("aSize", new THREE.Float32BufferAttribute(s.size, 1));
  geo.setAttribute("aAlpha", new THREE.Float32BufferAttribute(s.al, 1));
  geo.computeBoundingSphere();
  // point size in px per metre at 1 m: half the drawing buffer height / tan(fov/2), fov ~ 50 deg
  mat.uniforms.uScale.value = 1920 * 1.07;
  if (s.al.length === 0) return null;
  return <points geometry={geo} material={mat} frustumCulled={false} renderOrder={5} />;
};

export const Particles: React.FC<{ puffs: Puff[]; t: number }> = ({ puffs, t }) => (
  <>
    {puffs.map((p) => (
      <Emitter key={p.seed} p={p} t={t} />
    ))}
  </>
);
