"use client";

import type { Suggestion } from "./types";
import styles from "./SuggestedFollowUps.module.css";

const SUPPORTED_ACTION_TARGETS = new Set([
  "/profile",
  "/onboarding",
]);

type SuggestedFollowUpsProps = {
  suggestions: Suggestion[];
  onQuestion: (question: string) => void;
  onAction: (target: string) => void;
  disabled?: boolean;
};

export default function SuggestedFollowUps({
  suggestions,
  onQuestion,
  onAction,
  disabled = false,
}: SuggestedFollowUpsProps) {
  const validSuggestions = suggestions.filter(
    (suggestion) => {
      if (!suggestion.label.trim()) {
        return false;
      }

      if (suggestion.kind === "question") {
        return Boolean(suggestion.question?.trim());
      }

      return Boolean(
        suggestion.target &&
        SUPPORTED_ACTION_TARGETS.has(suggestion.target),
      );
    },
  );

  if (validSuggestions.length === 0) {
    return null;
  }

  function handleClick(suggestion: Suggestion) {
    if (disabled) {
      return;
    }

    if (suggestion.kind === "question") {
      const question = suggestion.question?.trim();

      if (question) {
        onQuestion(question);
      }

      return;
    }

    if (
      suggestion.target &&
      SUPPORTED_ACTION_TARGETS.has(suggestion.target)
    ) {
      onAction(suggestion.target);
    }
  }

  return (
    <div
      className={styles.suggestions}
      role="group"
      aria-label="Suggested follow-up questions and actions"
    >
      {validSuggestions.map((suggestion, index) => (
        <button
          key={`${suggestion.kind}-${suggestion.label}-${index}`}
          type="button"
          className={styles.suggestion}
          disabled={disabled}
          onClick={() => handleClick(suggestion)}
        >
          {suggestion.label}
        </button>
      ))}
    </div>
  );
}
