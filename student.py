"""Student domain model and input validation helpers.

Because no class diagram was attached or present in the repository, this class
uses the default schema:
  attributes: student_id, name, email, programme, year (1-7), courses
  methods: update(), enroll(course), drop(course), to_dict()
"""

from __future__ import annotations

import re
from typing import Any

_UNSET: Any = object()
MIN_YEAR = 1
MAX_YEAR = 7
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_COURSE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{1,19}$")


def _validate_non_empty_str(value: Any, field_name: str, max_length: int = 120) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string.")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} cannot be empty.")
    if len(cleaned) > max_length:
        raise ValueError(f"{field_name} must be at most {max_length} characters.")
    return cleaned


def validate_student_id(value: Any) -> str:
    cleaned = _validate_non_empty_str(value, "student_id", max_length=32)
    if any(ch.isspace() for ch in cleaned):
        raise ValueError("student_id cannot contain spaces.")
    if "/" in cleaned or "\\" in cleaned:
        raise ValueError("student_id cannot contain slashes.")
    return cleaned


def validate_name(value: Any) -> str:
    return _validate_non_empty_str(value, "name", max_length=120)


def validate_email(value: Any) -> str:
    cleaned = _validate_non_empty_str(value, "email", max_length=254)
    if not _EMAIL_RE.match(cleaned):
        raise ValueError("email must be a valid email address.")
    return cleaned


def validate_programme(value: Any) -> str:
    return _validate_non_empty_str(value, "programme", max_length=120)


def validate_year(value: Any) -> int:
    # Reject bool explicitly because bool is a subclass of int in Python.
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"year must be an integer between {MIN_YEAR} and {MAX_YEAR}.")
    if not (MIN_YEAR <= value <= MAX_YEAR):
        raise ValueError(f"year must be between {MIN_YEAR} and {MAX_YEAR}.")
    return value


def validate_course_code(value: Any) -> str:
    cleaned = _validate_non_empty_str(value, "course", max_length=20).upper()
    if not _COURSE_RE.match(cleaned):
        raise ValueError(
            "course code must be 2-20 characters (letters, numbers, '-' or '_')."
        )
    return cleaned


def validate_courses(value: Any) -> list[str]:
    if not isinstance(value, list):
        raise ValueError("courses must be a list of course codes.")
    unique_courses: list[str] = []
    for item in value:
        code = validate_course_code(item)
        if code not in unique_courses:
            unique_courses.append(code)
    return unique_courses


class Student:
    """Represents a university student and their enrolled courses."""

    def __init__(
        self,
        student_id: str,
        name: str,
        email: str,
        programme: str,
        year: int,
        courses: list[str] | None = None,
    ) -> None:
        self.student_id = validate_student_id(student_id)
        self.name = validate_name(name)
        self.email = validate_email(email)
        self.programme = validate_programme(programme)
        self.year = validate_year(year)
        self.courses = validate_courses([] if courses is None else courses)

    def update(
        self,
        name: Any = _UNSET,
        email: Any = _UNSET,
        programme: Any = _UNSET,
        year: Any = _UNSET,
        courses: Any = _UNSET,
    ) -> None:
        """Update one or more student attributes atomically after validation."""
        new_name = self.name if name is _UNSET else validate_name(name)
        new_email = self.email if email is _UNSET else validate_email(email)
        new_programme = (
            self.programme if programme is _UNSET else validate_programme(programme)
        )
        new_year = self.year if year is _UNSET else validate_year(year)
        new_courses = self.courses if courses is _UNSET else validate_courses(courses)

        self.name = new_name
        self.email = new_email
        self.programme = new_programme
        self.year = new_year
        self.courses = new_courses

    def enroll(self, course: str) -> bool:
        """Enroll the student in a course. Returns False if already enrolled."""
        code = validate_course_code(course)
        if code in self.courses:
            return False
        self.courses.append(code)
        return True

    def drop(self, course: str) -> bool:
        """Drop a course. Returns False if the student is not enrolled in it."""
        code = validate_course_code(course)
        if code not in self.courses:
            return False
        self.courses.remove(code)
        return True

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary representation of the student."""
        return {
            "student_id": self.student_id,
            "name": self.name,
            "email": self.email,
            "programme": self.programme,
            "year": self.year,
            "courses": list(self.courses),
        }
