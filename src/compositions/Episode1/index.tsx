import { AbsoluteFill, Sequence, Series, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { z } from "zod";
import { EntrancePreview, ENTRANCE_ANGLES } from "../../sets/Entrance";
import { LivingRoomPreview, LIVINGROOM_ANGLES, SKETCH_XFADE } from "../../sets/LivingRoom";
import { OfficePreview, OFFICE_ANGLES } from "../../sets/Office";
import { setPreviewSchema, type SetPreviewProps } from "../../sets/preview";
import { StairwellPreview, STAIRWELL_ANGLES } from "../../sets/Stairwell";
import { StreetPreview, STREET_ANGLES } from "../../sets/Street";
import { EP1_ACTS, EP1_SHOTS, shotFrames, shotsDuration, type Ep1Shot, type SetId } from "./shots";

export const episode1Schema = setPreviewSchema.extend({
  /** which acts to play (0..5); empty = all */
  acts: z.array(z.number().int().min(0).max(5)),
});
export type Episode1Props = z.infer<typeof episode1Schema>;

export const episode1Defaults: Episode1Props = { labels: false, safeZones: false, ink: true, motionBlur: 6, acts: [] };

export const ep1Shots = (acts: number[]) => EP1_SHOTS.map((shot, i) => ({ shot, n: i + 1 })).filter(({ shot }) => acts.length === 0 || acts.includes(shot.act));

export const ep1Duration = (acts: number[], fps: number) => shotsDuration(ep1Shots(acts).map((x) => x.shot), fps);

/** One set angle at a given length. */
const SetAngle: React.FC<{ set: SetId; angle: number; dur: number; props: SetPreviewProps }> = ({ set, angle, dur, props }) => {
  const p = { ...props, labels: false };
  const shot = { dur };
  switch (set) {
    case "title":
      return <Ep1Title />;
    case "street":
      return <StreetPreview {...p} angles={[{ ...STREET_ANGLES[angle], dur: shot.dur }]} />;
    case "office":
      return <OfficePreview {...p} angles={[{ ...OFFICE_ANGLES[angle], dur: shot.dur }]} />;
    case "entrance":
      return <EntrancePreview {...p} angles={[{ ...ENTRANCE_ANGLES[angle], dur: shot.dur }]} />;
    case "stairwell":
      return <StairwellPreview {...p} angles={[{ ...STAIRWELL_ANGLES[angle], dur: shot.dur }]} />;
    case "room":
      return <LivingRoomPreview {...p} angles={[{ ...LIVINGROOM_ANGLES[angle], dur: shot.dur }]} />;
  }
};

/** A built shot: its set angle at the board's length, dissolving into the next picture if it has an `xfade`. */
const SetShot: React.FC<{ shot: Ep1Shot; props: SetPreviewProps }> = ({ shot, props }) => {
  const { fps } = useVideoConfig();
  const { set, angle } = shot.src!;
  const at = Math.round(SKETCH_XFADE.at * fps);
  return (
    <>
      <SetAngle set={set} angle={angle} dur={shot.dur} props={props} />
      {shot.xfade && (
        <Sequence from={at} name="dissolve into the drawing's street">
          <XFade frames={Math.round(SKETCH_XFADE.dur * fps)}>
            <SetAngle set={shot.xfade.set} angle={shot.xfade.angle} dur={shot.dur - SKETCH_XFADE.at} props={props} />
          </XFade>
        </Sequence>
      )}
    </>
  );
};

const XFade: React.FC<{ frames: number; children: React.ReactNode }> = ({ frames, children }) => {
  const frame = useCurrentFrame();
  return <AbsoluteFill style={{ opacity: interpolate(frame, [0, frames], [0, 1], { extrapolateRight: "clamp" }) }}>{children}</AbsoluteFill>;
};

/** Black: the last ember fades out on black. */
const Ep1Title: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const ember = interpolate(frame / fps, [0, 1.4], [1, 0], { extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ background: "#000" }}>
      <div
        style={{
          position: "absolute",
          left: 540 - 14,
          top: 1100,
          width: 28,
          height: 28,
          borderRadius: 14,
          background: "radial-gradient(circle, #ffb070 0%, #ff5a1a 45%, rgba(255,60,10,0) 70%)",
          opacity: ember,
          transform: `scale(${0.6 + 0.4 * ember})`,
        }}
      />
    </AbsoluteFill>
  );
};

/** Stand-in for a shot not built yet: name, camera and action on a mood-tinted card. */
const Placeholder: React.FC<{ shot: Ep1Shot; n: number }> = ({ shot, n }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const k = frame / Math.max(1, durationInFrames - 1);
  const cold = [44, 42, 52];
  const warm = [92, 48, 52];
  const bg = cold.map((c, i) => Math.round(c + (warm[i] - c) * shot.mood)).join(",");
  return (
    <AbsoluteFill style={{ background: `radial-gradient(circle at 50% 40%, rgb(${bg}), #0d0a12 85%)`, color: "#f3ece2", padding: "300px 90px", fontFamily: "Inter, system-ui, sans-serif" }}>
      <div style={{ font: "600 34px Inter, system-ui, sans-serif", color: "#ffb347" }}>
        Act {shot.act + 1} · {EP1_ACTS[shot.act]} · shot {n}
      </div>
      <div style={{ font: "800 96px Archivo, Inter, system-ui, sans-serif", lineHeight: 1.02, marginTop: 24 }}>{shot.name}</div>
      <div style={{ fontSize: 40, lineHeight: 1.35, marginTop: 40, opacity: 0.85 }}>{shot.cam}</div>
      <div style={{ fontSize: 46, lineHeight: 1.35, marginTop: 30 }}>{shot.action}</div>
      <div style={{ marginTop: 60, display: "inline-block", alignSelf: "flex-start", padding: "8px 26px", borderRadius: 999, background: "#ff6b5a", color: "#22080a", font: "700 32px Inter, system-ui, sans-serif" }}>
        to build · {shot.dur}s
      </div>
      <div style={{ position: "absolute", left: 90, right: 90, top: 1440, height: 8, borderRadius: 4, background: "rgba(255,255,255,.15)" }}>
        <div style={{ width: `${k * 100}%`, height: "100%", borderRadius: 4, background: "#ffb347" }} />
      </div>
    </AbsoluteFill>
  );
};

const ShotLabel: React.FC<{ shot: Ep1Shot; n: number }> = ({ shot, n }) => {
  const frame = useCurrentFrame();
  return (
    <div
      style={{
        position: "absolute",
        left: 40,
        top: 230,
        padding: "6px 18px",
        borderRadius: 999,
        background: "rgba(0,0,0,.55)",
        color: "#f3ece2",
        font: "600 28px Inter, system-ui, sans-serif",
        opacity: interpolate(frame, [0, 4], [0, 1], { extrapolateRight: "clamp" }),
      }}
    >
      {n}. {shot.name}
      {shot.todo ? ` · todo: ${shot.todo}` : ""}
    </div>
  );
};

export const Episode1: React.FC<Episode1Props> = ({ acts, ...props }) => {
  const { fps } = useVideoConfig();
  return (
    <AbsoluteFill style={{ background: "#000" }}>
      <Series>
        {ep1Shots(acts).map(({ shot, n }) => (
          <Series.Sequence key={n} durationInFrames={shotFrames(shot, fps)} name={`${n}. ${shot.name}`}>
            {shot.src ? <SetShot shot={shot} props={props} /> : <Placeholder shot={shot} n={n} />}
            {props.labels && <ShotLabel shot={shot} n={n} />}
          </Series.Sequence>
        ))}
      </Series>
    </AbsoluteFill>
  );
};
