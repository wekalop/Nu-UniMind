"""The student's academic record as text for the Academic Assistant's prompt.

Every figure comes from the graduation audit and the study plan, so the chat always agrees with
the Home and My Academics pages and the LLM never has to calculate one.
"""

from app.audit.schemas import AuditCourse, GraduationAudit, RequirementAudit
from app.planner.schemas import StudyPlan


# Courses as "CSCI 101 Intro (3 cr, A, Fall 2023); ...", or "none".
def _courses(courses: list[AuditCourse]) -> str:
    lines = []
    for course in courses:
        details = [f"{course.credits} cr", course.grade, course.term]
        lines.append(f"{course.code} {course.title} ({', '.join(d for d in details if d)})")
    return "; ".join(lines) or "none"


# Whether a course is required, rather than one option of an elective choice.
def _is_required(course: AuditCourse, group: RequirementAudit) -> bool:
    return course.elective is None or any(course.code in e.compulsory for e in group.electives)


# Required and taken courses by code prefix, so "all the maths courses" never mixes subjects.
def _subjects(audit: GraduationAudit) -> list[str]:
    subjects: dict[str, dict[str, list[str]]] = {}
    for group in audit.requirements:
        for course in group.courses:
            if course.state != "not_taken" or _is_required(course, group):
                states = subjects.setdefault(course.code.split()[0], {})
                states.setdefault(course.state, []).append(f"{course.code} {course.title}")
    labels = [
        ("passed", "passed"),
        ("in_progress", "in progress"),
        ("failed", "failed, to retake"),
        ("not_taken", "still required"),
    ]
    return [
        f"  {prefix}: "
        + ". ".join(f"{label}: {', '.join(states[key])}" for key, label in labels if key in states)
        for prefix, states in sorted(subjects.items())
    ]


# One requirement group: its credits, its required courses by state, and its elective choices.
# Electives are kept apart so an elective not taken is never read as a missing course.
def _requirement(group: RequirementAudit) -> list[str]:
    required = [c for c in group.courses if _is_required(c, group)]
    lines = [
        f"{group.name}: {group.status.replace('_', ' ')}, {group.earned_credits} of "
        f"{group.required_credits} credits earned, {group.in_progress_credits} in progress"
    ]
    for label, state in [
        ("passed", "passed"),
        ("in progress", "in_progress"),
        ("failed, to retake", "failed"),
        ("not taken yet", "not_taken"),
    ]:
        if courses := [c for c in required if c.state == state]:
            lines.append(f"  Required courses {label}: {_courses(courses)}")
    for choice in group.electives:
        if choice.required_courses is not None:
            need = f"choose {choice.required_courses} courses, {choice.earned_courses} passed"
        else:
            need = f"{choice.earned_credits} of {choice.required_credits} credits earned"
        lines.append(
            f"  Elective choice {choice.name}: {choice.status.replace('_', ' ')}, {need}, "
            f"{choice.in_progress_credits} credits in progress"
        )
        options = [c for c in group.courses if c.elective == choice.name and c not in required]
        taken = [c for c in options if c.state in ("passed", "in_progress")]
        if taken:
            lines.append(f"    Taken: {_courses(taken)}")
        if choice.status != "complete":
            left = [c for c in options if c.state in ("not_taken", "failed")]
            lines.append(f"    Options, not all needed: {_courses(left)}")
    return lines


# The whole record: GPA, credits, each requirement, then the estimated plan.
def record_text(audit: GraduationAudit, plan: StudyPlan) -> str:
    credits, gpa = audit.credits, audit.gpa
    remaining = max(credits.required_credits - credits.earned_credits, 0)
    if gpa.gpa is None:
        gpa_line = "Cumulative GPA: no graded courses yet"
    else:
        meets = "meets" if gpa.meets_minimum else "is below"
        gpa_line = (
            f"Cumulative GPA: {gpa.gpa:.2f} over {gpa.graded_credits} graded credits "
            f"({meets} the {gpa.minimum:.2f} graduation minimum)"
        )
    lines = [
        f"Program: {audit.program}, {audit.curriculum_version} curriculum"
        + (
            " (sample record, not the student's real one)"
            if audit.record_source == "sample"
            else ""
        ),
        gpa_line,
        f"Credits: {credits.earned_credits} earned of {credits.required_credits} required, "
        f"{credits.in_progress_credits} in progress, {remaining} not earned yet",
        f"Registration limit at this GPA: {plan.max_credits} credits in Fall or Spring, "
        f"{plan.summer_max_credits} in a summer term",
        f"Graduation requirements ({len(audit.requirements)} groups):",
    ]
    for group in audit.requirements:
        lines += _requirement(group)

    lines += ["Courses by subject (elective options not included):", *_subjects(audit)]
    lines.append("Estimated study plan (" + " ".join(plan.assumptions) + ")")
    for term in plan.terms:
        courses = "; ".join(
            f"{c.code} {c.title}" if c.code else f"{c.title} ({c.credits} cr)" for c in term.courses
        )
        lines.append(f"  {term.term} ({term.status}, {term.credits} credits): {courses}")
    lines.append(f"Estimated graduation term: {plan.graduation_term or 'cannot be estimated'}")
    return "\n".join(lines)
