import { useFrame, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import type { SampleRegistry } from "./MotionBlur";

// Comic-ink finish from Bob's character sheet: chromatic misregistration,
// halftone dots in the shadows, depth-edge ink lines and film grain. `mood`
// fades it out (0 = full ink, 1 = clean / warm). Render it last inside
// <ThreeCanvas>; it takes over drawing the scene.
//
// useFrame here only performs the draw that @remotion/three's advance()
// triggers. It reads no clock: all animated values come in as props.

const frag = /* glsl */ `
uniform sampler2D tColor;
uniform sampler2D tDepth;
uniform vec2 res;
uniform float time, mood, on, cn, cf, px, weight;
varying vec2 vUv;

float hash(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
float lum(vec3 c){ return dot(c, vec3(.299, .587, .114)); }
vec3 toSRGB(vec3 c){
  c = max(c, 0.);
  return mix(c * 12.92, 1.055 * pow(c, vec3(1. / 2.4)) - .055, step(.0031308, c));
}
vec3 tex(vec2 uv){ return toSRGB(texture2D(tColor, uv).rgb); }
float linDepth(vec2 uv){
  float z = texture2D(tDepth, uv).x * 2. - 1.;
  return 2. * cn * cf / (cf + cn - z * (cf - cn));
}

void main(){
  vec3 c0 = tex(vUv);
  if (on < .5) { gl_FragColor = vec4(c0, weight); return; }
  float u = clamp(mood, 0., 1.);
  float fr = floor(time * 30.);

  // print misregistration
  vec2 o = vec2(.0018, .0009) * (1. - u * .7);
  vec3 c = vec3(tex(vUv + o).r, c0.g, tex(vUv - o).b);
  float l = lum(c);

  // halftone in the shadows (rotated 15deg screen)
  vec2 g = mat2(.966, -.259, .259, .966) * gl_FragCoord.xy / (4.5 * px);
  vec2 f = fract(g) - .5;
  float rr = (1. - l) * .5;
  float d = (1. - smoothstep(rr - .08, rr + .08, length(f))) * (1. - smoothstep(.3, .42, l));
  c = mix(c, c * .62, d * (.8 - .4 * u));

  // ink lines where depth jumps
  vec2 p = px * 1.2 / res;
  float z = linDepth(vUv);
  float e = abs(linDepth(vUv + vec2(p.x, 0.)) - z) + abs(linDepth(vUv - vec2(p.x, 0.)) - z)
          + abs(linDepth(vUv + vec2(0., p.y)) - z) + abs(linDepth(vUv - vec2(0., p.y)) - z);
  // far edges shimmer as they move: fade lines out with distance
  float ink = smoothstep(.015, .04, e / z) * (1. - u * .55) * (1. - smoothstep(25., 60., z));
  c = mix(c, vec3(.07, .05, .07), ink * .9);

  // grain
  c += (hash(gl_FragCoord.xy + fr) - .5) * .015;
  // weight < 1 when averaging motion-blur samples (additive blend)
  gl_FragColor = vec4(c, weight);
}
`;

const vert = /* glsl */ `
varying vec2 vUv;
void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }
`;

export type InkPassProps = {
  mood: number;
  /** Seconds; grain changes every frame. */
  time: number;
  enabled?: boolean;
  /** Halftone / line scale. 1 = tuned for a 1080 px short side. */
  scale?: number;
  /** Motion-blur samples (see MotionBlur.tsx): each is drawn, inked and averaged. */
  samples?: SampleRegistry;
};

const copyFrag = /* glsl */ `
uniform sampler2D tAcc;
varying vec2 vUv;
void main(){ gl_FragColor = vec4(texture2D(tAcc, vUv).rgb, 1.); }
`;

export const InkPass: React.FC<InkPassProps> = ({ mood, time, enabled = true, scale = 1, samples }) => {
  const gl = useThree((s) => s.gl);
  const size = useThree((s) => s.size);

  const { rt, mat, quadScene, quadCam, acc, copyMat, copyScene } = useMemo(() => {
    const depthTexture = new THREE.DepthTexture(2, 2);
    depthTexture.type = THREE.UnsignedIntType;
    const rt = new THREE.WebGLRenderTarget(2, 2, {
      type: THREE.HalfFloatType,
      samples: 4, // MSAA: kills jaggies on rain, limbs and sign edges
      depthTexture,
    });
    const mat = new THREE.ShaderMaterial({
      uniforms: {
        tColor: { value: rt.texture },
        tDepth: { value: depthTexture },
        res: { value: new THREE.Vector2(2, 2) },
        time: { value: 0 },
        mood: { value: 0 },
        on: { value: 1 },
        cn: { value: 0.1 },
        cf: { value: 100 },
        px: { value: 1 },
        weight: { value: 1 },
      },
      vertexShader: vert,
      fragmentShader: frag,
      depthTest: false,
      depthWrite: false,
    });
    const quadScene = new THREE.Scene();
    quadScene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), mat));
    const quadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    // motion blur: inked samples are summed here, then copied to the screen
    const acc = new THREE.WebGLRenderTarget(2, 2, { type: THREE.HalfFloatType, depthBuffer: false });
    const copyMat = new THREE.ShaderMaterial({
      uniforms: { tAcc: { value: acc.texture } },
      vertexShader: vert,
      fragmentShader: copyFrag,
      depthTest: false,
      depthWrite: false,
    });
    const copyScene = new THREE.Scene();
    copyScene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), copyMat));
    return { rt, mat, quadScene, quadCam, acc, copyMat, copyScene };
  }, []);

  useEffect(() => {
    const s = gl.getDrawingBufferSize(new THREE.Vector2());
    rt.setSize(s.x, s.y);
    acc.setSize(s.x, s.y);
    mat.uniforms.res.value.copy(s);
  }, [gl, rt, acc, mat, size.width, size.height]);

  useEffect(
    () => () => {
      rt.depthTexture?.dispose();
      rt.dispose();
      mat.dispose();
      acc.dispose();
      copyMat.dispose();
    },
    [rt, mat, acc, copyMat],
  );

  const latest = useRef({ mood, time, enabled, scale, samples });
  latest.current = { mood, time, enabled, scale, samples };

  useFrame(({ gl, scene, camera }) => {
    const v = latest.current;
    const u = mat.uniforms;
    u.mood.value = v.mood;
    u.time.value = v.time;
    u.on.value = v.enabled ? 1 : 0;
    u.px.value = (Math.min(u.res.value.x, u.res.value.y) / 600) * v.scale;

    // one inked image of `cam` into `target` (null = screen), scaled by `w`;
    // `add` keeps what is already in `target` (motion-blur accumulation)
    const autoClear = gl.autoClear;
    const draw = (cam: THREE.Camera, target: THREE.WebGLRenderTarget | null, w: number, add: boolean) => {
      if (cam instanceof THREE.PerspectiveCamera) {
        u.cn.value = cam.near;
        u.cf.value = cam.far;
      }
      u.weight.value = w;
      gl.autoClear = true; // scene background is painted by the clear
      gl.setRenderTarget(rt);
      gl.render(scene, cam);
      gl.autoClear = !add;
      gl.setRenderTarget(target);
      gl.render(quadScene, quadCam);
      gl.autoClear = autoClear;
    };

    const list = (v.samples?.current ?? []).filter((x): x is NonNullable<typeof x> => !!x);
    if (list.length <= 1) {
      if (list[0]) list[0].group.visible = true;
      mat.blending = THREE.NoBlending;
      draw(list[0]?.camera ?? camera, null, 1, false);
      return;
    }

    const clearColor = gl.getClearColor(new THREE.Color());
    const clearAlpha = gl.getClearAlpha();
    gl.setRenderTarget(acc);
    gl.setClearColor(0x000000, 0);
    gl.clear(true, false, false);
    gl.setClearColor(clearColor, clearAlpha);
    mat.blending = THREE.AdditiveBlending; // adds rgb * weight
    for (let i = 0; i < list.length; i++) {
      for (let j = 0; j < list.length; j++) list[j].group.visible = j === i;
      draw(list[i].camera, acc, 1 / list.length, true);
    }
    for (const x of list) x.group.visible = true;
    gl.setRenderTarget(null);
    gl.render(copyScene, quadCam);
  }, 1);

  return null;
};
