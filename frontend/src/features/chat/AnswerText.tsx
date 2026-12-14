import { Fragment, type ReactNode } from "react";

import styles from "./AnswerText.module.css";

type AnswerTextProps = {
  text: string;
  sourceIdPrefix: string;
  sourceCount: number;
};

const CITATION = /\[(\d+(?:\s*,\s*\d+)*)\]/g;

function openSource(id: string) {
  const isDesktop = window.matchMedia(
    "(min-width: 1200px)",
  ).matches;

  const targetId = isDesktop ? `panel-${id}` : id;

  const card = document.getElementById(targetId);

  if (card instanceof HTMLDetailsElement) {
    card.open = true;

    const prefersReducedMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)",
    ).matches;

    card.scrollIntoView({
      behavior: prefersReducedMotion ? "instant" : "smooth",
      block: "nearest",
      inline: "nearest",
    });

    card.querySelector("summary")?.focus({
      preventScroll: true,
    });
  }
}

function withCitations(
  text: string,
  sourceIdPrefix: string,
  sourceCount: number,
): ReactNode[] {
  const parts: ReactNode[] = [];
  let last = 0;

  for (const match of text.matchAll(CITATION)) {
    parts.push(
      text.slice(last, match.index).replace(/\s+$/, ""),
    );

    last = match.index + match[0].length;

    for (const number of match[1]
      .split(",")
      .map((n) => Number(n.trim()))) {
      const id = `${sourceIdPrefix}-${number}`;

      parts.push(
        number > 0 && number <= sourceCount ? (
          <button
            key={`${match.index}-${number}`}
            type="button"
            className={styles.citation}
            onClick={() => openSource(id)}
            aria-label={`Source ${number}`}
          >
            {number}
          </button>
        ) : (
          <span
            key={`${match.index}-${number}`}
            className={styles.citation}
          >
            {number}
          </span>
        ),
      );
    }
  }

  parts.push(text.slice(last));

  return parts;
}

export default function AnswerText({
  text,
  sourceIdPrefix,
  sourceCount,
}: AnswerTextProps) {
  const blocks: {
    list: boolean;
    lines: string[];
  }[] = [];

  for (const line of text.split("\n")) {
    const isItem = /^\s*[-•]\s+/.test(line);
    const current = blocks.at(-1);

    if (!line.trim()) {
      blocks.push({
        list: false,
        lines: [],
      });
    } else if (
      current &&
      current.list === isItem &&
      (isItem || current.lines.length)
    ) {
      current.lines.push(
        isItem
          ? line.replace(/^\s*[-•]\s+/, "")
          : line,
      );
    } else {
      blocks.push({
        list: isItem,
        lines: [
          isItem
            ? line.replace(/^\s*[-•]\s+/, "")
            : line,
        ],
      });
    }
  }

  const cite = (line: string) =>
    withCitations(line, sourceIdPrefix, sourceCount);

  return (
    <div className={styles.answer}>
      {blocks
        .filter((block) => block.lines.length)
        .map((block, index) =>
          block.list ? (
            <ul key={index} className={styles.list}>
              {block.lines.map((line, item) => (
                <li key={item}>{cite(line)}</li>
              ))}
            </ul>
          ) : (
            <p key={index} className={styles.paragraph}>
              {block.lines.map((line, row) => (
                <Fragment key={row}>
                  {row > 0 && <br />}
                  {cite(line)}
                </Fragment>
              ))}
            </p>
          ),
        )}
    </div>
  );
}
