
import duckdb
import csv

con = duckdb.connect(
    "data/gradebook.duckdb",
    read_only=True
)

with open("grades.csv", newline="", encoding="utf-8") as f:
    grades = list(csv.DictReader(f))

with open("grade_audit.csv", newline="", encoding="utf-8") as f:
    audit = list(csv.DictReader(f))

print("\n========== VALIDATION SUMMARY ==========")

# 1. Active enrollment count
active_count = con.execute("""
    SELECT COUNT(DISTINCT student_id)
    FROM enrollments
    WHERE status = 'active'
""").fetchone()[0]

student_ids = [row["student_id"] for row in grades]

print("Active enrollments:", active_count)
print("Exported grades:", len(grades))
print("Unique exported students:", len(set(student_ids)))

assert len(grades) == active_count
assert len(set(student_ids)) == active_count

print("Enrollment count validation: PASS")

# 2. Dropped students must not appear
dropped_ids = {
    row[0] for row in con.execute("""
        SELECT student_id
        FROM enrollments
        WHERE status = 'dropped'
    """).fetchall()
}

assert not dropped_ids.intersection(set(student_ids))
print("Dropped students excluded: PASS")

# 3. Grade range validation
for row in grades:
    grade = row["current_grade"]

    if grade:
        assert 0 <= float(grade) <= 100

print("Grade range validation: PASS")

# 4. Audit status counts
print("\n========== AUDIT STATUS COUNTS ==========")

status_counts = {}

for row in audit:
    status = row["status"]
    status_counts[status] = status_counts.get(status, 0) + 1

for status, count in sorted(status_counts.items()):
    print(f"{status}: {count}")

# 5. Upcoming assessments
upcoming = con.execute("""
    SELECT COUNT(*)
    FROM assessments
    WHERE due_at > TIMESTAMP '2026-11-20 12:00:00'
""").fetchone()[0]

print("\nUpcoming assessments:", upcoming)

# 6. Check s1004
print("\n========== S1004 VALIDATION ==========")

for row in grades:
    if row["student_id"] == "s1004":
        print(row)

for row in audit:
    if row["student_id"] == "s1004":
        print(
            row["assessment_id"],
            row["earned"],
            row["status"],
            row["late_days"],
            row["penalty_fraction"],
            row["dropped"]
        )

# 7. Test and sandbox account review
print("\n========== REVIEW FLAGS ==========")

for row in grades:
    if row["student_id"] in ("s9001", "s9002"):
        print(
            row["student_id"],
            row["student_name"],
            row["current_grade"]
        )

con.close()

print("\nAll validation assertions passed.")
