"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import AssistantSwitch from "@/features/chat/AssistantSwitch";
import ChatInput from "@/features/chat/ChatInput";
import ChatSidebar from "@/features/chat/ChatSidebar";
import type { ChatMode } from "@/lib/chat";
import { savePendingQuestion } from "@/lib/pendingQuestion";
import { getStudentId } from "@/lib/session";
import { useStudent } from "@/lib/useStudent";
import AcademicsCard from "./AcademicsCard";
import styles from "./home.module.css";

const PROCEDURE_QUESTIONS = [
  "How do I request a transcript?",
  "How do I withdraw from a course?",
  "How do I get an enrollment letter?",
];

// /home: a question box, the student's progress, and university procedures.
export default function HomeDashboard() {
  const router = useRouter();
  const { token, profile, signOut } = useStudent();
  const [mode, setMode] = useState<ChatMode>("academic");

  // Open the chat, which sends the question to the chosen assistant.
  function ask(question: string, askMode: ChatMode) {
    savePendingQuestion({ mode: askMode, question });
    router.push("/chat");
  }

  if (!token) return null;

  return (
    <div className={styles.layout}>
      <ChatSidebar
        current="home"
        onSignOut={signOut}
        studentId={getStudentId(token)}
        name={profile?.name ?? null}
        studentNo={profile?.student_no ?? null}
      />

      <main className={styles.main}>
        <header className={styles.header}>
          <h1>{profile?.name ? `Hello, ${profile.name.trim().split(/\s+/)[0]}` : "Hello"}</h1>
          {profile?.program && (
            <p>
              {profile.program} · {profile.curriculum_version} curriculum
              {profile.record_source === "sample" && " · Sample record"}
            </p>
          )}
          <button type="button" className={styles.mobileSignOut} onClick={signOut}>
            Sign out
          </button>
        </header>

        <section className={styles.ask} aria-labelledby="ask-heading">
          <h2 id="ask-heading">What do you want to know?</h2>
          <AssistantSwitch mode={mode} onChange={setMode} />
          <ChatInput onSend={(question) => ask(question, mode)} placeholder="Ask a question..." />
        </section>

        <div className={styles.cards}>
          <AcademicsCard />

          <section className={styles.card} aria-labelledby="procedures-heading">
            <h2 id="procedures-heading">University Procedures</h2>
            <p>Find the steps, fees and links for a request, or ask the Docs Assistant:</p>
            <ul className={styles.questions}>
              {PROCEDURE_QUESTIONS.map((question) => (
                <li key={question}>
                  <button type="button" onClick={() => ask(question, "docs")}>
                    {question}
                  </button>
                </li>
              ))}
            </ul>
            <Link href="/procedures" className={styles.cardLink}>
              Browse all services
            </Link>
          </section>
        </div>

        <Link href="/chat" className={styles.chatLink}>
          Open my chats
        </Link>
      </main>
    </div>
  );
}
