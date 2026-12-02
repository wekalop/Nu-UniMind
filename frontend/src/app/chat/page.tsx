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

import type { ChatMessage } from "@/features/chat/types";
import { streamChat } from "@/lib/chat";
import { ApiError } from "@/lib/api";
import { getProfile, type Profile } from "@/lib/profile";

import {
  clearAccessToken,
  getAccessToken,
  getStudentId,
  SESSION_CHANGE_EVENT,
} from "@/lib/session";

import styles from "./page.module.css";

function subscribe(callback: () => void) {
  window.addEventListener("storage", callback);
  window.addEventListener(SESSION_CHANGE_EVENT, callback);

  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(SESSION_CHANGE_EVENT, callback);
  };
}

export default function ChatPage() {
  const router = useRouter();

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState("");
  const [profile, setProfile] = useState<Profile | null>(null);

  const requestInProgress = useRef(false);
  const activeRequest = useRef<AbortController | null>(null);

  const token = useSyncExternalStore(
    subscribe,
    getAccessToken,
    () => null,
  );

  useEffect(() => {
    if (!getAccessToken()) {
      router.replace("/");
    }
    return () => activeRequest.current?.abort();
  }, [router, token]);

  // Load the student's profile; a student who has not given their name and ID yet is asked first.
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
      .catch(() => {});
  }, [router, token]);

  function handleSignOut() {
    activeRequest.current?.abort();
    clearAccessToken();
    router.replace("/");
  }

  async function handleSend(question: string) {
    const trimmedQuestion = question.trim();

    if (
      !trimmedQuestion ||
      requestInProgress.current ||
      !getAccessToken()
    ) {
      return;
    }

    requestInProgress.current = true;
    setIsSending(true);
    setError("");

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

    function updateAssistant(content: string, sources?: ChatMessage["sources"]) {
      const message: ChatMessage = {
        id: assistantId, role: "assistant", content, sources,
      };
      setMessages((previous) =>
        previous.some((item) => item.id === assistantId)
          ? previous.map((item) => item.id === assistantId ? message : item)
          : [...previous, message],
      );
    }

    try {
      const response = await streamChat(
        "academic",
        trimmedQuestion,
        (text) => {
          draft += text;
          updateAssistant(draft);
        },
        controller.signal,
      );
      updateAssistant(response.answer, response.sources);
    } catch (error) {
      setMessages((previous) => previous.filter((item) => item.id !== assistantId));
      if (controller.signal.aborted) return;
      if (error instanceof ApiError) {
        if (error.status === 401) {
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
      activeRequest.current = null;
      requestInProgress.current = false;
      setIsSending(false);
    }
  }

  if (!token) {
    return null;
  }

  const studentId = getStudentId(token);

  return (
    <div className={styles.layout}>
      <ChatSidebar
        onSignOut={handleSignOut}
        studentId={studentId}
        name={profile?.name ?? null}
        studentNo={profile?.student_no ?? null}
      />

      <main className={styles.main}>
        <header className={styles.header}>
          <div>
            <h1>Ask UniMind</h1>
            <p>Academic Assistant</p>
          </div>

          <button
            type="button"
            className={styles.mobileSignOut}
            onClick={handleSignOut}
          >
            Sign out
          </button>
        </header>

        <section
          className={styles.conversation}
          aria-label="Academic conversation"
        >
          <MessageList
            messages={messages}
            isSending={isSending}
            studentId={studentId}
          />

          <div className={styles.composerArea}>
            {error && (
              <p className={styles.error} role="alert">
                {error}
              </p>
            )}

            <ChatInput
              onSend={handleSend}
              disabled={isSending}
            />
          </div>
        </section>
      </main>
    </div>
  );
}
