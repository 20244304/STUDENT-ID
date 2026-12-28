"""Automated tests for the Student class and REST API endpoints."""

from __future__ import annotations

import http.client
import json
import threading
import unittest
from typing import Any

from server import create_server
from student import Student


class TestStudentModel(unittest.TestCase):
    """Unit tests for the Student class."""

    def test_valid_creation_and_normalization(self) -> None:
        student = Student(
            student_id=" S1001 ",
            name=" Alice Meyer ",
            email=" alice@example.edu ",
            programme=" Computer Science ",
            year=2,
            courses=["cs101", " CS101 ", "math204"],
        )
        self.assertEqual(student.student_id, "S1001")
        self.assertEqual(student.name, "Alice Meyer")
        self.assertEqual(student.email, "alice@example.edu")
        self.assertEqual(student.programme, "Computer Science")
        self.assertEqual(student.year, 2)
        self.assertEqual(student.courses, ["CS101", "MATH204"])

    def test_invalid_fields_raise_value_error(self) -> None:
        with self.assertRaises(ValueError):
            Student("", "Alice", "a@b.com", "CS", 1)
        with self.assertRaises(ValueError):
            Student("S1 2", "Alice", "a@b.com", "CS", 1)
        with self.assertRaises(ValueError):
            Student("S1/2", "Alice", "a@b.com", "CS", 1)
        with self.assertRaises(ValueError):
            Student("S1", "  ", "a@b.com", "CS", 1)
        with self.assertRaises(ValueError):
            Student("S1", "Alice", "not-an-email", "CS", 1)
        with self.assertRaises(ValueError):
            Student("S1", "Alice", "a@b.com", "", 1)
        for bad_year in (0, 8, -1, "2", True, False, 2.5, None):
            with self.assertRaises(ValueError):
                Student("S1", "Alice", "a@b.com", "CS", bad_year)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            Student("S1", "Alice", "a@b.com", "CS", 1, courses="CS101")  # type: ignore[arg-type]

    def test_update_valid_and_atomic_on_error(self) -> None:
        student = Student("S1", "Alice", "a@b.com", "CS", 2, ["CS101"])
        student.update(name="Alice Smith", year=3)
        self.assertEqual(student.name, "Alice Smith")
        self.assertEqual(student.year, 3)

        # Invalid year must not change name or programme
        with self.assertRaises(ValueError):
            student.update(name="Should Not Apply", year=9)
        self.assertEqual(student.name, "Alice Smith")
        self.assertEqual(student.year, 3)

    def test_enroll_and_drop(self) -> None:
        student = Student("S1", "Alice", "a@b.com", "CS", 1)
        self.assertTrue(student.enroll("cs101"))
        self.assertFalse(student.enroll("CS101"))
        self.assertEqual(student.courses, ["CS101"])

        self.assertTrue(student.drop("cs101"))
        self.assertFalse(student.drop("CS101"))
        self.assertEqual(student.courses, [])

        with self.assertRaises(ValueError):
            student.enroll("   ")
        with self.assertRaises(ValueError):
            student.drop("a b!")

    def test_to_dict_returns_copy_of_courses(self) -> None:
        student = Student("S1", "Alice", "a@b.com", "CS", 4, ["CS401"])
        data = student.to_dict()
        self.assertEqual(
            data,
            {
                "student_id": "S1",
                "name": "Alice",
                "email": "a@b.com",
                "programme": "CS",
                "year": 4,
                "courses": ["CS401"],
            },
        )
        data["courses"].append("HACK999")
        self.assertEqual(student.courses, ["CS401"])


class TestStudentAPI(unittest.TestCase):
    """Integration tests for all HTTP endpoints and static GUI routes."""

    def setUp(self) -> None:
        self.server = create_server(host="127.0.0.1", port=0, store={}, quiet=True)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def _request(
        self,
        method: str,
        path: str,
        body: Any = None,
        raw_body: bytes | None = None,
    ) -> tuple[int, http.client.HTTPMessage, bytes]:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers: dict[str, str] = {}
        payload: bytes | None = None
        if raw_body is not None:
            payload = raw_body
            headers["Content-Type"] = "application/json"
        elif body is not None:
            payload = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        conn.request(method, path, body=payload, headers=headers)
        response = conn.getresponse()
        data = response.read()
        conn.close()
        return response.status, response.headers, data

    def _json_request(
        self,
        method: str,
        path: str,
        body: Any = None,
        raw_body: bytes | None = None,
    ) -> tuple[int, http.client.HTTPMessage, Any]:
        status, headers, data = self._request(method, path, body=body, raw_body=raw_body)
        parsed = json.loads(data.decode("utf-8")) if data else None
        return status, headers, parsed

    def _create_sample(self, student_id: str = "S1001") -> dict[str, Any]:
        payload = {
            "student_id": student_id,
            "name": "Maya Patel",
            "email": "maya@example.edu",
            "programme": "Computer Science",
            "year": 2,
            "courses": ["CS201"],
        }
        status, headers, data = self._json_request("POST", "/students", body=payload)
        self.assertEqual(status, 201)
        self.assertEqual(headers.get("Location"), f"/students/{student_id}")
        return data

    # ---- Static GUI ----

    def test_gui_and_static_assets_served(self) -> None:
        status, headers, data = self._request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers.get("Content-Type", ""))
        html = data.decode("utf-8")
        self.assertIn("Student Management System", html)
        self.assertIn("Class Diagram", html)
        self.assertIn("<svg", html)

        status, headers, _ = self._request("GET", "/static/style.css")
        self.assertEqual(status, 200)
        self.assertIn("text/css", headers.get("Content-Type", ""))

        status, headers, _ = self._request("GET", "/static/app.js")
        self.assertEqual(status, 200)
        self.assertIn("javascript", headers.get("Content-Type", ""))

    # ---- GET /students & GET /students/{id} ----

    def test_list_students_empty_and_populated(self) -> None:
        status, _, data = self._json_request("GET", "/students")
        self.assertEqual(status, 200)
        self.assertEqual(data, [])

        self._create_sample("S1002")
        self._create_sample("S1001")
        status, _, data = self._json_request("GET", "/students")
        self.assertEqual(status, 200)
        self.assertEqual([item["student_id"] for item in data], ["S1001", "S1002"])

    def test_get_student_found_and_not_found(self) -> None:
        created = self._create_sample("S1001")
        status, _, data = self._json_request("GET", "/students/S1001")
        self.assertEqual(status, 200)
        self.assertEqual(data, created)

        status, _, error = self._json_request("GET", "/students/MISSING")
        self.assertEqual(status, 404)
        self.assertIn("error", error)

    # ---- POST /students ----

    def test_create_student_validation_errors(self) -> None:
        self._create_sample("S1001")

        # Duplicate ID
        status, _, _ = self._json_request(
            "POST",
            "/students",
            body={
                "student_id": "S1001",
                "name": "Other",
                "email": "o@example.edu",
                "programme": "Math",
                "year": 1,
            },
        )
        self.assertEqual(status, 400)

        # Missing required field
        status, _, _ = self._json_request(
            "POST",
            "/students",
            body={"student_id": "S1002", "name": "No Email"},
        )
        self.assertEqual(status, 400)

        # Invalid year (out of 1-7)
        status, _, _ = self._json_request(
            "POST",
            "/students",
            body={
                "student_id": "S1002",
                "name": "Bad Year",
                "email": "bad@example.edu",
                "programme": "CS",
                "year": 8,
            },
        )
        self.assertEqual(status, 400)

        # Invalid email
        status, _, _ = self._json_request(
            "POST",
            "/students",
            body={
                "student_id": "S1002",
                "name": "Bad Email",
                "email": "invalid",
                "programme": "CS",
                "year": 2,
            },
        )
        self.assertEqual(status, 400)

        # Unknown field
        status, _, _ = self._json_request(
            "POST",
            "/students",
            body={
                "student_id": "S1002",
                "name": "Extra",
                "email": "e@example.edu",
                "programme": "CS",
                "year": 2,
                "gpa": 4.0,
            },
        )
        self.assertEqual(status, 400)

        # Malformed JSON
        status, _, _ = self._json_request("POST", "/students", raw_body=b"{bad json")
        self.assertEqual(status, 400)

        # Non-object JSON
        status, _, _ = self._json_request("POST", "/students", raw_body=b"[1, 2, 3]")
        self.assertEqual(status, 400)

        # Missing body
        status, _, _ = self._json_request("POST", "/students")
        self.assertEqual(status, 400)

    # ---- PUT /students/{id} ----

    def test_put_student_success_and_errors(self) -> None:
        self._create_sample("S1001")

        status, _, updated = self._json_request(
            "PUT",
            "/students/S1001",
            body={
                "student_id": "S1001",
                "name": "Maya Updated",
                "email": "maya.updated@example.edu",
                "programme": "Data Science",
                "year": 3,
                "courses": ["ds301"],
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(updated["name"], "Maya Updated")
        self.assertEqual(updated["year"], 3)
        self.assertEqual(updated["courses"], ["DS301"])

        # Missing required field
        status, _, _ = self._json_request(
            "PUT", "/students/S1001", body={"name": "Only Name"}
        )
        self.assertEqual(status, 400)

        # Mismatched student_id
        status, _, _ = self._json_request(
            "PUT",
            "/students/S1001",
            body={
                "student_id": "OTHER",
                "name": "Maya",
                "email": "maya@example.edu",
                "programme": "CS",
                "year": 2,
            },
        )
        self.assertEqual(status, 400)

        # Invalid year
        status, _, _ = self._json_request(
            "PUT",
            "/students/S1001",
            body={
                "name": "Maya",
                "email": "maya@example.edu",
                "programme": "CS",
                "year": 0,
            },
        )
        self.assertEqual(status, 400)

        # Not found
        status, _, _ = self._json_request(
            "PUT",
            "/students/UNKNOWN",
            body={
                "name": "Ghost",
                "email": "g@example.edu",
                "programme": "CS",
                "year": 1,
            },
        )
        self.assertEqual(status, 404)

    # ---- PATCH /students/{id} ----

    def test_patch_student_success_and_errors(self) -> None:
        self._create_sample("S1001")

        status, _, patched = self._json_request(
            "PATCH", "/students/S1001", body={"year": 5}
        )
        self.assertEqual(status, 200)
        self.assertEqual(patched["year"], 5)
        self.assertEqual(patched["name"], "Maya Patel")

        status, _, patched = self._json_request(
            "PATCH",
            "/students/S1001",
            body={"programme": "AI", "email": "maya.ai@example.edu"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(patched["programme"], "AI")
        self.assertEqual(patched["email"], "maya.ai@example.edu")

        # Empty object
        status, _, _ = self._json_request("PATCH", "/students/S1001", body={})
        self.assertEqual(status, 400)

        # Attempt to change student_id
        status, _, _ = self._json_request(
            "PATCH", "/students/S1001", body={"student_id": "S9999"}
        )
        self.assertEqual(status, 400)

        # Unknown field
        status, _, _ = self._json_request(
            "PATCH", "/students/S1001", body={"nickname": "M"}
        )
        self.assertEqual(status, 400)

        # Invalid year
        status, _, _ = self._json_request(
            "PATCH", "/students/S1001", body={"year": 7.5}
        )
        self.assertEqual(status, 400)

        # Explicit null must be rejected rather than ignored
        status, _, _ = self._json_request(
            "PATCH", "/students/S1001", body={"name": None}
        )
        self.assertEqual(status, 400)

        # Not found
        status, _, _ = self._json_request(
            "PATCH", "/students/MISSING", body={"year": 2}
        )
        self.assertEqual(status, 404)

    # ---- DELETE /students/{id} ----

    def test_delete_student_success_and_not_found(self) -> None:
        self._create_sample("S1001")

        status, _, body = self._request("DELETE", "/students/S1001")
        self.assertEqual(status, 204)
        self.assertEqual(body, b"")

        status, _, _ = self._json_request("GET", "/students/S1001")
        self.assertEqual(status, 404)

        status, _, _ = self._json_request("DELETE", "/students/S1001")
        self.assertEqual(status, 404)

    # ---- POST /students/{id}/courses & DELETE /students/{id}/courses/{code} ----

    def test_enroll_and_drop_courses_endpoints(self) -> None:
        self._create_sample("S1001")

        # Enroll with "course"
        status, _, data = self._json_request(
            "POST", "/students/S1001/courses", body={"course": "math102"}
        )
        self.assertEqual(status, 201)
        self.assertEqual(data["courses"], ["CS201", "MATH102"])

        # Enroll with "code"
        status, _, data = self._json_request(
            "POST", "/students/S1001/courses", body={"code": "PHYS101"}
        )
        self.assertEqual(status, 201)
        self.assertEqual(data["courses"], ["CS201", "MATH102", "PHYS101"])

        # Duplicate enrollment
        status, _, _ = self._json_request(
            "POST", "/students/S1001/courses", body={"course": "MATH102"}
        )
        self.assertEqual(status, 400)

        # Invalid course payload
        status, _, _ = self._json_request(
            "POST", "/students/S1001/courses", body={"course": "   "}
        )
        self.assertEqual(status, 400)
        status, _, _ = self._json_request("POST", "/students/S1001/courses", body={})
        self.assertEqual(status, 400)

        # Enroll for missing student
        status, _, _ = self._json_request(
            "POST", "/students/MISSING/courses", body={"course": "CS101"}
        )
        self.assertEqual(status, 404)

        # Drop existing course (case-insensitive)
        status, _, body = self._request("DELETE", "/students/S1001/courses/math102")
        self.assertEqual(status, 204)
        self.assertEqual(body, b"")

        # Drop course not enrolled
        status, _, _ = self._json_request("DELETE", "/students/S1001/courses/MATH102")
        self.assertEqual(status, 404)

        # Drop with invalid code
        status, _, _ = self._json_request("DELETE", "/students/S1001/courses/bad!")
        self.assertEqual(status, 400)

        # Drop from missing student
        status, _, _ = self._json_request("DELETE", "/students/MISSING/courses/CS201")
        self.assertEqual(status, 404)

    # ---- Unknown endpoint ----

    def test_unknown_endpoint_returns_404(self) -> None:
        status, _, error = self._json_request("GET", "/does-not-exist")
        self.assertEqual(status, 404)
        self.assertIn("error", error)

        status, _, _ = self._json_request("POST", "/does-not-exist", body={})
        self.assertEqual(status, 404)

        status, _, _ = self._json_request("PUT", "/does-not-exist", body={})
        self.assertEqual(status, 404)

        status, _, _ = self._json_request("PATCH", "/does-not-exist", body={})
        self.assertEqual(status, 404)

        status, _, _ = self._json_request("DELETE", "/does-not-exist")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
