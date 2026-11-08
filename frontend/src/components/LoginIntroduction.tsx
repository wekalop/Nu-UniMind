import styles from "./LoginIntroduction.module.css";

const features = [
  {
    text: "Check which courses you can take, and why",
    icon: "m5 12 4 4L19 6",
  },
  {
    text: "See what you still need to graduate",
    icon: "m2 9 10-5 10 5-10 5L2 9Zm4 2v6l6 3 6-3v-6M22 9v7",
  },
  {
    text: "Compare plans before you drop or postpone a course",
    icon: "M6 3v12m0 0a3 3 0 1 0 0 6 3 3 0 0 0 0-6Zm0 0c0-6 12-3 12-9m0 0-3 3m3-3 3 3",
  },
  {
    text: "Find the steps for any document request",
    icon: "M14 2H5v20h14V7l-5-5Zm0 0v6h5",
  },
];

export default function LoginIntroduction() {
  return (
    <div className={styles.introduction}>
      <div>
        <h1 className={styles.title}>
          Clear answers about your studies and university services.
        </h1>

        <p className={styles.description}>
          Ask in your own words. UniMind checks the bylaws, your record
          and the official guides, then tells you what applies and
          what to do next.
        </p>
      </div>

      <ul className={styles.features}>
        {features.map((feature) => (
          <li key={feature.text}>
            <span className={styles.icon} aria-hidden="true">
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.5"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d={feature.icon} />
              </svg>
            </span>
            <span>{feature.text}</span>
          </li>
        ))}
      </ul>

      <aside
        className={styles.example}
        aria-label="Example UniMind answer"
      >
        <p className={styles.question}>
          &ldquo;Can I take Machine Learning next semester?&rdquo;
        </p>

        <p className={styles.answer}>
          <span className={styles.badge}>Conditional</span>
          <strong>Yes, if you pass MATH 251 this term.</strong>
        </p>

        <p className={styles.source}>
          Source: Academic Bylaws, Article 14 · 2023 curriculum
        </p>
      </aside>
    </div>
  );
}
