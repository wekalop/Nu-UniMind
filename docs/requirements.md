# UniMind: Software Requirements Specification

This document says what UniMind must do (functional requirements) and how well it must do it
(non-functional requirements). The stories and sub-tasks behind it are in
[user-stories.md](user-stories.md), the design is in [architecture.md](architecture.md) and
[diagrams.md](diagrams.md), and the API contract is [openapi.json](openapi.json).

## 1. Introduction

### 1.1 Purpose

UniMind is a web assistant for Nile University students. It answers academic questions from the
bylaws that apply to the student and from their own record, and it explains how to request
university services from the official procedure guides. Bylaw and procedure facts are shown with
their sources.

### 1.2 Users

| User | What they do |
|---|---|
| Student | Registers, builds a record, asks both assistants, follows their degree progress |
| Administrator | Lists, adds and deletes student accounts |
| Source maintainer | Adds and updates bylaws and procedure guides with scripts |

### 1.3 Scope

**Covered now:** the Faculty of Information Technology and Computer Science.

| Program | Curriculum versions |
|---|---|
| BSc Artificial Intelligence | 2019, 22-23 |
| BSc Biomedical Informatics | 2018, 22-23 |
| BSc Computer Science | 2017, 22-23 |

There are also 14 procedure guides.

**Out of scope:** direct access to the university's own systems, submitting requests for the
student, and advisor or staff dashboards.

### 1.4 Definitions

| Term | Meaning |
|---|---|
| Record | The student's program, curriculum version, courses, terms and grades |
| Sample record | A made-up record for trying the app, always labelled "Sample record" |
| Bylaws | The official academic rules and curriculum of a program |
| Curriculum version | The edition of the bylaws that applies to a student |
| Vector DB | The searchable store of bylaw and procedure passages |
| LLM | The language model that writes the answer |

### 1.5 Priority and status

Priority: **Must** (the product does not work without it), **Should** (important), **Could**
(useful extra).

Status:

- **Done:** built, and covered by an automated test or checked in the running app.
- **Partly:** some of it is missing. The notes say what.
- **Planned:** not built or not measured yet.
- **Descoped:** left out of this release on purpose.

## 2. Functional requirements

### 2.1 Accounts

| ID | Requirement | Priority | Status |
|---|---|---|---|
| FR-01 | A student registers with their university username. The system emails a 6-digit code to `<username>@nu.edu.eg`. | Must | Done |
| FR-02 | A code expires after 10 minutes, allows 5 wrong tries, and can be sent again after 60 seconds. | Must | Done |
| FR-03 | A password can be set only after the correct code. It needs at least 8 characters with an uppercase letter, a number and a special character. | Must | Done |
| FR-04 | A student signs in with their university email and password. A wrong email and a wrong password show the same message. | Must | Done |
| FR-05 | A student resets a forgotten password with an emailed code. | Must | Done |
| FR-06 | A student can sign out. | Must | Done |

### 2.2 Profile and academic record

| ID | Requirement | Priority | Status |
|---|---|---|---|
| FR-07 | A student saves their name and university ID number. | Must | Done |
| FR-08 | A student chooses a faculty, then one of its majors, then courses of the matching curriculum version. Credit hours come from the catalog. | Must | Done |
| FR-09 | A student enters each course with its term, status and grade. Courses outside the catalog and duplicates in one term are refused. | Must | Done |
| FR-10 | A student can use a sample record instead, or skip this step. | Should | Done |
| FR-11 | A student uploads a grades report PDF of up to 5 MB. The system shows the courses it found, and saves them only after the student confirms them. | Should | Done |
| FR-12 | A student with their own record is reminded to upload a new grades report when one is due. | Could | Done |
| FR-13 | A student edits their courses after onboarding from an "Edit my record" page. | Should | Descoped (KAN-55) |

### 2.3 Assistants

| ID | Requirement | Priority | Status |
|---|---|---|---|
| FR-14 | A student chooses the Academic Assistant or the Docs Assistant, and can switch at any time. | Must | Done |
| FR-15 | The Academic Assistant answers rule questions from the bylaws of the student's own program and curriculum version. | Must | Done |
| FR-16 | The Academic Assistant answers questions about the student's GPA, credits, courses and remaining requirements from their record, with the same figures as My Academics. | Must | Done |
| FR-17 | The Docs Assistant answers from the procedure guides only, and never receives the student's record. | Must | Done |
| FR-18 | Facts from the bylaws and guides are cited, and each source shows its title, page and version. | Must | Done |
| FR-19 | When the sources and the record do not hold the answer, the assistant says so instead of guessing. | Must | Partly |
| FR-20 | A question about a decision, such as "Can I take this course?", gets a verdict with the conditions that are met, pending or missing. | Should | Done |
| FR-21 | The answer appears as it is written, and may suggest follow-up questions. | Should | Done |
| FR-22 | A follow-up question is understood from the recent messages of the same conversation. | Should | Done |
| FR-23 | If an answer fails, the student sees a clear message and can try again. | Must | Done |
| FR-24 | The system chooses the right assistant by itself. | Could | Descoped (KAN-61) |
| FR-25 | A student reports a problem with an answer. | Could | Descoped (KAN-60) |

FR-19 is Partly because the rule is in place, but how often the assistant follows it has not been
measured. See NFR-14.

### 2.4 Conversation history

| ID | Requirement | Priority | Status |
|---|---|---|---|
| FR-26 | Every answered question is saved with its answer and sources, under a short title. | Must | Done |
| FR-27 | A student lists and opens their past conversations. | Must | Done |
| FR-28 | A student renames or deletes a conversation. | Should | Done |

### 2.5 Home, My Academics and University Procedures

| ID | Requirement | Priority | Status |
|---|---|---|---|
| FR-29 | Home shows a question box, degree progress, GPA, the next step and common services. | Should | Done |
| FR-30 | The graduation audit shows each requirement group as complete, in progress or remaining, with its courses and credits. | Must | Done |
| FR-31 | The system calculates the cumulative GPA. When a course is repeated, only the latest attempt counts. Pass and withdrawn courses are left out. | Must | Done |
| FR-32 | The system estimates a term-by-term plan for the remaining courses that respects prerequisites and the credit limit of each term. | Should | Partly |
| FR-33 | A student tries a change to the plan, such as postponing a course, and sees its effect on graduation. | Could | Partly |
| FR-34 | A student browses and searches the university services, in English or Arabic, and opens a page with steps, fees and official links when the guide has them. | Should | Done |

- **FR-32:** the plan can place Senior Project I very early in the degree. Its conditions still need
  to be checked against the bylaws.
- **FR-33:** the API supports it, but the page is removed from the app for now.

### 2.6 Administration and content

| ID | Requirement | Priority | Status |
|---|---|---|---|
| FR-35 | An administrator signs in with a separate account, and no student can open the admin pages. | Must | Done |
| FR-36 | An administrator lists, adds and deletes student accounts. Deleting an account also deletes its record and conversations. | Should | Done |
| FR-37 | A maintainer adds or updates a bylaw or guide with a repeatable script, without losing the older bylaw versions. | Must | Done |

## 3. Non-functional requirements

"How it is checked" names the test, setting or measurement behind the status.

### 3.1 Security and privacy

| ID | Requirement | How it is checked | Status |
|---|---|---|---|
| NFR-01 | Passwords are stored only as bcrypt hashes, and emailed codes only as keyed hashes. | `tests/auth` | Done |
| NFR-02 | Every endpoint that returns student data needs a valid sign-in token. Tokens expire after 60 minutes by default. | `tests/auth/test_dependencies.py` | Done |
| NFR-03 | The student's identity comes only from the token, so a student can never read another student's data. | `tests/auth/test_own_record.py` | Done |
| NFR-04 | The LLM receives the question, recent messages, source passages and, in Academic mode only, the student's program, courses, grades and progress. The app never adds the student's name, ID number or email. | `tests/assistant` | Done |
| NFR-05 | Secrets are kept in environment settings, never in the repository. The API refuses to start on staging or production with the default token secret. | `tests/core/test_config.py` | Done |
| NFR-06 | Repeated requests are limited, including sign-in attempts. | Only emailed codes are limited now | Descoped (KAN-22) |
| NFR-07 | All traffic to the live site uses HTTPS. | Checked on the live site: valid certificate, `http` links switch to `https` | Done |

### 3.2 Performance and capacity

These are targets. None of them has been measured under load yet.

| ID | Requirement | How it is checked | Status |
|---|---|---|---|
| NFR-08 | The first words of an answer appear within 5 seconds for 90% of questions. | Time 50 questions on the live site | Planned |
| NFR-09 | Pages and API calls that do not use the LLM respond within 1 second for 95% of requests. | Request times in the API log | Planned |
| NFR-10 | The system serves 20 students at the same time without failed answers. | Load test | Planned |

NFR-10 needs a paid LLM plan. The current free plan allows 15 LLM requests a minute, and each
question uses 2 or 3 of them.

### 3.3 Reliability and accuracy

| ID | Requirement | How it is checked | Status |
|---|---|---|---|
| NFR-11 | When the LLM or document search is down, the student gets a clear message, and the other pages keep working. | `tests/assistant` | Done |
| NFR-12 | A conversation is saved completely or not at all, and a failed save never loses the answer on screen. | `tests/assistant/chat` | Done |
| NFR-13 | The database can be backed up and restored with documented commands. | `backend/scripts/README.md`; restoring has not been tested | Partly |
| NFR-14 | At least 90% of the answers to a fixed set of 20 or more questions are correct and cite the right page. | Question set checked against the bylaws | Planned |

### 3.4 Usability and accessibility

| ID | Requirement | How it is checked | Status |
|---|---|---|---|
| NFR-15 | Every page works on a phone screen 375 pixels wide and on a desktop. | Main pages checked in a browser | Partly |
| NFR-16 | Every page can be used with a keyboard alone. | Not checked on every page | Partly |
| NFR-17 | The assistant answers in the language of the question, Arabic or English. | Checked with sample questions | Done |
| NFR-18 | Error messages say what went wrong and what to do next, without technical details. | Error format in `app/core/errors.py` | Done |

The app's own buttons and labels are in English only.

### 3.5 Maintainability and operation

| ID | Requirement | How it is checked | Status |
|---|---|---|---|
| NFR-19 | Every pull request runs formatting checks, backend tests, type checks and a build. | `.github/workflows/ci.yml` | Done |
| NFR-20 | The frontend and the API share one contract, and a check fails when they stop matching. | `tests/core/test_openapi.py`, `npm run api:check` | Done |
| NFR-21 | The main screens have automated frontend tests. | None exist yet | Planned |
| NFR-22 | Every response carries a request ID that also appears in the logs, so one request can be traced. | `tests/core` | Done |
| NFR-23 | The whole system starts with one Docker Compose command. | `docker compose up -d --build` | Done |
| NFR-24 | The app is deployed live, and a merge to `main` updates it automatically. | `.github/workflows/deploy.yml`, [deployment.md](deployment.md) | Done |

## 4. Constraints and assumptions

- Only people with an `@nu.edu.eg` mailbox can register by themselves.
- The LLM and email delivery are outside services. Answers and codes depend on them.
- Records are entered by the student or read from their grades report. They are not checked with
  the university.
- The GPA, plan and graduation term are guidance. The university's own records are final.
- Scanned grades reports cannot be read. The PDF must contain text.

## 5. Traceability

| Requirements | Story in [user-stories.md](user-stories.md) |
|---|---|
| FR-04, FR-06, FR-14 to FR-25, FR-30 to FR-33 | Login, Auth and Chat Pipeline; Login Screen and Two-Assistant Chat UI |
| FR-01 to FR-03, FR-05, FR-07 to FR-13, FR-29, FR-34 | Registration, Onboarding and Student Record |
| FR-15, FR-17 to FR-19, FR-37, NFR-14 | Vector DB, Retrieval and Catalog Extraction |
| FR-08, FR-09, FR-16, NFR-13 | PostgreSQL Data and Student Records |
| FR-26 to FR-28, NFR-20 | Conversation History and API Client |
| FR-35, FR-36 | No story yet: added during development |
