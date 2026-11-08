# UniMind diagrams

GitHub renders the Mermaid blocks below natively. The use case diagram is also provided as
[use-case-diagram.svg](use-case-diagram.svg).

## The flow these diagrams show

1. The student registers (username, emailed code, password) or logs in, then builds their record
   in onboarding. Nothing else works without a valid token.
2. The UI has two buttons: **Academic Assistant** and **Docs Assistant**. The student can switch
   between them at any time. Both send the question to the same `POST /chat` endpoint and the same
   RAG pipeline. Only the `mode` value differs.
3. **Docs mode:** search the Vector DB for procedure documents, send the chunks to the LLM, and
   return the answer.
4. **Academic mode:**
   1. Read the student's data from PostgreSQL (program, curriculum version, courses, grades).
   2. Use that data to search the Vector DB for the bylaws that apply to this student.
   3. Send the question, the student data and the bylaw chunks to the LLM.
   4. Return the answer.
5. The API saves the message, streams the answer, and the web app shows source cards.

## Use case diagram

![UniMind use case diagram](use-case-diagram.svg)

```mermaid
flowchart LR
    student(["🧑‍🎓 Student"])
    maintainer(["🛠️ Source maintainer"])

    subgraph UniMind
        ucLogin([Log in])
        ucSwitch([Switch assistant])
        ucAcademic([Ask an academic question])
        ucDocs([Ask a documents question])
        ucSources([View answer sources])
        ucAddDocs([Add documents to the Vector DB])
        ucLoadRecords([Load student records])
    end

    student --- ucLogin
    student --- ucSwitch
    student --- ucAcademic
    student --- ucDocs
    student --- ucSources
    maintainer --- ucAddDocs
    maintainer --- ucLoadRecords

    ucSwitch -.->|«include»| ucLogin
    ucAcademic -.->|«include»| ucSwitch
    ucDocs -.->|«include»| ucSwitch
    ucSources -.->|«include»| ucAcademic
    ucSources -.->|«include»| ucDocs
```

| Use case | Includes |
|---|---|
| Switch assistant | Log in |
| Ask an academic question | Switch assistant |
| Ask a documents question | Switch assistant |
| View answer sources | Ask an academic question, Ask a documents question |

## Sequence diagram

```mermaid
sequenceDiagram
    autonumber
    actor S as Student
    participant W as Web App
    participant A as FastAPI
    participant R as RAG Pipeline
    participant DB as PostgreSQL
    participant V as Vector DB
    participant L as LLM

    rect rgb(234, 246, 253)
    Note over S,DB: 1. Log in
    S->>W: enter email and password
    W->>A: POST /auth/login
    A->>DB: check credentials
    DB-->>A: user and student id
    A-->>W: JWT token
    end

    rect rgb(245, 247, 251)
    Note over S,L: 2. Pick an assistant and ask
    S->>W: click Academic Assistant or Docs Assistant
    S->>W: type a question
    W->>A: POST /chat with token, mode and question
    A->>A: verify token and read student id
    A->>R: answer(question, mode, student_id)

    alt mode is Academic Assistant
        R->>DB: get student data by student_id
        DB-->>R: program, curriculum version, courses, grades
        R->>V: search bylaws using the question and student data
        V-->>R: relevant bylaw chunks with sources
        R->>L: question, student data and bylaw chunks
    else mode is Docs Assistant
        R->>V: search procedure documents using the question
        V-->>R: relevant document chunks with sources
        R->>L: question and document chunks
    end

    L-->>R: answer
    R-->>A: answer and sources
    A->>DB: save the message
    A-->>W: stream the answer
    W-->>S: answer with source cards
    end
```

## Class diagram

```mermaid
classDiagram
    namespace PostgreSQL {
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
        class Course {
            +string code
            +string title
            +int credits
        }
        class Student {
            +int id
            +string studentNo
            +string name
            +string email
            +string passwordHash
            +string recordSource
        }
        class VerificationCode {
            +string email
            +string codeHash
            +datetime expiresAt
            +int tries
        }
        class Enrollment {
            +string term
            +string grade
            +string status
        }
        class Conversation {
            +int id
            +ChatMode mode
        }
        class Message {
            +string role
            +string content
            +json sources
        }
        class ChatMode {
            <<enumeration>>
            ACADEMIC
            DOCS
            AUTO
        }
    }

    namespace VectorDB {
        class Document {
            +string title
            +string kind
            +string program
            +string version
            +date effectiveDate
        }
        class DocumentChunk {
            +string text
            +vector embedding
            +int page
        }
    }

    namespace Services {
        class AuthService {
            +requestCode(username)
            +verifyCode(username, code) registrationToken
            +setPassword(registrationToken, password) JWT
            +login(email, password) JWT
            +verifyToken(token) studentId
        }
        class ChatApi {
            +postChat(token, mode, question)
        }
        class RagPipeline {
            +answer(question, mode, studentId)
        }
        class StudentRepository {
            +getStudentData(studentId) StudentData
        }
        class VectorStore {
            +search(kind, query, filters) Chunk[]
            +ingest(file, metadata)
        }
        class LlmClient {
            +generate(prompt) string
        }
    }

    Faculty "1" --> "*" Program : offers
    Program "1" --> "*" Curriculum
    Curriculum "*" --> "*" Course : includes
    Course "*" --> "*" Course : prerequisite
    Student "*" --> "1" Curriculum : follows
    Student "1" --> "*" Enrollment
    Enrollment "*" --> "1" Course
    Student "1" --> "*" Conversation
    Conversation "1" --> "*" Message
    Conversation --> ChatMode

    Document "1" --> "*" DocumentChunk

    AuthService ..> VerificationCode : checks
    AuthService ..> Student : creates
    ChatApi --> AuthService : verifies token
    ChatApi --> RagPipeline : calls
    ChatApi ..> Message : saves
    RagPipeline --> StudentRepository : academic mode only
    RagPipeline --> VectorStore : searches
    RagPipeline --> LlmClient : asks
    StudentRepository ..> Student : reads
    StudentRepository ..> Enrollment : reads
    StudentRepository ..> Curriculum : reads
    VectorStore ..> DocumentChunk : searches
```
