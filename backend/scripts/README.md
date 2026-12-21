# Scripts

One-off commands run from the `backend/` folder, for example:

```bash
python -m scripts.ingest        # parse, tag, chunk and embed sources into the Vector DB (Farha)
python -m scripts.seed          # extract the AI 2019 bylaw and load its catalog into PostgreSQL
python -m scripts.seed_samples  # load the three sample students from data/synthetic into PostgreSQL (Marwa)
python -m scripts.seed_real_records --file <records.json>  # load self-entered records (Marwa)
```

`scripts.seed` inserts what the database is missing, so it is safe to run more than once.
`--file` picks an extracted catalog and `--dry-run` checks it without writing to the database:

```bash
python -m scripts.seed --dry-run
```

`scripts.seed_samples` loads `data/synthetic/sample-students.json` (three clearly labelled sample
students). It matches on `student_no`, so it is safe to run more than once. Run `scripts.seed`
first so the curriculum and courses exist.

```bash
python -m scripts.seed_samples --dry-run
python -m scripts.seed_samples
```

## Load self-entered student records

`scripts.seed_real_records` loads real, self-entered records supplied in a JSON file. No real
student data is committed to the repository. Run `scripts.seed` first so the program, curriculum
and course codes exist. The file describes one program/curriculum and a list of students:

```json
{
  "program": {"name": "BSc Computer Science"},
  "curriculum": {"version": "2017"},
  "students": [
    {
      "student_no": "221002446",
      "name": "Student Name",
      "record_source": "self",
      "enrollments": [
        {"code": "CSCI 101", "term": "Fall 2024", "status": "completed", "grade": "A", "credits": 3}
      ],
      "term_history": [
        {
          "term": "Fall 2024",
          "attempted_credits": 3,
          "earned_credits": 3,
          "term_gpa": 4.0,
          "overall_gpa": 4.0
        }
      ]
    }
  ]
}
```

`credits` is optional and records credits printed on the transcript; required hours stay in the
catalog. `term_history` is optional. Students are matched on `student_no`, existing students are
never overwritten, and completed courses need a grade. Run it from `backend/`:

```bash
python -m scripts.seed_real_records --file ../path/to/records.json --dry-run
python -m scripts.seed_real_records --file ../path/to/records.json
```

Scripts reuse `app.core.config` and `app.db.session`; they never read environment variables directly.

## Extract the bylaw catalogs

From `backend/`, generate AI 2019, Biomedical Informatics 2018, and Computer Science 2017.
Use `ai`, `bi`, or `cs` in place of `all` for one program.

```bash
python -m scripts.extract_catalog all
python -m scripts.seed --file ../data/catalog/nu-cs-2017.generated.json --dry-run
```

To extract the three newer curricula from the 2022–2023 specifications:

```bash
python -m scripts.extract_catalog all --specifications
python -m scripts.seed --file ../data/catalog/nu-cs-22-23.generated.json --dry-run
```

The newer files use curriculum version `22-23`. Their effective dates stay empty until confirmed.
Reported degree totals and the extracted requirement groups are listed separately when they disagree.
CS 22–23 includes a `credit_breakdown` from the page 8 subject-area summary. It totals 135 credits.
Each course has a `subject_area` based on the confirmed course grouping. The Applied Computing
courses are options for the nine-credit requirement. The three-credit General Knowledge Elective
is stored under `elective_choices` with its eligible course prefixes. The seed loader uses the
course-table groups.
For AI 22–23, Basic Computing Sciences uses 45 credits (39 compulsory and 6 elective).
Courses on page 7 use their descriptions for prerequisites. An unconfirmed prerequisite appears
as `prerequisite_status: "unconfirmed"` in the generated JSON.

The generated JSON files under `data/catalog/` record one-based PDF page numbers and list conflicts and complex prerequisites in
`review`. Check those against the bylaw before handing the file to the database team. The seed
format supports mandatory course codes. Alternatives, concurrent courses and standing
requirements stay in the original prerequisite text for review.

`elective_choices` records how many credits a student chooses, from which options, and which
track the rule applies to when relevant. For example, AI humanities needs four credits from
three listed courses. These rules are in the JSON for review and degree-audit integration.
Both AI versions use 18 Applied AI elective credits from the curriculum summary. The listed
compulsory courses add up to 27 credits, giving the stated 45-credit requirement. The elective
table's 15-credit instruction is retained in the review notes.

AI 2019 uses the existing seed's effective date. For other curricula, pass
`--effective-from YYYY-MM-DD` with the program once the date is confirmed.
Loading several programs together also needs a database decision. The current schema shares course
credits and prerequisite links by course code across curricula. For example, `ENGL 101` has
3 credits in the CS extract and 0 in the existing AI seed.

## Backup and restore (PostgreSQL)

Run these from the repository root. They use the `db` container and the Postgres
settings already configured for that environment (`POSTGRES_USER` / `POSTGRES_DB`).

### Backup

```bash
docker compose exec -T db sh -lc 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > unimind.backup
```

This creates a custom-format dump file (`unimind.backup`) on your machine.

### Restore

Restore into an existing (empty or target) database. This is destructive for
conflicting data, so only run it when you intend to replace the target DB
contents.

```bash
docker compose exec -T db sh -lc 'pg_restore --clean --if-exists --no-owner --no-privileges -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < unimind.backup
```

If you need a clean local database first (this deletes local DB/Vector volumes):

```bash
docker compose down -v
docker compose up --build
```

Then run the restore command again after the `db` service is healthy.

### Staging / production

Use the same commands with the environment compose file and env file, for example:

```bash
docker compose -f docker-compose.yml --env-file .env.staging exec -T db sh -lc 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > unimind-staging.backup
```

Do not commit backup files or `.env*` secrets.
