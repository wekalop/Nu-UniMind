"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { getProcedures, type Procedure } from "@/lib/procedures";
import { getAccessToken } from "@/lib/session";
import ProceduresShell from "./ProceduresShell";
import styles from "./procedures.module.css";

// Whether a service's title or one of its other names contains the search text.
function matches(service: Procedure, search: string): boolean {
  const text = search.trim().toLowerCase();
  return [service.title, ...service.aliases].some((name) => name.toLowerCase().includes(text));
}

// /procedures: every service, grouped by category, with a search box.
export default function CatalogPage() {
  const [services, setServices] = useState<Procedure[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [search, setSearch] = useState("");

  useEffect(() => {
    if (!getAccessToken()) return;
    let cancelled = false;
    getProcedures()
      .then((loaded) => !cancelled && setServices(loaded))
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [attempt]);

  const found = services?.filter((service) => matches(service, search)) ?? [];
  const categories = [...new Set(found.map((service) => service.category))].sort();

  return (
    <ProceduresShell
      title="University Procedures"
      subtitle="Steps, fees and official links for university requests."
      back={{ href: "/home", label: "Home" }}
    >
      {failed && (
        <div className={styles.errorBox} role="alert">
          <p>Unable to load the services. Please try again.</p>
          <button
            type="button"
            onClick={() => {
              setFailed(false);
              setAttempt((n) => n + 1);
            }}
          >
            Try again
          </button>
        </div>
      )}

      {!services && !failed && (
        <p className={styles.muted} role="status">
          Loading services…
        </p>
      )}

      {services && (
        <>
          <input
            type="search"
            className={styles.search}
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search services, for example transcript"
            aria-label="Search services"
          />

          {!found.length && (
            <p className={styles.muted} role="status">
              No service matches your search. Try another word, or{" "}
              <Link href="/chat">ask UniMind</Link>.
            </p>
          )}

          {categories.map((category) => (
            <section key={category} className={styles.category}>
              <h2>{category}</h2>
              <ul>
                {found
                  .filter((service) => service.category === category)
                  .map((service) => (
                    <li key={service.slug}>
                      <Link href={`/procedures/${service.slug}`} className={styles.service}>
                        <strong>{service.title}</strong>
                        <span dir="auto">{service.aliases.join(", ")}</span>
                      </Link>
                    </li>
                  ))}
              </ul>
            </section>
          ))}
        </>
      )}
    </ProceduresShell>
  );
}
