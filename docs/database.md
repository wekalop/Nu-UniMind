# UniMind database

PostgreSQL holds the faculty and course catalog, student accounts and records, and saved chats.
The tables are defined in `backend/app/db/models/` and created by the Alembic migration in
`backend/app/db/migrations/versions/`. The editable diagram is `docs/SWE_Project.drawio`.

## Diagram

```mermaid
erDiagram
    faculties ||--o{ programs : offers
    programs ||--o{ curricula : has
    curricula ||--o{ requirements : "has groups"
    curricula ||--o{ curriculum_courses : includes
    courses ||--o{ curriculum_courses : "listed in"
    requirements |o--o{ curriculum_courses : "counts toward"
    curriculum_courses ||--o{ course_prerequisites : "needs"
    curriculum_courses ||--o{ course_prerequisites : "is needed by"
    curricula ||--o{ elective_groups : offers
    elective_groups ||--o{ elective_group_courses : accepts
    curriculum_courses ||--o{ elective_group_courses : "eligible as"
    elective_groups ||--o{ elective_group_prefixes : "accepts prefix"
    curricula |o--o{ students : "followed by"
    students ||--|| student_credentials : "logs in with"
    students ||--o{ enrollments : has
    courses ||--o{ enrollments : "taken as"
    students ||--o{ conversations : has
    conversations ||--o{ messages : contains

    faculties {
        int id PK
        string name
    }
    programs {
        int id PK
        int faculty_id FK
        string name
        int total_credits
    }
    curricula {
        int id PK
        int program_id FK
        string version
        date effective_from
    }
    requirements {
        int id PK
        int curriculum_id FK
        string name
        int min_credits
    }
    courses {
        int id PK
        string code
        string title
    }
    curriculum_courses {
        int curriculum_id PK, FK
        int course_id PK, FK
        int requirement_id FK "optional"
        int credits
    }
    course_prerequisites {
        int curriculum_id PK, FK
        int course_id PK, FK
        int prerequisite_id PK, FK
    }
    elective_groups {
        int id PK
        int curriculum_id FK
        string name
        int required_credits
        int required_courses "optional"
        string track "optional"
        string subject_area "optional"
    }
    elective_group_courses {
        int elective_group_id PK, FK
        int course_id PK, FK
        int curriculum_id FK
        string role "elective or compulsory"
    }
    elective_group_prefixes {
        int elective_group_id PK, FK
        string prefix PK
    }
    students {
        int id PK
        string student_no "optional"
        string name "optional"
        int curriculum_id FK "empty until onboarding"
        string record_source "self or sample"
        datetime created_at
    }
    student_credentials {
        int student_id PK, FK
        string email
        string password_hash
    }
    verification_codes {
        int id PK
        string email "unique"
        string code_hash
        datetime expires_at
        int tries
        datetime last_sent_at
    }
    enrollments {
        int id PK
        int student_id FK
        int course_id FK
        string term
        string grade "empty while in progress"
        string status
    }
    conversations {
        int id PK
        int student_id FK
        string mode
        string title
        datetime created_at
    }
    messages {
        int id PK
        int conversation_id FK
        string role
        string content
        json sources
        datetime created_at
    }
```

## Tables

| Table | What it holds |
|---|---|
| `faculties` | A faculty, for example Information Technology and Computer Science |
| `programs` | A major in a faculty, for example BSc Computer Science, with its total credits |
| `curricula` | One version of a major's study plan (2023, 2024) and the date it took effect |
| `requirements` | The groups a curriculum needs (Major core, Technical electives) and their minimum credits. The graduation audit counts these. |
| `courses` | Every course: code and title |
| `curriculum_courses` | Which courses belong to which curriculum, with their credit hours and optionally which requirement group each counts toward |
| `course_prerequisites` | Inside one curriculum, "`course_id` needs `prerequisite_id` first" |
| `elective_groups` | One elective choice of a curriculum: how many credits or courses it needs, plus the track and subject area the bylaw names |
| `elective_group_courses` | Which courses an elective accepts, as an elective or as a compulsory part of it |
| `elective_group_prefixes` | A course-code prefix an elective accepts, for example any `NSCI` course |
| `students` | One row per student, created at registration. The record fields fill in during onboarding. |
| `student_credentials` | Login email and password hash, kept apart so `getStudentData` never reads a hash |
| `verification_codes` | The pending 6-digit code for an email during registration or password reset, stored as a hash, with its expiry and wrong tries. Not linked to `students`, because it exists before the account does. |
| `enrollments` | One row for each course a student took, is taking or withdrew from |
| `conversations` | One saved chat, with its mode (`academic`, `docs` or `auto`) |
| `messages` | The messages of a chat, with the sources shown as source cards |

## Rules the database enforces

- A student has one login, and a login email is unique.
- An email has at most one pending verification code. Sending a new one replaces it.
- A student cannot take the same course twice in the same term.
- `status` is `completed`, `in_progress` or `withdrawn`. `mode` is `academic`, `docs` or `auto`. `role` is `user` or `assistant`.
- A course appears once per curriculum, so it counts toward at most one requirement group.
- A course may carry zero credit hours, because the bylaws list a few (Intensive English, remedial
  mathematics), but never a negative number.
- Credit hours belong to the curriculum: ENGL 101 is 0 hours in AI 2019 and 3 in CS 2017.
- A requirement group must belong to the same curriculum as the course it is attached to.
- A course cannot be its own prerequisite, and a prerequisite must be listed in the same
  curriculum: the link's foreign keys make a pair from two curricula impossible to store.
- An elective accepts only courses from its own curriculum, and a course may be listed by two
  groups (the CS tracks share electives).
- `role` is `elective` or `compulsory`, and a prefix is stored upper case.
- An elective group is not a requirement group. `requirements` holds the credits a bucket needs,
  `curriculum_courses.requirement_id` holds the bucket a course fills, and an elective group holds
  which courses may fill a choice. The loader rejects a group that lists no course and no prefix.
- Deleting a student deletes their login, record and chats. Deleting a chat deletes its messages.
- A student's chat list is read newest first through the index on `(student_id, created_at)`.

## Seed data

`backend/scripts/seed.py` loads one curriculum from a JSON file into the catalog tables: faculty,
program, curriculum, requirement groups, courses, prerequisites and elective choices. It inserts
only what is missing, so running it twice changes nothing. Credit hours, prerequisite links and
elective rules are stored against the curriculum, so loading a second curriculum never reuses the
first one's hours, links or choices. A file without `elective_choices` is still valid.

```bash
docker compose exec backend python -m scripts.seed
docker compose exec backend python -m scripts.seed --file ../data/catalog/<name>.json --dry-run
```

The file it reads, `data/catalog/nu-ai-2019.json`, was transcribed from
`data/sources/bylaws/nu-ai-bylaws-2019.pdf` (course tables on pages 18–23, study plan on pages
24–27). Farha's catalog extraction produces the same shape, so a new program is a new file and no
code change. The file's `notes` list what the bylaw leaves open: the Applied AI group states 30
compulsory credits but lists 27, the study plan and the course tables disagree on two
prerequisites, and prerequisites marked "or concurrent" are not stored, because the schema models
a course you must finish first.

## Differences from the class diagram

`docs/diagrams.md` shows `email` and `passwordHash` on `Student`. The user story (sub-task 4) asks for a
separate credentials table, so they live in `student_credentials`. Other differences:

- `Curriculum ↔ Course "includes"` is the table `curriculum_courses`. It also carries the
  requirement group and the credit hours, which the diagram does not show.
- The diagram gives `Course` its `credits`, and links `Course` to `Course` for prerequisites.
  Credit hours and both ends of a prerequisite link are per curriculum, so they live in
  `curriculum_courses` and `course_prerequisites` (`curriculum_id` included).
- `requirements` is new. The graduation audit needs the groups, and the catalog does not provide them yet.
- The diagram has no elective rules. The bylaws state choices the requirement groups cannot express
  (4 credits from three courses, choose 1, 6 credits plus two compulsory courses, any `NSCI`
  course), so `elective_groups`, `elective_group_courses` and `elective_group_prefixes` carry them.
- `students.name`, `curriculum_id` and `record_source` are empty at registration, because the
  student only gives a username and a password. They fill in during onboarding.
- `student_no` (the university number) is optional. Registration does not ask for it.
- `verification_codes` comes from a second migration (`add verification codes`), owned by Hassan's registration work.

## Catalog versions and effective dates

The loader refuses a file whose curriculum has no effective date. Each catalog is extracted with
its own date, taken from the document body; when the body states no year, from the year in the file
name. `--effective-from` applies to one program at a time, so `all` cannot be used for the six:

| Source | Version | Effective from | Where the date comes from |
|---|---|---|---|
| `nu-ai-bylaws-2019.pdf` | `2019` | 2019-09-01 | file name; the body states no year |
| `nu-bi-bylaws-2018.pdf` | `2018` | 2018-09-01 | file name; the body states no year |
| `nu-cs-bylaws-2017.pdf` | `2017` | 2017-09-01 | file name; the body states no year |
| `nu-ai-specification-22-23.pdf` | `2022` | 2022-09-01 | body, page 2: "Program Specification (2022/2023)" |
| `nu-bi-specification-22-23.pdf` | `2020` | 2020-09-01 | body, page 2: "Program Specification (2020/2021)" |
| `nu-cs-specification-22-23.pdf` | `2021` | 2021-09-01 | body, page 2: "last date of program specifications approval (2021/2022)" |

```bash
cd backend
python -m scripts.extract_catalog ai --effective-from 2019-09-01
python -m scripts.extract_catalog bi --effective-from 2018-09-01
python -m scripts.extract_catalog cs --effective-from 2017-09-01
python -m scripts.extract_catalog ai --specifications --effective-from 2022-09-01
python -m scripts.extract_catalog bi --specifications --effective-from 2020-09-01
python -m scripts.extract_catalog cs --specifications --effective-from 2021-09-01
python -m scripts.seed --file ../data/catalog/<generated file>.json
```

Two of the `22-23` specification files state an older cycle in their bodies, and the database
follows the body. The CS file's page-2 title line still says "(2016/2017)" and "Master of Science";
its approval year is the later, operative date, and a CS curriculum older than the 2017 bylaw would
contradict the file that carries it. The version string is the intake year, so one string is used by
`curricula.version`, the onboarding screen and the `curriculum_version` tag on that document's
chunks in the Vector DB. The extractor writes `22-23` for all three specifications today and needs
to write `2022`, `2020` and `2021` instead.

## Not covered yet

- Course offerings per term (needed for what-if plans), saved what-if plans and answer feedback reports.
  No story assigns their tables yet.
