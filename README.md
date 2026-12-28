# Student Management System

A simple Student Management System built with **only the Python standard library**. It provides:

- A `Student` domain class with input validation (`student.py`)
- A JSON REST API with in-memory storage (`server.py`)
- A web GUI served by the same server to list, add, edit, and delete students, enroll/drop courses, and view the UML class diagram (`static/`)
- Automated unit and integration tests (`test_server.py`)

> **Note on the class diagram:** No class diagram was attached to the prompt or found in the repository when it was checked, so this project uses the default schema:
> - Attributes: `student_id`, `name`, `email`, `programme`, `year` (1–7), `courses`
> - Methods: `update()`, `enroll(course)`, `drop(course)`, `to_dict()`

## Class Diagram

```mermaid
classDiagram
    class InMemoryStore {
        -students: dict~str, Student~
    }
    class Student {
        +student_id: str
        +name: str
        +email: str
        +programme: str
        +year: int (1-7)
        +courses: list~str~
        +update(name, email, programme, year, courses) None
        +enroll(course: str) bool
        +drop(course: str) bool
        +to_dict() dict
    }
    InMemoryStore "1" o-- "0..*" Student : stores
```

The same diagram is also rendered directly on the web page as an inline SVG.

## Project Structure

```text
STUDENT-ID/
├── student.py          # Student class and validation helpers
├── server.py           # HTTP server (REST API + static file serving)
├── test_server.py      # Automated unittest suite
├── static/
│   ├── index.html      # Web GUI and SVG class diagram
│   ├── style.css       # Styling (no external dependencies)
│   └── app.js          # Frontend JavaScript calling the REST API
├── .gitignore
└── README.md
```

## Run in Windows Terminal

1. Open **Windows Terminal** (PowerShell) and move into the project folder:

   ```powershell
   cd path\to\STUDENT-ID
   ```

2. Confirm Python 3 is installed:

   ```powershell
   python --version
   ```

3. Start the server:

   ```powershell
   python server.py
   ```

4. Open the web GUI in your browser:

   ```text
   http://127.0.0.1:8000
   ```

5. Stop the server with `Ctrl+C`.

> All data is stored **in memory**, so restarting the server resets the list back to the two sample students (`S1001`, `S1002`).

## Run Automated Tests

From the project folder in Windows Terminal:

```powershell
python -m unittest -v
```

## REST API Endpoints

| Method | Path | Request Body | Success | Errors | Description |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/` | — | `200 OK` | — | Serve the web GUI (with class diagram) |
| `GET` | `/students` | — | `200 OK` | — | List all students as JSON |
| `GET` | `/students/{id}` | — | `200 OK` | `404` | Get one student by ID |
| `POST` | `/students` | JSON student object | `201 Created` | `400` | Create a new student (`Location` header set) |
| `PUT` | `/students/{id}` | Full student JSON (`name`, `email`, `programme`, `year`, optional `courses`) | `200 OK` | `400`, `404` | Replace a student's details |
| `PATCH` | `/students/{id}` | Partial student JSON (one or more updatable fields) | `200 OK` | `400`, `404` | Update selected fields on a student |
| `DELETE` | `/students/{id}` | — | `204 No Content` | `404` | Delete a student |
| `POST` | `/students/{id}/courses` | `{"course": "CS101"}` (also accepts `{"code": "CS101"}`) | `201 Created` | `400`, `404` | Enroll a student in a course |
| `DELETE` | `/students/{id}/courses/{code}` | — | `204 No Content` | `400`, `404` | Drop a course from a student |

### Validation & Status Codes

- `200 OK` — Read or updated successfully
- `201 Created` — Student created or course enrolled
- `204 No Content` — Student deleted or course dropped (empty response body)
- `400 Bad Request` — Invalid JSON, missing/unknown fields, bad email, `year` outside `1–7`, duplicate `student_id`, duplicate course enrollment, or invalid course code
- `404 Not Found` — Student ID, course enrollment, or endpoint does not exist

## Example PowerShell Requests

Run these in a second Windows Terminal window while `python server.py` is running.

### 1. List all students (`GET /students`)

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/students" -Method Get
```

### 2. Get one student (`GET /students/{id}`)

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/students/S1001" -Method Get
```

### 3. Create a student (`POST /students`)

```powershell
$body = @{
    student_id = "S1003"
    name       = "Maya Patel"
    email      = "maya.patel@example.edu"
    programme  = "Computer Science"
    year       = 2
    courses    = @("CS201")
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://127.0.0.1:8000/students" `
    -Method Post -ContentType "application/json" -Body $body
```

### 4. Replace a student (`PUT /students/{id}`)

```powershell
$putBody = @{
    name      = "Maya Patel"
    email     = "maya.patel@example.edu"
    programme = "Data Science"
    year      = 3
    courses   = @("DS301", "MATH204")
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://127.0.0.1:8000/students/S1003" `
    -Method Put -ContentType "application/json" -Body $putBody
```

### 5. Partially update a student (`PATCH /students/{id}`)

```powershell
$patchBody = @{ year = 4 } | ConvertTo-Json

Invoke-RestMethod -Uri "http://127.0.0.1:8000/students/S1003" `
    -Method Patch -ContentType "application/json" -Body $patchBody
```

### 6. Enroll in a course (`POST /students/{id}/courses`)

```powershell
$courseBody = @{ course = "AI401" } | ConvertTo-Json

Invoke-RestMethod -Uri "http://127.0.0.1:8000/students/S1003/courses" `
    -Method Post -ContentType "application/json" -Body $courseBody
```

### 7. Drop a course (`DELETE /students/{id}/courses/{code}`)

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/students/S1003/courses/AI401" `
    -Method Delete
```

### 8. Delete a student (`DELETE /students/{id}`)

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/students/S1003" -Method Delete
```

## Notes

- Because the server uses `http.server.ThreadingHTTPServer` from Python's standard library, no `pip install` step is needed.
- On the frontend, user values are inserted using `textContent` instead of `innerHTML` to avoid HTML injection.
- If `python` opens the Microsoft Store instead of running Python, install Python 3 from https://www.python.org/downloads/ (check **"Add python.exe to PATH"** during setup) or run `winget install Python.Python.3.12`.
