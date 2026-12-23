# UniMind diagrams

These diagrams describe the app as it is built. GitHub draws the Mermaid blocks by itself. The use
case diagram is an image, [use-case-diagram.svg](use-case-diagram.svg). The requirements behind
them are in [requirements.md](requirements.md).

| Diagram | What it answers |
|---|---|
| [Use case](#1-use-case-diagram) | Who uses UniMind, and for what? |
| [Sequence](#2-sequence-diagrams) | Which parts talk to each other, and in what order? |
| [Activity](#3-activity-diagram-answering-a-question) | How is a question answered, step by step? |
| [State](#4-state-diagrams) | How do a verification code and a course change over time? |
| [Class](#5-class-diagrams) | What are the main data types and services? |
| [Component](#6-component-diagram) | How is the app split into modules? |
| [Deployment](#7-deployment-diagram) | Where does each part run? |
| [Entity relationship](database.md#diagram) | Which tables hold the data? |

## 1. Use case diagram

![UniMind use case diagram](use-case-diagram.svg)

An **«include»** use case always runs as part of the other one. An **«extend»** use case is
optional.

| Actor | Use cases |
|---|---|
| Student | Register, reset password, sign in, set up academic record, view Home, view graduation audit, ask the Academic Assistant, ask the Docs Assistant, manage past conversations, browse university procedures |
| Administrator | Sign in as administrator, manage student accounts |
| Source maintainer | Add or update documents, load the course catalog |

| Use case | Relation | Use case |
|---|---|---|
| Register | «include» | Verify university email |
| Reset password | «include» | Verify university email |
| Upload a grades report | «extend» | Set up academic record |
| Use a sample record | «extend» | Set up academic record |
| Open an answer's sources | «extend» | Ask the Academic Assistant, Ask the Docs Assistant |
| Manage student accounts | «include» | Sign in as administrator |

Every student use case except Register and Reset password needs the student to be signed in. That
is a precondition, so it is not drawn as an «include».

## 2. Sequence diagrams

### 2.1 Register

```mermaid
sequenceDiagram
    autonumber
    actor S as Student
    participant W as Web app
    participant A as API
    participant DB as PostgreSQL
    participant E as Email service

    S->>W: enter university username
    W->>A: POST /auth/register/request-code
    A->>DB: check that the email has no account
    A->>E: send the 6-digit code
    E-->>S: email to username@nu.edu.eg
    A->>DB: save the hashed code and its expiry

    S->>W: enter the code
    W->>A: POST /auth/register/verify
    A->>DB: check the code, expiry and tries
    alt code is correct
        A-->>W: registration token
        S->>W: choose a password
        W->>A: POST /auth/register/password
        A->>DB: create the student with a hashed password
        A-->>W: sign-in token
        W-->>S: profile page, then record setup
    else code is wrong or expired
        A-->>W: error
        W-->>S: try again or ask for a new code
    end
```

Password reset follows the same steps under `/auth/password-reset`, for an email that already has an
account.

### 2.2 Set up the academic record

```mermaid
sequenceDiagram
    autonumber
    actor S as Student
    participant W as Web app
    participant A as API
    participant DB as PostgreSQL

    S->>W: choose a faculty and a major
    W->>A: GET /catalog (faculties, majors, curriculum, courses)
    A->>DB: read the catalog
    A-->>W: courses with credit hours

    alt enter courses or use a sample record
        S->>W: add courses, or choose the sample record
        W->>A: PUT /me/record
        A->>A: check the courses against the catalog
        A->>DB: save the record as self or sample
    else upload a grades report
        S->>W: choose a PDF
        W->>A: POST /me/transcripts/preview
        A->>A: read the courses and match them to the catalog
        A-->>W: courses found, nothing saved yet
        S->>W: correct, remove or confirm courses
        W->>A: PUT /me/transcripts
        A->>DB: save the confirmed courses
    end
    A-->>W: saved
    W-->>S: Home
```

### 2.3 Ask a question

```mermaid
sequenceDiagram
    autonumber
    actor S as Student
    participant W as Web app
    participant C as Chat API
    participant R as RAG pipeline
    participant DB as PostgreSQL
    participant V as Vector DB
    participant L as LLM

    S->>W: pick an assistant and type a question
    W->>C: POST /chat (token, mode, question)
    C->>C: verify the token and read the student id

    opt mode is academic
        C->>DB: read the record and curriculum
        C->>C: work out GPA, requirements and plan
    end
    opt it is a follow-up question
        C->>DB: read the recent messages
    end
    C->>R: question, mode, student context, history

    opt it is a follow-up question
        R->>L: rewrite the question so it stands alone
        L-->>R: full question
    end

    alt mode is academic
        R->>V: search the bylaws of the student's curriculum
    else mode is docs
        R->>V: search the procedure guides
    end
    V-->>R: passages with title, page and version

    R->>L: rules, question, passages (and the record in academic mode)
    loop while the LLM writes
        L-->>R: text
        R-->>C: text
        C-->>W: delta event
        W-->>S: answer appears
    end

    R->>R: keep only the cited sources
    R->>L: ask for the verdict, conditions and follow-ups
    L-->>R: answer card
    R-->>C: final answer and sources
    C->>DB: save the question and the answer
    C-->>W: done event
    W-->>S: answer with its sources
```

- If the search or the LLM fails, the API sends an `error` event and the student can try again.
- A question about the credits left to graduate is answered straight from the graduation audit,
  without the LLM.
- The LLM also writes the short title of a new conversation.

## 3. Activity diagram: answering a question

```mermaid
flowchart TD
    start((Start)) --> ask[Student sends a question]
    ask --> token{Valid token?}
    token -- No --> signin[Return 401 and show sign in] --> stop1((End))
    token -- Yes --> mode{Which assistant?}

    mode -- Academic --> record{Has a record?}
    record -- Yes --> audit[Read the record, GPA, requirements and plan]
    record -- No --> defaults[Use the default bylaws, with no personal data]
    audit --> followup
    defaults --> followup
    mode -- Docs --> followup{Follow-up question?}

    followup -- Yes --> rewrite[Rewrite it using the recent messages] --> search
    followup -- No --> search[Search the Vector DB for this mode]

    search --> found{Passages found, or a record to answer from?}
    found -- No --> notfound[Say it was not found] --> save
    found -- Yes --> write[LLM writes the answer, streamed to the student]
    write --> cite[Keep only the cited sources]
    cite --> card[Add the verdict, conditions and follow-ups]
    card --> save[Save the question and the answer]
    save --> show[Show the answer and its sources] --> stop2((End))

    search -. service down .-> fail[Show an error and Try again]
    write -. service down .-> fail
    fail --> stop3((End))
```

## 4. State diagrams

### 4.1 Verification code

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Sent: student asks for a code
    Sent --> Used: correct code
    Sent --> Expired: 10 minutes pass
    Sent --> Locked: 5 wrong tries
    Expired --> Sent: ask for a new code
    Locked --> Sent: ask for a new code
    Used --> [*]
```

A wrong code uses up one try and the code stays `Sent` until the fifth. A student can ask for a new
code 60 seconds after the last one, which replaces the old code and resets the tries.

### 4.2 A course in the graduation audit

```mermaid
stateDiagram-v2
    state "Not taken" as NotTaken
    state "In progress" as InProgress

    [*] --> NotTaken
    NotTaken --> InProgress: course is being taken
    InProgress --> Passed: grade D or better, or P
    InProgress --> Failed: grade F
    InProgress --> NotTaken: withdrawn (W)
    Failed --> InProgress: course is repeated
    Passed --> [*]
```

## 5. Class diagrams

### 5.1 Data

```mermaid
classDiagram
    class Faculty {
        +string name
    }
    class Program {
        +string name
        +int totalCredits
    }
    class Curriculum {
        +string version
        +date effectiveFrom
    }
    class Requirement {
        +string name
        +int minCredits
    }
    class ElectiveGroup {
        +string name
        +int requiredCredits
        +int requiredCourses
        +string track
    }
    class CurriculumCourse {
        +int credits
    }
    class Course {
        +string code
        +string title
    }
    class Student {
        +string studentNo
        +string name
        +string recordSource
    }
    class StudentCredential {
        +string email
        +string passwordHash
    }
    class Enrollment {
        +string term
        +string status
        +string grade
    }
    class TranscriptTerm {
        +string term
        +float termGpa
        +float overallGpa
    }
    class Conversation {
        +string mode
        +string title
    }
    class Message {
        +string role
        +string content
        +json sources
    }
    class VerificationCode {
        +string email
        +string codeHash
        +datetime expiresAt
        +int tries
    }
    class DocumentChunk {
        +string title
        +string kind
        +string program
        +string curriculumVersion
        +int page
        +string text
        +vector embedding
    }

    Faculty "1" *-- "*" Program
    Program "1" *-- "*" Curriculum
    Curriculum "1" *-- "*" Requirement
    Curriculum "1" *-- "*" ElectiveGroup
    Curriculum "1" *-- "*" CurriculumCourse
    CurriculumCourse "*" --> "1" Course
    CurriculumCourse "*" --> "0..1" Requirement : counts toward
    CurriculumCourse "*" --> "*" CurriculumCourse : needs first
    ElectiveGroup "*" o-- "*" CurriculumCourse : accepts

    Student "*" --> "0..1" Curriculum : follows
    Student "1" *-- "0..1" StudentCredential
    Student "1" *-- "*" Enrollment
    Student "1" *-- "*" TranscriptTerm
    Enrollment "*" --> "1" Course
    Student "1" *-- "*" Conversation
    Conversation "1" *-- "*" Message
```

`DocumentChunk` is stored in the Vector DB, and everything else in PostgreSQL. `VerificationCode` is
linked to an account only by its email address, because the code exists before the account does.

### 5.2 Services

Classes marked «module» are Python modules with functions, not classes.

```mermaid
classDiagram
    class AuthService {
        <<module>>
        +request_code(username)
        +verify_code(username, code)
        +set_password(token, password)
        +login(email, password)
        +read_access_token(token)
    }
    class RecordService {
        <<module>>
        +save_record(student, record)
        +preview_transcript(student, pdf)
        +confirm_transcript(student, report)
    }
    class ChatService {
        <<module>>
        +answer(student, request)
        +stream(student, request)
        +student_context(student)
    }
    class RagPipeline {
        <<module>>
        +answer(question, mode, student, history)
        +stream(question, mode, student, history)
    }
    class LlmClient {
        <<module>>
        +generate(system, prompt)
        +generate_json(system, prompt, schema)
        +stream(system, prompt)
    }
    class AuditService {
        <<module>>
        +get_audit(student) GraduationAudit
    }
    class PlannerService {
        <<module>>
        +get_plan(student) StudyPlan
    }
    class VectorStore {
        +search(kind, query, filters) SearchResult[]
        +ingest(chunks)
    }
    class StudentRepository {
        +getStudentData(studentId) StudentData
    }
    class ConversationRepository {
        +create_conversation(student, mode, title)
        +add_message(student, conversation, role, content)
        +get_conversation(student, conversation)
    }
    class EmailSender {
        <<interface>>
        +send(to, subject, body)
    }
    class SmtpEmailSender
    class LogEmailSender

    EmailSender <|.. SmtpEmailSender
    EmailSender <|.. LogEmailSender
    AuthService ..> EmailSender : sends codes
    ChatService ..> RagPipeline : asks
    ChatService ..> StudentRepository : reads the record
    ChatService ..> AuditService : GPA and requirements
    ChatService ..> PlannerService : estimated plan
    ChatService ..> ConversationRepository : saves the chat
    PlannerService ..> AuditService : what is missing
    RagPipeline ..> VectorStore : searches
    RagPipeline ..> LlmClient : writes the answer
```

## 6. Component diagram

```mermaid
flowchart LR
    subgraph web["Web app (Next.js)"]
        pages["Pages: sign in, onboarding, Home, chat,<br/>My Academics, Procedures, admin"]
        client["Typed API client"]
        pages --> client
    end

    subgraph api["API (FastAPI)"]
        auth["auth"]
        admin["admin"]
        catalog["catalog"]
        records["records"]
        audit["audit"]
        planner["planner"]
        procedures["procedures"]
        chat["assistant/chat"]
        rag["assistant/rag"]
        vector["assistant/vector"]
        conversations["conversations"]
    end

    pg[("PostgreSQL")]
    vdb[("Vector DB")]
    guides[/"Procedure guide files"/]
    llm["LLM service"]
    mail["Email service"]

    client -->|"HTTPS, JSON and events"| api
    chat --> rag
    chat --> audit
    chat --> planner
    planner --> audit
    rag --> vector
    rag --> llm
    conversations -->|"titles"| rag
    records --> catalog
    admin --> auth
    vector --> vdb
    procedures --> guides
    auth --> mail
    auth & admin & catalog & records & audit & planner & chat & conversations --> pg
```

## 7. Deployment diagram

The live app runs with Docker Compose on one Azure server at
<https://unimind-nu.spaincentral.cloudapp.azure.com>. Only Caddy can be reached from the internet.
The Vector DB is a hosted service. Setup and everyday tasks: [deployment.md](deployment.md).

```mermaid
flowchart LR
    subgraph device["Student's phone or computer"]
        browser["Web browser"]
    end

    subgraph github["GitHub"]
        actions["GitHub Actions<br/>CI, then Deploy from main"]
    end

    subgraph server["Azure server, Ubuntu 24.04, Docker Compose"]
        caddy["caddy container<br/>HTTPS, ports 80 and 443"]
        frontend["frontend container<br/>Next.js, port 3000"]
        backend["backend container<br/>FastAPI, port 8000"]
        db[("db container<br/>PostgreSQL 16")]
        data[/"data folder, read only<br/>bylaws and guides"/]
    end

    subgraph outside["Outside services"]
        vdb[("Hosted Vector DB")]
        llm["LLM API"]
        smtp["Email server (SMTP)"]
    end

    browser -->|HTTPS| caddy
    caddy -->|"/api/..."| backend
    caddy -->|"all other pages"| frontend
    actions -->|"SSH: build and start"| server
    backend --> db
    backend --> data
    backend -->|HTTPS| vdb
    backend -->|HTTPS| llm
    backend -->|"SMTP with STARTTLS"| smtp
```
