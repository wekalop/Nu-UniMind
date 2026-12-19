import type { Source } from "@/lib/chat";
import styles from "./SourceCard.module.css";

type SourceCardProps = {
  id: string;
  source: Source;
  number: number;
};

// One source as a compact row that opens to show its excerpt. The row leads with the
// excerpt's first line (what the passage is about), since most sources share one document.
export default function SourceCard({
  id,
  source,
  number,
}: SourceCardProps) {
  const [firstLine, ...rest] = source.excerpt?.trim().split("\n") ?? [];
  const url = source.source_url;
  const heading = url ? source.title : firstLine?.replace(/…$/, "") || source.title;
  const excerpt = url ? source.excerpt : rest.join("\n").trim();

  return (
    <div>
      <details id={id} className={styles.card}>
        <summary className={styles.summary}>
          <span className={styles.number}>{number}</span>

          <span className={styles.details}>
            <span className={styles.title}>{heading}</span>

            {!url && (
              <span className={styles.metadata}>
                Page {source.page} · Version {source.version} · {source.title}
              </span>
            )}
          </span>

          {excerpt && (
            <span className={styles.chevron} aria-hidden="true" />
          )}
        </summary>

        {excerpt && <p className={styles.excerpt}>{excerpt}</p>}
      </details>
      {url && (
        <a className={styles.officialLink} href={url} target="_blank" rel="noreferrer">
          Open official link · {source.title}
        </a>
      )}
    </div>
  );
}
