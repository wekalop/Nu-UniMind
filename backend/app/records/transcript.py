"""Parse course results and printed totals from one NU grades report."""

import re
from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from app.core.errors import AppError
from app.records.schemas import Lecture, Transcript

MAX_TRANSCRIPT_BYTES = 5 * 1024 * 1024
COURSE_CODE = re.compile(r"\s*([A-Za-z]+)\s*(\d+[A-Za-z]*(?:/\d+[A-Za-z]*)?)\s*:")


def extract_transcript(pdf: bytes) -> Transcript:
    if len(pdf) > MAX_TRANSCRIPT_BYTES:
        raise AppError("Grades report exceeds 5 MB", status_code=413)
    try:
        reader = PdfReader(BytesIO(pdf))
        text = "\n".join(page.extract_text(extraction_mode="layout") for page in reader.pages)
        return parse_transcript(text)
    except (PyPdfError, ValueError, IndexError, KeyError, OverflowError) as exc:
        raise AppError("Cannot read this grades report. Use a text PDF.", status_code=422) from exc


def parse_transcript(text: str) -> Transcript:
    terms = set(re.findall(r"Grades Report for\s+(\d{4})/(Fall|Spring|Summer)", text))
    if len(terms) != 1:
        raise ValueError("Expected one term")
    year, season = terms.pop()
    totals = re.search(
        r"Attemp(?:t)?ed\s+([\d.]+)\s+GPA\s+Term\s+([\d.]+)\s+"
        r"Earned\s+([\d.]+)\s+Overall\s+([\d.]+)",
        text,
    )
    if not totals:
        raise ValueError("Missing grade summary")

    courses = []
    practicals = []
    columns = None
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if "Subtype" in line and "Final Grade" in line:
            columns = [
                line.index(label)
                for label in ("Subtype", "Section", "Credits", "Quality", "Final Grade")
            ]
            continue
        if not columns:
            continue
        subtype, section, credits, credits_end, final = columns
        row_type = line[subtype:section].strip()
        grade = line[final:].strip() or None
        if row_type != "Lecture" and not (row_type == "Practical" and grade):
            continue
        course = COURSE_CODE.match(line)
        if not course:
            raise ValueError("Unreadable course code")
        title = line[course.end() : subtype].strip()
        for offset in range(index + 1, len(lines)):
            continuation = lines[offset]
            if not continuation.strip() or continuation[subtype:].strip() or ":" in continuation:
                break
            title += " " + continuation.strip()
        rows = courses if row_type == "Lecture" else practicals
        rows.append(
            Lecture(
                code=f"{course[1]} {course[2]}",
                title=title.strip(),
                credits=float(line[credits:credits_end]),
                grade=grade,
            )
        )
    lecture_codes = {course.code for course in courses}
    courses.extend(row for row in practicals if row.code not in lecture_codes)
    return Transcript(
        term=f"{season} {year}",
        attempted_credits=totals[1],
        term_gpa=totals[2],
        earned_credits=totals[3],
        overall_gpa=totals[4],
        courses=courses,
    )
