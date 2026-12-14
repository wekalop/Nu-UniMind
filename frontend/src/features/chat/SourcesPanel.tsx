"use client";

import type { ChatMessage } from "./types";
import SourceCard from "./SourceCard";
import styles from "./SourcesPanel.module.css";

type SourcesPanelProps = {
  messages: ChatMessage[];
  isSending?: boolean;
  isLoading?: boolean;
};

export default function SourcesPanel({
  messages,
  isSending = false,
  isLoading = false,
}: SourcesPanelProps) {
  const answers = messages.filter(
    (message) =>
      message.role === "assistant" &&
      (message.sources?.length ?? 0) > 0,
  );

  const sourceCount = answers.reduce(
    (total, message) =>
      total + (message.sources?.length ?? 0),
    0,
  );

  return (
    <aside
      className={styles.panel}
      aria-labelledby="chat-sources-heading"
    >
      <div className={styles.header}>
        <h2 id="chat-sources-heading">
          Sources for this chat
        </h2>

        <p>
          References used in the assistant&apos;s answers.
        </p>
      </div>

      <div className={styles.content}>
        {isLoading ? (
          <p className={styles.empty} role="status">
            Loading sources...
          </p>
        ) : sourceCount === 0 ? (
          <div className={styles.empty}>
            <p>
              {isSending
                ? "Finding relevant sources..."
                : "No sources yet."}
            </p>

            {!isSending && (
              <p>
                Sources will appear here when the assistant
                provides references.
              </p>
            )}
          </div>
        ) : (
          <>
            <p className={styles.count}>
              {sourceCount}{" "}
              {sourceCount === 1 ? "reference" : "references"}
            </p>

            {answers.map((message, answerIndex) => (
              <section
                key={message.id}
                className={styles.group}
                aria-label={`Source group ${answerIndex + 1}`}
              >
                {answers.length > 1 && (
                  <h3 className={styles.groupHeading}>
                    Source group {answerIndex + 1}
                  </h3>
                )}

                <div className={styles.sourceList}>
                  {message.sources?.map((source, index) => (
                    <SourceCard
                      key={`${message.id}-${index}`}
                      id={`panel-source-${message.id}-${index + 1}`}
                      source={source}
                      number={index + 1}
                    />
                  ))}
                </div>
              </section>
            ))}

            {isSending && (
              <p className={styles.count} role="status">
                Waiting for the latest answer...
              </p>
            )}
          </>
        )}
      </div>
    </aside>
  );
}
