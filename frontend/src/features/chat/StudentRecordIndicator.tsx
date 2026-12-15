import Link from "next/link";
import type { Profile } from "@/lib/profile";
import styles from "./StudentRecordIndicator.module.css";

type StudentRecordIndicatorProps = {
  profile: Profile | null;
  hasError?: boolean;
};

export default function StudentRecordIndicator({
  profile,
  hasError = false,
}: StudentRecordIndicatorProps) {
  if (hasError) {
    return (
      <div className={styles.status} role="status">
        Record information unavailable
      </div>
    );
  }

  if (!profile) {
    return (
      <div className={styles.status} role="status">
        Loading record…
      </div>
    );
  }

  const {
    program,
    curriculum_version,
    record_source,
  } = profile;

  if (!record_source) {
    return (
      <div className={styles.container}>
        <span className={styles.status}>
          No record yet
        </span>

        <Link
          href="/onboarding"
          className={styles.setupLink}
        >
          Set up record
        </Link>
      </div>
    );
  }

  if (!program || !curriculum_version) {
    return (
      <div className={styles.status} role="status">
        Record information unavailable
      </div>
    );
  }

  const recordLabel =
    `${program} ${curriculum_version}`;

  return (
    <div className={styles.container}>
      <span className={styles.chip}>
        <span
          className={styles.dot}
          aria-hidden="true"
        />

        {record_source === "self"
          ? `Using your record · ${recordLabel}`
          : recordLabel}
      </span>

      {record_source === "sample" && (
        <span className={styles.sampleBadge}>
          Sample record
        </span>
      )}
    </div>
  );
}
