import pytest

from scripts.extract_catalog import course_rows, extract_catalog
from scripts.seed import validate


def assert_elective_choices(catalog, program, specification):
    choices = {choice["name"]: choice for choice in catalog["elective_choices"]}
    courses = {course["code"]: course for course in catalog["courses"]}
    expected = {
        "ai": {
            "Humanities": (4, 3),
            "Social Sciences": (4, 4),
            "Elective Computing Sciences": (6, 5),
            "Elective Applied Artificial Intelligence and Computing Sciences": (18, 14),
        },
        "bi": {"General Electives": (3, 12), "Specialty Specific Electives": (9, 11)},
        "cs": {
            "General Knowledge Elective": (3, 0),
            "Computer Science General Track Electives": (9, 14) if specification else (12, 15),
        },
    }[program]
    if program == "cs" and not specification:
        expected.update(
            {"Media Informatics Track Electives": (6, 5), "Big Data Track Electives": (6, 4)}
        )
    assert {
        name: (choice["required_credits"], len(choice.get("course_codes", [])))
        for name, choice in choices.items()
    } == expected
    for choice in choices.values():
        if options := choice.get("course_codes"):
            assert len(set(options)) == len(options)
            assert sum(courses[code]["credits"] for code in options) >= choice["required_credits"]
    if program == "ai":
        applied = "Applied Artificial Intelligence and Computing Sciences"
        choice = choices[f"Elective {applied}"]
        compulsory = sum(
            course["credits"]
            for code, course in courses.items()
            if course["requirement"] == applied and code not in choice["course_codes"]
        )
        assert compulsory == 27
        assert compulsory + choice["required_credits"] == 45
        assert choice["page"] == (6 if specification else 17)
    if program == "bi":
        assert choices["General Electives"]["required_courses"] == 1
        assert choices["Specialty Specific Electives"]["required_courses"] == 3
    if program == "cs" and specification:
        assert "BMD 301" in choices["Computer Science General Track Electives"]["course_codes"]


def test_prerequisite_across_pages_and_unreadable_heading():
    review = []
    courses = course_rows(
        [
            "COMPUTER SCIENCE CORE REQUIREMENTS\nCSCI 221L: (0 CH) Logic Design Lab",
            "- 2-\nPR: CSCI 221\nor concurrent\nCSCI 313: Software Engineering",
        ],
        review,
    )

    assert len(courses) == 1
    assert courses[0]["code"] == "CSCI 221L"
    assert courses[0]["credits"] == 0
    assert courses[0]["page"] == 1
    assert courses[0]["prerequisite_text"] == "CSCI 221 or concurrent"
    assert courses[0]["prerequisite_page"] == 2
    assert review[0]["page"] == 2
    assert review[0]["text"] == "CSCI 313: Software Engineering"


@pytest.mark.parametrize(
    ("program", "total", "count", "course_code", "prerequisite"),
    [
        ("ai", 136, 65, "AIS 412", "AIS 302"),
        ("bi", 122, 70, "CSCI 496", "CSCI 495"),
        ("cs", 135, 60, "CSCI 496", "CSCI 495"),
    ],
)
def test_extract_bylaw_catalog(program, total, count, course_code, prerequisite):
    catalog = extract_catalog(program)
    validate(catalog)

    assert catalog["program"]["total_credits"] == total
    assert len(catalog["courses"]) == count
    courses = {course["code"]: course for course in catalog["courses"]}
    assert prerequisite in courses[course_code]["prerequisites"]
    assert all(course["page"] > 0 for course in courses.values())
    assert_elective_choices(catalog, program, specification=False)
    if program == "ai":
        assert courses["CSCI 482"]["title"] == "Information and Cyber Security"
        assert "CSCI 315" in courses["CSCI 482"]["prerequisites"]
        assert courses["CSCI 112"]["prerequisites"] == []


@pytest.mark.parametrize(
    ("program", "total", "count", "course_code", "prerequisite"),
    [
        ("ai", 136, 66, "AIS 412", "AIS 302"),
        ("bi", 122, 66, "CSCI 315", "CSCI 304"),
        ("cs", 135, 57, "ECEN 101C", "PHYS 101C"),
    ],
)
def test_extract_newer_curriculum(program, total, count, course_code, prerequisite):
    catalog = extract_catalog(program, specification=True)
    validate(catalog)
    assert catalog["curriculum"]["version"] == "22-23"
    assert catalog["curriculum"]["effective_from"] is None
    assert catalog["program"]["total_credits"] == total
    assert len(catalog["courses"]) == count
    courses = {course["code"]: course for course in catalog["courses"]}
    assert prerequisite in courses[course_code]["prerequisites"]
    assert courses["ENGL 101"]["title"] == "English 101"
    assert_elective_choices(catalog, program, specification=True)
    if program == "ai":
        assert courses["MATH 222"]["credits"] == 3
        assert courses["MATH 112"]["prerequisite_status"] == "unconfirmed"
        assert courses["MATH 112"]["prerequisites"] == []
        assert courses["ENGL 102"]["prerequisite_status"] == "unconfirmed"
        assert courses["ENGL 102"]["prerequisites"] == []
        assert courses["AIS 496"]["prerequisite_status"] == "unconfirmed"
        assert sum(group["min_credits"] for group in catalog["requirements"]) == 136
        computing = next(
            group
            for group in catalog["requirements"]
            if group["name"] == "Basic Computing Sciences"
        )
        assert computing["min_credits"] == 45
    if program == "cs":
        assert courses["SSCI 102"]["credits"] == 3
        breakdown = {row["name"]: row["credits"] for row in catalog["credit_breakdown"]}
        assert breakdown == {
            "Language, Humanities and Social Sciences": 18,
            "Mathematics & Basic Sciences": 32,
            "Basic Computing Sciences": 52,
            "Applied Computing Sciences": 9,
            "Projects": 4,
            "Training": 5,
            "Institution Character Identifying Subjects": 15,
        }
        assert sum(breakdown.values()) == total
        assert all(row["page"] == 8 for row in catalog["credit_breakdown"])
        assert all(course["subject_area"] for course in courses.values())
        assert courses["CSCI 221"]["subject_area"] == "Basic Computing Sciences"
        assert courses["CSCI 451"]["subject_area"] == "Applied Computing Sciences"
        assert courses["MATH 112"]["subject_area"] == "Mathematics & Basic Sciences"
        assert courses["COMM 401"]["subject_area"] == "Training"
        assert courses["CSCI 496"]["subject_area"] == "Projects"
        assert courses["HUMA 103"]["subject_area"] == "Language, Humanities and Social Sciences"
        assert courses["PHYS 101C"]["subject_area"] == "Mathematics & Basic Sciences"
        assert courses["ECEN 101C"]["subject_area"] == "Mathematics & Basic Sciences"
        assert courses["SSCI 301"]["subject_area"] == "Institution Character Identifying Subjects"
        choice = catalog["elective_choices"][0]
        assert choice["eligible_course_prefixes"] == ["NSCI", "SSCI", "HUMA"]
        assert choice["required_credits"] == 3
        elective_credits = next(
            row["min_credits"]
            for row in catalog["requirements"]
            if row["name"] == "Computer Science Electives"
        )
        counted = {area: 0 for area in breakdown}
        for course in courses.values():
            if course["requirement"] != "Computer Science Electives":
                counted[course["subject_area"]] += course["credits"]
        counted[choice["subject_area"]] += choice["required_credits"]
        counted["Applied Computing Sciences"] += elective_credits
        assert counted == breakdown
