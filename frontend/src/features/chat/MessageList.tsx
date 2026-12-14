"use client";

import { useEffect, useRef } from "react";

import type { ChatMessage } from "./types";
import AnswerText from "./AnswerText";
import StructuredAnswerCard from "./StructuredAnswerCard";
import SuggestedFollowUps from "./SuggestedFollowUps";
import AssistantAvatar from "./AssistantAvatar";
import StudentAvatar from "./StudentAvatar";
import SourceCard from "./SourceCard";
import styles from "./MessageList.module.css";

type MessageListProps = {
  messages: ChatMessage[];
  isSending?: boolean;
  studentId: string;
  assistantLabel?: string;
  onQuestion: (question: string) => void;
  onAction: (target: string) => void;
};

export default function MessageList({
  messages,
  isSending = false,
  studentId,
  assistantLabel = "Academic Assistant",
  onQuestion,
  onAction,
}: MessageListProps) {
  const messageListRef = useRef<HTMLDivElement>(null);

  const latestMessage = messages.at(-1);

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
  }, [messages, isSending]);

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
          className={`${styles.messageRow} ${message.role === "user"
            ? styles.userRow
            : styles.assistantRow
            }`}
        >
          {message.role === "assistant" && <AssistantAvatar />}

          <div
            className={`${styles.messageBubble} ${message.role === "user"
              ? styles.userBubble
              : styles.assistantBubble
              }`}
          >
            <span className={styles.messageLabel}>
              {message.role === "user"
                ? "You"
                : assistantLabel}
            </span>


            {message.role === "assistant" ? (
              message.structured ? (
                <StructuredAnswerCard
                  structured={message.structured}
                  content={message.content}
                  sourceIdPrefix={`source-${message.id}`}
                  sourceCount={message.sources?.length ?? 0}
                />
              ) : (
                <AnswerText
                  text={message.content}
                  sourceIdPrefix={`source-${message.id}`}
                  sourceCount={message.sources?.length ?? 0}
                />
              )
            ) : (
              <p className={styles.messageContent}>
                {message.content}
              </p>
            )}


            {message.role === "assistant" &&
              message.sources &&
              message.sources.length > 0 && (
                <section
                  className={styles.sources}
                  aria-label="Answer sources"
                >
                  <h2 className={styles.sourcesHeading}>
                    Sources ({message.sources.length})
                  </h2>

                  <div className={styles.sourceList}>
                    {message.sources.map(
                      (source, index) => (
                        <SourceCard
                          key={`${message.id}-${index}`}
                          id={`source-${message.id}-${index + 1}`}
                          source={source}
                          number={index + 1}
                        />
                      ),
                    )}
                  </div>
                </section>
              )}

            {message.role === "assistant" &&
              message.id === latestMessage?.id &&
              !isSending &&
              message.suggestions &&
              message.suggestions.length > 0 && (
                <SuggestedFollowUps
                  suggestions={message.suggestions}
                  onQuestion={onQuestion}
                  onAction={onAction}
                  disabled={isSending}
                />
              )}
          </div>

          {message.role === "user" && <StudentAvatar seed={studentId} />}
        </div>
      ))}

      {isSending && messages.at(-1)?.role !== "assistant" && (
        <div
          className={`${styles.messageRow} ${styles.assistantRow}`}
        >
          <AssistantAvatar thinking />

          <div
            className={`${styles.messageBubble} ${styles.assistantBubble}`}
          >
            <span className={styles.messageLabel}>
              {assistantLabel}
            </span>

            <p
              className={styles.thinking}
              role="status"
            >
              Thinking...
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
