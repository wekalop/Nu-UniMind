import { useId } from "react";

import styles from "./Avatar.module.css";

type StudentAvatarProps = {
  // Any stable value for the student (their id); the same seed always draws the same avatar.
  seed: string;
  size?: number;
};

// The brand colours: navy, blue, sky, gold.
const COLORS = ["#001751", "#137AC0", "#A5DBF5", "#FFC738"];

// A small seeded random generator, so one student always gets the same pattern.
function generator(seed: string): () => number {
  let state = 2166136261;
  for (const char of seed) {
    state = Math.imul(state ^ char.charCodeAt(0), 16777619);
  }
  return () => {
    state = Math.imul(state ^ (state >>> 15), 2246822507);
    state = Math.imul(state ^ (state >>> 13), 3266489909);
    return (state ^= state >>> 16) >>> 0;
  };
}

// One 20x20 tile: a coloured ground with a shape on it (quarter circle, dot, half disc or triangle).
function tile(next: () => number, x: number, y: number) {
  const ground = next() % COLORS.length;
  const ink = (ground + 1 + (next() % 3)) % COLORS.length;
  const shape = next() % 4;
  const turn = (next() % 4) * 90;

  return { x, y, ground: COLORS[ground], ink: COLORS[ink], shape, turn };
}

// A student's avatar: a circle of four Bauhaus-style tiles in the brand colours, unique per student.
export default function StudentAvatar({ seed, size }: StudentAvatarProps) {
  const clipId = useId();
  const next = generator(seed);
  const tiles = [tile(next, 0, 0), tile(next, 20, 0), tile(next, 0, 20), tile(next, 20, 20)];

  return (
    <svg
      className={styles.avatar}
      style={size ? { width: size, height: size } : undefined}
      viewBox="0 0 40 40"
      aria-hidden="true"
      focusable="false"
    >
      <defs>
        <clipPath id={clipId}>
          <circle cx="20" cy="20" r="20" />
        </clipPath>
      </defs>

      <g clipPath={`url(#${clipId})`}>
        {tiles.map(({ x, y, ground, ink, shape, turn }) => (
          <g key={`${x}-${y}`} transform={`translate(${x} ${y}) rotate(${turn} 10 10)`}>
            <rect width="20" height="20" fill={ground} />
            {shape === 0 && <path d="M0 0H20A20 20 0 0 1 0 20Z" fill={ink} />}
            {shape === 1 && <circle cx="10" cy="10" r="6" fill={ink} />}
            {shape === 2 && <path d="M0 20A10 10 0 0 1 20 20Z" fill={ink} />}
            {shape === 3 && <path d="M0 0H20L0 20Z" fill={ink} />}
          </g>
        ))}
      </g>
    </svg>
  );
}
