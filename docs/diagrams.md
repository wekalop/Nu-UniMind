# UniMind diagrams

## Sequence diagram: a question that needs both features

"What happens if I withdraw from Probability, and how do I submit the request?"

```mermaid
sequenceDiagram
    actor S as Student
    participant W as Web App
    participant A as FastAPI
    participant AG as Assistant Core
    participant AC as Academic Engine
    participant K as Knowledge Service
    participant DB as PostgreSQL
    participant L as LLM API

    S->>W: asks in the single chat
    W->>A: POST /chat with token
    A->>A: verify student and load own record id
    A->>AG: answer(question, student_id, conversation_id)
    AG->>L: find intent and choose tools
    L-->>AG: academic and procedure
    par Academic impact
        AG->>K: retrieve(bylaws, query, program, version)
        K->>DB: vector search on bylaw chunks
        DB-->>K: passages with source and version
        K-->>AG: withdrawal rules
        AG->>AC: simulate(student_id, withdraw course)
        AC->>DB: read record, baseline plan, offerings
        DB-->>AC: snapshot
        AC-->>AG: comparison with baseline and assumptions
    and Documented procedure
        AG->>K: retrieve(procedures, query)
        K->>DB: vector search on procedure chunks
        DB-->>K: passages with source and form link
        K-->>AG: steps, office, link
    end
    AG->>L: explain these results only
    L-->>AG: answer text
    AG-->>A: response, reason, next step, sources, assumptions
    A-->>W: stream answer and cards
    W-->>S: answer, plan card, source cards
    Note over AC,DB: The scenario never changes the actual record
```

## Class diagram: domain and services

```mermaid
classDiagram
    class Student {
        +int id
        +string studentNo
        +string name
        +float gpa
        +bool isSynthetic
        +login()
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
        +string type
        +string group
        +int minCredits
    }
    class Course {
        +string code
        +string title
        +int credits
    }
    class Offering {
        +string term
        +bool confirmed
    }
    class Enrollment {
        +string term
        +string grade
        +string status
    }
    class RecordedException {
        +string note
    }
    Program "1" --> "*" Curriculum
    Curriculum "1" --> "*" Requirement
    Requirement "*" --> "*" Course
    Course "*" --> "*" Course : prerequisite
    Course "1" --> "*" Offering
    Student "*" --> "1" Curriculum : follows
    Student "1" --> "*" Enrollment
    Student "1" --> "*" RecordedException
    Enrollment "*" --> "1" Course

    class BaselinePlan {
        +string name
        +json terms
    }
    class Scenario {
        +string kind
        +json params
        +json result
        +json assumptions
    }
    Student "1" --> "0..1" BaselinePlan
    BaselinePlan "1" --> "*" Scenario : compared with

    class Document {
        +string title
        +string kind
        +string applicability
        +string version
        +date effectiveDate
    }
    class DocumentChunk {
        +string text
        +vector embedding
        +int page
    }
    class ServiceEntry {
        +string title
        +string category
        +string formUrl
    }
    Document "1" --> "*" DocumentChunk
    Document "1" --> "*" ServiceEntry

    class Conversation
    class Message {
        +string role
        +string content
        +json sources
    }
    Student "1" --> "*" Conversation
    Conversation "1" --> "*" Message

    class AssistantCore {
        +answer(question, student)
        +chooseTools(question)
    }
    class AcademicEngine {
        +checkEligibility(student, course)
        +suggestCourses(student)
        +runAudit(student)
        +simulate(student, change)
    }
    class KnowledgeService {
        +ingest(file, metadata)
        +retrieve(collection, query, filters)
    }
    AssistantCore --> AcademicEngine : calls
    AssistantCore --> KnowledgeService : calls
    AcademicEngine ..> Enrollment : reads
    AcademicEngine ..> Requirement : reads
    AcademicEngine ..> Offering : reads
    AcademicEngine ..> Scenario : writes
    KnowledgeService ..> DocumentChunk : searches
```
