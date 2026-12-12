"""Extract ITCS bylaws and curriculum specifications into catalog seed files."""

import argparse
import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from pypdf import PdfReader

DATA = Path(__file__).resolve().parents[2] / "data"
PROGRAMS = {
    "ai": ("Artificial Intelligence", "2019", 18, 23),
    "bi": ("Biomedical Informatics", "2018", 19, 24),
    "cs": ("Computer Science", "2017", 19, 24),
}
GENERAL = "University General Education Requirements"
GROUPS = {
    GENERAL.upper(): GENERAL,
    "COMPUTER SCIENCE CORE REQUIREMENTS": "Computer Science Core Requirements",
    "COMPUTER SCIENCE ELECTIVE COURSES": "Computer Science Electives",
}
BI_GROUPS = {
    GENERAL.upper(): GENERAL,
    "PROGRAM CORE REQUIREMENTS": "Program Core Requirements",
    "SPECIALTY SPECIFIC ELECTIVE COURSES": "Program Electives",
    "GENERAL ELECTIVE COURSES": "Program Electives",
}
CODE = r"[A-Z]{3,4}\s*\d{3}[A-Z]?"
HEADING = re.compile(rf"^({CODE})\s*:\s*\(([0-9]+|O)(?:\s*CH)?\)\s*(.+?)\s*:?$", re.I)
TABLE_CODE = re.compile(rf"^ {{0,15}}\*?({CODE})\b *", re.MULTILINE | re.IGNORECASE)
PREREQUISITE = re.compile(r"^(?:PR|Prerequisites?)\s*:\s*(.*)$", re.IGNORECASE)
CONTINUATION = re.compile(r"^(?:and|or)\s+", re.IGNORECASE)
COMPLEX_RULE = re.compile(
    r"\b(or|concurrent|all\s+core|core math|completion|senior standing)\b", re.I
)
AI_CREDITS = re.compile(r"(?<=  )(?:\d+(?:\.\d+)? {2,}){2,3}(\d+)(?: {2,}(.*))?$")

SPEC_VERSION = "22-23"
APPLIED_AI = "Applied Artificial Intelligence and Computing Sciences"
# Page number followed by the start columns for title, contact hours, credits and prerequisites.
SPEC_COLUMNS = {
    "ai": {7: (17, 52, 86, 104), 8: (19, 56, 96, 109), 9: (20, 57, 98, 111)},
    "bi": {
        9: (24, 67, 100, 114),
        11: (21, 59, 88, 100),
        12: (22, 61, 91, 104),
        13: (23, 65, 96, 109),
        14: (25, 66, 94, 106),
    },
    "cs": {8: (27, 60, 90, 104), 9: (29, 65, 95, 110), 10: (29, 64, 95, 111), 11: (16, 49, 74, 84)},
}
SPEC_REQUIREMENTS = {
    "ai": [
        (GENERAL, 14, 7),
        ("Basic Sciences and Mathematics", 22, 6),
        ("Basic Computing Sciences", 45, 6),
        (APPLIED_AI, 45, 8),
        ("Industrial/Research Training and Graduation Project", 10, 6),
    ],
    "bi": [(GENERAL, 37, 14), ("Program Core Requirements", 73, 14), ("Program Electives", 12, 14)],
    "cs": [
        (GENERAL, 46, 8),
        ("Computer Science Core Requirements", 52, 10),
        ("Training", 5, 10),
        ("Projects", 4, 10),
        ("Computer Science Electives", 9, 11),
    ],
}
SPEC_TOTALS = {"ai": (136, 6), "bi": (122, 14), "cs": (135, 8)}
CS_SUBJECT_AREAS = {
    "language, humanities and social sciences": "Language, Humanities and Social Sciences",
    "mathematics & basic sciences": "Mathematics & Basic Sciences",
    "basic computing sciences": "Basic Computing Sciences",
    "applied computing sciences": "Applied Computing Sciences",
    "projects": "Projects",
    "training": "Training",
    "(institution character identifying subjects)": "Institution Character Identifying Subjects",
}
CS_TABLE_SUBJECT_AREAS = {
    "Computer Science Core Requirements": CS_SUBJECT_AREAS["basic computing sciences"],
    "Computer Science Electives": CS_SUBJECT_AREAS["applied computing sciences"],
    "Projects": CS_SUBJECT_AREAS["projects"],
    "Training": CS_SUBJECT_AREAS["training"],
}
CS_GENERAL_ED_SUBJECT_AREAS = {
    "ENGL": CS_SUBJECT_AREAS["language, humanities and social sciences"],
    "HUMA": CS_SUBJECT_AREAS["language, humanities and social sciences"],
    "MATH": CS_SUBJECT_AREAS["mathematics & basic sciences"],
    "PHYS": CS_SUBJECT_AREAS["mathematics & basic sciences"],
    "ECEN": CS_SUBJECT_AREAS["mathematics & basic sciences"],
    "SSCI": CS_SUBJECT_AREAS["(institution character identifying subjects)"],
    "NSCI": CS_SUBJECT_AREAS["(institution character identifying subjects)"],
}
SPEC_HEADINGS = {
    "ai": {
        "Physics 4 credit hours": "Basic Sciences and Mathematics",
        "Basic Computing Sciences": "Basic Computing Sciences",
        APPLIED_AI: APPLIED_AI,
    },
    "bi": {
        "Core Computer Science": "Program Core Requirements",
        "General Elective Requirements": "Program Electives",
    },
    "cs": {
        "Computer Science Core": "Computer Science Core Requirements",
        "Training 5 credits": "Training",
        "Projects 4 credits": "Projects",
        "Computer Science General Track Elective": "Computer Science Electives",
    },
}
SPEC_CODE = re.compile(rf"^ {{0,9}}\*?({CODE})\b", re.IGNORECASE)

# The course tables and descriptions disagree on these credits. The table values are used.
TABLE_CREDITS = {
    "MATH 001": (3, 20),
    "CSCI 221": (3, 20),
    "CSCI 221L": (0, 20),
    "CSCI 490": (2, 21),
}
TABLE_RULES = {
    "MATH 001": ("Only for students without advanced secondary-school mathematics", 20),
    "ENGL 101": ("English 101 Placement", 19),
    "PHYS 101": ("MATH 111 or concurrent", 19),
    "CSCI 221": ("PHYS 101 or concurrent", 20),
    "CSCI 459": ("Senior Standing", 23),
    "CSCI 469": ("Senior Standing", 24),
    "CSCI 479": ("Senior Standing", 22),
    "CSCI 490": ("Senior Standing", 21),
}
TABLE_DISAGREEMENTS = {
    "CSCI 313": (21, "Table lists MATH 217; description on page 39 lists CSCI 217."),
    "CSCI 456": (22, "Table lists both courses; description on page 42 gives alternatives."),
    "CSCI 463": (21, "Listed with core courses in the table and electives on page 43."),
}


def normalize_code(code: str) -> str:
    return re.sub(r"(?<=[A-Z])\s*(?=\d)", " ", code.upper())


def course_rows(
    pages: list[str],
    review: list[dict[str, Any]],
    first_page: int = 1,
    groups: dict[str, str] = GROUPS,
) -> list[dict[str, Any]]:
    courses = []
    group = None
    course = None
    reading_rule = False
    for page, text in enumerate(pages, first_page):
        for line in (" ".join(raw.split()) for raw in text.splitlines()):
            if not line or re.match(r"^-\s*\d+\s*-", line):
                continue
            if line == "APPENDICES":
                return courses
            if line in groups:
                group = groups[line]
                course = None
            elif group and (heading := HEADING.fullmatch(line)):
                code, credits, title = heading.groups()
                course = {
                    "code": normalize_code(code),
                    "title": title.rstrip(":"),
                    "credits": int(credits.upper().replace("O", "0")),
                    "requirement": group,
                    "prerequisites": [],
                    "page": page,
                }
                courses.append(course)
            elif course is not None and (rule := PREREQUISITE.fullmatch(line)):
                course["prerequisite_text"] = rule[1]
                course["prerequisite_page"] = page
                reading_rule = True
                continue
            elif reading_rule and course is not None and CONTINUATION.match(line):
                course["prerequisite_text"] += " " + line
                continue
            elif group and re.match(rf"^{CODE}\s*:", line):
                review.append({"page": page, "issue": "Unreadable course heading", "text": line})
                course = None
            reading_rule = False
    return courses


def ai_table(layouts, first_page, review):
    courses = []
    requirements = []
    group = None
    course = None
    pending = None
    for page, text in enumerate(layouts, first_page):
        for line in text.splitlines():
            label = line.strip()
            if match := re.fullmatch(r"(.+?) \((\d+) credit hours\)", label):
                group = match[1].replace(" & ", " and ")
                requirements.append({"name": group, "min_credits": int(match[2]), "page": page})
                course = None
                pending = None
                continue
            if label.startswith(("Compulsory:", "Choose ", "Elective ")):
                course = None
                pending = None
                continue
            credits = AI_CREDITS.search(line)
            if row := TABLE_CODE.match(line):
                title, *tail = re.split(
                    r" {2,}",
                    line[row.end() : credits.start() if credits else None].strip(),
                    maxsplit=1,
                )
                value = credits or pending
                course = {
                    "code": normalize_code(row[1]),
                    "title": title,
                    "credits": int(value[1]) if value else None,
                    "requirement": group,
                    "page": page,
                    "prerequisites": [],
                }
                courses.append(course)
                rule = " ".join(part for part in (value[2] if value else None, *tail) if part)
                if rule:
                    course.update(prerequisite_text=rule.strip(), prerequisite_page=page)
                pending = None
            elif credits and line[: credits.start()].isspace():
                pending = credits
            elif course and label and not label.isdecimal():
                indent = len(line) - len(line.lstrip())
                if 10 <= indent < 40 and not re.search(r"[\u0600-\u06ff]", label):
                    title, *tail = re.split(r" {2,}", label, maxsplit=1)
                    course["title"] += " " + title
                    if tail and course.get("prerequisite_text"):
                        course["prerequisite_text"] += " " + tail[0]
                elif indent >= 75 and course.get("prerequisite_text") and label.isascii():
                    course["prerequisite_text"] += " " + label
    for course in courses:
        if course["credits"] is None or not course["title"]:
            review.append(
                {"code": course["code"], "page": course["page"], "issue": "Unreadable table row"}
            )
    return [c for c in courses if c["credits"] is not None and c["title"]], requirements


BI_TABLE_ONLY = {
    "ENGL 100": ("Intensive English", 0, GENERAL, 19, ""),
    "CSCI 419": (
        "Theory of Computing",
        3,
        "Program Core Requirements",
        21,
        "CSCI 207 and MATH 211",
    ),
    "CSCI 496": ("Senior Project II", 2, "Program Core Requirements", 22, "CSCI 495"),
    "CSCI 479": (
        "Selected Topics in Computer Science",
        3,
        "Program Electives",
        23,
        "Senior Standing",
    ),
    "BMD 425": ("Bioinformatics Seminar", 3, "Program Electives", 24, "CSCI 471"),
    "BMD 427": ("Applied Bioinformatics", 3, "Program Electives", 24, "CSCI 471"),
}


def description_catalog(pages, layouts, table_start, table_end, program, review):
    groups = GROUPS if program == "cs" else BI_GROUPS
    start = next(
        (
            index
            for index, text in enumerate(pages)
            if any(line.strip() == "COURSE DESCRIPTIONS" for line in text.splitlines())
        ),
        None,
    )
    if start is None:
        raise ValueError("Could not find the course descriptions")
    courses = course_rows(pages[start:], review, first_page=start + 1, groups=groups)
    supplements = (
        {"ENGL 100": ("Intensive English", 0, GENERAL, 19, "")}
        if program == "cs"
        else BI_TABLE_ONLY
    )
    for code, (title, credits, group, page, rule) in supplements.items():
        courses.append(
            {
                "code": code,
                "title": title,
                "credits": credits,
                "requirement": group,
                "prerequisites": [],
                "page": page,
                "prerequisite_text": rule,
                "prerequisite_page": page,
            }
        )

    names = list(dict.fromkeys(groups.values()))
    summary = {}
    for line in pages[table_end - 1].splitlines():
        label, _, credits = line.strip().rpartition(" ")
        if credits.isdecimal():
            summary[label.strip().casefold()] = int(credits)
    requirements = [
        {"name": name, "min_credits": summary[name.casefold()], "page": table_end} for name in names
    ]
    known = {course["code"] for course in courses}
    table_codes = {}
    for page, layout in enumerate(layouts, table_start):
        for code in map(normalize_code, TABLE_CODE.findall(layout)):
            table_codes.setdefault(code, page)
    for code in sorted(table_codes.keys() - known):
        review.append(
            {"code": code, "page": table_codes[code], "issue": "Table row was not extracted"}
        )
    if program == "cs":
        apply_cs_table_notes(courses, review)
    else:
        apply_bi_table_notes(courses, table_codes, review)
    return courses, requirements


def apply_cs_table_notes(courses, review):
    for course in courses:
        code = course["code"]
        if code in TABLE_DISAGREEMENTS:
            page, issue = TABLE_DISAGREEMENTS[code]
            review.append({"code": code, "page": page, "issue": issue})
        if code == "CSCI 463":
            course["requirement"] = GROUPS["COMPUTER SCIENCE CORE REQUIREMENTS"]
            course["requirement_page"] = 21
        if code in TABLE_CREDITS:
            credits, page = TABLE_CREDITS[code]
            if credits != course["credits"]:
                review.append(
                    {
                        "code": code,
                        "page": page,
                        "issue": (
                            f"Course table has {credits} credits; description on page "
                            f"{course['page']} has {course['credits']}."
                        ),
                    }
                )
                course["credits"] = credits
                course["credits_page"] = page
        if code in TABLE_RULES:
            course["prerequisite_text"], course["prerequisite_page"] = TABLE_RULES[code]


def apply_bi_table_notes(courses, table_codes, review):
    core = "Program Core Requirements"
    for course in courses:
        code = course["code"]
        if code in {"PHYS 101", "MATH 211", "MATH 301", "MATH 303"}:
            course.update(requirement=GENERAL, requirement_page=20)
        elif code in {"BMD 101", "BMD 102", "BMD 103", "BMD 404"}:
            course.update(requirement=core, requirement_page=table_codes[code])
        elif code == "CSCI 315":
            course.update(requirement="Program Electives", requirement_page=23)
        if code == "CSCI 495":
            course.update(title="Senior Project I", credits=2, credits_page=22)
        if code in {"CSCI 472", "CSCI 490"}:
            rule = "MATH 303 Numerical Methods" if code == "CSCI 472" else "Senior Standing"
            course.update(prerequisite_text=rule, prerequisite_page=22)
        if code in {"ENGL 101", "ENGL 102"}:
            review.append(
                {"code": code, "page": 19, "issue": "Table lists 1 credit; description lists 0."}
            )
            course.update(credits=1, credits_page=19)
        if code not in table_codes:
            review.append(
                {
                    "code": code,
                    "page": course["page"],
                    "issue": "Check course description against the course tables.",
                }
            )
    review.append(
        {"page": 24, "issue": "The summary gives 37 general education credits; page 19 gives 40."}
    )
    review.append(
        {
            "code": "CSCI 313",
            "page": 23,
            "issue": "Also listed as an elective; kept in core as shown on page 21.",
        }
    )
    review.append(
        {
            "code": "CSCI 495",
            "page": 22,
            "issue": "Review project credits and split against the description on page 36.",
        }
    )


def resolve_prerequisites(courses, review, program):
    known = {course["code"] for course in courses}
    for course in courses:
        code = course["code"]
        rule = course.get("prerequisite_text", "")
        if program == "ai" and code == "AIS 496" and "CSCI 495" in rule:
            review.append(
                {
                    "code": code,
                    "page": course["prerequisite_page"],
                    "issue": "Table says CSCI 495; uses AIS 495 (Senior Project I).",
                }
            )
            rule = rule.replace("CSCI 495", "AIS 495")
        codes = list(dict.fromkeys(normalize_code(ref) for ref in re.findall(CODE, rule, re.I)))
        unresolved = [ref for ref in codes if ref not in known or ref == code]
        alternative = re.search(r"\b(?:or|concurrent)\b", rule, re.I)
        if (
            rule
            and rule.casefold() != "none"
            and (unresolved or not codes or COMPLEX_RULE.search(rule))
        ):
            review.append(
                {
                    "code": code,
                    "page": course["prerequisite_page"],
                    "issue": "Prerequisite rule needs review",
                    "text": rule,
                }
            )
        if not alternative:
            course["prerequisites"] = [ref for ref in codes if ref not in unresolved]


def specification_rows(reader, program, review):
    courses = {}
    group = GENERAL
    current = pending = None
    for page, (title_col, contact_col, credit_col, rule_col) in SPEC_COLUMNS[program].items():
        layout = reader.pages[page - 1].extract_text(extraction_mode="layout") or ""
        # Three course codes on AI page 7 wrap inside their cells.
        layout = re.sub(
            r"^((?:COMM|PHYS|ECEN)) {4}(.*)\n(\d{3})(.*)$",
            lambda m: f"{(m[1] + ' ' + m[3]).ljust(8)}{m[2]}\n{' ' * 3}{m[4]}",
            layout,
            flags=re.MULTILINE,
        )
        for line in layout.splitlines():
            label = " ".join(line.split())
            if not label or label.isdecimal():
                continue
            if label.lower().startswith("program admission requirements"):
                break
            if program == "ai" and page == 7 and label.startswith("Mathematics 21 credit"):
                break
            heading = next(
                (
                    name
                    for prefix, name in SPEC_HEADINGS[program].items()
                    if label.startswith(prefix)
                ),
                None,
            )
            if program == "ai" and label.startswith("Course Code") and "Weekly" in label:
                heading = "Industrial/Research Training and Graduation Project"
                credit_col, rule_col = 109, 121
            if heading or label.startswith(
                (
                    "Course Code",
                    "University General Education",
                    "NSCI, SSCI",
                    "HUMA***",
                    "Elective Applied Artificial Intelligence",
                )
            ):
                group = heading or group
                current = pending = None
                continue
            match = SPEC_CODE.match(line)
            prefix = line[:title_col].strip()
            if prefix and not match and not re.fullmatch(r"\([A-Z]{3,4}\s*\d{3}\)", prefix):
                continue
            if program == "cs" and page == 10 and label == "Project Management":
                continue
            if (
                not match
                and current is None
                and pending is None
                and page == min(SPEC_COLUMNS[program])
            ):
                continue
            title = line[title_col:contact_col].strip()
            credit_text = line[credit_col - 1 : rule_col - 1].strip()
            credits = int(credit_text) if credit_text.isdecimal() else None
            rule = "" if program == "ai" and page == 7 else line[rule_col - 1 :].strip()
            if match:
                code = normalize_code(match[1])
                current = {
                    "title": "",
                    "credits": None,
                    "prerequisite_text": "",
                    "code": code,
                    "requirement": group,
                    "page": page,
                    "prerequisites": [],
                }
                if pending and credits is None:
                    current.update(pending)
                pending = None
                if code in courses:
                    review.append(
                        {
                            "code": code,
                            "page": page,
                            "issue": "Also listed in another group. Kept the first listing.",
                        }
                    )
                else:
                    courses[code] = current
            elif credits is not None and (current is None or current["credits"] is not None):
                pending = {"title": "", "credits": None, "prerequisite_text": ""}
            row = pending if pending is not None else current
            if row is None:
                continue
            if title and re.search(r"[A-Za-z]", title):
                row["title"] = " ".join(filter(None, [row["title"], title]))
            if credits is not None:
                row["credits"] = credits
            if rule and re.search(r"[A-Za-z]", rule):
                row["prerequisite_text"] = " ".join(filter(None, [row["prerequisite_text"], rule]))
                row.setdefault("prerequisite_page", page)
    return courses


def apply_ai_spec_descriptions(reader, courses, review):
    descriptions = [page.extract_text() or "" for page in reader.pages[13:18]]
    rows = course_rows(
        descriptions,
        review,
        first_page=14,
        groups={
            "ENGLISH AND COMMUNICATION COURSES": GENERAL,
            "BASIC SCIENCES & MATHEMATICS COURSES": "Basic Sciences and Mathematics",
        },
    )
    by_code = {course["code"]: course for course in rows}
    math = {code: course for code, course in by_code.items() if code.startswith("MATH ")}
    courses.update(math)
    for code, course in courses.items():
        if course["page"] != 7 and code not in math:
            continue
        description = by_code.get(code, {})
        if description.get("prerequisite_text"):
            course["prerequisite_text"] = description["prerequisite_text"]
            course["prerequisite_page"] = description["prerequisite_page"]
        else:
            course["prerequisite_status"] = "unconfirmed"

    # The project description spans two semesters and does not state a formal prerequisite.
    if "AIS 496" in courses:
        project = courses["AIS 496"]
        if "CSCI 495" in project.get("prerequisite_text", ""):
            project.pop("prerequisite_text")
            project.pop("prerequisite_page")
            project["prerequisite_status"] = "unconfirmed"
            review.append(
                {
                    "code": "AIS 496",
                    "page": 26,
                    "issue": "Project description leaves the prerequisite unconfirmed.",
                }
            )

    review.extend(
        [
            {
                "page": 7,
                "issue": (
                    "Prerequisites for page 7 use the course descriptions. "
                    "Courses without an explicit rule are marked unconfirmed."
                ),
            },
            {
                "page": 6,
                "issue": (
                    "Basic Computing Sciences uses the confirmed 45 credits "
                    "(39 compulsory and 6 elective). Page 8 lists 42."
                ),
            },
        ]
    )


def specification_catalog(reader, program, review):
    courses = specification_rows(reader, program, review)
    if program == "ai":
        apply_ai_spec_descriptions(reader, courses, review)
        for code in ("CSCI 304", "AIS 462"):
            if code in courses:
                courses[code]["title"] = courses[code]["title"].removesuffix(" 3")
    elif program == "bi":
        courses["SSCI 101"].update(credits=2, title="Selected Topics in Egyptian & Arab Heritage")
        review.append(
            {
                "page": 14,
                "issue": "The final summary gives 37 general education credits; page 9 gives 40.",
            }
        )
        review.append(
            {
                "page": 9,
                "issue": "Review Arabic placement conditions for ENGL 100, BMD 001 and BMD 002.",
            }
        )
    else:
        review.append(
            {
                "page": 10,
                "issue": "Project Management lacks a readable course code or credits.",
            }
        )
    requirements = [
        {"name": name, "min_credits": credits, "page": page}
        for name, credits, page in SPEC_REQUIREMENTS[program]
    ]
    total, total_page = SPEC_TOTALS[program]
    if program == "cs":
        for course in courses.values():
            area = CS_TABLE_SUBJECT_AREAS.get(course["requirement"])
            if course["requirement"] == GENERAL:
                area = CS_GENERAL_ED_SUBJECT_AREAS.get(course["code"].split()[0])
            course["subject_area"] = area
    elif (listed := sum(group["min_credits"] for group in requirements)) != total:
        review.append(
            {
                "page": total_page,
                "issue": (
                    f"The listed groups sum to {listed}. "
                    f"The specification states {total} credits for the degree."
                ),
            }
        )
    readable = []
    for code, course in courses.items():
        if course["title"] and course["credits"] is not None:
            readable.append(course)
        else:
            review.append(
                {
                    "code": code,
                    "page": course["page"],
                    "issue": "Unreadable course title or credits",
                }
            )
    return readable, requirements, total, total_page


def cs_credit_breakdown(reader: PdfReader, page: int, total: int) -> list[dict[str, Any]]:
    layout = reader.pages[page - 1].extract_text(extraction_mode="layout") or ""
    breakdown = []
    for line in layout.splitlines():
        fields = re.split(r"\s{2,}", line.strip())
        if len(fields) < 3 or not fields[1].isdecimal():
            continue
        if name := CS_SUBJECT_AREAS.get(fields[0].casefold()):
            breakdown.append({"name": name, "credits": int(fields[1]), "page": page})
    if len(breakdown) != len(CS_SUBJECT_AREAS) or sum(row["credits"] for row in breakdown) != total:
        raise ValueError("Could not reconcile the CS specification's subject-area credit summary")
    return breakdown


def elective_table_codes(
    reader: PdfReader, first_page: int, last_page: int, heading: str, stop: str = ""
) -> list[str]:
    codes = []
    started = False
    for page in reader.pages[first_page - 1 : last_page]:
        layout = page.extract_text(extraction_mode="layout") or ""
        for line in layout.splitlines():
            line_text = " ".join(line.split()).casefold()
            if not started:
                started = heading.casefold() in line_text
            elif stop and stop.casefold() in line_text:
                return list(dict.fromkeys(codes))
            elif match := TABLE_CODE.match(line):
                codes.append(normalize_code(match[1]))
    return list(dict.fromkeys(codes))


def elective_choices(reader: PdfReader, program: str, specification: bool) -> list[dict[str, Any]]:
    if program == "ai":
        general_page, computing_page, applied_page = (7, 8, 9) if specification else (18, 21, 22)
        return [
            {
                "name": "Humanities",
                "required_credits": 4,
                "course_codes": ["HUMA 101", "HUMA 102", "HUMA 103"],
                "page": general_page,
            },
            {
                "name": "Social Sciences",
                "required_credits": 4,
                "course_codes": ["SSCI 101", "SSCI 102", "SSCI 103", "COMM 401"],
                "page": general_page,
            },
            {
                "name": "Elective Computing Sciences",
                "required_credits": 6,
                "course_codes": elective_table_codes(
                    reader,
                    computing_page,
                    computing_page,
                    "Elective Computing Sciences",
                    APPLIED_AI,
                ),
                "page": 6 if specification else computing_page,
            },
            {
                "name": "Elective Applied Artificial Intelligence and Computing Sciences",
                "required_credits": 18,
                "course_codes": elective_table_codes(
                    reader,
                    applied_page,
                    applied_page,
                    "Elective Applied Artificial",
                    "Weekly Student"
                    if specification
                    else "Industrial/Research Training and Graduation Project",
                ),
                "page": 6 if specification else 17,
                "options_page": applied_page,
            },
        ]
    if program == "bi":
        general_page, specialty_page, end = (12, 13, 14) if specification else (22, 23, 24)
        return [
            {
                "name": "General Electives",
                "required_credits": 3,
                "required_courses": 1,
                "course_codes": elective_table_codes(
                    reader,
                    general_page,
                    specialty_page,
                    "General Elective Requirements",
                    "Specialty Specific Elective Requirements",
                ),
                "page": general_page,
            },
            {
                "name": "Specialty Specific Electives",
                "required_credits": 9,
                "required_courses": 3,
                "course_codes": elective_table_codes(
                    reader, specialty_page, end, "Specialty Specific Elective Requirements"
                ),
                "page": specialty_page,
            },
        ]

    general_knowledge = {
        "name": "General Knowledge Elective",
        "required_credits": 3,
        "eligible_course_prefixes": ["NSCI", "SSCI", "HUMA"],
        "page": 10 if specification else 19,
    }
    if specification:
        general_knowledge["subject_area"] = CS_SUBJECT_AREAS[
            "(institution character identifying subjects)"
        ]
        return [
            general_knowledge,
            {
                "name": "Computer Science General Track Electives",
                "required_credits": 9,
                "course_codes": elective_table_codes(
                    reader,
                    11,
                    11,
                    "Computer Science General Track Elective Requirements",
                    "Program admission requirements",
                ),
                "subject_area": CS_SUBJECT_AREAS["applied computing sciences"],
                "page": 11,
            },
        ]
    return [
        general_knowledge,
        {
            "name": "Computer Science General Track Electives",
            "track": "General",
            "required_credits": 12,
            "course_codes": elective_table_codes(
                reader,
                21,
                22,
                "Computer Science General Track Elective Requirements",
                "Computer Science Media Informatics Requirements",
            ),
            "page": 21,
        },
        {
            "name": "Media Informatics Track Electives",
            "track": "Media Informatics",
            "required_credits": 6,
            "course_codes": elective_table_codes(
                reader,
                23,
                23,
                "Media Informatics Track 6 Credit Hours elective",
                "Computer Science Big Data Requirements",
            ),
            "compulsory_course_codes": ["CSCI 451", "CSCI 452"],
            "page": 23,
        },
        {
            "name": "Big Data Track Electives",
            "track": "Big Data",
            "required_credits": 6,
            "course_codes": elective_table_codes(
                reader, 23, 24, "Big Data Track 6 Credit Elective requirements"
            ),
            "compulsory_course_codes": ["CSCI 461", "CSCI 467"],
            "page": 23,
        },
    ]


def source_path(program: str, specification: bool = False) -> Path:
    if specification:
        return DATA / "sources/specifications" / f"nu-{program}-specification-{SPEC_VERSION}.pdf"
    return DATA / "sources/bylaws" / f"nu-{program}-bylaws-{PROGRAMS[program][1]}.pdf"


def extract_catalog(
    program: str,
    pdf: Path | None = None,
    effective_from: date | None = None,
    *,
    specification: bool = False,
) -> dict[str, Any]:
    name, version, first, last = PROGRAMS[program]
    source = source_path(program, specification)
    reader = PdfReader(pdf or source)
    review = []
    if specification:
        version = SPEC_VERSION
        courses, requirements, total, total_page = specification_catalog(reader, program, review)
    else:
        layouts = [
            reader.pages[i].extract_text(extraction_mode="layout") or ""
            for i in range(first - 1, last)
        ]
        if program == "ai":
            courses, requirements = ai_table(layouts, first, review)
            effective_from = effective_from or date(2019, 9, 1)
        else:
            pages = [page.extract_text() or "" for page in reader.pages]
            courses, requirements = description_catalog(
                pages, layouts, first, last, program, review
            )
        total = sum(group["min_credits"] for group in requirements)
        total_page = 17 if program == "ai" else last
    if not courses or not requirements:
        raise ValueError(f"Could not extract the {name} catalog")
    resolve_prerequisites(courses, review, program)
    catalog = {
        "source": f"data/{source.relative_to(DATA).as_posix()}",
        "faculty": "Faculty of Information Technology and Computer Science",
        "program": {
            "name": f"BSc {name}",
            "total_credits": total,
            "page": total_page,
        },
        "curriculum": {
            "version": version,
            "effective_from": (effective_from.isoformat() if effective_from else None),
            "page": 2 if specification else 1,
        },
        "requirements": requirements,
        "courses": courses,
        "review": review,
        "elective_choices": elective_choices(reader, program, specification),
    }
    if specification and program == "cs":
        catalog["credit_breakdown"] = cs_credit_breakdown(reader, total_page, total)
    if program == "ai":
        review.append(
            {
                "page": 9 if specification else 22,
                "issue": (
                    "The Applied AI table says to choose 15 elective credits and labels "
                    "the compulsory block 30. The nine listed compulsory courses total 27. "
                    "The curriculum summary sets 27 compulsory and 18 elective credits out of 45."
                ),
            }
        )
        if specification:
            review.append(
                {
                    "page": 8,
                    "issue": (
                        "The Computing course table says to choose 3 credits. The confirmed "
                        "45-credit group and the page 6 summary use 39 compulsory and 6 elective."
                    ),
                }
            )
    return catalog


def main() -> None:
    from scripts.seed import validate

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", choices=[*PROGRAMS, "all"])
    parser.add_argument(
        "--specifications", action="store_true", help="Extract the 2022–2023 curricula"
    )
    parser.add_argument("--pdf", type=Path, help="Use a local copy of the selected PDF")
    parser.add_argument("--output", type=Path, help="Write to a custom file for one program")
    parser.add_argument("--effective-from", type=date.fromisoformat, metavar="YYYY-MM-DD")
    args = parser.parse_args()
    if args.program == "all" and (args.pdf or args.output or args.effective_from):
        parser.error("Select one program to override its PDF, output or effective date.")
    programs = PROGRAMS if args.program == "all" else [args.program]
    catalogs = {
        program: extract_catalog(
            program, args.pdf, args.effective_from, specification=args.specifications
        )
        for program in programs
    }
    for catalog in catalogs.values():
        validate(catalog)
    for program, catalog in catalogs.items():
        version = catalog["curriculum"]["version"]
        output = args.output or DATA / "catalog" / f"nu-{program}-{version}.generated.json"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"{output}: {len(catalog['courses'])} courses, {len(catalog['review'])} review items")


if __name__ == "__main__":
    main()
