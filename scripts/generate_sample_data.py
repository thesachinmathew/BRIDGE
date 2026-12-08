"""Reproducible synthetic sample database generator for BRIDGE."""

from __future__ import annotations

import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DATA_DIR = BASE_DIR / "backend" / "data"
ROOT_DATA_DIR = BASE_DIR / "data"
SAMPLE_DB_PATH = BACKEND_DATA_DIR / "sample_database.db"


DEPARTMENTS = [
    (1, "Computer Science", "Turing Block", "Dr. Kavita Iyer"),
    (2, "Data Science", "Ramanujan Hall", "Dr. Rajesh Nair"),
    (3, "Electronics and Communication", "Shannon Wing", "Dr. Meenakshi Sundaram"),
    (4, "Mechanical Engineering", "Visvesvaraya Block", "Dr. Arvind Kulkarni"),
    (5, "Information Technology", "Lovelace Center", "Dr. Priya Deshmukh"),
    (6, "Mathematics", "Euler Pavilion", "Dr. Subramanian Rao"),
]

COURSES = [
    (101, "Database Management Systems", 1, 4),
    (102, "Algorithms and Data Structures", 1, 4),
    (103, "Operating Systems", 1, 4),
    (104, "Software Engineering", 1, 3),
    (201, "Statistical Learning", 2, 4),
    (202, "Data Mining and Warehousing", 2, 4),
    (203, "Applied Econometrics", 2, 3),
    (301, "Digital Signal Processing", 3, 4),
    (302, "Embedded Systems", 3, 4),
    (303, "VLSI Design", 3, 3),
    (401, "Thermodynamics", 4, 4),
    (402, "Fluid Mechanics", 4, 4),
    (501, "Computer Networks", 5, 4),
    (502, "Cloud Architecture", 5, 3),
    (601, "Linear Algebra", 6, 4),
    (602, "Discrete Mathematics", 6, 3),
]

FIRST_NAMES = [
    "Aarav", "Ananya", "Aditya", "Aisha", "Arjun", "Amrita", "Bhavna", "Chirag",
    "Deepak", "Divya", "Esha", "Farhan", "Gaurav", "Harini", "Ishaan", "Janani",
    "Karthik", "Kavya", "Lakshmi", "Manish", "Meera", "Nikhil", "Nandini", "Omkar",
    "Pooja", "Pranav", "Radhika", "Rahul", "Rhea", "Rohan", "Sahana", "Sanjay",
    "Shreya", "Siddharth", "Sneha", "Tanvi", "Varun", "Vidya", "Vikram", "Yash",
]

LAST_NAMES = [
    "Sharma", "Iyer", "Nair", "Patel", "Reddy", "Verma", "Krishnan", "Menon",
    "Gupta", "Joshi", "Rao", "Kulkarni", "Subramanian", "Bhat", "Das", "Singh",
    "Pillai", "Chatterjee", "Sundaram", "Agarwal", "Desai", "Sen", "Rajan", "Bose",
]

CITIES = [
    "Chennai", "Bengaluru", "Hyderabad", "Mumbai", "Pune",
    "Delhi", "Coimbatore", "Kochi", "Kolkata", "Ahmedabad",
]

GENDERS = ["Female", "Male", "Non-Binary"]
STUDENT_STATUSES = ["Active", "Active", "Active", "Active", "On Leave", "Graduated"]
ENROLLMENT_STATUSES = ["Enrolled", "Enrolled", "Enrolled", "Completed", "Dropped"]


def calculate_grade(score: float) -> str:
    if score >= 90:
        return "A+"
    if score >= 80:
        return "A"
    if score >= 70:
        return "B+"
    if score >= 60:
        return "B"
    if score >= 50:
        return "C"
    if score >= 40:
        return "D"
    return "F"


def generate_sample_database(db_path: Path = SAMPLE_DB_PATH) -> dict[str, int]:
    """Create and populate sample_database.db with deterministic synthetic data."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    rng = random.Random(42)
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys = ON;")
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE departments (
            department_id INTEGER PRIMARY KEY,
            department_name TEXT NOT NULL UNIQUE,
            building TEXT NOT NULL,
            department_head TEXT NOT NULL
        );

        CREATE TABLE courses (
            course_id INTEGER PRIMARY KEY,
            course_name TEXT NOT NULL,
            department_id INTEGER NOT NULL,
            credits INTEGER NOT NULL CHECK (credits BETWEEN 1 AND 6),
            FOREIGN KEY (department_id) REFERENCES departments(department_id)
        );

        CREATE TABLE students (
            student_id INTEGER PRIMARY KEY,
            student_name TEXT NOT NULL,
            email TEXT UNIQUE,
            age INTEGER NOT NULL CHECK (age BETWEEN 17 AND 35),
            gender TEXT NOT NULL,
            city TEXT NOT NULL,
            department_id INTEGER NOT NULL,
            admission_date TEXT NOT NULL,
            status TEXT NOT NULL,
            FOREIGN KEY (department_id) REFERENCES departments(department_id)
        );

        CREATE TABLE enrollments (
            enrollment_id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL,
            course_id INTEGER NOT NULL,
            enrollment_date TEXT NOT NULL,
            enrollment_status TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(student_id),
            FOREIGN KEY (course_id) REFERENCES courses(course_id)
        );

        CREATE TABLE marks (
            mark_id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL,
            course_id INTEGER NOT NULL,
            marks REAL NOT NULL CHECK (marks BETWEEN 0 AND 100),
            grade TEXT NOT NULL,
            examination_date TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(student_id),
            FOREIGN KEY (course_id) REFERENCES courses(course_id)
        );

        CREATE TABLE attendance (
            attendance_id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL,
            course_id INTEGER NOT NULL,
            attendance_date TEXT NOT NULL,
            attendance_status TEXT NOT NULL CHECK (attendance_status IN ('Present', 'Absent', 'Late', 'Excused')),
            FOREIGN KEY (student_id) REFERENCES students(student_id),
            FOREIGN KEY (course_id) REFERENCES courses(course_id)
        );

        CREATE INDEX idx_students_department ON students(department_id);
        CREATE INDEX idx_students_city ON students(city);
        CREATE INDEX idx_students_age ON students(age);
        CREATE INDEX idx_students_admission_date ON students(admission_date);
        CREATE INDEX idx_students_name ON students(student_name);
        CREATE INDEX idx_courses_department ON courses(department_id);
        CREATE INDEX idx_enrollments_student ON enrollments(student_id);
        CREATE INDEX idx_enrollments_course ON enrollments(course_id);
        CREATE INDEX idx_marks_student ON marks(student_id);
        CREATE INDEX idx_marks_course ON marks(course_id);
        CREATE INDEX idx_marks_score ON marks(marks);
        CREATE INDEX idx_attendance_student ON attendance(student_id);
        CREATE INDEX idx_attendance_course ON attendance(course_id);
        CREATE INDEX idx_attendance_status ON attendance(attendance_status);
        """
    )

    cur.executemany(
        "INSERT INTO departments (department_id, department_name, building, department_head) VALUES (?, ?, ?, ?)",
        DEPARTMENTS,
    )
    cur.executemany(
        "INSERT INTO courses (course_id, course_name, department_id, credits) VALUES (?, ?, ?, ?)",
        COURSES,
    )

    # Ensure varied department sizes so HAVING COUNT(*) > 20 has meaningful results:
    # Dept 1: 36, Dept 2: 28, Dept 3: 24, Dept 4: 22, Dept 5: 18, Dept 6: 12 -> 140 students
    dept_distribution = (
        [1] * 36 + [2] * 28 + [3] * 24 + [4] * 22 + [5] * 18 + [6] * 12
    )
    rng.shuffle(dept_distribution)

    students_rows = []
    used_emails = set()
    base_admission = date(2021, 7, 1)

    for idx, dept_id in enumerate(dept_distribution, start=1):
        # Guarantee several names starting with A and diverse cities including Chennai
        first = FIRST_NAMES[idx % len(FIRST_NAMES)] if idx <= 16 else rng.choice(FIRST_NAMES)
        last = rng.choice(LAST_NAMES)
        name = f"{first} {last}"

        # Leave ~6 students without an email to support IS NULL queries
        if idx in {7, 23, 49, 78, 105, 131}:
            email = None
        else:
            candidate = f"{first.lower()}.{last.lower()}{idx}@bridge-edu.example"
            while candidate in used_emails:
                candidate = f"{first.lower()}.{last.lower()}{idx}_{rng.randint(10, 99)}@bridge-edu.example"
            used_emails.add(candidate)
            email = candidate

        age = rng.choices([18, 19, 20, 21, 22, 23, 24, 25, 26], weights=[8, 15, 20, 22, 16, 9, 5, 3, 2])[0]
        gender = rng.choices(GENDERS, weights=[48, 49, 3])[0]
        city = "Chennai" if idx % 6 == 0 else rng.choice(CITIES)
        admission_dt = base_admission + timedelta(days=rng.randint(0, 1450))
        status = rng.choice(STUDENT_STATUSES)

        students_rows.append(
            (idx, name, email, age, gender, city, dept_id, admission_dt.isoformat(), status)
        )

    cur.executemany(
        """
        INSERT INTO students (
            student_id, student_name, email, age, gender, city, department_id, admission_date, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        students_rows,
    )

    # Students 132..140 intentionally have zero enrollments to test LEFT JOIN + IS NULL queries
    unenrolled_students = set(range(132, 141))

    dept_courses: dict[int, list[int]] = {}
    for cid, _, did, _ in COURSES:
        dept_courses.setdefault(did, []).append(cid)
    all_course_ids = [c[0] for c in COURSES]

    enrollments_rows = []
    marks_rows = []
    attendance_rows = []
    enrollment_id = 1
    mark_id = 1
    attendance_id = 1

    exam_dates = ["2024-05-14", "2024-11-22", "2025-05-10", "2025-11-18"]
    attendance_start = date(2025, 1, 10)

    for student_id, _, _, _, _, _, dept_id, admission_iso, _ in students_rows:
        if student_id in unenrolled_students:
            continue

        admit_dt = date.fromisoformat(admission_iso)
        primary = dept_courses.get(dept_id, [])
        elective_pool = [c for c in all_course_ids if c not in primary]
        chosen_courses = list(dict.fromkeys(
            rng.sample(primary, k=min(len(primary), rng.randint(2, len(primary))))
            + rng.sample(elective_pool, k=rng.randint(1, 2))
        ))

        # Assign a student-specific attendance profile so some students clearly fall below 75%
        low_attendance_student = (student_id % 5 == 0)

        for course_id in chosen_courses:
            enroll_dt = max(admit_dt + timedelta(days=rng.randint(5, 90)), date(2022, 1, 15))
            enroll_status = rng.choice(ENROLLMENT_STATUSES)
            enrollments_rows.append(
                (enrollment_id, student_id, course_id, enroll_dt.isoformat(), enroll_status)
            )
            enrollment_id += 1

            # Create marks for non-dropped courses (mostly)
            if enroll_status != "Dropped":
                base_score = rng.gauss(74, 14)
                # Ensure a couple high scorers (>94) and low scorers (<45)
                if student_id in {1, 4, 12}:
                    base_score = rng.uniform(91, 99)
                elif student_id in {19, 44}:
                    base_score = rng.uniform(34, 49)
                score = round(max(18.0, min(99.5, base_score)), 1)
                grade = calculate_grade(score)
                exam_dt = rng.choice(exam_dates)
                marks_rows.append(
                    (mark_id, student_id, course_id, score, grade, exam_dt)
                )
                mark_id += 1

            # 8 attendance sessions per enrolled course
            for session_idx in range(8):
                att_dt = attendance_start + timedelta(days=session_idx * 7 + (course_id % 5))
                if low_attendance_student:
                    att_status = rng.choices(
                        ["Present", "Absent", "Late", "Excused"],
                        weights=[52, 34, 10, 4],
                    )[0]
                else:
                    att_status = rng.choices(
                        ["Present", "Absent", "Late", "Excused"],
                        weights=[84, 8, 5, 3],
                    )[0]
                attendance_rows.append(
                    (attendance_id, student_id, course_id, att_dt.isoformat(), att_status)
                )
                attendance_id += 1

    cur.executemany(
        """
        INSERT INTO enrollments (
            enrollment_id, student_id, course_id, enrollment_date, enrollment_status
        ) VALUES (?, ?, ?, ?, ?)
        """,
        enrollments_rows,
    )
    cur.executemany(
        """
        INSERT INTO marks (
            mark_id, student_id, course_id, marks, grade, examination_date
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        marks_rows,
    )
    cur.executemany(
        """
        INSERT INTO attendance (
            attendance_id, student_id, course_id, attendance_date, attendance_status
        ) VALUES (?, ?, ?, ?, ?)
        """,
        attendance_rows,
    )

    conn.commit()

    counts = {
        "departments": len(DEPARTMENTS),
        "courses": len(COURSES),
        "students": len(students_rows),
        "enrollments": len(enrollments_rows),
        "marks": len(marks_rows),
        "attendance": len(attendance_rows),
    }
    conn.close()
    return counts


def sync_sample_database(target_paths: list[Path] | None = None) -> list[Path]:
    """Generate sample_database.db into backend/data/ and sync to root data/ if present."""
    import shutil

    generate_sample_database(SAMPLE_DB_PATH)
    synced = [SAMPLE_DB_PATH]
    extra_targets = target_paths if target_paths is not None else [ROOT_DATA_DIR / "sample_database.db"]
    for dst in extra_targets:
        if dst.resolve() != SAMPLE_DB_PATH.resolve():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SAMPLE_DB_PATH, dst)
            synced.append(dst)
    return synced


if __name__ == "__main__":
    summary = generate_sample_database(SAMPLE_DB_PATH)
    synced = sync_sample_database()
    print(f"Generated sample database at {synced}: {summary}")
