"use strict";

const state = {
  editingId: null,
  students: [],
};

const studentForm = document.getElementById("student-form");
const formTitle = document.getElementById("form-title");
const submitBtn = document.getElementById("submit-btn");
const resetBtn = document.getElementById("reset-btn");
const cancelEditBtn = document.getElementById("cancel-edit-btn");
const refreshBtn = document.getElementById("refresh-btn");
const studentCount = document.getElementById("student-count");
const statusBanner = document.getElementById("status-banner");
const tbody = document.getElementById("students-tbody");

const idInput = document.getElementById("student-id");
const nameInput = document.getElementById("name");
const emailInput = document.getElementById("email");
const programmeInput = document.getElementById("programme");
const yearInput = document.getElementById("year");
const coursesInput = document.getElementById("courses");

function showStatus(message, type = "success") {
  statusBanner.textContent = message;
  statusBanner.className = `status-banner ${type}`;
}

function clearStatus() {
  statusBanner.textContent = "";
  statusBanner.className = "status-banner hidden";
}

function parseCourses(raw) {
  return raw
    .split(",")
    .map((item) => item.trim().toUpperCase())
    .filter((item) => item.length > 0);
}

function resetForm() {
  state.editingId = null;
  studentForm.reset();
  yearInput.value = "1";
  idInput.disabled = false;
  formTitle.textContent = "Add Student";
  submitBtn.textContent = "Add Student";
  cancelEditBtn.classList.add("hidden");
}

function startEdit(student) {
  state.editingId = student.student_id;
  idInput.value = student.student_id;
  idInput.disabled = true;
  nameInput.value = student.name;
  emailInput.value = student.email;
  programmeInput.value = student.programme;
  yearInput.value = String(student.year);
  coursesInput.value = student.courses.join(", ");
  formTitle.textContent = `Edit Student (${student.student_id})`;
  submitBtn.textContent = "Save Changes";
  cancelEditBtn.classList.remove("hidden");
  clearStatus();
  nameInput.focus();
}

async function apiRequest(url, options = {}) {
  const response = await fetch(url, options);
  if (response.status === 204) {
    return null;
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || `Request failed (${response.status})`);
  }
  return data;
}

function createCoursesCell(student) {
  const td = document.createElement("td");

  const chipWrap = document.createElement("div");
  chipWrap.className = "courses-cell";

  if (student.courses.length === 0) {
    const none = document.createElement("span");
    none.className = "hint";
    none.textContent = "None";
    chipWrap.appendChild(none);
  } else {
    for (const code of student.courses) {
      const chip = document.createElement("span");
      chip.className = "course-chip";

      const label = document.createElement("span");
      label.textContent = code;
      chip.appendChild(label);

      const dropBtn = document.createElement("button");
      dropBtn.type = "button";
      dropBtn.className = "chip-drop";
      dropBtn.textContent = "×";
      dropBtn.title = `Drop ${code}`;
      dropBtn.setAttribute("aria-label", `Drop ${code} from ${student.student_id}`);
      dropBtn.addEventListener("click", () => handleDropCourse(student.student_id, code));
      chip.appendChild(dropBtn);

      chipWrap.appendChild(chip);
    }
  }
  td.appendChild(chipWrap);

  const enrollForm = document.createElement("form");
  enrollForm.className = "enroll-inline";

  const courseInput = document.createElement("input");
  courseInput.type = "text";
  courseInput.placeholder = "CS101";
  courseInput.maxLength = 20;
  courseInput.setAttribute("aria-label", `Course code to enroll for ${student.student_id}`);

  const enrollBtn = document.createElement("button");
  enrollBtn.type = "submit";
  enrollBtn.className = "btn btn-secondary btn-sm";
  enrollBtn.textContent = "Enroll";

  enrollForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const code = courseInput.value.trim();
    if (!code) {
      showStatus("Enter a course code before clicking Enroll.", "error");
      return;
    }
    await handleEnrollCourse(student.student_id, code);
    courseInput.value = "";
  });

  enrollForm.appendChild(courseInput);
  enrollForm.appendChild(enrollBtn);
  td.appendChild(enrollForm);

  return td;
}

function renderStudents(students) {
  state.students = students;
  studentCount.textContent = `${students.length} ${students.length === 1 ? "student" : "students"}`;
  tbody.textContent = "";

  if (students.length === 0) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 7;
    td.className = "empty-cell";
    td.textContent = "No students yet. Use the Add Student form above.";
    tr.appendChild(td);
    tbody.appendChild(tr);
    return;
  }

  for (const student of students) {
    const tr = document.createElement("tr");

    const cells = [
      student.student_id,
      student.name,
      student.email,
      student.programme,
      String(student.year),
    ];

    for (const value of cells) {
      const td = document.createElement("td");
      td.textContent = value;
      tr.appendChild(td);
    }

    tr.appendChild(createCoursesCell(student));

    const actionsTd = document.createElement("td");
    const group = document.createElement("div");
    group.className = "action-group";

    const editBtn = document.createElement("button");
    editBtn.type = "button";
    editBtn.className = "btn btn-secondary btn-sm";
    editBtn.textContent = "Edit";
    editBtn.addEventListener("click", () => startEdit(student));

    const deleteBtn = document.createElement("button");
    deleteBtn.type = "button";
    deleteBtn.className = "btn btn-danger btn-sm";
    deleteBtn.textContent = "Delete";
    deleteBtn.addEventListener("click", () => handleDeleteStudent(student.student_id));

    group.appendChild(editBtn);
    group.appendChild(deleteBtn);
    actionsTd.appendChild(group);
    tr.appendChild(actionsTd);

    tbody.appendChild(tr);
  }
}

async function loadStudents() {
  try {
    const students = await apiRequest("/students");
    renderStudents(students);
  } catch (err) {
    showStatus(`Failed to load students: ${err.message}`, "error");
  }
}

async function handleSubmit(event) {
  event.preventDefault();
  const parsedYear = Number(yearInput.value);
  if (!Number.isInteger(parsedYear) || parsedYear < 1 || parsedYear > 7) {
    showStatus("Year must be a whole number between 1 and 7.", "error");
    return;
  }

  const payload = {
    name: nameInput.value.trim(),
    email: emailInput.value.trim(),
    programme: programmeInput.value.trim(),
    year: parsedYear,
    courses: parseCourses(coursesInput.value),
  };

  try {
    if (state.editingId === null) {
      payload.student_id = idInput.value.trim();
      const created = await apiRequest("/students", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      showStatus(`Added student ${created.student_id}.`, "success");
    } else {
      const encodedId = encodeURIComponent(state.editingId);
      const updated = await apiRequest(`/students/${encodedId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      showStatus(`Updated student ${updated.student_id}.`, "success");
    }
    resetForm();
    await loadStudents();
  } catch (err) {
    showStatus(err.message, "error");
  }
}

async function handleDeleteStudent(studentId) {
  if (!window.confirm(`Delete student ${studentId}?`)) {
    return;
  }
  try {
    const encodedId = encodeURIComponent(studentId);
    await apiRequest(`/students/${encodedId}`, { method: "DELETE" });
    if (state.editingId === studentId) {
      resetForm();
    }
    showStatus(`Deleted student ${studentId}.`, "success");
    await loadStudents();
  } catch (err) {
    showStatus(err.message, "error");
  }
}

async function handleEnrollCourse(studentId, courseCode) {
  try {
    const encodedId = encodeURIComponent(studentId);
    const updated = await apiRequest(`/students/${encodedId}/courses`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ course: courseCode }),
    });
    showStatus(`Enrolled ${updated.student_id} in ${courseCode.toUpperCase()}.`, "success");
    await loadStudents();
  } catch (err) {
    showStatus(err.message, "error");
  }
}

async function handleDropCourse(studentId, courseCode) {
  try {
    const encodedId = encodeURIComponent(studentId);
    const encodedCode = encodeURIComponent(courseCode);
    await apiRequest(`/students/${encodedId}/courses/${encodedCode}`, {
      method: "DELETE",
    });
    showStatus(`Dropped ${courseCode} from ${studentId}.`, "success");
    await loadStudents();
  } catch (err) {
    showStatus(err.message, "error");
  }
}

studentForm.addEventListener("submit", handleSubmit);
resetBtn.addEventListener("click", () => {
  resetForm();
  clearStatus();
});
cancelEditBtn.addEventListener("click", () => {
  resetForm();
  clearStatus();
});
refreshBtn.addEventListener("click", () => {
  clearStatus();
  loadStudents();
});

loadStudents();
