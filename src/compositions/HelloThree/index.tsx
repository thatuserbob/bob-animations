import { ThreeCanvas } from "@remotion/three";
import {
  AbsoluteFill,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { z } from "zod";
import { progress } from "../../lib/motion";

export const helloThreeSchema = z.object({
  title: z.string(),
  color: z.string(),
});

type Props = z.infer<typeof helloThreeSchema>;

export const HelloThree: React.FC<Props> = ({ title, color }) => {
  const frame = useCurrentFrame();
  const { fps, width, height, durationInFrames } = useVideoConfig();

  // Drive everything from the frame number, never from useFrame/clock time:
  // Remotion renders frames out of order and in parallel.
  const pop = spring({ frame, fps, config: { damping: 12 } });
  const spin = progress(frame, 0, durationInFrames) * Math.PI * 2;
  const titleIn = progress(frame, 20, 45);

  return (
    <AbsoluteFill style={{ backgroundColor: "#0b0b10" }}>
      <ThreeCanvas width={width} height={height} camera={{ position: [0, 0, 5], fov: 45 }}>
        <ambientLight intensity={0.4} />
        <directionalLight position={[3, 4, 5]} intensity={2} />
        <mesh rotation={[spin * 0.5, spin, 0]} scale={pop}>
          <torusKnotGeometry args={[0.8, 0.28, 256, 32]} />
          <meshStandardMaterial color={color} roughness={0.25} metalness={0.4} />
        </mesh>
      </ThreeCanvas>
      <AbsoluteFill
        style={{
          justifyContent: "flex-end",
          alignItems: "center",
          paddingBottom: 120,
          fontFamily: "system-ui, sans-serif",
          fontSize: 72,
          fontWeight: 800,
          color: "white",
          opacity: titleIn,
          transform: `translateY(${(1 - titleIn) * 40}px)`,
        }}
      >
        {title}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
