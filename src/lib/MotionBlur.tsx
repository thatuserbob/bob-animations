import { createContext, useLayoutEffect, useMemo, useRef, type ReactNode } from "react";
import * as THREE from "three";

// Shutter motion blur inside one ThreeCanvas.
//
// Without blur, every frame is a perfectly sharp instant, and at 30 fps fast
// things (cars, rain, people passing the lens, camera moves) strobe: the
// "hard" look. A film camera instead exposes each frame for half its duration
// (180 degree shutter), so motion smears a little and reads as smooth.
//
// <MotionSamples> mounts the moving part of a scene once per sub-frame offset,
// each in its own group with its own camera. <InkPass samples={...}> then
// draws the samples one at a time and averages them. Static set dressing
// stays outside, drawn in every sample but built only once. All offsets are
// fixed fractions of a frame, so the result is still a pure function of the
// frame number.

export type Sample = { group: THREE.Object3D; camera: THREE.PerspectiveCamera };
export type SampleRegistry = { current: (Sample | undefined)[] };

/** Camera that CameraRig drives inside a sample (null = R3F default camera). */
export const SampleCamera = createContext<THREE.PerspectiveCamera | null>(null);

/** Sub-frame offsets (in frames) for `n` samples over a `shutter`-degree shutter, centred on the frame. */
export const shutterOffsets = (n: number, shutter = 180) =>
  n <= 1 ? [0] : Array.from({ length: n }, (_, i) => ((i + 0.5) / n - 0.5) * (shutter / 360));

const SampleScope: React.FC<{ index: number; registry: SampleRegistry; children: ReactNode }> = ({ index, registry, children }) => {
  const group = useRef<THREE.Group>(null);
  const camera = useMemo(() => new THREE.PerspectiveCamera(), []);
  useLayoutEffect(() => {
    registry.current[index] = { group: group.current!, camera };
    return () => {
      registry.current[index] = undefined;
    };
  }, [registry, index, camera]);
  return (
    <SampleCamera.Provider value={camera}>
      <group ref={group}>{children}</group>
    </SampleCamera.Provider>
  );
};

export const MotionSamples: React.FC<{
  offsets: number[];
  registry: SampleRegistry;
  render: (offset: number) => ReactNode;
}> = ({ offsets, registry, render }) => {
  registry.current.length = offsets.length;
  return (
    <>
      {offsets.map((o, i) => (
        <SampleScope key={i} index={i} registry={registry}>
          {render(o)}
        </SampleScope>
      ))}
    </>
  );
};
