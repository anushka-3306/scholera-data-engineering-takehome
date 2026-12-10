
import csv

student_ids = {"s1004", "s1012", "s1007"}

with open("grades.csv", newline="", encoding="utf-8") as f:
    grades = csv.DictReader(f)

    print("\n========== STUDENT GRADES ==========")
    for row in grades:
        if row["student_id"] in student_ids:
            print(row)

with open("grade_audit.csv", newline="", encoding="utf-8") as f:
    audit = csv.DictReader(f)

    print("\n========== ASSESSMENT BREAKDOWN ==========")

    for row in audit:
        if row["student_id"] in student_ids:
            print(
                row["student_id"],
                row["assessment_id"],
                "Earned:", row["earned"],
                "Status:", row["status"],
                "Late days:", row["late_days"],
                "Penalty:", row["penalty_fraction"],
                "Dropped:", row["dropped"],
                "Source IDs:", row["source_ids"]
            )
