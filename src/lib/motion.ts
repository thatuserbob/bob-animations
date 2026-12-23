import { Easing, interpolate } from "remotion";

/** 0 -> 1 between two frames, clamped, with ease-in-out by default. */
export const progress = (
  frame: number,
  start: number,
  end: number,
  easing: (t: number) => number = Easing.inOut(Easing.cubic),
) =>
  interpolate(frame, [start, end], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing,
  });
