import { useThree } from "@react-three/fiber";
import { useContext } from "react";
import * as THREE from "three";
import { SampleCamera } from "./MotionBlur";

type Vec3 = [number, number, number];

/**
 * Places the default camera from props during render, so each frame's camera
 * is a pure function of the frame. Compute position/target with interpolate().
 * Inside a motion-blur sample it drives that sample's own camera instead.
 */
export const CameraRig: React.FC<{
  position: Vec3;
  target: Vec3;
  fov?: number;
  roll?: number;
  near?: number;
  far?: number;
}> = ({ position, target, fov = 35, roll = 0, near = 0.05, far = 60 }) => {
  const own = useContext(SampleCamera);
  const def = useThree((s) => s.camera);
  const size = useThree((s) => s.size);
  const camera = own ?? def;
  if (camera instanceof THREE.PerspectiveCamera) {
    camera.position.set(...position);
    camera.up.set(Math.sin(roll), Math.cos(roll), 0);
    camera.lookAt(...target);
    // R3F keeps the default camera's aspect in step; sample cameras are ours
    const aspect = own ? size.width / size.height : camera.aspect;
    if (camera.fov !== fov || camera.near !== near || camera.far !== far || camera.aspect !== aspect) {
      camera.fov = fov;
      camera.near = near;
      camera.far = far;
      camera.aspect = aspect;
      camera.updateProjectionMatrix();
    }
  }
  return null;
};
