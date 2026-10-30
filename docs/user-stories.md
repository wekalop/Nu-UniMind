# UniMind: Parent User Stories (Phase 1)

Paste each story below into its own GitHub issue, labelled `type:story` with the `Phase 1`
milestone. Its sub-issues come later.

All five stories follow the same chat flow: the student logs in, picks **Academic Assistant** or
**Docs Assistant**, and asks a question. `POST /chat` runs one RAG pipeline; only `mode` differs.
See [diagrams.md](diagrams.md).

---

# Chat API and RAG Pipeline

**Owner:** Hassan · **Labels:** `type:story` `area:assistant` `area:rag` · **Reviewer:** Farha

As a developer, I need to implement the **Chat API and RAG pipeline** for UniMind that takes a
student's question and the selected assistant, gathers the right context, and streams back an
answer built only from that context, with its sources.

The feature will be developed incrementally. First, UniMind will expose `POST /chat` with
`{ mode, question }`, protected by the login token, with a published API contract and mock
responses so the frontend can start right away. Then it will run the Docs branch of the pipeline:
search the Vector DB for procedure documents and send the chunks to the LLM. After that, it will
run the Academic branch: read the student's data, search the Vector DB for the bylaws that apply
to that student, and send the question, student data and bylaw chunks to the LLM. Finally, it will
stream the answer, save each message, and say so plainly when the retrieved sources do not cover
the question.

The final flow should be:

```
Student asks a question (mode: academic | docs)
        ↓
POST /chat (verify token, read student_id)
        ↓
RAG Pipeline
        ↓
┌───────────────────────────────┐
↓                               ↓
Academic mode               Docs mode
(student data from          (procedure documents
 PostgreSQL + bylaws         from the Vector DB)
 from the Vector DB)
↓                               ↓
└───────────────────────────────┘
        ↓
LLM answers from the given context only
        ↓
Save message · Stream answer with sources
```

**Acceptance Criteria**

- `POST /chat` rejects requests without a valid token.
- The `student_id` always comes from the token, never from the request body.
- `mode` must be `academic` or `docs`; any other value returns a clear validation error.
- Docs mode searches only procedure documents; Academic mode searches only bylaws.
- Academic mode reads the student's program, curriculum version, courses and grades before searching, and uses them to filter the bylaws.
- The answer streams to the client as it is generated.
- Every answer returns the sources it used, and the question and answer are saved to the conversation.
- When no retrieved source supports an answer, the assistant says so instead of guessing.
- The API contract with mock responses is available in Week 1.

---

# Vector DB Ingestion and Retrieval

**Owner:** Farha · **Labels:** `type:story` `area:rag` · **Reviewer:** Marwa

As a developer, I need to implement **Vector DB ingestion and retrieval** for UniMind so that the
RAG pipeline can find the bylaw passages that apply to a student and the procedure documents that
answer a request.

The feature will be developed incrementally. First, UniMind will collect curated bylaws and 3 to 5
procedure documents and define the `VectorStore` interface with a stub returning fixed chunks.
Then an ingestion script will parse each document, tag it with its kind, program, version and
effective date, split it into chunks, embed them and store them in the Vector DB. After that,
`search(kind, query, filters)` will return the most relevant chunks for a kind, filtered by
program and curriculum version for bylaws. Finally, a test set and scoring script will measure
retrieval quality before the demo.

The final flow should be:

```
Bylaws and procedure documents
        ↓
Ingestion script (parse, tag, chunk, embed)
        ↓
Vector DB (chunks with kind, program, version, effective date)
        ↓
VectorStore.search(kind, query, filters)
        ↓
┌───────────────────────────────┐
↓                               ↓
kind = bylaw                kind = procedure
(filtered by program        (all procedure
 and curriculum version)     documents)
↓                               ↓
└───────────────────────────────┘
        ↓
Chunks with source, page and version → RAG Pipeline
```

**Acceptance Criteria**

- Every chunk is stored with its document title, kind (`bylaw` or `procedure`), program, version, effective date and page.
- Re-running ingestion does not create duplicate chunks.
- Ingesting a new version of a document keeps the old one, and search returns the version in effect.
- `search` with `kind = bylaw` returns only chunks for the student's program and curriculum version.
- `search` with `kind = procedure` never returns bylaw chunks, and the reverse.
- Each result includes the information needed for a source card: title, page, version and a text excerpt.
- All code uses the `VectorStore` interface and the name "Vector DB"; no product name appears in code, labels or docs.
- A test set of 15 to 20 questions reports retrieval accuracy, and most questions pass before the demo.

---

# Login and Two-Button Chat UI

**Owner:** Omar · **Labels:** `type:story` `area:web` · **Reviewer:** Hassan

As a developer, I need to implement the **login screen and the two-button chat UI** for UniMind
so that students can sign in, choose Academic Assistant or Docs Assistant, and ask questions on a
laptop or phone.

The feature will be developed incrementally. First, UniMind will have a Next.js app shell with a
login page, token storage, protected routes and a typed API client, working against mock
responses. Then it will provide the chat screen with the **Academic Assistant** and **Docs
Assistant** buttons, showing which one is active. After that, it will send each question to
`POST /chat` with the selected mode and render the answer as it streams in. Finally, loading,
empty and error states, phone layout and accessibility will be added so the UI is ready for the
demo.

The final flow should be:

```
Student opens UniMind
        ↓
Login page → POST /auth/login → token stored
        ↓
Chat screen
        ↓
┌───────────────────────────────┐
↓                               ↓
Academic Assistant          Docs Assistant
(button)                    (button)
↓                               ↓
└───────────────────────────────┘
        ↓
Question → POST /chat { mode, question }
        ↓
Streaming answer (source cards from Abdalla's story)
```

**Acceptance Criteria**

- Students can log in; wrong credentials show a clear error.
- Signed-out users, or users with an expired token, are redirected to the login page.
- The chat screen shows both buttons, and the active assistant is clearly marked with more than colour alone.
- Students can switch assistants at any time; the next question is sent with the new mode.
- Answers render as they stream in, with a visible loading state while waiting.
- A "Sample record" badge is visible when synthetic data is in use.
- Loading, empty and error states are shown instead of blank screens.
- At phone width the layout fits without sideways scrolling, and every control works by keyboard.
- Screens follow the UniMind UI design and Nile University theme.

---

# Chat History and Source Cards

**Owner:** Abdalla · **Labels:** `type:story` `area:web` `area:assistant` · **Reviewer:** Omar

As a developer, I need to implement **chat history and source cards** for UniMind, in both the
backend and the frontend, so that students can reopen earlier conversations and see exactly which
documents each answer came from.

The feature will be developed incrementally. First, UniMind will define the response shape for
sources and history and serve it from stub endpoints. Then the backend will store sources with
each assistant message and expose endpoints to list a student's conversations per mode and load
one conversation's messages. After that, the frontend will show a source card under each answer
with the document title, page, version and a short excerpt. Finally, a history panel will list
past conversations for the active assistant and reopen one in the chat.

The final flow should be:

```
Answer returned by POST /chat (with sources)
        ↓
Message saved with its sources
        ↓
┌───────────────────────────────┐
↓                               ↓
Source cards                History panel
(title, page, version,      (conversations listed
 excerpt under the answer)   per assistant mode)
↓                               ↓
└───────────────────────────────┘
        ↓
Student opens a source or reopens a conversation
```

**Acceptance Criteria**

- Every assistant message is stored with the sources it used.
- `GET` endpoints list the signed-in student's conversations, filtered by mode, newest first, and load one conversation's messages.
- A student can never list or open another student's conversations, and an automated test proves it.
- Each answer shows one source card per source, with the document title, page, version and a short excerpt.
- An answer without sources shows a clear "No source found" note instead of empty cards.
- The history panel shows only conversations for the active assistant and updates when the student switches.
- Reopening a conversation shows its messages and source cards exactly as they were.

---

# PostgreSQL Schema, Student Records and JWT Auth

**Owner:** Marwa · **Labels:** `type:story` `area:db` `area:auth` · **Reviewer:** Abdalla

As a developer, I need to implement the **PostgreSQL schema, student records and JWT auth** for
UniMind so that students can log in, the Academic Assistant can read the signed-in student's data,
and nobody can reach another student's record.

The feature will be developed incrementally. First, UniMind will run PostgreSQL in Docker with
the schema and migrations for programs, curricula, courses, prerequisites, students, enrollments,
conversations and messages. Then it will seed three clearly labelled synthetic students with their
courses and grades. After that, it will add `POST /auth/login`, issue a JWT, and provide a shared
dependency that verifies the token and returns the `student_id`. Finally, it will add
`StudentRepository.getStudentData(student_id)` for the RAG pipeline and enforce the own-record rule
everywhere.

The final flow should be:

```
docker compose up
        ↓
PostgreSQL (migrations, seed data)
        ↓
┌───────────────────────────────┐
↓                               ↓
Curriculum data             Student records
(program, curriculum,       (3 synthetic students,
 courses, prerequisites)     enrollments, grades)
↓                               ↓
└───────────────────────────────┘
        ↓
POST /auth/login → JWT → verify token → student_id
        ↓
StudentRepository.getStudentData(student_id)
        ↓
RAG Pipeline (Academic mode) · Chat history
```

**Acceptance Criteria**

- `docker compose up` on a clean clone starts the database, runs migrations and loads seed data with no manual steps.
- Seed data includes one program, its 2023 curriculum, and about 30 courses with prerequisites.
- Three synthetic students exist (on track, missing a prerequisite, close to graduating) and are flagged as synthetic.
- Passwords are stored only as hashes.
- `POST /auth/login` returns a token for valid credentials and a clear error otherwise; invalid or expired tokens are rejected.
- `getStudentData` returns the student's program, curriculum version, courses and grades for the signed-in student only.
- A student can never read another student's record or conversations, and an automated test proves it.
- Conversations store their mode (`academic` or `docs`), and messages store role, content and sources.
- Other modules access data only through shared data access functions.
