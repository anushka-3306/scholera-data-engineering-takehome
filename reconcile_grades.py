
import csv
import duckdb
from config import EXPORT_TIME
from grade_engine import DB_PATH, db_time

con = duckdb.connect(DB_PATH, read_only=True)
cutoff = db_time(EXPORT_TIME)

# Independently aggregate the latest graded response per question.
query = """
WITH active_students AS (
    SELECT DISTINCT e.student_id
    FROM enrollments e
    WHERE e.status = 'active'
      AND e.course_id = 'cs115-f26'
),
ranked_responses AS (
    SELECT
        r.student_id,
        q.assessment_id,
        r.question_id,
        r.score,
        r.submitted_at,
        r.graded_at,
        ROW_NUMBER() OVER (
            PARTITION BY r.student_id, r.question_id
            ORDER BY
                (r.graded_at IS NOT NULL) DESC,
                r.graded_at DESC NULLS LAST,
                r.submitted_at DESC NULLS LAST,
                r.response_id DESC
        ) AS rn
    FROM responses r
    JOIN questions q ON q.question_id = r.question_id
    JOIN assessments a ON a.assessment_id = q.assessment_id
    JOIN active_students s ON s.student_id = r.student_id
    WHERE a.due_at <= ?
),
question_totals AS (
    SELECT
        student_id,
        assessment_id,
        COUNT(*) AS response_count,
        COUNT(score) AS scored_count,
        COUNT(graded_at) AS graded_count,
        SUM(score) AS earned
    FROM ranked_responses
    WHERE rn = 1
    GROUP BY student_id, assessment_id
),
assignment_totals AS (
    SELECT
        student_id,
        assessment_id,
        COUNT(*) AS submission_count,
        MAX(score) AS earned,
        MAX(graded_at) AS graded_at
    FROM assignment_submissions
    GROUP BY student_id, assessment_id
)
SELECT
    a.assessment_id,
    a.category,
    a.points_possible,
    s.student_id,
    q.response_count,
    q.scored_count,
    q.graded_count,
    q.earned AS question_earned,
    assn.submission_count,
    assn.earned AS assignment_earned,
    assn.graded_at AS assignment_graded_at
FROM assessments a
CROSS JOIN active_students s
LEFT JOIN question_totals q
    ON q.student_id = s.student_id
   AND q.assessment_id = a.assessment_id
LEFT JOIN assignment_totals assn
    ON assn.student_id = s.student_id
   AND assn.assessment_id = a.assessment_id
WHERE a.due_at <= ?
ORDER BY s.student_id, a.assessment_id
"""

rows = con.execute(query, [cutoff, cutoff]).fetchall()
con.close()

# Compare the independently retrieved records against the grade audit.
audit = {}
with open("grade_audit.csv", newline="", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        audit[(row["student_id"], row["assessment_id"])] = row

print("Independent source records:", len(rows))
print("Audit records:", len(audit))

mismatches = []

for row in rows:
    (
        assessment_id, category, possible, student_id,
        response_count, scored_count, graded_count,
        question_earned, submission_count,
        assignment_earned, assignment_graded_at
    ) = row

    recorded = audit.get((student_id, assessment_id))

    if recorded is None:
        mismatches.append(
            (student_id, assessment_id, "Missing audit record")
        )
        continue

    status = recorded["status"]

    if category in ("quiz", "midterm"):
        if response_count is None:
            expected_status = "ZERO_NO_SUBMISSION"
        elif (
            response_count != graded_count
            or response_count != scored_count
        ):
            expected_status = "EXCLUDED_INCOMPLETE"
        else:
            expected_status = "COUNTED"

    elif category == "assignment":
        if submission_count is None:
            expected_status = "ZERO_NO_SUBMISSION"
        elif assignment_earned is None or assignment_graded_at is None:
            expected_status = "EXCLUDED_UNGRADED"
        else:
            expected_status = "COUNTED"
    else:
        continue

    if status != expected_status:
        mismatches.append(
            (student_id, assessment_id,
             f"Expected {expected_status}, got {status}")
        )

print("\nSTATUS RECONCILIATION")
if mismatches:
    for item in mismatches:
        print("MISMATCH:", item)
else:
    print("PASS: All assessment statuses match independent source checks.")

# Check grade export coverage and bounds.
with open("grades.csv", newline="", encoding="utf-8") as f:
    grades = list(csv.DictReader(f))

grade_ids = {r["student_id"] for r in grades}

print("\nGRADE EXPORT CHECK")
print("Exported grades:", len(grades))
print("Unique student IDs:", len(grade_ids))
print(
    "Grades within 0-100:",
    all(0 <= float(r["current_grade"]) <= 100 for r in grades)
)

print("\nFINAL RESULT")
if not mismatches and len(grades) == 49 and len(grade_ids) == 49:
    print("PASS: Independent assessment-status reconciliation.")
else:
    print("REVIEW REQUIRED: Investigate the mismatches above.")
