"use client";

import {
  useEffect,
  useRef,
  useState,
  useSyncExternalStore,
} from "react";
import { useRouter } from "next/navigation";

import ChatSidebar from "@/features/chat/ChatSidebar";
import MessageList from "@/features/chat/MessageList";
import ChatInput from "@/features/chat/ChatInput";
import AssistantSwitch from "@/features/chat/AssistantSwitch";
import SourcesPanel from "@/features/chat/SourcesPanel";
import MobileNavigation from "@/features/chat/MobileNavigation";

import type { ChatMessage } from "@/features/chat/types";
import { streamChat, type ChatMode } from "@/lib/chat";
import { ApiError } from "@/lib/api";
import {
  getConversation,
  type ConversationMode,
} from "@/lib/history";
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

  const [error, setError] = useState("");
  const [openRetryId, setOpenRetryId] = useState<number | null>(null);
  const [historyRefreshKey, setHistoryRefreshKey] = useState(0);
  const [profile, setProfile] = useState<Profile | null>(null);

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

    getProfile()
      .then((loaded) => {
        if (!loaded.name || !loaded.student_no) {
          router.replace("/profile");
          return;
        }

        setProfile(loaded);
      })
      .catch(() => { });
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
    setMessages([]);
    setError("");
    setOpenRetryId(null);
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
    setError("");
    setOpenRetryId(null);
    setIsLoadingConversation(true);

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

      if (error instanceof ApiError) {
        if (error.status === 401) {
          return;
        }

        if (error.status === 404) {
          setError(
            "This conversation could not be found. It may have been deleted.",
          );
          setOpenRetryId(conversationId);

          return;
        }
      }

      if (error instanceof TypeError) {
        setError(
          "Unable to connect to UniMind. Please check your internet connection and try again.",
        );
        setOpenRetryId(conversationId);

        return;
      }

      setError(
        "Unable to open this conversation. Please try again.",
      );
      setOpenRetryId(conversationId);
    } finally {
      if (historyRequest.current === controller) {
        historyRequest.current = null;
        setIsLoadingConversation(false);
      }
    }
  }

  async function handleSend(question: string) {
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
    setError("");
    setOpenRetryId(null);

    const conversationId = activeConversation?.id;
    const existingTitle = activeConversation?.title ?? null;

    const userMessage: ChatMessage = {
      id: crypto.randomUUID(),
      role: "user",
      content: trimmedQuestion,
    };

    setMessages((previous) => [
      ...previous,
      userMessage,
    ]);

    const controller = new AbortController();

    activeRequest.current = controller;

    const assistantId = crypto.randomUUID();

    let draft = "";

    function updateAssistant(
      content: string,
      sources?: ChatMessage["sources"],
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
        mode,
        trimmedQuestion,
        (text) => {
          draft += text;
          updateAssistant(draft);
        },
        controller.signal,
        conversationId,
      );

      updateAssistant(
        response.answer,
        response.sources,
      );

      if (response.conversation_id != null) {
        setActiveConversation({
          id: response.conversation_id,
          title:
            response.conversation_title ??
            existingTitle ??
            "New chat",
          mode,
        });
        setHistoryRefreshKey(
          (current) => current + 1,
        );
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
          (item) => item.id !== assistantId,
        ),
      );

      if (error instanceof ApiError) {
        if (error.status === 401) {
          return;
        }

        if (error.status === 404) {
          setError(
            "This saved conversation is no longer available. Start a new chat to continue.",
          );

          return;
        }

        if (error.status === 409) {
          setError(
            "This conversation belongs to a different assistant. Start a new chat to continue.",
          );

          return;
        }

        if (error.status === 503) {
          setError(
            "The assistant is temporarily unavailable. Please try again later.",
          );

          return;
        }
      }

      if (error instanceof TypeError) {
        setError(
          "Unable to connect to UniMind. Please check your internet connection and try again.",
        );

        return;
      }

      setError(
        "Unable to send your message. Please try again.",
      );
    } finally {
      if (activeRequest.current === controller) {
        activeRequest.current = null;
        requestInProgress.current = false;

        setIsSending(false);
      }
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
        onSignOut={handleSignOut}
        onOpenConversation={handleOpenConversation}
        activeConversationId={
          activeConversation?.id ?? null
        }
        historyRefreshKey={historyRefreshKey}
        studentId={studentId}
        name={profile?.name ?? null}
        studentNo={profile?.student_no ?? null}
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
              />
            )}

            <div className={styles.composerArea}>
              {activeConversation && (
                <p className={styles.historyNotice}>
                  Continuing a saved conversation. New
                  messages are saved to it.
                </p>
              )}

              {error && (
                <div
                  className={styles.error}
                  role="alert"
                >
                  <p>{error}</p>
                  {openRetryId !== null && (
                    <button
                      type="button"
                      className={styles.retry}
                      onClick={() =>
                        handleOpenConversation(
                          openRetryId,
                        )
                      }
                      disabled={
                        isLoadingConversation ||
                        isSending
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
          activeConversationId={
            activeConversation?.id ?? null
          }
          onOpenConversation={handleOpenConversation}
        />
      </main>
    </div>
  );
}
