import { ThreeCanvas } from "@remotion/three";
import {
  AbsoluteFill,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { z } from "zod";
import { Bob } from "../../characters/bob/Bob";
import { CameraRig } from "../../lib/CameraRig";
import { InkPass } from "../../lib/InkPass";

// Look-dev turnaround: Bob spins while his mood goes tense -> hushed, cutting
// between full body, three-quarter and face views (like the character sheet).

export const bobTurnaroundSchema = z.object({
  hat: z.enum(["fedora", "beanie", "none"]),
  look: z.enum(["ink", "clean"]),
  holding: z.boolean(),
});

type Props = z.infer<typeof bobTurnaroundSchema>;

const PI = Math.PI;

const VIEWS = {
  body: { p: [0, 1.02, 4.6], l: [0, 0.95, 0], fov: 26 },
  three: { p: [1.15, 1.6, 2.05], l: [0, 1.3, 0], fov: 26 },
  face: { p: [0, 1.72, 0.82], l: [0, 1.69, 0], fov: 26 },
} as const;

export const StudioLights: React.FC = () => (
  <>
    <hemisphereLight args={["#fff2e4", "#5a5262", 0.55 * PI]} />
    <directionalLight
      position={[1.6, 3.2, 2.4]}
      color="#fff0dc"
      intensity={1.15 * PI}
      castShadow
      shadow-mapSize={[2048, 2048]}
      shadow-camera-left={-1}
      shadow-camera-right={1}
      shadow-camera-top={2.1}
      shadow-camera-bottom={-0.2}
      shadow-camera-near={0.5}
      shadow-camera-far={8}
      shadow-bias={-0.0008}
      shadow-normalBias={0.025}
    />
    <directionalLight position={[-2.5, 2.5, -2.5]} color="#9db4ff" intensity={1.0 * PI} />
    <directionalLight position={[2.5, 1.2, -2]} color="#ffb38a" intensity={0.45 * PI} />
    <directionalLight position={[-2, 1.5, 2.5]} color="#e8ecff" intensity={0.25 * PI} />
  </>
);

export const BobTurnaround: React.FC<Props> = ({ hat, look, holding }) => {
  const frame = useCurrentFrame();
  const { fps, width, height, durationInFrames } = useVideoConfig();

  const mood = interpolate(frame, [fps * 0.5, durationInFrames - fps * 0.5], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const ink = look === "ink";
  const onTwos = false; // smooth motion throughout (was: on twos while tense)
  const t = (onTwos ? Math.floor(frame / 2) * 2 : frame) / fps;
  const cut1 = Math.round(durationInFrames * 0.5);
  const cut2 = Math.round(durationInFrames * 0.75);
  const view = frame < cut1 ? VIEWS.body : frame < cut2 ? VIEWS.three : VIEWS.face;
  // Full turn on the wide shot; the closer views hold him facing camera.
  const yawRaw =
    frame < cut1
      ? 0.3 + (t * Math.PI * 2) / (cut1 / fps)
      : frame < cut2
        ? 0.2 + (t - cut1 / fps) * 0.08
        : -0.08 + (t - cut2 / fps) * 0.05;
  const yaw = onTwos ? Math.round(yawRaw * 24) / 24 : yawRaw;

  return (
    <AbsoluteFill style={{ backgroundColor: "#cbc5bc" }}>
      <ThreeCanvas width={width} height={height} shadows gl={{ antialias: false }}>
        <color attach="background" args={["#cbc5bc"]} />
        <CameraRig
          position={[...view.p]}
          target={[...view.l]}
          fov={view.fov}
        />
        <StudioLights />
        <mesh rotation={[-PI / 2, 0, 0]} receiveShadow>
          <circleGeometry args={[1.4, 64]} />
          <meshStandardMaterial color="#6f6860" roughness={1} />
        </mesh>
        <Bob mood={mood} t={t} hat={hat} holding={holding} rotation={[0, yaw, 0]} />
        <InkPass mood={mood} time={t} enabled={ink} />
      </ThreeCanvas>
    </AbsoluteFill>
  );
};
