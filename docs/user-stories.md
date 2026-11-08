# UniMind: Parent User Stories

These stories cover the whole project. Paste each story into its own GitHub issue, labelled `type:story`, and put it on the project board. Create each sub-task as a sub-issue, labelled `type:task`, and group them into milestones (Foundation, Core flow, Polish and release).

The project is done when every sub-task in every story is done. Together they build the whole product in the UI design.

**Flow all stories share:**
1. The student registers with their university username (for example `h.medhat2446`). UniMind emails a verification code to `h.medhat2446@nu.edu.eg`, the student enters it and sets a password, and is signed in.
2. The student builds their academic record: faculty, then a major in that faculty and its curriculum version, then the courses they took with term and grade. Credit hours come from the catalog. They can also use a sample record, or skip if they only need procedures.
3. The student picks the Academic Assistant or the Docs Assistant (switch any time), or lets UniMind choose, and every question goes to `POST /chat {token, mode, question}` and one RAG pipeline.
   - **Docs mode:** search the Vector DB for procedure documents, send the chunks to the LLM.
   - **Academic mode:** read the student's record from PostgreSQL, use it to search the Vector DB for the applicable bylaws, send the question, the record and the bylaw chunks to the LLM.
   - **Auto mode:** UniMind picks the sources itself, and one answer can use both.
4. The student also uses the Home dashboard, My Academics (graduation audit, what-if plans), University Procedures pages and conversation history.

**Ownership rules**
- Farha owns everything about the Vector DB (setup, ingestion, embeddings, chunking, search, filters) and extracting structured data from the source documents.
- Hassan owns registration and auth: verification codes, email sending, password hashing, JWT, token verification, own-record rule, plus the catalog and record endpoints and the registration and onboarding screens. Marwa provides the student, credential and catalog tables.

---

# Login, Auth and Chat Pipeline

**Owner:** Hassan · **Labels:** `type:story` `area:auth` `area:assistant` · **Reviewer:** Farha

As a developer, I need to implement **secure login and the chat pipeline** for UniMind that allows a student to sign in, and then ask a question in Academic or Docs mode and receive a clear answer with sources.

The feature will be developed incrementally. First, UniMind will expose a published API contract with mock answers so the frontend can start right away. Then it will add login and token verification. After that, it will protect `POST /chat`, add mode routing and the LLM client, connect the student record and Vector DB search, stream the answer and save each message. Then it will refuse to guess when nothing relevant is found, and be hardened for release. Finally, automatic mode routing, the graduation audit engine and the what-if planner complete it.

The final flow should be:

```
Student signs in (email + password)
        ↓
POST /auth/login → JWT
        ↓
POST /chat {token, mode, question}
        ↓
Verify token, read student id
        ↓
RAG Pipeline
        ↓
┌───────────────────────────────┐
↓                               ↓
Academic mode                   Docs mode
(student record → bylaw search) (procedure search)
↓                               ↓
└───────────────────────────────┘
        ↓
LLM answers from the retrieved context only
        ↓
Answer + sources, saved and streamed
```

**Sub-tasks**

1. Repo setup: FastAPI project skeleton, folders, `.env` settings, CI that runs the tests.
2. API contract: OpenAPI for `/auth/login` and `/chat`, with mock responses, shared with Omar and Abdalla.
3. `POST /auth/login`: check the email and the password hash, return a JWT.
4. Token verification dependency: reject missing, invalid and expired tokens, and read the student id from the token.
5. Own-record rule: every student-data endpoint uses the token's student id, with an automated test that proves another student's data is unreachable.
6. `POST /chat` skeleton: protected by the token, validates `{mode, question}`, returns the mock answer.
7. RAG pipeline with mode routing: academic reads the student record first, docs does not. Calls `getStudentData` (Marwa) and `VectorStore.search` (Farha).
8. LLM client and prompt builder: the prompt contains only the question, the student record and the retrieved chunks, and the answer carries its sources.
9. Streaming and saving: stream the answer to the client, save the question and the answer to the conversation.
10. Hardening: no-result handling ("not found in the sources"), tests for both modes and invalid tokens, error format, logging and rate limiting.
11. Automatic mode: `mode: "auto"` picks Academic, Docs or both for each question, and one answer combines both sources with separate sections. Measured on a routing test set.
12. Graduation audit engine: from the student record and the curriculum rules, compute each requirement group (complete, in progress, remaining, unresolved), credits and GPA, each tied to its source.
13. What-if planner: apply a change (postpone, drop, add a summer term) to the plan and show the term-by-term result and the graduation term, without changing the saved record.

**Acceptance Criteria**

- Students sign in and receive a token, wrong credentials return a clear error, and invalid or expired tokens are rejected on every protected endpoint.
- The student id always comes from the token, never from the request body.
- A student can never read another student's record, and an automated test proves it.
- The mode decides the path: academic reads the student record first, docs does not.
- The LLM receives only the question, the student record (academic mode) and the retrieved chunks.
- Every answer returns its sources, and when nothing relevant is found the assistant says so instead of guessing.
- The answer streams to the client, and the question and answer are saved to the conversation.
- The API contract with mock responses is available early, so the frontend is never blocked.
- Failures return a clear error format and are logged, and the endpoints are rate limited.

---

# Registration, Onboarding and Student Record

**Owner:** Hassan · **Labels:** `type:story` `area:auth` `area:web` `area:db` · **Reviewer:** Farha

As a developer, I need to implement **registration with email verification and onboarding** for UniMind that allows a student to prove they belong to the university with their university email, create a password, and build their own academic record from the faculty, major and course catalog.

The feature will be developed incrementally. First, the backend will send a verification code to `<username>@nu.edu.eg`, check it, and let the student set a password. Then it will store the codes and serve the catalog and the student's record. After that, the registration and onboarding screens will be built on the typed client. Finally, password reset, transcript upload, editing the record, answer feedback and the Home, My Academics and University Procedures pages complete the UI design.

The final flow should be:

```
Student enters username (h.medhat2446)
        ↓
POST /auth/register/request-code → code emailed to h.medhat2446@nu.edu.eg
        ↓
POST /auth/register/verify → registration token
        ↓
POST /auth/register/password → JWT (signed in)
        ↓
Onboarding: GET /catalog/faculties → majors of that faculty → courses of that major and version
        ↓
PUT /me/record (courses with term, grade and status)
        ↓
Chat screen
```

**Sub-tasks**

1. Registration API: `request-code`, `verify` and `password` endpoints. The username allows only letters, digits, `.` and `_`, and the address is always `<username>@nu.edu.eg`. Codes are 6 digits, stored hashed, expire after 10 minutes, allow 5 wrong tries, and can be resent after a cooldown. Setting the password signs the student in.
2. Email sender: send the verification code through an SMTP provider set in `.env`, behind one `EmailSender` interface. In development the code is written to the log instead. Test delivery to `@nu.edu.eg` early.
3. Verification codes table: email, hashed code, expiry, tries and last sent time, with its migration.
4. Catalog endpoints: faculties, the majors of a faculty, and the courses of a major and curriculum version with credit hours, read from the catalog tables Marwa seeds.
5. Record endpoint: save the student's faculty, major, curriculum version and courses (term, grade, status) from onboarding, marked as self-entered, and validated against the catalog.
6. Typed client for the registration, catalog and record endpoints, generated from the contract.
7. Registration screens: username with the fixed `@nu.edu.eg` suffix, the code screen with resend and expiry, the password screen, clear errors for a wrong or expired code, and a "Create an account" link on the sign-in screen.
8. Onboarding screens: faculty, then the majors of that faculty and the curriculum version, then the courses with term, grade and credits, plus "Use a sample record" and "Skip".
9. Password reset: request a code by username, verify it and set a new password, reusing the registration code flow.
10. Edit my record: a profile page to add, change or remove courses each term, saved through the record endpoint.
11. Home dashboard with the question box, My Academics and University Procedures cards. Its degree progress, GPA and next step come from the graduation audit engine (Login, Auth and Chat Pipeline, sub-task 12), so it is built after it.
12. My Academics pages: graduation audit and what-if plans.
13. University Procedures pages: the services catalog and the procedure detail page.
14. Transcript upload screen: upload an unofficial transcript PDF, show the courses Farha's parser found, let the student fix or remove each one, then save them through the record endpoint.
15. Answer feedback: the "Report a problem with this answer" link, an endpoint that saves the report with the question, answer and sources, and a way for the team to review the reports.

**Acceptance Criteria**

- A student registers with only their username, receives a code at `<username>@nu.edu.eg`, and cannot set a password without the correct code.
- Codes expire, are stored hashed, are limited in tries and resends, and a username with other characters is rejected.
- After setting a password the student is signed in and lands on onboarding.
- Onboarding shows majors only for the chosen faculty and courses only for the chosen major and version, with credit hours filled in.
- A saved record only contains courses from the catalog, uses the token's student id, and is marked self-entered or sample.
- A student can upload a transcript and confirm the courses before they are saved.
- A report on an answer is saved with the question, answer and sources.
- The screens follow the UniMind UI design, work at phone width and by keyboard.

---

# Vector DB, Retrieval and Catalog Extraction

**Owner:** Farha · **Labels:** `type:story` `area:rag` · **Reviewer:** Marwa

As a developer, I need to implement a **Vector DB and Retrieval capability** for UniMind that stores bylaws and procedure guides and returns the right chunks, with their sources, for any question, and to turn the bylaws into the structured catalog the onboarding screens use.

The feature will be developed incrementally. First, UniMind will run the Vector DB and a curated set of bylaw and procedure documents will be collected. Then an ingestion script will parse, tag, chunk and embed each document with its type, program, version and effective date, and a second script will extract the faculties, majors, courses and credit hours from the bylaws into a seed file. After that, `VectorStore.search(kind, query, filters)` will return the best chunks, filtered by program and curriculum version for bylaws. Then a test set and a scoring script will measure retrieval quality. Finally, transcript parsing, the bylaws of every other program and the procedures catalog data complete it.

The final flow should be:

```
Bylaws and procedure guides
        ↓
┌───────────────────────────────┐
↓                               ↓
Ingestion script                Catalog extraction
(parse, tag, chunk, embed)      (faculties, majors, courses, credits)
↓                               ↓
Vector DB (versioned chunks)    Seed file → PostgreSQL (Marwa)
↓
VectorStore.search(kind, query, filters)
        ↓
Chunks with source, page and version → RAG Pipeline
```

**Sub-tasks**

1. Choose and run the Vector DB with the project, reachable from the API, with its compose entry.
2. `VectorStore.search` stub with fixed data and the final shape, delivered early to Hassan.
3. Collect and clean the bylaw documents for the one program and curriculum.
4. Collect and clean the procedure guides (transcript, enrollment certificate, withdrawal and others).
5. Ingestion script: parse the files, then chunk them with a sensible size and overlap.
6. Tagging: type, program, curriculum version, effective date, document title and page on every chunk.
7. Embeddings: choose the embedding model, embed the chunks, and store them.
8. Real `VectorStore.search` with filters (kind, program, curriculum version) that returns the chunks with their sources.
9. Versioning: a new document version keeps the old one, and search returns the version in effect.
10. Retrieval test set (at least 20 questions), scoring script, and a documented way to add or update documents.
11. Catalog extraction: a script that reads the bylaws and writes faculties, majors, curriculum versions, courses, credit hours and prerequisites to a seed file for Marwa, with each entry pointing to its bylaw page, and a check that flags entries it could not read. Computer Science first.
12. Transcript upload: parse an unofficial transcript PDF into courses, terms and grades, matched to catalog codes, for the student to confirm before saving.
13. More programs: ingest and extract the bylaws of the other faculties and majors, with their curriculum versions.
14. Procedures catalog data: the list of services from the procedure guides, with category, office and a "guide available" or "instructions missing" flag.

**Acceptance Criteria**

- The Vector DB starts with the project and is reachable from the API.
- Documents are ingested with type, program, version and effective date.
- Ingesting a new version keeps the old one, and search returns the version in effect.
- Bylaw search returns only chunks that apply to the student's program and curriculum version.
- Procedure search returns the chunks of the matching service guide.
- Every result carries its document title, page and version, so the UI can show a source.
- `VectorStore.search` is available early as a stub with fixed data, so the pipeline is never blocked.
- The catalog seed file matches the bylaws, every course has its credit hours, and entries the script could not read are listed for manual review.
- A test set of at least 20 questions reports retrieval accuracy, and the score does not drop when documents or search settings change.
- Adding or updating a document is a documented, repeatable script.

---

# Login Screen and Two-Assistant Chat UI

**Owner:** Omar · **Labels:** `type:story` `area:web` · **Reviewer:** Hassan

As a developer, I need to implement the **Login Screen and Chat UI** for UniMind that allows a student to sign in, switch between the Academic Assistant and the Docs Assistant, and read answers on a laptop or phone.

The feature will be developed incrementally. First, UniMind will have a Next.js app shell with the login screen, protected routes and a typed API client, working against mock responses. Then it will add the chat screen with the assistant switch and the message list. After that, it will stream answers and show source cards. Finally, loading, empty and error states, the phone layout and accessibility will be added so the app is ready for real students.

The final flow should be:

```
Student signs in
        ↓
Chat screen
        ↓
┌───────────────────────────────┐
↓                               ↓
Academic Assistant              Docs Assistant
↓                               ↓
└───────────────────────────────┘
        ↓
Question box → POST /chat with the chosen mode
        ↓
Streaming answer with source cards
```

**Sub-tasks**

1. Next.js app shell, Nile University theme tokens (colours, Poppins, radii) and base layout.
2. Typed API client from the OpenAPI contract, with mock responses.
3. Login screen: form, validation, and a clear error for wrong credentials.
4. Token handling and protected routes: store the token safely, send it with each request, redirect signed-out users, log out.
5. Chat screen layout: sidebar, message list and question box.
6. Assistant switch: the Academic Assistant and Docs Assistant buttons, the active one clear without colour alone, and the chosen mode sent with the next question.
7. Streaming answers rendered as they arrive.
8. Source cards: numbered sources with title, page and version, opened from the answer.
9. Loading, empty and error states for login, chat and network failures.
10. Phone layout, keyboard access, accessibility check, and a final polish pass against the UI design.

**Acceptance Criteria**

- Students can sign in, wrong credentials show a clear error, and signed-out users are redirected to sign-in.
- Two buttons, Academic Assistant and Docs Assistant, are always visible, and the active one is clear without relying on colour.
- Switching assistants keeps the student signed in and sends the chosen mode with the next question.
- Answers stream as they arrive and show numbered source cards.
- Loading, empty and error states appear instead of blank screens.
- At phone width the layout fits and nothing scrolls sideways.
- Every control works by keyboard.
- Screens follow the UniMind UI design and the Nile University theme.

---

# Conversation History and API Client

**Owner:** Abdalla · **Labels:** `type:story` `area:web` `area:assistant` · **Reviewer:** Omar

As a developer, I need to implement a **Conversation History capability** for UniMind that allows students to reopen past chats, and to give the frontend a reliable, typed connection to the backend.

The feature will be developed incrementally. First, the backend will expose endpoints to list and open conversations, with the stored mode and messages. Then the OpenAPI contract and the typed client will cover login, chat and history. After that, the history sidebar will list past conversations and reopen them with their sources. Finally, error handling and contract tests will keep the frontend and backend in sync as both sides keep changing.

The final flow should be:

```
Messages saved by POST /chat
        ↓
History endpoints (list, open)
        ↓
OpenAPI contract → typed client
        ↓
History sidebar
        ↓
Student reopens a conversation with its sources
```

**Sub-tasks**

1. Design the history API: routes, response shapes and sources format, agreed with Hassan and Omar.
2. `GET /conversations`: the student's own conversations, newest first, with the mode and a short title.
3. `GET /conversations/{id}`: messages with their sources, using Hassan's own-record rule.
4. Conversation title: generate it from the first question, plus rename and delete a conversation.
5. Add the history endpoints to the OpenAPI contract and generate the typed client with Omar.
6. Backend tests: list, open, ownership, and an empty history.
7. History sidebar: list past conversations with a mode label.
8. Reopen a conversation: load its messages and source cards into the chat screen, and start a new chat.
9. Error handling: network and server errors with a clear message and retry, plus loading and empty states for history.
10. Contract test that fails when the client and the API drift apart, and the final integration check of login, chat and history.

**Acceptance Criteria**

- A student can list their own conversations, newest first, with the mode of each.
- Opening a conversation returns its messages and sources.
- A student can never open another student's conversation.
- The OpenAPI contract covers login, chat and history, and the typed client is generated from it.
- The history sidebar lists conversations and reopens one with its source cards.
- Network and server errors are shown with a clear message and a retry.
- A contract test fails when the client and the API drift apart.

---

# PostgreSQL Data and Student Records

**Owner:** Marwa · **Labels:** `type:story` `area:db` · **Reviewer:** Abdalla

As a developer, I need to implement the **PostgreSQL data foundation** for UniMind that stores each student's account and record, the faculty, major and course catalog, and the conversations, and gives the other modules one safe way to read them.

The feature will be developed incrementally. First, UniMind will run PostgreSQL in Docker with the schema and migrations. Then it will add the catalog tables, loaded from Farha's seed file, and the student and credential tables. After that, it will add `StudentRepository.getStudentData` for the RAG pipeline and the credential lookup for Hassan's login. Finally, it will add sample records, backups and deployment settings for release.

The final flow should be:

```
docker compose up
        ↓
PostgreSQL (migrations, seed data)
        ↓
┌──────────────────┬──────────────────┬──────────────────┐
↓                  ↓                  ↓                  ↓
Accounts &         Faculties,         Student records    Conversations &
verification codes majors, courses    (self-entered)     Messages
↓                  ↓                  ↓                  ↓
└──────────────────┴──────────────────┴──────────────────┘
        ↓
StudentRepository.getStudentData(studentId)
        ↓
Auth, onboarding, Chat API and RAG Pipeline
```

**Sub-tasks**

1. Docker Compose for PostgreSQL, environment variables, and a working connection from the API.
2. Schema design and the class diagram: faculties, programs, curricula, courses, students, enrollments, conversations, messages.
3. Migrations (Alembic) for all tables, with a clean reset command.
4. Credentials table: student email and password hash, ready for Hassan's login and registration.
5. Catalog seed: load faculties, majors, curriculum versions, courses with credit hours and prerequisites from Farha's seed file (Computer Science first).
6. Sample records: three clearly labelled sample students (on track, missing a prerequisite, close to graduating), used by "Use a sample record" and the demo.
7. `StudentRepository.getStudentData` stub with fixed data, delivered early to Hassan.
8. Real `getStudentData`: program, curriculum version, courses and grades for the given student id, using the curriculum version the student follows.
9. Conversation and message repository functions used by the chat and history endpoints.
10. Backup and restore commands, and tests for the repository functions.

**Acceptance Criteria**

- `docker compose up` on a clean clone starts PostgreSQL, runs migrations and loads seed data with no manual steps.
- The schema covers faculties, programs, curricula, courses, accounts, students, enrollments, conversations and messages.
- The catalog seed matches Farha's file, and sample records are clearly marked as samples.
- `getStudentData` returns the program, curriculum version, courses and grades for the given student id.
- Each student gets the curriculum version they follow, not the newest one.
- `getStudentData` is available early as a stub with fixed data, so the pipeline is never blocked.
- The database can be backed up and restored, and connection settings come from environment variables, not code.
