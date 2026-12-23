import { Billboard } from "@react-three/drei";
import * as THREE from "three";
import { random } from "remotion";
import type { Vec3 } from "./kit";

// Frame-driven canvas textures: phone screens and speech bubbles.
// CanvasTexture per the threejsresources guide (/guides/procedural-textures):
// sRGB colour space, mipmaps on, dispose a texture when it is replaced.
// Textures are cached by key (which includes the frame), so motion-blur
// samples of the same frame share one upload; old ones are disposed.

const cache = new Map<string, THREE.CanvasTexture>();
const MAX = 48;

export const frameTex = (key: string, w: number, h: number, draw: (x: CanvasRenderingContext2D) => void) => {
  let t = cache.get(key);
  if (t) return t;
  const c = document.createElement("canvas");
  c.width = w;
  c.height = h;
  draw(c.getContext("2d")!);
  t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  cache.set(key, t);
  if (cache.size > MAX) {
    const [oldKey, old] = cache.entries().next().value as [string, THREE.CanvasTexture];
    cache.delete(oldKey);
    old.dispose();
  }
  return t;
};

const roundRect = (x: CanvasRenderingContext2D, l: number, t: number, w: number, h: number, r: number) => {
  x.beginPath();
  x.roundRect(l, t, w, h, r);
};

/* ---------- speech bubble: scribbles that turn into TV static ---------- */

/** `amount` 0 = scribbled talk, 1 = solid static. `step` changes the noise (pass the frame, on twos). */
export const bubbleTexture = (seed: string, step: number, amount: number) => {
  const a = Math.round(amount * 20) / 20;
  return frameTex(`bubble|${seed}|${step}|${a}`, 256, 192, (x) => {
    const R = (k: string | number) => random(`${seed}-${step}-${k}`);
    x.clearRect(0, 0, 256, 192);
    // bubble + tail
    x.fillStyle = "#f4efe6";
    x.strokeStyle = "#17121c";
    x.lineWidth = 7;
    roundRect(x, 8, 8, 240, 136, 48);
    x.fill();
    x.stroke();
    x.beginPath();
    x.moveTo(96, 140);
    x.lineTo(80, 186);
    x.lineTo(132, 140);
    x.closePath();
    x.fill();
    x.stroke();
    x.fillStyle = "#f4efe6";
    x.fillRect(90, 132, 38, 14);
    // contents, clipped to the bubble
    x.save();
    roundRect(x, 16, 16, 224, 120, 42);
    x.clip();
    // scribbled "words"
    x.strokeStyle = "#17121c";
    x.lineWidth = 4;
    x.lineCap = "round";
    for (let row = 0; row < 3; row++) {
      let px = 36;
      const y = 48 + row * 30;
      x.beginPath();
      x.moveTo(px, y);
      while (px < 220 - row * 20) {
        px += 6;
        x.lineTo(px, y + (R(`s${row}-${px}`) - 0.5) * (10 + 40 * a));
      }
      x.stroke();
    }
    // static takes over
    if (a > 0) {
      const cell = 6;
      for (let yy = 16; yy < 136; yy += cell)
        for (let xx = 16; xx < 240; xx += cell) {
          if (R(`n${xx}-${yy}`) > a) continue;
          const v = Math.floor(R(`v${xx}-${yy}`) * 255);
          x.fillStyle = `rgb(${v},${v},${v})`;
          x.fillRect(xx, yy, cell, cell);
        }
    }
    x.restore();
  });
};

export const SpeechBubble: React.FC<{ position: Vec3; seed: string; step: number; amount: number; size?: number; opacity?: number }> = ({
  position,
  seed,
  step,
  amount,
  size = 0.9,
  opacity = 1,
}) => (
  <Billboard position={position}>
    <mesh>
      <planeGeometry args={[size, size * 0.75]} />
      <meshBasicMaterial map={bubbleTexture(seed, step, amount)} transparent opacity={opacity} toneMapped={false} depthWrite={false} />
    </mesh>
  </Billboard>
);

/* ---------- phone screens ---------- */

const PW = 256;
const PH = 552;

const leaf = (x: CanvasRenderingContext2D, cx: number, cy: number, r: number, color: string) => {
  x.save();
  x.translate(cx, cy);
  x.fillStyle = color;
  for (let i = 0; i < 7; i++) {
    const ang = (i - 3) * 0.42;
    const len = r * (1 - Math.abs(i - 3) * 0.17);
    x.save();
    x.rotate(ang);
    x.beginPath();
    x.ellipse(0, -len * 0.55, len * 0.16, len * 0.55, 0, 0, Math.PI * 2);
    x.fill();
    x.restore();
  }
  x.fillRect(-r * 0.04, 0, r * 0.08, r * 0.35);
  x.restore();
};

/** "Quit": a lock-screen notification, a leaf crossed out in red, a pointing-hand shadow sliding over it.
 *  `k` 0..1 through the shot; `buzz` 0..1 lights the screen. */
export const quitScreen = (k: number, buzz: number) => {
  const q = Math.round(k * 60) / 60;
  const b = Math.round(buzz * 10) / 10;
  return frameTex(`quit|${q}|${b}`, PW, PH, (x) => {
    const g = x.createLinearGradient(0, 0, 0, PH);
    g.addColorStop(0, "#2b3242");
    g.addColorStop(1, "#11141b");
    x.fillStyle = g;
    x.fillRect(0, 0, PW, PH);
    x.globalAlpha = 0.25 + 0.75 * b;
    // clock
    x.fillStyle = "#e9ecf2";
    x.fillRect(78, 70, 100, 34);
    x.fillRect(98, 112, 60, 8);
    // notification card
    x.fillStyle = "#e9ecf2";
    roundRect(x, 18, 190, 220, 170, 22);
    x.fill();
    leaf(x, 128, 300, 92, "#3e7a4a");
    x.strokeStyle = "#d8302a";
    x.lineWidth = 14;
    x.lineCap = "round";
    x.beginPath();
    x.moveTo(78, 214);
    x.lineTo(178, 336);
    x.moveTo(178, 214);
    x.lineTo(78, 336);
    x.stroke();
    // a couple of grey "lines" of message, no words
    x.fillStyle = "#c3c8d2";
    roundRect(x, 18, 372, 220, 26, 13);
    x.fill();
    roundRect(x, 18, 406, 150, 26, 13);
    x.fill();
    x.globalAlpha = 1;
    // pointing-hand shadow slides in from the right and stops over the leaf
    const s = Math.min(1, Math.max(0, (k - 0.45) / 0.35));
    const e = s * s * (3 - 2 * s);
    const hx = PW + 40 - e * 150;
    x.fillStyle = `rgba(0,0,0,${0.6 * e})`;
    x.beginPath();
    x.ellipse(hx + 70, 290, 70, 46, 0, 0, Math.PI * 2);
    x.fill();
    x.beginPath();
    x.roundRect(hx - 60, 276, 110, 22, 11);
    x.fill();
    x.beginPath();
    x.roundRect(hx + 20, 316, 70, 18, 9);
    x.fill();
  });
};

/** Kippy's chat: no photo, his own messages stacked up unanswered (one grey tick), the chat closed to him.
 *  `k` 0..1 scrolls up a touch through the shot; `on` 0..1 is the screen brightness (0 = locked, black). */
export const kippyScreen = (k: number, on: number) => {
  const q = Math.round(k * 40) / 40;
  const b = Math.round(on * 12) / 12;
  return frameTex(`kippy|${q}|${b}`, PW, PH, (x) => {
    x.fillStyle = "#000";
    x.fillRect(0, 0, PW, PH);
    if (b <= 0) return;
    x.globalAlpha = b;
    x.fillStyle = "#dfe3e8";
    x.fillRect(0, 0, PW, PH);
    // header: back arrow, blank avatar, name
    x.fillStyle = "#4f6a64";
    x.fillRect(0, 0, PW, 70);
    x.fillStyle = "#c7ccd3";
    x.beginPath();
    x.arc(52, 38, 20, 0, Math.PI * 2);
    x.fill();
    x.fillStyle = "#9aa1ab";
    x.beginPath();
    x.arc(52, 33, 8, 0, Math.PI * 2);
    x.fill();
    x.beginPath();
    x.ellipse(52, 52, 13, 8, 0, Math.PI, 0);
    x.fill();
    x.fillStyle = "#f2f4f6";
    x.font = "600 24px Inter, sans-serif";
    x.fillText("Kippy", 84, 44);
    x.strokeStyle = "#f2f4f6";
    x.lineWidth = 4;
    x.beginPath();
    x.moveTo(22, 30);
    x.lineTo(12, 38);
    x.lineTo(22, 46);
    x.stroke();
    // his messages, right side, unanswered
    const y0 = 120 - q * 40;
    [180, 120, 200, 90, 150, 70].forEach((w, i) => {
      const y = y0 + i * 58;
      x.fillStyle = "#cfe9c9";
      roundRect(x, PW - 14 - w, y, w, 40, 14);
      x.fill();
      x.fillStyle = "#8fa38b";
      roundRect(x, PW - w, y + 12, w - 44, 8, 4);
      x.fill();
      // one grey tick: sent, never delivered
      x.strokeStyle = "#8b9097";
      x.lineWidth = 3;
      x.beginPath();
      x.moveTo(PW - 36, y + 30);
      x.lineTo(PW - 31, y + 35);
      x.lineTo(PW - 22, y + 25);
      x.stroke();
    });
    // closed: a no-entry bar where the text box should be
    x.fillStyle = "#c9cdd3";
    x.fillRect(0, PH - 70, PW, 70);
    x.strokeStyle = "#b8322a";
    x.lineWidth = 5;
    x.beginPath();
    x.arc(60, PH - 35, 15, 0, Math.PI * 2);
    x.moveTo(49, PH - 46);
    x.lineTo(71, PH - 24);
    x.stroke();
    x.fillStyle = "#8b9097";
    roundRect(x, 88, PH - 41, 130, 12, 6);
    x.fill();
    x.globalAlpha = 1;
  });
};

/* ---------- the sketchbook page: pencil lines drawn in over time ---------- */

type Stroke = [number, number][];
const PAGE_W = 512;
const PAGE_H = 366;
// a gray street in one-point perspective, buildings, rain, and a tiny man walking home
const PAGE_STROKES: Stroke[] = (() => {
  const out: Stroke[] = [];
  const vx = 290;
  const vy = 150;
  out.push([[20, 340], [vx - 30, vy + 20]], [[500, 345], [vx + 30, vy + 20]]); // kerbs
  out.push([[150, 360], [vx - 8, vy + 22]], [[420, 362], [vx + 10, vy + 22]]); // road edge
  // buildings, left and right, receding
  const bl: [number, number, number][] = [[30, 40, 300], [110, 70, 250], [175, 95, 215], [220, 110, 192]];
  bl.forEach(([x, top, bot]) => out.push([[x, bot], [x, top], [x + 50 - x * 0.12, top + 10], [x + 50 - x * 0.12, bot]]));
  const br: [number, number, number][] = [[470, 30, 300], [400, 60, 255], [345, 90, 220], [312, 108, 195]];
  br.forEach(([x, top, bot]) => out.push([[x, bot], [x, top], [x - 48 + (512 - x) * 0.1, top + 10], [x - 48 + (512 - x) * 0.1, bot]]));
  // windows: little dashes
  for (let i = 0; i < 14; i++) {
    const left = i % 2 === 0;
    const bx = left ? 40 + (i % 4) * 22 : 430 - (i % 4) * 20;
    const by = 80 + Math.floor(i / 4) * 40;
    out.push([[bx, by], [bx + 10, by + 1]]);
  }
  // rain
  for (let i = 0; i < 16; i++) {
    const rx = 40 + ((i * 97) % 440);
    const ry = 20 + ((i * 53) % 120);
    out.push([[rx, ry], [rx - 6, ry + 22]]);
  }
  // the tiny man, head down, hat, walking home
  const mx = 262;
  const my = 268;
  out.push([[mx - 9, my - 40], [mx + 9, my - 40]]); // hat brim
  out.push([[mx - 5, my - 40], [mx - 4, my - 48], [mx + 4, my - 48], [mx + 5, my - 40]]);
  out.push([[mx, my - 34], [mx - 5, my - 30], [mx, my - 26], [mx + 5, my - 30], [mx, my - 34]]); // head
  out.push([[mx, my - 26], [mx + 1, my - 6]]); // body
  out.push([[mx + 1, my - 6], [mx - 6, my + 10]], [[mx + 1, my - 6], [mx + 8, my + 9]]); // legs
  out.push([[mx, my - 20], [mx - 7, my - 8]], [[mx, my - 20], [mx + 7, my - 9]]); // arms
  return out;
})();
const strokeLen = (s: Stroke) => s.slice(1).reduce((a, p, i) => a + Math.hypot(p[0] - s[i][0], p[1] - s[i][1]), 0);
const PAGE_TOTAL = PAGE_STROKES.reduce((a, s) => a + strokeLen(s), 0);

/** The sketchbook page with the first `k` (0..1) of the pencil drawing on it. */
export const pageTexture = (k: number) => {
  const q = Math.round(Math.min(1, Math.max(0, k)) * 90) / 90;
  return frameTex(`page|${q}`, PAGE_W, PAGE_H, (x) => {
    x.fillStyle = "#f4efe6";
    x.fillRect(0, 0, PAGE_W, PAGE_H);
    x.strokeStyle = "#3a3640";
    x.lineCap = "round";
    x.lineJoin = "round";
    let left = q * PAGE_TOTAL;
    for (let i = 0; i < PAGE_STROKES.length && left > 0; i++) {
      const s = PAGE_STROKES[i];
      x.lineWidth = i > PAGE_STROKES.length - 8 ? 3 : 2.2;
      x.globalAlpha = 0.85;
      x.beginPath();
      x.moveTo(s[0][0], s[0][1]);
      for (let j = 1; j < s.length && left > 0; j++) {
        const [ax, ay] = s[j - 1];
        const [bx, by] = s[j];
        const d = Math.hypot(bx - ax, by - ay);
        const u = Math.min(1, left / d);
        x.lineTo(ax + (bx - ax) * u, ay + (by - ay) * u);
        left -= d;
      }
      x.stroke();
    }
    x.globalAlpha = 1;
  });
};

/* ---------- Bob's own thoughts: cloud bubbles that swell with anxiety ---------- */

export type ThoughtKind = "scribble" | "giants" | "leaf" | "tie" | "eye" | "kippy" | "spark";

const cloudPath = (x: CanvasRenderingContext2D, grow: number) => {
  const puffs = 11;
  for (let i = 0; i < puffs; i++) {
    const a = (i / puffs) * Math.PI * 2;
    x.moveTo(128 + Math.cos(a) * 92 + 30 + grow, 100 + Math.sin(a) * 62);
    x.arc(128 + Math.cos(a) * 92, 100 + Math.sin(a) * 62, 30 + grow, 0, Math.PI * 2);
  }
  x.moveTo(128 + 100 + grow, 100);
  x.ellipse(128, 100, 100 + grow, 70 + grow, 0, 0, Math.PI * 2);
};

const glyph = (x: CanvasRenderingContext2D, kind: ThoughtKind, R: (k: string) => number) => {
  x.save();
  x.translate(128, 100);
  x.fillStyle = "#17121c";
  x.strokeStyle = "#17121c";
  x.lineCap = "round";
  x.lineJoin = "round";
  if (kind === "giants") {
    // three tall perfect figures over a tiny one
    [-44, 0, 44].forEach((cx, i) => {
      const h = 92 + (i === 1 ? 12 : 0);
      x.beginPath();
      x.ellipse(cx, -h / 2 + 8, 9, 11, 0, 0, Math.PI * 2);
      x.fill();
      x.fillRect(cx - 14, -h / 2 + 20, 28, h - 26);
    });
    x.beginPath();
    x.ellipse(0, 40, 4, 5, 0, 0, Math.PI * 2);
    x.fill();
    x.fillRect(-5, 44, 10, 14);
  } else if (kind === "leaf") {
    x.restore();
    leaf(x, 128, 116, 64, "#3e7a4a");
    x.save();
    x.translate(128, 100);
    x.strokeStyle = "#d8302a";
    x.lineWidth = 11;
    x.lineCap = "round";
    x.beginPath();
    x.moveTo(-42, -44);
    x.lineTo(42, 44);
    x.moveTo(42, -44);
    x.lineTo(-42, 44);
    x.stroke();
  } else if (kind === "tie") {
    // squared shoulders and a tie: the boss
    x.beginPath();
    x.moveTo(-70, 60);
    x.lineTo(-62, -12);
    x.lineTo(-18, -26);
    x.lineTo(18, -26);
    x.lineTo(62, -12);
    x.lineTo(70, 60);
    x.closePath();
    x.fill();
    x.fillStyle = "#b8322a";
    x.beginPath();
    x.moveTo(-8, -26);
    x.lineTo(8, -26);
    x.lineTo(13, 30);
    x.lineTo(0, 44);
    x.lineTo(-13, 30);
    x.closePath();
    x.fill();
    x.fillStyle = "#17121c";
    x.beginPath();
    x.ellipse(0, -50, 19, 23, 0, 0, Math.PI * 2);
    x.fill();
  } else if (kind === "kippy") {
    // her chat: a blank face in a speech bubble, crossed out
    x.lineWidth = 7;
    x.beginPath();
    x.roundRect(-66, -48, 132, 84, 24);
    x.moveTo(-30, 36);
    x.lineTo(-44, 58);
    x.lineTo(-10, 36);
    x.stroke();
    x.beginPath();
    x.arc(0, -16, 16, 0, Math.PI * 2);
    x.fill();
    x.beginPath();
    x.ellipse(0, 22, 28, 16, 0, Math.PI, 0);
    x.fill();
    x.strokeStyle = "#b8322a";
    x.lineWidth = 9;
    x.beginPath();
    x.arc(0, -4, 52, 0, Math.PI * 2);
    x.moveTo(-37, -41);
    x.lineTo(37, 33);
    x.stroke();
  } else if (kind === "spark") {
    // a pencil and a little warm star: an idea
    x.fillStyle = "#e8b23a";
    x.save();
    x.rotate(-0.7);
    x.fillRect(-60, -8, 92, 16);
    x.fillStyle = "#d9b48a";
    x.beginPath();
    x.moveTo(32, -8);
    x.lineTo(52, 0);
    x.lineTo(32, 8);
    x.fill();
    x.restore();
    x.fillStyle = "#ff9a3c";
    x.beginPath();
    for (let i = 0; i < 10; i++) {
      const r = i % 2 ? 9 : 24;
      const a = (i / 10) * Math.PI * 2 - Math.PI / 2;
      x.lineTo(46 + Math.cos(a) * r, -34 + Math.sin(a) * r);
    }
    x.closePath();
    x.fill();
  } else if (kind === "eye") {
    // a watching eye
    x.lineWidth = 7;
    x.beginPath();
    x.moveTo(-70, 0);
    x.quadraticCurveTo(0, -56, 70, 0);
    x.quadraticCurveTo(0, 56, -70, 0);
    x.stroke();
    x.beginPath();
    x.arc(0, 0, 22, 0, Math.PI * 2);
    x.fill();
  } else {
    x.lineWidth = 6;
    for (let row = 0; row < 3; row++) {
      let px = -72;
      x.beginPath();
      x.moveTo(px, -30 + row * 30);
      while (px < 72) {
        px += 7;
        x.lineTo(px, -30 + row * 30 + (R(`g${row}-${px}`) - 0.5) * 30);
      }
      x.stroke();
    }
  }
  x.restore();
};

/** A thought cloud with a glyph; `noise` 0..1 eats it with static (step = frame on twos). */
export const thoughtTexture = (kind: ThoughtKind, step: number, noise: number) => {
  const a = Math.round(noise * 12) / 12;
  return frameTex(`thought|${kind}|${a > 0 ? step : 0}|${a}`, 256, 200, (x) => {
    const R = (k: string) => random(`th-${kind}-${step}-${k}`);
    x.clearRect(0, 0, 256, 200);
    x.fillStyle = "#17121c";
    x.beginPath();
    cloudPath(x, 6);
    x.fill();
    x.fillStyle = "#f4efe6";
    x.beginPath();
    cloudPath(x, 0);
    x.fill();
    glyph(x, kind, R);
    if (a > 0) {
      x.save();
      x.beginPath();
      cloudPath(x, 0);
      x.clip();
      const cell = 7;
      for (let yy = 0; yy < 200; yy += cell)
        for (let xx = 0; xx < 256; xx += cell) {
          if (R(`n${xx}-${yy}`) > a) continue;
          const v = Math.floor(R(`v${xx}-${yy}`) * 255);
          x.fillStyle = `rgb(${v},${v},${v})`;
          x.fillRect(xx, yy, cell, cell);
        }
      x.restore();
    }
  });
};

const dotTexture = () =>
  frameTex("thought-dot", 64, 64, (x) => {
    x.fillStyle = "#17121c";
    x.beginPath();
    x.arc(32, 32, 30, 0, Math.PI * 2);
    x.fill();
    x.fillStyle = "#f4efe6";
    x.beginPath();
    x.arc(32, 32, 24, 0, Math.PI * 2);
    x.fill();
  });

const sm = (v: number) => {
  const k = Math.min(1, Math.max(0, v));
  return k * k * (3 - 2 * k);
};

// where each cloud sits above his head (x across, y up), in metres before `spread`
const SLOTS: [number, number][] = [
  [-0.32, 0.5],
  [0.36, 0.72],
  [-0.12, 1.02],
  [0.42, 1.22],
  [-0.4, 1.36],
];

/**
 * Bob's thoughts above his head. Clouds pop up one by one over `k` (0..1),
 * then keep swelling and throbbing, crowding the frame; their glyphs get
 * eaten by static. `pop` 0..1 bursts them (scale up, fade out).
 */
export const Thoughts: React.FC<{
  head: Vec3;
  k: number;
  t: number;
  kinds: ThoughtKind[];
  spread?: number;
  size?: number;
  pop?: number;
  /** A gentle thought: no static, no throb, barely swells. */
  calm?: boolean;
}> = ({ head, k, t, kinds, spread = 1, size = 0.55, pop = 0, calm = false }) => {
  const n = kinds.length;
  const step = Math.floor(t * 15);
  const first = sm(k / 0.12);
  const fade = 1 - sm(pop);
  if (first <= 0.001 || fade <= 0.001) return null;
  return (
    <group position={head}>
      {/* the little trail of dots up from his head */}
      {[0.05, 0.08, 0.11].map((r, i) => (
        <Billboard key={`d${i}`} position={[-0.08 - i * 0.07, 0.12 + i * 0.13, 0]}>
          <mesh scale={r * 2 * first * (1 + pop * 0.4)}>
            <planeGeometry args={[1, 1]} />
            <meshBasicMaterial map={dotTexture()} transparent opacity={fade} toneMapped={false} depthWrite={false} />
          </mesh>
        </Billboard>
      ))}
      {kinds.map((kind, i) => {
        const at = (i / n) * 0.7;
        const g = sm((k - at) / 0.12);
        if (g <= 0.001) return null;
        const swell = 1 + (calm ? 0.12 : 0.75) * sm((k - at) / (1 - at));
        const throb = calm ? 1 + 0.02 * Math.sin(t * 2 + i) : 1 + 0.07 * Math.sin(t * 7.5 + i * 1.9) * sm((k - 0.3) / 0.4);
        const s = size * g * swell * throb * (1 + pop * 0.6);
        const [sx, sy] = SLOTS[i % SLOTS.length];
        const noise = calm ? 0 : sm((k - at - 0.15) / 0.5) * 0.85;
        return (
          <Billboard key={i} position={[sx * spread * (0.8 + 0.4 * swell / 1.75), sy * spread + 0.12 * k, 0.001 * i]}>
            <mesh scale={[s, s * 0.78, 1]}>
              <planeGeometry args={[1, 1]} />
              <meshBasicMaterial map={thoughtTexture(kind, step, noise)} transparent opacity={fade} toneMapped={false} depthWrite={false} />
            </mesh>
          </Billboard>
        );
      })}
    </group>
  );
};
