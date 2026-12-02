"use client";

import { useEffect, useRef } from "react";

import type { ChatMessage } from "./types";
import styles from "./MessageList.module.css";

type MessageListProps = {
  messages: ChatMessage[];
};

export default function MessageList({
  messages,
}: MessageListProps) {
  const messageListRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const messageList = messageListRef.current;

    if (!messageList) {
      return;
    }

    function scrollToBottom() {
      if (messageList) {
        messageList.scrollTop = messageList.scrollHeight;
      }
    }

    scrollToBottom();

    const resizeObserver = new ResizeObserver(
      scrollToBottom,
    );

    resizeObserver.observe(messageList);

    return () => {
      resizeObserver.disconnect();
    };
  }, [messages]);

  return (
    <div
      ref={messageListRef}
      className={styles.messageList}
      role="log"
      aria-live="polite"
      aria-label="Chat messages"
    >
      {messages.map((message) => (
        <div
          key={message.id}
          className={`${styles.messageRow} ${
            message.role === "user"
              ? styles.userRow
              : styles.assistantRow
          }`}
        >
          <div
            className={`${styles.messageBubble} ${
              message.role === "user"
                ? styles.userBubble
                : styles.assistantBubble
            }`}
          >
            <span className={styles.messageLabel}>
              {message.role === "user"
                ? "You"
                : "Academic Assistant"}
            </span>

            <p className={styles.messageContent}>
              {message.content}
            </p>
          </div>
        </div>
      ))}
    </div>
  );
}
