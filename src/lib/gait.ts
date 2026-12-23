// Biomechanical walk. Pure function of distance walked, so it is frame-exact
// and the feet never slide: each stance foot is pinned to the ground while
// the body passes over it, and two-bone IK solves hip + knee to reach it.
//
// Gait facts used (normal adult walking):
// - Stance ~60% of the cycle, swing ~40%; two short double-support phases.
// - Step length ~0.41 x height; cadence ~100-120 steps/min (~0.9-1 stride/s).
// - Pelvis is an inverted pendulum: lowest at heel strike (double support),
//   highest at mid-stance -> two vertical bobs per stride, ~4-5 cm.
// - Pelvis shifts ~2-3 cm toward the stance leg (once per stride), drops on
//   the swing side (~4 deg) and rotates ~4-5 deg forward with the swing leg.
// - Thorax counter-rotates against the pelvis; arms swing opposite their own
//   leg and trail it slightly; elbows bend more on the forward swing.
// - Ankle: heel strike toes-up, foot flat by ~15% of stance, heel rises in
//   late stance, push-off on the toes, toes lift for clearance in swing.
//
// Conventions match Bob's rig: +z forward, +y up. Rotation X positive swings
// a hanging limb backward (and tips a foot toes-down).

export type GaitParams = {
  thigh: number; // hip joint -> knee
  shin: number; // knee -> ankle
  ankleH: number; // ankle height above ground with the foot flat
  hipW: number; // half distance between hip joints
  stride: number; // metres per full cycle (two steps)
  duty?: number; // stance fraction
  clearance?: number; // swing foot lift (m)
  toe?: number; // ankle -> toe-ball length (heel rise pivots here)
  sway?: number; // lateral pelvis shift (m)
  yaw?: number; // pelvis rotation amplitude (rad)
  roll?: number; // pelvic drop amplitude (rad)
  arm?: number; // shoulder swing amplitude (rad)
  lean?: number; // forward trunk lean (rad)
};

export type LegPose = { hipX: number; hipZ: number; kneeX: number; ankleX: number };
export type ArmPose = { shX: number; elX: number };

export type GaitPose = {
  /** hip-joint height above ground */
  hipY: number;
  /** pelvis offsets */
  x: number;
  yaw: number;
  roll: number;
  /** trunk relative to pelvis */
  torsoYaw: number;
  torsoX: number;
  /** index 0 = side -1 (x < 0), 1 = side +1 */
  legs: [LegPose, LegPose];
  arms: [ArmPose, ArmPose];
  /** keeps the gaze steady against the bob */
  headX: number;
};

const TAU = Math.PI * 2;
const frac = (v: number) => v - Math.floor(v);
const clamp = (v: number, a: number, b: number) => Math.min(b, Math.max(a, v));
const smooth = (a: number, b: number, v: number) => {
  const t = clamp((v - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
};

/** Foot target in the walker's frame (z relative to the pelvis, y above ground). */
// The foot lands closer in front of the pelvis (~40% of the stance travel)
// than it leaves behind it (~60%, pushing off from a raised heel).
const FRONT = 0.4;

const foot = (phi: number, p: Required<GaitParams>) => {
  const span = p.stride * p.duty; // ground the body covers during stance
  const front = span * FRONT;
  const back = span - front;
  if (phi < p.duty) {
    const u = phi / p.duty;
    const z = front - u * span; // pinned to the ground; body moves over it
    const pitch = -0.22 * (1 - smooth(0, 0.16, u)) + 0.6 * smooth(0.62, 1, u);
    const lift = pitch > 0 ? p.toe * Math.sin(pitch) : 0.03 * Math.sin(-pitch);
    return { z, y: p.ankleH + lift, pitch };
  }
  const u = (phi - p.duty) / (1 - p.duty);
  const z = -back + span * (1 - Math.cos(Math.PI * u)) / 2;
  // clearance peaks early (toe clearance ~ mid-swing), lands softly
  const arc = Math.sin(Math.PI * Math.pow(u, 0.8));
  const pitch = 0.6 + (-0.2 - 0.6) * smooth(0, 0.7, u);
  const toeLift = pitch > 0 ? p.toe * Math.sin(pitch) : 0;
  return { z, y: p.ankleH + p.clearance * arc + toeLift, pitch };
};

/** Two-bone IK in the leg's sagittal plane. dz forward, dy up (negative). */
const ik = (dz: number, dy: number, a: number, b: number) => {
  const d = clamp(Math.hypot(dz, dy), Math.abs(a - b) + 1e-4, a + b - 1e-4);
  const cosK = clamp((a * a + b * b - d * d) / (2 * a * b), -1, 1);
  const knee = Math.PI - Math.acos(cosK);
  const alpha = Math.atan2(dz, -dy); // forward of straight down
  const beta = Math.acos(clamp((a * a + d * d - b * b) / (2 * a * d), -1, 1));
  return { hipX: -(alpha + beta), kneeX: knee };
};

export const defaultsFor = (p: GaitParams): Required<GaitParams> => ({
  duty: 0.6,
  clearance: 0.06,
  toe: 0.13,
  sway: 0.022,
  yaw: 0.075,
  roll: 0.05,
  arm: 0.3,
  lean: 0.04,
  ...p,
});

/** Stride length for a person of height h (m) at a normal pace. */
export const strideFor = (height: number, pace = 1) => height * 0.78 * pace;

export function gait(distance: number, params: GaitParams): GaitPose {
  const p = defaultsFor(params);
  const L = p.thigh + p.shin;
  const c = distance / p.stride;

  // vertical: as high as the legs allow at mid-stance, as low as the
  // double-support reach demands at heel strike
  const reach = p.stride * p.duty * FRONT; // front foot ahead of the hip at heel strike
  const yHigh = p.ankleH + L * 0.985;
  // real pelvis bob is ~4-5 cm; past that the knees take up the slack
  const yLow = Math.max(yHigh - 0.05, Math.min(yHigh - 0.015, p.ankleH + Math.sqrt(Math.max(0, L * L - reach * reach)) * 0.99));
  const hipY = yHigh - (yHigh - yLow) * (1 + Math.cos(2 * TAU * c)) / 2;

  const lat = Math.sin(TAU * (c - 0.05)); // +1 when the +x leg is mid-stance
  const x = p.sway * lat;
  const roll = p.roll * lat;
  const yaw = -p.yaw * Math.cos(TAU * c); // +x hip forward at its heel strike

  const legs = ([-1, 1] as const).map((s) => {
    const phi = frac(c + (s > 0 ? 0 : 0.5));
    const f = foot(phi, p);
    const hipZ0 = -s * p.hipW * Math.sin(yaw); // hip joint moves with pelvis yaw
    const solved = ik(f.z - hipZ0, f.y - hipY, p.thigh, p.shin);
    const footX = s * p.hipW;
    const hipJointX = x + s * p.hipW * Math.cos(roll);
    const hipZ = Math.asin(clamp((footX - hipJointX) / L, -0.4, 0.4)) - roll;
    const ankleX = f.pitch - (solved.hipX + solved.kneeX);
    return { hipX: solved.hipX, hipZ, kneeX: solved.kneeX, ankleX };
  }) as [LegPose, LegPose];

  const arms = ([-1, 1] as const).map((s) => {
    const phi = frac(c + (s > 0 ? 0 : 0.5));
    const sw = Math.cos(TAU * (phi - 0.06)); // +1: own leg forward -> arm back
    return { shX: p.arm * sw, elX: -(0.16 + 0.32 * Math.max(0, -sw)) };
  }) as [ArmPose, ArmPose];

  return {
    hipY,
    x,
    yaw,
    roll,
    torsoYaw: -yaw * 1.5,
    torsoX: p.lean,
    legs,
    arms,
    headX: -(hipY - (yHigh + yLow) / 2) * 0.6,
  };
}
