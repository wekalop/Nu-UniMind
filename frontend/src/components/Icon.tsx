// Outline icons on a 24x24 grid, drawn in the current text colour.
const PATHS = {
  home: "M4 11l8-7 8 7v8a1.5 1.5 0 0 1-1.5 1.5H15V14H9v6.5H5.5A1.5 1.5 0 0 1 4 19z",
  chat: "M4 5h16v11.5H9L4 20.5z",
  academics: "M12 5L2 10l10 5 10-5zM6 12.2V16c0 1.5 2.7 3 6 3s6-1.5 6-3v-3.8M22 10v5",
  document: "M6 3h8l5 5v13H6zM14 3v5h5",
  arrow: "M4 12h16M14 6l6 6-6 6",
  chevron: "M9 5l7 7-7 7",
  signOut: "M10 4H5v16h5M14 8l4 4-4 4M18 12H9",
} as const;

export type IconName = keyof typeof PATHS;

// One decorative icon; the text next to it carries the meaning.
export default function Icon({ name, size = 18 }: { name: IconName; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
      style={{ flexShrink: 0 }}
    >
      <path d={PATHS[name]} />
    </svg>
  );
}
