"use client";

import {
  useEffect,
  useEffectEvent,
  useRef,
  useState,
  useSyncExternalStore,
} from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";

import ChatSidebar from "@/features/chat/ChatSidebar";
import MessageList from "@/features/chat/MessageList";
import ChatInput from "@/features/chat/ChatInput";
import AssistantSwitch from "@/features/chat/AssistantSwitch";
import SourcesPanel from "@/features/chat/SourcesPanel";
import MobileNavigation from "@/features/chat/MobileNavigation";
import StudentRecordIndicator from "@/features/chat/StudentRecordIndicator";

import { SUPPORTED_ACTION_TARGETS, type ChatMessage } from "@/features/chat/types";
import { streamChat, type ChatMode } from "@/lib/chat";
import { ApiError } from "@/lib/api";
import {
  getConversation,
  type ConversationMode,
} from "@/lib/history";
import { takePendingConversation, takePendingQuestion } from "@/lib/pendingQuestion";
import { getProfile, type Profile } from "@/lib/profile";

import {
  clearAccessToken,
  getAccessToken,
  getStudentId,
  SESSION_CHANGE_EVENT,
} from "@/lib/session";

import styles from "./page.module.css";

type ActiveConversation = {
  id: number;
  title: string;
  mode: ConversationMode;
};

type RetryAction =
  | { kind: "open"; conversationId: number }
  | { kind: "send"; question: string };

type ChatError = {
  message: string;
  retry?: RetryAction;
};

const CONNECTION_ERROR =
  "Unable to connect to UniMind. Please check your internet connection and try again.";

function subscribe(callback: () => void) {
  window.addEventListener("storage", callback);
  window.addEventListener(
    SESSION_CHANGE_EVENT,
    callback,
  );

  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(
      SESSION_CHANGE_EVENT,
      callback,
    );
  };
}

export default function ChatPage() {
  const router = useRouter();

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [mode, setMode] = useState<ChatMode>("academic");
  const [isSending, setIsSending] = useState(false);

  const [
    isLoadingConversation,
    setIsLoadingConversation,
  ] = useState(false);

  const [activeConversation, setActiveConversation] =
    useState<ActiveConversation | null>(null);

  // The saved conversation the current chat continues; null until its first answer is saved.
  const [conversationId, setConversationId] = useState<number | null>(null);
  // Bumped after each saved answer so the history list reloads.
  const [historyVersion, setHistoryVersion] = useState(0);

  const [error, setError] = useState<ChatError | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [profileError, setProfileError] = useState(false);

  const requestInProgress = useRef(false);

  const activeRequest =
    useRef<AbortController | null>(null);

  const historyRequest =
    useRef<AbortController | null>(null);

  const token = useSyncExternalStore(
    subscribe,
    getAccessToken,
    () => null,
  );

  useEffect(() => {
    if (!getAccessToken()) {
      router.replace("/");
    }

    return () => {
      activeRequest.current?.abort();
      historyRequest.current?.abort();
    };
  }, [router, token]);

  useEffect(() => {
    if (!token) return;

    let cancelled = false;

    getProfile()
      .then((loaded) => {
        if (cancelled) return;

        if (!loaded.name || !loaded.student_no) {
          router.replace("/profile");
          return;
        }

        setProfile(loaded);
        setProfileError(false);
      })
      .catch(() => {
        if (!cancelled) {
          setProfileError(true);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [router, token]);

  function handleSignOut() {
    activeRequest.current?.abort();
    historyRequest.current?.abort();

    clearAccessToken();
    router.replace("/");
  }

  function handleNewChat() {
    activeRequest.current?.abort();
    activeRequest.current = null;

    historyRequest.current?.abort();
    historyRequest.current = null;

    requestInProgress.current = false;

    setIsSending(false);
    setIsLoadingConversation(false);
    setActiveConversation(null);
    setConversationId(null);
    setMessages([]);
    setError(null);
  }

  function handleAssistantChange(nextMode: ChatMode) {
    if (
      nextMode === mode ||
      requestInProgress.current ||
      historyRequest.current !== null ||
      isLoadingConversation
    ) {
      return;
    }

    handleNewChat();
    setMode(nextMode);
  }

  async function handleOpenConversation(
    conversationId: number,
  ) {
    activeRequest.current?.abort();
    activeRequest.current = null;

    historyRequest.current?.abort();

    requestInProgress.current = false;

    setIsSending(false);
    setError(null);
    setIsLoadingConversation(true);
    setConversationId(null);

    const controller = new AbortController();
    historyRequest.current = controller;

    try {
      const detail = await getConversation(
        conversationId,
        controller.signal,
      );

      if (controller.signal.aborted) return;

      setMessages(
        detail.messages.map((message) => ({
          id: `history-${message.id}`,
          role: message.role,
          content: message.content,
          sources: message.sources,
        })),
      );

      setActiveConversation({
        id: detail.id,
        title: detail.title,
        mode: detail.mode,
      });

      setMode(detail.mode);
    } catch (error: unknown) {
      if (controller.signal.aborted) return;

      const retry: RetryAction = {
        kind: "open",
        conversationId,
      };

      if (error instanceof ApiError) {
        if (error.status === 401) {
          return;
        }

        if (error.status === 404) {
          setError({
            message:
              "This conversation could not be found. It may have been deleted.",
          });

          return;
        }

        setError({
          message:
            error.status >= 500
              ? "Unable to open this conversation because the server had a problem. Please try again."
              : "Unable to open this conversation. Please try again.",
          retry,
        });

        return;
      }

      if (error instanceof TypeError) {
        setError({
          message: CONNECTION_ERROR,
          retry,
        });

        return;
      }

      setError({
        message:
          "Unable to open this conversation. Please try again.",
        retry,
      });
    } finally {
      if (historyRequest.current === controller) {
        historyRequest.current = null;
        setIsLoadingConversation(false);
      }
    }
  }

  function handleSuggestionAction(target: string) {
    if (
      requestInProgress.current ||
      historyRequest.current !== null ||
      isLoadingConversation ||
      !getAccessToken()
    ) {
      return;
    }

    if (SUPPORTED_ACTION_TARGETS.has(target)) {
      router.push(target);
    }
  }
  async function handleSend(question: string, askMode: ChatMode = mode) {
    const trimmedQuestion = question.trim();

    if (
      !trimmedQuestion ||
      requestInProgress.current ||
      historyRequest.current !== null ||
      isLoadingConversation ||
      !getAccessToken()
    ) {
      return;
    }

    requestInProgress.current = true;

    setIsSending(true);
    setError(null);

    const userMessage: ChatMessage = {
      id: crypto.randomUUID(),
      role: "user",
      content: trimmedQuestion,
    };

    // A question sent while viewing a saved conversation starts a new chat.
    const continueId = activeConversation ? null : conversationId;

    if (activeConversation) {
      setActiveConversation(null);
      setConversationId(null);
      setMessages([userMessage]);
    } else {
      setMessages((previous) => [
        ...previous,
        userMessage,
      ]);
    }

    const controller = new AbortController();

    activeRequest.current = controller;

    const assistantId = crypto.randomUUID();

    let draft = "";

    function updateAssistant(
      content: string,
      sources?: ChatMessage["sources"],
      structured?: ChatMessage["structured"],
      suggestions?: ChatMessage["suggestions"],
    ) {
      if (
        controller.signal.aborted ||
        activeRequest.current !== controller
      ) {
        return;
      }

      const message: ChatMessage = {
        id: assistantId,
        role: "assistant",
        content,
        sources,
        structured,
        suggestions,
      };

      setMessages((previous) =>
        previous.some(
          (item) => item.id === assistantId,
        )
          ? previous.map((item) =>
            item.id === assistantId
              ? message
              : item,
          )
          : [...previous, message],
      );
    }

    try {
      const response = await streamChat(
        askMode,
        trimmedQuestion,
        (text) => {
          draft += text;
          updateAssistant(draft);
        },
        controller.signal,
        continueId,
      );

      updateAssistant(
        response.answer,
        response.sources,
        response.structured,
        response.suggestions,
      );

      if (
        response.conversation_id != null &&
        activeRequest.current === controller
      ) {
        setConversationId(response.conversation_id);
        setHistoryVersion((version) => version + 1);
      }
    } catch (error) {
      if (
        controller.signal.aborted ||
        activeRequest.current !== controller
      ) {
        return;
      }

      setMessages((previous) =>
        previous.filter(
          (item) =>
            item.id !== assistantId &&
            item.id !== userMessage.id,
        ),
      );

      const retry: RetryAction = {
        kind: "send",
        question: trimmedQuestion,
      };

      if (error instanceof ApiError) {
        if (error.status === 401) {
          return;
        }

        if (error.status === 404) {
          setConversationId(null);
          setError({
            message:
              "This conversation could not be found. It may have been deleted. Try again to start a new chat.",
            retry,
          });

          return;
        }

        if (error.status === 503) {
          setError({
            message:
              "The assistant is temporarily unavailable. Please try again later.",
            retry,
          });

          return;
        }

        setError({
          message:
            error.status >= 500
              ? "The assistant could not answer because the server had a problem. Please try again."
              : "Unable to send your message. Please try again.",
          retry,
        });

        return;
      }

      if (error instanceof TypeError) {
        setError({
          message: CONNECTION_ERROR,
          retry,
        });

        return;
      }

      setError({
        message: "Unable to send your message. Please try again.",
        retry,
      });
    } finally {
      if (activeRequest.current === controller) {
        activeRequest.current = null;
        requestInProgress.current = false;

        setIsSending(false);
      }
    }
  }

  // Open the conversation picked on the home page, or send the question asked there.
  const startPending = useEffectEvent(() => {
    const conversation = takePendingConversation();
    if (conversation !== null) {
      void handleOpenConversation(conversation);
      return;
    }
    const pending = takePendingQuestion();
    if (!pending) return;
    setMode(pending.mode);
    void handleSend(pending.question, pending.mode);
  });

  // The timer lets a development double mount cancel the first run before it takes the question.
  useEffect(() => {
    const timer = window.setTimeout(() => startPending(), 0);
    return () => window.clearTimeout(timer);
  }, []);

  function handleRetry() {
    if (!error?.retry) return;

    if (error.retry.kind === "open") {
      handleOpenConversation(error.retry.conversationId);
    } else {
      handleSend(error.retry.question);
    }
  }

  if (!token) {
    return null;
  }

  const studentId = getStudentId(token);

  const assistantLabel =
    mode === "docs"
      ? "Docs Assistant"
      : "Academic Assistant";

  const canStartNewChat =
    messages.length > 0 ||
    activeConversation !== null ||
    isSending ||
    isLoadingConversation;

  return (
    <div className={styles.layout}>
      <ChatSidebar
        historyRefreshKey={historyVersion}
        onSignOut={handleSignOut}
        onOpenConversation={handleOpenConversation}
        activeConversationId={
          activeConversation?.id ?? null
        }
        profile={profile}
      />

      <main className={styles.main}>
        <header className={styles.header}>
          <div className={styles.headerTitle}>
            <h1 id="chat-heading" tabIndex={-1}>
              Ask UniMind
            </h1>

            <p>
              {activeConversation
                ? `Saved conversation · ${activeConversation.title}`
                : assistantLabel}
            </p>

            {mode === "academic" && (
              <StudentRecordIndicator
                profile={profile}
                hasError={profileError}
              />
            )}
          </div>

          <div className={styles.headerActions}>
            <button
              type="button"
              className={styles.newChat}
              onClick={handleNewChat}
              disabled={!canStartNewChat}
            >
              New chat
            </button>

            <button
              type="button"
              className={styles.mobileSignOut}
              onClick={handleSignOut}
            >
              Sign out
            </button>
          </div>
        </header>

        <div className={styles.assistantBar}>
          <AssistantSwitch
            mode={mode}
            onChange={handleAssistantChange}
            disabled={
              isSending || isLoadingConversation
            }
          />
        </div>

        {profile?.transcript_reminder_term && (
          <aside className={styles.transcriptReminder} aria-label="Transcript reminder">
            <span>Remember to upload your {profile.transcript_reminder_term} grades report.</span>
            <Link href="/onboarding">Upload your transcript</Link>
          </aside>
        )}

        <div className={styles.chatWorkspace}>
          <section
            className={styles.conversation}
            aria-label="Conversation"
          >
            {isLoadingConversation ? (
              <p
                className={styles.loading}
                role="status"
              >
                Loading conversation…
              </p>
            ) : (
              <MessageList
                messages={messages}
                isSending={isSending}
                studentId={studentId}
                assistantLabel={assistantLabel}
                onQuestion={handleSend}
                onAction={handleSuggestionAction}
              />
            )}

            <div className={styles.composerArea}>
              {error && (
                <div
                  className={styles.error}
                  role="alert"
                >
                  <p>{error.message}</p>

                  {error.retry && (
                    <button
                      type="button"
                      className={styles.retry}
                      onClick={handleRetry}
                      disabled={
                        isSending || isLoadingConversation
                      }
                    >
                      Try again
                    </button>
                  )}
                </div>
              )}

              <ChatInput
                onSend={handleSend}
                disabled={
                  isSending || isLoadingConversation
                }
              />
            </div>
          </section>

          <SourcesPanel
            messages={messages}
            isSending={isSending}
            isLoading={isLoadingConversation}
          />
        </div>

        <MobileNavigation
          historyRefreshKey={historyVersion}
          activeConversationId={
            activeConversation?.id ?? null
          }
          onOpenConversation={handleOpenConversation}
        />
      </main>
    </div>
  );
}
