import type { Source } from "@/lib/chat";
import styles from "./SourceCard.module.css";

type SourceCardProps = {
  source: Source;
  number: number;
};

export default function SourceCard({
  source,
  number,
}: SourceCardProps) {
  return (
    <article className={styles.card}>
      <div className={styles.header}>
        <span className={styles.number}>
          [{number}]
        </span>

        <div className={styles.details}>
          <h3 className={styles.title}>
            {source.title}
          </h3>

          <p className={styles.metadata}>
            Page {source.page} · Version {source.version}
          </p>
        </div>
      </div>

      {source.excerpt?.trim() && (
        <p className={styles.excerpt}>
          {source.excerpt}
        </p>
      )}
    </article>
  );
}
