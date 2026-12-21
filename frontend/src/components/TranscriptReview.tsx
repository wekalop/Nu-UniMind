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

type ReportDraft = {
  report: TranscriptPreview;
  selected: string[];
  saved: boolean;
};

export default function TranscriptReview({
  program, version, courses, grades, onBack, onDone, onUseSample,
}: Props) {
  const [drafts, setDrafts] = useState<ReportDraft[]>([]);
  const [activeTerm, setActiveTerm] = useState("");
  const [catalog, setCatalog] = useState(courses);
  const [curriculum, setCurriculum] = useState(version);
  const [uploadIssues, setUploadIssues] = useState<string[]>([]);
  const [progress, setProgress] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [savingSample, setSavingSample] = useState(false);
  const [error, setError] = useState("");

  const draft = drafts.find(item => item.report.term === activeTerm);
  const report = draft?.report;
  const selected = draft?.selected ?? [];
  const savedCount = drafts.filter(item => item.saved).length;
  const locked = busy || !!draft?.saved;

  function updateDraft(changes: Partial<ReportDraft>) {
    setDrafts(current =>
      current.map(item => item.report.term === activeTerm ? { ...item, ...changes } : item),
    );
  }

  async function upload(files: File[]) {
    setError("");
    setUploadIssues([]);
    setNotice("");
    setBusy(true);
    const issues: string[] = [];
    const added: ReportDraft[] = [];
    const existingTerms = new Set(drafts.map(item => item.report.term));
    let loadedVersion = curriculum;
    try {
      for (const [index, file] of files.entries()) {
        setProgress(`Reading PDF ${index + 1} of ${files.length}…`);
        if (!file.name.toLowerCase().endsWith(".pdf") || file.size > 5 * 1024 * 1024 || !file.size) {
          issues.push(`${file.name} · Choose a non-empty PDF up to 5 MB.`);
          continue;
        }
        try {
          const preview = await previewTranscript(file, program.id, loadedVersion);
          if (existingTerms.has(preview.term)) {
            issues.push(`${file.name} · A report for ${preview.term} is already in this list.`);
            continue;
          }
          if (preview.curriculum_version !== loadedVersion) {
            setCatalog(await listCourses(program.id, preview.curriculum_version));
            setCurriculum(preview.curriculum_version);
            loadedVersion = preview.curriculum_version;
          }
          existingTerms.add(preview.term);
          added.push({
            report: preview,
            selected: preview.courses.map(row =>
              preview.unmatched_codes.includes(row.code) ? "" : row.code,
            ),
            saved: false,
          });
        } catch (e) {
          const message = e instanceof ApiError ? e.message : "Could not read this PDF. Try again.";
          issues.push(`${file.name} · ${message}`);
        }
      }
      setDrafts(current => [...current, ...added]);
      if (added.length) setActiveTerm(added[0].report.term);
      setUploadIssues(issues);
    } finally {
      setProgress("");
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
    if (!report || locked || missing || duplicate || !selected.length) return;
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
      updateDraft({ saved: true });
      setNotice(`${report.term} saved.`);
      const next = drafts.find(item => !item.saved && item.report.term !== report.term);
      setActiveTerm(next?.report.term ?? "");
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
        <h2>{report ? `Review ${report.term}` : "Upload transcripts"}</h2>
        <p>{program.name}</p>
      </header>
      {drafts.length > 0 && (
        <div>
          <label htmlFor="transcript-term">Reports to review · {savedCount} of {drafts.length} saved</label>
          <select id="transcript-term" className={styles.select} disabled={busy || savingSample}
            value={activeTerm} onChange={event => {
              setActiveTerm(event.target.value);
              setError("");
            }}>
            <option value="">Upload more PDFs</option>
            {drafts.map(item => {
              const unmatched = item.selected.filter(code => !code).length;
              const status = item.saved ? "Saved" : unmatched ? `${unmatched} unmatched` : "Ready to review";
              return (
                <option key={item.report.term} value={item.report.term}>
                  {item.report.term} · {status}
                </option>
              );
            })}
          </select>
        </div>
      )}
      {uploadIssues.length > 0 && (
        <ul className={`${form.error} ${styles.uploadIssues}`} role="alert">
          {uploadIssues.map((issue, index) => <li key={index}>{issue}</li>)}
        </ul>
      )}
      {notice && <p className={form.status} role="status">{notice}</p>}
      {!report ? (
        <>
          <p className={form.status}>
            Choose one or more Grades Report PDFs from the university portal. Review each term before saving.
          </p>
          <label className={styles.upload}>
            <svg className={styles.uploadIcon} viewBox="0 0 24 24" fill="none"
              stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"
              aria-hidden="true">
              <path d="M12 16V3m-5 5 5-5 5 5M4 16v4a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-4" />
            </svg>
            <strong className={styles.uploadAction}>
              {progress || "Choose PDF files"}
            </strong>
            <span>PDF only · One term per file · Up to 5 MB each</span>
            <input type="file" multiple accept=".pdf,application/pdf" disabled={busy || savingSample}
              onChange={event => {
                const files = Array.from(event.target.files ?? []);
                event.target.value = "";
                if (files.length) void upload(files);
              }} />
          </label>
          {error && <p role="alert" className={form.error}>{error}</p>}
          {savedCount > 0 && savedCount === drafts.length ? (
            <button type="button" onClick={onDone} disabled={busy}>Continue to chat</button>
          ) : drafts.length === 0 && (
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
            {draft?.saved ? "This report is saved." : missing ? `Choose a catalog match for ${missing} ${missing === 1 ? "course" : "courses"}, or remove the row.` : "Check the courses and grades before saving."}
            {" "}GPA and credit totals stay as printed on the report.
          </p>
          <div className={styles.courseList}>
            {report.courses.map((row, i) => (
              <div key={i} className={styles.reviewRow}>
                <div className={styles.rowTitle}>
                  <strong>{row.code} · {row.credits} cr</strong>
                  <button type="button" className={register.textButton} disabled={locked}
                    aria-label={`Remove ${row.code}`} onClick={() => {
                      updateDraft({
                        report: { ...report, courses: report.courses.filter((_, j) => j !== i) },
                        selected: selected.filter((_, j) => j !== i),
                      });
                      setError("");
                    }}>Remove</button>
                </div>
                <p>{row.title}</p>
                <div className={styles.reviewFields}>
                  <label>Catalog course
                    <select className={styles.select} disabled={locked} value={selected[i]}
                      aria-label={`Catalog match for ${row.code}`}
                      aria-invalid={!selected[i] || selected.indexOf(selected[i]) !== i}
                      onChange={e => updateDraft({ selected: selected.map((code, j) => i === j ? e.target.value : code) })}>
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
                    <select className={styles.select} value={row.grade ?? ""} disabled={locked}
                      aria-label={`Grade for ${row.code}`}
                      onChange={e => {
                        const grade = (e.target.value || null) as Lecture["grade"];
                        updateDraft({ report: { ...report, courses: report.courses.map((r, j) => i === j ? { ...r, grade } : r) } });
                      }}>
                      <option value="">Pending</option>
                      {[...grades, "W", "I", "IP"].map(g => <option key={g}>{g}</option>)}
                    </select>
                  </label>
                </div>
                {!selected[i] && report.suggestions[row.code]?.map(item => (
                  <button type="button" key={item.code} disabled={locked} className={styles.suggestion}
                    onClick={() => updateDraft({ selected: selected.map((code, j) => i === j ? item.code : code) })}>
                    Use {item.code} · {item.title}
                  </button>
                ))}
              </div>
            ))}
          </div>
          {duplicate && <p role="alert" className={form.error}>Each course can appear only once per term.</p>}
          {!selected.length && <p className={form.status}>Remove this report and upload its PDF again to restore the courses.</p>}
          {error && <p role="alert" className={form.error}>{error}</p>}
          {!draft?.saved && (
            <>
              <button type="button" disabled={locked || !!missing || duplicate || !selected.length} onClick={save}>
                {busy ? "Saving…" : `Confirm and save ${report.term}`}
              </button>
              <button type="button" className={register.textButton} disabled={locked}
                onClick={() => {
                  setDrafts(current => current.filter(item => item.report.term !== activeTerm));
                  setActiveTerm("");
                  setError("");
                }}>
                Remove this report
              </button>
            </>
          )}
        </>
      )}
      {(savedCount === 0 || savedCount < drafts.length || report) && (
        <button type="button" className={register.textButton} onClick={onDone}
          disabled={busy || savingSample}>
          {savedCount > 0 && savedCount === drafts.length ? "Continue to chat" : "Skip for now"}
        </button>
      )}
    </section>
  );
}
