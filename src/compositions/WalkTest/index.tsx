import { ThreeCanvas } from "@remotion/three";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { Bob } from "../../characters/bob/Bob";
import { CameraRig } from "../../lib/CameraRig";
import { Person } from "../../sets/people";

// Side-on gait check: Bob (tense, then calm) and a city walker on a 0.5 m
// grid. Camera tracks at walking speed, so planted feet slide backward
// across frame at exactly the grid's speed and never against it.

const SPEED = 1.2;

export const WalkTest: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, width, height, durationInFrames } = useVideoConfig();
  const t = frame / fps;
  const d = t * SPEED;
  const mood = frame < durationInFrames / 2 ? 0 : 1;
  return (
    <AbsoluteFill style={{ backgroundColor: "#cbc5bc" }}>
      <ThreeCanvas width={width} height={height} shadows>
        <color attach="background" args={["#cbc5bc"]} />
        <CameraRig position={[5.2, 1.0, d]} target={[0, 0.9, d]} fov={34} />
        <hemisphereLight args={["#ffffff", "#665f58", 2.2]} />
        <directionalLight position={[4, 6, 3]} intensity={2} castShadow shadow-mapSize={[2048, 2048]} shadow-camera-left={-4} shadow-camera-right={4} shadow-camera-top={4} shadow-camera-bottom={-4} />
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 20]} receiveShadow>
          <planeGeometry args={[8, 60]} />
          <meshStandardMaterial color="#8a837a" />
        </mesh>
        {Array.from({ length: 120 }, (_, i) => (
          <mesh key={i} position={[0, 0.002, -10 + i * 0.5]} rotation={[-Math.PI / 2, 0, 0]}>
            <planeGeometry args={[4, i % 2 ? 0.01 : 0.025]} />
            <meshBasicMaterial color="#3b3631" />
          </mesh>
        ))}
        <Bob mood={mood} t={t} position={[0.6, 0, d]} walk={d} hat="fedora" />
        <Person position={[-0.8, 0, d + 0.6]} walk={d} h={1.72} top="#1f2b44" bottom="#2c2f38" />
      </ThreeCanvas>
    </AbsoluteFill>
  );
};
