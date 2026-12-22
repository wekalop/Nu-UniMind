"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import Icon from "@/components/Icon";
import ChatSidebar from "@/features/chat/ChatSidebar";
import type { ChatMode } from "@/lib/chat";
import { savePendingConversation, savePendingQuestion } from "@/lib/pendingQuestion";
import { useStudent } from "@/lib/useStudent";
import AcademicsCard from "./AcademicsCard";
import ProceduresCard from "./ProceduresCard";
import styles from "./home.module.css";

const ASSISTANTS: { mode: ChatMode; label: string; placeholder: string }[] = [
  {
    mode: "academic",
    label: "Academic",
    placeholder: "For example: Can I take Machine Learning next semester?",
  },
  {
    mode: "docs",
    label: "Docs",
    placeholder: "For example: How do I request an official transcript?",
  },
];

const SUGGESTIONS: { question: string; mode: ChatMode }[] = [
  { question: "Can I take Machine Learning next semester?", mode: "academic" },
  { question: "How many elective credits do I need?", mode: "academic" },
  { question: "How many credit hours do I need to graduate?", mode: "academic" },
  { question: "How do I request an official transcript?", mode: "docs" },
];

// Today as "Fall 2026 · 23 December", with the same term months as the study plan.
function today(): string {
  const date = new Date();
  const month = date.getMonth() + 1;
  const season = month <= 5 ? "Spring" : month <= 8 ? "Summer" : "Fall";
  const day = date.toLocaleDateString("en-GB", { day: "numeric", month: "long" });
  return `${season} ${date.getFullYear()} · ${day}`;
}

// /home: a question box, the student's progress, and university procedures.
export default function HomeDashboard() {
  const router = useRouter();
  const { token, profile, signOut } = useStudent();
  const [mode, setMode] = useState<ChatMode>("academic");
  const [question, setQuestion] = useState("");

  // Open the chat, which sends the question to the chosen assistant.
  function ask(text: string, askMode: ChatMode) {
    savePendingQuestion({ mode: askMode, question: text });
    router.push("/chat");
  }

  // Send what the student typed.
  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (question.trim()) ask(question.trim(), mode);
  }

  // Open the chat on a saved conversation.
  function openConversation(conversationId: number) {
    savePendingConversation(conversationId);
    router.push("/chat");
  }

  if (!token) return null;

  const firstName = profile?.name?.trim().split(/\s+/)[0];

  return (
    <div className={styles.layout}>
      <ChatSidebar
        current="home"
        onSignOut={signOut}
        profile={profile}
        onOpenConversation={openConversation}
        recentLimit={4}
      />

      <main className={styles.main}>
        <header className={styles.header}>
          <div>
            <p className={styles.date}>{today()}</p>
            <h1>{firstName ? `Welcome back, ${firstName}` : "Welcome back"}</h1>
          </div>
          {profile?.curriculum_version && (
            <p className={styles.curriculum}>
              Answers use the {profile.curriculum_version} curriculum
            </p>
          )}
          <button type="button" className={styles.mobileSignOut} onClick={signOut}>
            Sign out
          </button>
        </header>

        <section className={styles.ask} aria-labelledby="ask-heading">
          <div className={styles.askHeading}>
            <h2 id="ask-heading">Ask about courses, graduation or university services</h2>
            <div className={styles.assistants} role="group" aria-label="Choose an assistant">
              {ASSISTANTS.map((assistant) => (
                <button
                  key={assistant.mode}
                  type="button"
                  aria-pressed={mode === assistant.mode}
                  onClick={() => setMode(assistant.mode)}
                >
                  {assistant.label}
                </button>
              ))}
            </div>
          </div>

          <form className={styles.askForm} onSubmit={handleSubmit}>
            <input
              type="text"
              aria-label="Your question"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder={ASSISTANTS.find((assistant) => assistant.mode === mode)?.placeholder}
              autoComplete="off"
            />
            <button type="submit">
              Ask <Icon name="arrow" />
            </button>
          </form>

          <ul className={styles.suggestions} aria-label="Suggested questions">
            {SUGGESTIONS.map((suggestion) => (
              <li key={suggestion.question}>
                <button type="button" onClick={() => ask(suggestion.question, suggestion.mode)}>
                  {suggestion.question}
                </button>
              </li>
            ))}
            <li>
              <Link href="/academics/what-if">What if I postpone a course?</Link>
            </li>
          </ul>
        </section>

        <div className={styles.cards}>
          <AcademicsCard />
          <ProceduresCard />
        </div>

        <Link href="/chat" className={styles.chatLink}>
          Open my chats
        </Link>
      </main>
    </div>
  );
}
