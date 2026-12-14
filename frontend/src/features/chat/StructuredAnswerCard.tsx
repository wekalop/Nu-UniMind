
import type { StructuredAnswer } from "./types";
import AnswerText from "./AnswerText";
import styles from "./StructuredAnswerCard.module.css";

type StructuredAnswerCardProps = {
  structured: StructuredAnswer;
  content: string;
  sourceIdPrefix: string;
  sourceCount: number;
};

const verdictLabels = {
  yes: "Yes",
  no: "No",
  conditional: "Conditional",
  not_found: "Not found",
} as const;

const checkLabels = {
  met: "Met",
  pending: "Pending",
  missing: "Missing",
} as const;

const checkIcons = {
  met: "✓",
  pending: "◷",
  missing: "×",
} as const;

export default function StructuredAnswerCard({
  structured,
  content,
  sourceIdPrefix,
  sourceCount,
}: StructuredAnswerCardProps) {
  const {
    verdict,
    checks,
    next_step,
    assumptions,
  } = structured;

  return (
    <section
      className={styles.card}
      aria-label="Structured academic answer"
    >
      <span
        className={`${styles.verdict} ${styles[verdict]}`}
      >
        {verdictLabels[verdict]}
      </span>

      <div className={styles.answer}>
        <AnswerText
          text={content}
          sourceIdPrefix={sourceIdPrefix}
          sourceCount={sourceCount}
        />
      </div>

      {checks.length > 0 && (
        <section
          className={styles.requirements}
          aria-label="Requirements checklist"
        >
          <h2 className={styles.heading}>Why</h2>

          <ul className={styles.checklist}>
            {checks.map((check, index) => {
              const citations = [
                ...new Set(check.sources),
              ]
                .filter(
                  (number) =>
                    Number.isInteger(number) &&
                    number > 0 &&
                    number <= sourceCount,
                )
                .map((number) => `[${number}]`)
                .join(" ");

              return (
                <li
                  key={index}
                  className={styles.checkItem}
                >
                  <span
                    className={`${styles.checkIcon} ${styles[check.status]}`}
                    aria-hidden="true"
                  >
                    {checkIcons[check.status]}
                  </span>

                  <div className={styles.checkBody}>
                    <span className={styles.checkLabel}>
                      {checkLabels[check.status]}:
                    </span>

                    <AnswerText
                      text={`${check.text}${citations ? ` ${citations}` : ""}`}
                      sourceIdPrefix={sourceIdPrefix}
                      sourceCount={sourceCount}
                    />
                  </div>
                </li>
              );
            })}
          </ul>
        </section>
      )}

      {next_step?.trim() && (
        <section
          className={styles.nextStep}
          aria-label="Next step"
        >
          <span
            className={styles.nextStepIcon}
            aria-hidden="true"
          >
            →
          </span>

          <div className={styles.nextStepBody}>
            <h2 className={styles.nextStepHeading}>
              Next step
            </h2>

            <AnswerText
              text={next_step}
              sourceIdPrefix={sourceIdPrefix}
              sourceCount={sourceCount}
            />
          </div>
        </section>
      )}

      {assumptions?.trim() && (
        <div className={styles.assumptions}>
          <span className={styles.assumptionsLabel}>
            Assumptions:
          </span>

          <AnswerText
            text={assumptions}
            sourceIdPrefix={sourceIdPrefix}
            sourceCount={sourceCount}
          />
        </div>
      )}
    </section>
  );
}
