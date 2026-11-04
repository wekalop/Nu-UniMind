# UniMind: Parent User Stories

Paste each story into its own GitHub issue, labelled `type:story`, and put it on the project board. Each story lists 10 sub-tasks. Create each as a sub-issue, labelled `type:task`, and group them into milestones (Foundation, Core flow, Polish and release). These stories cover the whole project.

**Flow all stories share:** the student logs in, picks the Academic Assistant or the Docs Assistant (switch any time), and both send `POST /chat {token, mode, question}` to one RAG pipeline.
- **Docs mode:** search the Vector DB for procedure documents, send the chunks to the LLM.
- **Academic mode:** read the student's data from PostgreSQL, use it to search the Vector DB for the applicable bylaws, send the question, the student data and the bylaw chunks to the LLM.

**Ownership rules**
- Farha owns everything about the Vector DB (setup, ingestion, embeddings, chunking, search, filters).
- Hassan owns login and auth on the backend: password check, JWT, token verification, own-record rule. Omar builds the login screen against Hassan's endpoint. Marwa provides the student and credential tables.

---

# Login, Auth and Chat Pipeline

**Owner:** Hassan · **Labels:** `type:story` `area:auth` `area:assistant` · **Reviewer:** Farha

As a developer, I need to implement **secure login and the chat pipeline** for UniMind that allows a student to sign in, and then ask a question in Academic or Docs mode and receive a clear answer with sources.

The feature will be developed incrementally. First, UniMind will expose `POST /auth/login` and token verification, plus a published API contract with mock answers so the frontend can start right away. Then it will protect `POST /chat` with the token, and add mode routing and the LLM client. After that, it will connect the real student data and Vector DB search, stream the answer and save each message. Finally, it will refuse to guess when nothing relevant is found, and be hardened for release.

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
(student data → bylaw search)   (procedure search)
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
7. RAG pipeline with mode routing: academic reads student data first, docs does not. Calls `getStudentData` (Marwa) and `VectorStore.search` (Farha).
8. LLM client and prompt builder: the prompt contains only the question, the student data and the retrieved chunks, and the answer carries its sources.
9. Streaming and saving: stream the answer to the client, save the question and the answer to the conversation.
10. Hardening: no-result handling ("not found in the sources"), tests for both modes and invalid tokens, error format, logging and rate limiting.

**Acceptance Criteria**

- Students sign in and receive a token, wrong credentials return a clear error, and invalid or expired tokens are rejected on every protected endpoint.
- The student id always comes from the token, never from the request body.
- A student can never read another student's record, and an automated test proves it.
- The mode decides the path: academic reads student data first, docs does not.
- The LLM receives only the question, the student data (academic mode) and the retrieved chunks.
- Every answer returns its sources, and when nothing relevant is found the assistant says so instead of guessing.
- The answer streams to the client, and the question and answer are saved to the conversation.
- The API contract with mock responses is available early, so the frontend is never blocked.
- Failures return a clear error format and are logged, and the endpoint is rate limited per student.

---

# Vector DB and Retrieval

**Owner:** Farha · **Labels:** `type:story` `area:rag` · **Reviewer:** Marwa

As a developer, I need to implement a **Vector DB and Retrieval capability** for UniMind that stores bylaws and procedure guides and returns the right chunks, with their sources, for any question.

The feature will be developed incrementally. First, UniMind will run the Vector DB and a curated set of bylaw and procedure documents will be collected. Then an ingestion script will parse, tag, chunk and embed each document with its type, program, version and effective date. After that, `VectorStore.search(kind, query, filters)` will return the best chunks, filtered by program and curriculum version for bylaws. Finally, a test set and a scoring script will measure retrieval quality, and every change is checked against it.

The final flow should be:

```
Bylaws and procedure guides
        ↓
Ingestion script (parse, tag, chunk, embed)
        ↓
Vector DB (versioned chunks)
        ↓
VectorStore.search(kind, query, filters)
        ↓
┌───────────────────────────────┐
↓                               ↓
Bylaw chunks                    Procedure chunks
(program + curriculum filter)   (service guides)
↓                               ↓
└───────────────────────────────┘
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

**Acceptance Criteria**

- The Vector DB starts with the project and is reachable from the API.
- Documents are ingested with type, program, version and effective date.
- Ingesting a new version keeps the old one, and search returns the version in effect.
- Bylaw search returns only chunks that apply to the student's program and curriculum version.
- Procedure search returns the chunks of the matching service guide.
- Every result carries its document title, page and version, so the UI can show a source.
- `VectorStore.search` is available early as a stub with fixed data, so the pipeline is never blocked.
- A test set of at least 20 questions reports retrieval accuracy, and the score does not drop when documents or search settings change.
- Adding or updating a document is a documented, repeatable script.

---

# Login Screen and Two-Assistant Chat UI

**Owner:** Omar · **Labels:** `type:story` `area:web` · **Reviewer:** Hassan

As a developer, I need to implement the **Login Screen and Chat UI** for UniMind that allows a student to sign in, switch between the Academic Assistant and the Docs Assistant, and read answers on a laptop or phone.

The feature will be developed incrementally. First, UniMind will have a Next.js app shell with the login screen, protected routes and a typed API client, working against mock responses. Then it will add the chat screen with the two assistant buttons and the message list. After that, it will stream answers and show source cards. Finally, loading, empty and error states, the phone layout and accessibility will be added so the app is ready for real students.

The final flow should be:

```
Student signs in
        ↓
Chat screen
        ↓
┌───────────────────────────────┐
↓                               ↓
Academic Assistant (button)     Docs Assistant (button)
↓                               ↓
└───────────────────────────────┘
        ↓
Question box → POST /chat with the chosen mode
        ↓
Streaming answer
        ↓
Source cards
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

As a developer, I need to implement the **PostgreSQL data foundation** for UniMind that stores each student's record and credentials, the curricula and courses, and the conversations, and gives the other modules one safe way to read them.

The feature will be developed incrementally. First, UniMind will run PostgreSQL in Docker with the schema and migrations. Then it will add the student record structure and seed three clearly labelled synthetic students. After that, it will add `StudentRepository.getStudentData` for the RAG pipeline and the credential lookup for Hassan's login. Finally, it will add the way real student records are loaded, plus backups and deployment settings for release.

The final flow should be:

```
docker compose up
        ↓
PostgreSQL (migrations, seed data)
        ↓
┌──────────────────┬──────────────────┐
↓                  ↓                  ↓
Students &         Courses &          Conversations &
Credentials        Curricula          Messages
↓                  ↓                  ↓
└──────────────────┴──────────────────┘
        ↓
StudentRepository.getStudentData(studentId)
        ↓
Auth, Chat API and RAG Pipeline
```

**Sub-tasks**

1. Docker Compose for PostgreSQL, environment variables, and a working connection from the API.
2. Schema design and the class diagram: programs, curricula, courses, students, enrollments, conversations, messages.
3. Migrations (Alembic) for all tables, with a clean reset command.
4. Credentials table: student email and password hash, ready for Hassan's login.
5. Seed the program, the 2023 curriculum and about 30 courses with prerequisites.
6. Seed three synthetic students flagged as synthetic, with enrollments and grades.
7. `StudentRepository.getStudentData` stub with fixed data, delivered early to Hassan.
8. Real `getStudentData`: program, curriculum version, courses and grades for the given student id, using the curriculum version the student follows.
9. Conversation and message repository functions used by the chat and history endpoints.
10. A script to load real student records from a file, backup and restore commands, and tests for the repository functions.

**Acceptance Criteria**

- `docker compose up` on a clean clone starts PostgreSQL, runs migrations and loads seed data with no manual steps.
- The schema covers programs, curricula, courses, students, enrollments, conversations and messages.
- Seed data has one program, its 2023 curriculum, about 30 courses and three students flagged as synthetic.
- `getStudentData` returns the program, curriculum version, courses and grades for the given student id.
- Each student gets the curriculum version they follow, not the newest one.
- `getStudentData` is available early as a stub with fixed data, so the pipeline is never blocked.
- Student records can be loaded from a file by a documented script, and synthetic records stay clearly flagged.
- The database can be backed up and restored, and connection settings come from environment variables, not code.
