import { ThreeCanvas } from "@remotion/three";
import { useMemo } from "react";
import * as THREE from "three";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { Bob, type BobProps } from "../../characters/bob/Bob";
import { CameraRig } from "../../lib/CameraRig";

// Dev check for Bob's prop poses. Each frame is one pose + view.

type View = { p: [number, number, number]; l: [number, number, number]; fov: number; bob: Omit<BobProps, "mood" | "t">; mood?: number };

const SEAT_FRONT = { p: [0.0, 1.0, 1.2] as [number, number, number], l: [0, 0.85, 0.15] as [number, number, number], fov: 38 };
const SEAT_SIDE = { p: [1.1, 1.05, 0.45] as [number, number, number], l: [0, 0.85, 0.2] as [number, number, number], fov: 38 };

const VIEWS: View[] = [
  { p: [0, 1.4, 1.6], l: [0, 1.25, 0], fov: 40, bob: { phone: 1, headPitch: 0.35, hat: "fedora" } },
  { p: [0.9, 1.1, 0.9], l: [0.1, 0.85, 0.2], fov: 35, bob: { sit: 1, reach: 0.55, pencil: "whole", hat: "none" } },
  // 2-3 grinder
  { ...SEAT_FRONT, bob: { sit: 1, hands: 1, handsItem: "grinder", headPitch: 0.4, hat: "none" } },
  { ...SEAT_SIDE, bob: { sit: 1, hands: 1, handsItem: "grinder", twist: 0.8, headPitch: 0.4, hat: "none" } },
  // 4-5 roll + lick
  { ...SEAT_FRONT, bob: { sit: 1, hands: 1, handsItem: "joint", headPitch: 0.4, hat: "none" } },
  { ...SEAT_SIDE, bob: { sit: 1, hands: 1, lick: 1, handsItem: "joint", headPitch: 0.1, hat: "none" } },
  // 6-7 lighter
  { ...SEAT_FRONT, bob: { sit: 1, holding: true, lips: 1, lighter: 1, flame: 1, hat: "none" } },
  { ...SEAT_SIDE, bob: { sit: 1, holding: true, lips: 1, lighter: 1, flame: 1, hat: "none" } },
  // 8-9 draw
  { ...SEAT_FRONT, bob: { sit: 1, draw: 1, drawT: 0.5, headPitch: 0.5, hat: "none" } },
  { p: [0.45, 1.45, -0.25], l: [0, 0.6, 0.35], fov: 40, bob: { sit: 1, draw: 1, drawT: 0.5, headPitch: 0.5, hat: "none" } },
  // 10 tin
  { ...SEAT_FRONT, bob: { sit: 1, holding: true, lips: 1, lighter: 1, flame: 1, hat: "none" } },
  // 11 POV: head hidden, camera at his eyes, lighting up
  { p: [0, 1.24, -0.03], l: [0, 1.0, 0.85], fov: 70, bob: { sit: 1, holding: true, lips: 1, lighter: 1, flame: 1, hideHead: true, hat: "none" } },
];

export const POSE_VIEWS = VIEWS.length;

export const PoseTest: React.FC = () => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const v = VIEWS[Math.min(frame, VIEWS.length - 1)];
  const screen = useMemo(() => {
    const c = document.createElement("canvas");
    c.width = 128;
    c.height = 276;
    const x = c.getContext("2d")!;
    x.fillStyle = "#d9dde3";
    x.fillRect(0, 0, 128, 276);
    x.fillStyle = "#4f6a64";
    x.fillRect(0, 0, 128, 40);
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    return t;
  }, []);
  return (
    <AbsoluteFill style={{ backgroundColor: "#cbc5bc" }}>
      <ThreeCanvas width={width} height={height} shadows>
        <color attach="background" args={["#cbc5bc"]} />
        <CameraRig position={v.p} target={v.l} fov={v.fov} />
        <hemisphereLight args={["#ffffff", "#665f58", 2.2]} />
        <directionalLight position={[2, 4, 3]} intensity={2} />
        <mesh position={[0, 0.25, -0.05]}>
          <boxGeometry args={[0.7, 0.4, 0.5]} />
          <meshStandardMaterial color="#7c706b" />
        </mesh>
        <Bob mood={v.mood ?? 0.3} t={0} phoneScreen={screen} {...v.bob} />
      </ThreeCanvas>
    </AbsoluteFill>
  );
};
