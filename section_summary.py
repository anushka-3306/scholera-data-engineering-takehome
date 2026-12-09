
import csv
import duckdb
from collections import defaultdict

con = duckdb.connect(
    "data/gradebook.duckdb",
    read_only=True
)

# Load active students and their sections
enrollments = con.execute("""
    SELECT student_id, section
    FROM enrollments
    WHERE status = 'active'
""").fetchall()

con.close()

section_lookup = {
    student_id: section
    for student_id, section in enrollments
}

# Load calculated grades
section_data = defaultdict(list)

with open("grades.csv", newline="", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        grade = row["current_grade"]

        if grade:
            section = section_lookup[row["student_id"]]
            section_data[section].append(float(grade))

# Calculate summary statistics
print("\n========== SECTION PERFORMANCE ==========")

with open(
    "section_summary.csv",
    "w",
    newline="",
    encoding="utf-8"
) as f:

    columns = [
        "section",
        "active_students_with_grades",
        "average_grade",
        "highest_grade",
        "lowest_grade"
    ]

    writer = csv.DictWriter(f, fieldnames=columns)
    writer.writeheader()

    for section in sorted(section_data):
        grades = section_data[section]

        average = sum(grades) / len(grades)

        writer.writerow({
            "section": section,
            "active_students_with_grades": len(grades),
            "average_grade": round(average, 2),
            "highest_grade": round(max(grades), 2),
            "lowest_grade": round(min(grades), 2)
        })

        print(f"\nSection {section}")
        print("Students:", len(grades))
        print("Average:", round(average, 2))
        print("Highest:", round(max(grades), 2))
        print("Lowest:", round(min(grades), 2))

print("\nCreated section_summary.csv")
