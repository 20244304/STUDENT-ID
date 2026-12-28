"""Student Management System HTTP server (REST API + web GUI).

Uses only the Python standard library and in-memory storage.
"""

from __future__ import annotations

import json
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote, urlsplit

from student import Student, validate_course_code

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
MAX_BODY_BYTES = 1_048_576  # 1 MB

REQUIRED_FIELDS = ("student_id", "name", "email", "programme", "year")
PUT_REQUIRED_FIELDS = ("name", "email", "programme", "year")
UPDATABLE_FIELDS = ("name", "email", "programme", "year", "courses")
ALLOWED_CREATE_FIELDS = set(REQUIRED_FIELDS) | {"courses"}
ALLOWED_UPDATE_FIELDS = set(UPDATABLE_FIELDS) | {"student_id"}

STATIC_FILES: dict[str, tuple[Path, str]] = {
    "/": (STATIC_DIR / "index.html", "text/html; charset=utf-8"),
    "/index.html": (STATIC_DIR / "index.html", "text/html; charset=utf-8"),
    "/static/style.css": (STATIC_DIR / "style.css", "text/css; charset=utf-8"),
    "/static/app.js": (
        STATIC_DIR / "app.js",
        "application/javascript; charset=utf-8",
    ),
}


def seed_students() -> dict[str, Student]:
    """Return initial sample records for a fresh server."""
    samples = [
        Student(
            student_id="S1001",
            name="Alice Meyer",
            email="alice.meyer@example.edu",
            programme="Computer Science",
            year=2,
            courses=["CS201", "MATH204"],
        ),
        Student(
            student_id="S1002",
            name="Daniel Okafor",
            email="daniel.okafor@example.edu",
            programme="Software Engineering",
            year=3,
            courses=["SE301", "DB210"],
        ),
    ]
    return {student.student_id: student for student in samples}


class StudentRequestHandler(BaseHTTPRequestHandler):
    """Handles REST API endpoints and serves static web GUI files."""

    protocol_version = "HTTP/1.1"

    @property
    def store(self) -> dict[str, Student]:
        return self.server.students  # type: ignore[attr-defined]

    @property
    def lock(self) -> threading.Lock:
        return self.server.lock  # type: ignore[attr-defined]

    def log_message(self, format: str, *args: Any) -> None:
        if getattr(self.server, "quiet", False):
            return
        super().log_message(format, *args)

    # ---- Response helpers ----

    def _send_json(
        self,
        status: int,
        payload: Any,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if extra_headers:
            for key, value in extra_headers.items():
                self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def _send_error_json(self, status: int, message: str) -> None:
        self._send_json(status, {"error": message})

    def _send_no_content(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self.end_headers()

    def _send_static(self, path: str) -> bool:
        entry = STATIC_FILES.get(path)
        if entry is None:
            return False
        file_path, content_type = entry
        if not file_path.is_file():
            self._send_error_json(HTTPStatus.NOT_FOUND, "Static file not found.")
            return True
        data = file_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
        return True

    # ---- Request helpers ----

    def _read_json_object(self) -> dict[str, Any] | None:
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            self._send_error_json(HTTPStatus.BAD_REQUEST, "Missing request body.")
            return None
        try:
            length = int(raw_length)
        except ValueError:
            self._send_error_json(HTTPStatus.BAD_REQUEST, "Invalid Content-Length header.")
            return None
        if length < 0 or length > MAX_BODY_BYTES:
            self._send_error_json(
                HTTPStatus.BAD_REQUEST,
                f"Request body must be between 0 and {MAX_BODY_BYTES} bytes.",
            )
            return None
        if length == 0:
            self._send_error_json(HTTPStatus.BAD_REQUEST, "Request body cannot be empty.")
            return None

        raw_body = self.rfile.read(length)
        try:
            data = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_error_json(HTTPStatus.BAD_REQUEST, "Body must be valid UTF-8 JSON.")
            return None
        if not isinstance(data, dict):
            self._send_error_json(HTTPStatus.BAD_REQUEST, "JSON body must be an object.")
            return None
        return data

    def _split_path(self) -> tuple[str, list[str]]:
        raw_path = urlsplit(self.path).path
        segments = [unquote(part) for part in raw_path.strip("/").split("/") if part]
        return raw_path, segments

    def _reject_unknown_fields(self, data: dict[str, Any], allowed: set[str]) -> bool:
        unknown = sorted(key for key in data.keys() if key not in allowed)
        if unknown:
            self._send_error_json(
                HTTPStatus.BAD_REQUEST,
                f"Unknown field(s): {', '.join(unknown)}.",
            )
            return True
        return False

    def _extract_course_code(self, data: dict[str, Any]) -> str:
        has_course = "course" in data
        has_code = "code" in data
        if not has_course and not has_code:
            raise ValueError("Missing required field: 'course' (or 'code').")
        extra_keys = sorted(k for k in data.keys() if k not in ("course", "code"))
        if extra_keys:
            raise ValueError(f"Unknown field(s): {', '.join(extra_keys)}.")
        if has_course and has_code:
            course_val = validate_course_code(data["course"])
            code_val = validate_course_code(data["code"])
            if course_val != code_val:
                raise ValueError("'course' and 'code' must match when both are provided.")
            return course_val
        raw_value = data["course"] if has_course else data["code"]
        return validate_course_code(raw_value)

    # ---- HTTP methods ----

    def do_GET(self) -> None:
        raw_path, segments = self._split_path()
        if self._send_static(raw_path):
            return

        if segments == ["students"]:
            with self.lock:
                items = [
                    self.store[key].to_dict() for key in sorted(self.store.keys())
                ]
            self._send_json(HTTPStatus.OK, items)
            return

        if len(segments) == 2 and segments[0] == "students":
            student_id = segments[1]
            with self.lock:
                student = self.store.get(student_id)
                if student is None:
                    self._send_error_json(
                        HTTPStatus.NOT_FOUND, f"Student '{student_id}' not found."
                    )
                    return
                payload = student.to_dict()
            self._send_json(HTTPStatus.OK, payload)
            return

        self._send_error_json(HTTPStatus.NOT_FOUND, "Endpoint not found.")

    def do_POST(self) -> None:
        _, segments = self._split_path()

        # POST /students
        if segments == ["students"]:
            data = self._read_json_object()
            if data is None:
                return
            if self._reject_unknown_fields(data, ALLOWED_CREATE_FIELDS):
                return
            missing = [field for field in REQUIRED_FIELDS if field not in data]
            if missing:
                self._send_error_json(
                    HTTPStatus.BAD_REQUEST,
                    f"Missing required field(s): {', '.join(missing)}.",
                )
                return
            try:
                student = Student(
                    student_id=data["student_id"],
                    name=data["name"],
                    email=data["email"],
                    programme=data["programme"],
                    year=data["year"],
                    courses=data.get("courses", []),
                )
            except ValueError as exc:
                self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
                return

            with self.lock:
                if student.student_id in self.store:
                    self._send_error_json(
                        HTTPStatus.BAD_REQUEST,
                        f"Student '{student.student_id}' already exists.",
                    )
                    return
                self.store[student.student_id] = student
                payload = student.to_dict()

            location = f"/students/{quote(student.student_id, safe='')}"
            self._send_json(
                HTTPStatus.CREATED,
                payload,
                extra_headers={"Location": location},
            )
            return

        # POST /students/{id}/courses
        if len(segments) == 3 and segments[0] == "students" and segments[2] == "courses":
            student_id = segments[1]
            data = self._read_json_object()
            if data is None:
                return
            try:
                course_code = self._extract_course_code(data)
            except ValueError as exc:
                self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
                return

            with self.lock:
                student = self.store.get(student_id)
                if student is None:
                    self._send_error_json(
                        HTTPStatus.NOT_FOUND, f"Student '{student_id}' not found."
                    )
                    return
                if not student.enroll(course_code):
                    self._send_error_json(
                        HTTPStatus.BAD_REQUEST,
                        f"Student '{student_id}' is already enrolled in '{course_code}'.",
                    )
                    return
                payload = student.to_dict()

            self._send_json(HTTPStatus.CREATED, payload)
            return

        self._send_error_json(HTTPStatus.NOT_FOUND, "Endpoint not found.")

    def do_PUT(self) -> None:
        _, segments = self._split_path()
        if not (len(segments) == 2 and segments[0] == "students"):
            self._send_error_json(HTTPStatus.NOT_FOUND, "Endpoint not found.")
            return

        student_id = segments[1]
        data = self._read_json_object()
        if data is None:
            return
        if self._reject_unknown_fields(data, ALLOWED_UPDATE_FIELDS):
            return
        if "student_id" in data and data["student_id"] != student_id:
            self._send_error_json(
                HTTPStatus.BAD_REQUEST,
                "student_id in body must match the ID in the URL.",
            )
            return
        missing = [field for field in PUT_REQUIRED_FIELDS if field not in data]
        if missing:
            self._send_error_json(
                HTTPStatus.BAD_REQUEST,
                f"Missing required field(s): {', '.join(missing)}.",
            )
            return

        with self.lock:
            student = self.store.get(student_id)
            if student is None:
                self._send_error_json(
                    HTTPStatus.NOT_FOUND, f"Student '{student_id}' not found."
                )
                return
            try:
                student.update(
                    name=data["name"],
                    email=data["email"],
                    programme=data["programme"],
                    year=data["year"],
                    courses=data.get("courses", []),
                )
            except ValueError as exc:
                self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
                return
            payload = student.to_dict()

        self._send_json(HTTPStatus.OK, payload)

    def do_PATCH(self) -> None:
        _, segments = self._split_path()
        if not (len(segments) == 2 and segments[0] == "students"):
            self._send_error_json(HTTPStatus.NOT_FOUND, "Endpoint not found.")
            return

        student_id = segments[1]
        data = self._read_json_object()
        if data is None:
            return
        if self._reject_unknown_fields(data, ALLOWED_UPDATE_FIELDS):
            return
        if "student_id" in data and data["student_id"] != student_id:
            self._send_error_json(
                HTTPStatus.BAD_REQUEST,
                "student_id cannot be changed.",
            )
            return

        updates = {key: data[key] for key in UPDATABLE_FIELDS if key in data}
        if not updates:
            self._send_error_json(
                HTTPStatus.BAD_REQUEST,
                "Provide at least one updatable field: name, email, programme, year, courses.",
            )
            return

        with self.lock:
            student = self.store.get(student_id)
            if student is None:
                self._send_error_json(
                    HTTPStatus.NOT_FOUND, f"Student '{student_id}' not found."
                )
                return
            try:
                student.update(**updates)
            except ValueError as exc:
                self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
                return
            payload = student.to_dict()

        self._send_json(HTTPStatus.OK, payload)

    def do_DELETE(self) -> None:
        _, segments = self._split_path()

        # DELETE /students/{id}
        if len(segments) == 2 and segments[0] == "students":
            student_id = segments[1]
            with self.lock:
                if student_id not in self.store:
                    self._send_error_json(
                        HTTPStatus.NOT_FOUND, f"Student '{student_id}' not found."
                    )
                    return
                del self.store[student_id]
            self._send_no_content()
            return

        # DELETE /students/{id}/courses/{code}
        if len(segments) == 4 and segments[0] == "students" and segments[2] == "courses":
            student_id = segments[1]
            raw_code = segments[3]
            try:
                course_code = validate_course_code(raw_code)
            except ValueError as exc:
                self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
                return

            with self.lock:
                student = self.store.get(student_id)
                if student is None:
                    self._send_error_json(
                        HTTPStatus.NOT_FOUND, f"Student '{student_id}' not found."
                    )
                    return
                if not student.drop(course_code):
                    self._send_error_json(
                        HTTPStatus.NOT_FOUND,
                        f"Student '{student_id}' is not enrolled in '{course_code}'.",
                    )
                    return
            self._send_no_content()
            return

        self._send_error_json(HTTPStatus.NOT_FOUND, "Endpoint not found.")


def create_server(
    host: str = "127.0.0.1",
    port: int = 8000,
    store: dict[str, Student] | None = None,
    quiet: bool = False,
) -> ThreadingHTTPServer:
    """Create and configure a ThreadingHTTPServer with an in-memory store."""
    server = ThreadingHTTPServer((host, port), StudentRequestHandler)
    server.students = seed_students() if store is None else store  # type: ignore[attr-defined]
    server.lock = threading.Lock()  # type: ignore[attr-defined]
    server.quiet = quiet  # type: ignore[attr-defined]
    return server


def main() -> None:
    server = create_server(host="127.0.0.1", port=8000)
    print("Student Management System running at http://127.0.0.1:8000")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
