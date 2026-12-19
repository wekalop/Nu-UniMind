"use client";

import { useState } from "react";
import { ApiError } from "@/lib/api";
import { listCourses, type Course, type Program } from "@/lib/catalog";
import { confirmTranscript, previewTranscript, type TranscriptPreview } from "@/lib/record";
import form from "./LoginForm.module.css";
import register from "./RegisterForm.module.css";
import styles from "./OnboardingForm.module.css";

type Props = {
  program: Program;
  version: string;
  courses: Course[];
  grades: string[];
  onBack: () => void;
  onDone: () => void;
  onUseSample: () => Promise<void>;
};

type Lecture = TranscriptPreview["courses"][number];

export default function TranscriptReview({
  program, version, courses, grades, onBack, onDone, onUseSample,
}: Props) {
  const [report, setReport] = useState<TranscriptPreview | null>(null);
  const [catalog, setCatalog] = useState(courses);
  const [curriculum, setCurriculum] = useState(version);
  const [selected, setSelected] = useState<string[]>([]);
  const [saved, setSaved] = useState("");
  const [busy, setBusy] = useState(false);
  const [savingSample, setSavingSample] = useState(false);
  const [error, setError] = useState("");

  async function upload(file: File) {
    setError("");
    if (!file.name.toLowerCase().endsWith(".pdf") || file.size > 5 * 1024 * 1024 || !file.size) {
      setError("Choose a non-empty PDF up to 5 MB.");
      return;
    }
    setBusy(true);
    try {
      const preview = await previewTranscript(file, program.id, curriculum);
      if (preview.curriculum_version !== curriculum) {
        setCatalog(await listCourses(program.id, preview.curriculum_version));
        setCurriculum(preview.curriculum_version);
      }
      setSelected(preview.courses.map(row => preview.unmatched_codes.includes(row.code) ? "" : row.code));
      setReport(preview);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Unable to load the report. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  const missing = selected.filter(code => !code).length;
  const duplicate = new Set(selected.filter(Boolean)).size < selected.length - missing;
  const humanities = catalog.filter(course => /^HUMA\b/i.test(course.code));
  const otherCourses = catalog.filter(course => !/^HUMA\b/i.test(course.code));

  async function useSample() {
    setSavingSample(true);
    setError("");
    try {
      await onUseSample();
      onDone();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not load the sample record.");
    } finally {
      setSavingSample(false);
    }
  }

  async function save() {
    if (!report || busy || missing || duplicate || !selected.length) return;
    setBusy(true);
    setError("");
    try {
      const { term, term_gpa, overall_gpa, attempted_credits, earned_credits } = report;
      const reviewed = report.courses.map((row, i) => {
        const code = selected[i];
        const suggested = report.suggestions[row.code]?.some(item => item.code === code);
        return suggested ? { ...row, confirmed_code: code } : { ...row, code };
      });
      await confirmTranscript(
        { term, term_gpa, overall_gpa, attempted_credits, earned_credits, courses: reviewed },
        report.curriculum_id,
      );
      setSaved(report.term);
      setReport(null);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not save your grades. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className={form.form} aria-busy={busy || savingSample}>
      <p className={register.stepLabel}>Academic record · {curriculum} curriculum</p>
      <header className={form.heading}>
        <h2>{report ? `Review ${report.term}` : saved ? `${saved} saved` : "Upload a transcript"}</h2>
        <p>{program.name}</p>
      </header>
      {!report ? (
        <>
          <p className={form.status}>
            {saved ? "Add another term or continue to chat." : "Choose one term’s Grades Report from the university portal. You’ll review the course grades before saving."}
          </p>
          <label className={styles.upload}>
            <svg className={styles.uploadIcon} viewBox="0 0 24 24" fill="none"
              stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"
              aria-hidden="true">
              <path d="M12 16V3m-5 5 5-5 5 5M4 16v4a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-4" />
            </svg>
            <strong className={styles.uploadAction}>
              {busy ? "Reading report…" : saved ? "Upload another term" : "Choose a PDF"}
            </strong>
            <span>PDF only · One term per file · Up to 5 MB</span>
            <input type="file" accept=".pdf,application/pdf" disabled={busy || savingSample}
              onChange={event => {
                const file = event.target.files?.[0];
                event.target.value = "";
                if (file) void upload(file);
              }} />
          </label>
          {error && <p role="alert" className={form.error}>{error}</p>}
          {saved ? (
            <button type="button" onClick={onDone} disabled={busy}>Continue to chat</button>
          ) : (
            <div className={register.secondaryActions}>
              <button type="button" className={register.textButton} onClick={onBack}
                disabled={busy || savingSample}>
                Back to curriculum
              </button>
              <button type="button" className={register.textButton} onClick={useSample}
                disabled={busy || savingSample}>
                {savingSample ? "Loading sample…" : "Use a sample record"}
              </button>
            </div>
          )}
        </>
      ) : (
        <>
          <dl className={styles.totals}>
            <div><dt>Term GPA</dt><dd>{report.term_gpa.toFixed(2)}</dd></div>
            <div><dt>Overall GPA</dt><dd>{report.overall_gpa.toFixed(2)}</dd></div>
            <div><dt>Credits earned</dt><dd>{report.earned_credits} / {report.attempted_credits}</dd></div>
          </dl>
          <p className={form.status} aria-live="polite">
            {missing ? `Choose a catalog match for ${missing} ${missing === 1 ? "course" : "courses"}, or remove the row.` : "Check the courses and grades before saving."}
            {" "}GPA and credit totals stay as printed on the report.
          </p>
          <div className={styles.courseList}>
            {report.courses.map((row, i) => (
              <div key={i} className={styles.reviewRow}>
                <div className={styles.rowTitle}>
                  <strong>{row.code} · {row.credits} cr</strong>
                  <button type="button" className={register.textButton} disabled={busy}
                    aria-label={`Remove ${row.code}`} onClick={() => {
                      setReport({ ...report, courses: report.courses.filter((_, j) => j !== i) });
                      setSelected(selected.filter((_, j) => j !== i));
                      setError("");
                    }}>Remove</button>
                </div>
                <p>{row.title}</p>
                <div className={styles.reviewFields}>
                  <label>Catalog course
                    <select className={styles.select} disabled={busy} value={selected[i]}
                      aria-label={`Catalog match for ${row.code}`}
                      aria-invalid={!selected[i] || selected.indexOf(selected[i]) !== i}
                      onChange={e => setSelected(selected.map((code, j) => i === j ? e.target.value : code))}>
                      <option value="">Choose a match</option>
                      {humanities.length > 0 && (
                        <optgroup label="Humanities & Arts electives">
                          {humanities.map(c => (
                            <option key={c.code} value={c.code}>{c.code} · {c.title}</option>
                          ))}
                        </optgroup>
                      )}
                      <optgroup label="Other courses">
                        {otherCourses.map(c => (
                          <option key={c.code} value={c.code}>{c.code} · {c.title}</option>
                        ))}
                      </optgroup>
                    </select>
                  </label>
                  <label>Grade
                    <select className={styles.select} value={row.grade ?? ""} disabled={busy}
                      aria-label={`Grade for ${row.code}`}
                      onChange={e => {
                        const grade = (e.target.value || null) as Lecture["grade"];
                        setReport({ ...report, courses: report.courses.map((r, j) => i === j ? { ...r, grade } : r) });
                      }}>
                      <option value="">Pending</option>
                      {[...grades, "W", "I", "IP"].map(g => <option key={g}>{g}</option>)}
                    </select>
                  </label>
                </div>
                {!selected[i] && report.suggestions[row.code]?.map(item => (
                  <button type="button" key={item.code} disabled={busy} className={styles.suggestion}
                    onClick={() => setSelected(selected.map((code, j) => i === j ? item.code : code))}>
                    Use {item.code} · {item.title}
                  </button>
                ))}
              </div>
            ))}
          </div>
          {duplicate && <p role="alert" className={form.error}>Each course can appear only once per term.</p>}
          {!selected.length && <p className={form.status}>No courses left. Choose the PDF again to restart.</p>}
          {error && <p role="alert" className={form.error}>{error}</p>}
          <button type="button" disabled={busy || !!missing || duplicate || !selected.length} onClick={save}>
            {busy ? "Saving…" : `Confirm and save (${selected.length})`}
          </button>
          <button type="button" className={register.textButton} disabled={busy}
            onClick={() => { setReport(null); setError(""); }}>
            Choose a different PDF
          </button>
        </>
      )}
      {(!saved || report) && (
        <button type="button" className={register.textButton} onClick={onDone}
          disabled={busy || savingSample}>
          Skip for now
        </button>
      )}
    </section>
  );
}
