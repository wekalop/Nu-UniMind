"use client";

import {
  useState,
  type FormEvent,
  type KeyboardEvent,
} from "react";

import styles from "./ChatInput.module.css";

type ChatInputProps = {
  onSend: (question: string) => void;
  disabled?: boolean;
};

export default function ChatInput({
  onSend,
  disabled = false,
}: ChatInputProps) {
  const [question, setQuestion] = useState("");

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
    if (event.nativeEvent.isComposing) {
      return;
    }

    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submitQuestion();
    }
  }

  return (
    <form
      className={styles.composer}
      onSubmit={handleSubmit}
    >
      <textarea
        className={styles.input}
        value={question}
        onChange={(event) =>
          setQuestion(event.target.value)
        }
        onKeyDown={handleKeyDown}
        placeholder="Ask a follow-up..."
        aria-label="Ask UniMind a question"
        disabled={disabled}
        autoComplete="off"
        rows={2}
      />

      <button
        className={styles.sendButton}
        type="submit"
        disabled={disabled || !question.trim()}
        aria-label="Send message"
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
        >
          <path d="M5 12h14" />
          <path d="m12 5 7 7-7 7" />
        </svg>
      </button>
    </form>
  );
}
