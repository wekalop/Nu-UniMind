import Link from "next/link";

import Icon from "@/components/Icon";
import CardHeading from "./CardHeading";
import styles from "./home.module.css";

// Three services students often need; the details come from their guides in data/sources/procedures.
const SERVICES = [
  {
    slug: "transcript-request",
    title: "Official transcript",
    detail: "Registrar Office · Documents Portal",
  },
  {
    slug: "enrollment-letter",
    title: "Enrollment letter",
    detail: "Registrar Office · Documents Portal",
  },
  {
    slug: "course-withdrawal-request",
    title: "Course withdrawal request",
    detail: "Online form · decision by email",
  },
];

// Shortcuts to common services, and the full catalog.
export default function ProceduresCard() {
  return (
    <section className={styles.card} aria-labelledby="procedures-heading">
      <CardHeading
        id="procedures-heading"
        icon="document"
        title="University Procedures"
        subtitle="Documents, requests and where to submit them"
      />

      <h3 className={styles.eyebrow}>Common requests</h3>
      <ul className={styles.services}>
        {SERVICES.map((service) => (
          <li key={service.slug}>
            <Link href={`/procedures/${service.slug}`}>
              <span>
                <strong>{service.title}</strong>
                <small>{service.detail}</small>
              </span>
              <Icon name="chevron" />
            </Link>
          </li>
        ))}
      </ul>

      <div className={styles.actions}>
        <Link href="/procedures" className={styles.secondary}>
          Browse all services
        </Link>
      </div>
    </section>
  );
}
