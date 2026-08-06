"""Load idempotent demonstration data into the configured database."""

from datetime import date

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.student import Student

SAMPLE_STUDENTS = [
    (
        "STU0001",
        "Aarav",
        "Sharma",
        "aarav.sharma@example.edu",
        "Computer Science",
        "BSc Computer Science",
        "Active",
    ),
    (
        "STU0002",
        "Maya",
        "Patel",
        "maya.patel@example.edu",
        "Data Science",
        "MSc Data Science",
        "Active",
    ),
    (
        "STU0003",
        "Liam",
        "Johnson",
        "liam.johnson@example.edu",
        "Engineering",
        "BEng Mechanical Engineering",
        "Inactive",
    ),
    (
        "STU0004",
        "Sophia",
        "Martinez",
        "sophia.martinez@example.edu",
        "Business Administration",
        "BBA",
        "Graduated",
    ),
    (
        "STU0005",
        "Noah",
        "Williams",
        "noah.williams@example.edu",
        "Management Information Systems",
        "BSc MIS",
        "Active",
    ),
    (
        "STU0006",
        "Emma",
        "Brown",
        "emma.brown@example.edu",
        "Computer Science",
        "MSc Cybersecurity",
        "Suspended",
    ),
    (
        "STU0007",
        "Ethan",
        "Davis",
        "ethan.davis@example.edu",
        "Engineering",
        "BEng Electrical Engineering",
        "Active",
    ),
    (
        "STU0008",
        "Olivia",
        "Wilson",
        "olivia.wilson@example.edu",
        "Data Science",
        "BSc Data Analytics",
        "Active",
    ),
    (
        "STU0009",
        "Lucas",
        "Anderson",
        "lucas.anderson@example.edu",
        "Other",
        "BA Digital Media",
        "Inactive",
    ),
    (
        "STU0010",
        "Ava",
        "Thomas",
        "ava.thomas@example.edu",
        "Business Administration",
        "MBA",
        "Graduated",
    ),
    (
        "STU0011",
        "Mason",
        "Taylor",
        "mason.taylor@example.edu",
        "Computer Science",
        "BSc Software Engineering",
        "Active",
    ),
    (
        "STU0012",
        "Isabella",
        "Moore",
        "isabella.moore@example.edu",
        "Management Information Systems",
        "MSc Information Systems",
        "Active",
    ),
    (
        "STU0013",
        "Elijah",
        "Jackson",
        "elijah.jackson@example.edu",
        "Engineering",
        "BEng Civil Engineering",
        "Suspended",
    ),
    (
        "STU0014",
        "Amelia",
        "White",
        "amelia.white@example.edu",
        "Data Science",
        "MSc Business Analytics",
        "Active",
    ),
    (
        "STU0015",
        "James",
        "Harris",
        "james.harris@example.edu",
        "Business Administration",
        "BSc Finance",
        "Graduated",
    ),
]


def seed() -> None:
    created = 0
    skipped = 0
    with SessionLocal() as database:
        existing_ids = set(database.scalars(select(Student.student_id)).all())
        for index, row in enumerate(SAMPLE_STUDENTS, start=1):
            student_id, first, last, email, department, program, status = row
            if student_id in existing_ids:
                skipped += 1
                continue
            database.add(
                Student(
                    student_id=student_id,
                    first_name=first,
                    last_name=last,
                    email=email,
                    phone=f"+1-555-010-{index:02d}",
                    date_of_birth=date(1998 + index % 5, (index % 12) + 1, (index % 25) + 1),
                    department=department,
                    program=program,
                    enrollment_date=date(2022 + index % 4, 8, 20),
                    status=status,
                )
            )
            created += 1
        database.commit()
    print(
        f"Seed complete: created {created}, skipped {skipped}, total samples {len(SAMPLE_STUDENTS)}"
    )


if __name__ == "__main__":
    seed()
