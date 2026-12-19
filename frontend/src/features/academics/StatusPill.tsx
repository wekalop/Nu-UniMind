import type { ReactElement } from "react";

import type { AuditStatus } from "@/lib/academics";
import styles from "./academics.module.css";

const LABELS: Record<AuditStatus, string> = {
  complete: "Complete",
  in_progress: "In progress",
  remaining: "Remaining",
  unresolved: "Unresolved",
};

// The icon for each status, so it never relies on colour alone.
function StatusIcon({ status }: { status: AuditStatus }) {
  const paths: Record<AuditStatus, ReactElement> = {
    complete: <path d="m5 12 5 5 9-10" />,
    in_progress: (
      <>
        <circle cx="12" cy="12" r="8" />
        <path d="M12 8v4l2 2" />
      </>
    ),
    remaining: <circle cx="12" cy="12" r="8" />,
    unresolved: (
      <>
        <path d="M12 3 2 20h20z" />
        <path d="M12 10v4M12 17h.01" />
      </>
    ),
  };
  return (
    <svg
      aria-hidden="true"
      width="12"
      height="12"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.6"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {paths[status]}
    </svg>
  );
}

// A status label with its icon and colour, as in the UI design.
export default function StatusPill({ status }: { status: AuditStatus }) {
  return (
    <span className={`${styles.pill} ${styles[status]}`}>
      <StatusIcon status={status} />
      {LABELS[status]}
    </span>
  );
}
