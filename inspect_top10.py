
import csv

EXCLUDED_IDS = {"s9001", "s9002"}

rows = []

with open("grades.csv", newline="", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        if row["student_id"] not in EXCLUDED_IDS:
            rows.append(row)

rows.sort(
    key=lambda row: float(row["current_grade"]),
    reverse=True
)

print("========== TOP 10 STUDENTS (TEST ACCOUNTS EXCLUDED) ==========")

for rank, row in enumerate(rows[:10], start=1):
    print(
        rank,
        row["student_id"],
        row["student_name"],
        row["current_grade"]
    )
