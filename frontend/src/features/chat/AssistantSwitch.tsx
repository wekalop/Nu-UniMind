"use client";

import type { ChatMode } from "@/lib/chat";
import styles from "./AssistantSwitch.module.css";

type AssistantSwitchProps = {
  mode: ChatMode;
  onChange: (mode: ChatMode) => void;
  disabled?: boolean;
};

export default function AssistantSwitch({
  mode,
  onChange,
  disabled = false,
}: AssistantSwitchProps) {
  return (
    <div
      className={styles.switcher}
      role="group"
      aria-label="Choose an assistant"
    >
      <button
        type="button"
        className={`${styles.button} ${
          mode === "academic" ? styles.active : ""
        }`}
        aria-pressed={mode === "academic"}
        onClick={() => onChange("academic")}
        disabled={disabled}
      >
        Academic Assistant
      </button>

      <button
        type="button"
        className={`${styles.button} ${
          mode === "docs" ? styles.active : ""
        }`}
        aria-pressed={mode === "docs"}
        onClick={() => onChange("docs")}
        disabled={disabled}
      >
        Docs Assistant
      </button>
    </div>
  );
}
