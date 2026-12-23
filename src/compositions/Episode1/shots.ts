// Episode 1 shot list, from the approved episode board:
// https://claude.ai/artifact/SFN7Qrj1cK1M2JBZsun79S
// Built shots name the set preview + angle they come from; their length is
// that angle's `dur` (retimed in the set files to match the board).
// NEW shots play as a placeholder card until they are built.

export type SetId = "street" | "office" | "entrance" | "stairwell" | "room" | "title";

export type Ep1Shot = {
  name: string;
  /** 0..5: Outside, Home, The ritual, First puff, The hush, The sketchbook */
  act: number;
  /** seconds */
  dur: number;
  /** set + angle index, or undefined for a NEW shot not built yet */
  src?: { set: SetId; angle: number };
  /** dissolve into another set's angle at the end (the page becomes the film) */
  xfade?: { set: SetId; angle: number };
  /** board note on what this shot still needs (built shots with an addition, or NEW shots) */
  todo?: string;
  cam: string;
  action: string;
  mood: number;
  /** planned levels 0..1, for <Audio volume> once tracks are in */
  music: number;
  street: number;
};

export const EP1_ACTS = ["Outside", "Home", "The ritual", "First puff", "The hush", "The sketchbook"] as const;

const s = (set: SetId, angle: number) => ({ set, angle });

export const EP1_SHOTS: Ep1Shot[] = [
  // 1 Outside — 11 shots, each camera still moving at the cut
  { act: 0, dur: 4, name: "The gray city", src: s("street", 0), cam: "Wide, constant drift right", action: "Dusk, drizzle. Bob walks home, head down.", mood: 0, music: 0.1, street: 1 },
  { act: 0, dur: 7, name: "Glances, his thoughts", src: s("street", 1), cam: "Tracking with Bob, easing back", action: "Faceless passers watch him. His own thoughts pop up over his head and swell: an eye, the giants, scribbles, the boss, the crossed-out leaf, static eating them.", mood: 0, music: 0.1, street: 1 },
  { act: 0, dur: 4, name: "The giants", src: s("street", 3), cam: "Low angle, slow push up", action: "Towering perfect silhouettes over the street.", mood: 0, music: 0.06, street: 0.9 },
  { act: 0, dur: 7, name: "Snap", src: s("office", 0), cam: "One move: wide on the office, creep in, down onto his fist", action: "At his desk, coworkers watching. His thoughts swell over him, his grip tightens, the pencil snaps.", mood: 0, music: 0, street: 0.6 },
  { act: 0, dur: 4.5, name: "Quit", src: s("street", 4), cam: "He walks toward us and stops, lifts his phone; push in over his shoulder", action: "A leaf crossed out in red; a pointing-hand shadow falls across it.", mood: 0, music: 0.06, street: 0.8 },
  { act: 0, dur: 4, name: "The lane", src: s("entrance", 0), cam: "Wide, floodlight behind him", action: "The boss shadow stretches behind him.", mood: 0, music: 0.08, street: 0.85 },
  { act: 0, dur: 2.5, name: "Two shadows", src: s("entrance", 1), cam: "Top-down", action: "His shadow and the boss shadow on the mud.", mood: 0, music: 0.08, street: 0.85 },
  { act: 0, dur: 8.5, name: "The gate", src: s("entrance", 3), cam: "One move following him: approach, tap, push, in", action: "He slows, looks to the reader, taps his card, pushes the wicket open and walks in. It swings shut behind him.", mood: 0.02, music: 0.08, street: 0.75 },
  { act: 0, dur: 4, name: "No lift", src: s("stairwell", 0), cam: "Low, he looks up; tilt up the well", action: "Six floors, no lift.", mood: 0.04, music: 0.08, street: 0.55 },
  { act: 0, dur: 4.5, name: "Climb", src: s("stairwell", 2), cam: "Top-down into the well", action: "He spirals up.", mood: 0.05, music: 0.08, street: 0.45 },
  { act: 0, dur: 4.5, name: "Sixth floor", src: s("stairwell", 3), cam: "Off the last step to 6B", action: "The boss shadow rises up the wall behind him.", mood: 0.06, music: 0.1, street: 0.45 },
  // 2 Home — each act is a few continuous moves (see src/sets/LivingRoom.tsx)
  { act: 1, dur: 9, name: "Door shut, locks, knock", src: s("room", 0), cam: "Medium on his back to the door, along the door edge to the locks, down to the gap", action: "He leans on the door, turns, chain, deadbolt, padlock. Feet stop outside. Knocks. He freezes.", mood: 0.08, music: 0.15, street: 0.45 },
  { act: 1, dur: 9, name: "Alone, Kippy", src: s("room", 1), cam: "Wide from the window, round behind him onto the cold screen", action: "He walks into the dark room, exhales, lifts his phone: Kippy's chat, no photo, his messages unanswered.", mood: 0.12, music: 0.12, street: 0.25 },
  { act: 1, dur: 6, name: "Looking up", src: s("room", 2), cam: "Close on his face, lit from below by the phone", action: "He looks up into the dark; his thoughts of her swell and burst. Phone locked, face down.", mood: 0.12, music: 0.15, street: 0.15 },
  // 3 The ritual
  { act: 2, dur: 6, name: "Switch, the bulb wakes", src: s("room", 3), cam: "Follows him to the switch, then tilts up to the bulb", action: "He crosses the room and presses the switch. The bare bulb stutters awake above him.", mood: 0.14, music: 0.2, street: 0.12 },
  { act: 2, dur: 13, name: "The stash, grind", src: s("room", 4), cam: "Follows him to the couch, down to the stash, push in on his hands", action: "He sits, reaches under the couch, slides the box out, sets it on the table, opens it, takes the grinder and twists.", mood: 0.2, music: 0.25, street: 0.12 },
  { act: 2, dur: 12, name: "Roll, seal, before", src: s("room", 5), cam: "Top-down on his hands, round to his profile, out to medium", action: "Rolled between his thumbs, tucked, rolled up. Licked along the strip, sealed, tip twisted. He sits back and just looks at it.", mood: 0.25, music: 0.2, street: 0.1 },
  // 4 First puff
  { act: 3, dur: 10, name: "Flick, first puff", src: s("room", 6), cam: "First person at the window, his own hands", action: "First flick sparks; the second catches. He toasts the tip, small pulls, the ember glows. Long exhale at the glass.", mood: 0.37, music: 0.4, street: 0.06 },
  { act: 3, dur: 11, name: "They shrink, shoulders drop", src: s("room", 7), cam: "First person through the smoke, then out of his eyes to medium on Bob", action: "Through the smoke the giants outside shrink to people size. Jaw unclenches, shoulders drop.", mood: 0.5, music: 0.58, street: 0.04 },
  // 5 The hush
  { act: 4, dur: 12, name: "Second puff, warm", src: s("room", 8), cam: "First person tight, then wide, slow push in", action: "Long second inhale. The window goes dark. Silence. The room becomes warm paint.", mood: 0.72, music: 0.5, street: 0 },
  { act: 4, dur: 7, name: "Mirror", src: s("room", 9), cam: "Slow push over his shoulder", action: "He looks at himself kindly, a small nod.", mood: 0.95, music: 1, street: 0 },
  { act: 4, dur: 9, name: "Float", src: s("room", 10), cam: "Wide at the window, drifting", action: "Warm city lights. He just breathes.", mood: 1, music: 1, street: 0 },
  // 6 The sketchbook
  { act: 5, dur: 18, name: "An idea, the page becomes the film", src: s("room", 11), xfade: { set: "street", angle: 0 }, cam: "Close on his face, round over his shoulder, push into the page", action: "His eyes drift to the sketchbook. A spark. He draws a gray street and a tiny man walking home; the drawing becomes the opening shot.", mood: 1, music: 0.85, street: 0.2 },
  { act: 5, dur: 2, name: "Black", src: s("title", 0), cam: "Cut to black", action: "The last ember fades out on black. No title.", mood: 0, music: 0, street: 0 },
];

export const shotFrames = (shot: Ep1Shot, fps: number) => Math.round(shot.dur * fps);
export const shotsDuration = (shots: Ep1Shot[], fps: number) => shots.reduce((a, x) => a + shotFrames(x, fps), 0);
