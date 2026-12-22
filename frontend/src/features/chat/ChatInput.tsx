"use client";

import {
  useId,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from "react";

import styles from "./ChatInput.module.css";

type ChatInputProps = {
  onSend: (question: string) => void;
  disabled?: boolean;
  placeholder?: string;
};

export default function ChatInput({
  onSend,
  disabled = false,
  placeholder = "Ask a follow-up...",
}: ChatInputProps) {
  const [question, setQuestion] = useState("");
  const inputId = useId();
  const hintId = useId();

  function submitQuestion() {
    const trimmedQuestion = question.trim();

    if (!trimmedQuestion || disabled) {
      return;
    }

    onSend(trimmedQuestion);
    setQuestion("");
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    submitQuestion();
  }

  function handleKeyDown(
    event: KeyboardEvent<HTMLTextAreaElement>,
  ) {
    if (
      event.nativeEvent.isComposing ||
      event.keyCode === 229
    ) {
      return;
    }

    if (
      event.key === "Enter" &&
      !event.shiftKey &&
      !event.ctrlKey &&
      !event.altKey &&
      !event.metaKey
    ) {
      event.preventDefault();
      submitQuestion();
    }
  }

  return (
    <form
      className={styles.composer}
      onSubmit={handleSubmit}
      aria-label="Chat message composer"
    >
      <label
        htmlFor={inputId}
        className={styles.visuallyHidden}
      >
        Ask UniMind a question
      </label>

      <span
        id={hintId}
        className={styles.visuallyHidden}
      >
        Press Enter to send your message.
        Press Shift and Enter to insert a new line.
      </span>

      <textarea
        id={inputId}
        className={styles.input}
        value={question}
        onChange={(event) =>
          setQuestion(event.target.value)
        }
        onKeyDown={handleKeyDown}
        placeholder={placeholder}
        aria-describedby={hintId}
        readOnly={disabled}
        autoComplete="off"
        enterKeyHint="send"
        rows={2}
      />

      <button
        className={styles.sendButton}
        type="submit"
        disabled={disabled || !question.trim()}
        aria-label="Send message"
        title="Send message"
      >
        <svg
          width="22"
          height="22"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
          focusable="false"
        >
          <path d="M5 12h14" />
          <path d="m12 5 7 7-7 7" />
        </svg>
      </button>
    </form>
  );
}
