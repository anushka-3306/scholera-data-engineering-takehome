
import csv
import duckdb

from config import EXPORT_TIME
from grade_engine import DB_PATH, db_time

export_time = db_time(EXPORT_TIME)
con = duckdb.connect(DB_PATH, read_only=True)

# Active students only
active_ids = {
    row[0] for row in con.execute("""
        SELECT e.student_id
        FROM enrollments e
        WHERE e.status = 'active'
    """).fetchall()
}

print("\n========== CLASS PROFILE ==========")
print("Active students:", len(active_ids))

# --------------------------------------------------
# 1. Class-wide topic performance
# Latest response version per student/question.
# Includes graded responses from dropped quizzes
# for learning analysis, not grade calculation.
# --------------------------------------------------
print("\n========== TOPIC-WISE CLASS PERFORMANCE ==========")

topic_query = """
WITH active_students AS (
    SELECT e.student_id
    FROM enrollments e
    WHERE e.status = 'active'
),
ranked AS (
    SELECT
        r.student_id,
        r.question_id,
        r.score,
        r.graded_at,
        q.topic,
        q.points AS max_points,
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
)
SELECT
    topic,
    COUNT(*) AS graded_responses,
    COUNT(DISTINCT student_id) AS students,
    SUM(score) AS earned,
    SUM(max_points) AS possible,
    ROUND(100.0 * SUM(score) / NULLIF(SUM(max_points), 0), 2) AS percentage
FROM ranked
WHERE rn = 1
  AND score IS NOT NULL
  AND graded_at IS NOT NULL
GROUP BY topic
ORDER BY percentage ASC
"""
for row in con.execute(topic_query, [export_time]).fetchall():
    print(row)

# --------------------------------------------------
# 2. Students with low overall grades
# --------------------------------------------------
print("\n========== STUDENTS WITH LOWEST CURRENT GRADES ==========")

grades = []
with open("grades.csv", newline="", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        if row["student_id"] in active_ids:
            grades.append(row)

grades.sort(key=lambda x: float(x["current_grade"]))

for row in grades[:15]:
    print(
        row["student_id"],
        row["student_name"],
        row["current_grade"],
        "Quiz:", row["quiz_percentage"],
        "Assignment:", row["assignment_percentage"],
        "Midterm:", row["midterm_percentage"],
    )

# --------------------------------------------------
# 3. Students with weak topic performance
# At least 3 graded questions, percentage <= 40%
# --------------------------------------------------
print("\n========== STUDENT TOPIC SUPPORT FLAGS ==========")

student_topic_query = """
WITH active_students AS (
    SELECT e.student_id
    FROM enrollments e
    WHERE e.status = 'active'
),
ranked AS (
    SELECT
        r.student_id,
        q.topic,
        q.points AS max_points,
        r.score,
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
)
SELECT
    student_id,
    topic,
    COUNT(*) AS questions,
    SUM(score) AS earned,
    SUM(max_points) AS possible,
    ROUND(100.0 * SUM(score) / NULLIF(SUM(max_points), 0), 2) AS percentage
FROM ranked
WHERE rn = 1
  AND score IS NOT NULL
  AND graded_at IS NOT NULL
GROUP BY student_id, topic
HAVING COUNT(*) >= 3
   AND 100.0 * SUM(score) / NULLIF(SUM(max_points), 0) <= 40
ORDER BY percentage ASC, student_id
"""
for row in con.execute(student_topic_query, [export_time]).fetchall():
    print(row)

# --------------------------------------------------
# 4. Gradebook audit status summary
# --------------------------------------------------
print("\n========== GRADEBOOK AUDIT STATUS ==========")

status_counts = {}
with open("grade_audit.csv", newline="", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        if row["student_id"] in active_ids:
            status_counts[row["status"]] = (
                status_counts.get(row["status"], 0) + 1
            )

for status, count in sorted(status_counts.items()):
    print(status, count)

# --------------------------------------------------
# 5. Pending/ungraded assignment submissions
# --------------------------------------------------
print("\n========== UNGRADED ASSIGNMENT SUBMISSIONS ==========")
print(con.execute("""
    SELECT
        a.title,
        COUNT(*) AS pending_submissions,
        STRING_AGG(sub.student_id, ', ' ORDER BY sub.student_id) AS students
    FROM assignment_submissions sub
    JOIN assessments a ON a.assessment_id = sub.assessment_id
    JOIN enrollments e ON e.student_id = sub.student_id
    WHERE e.status = 'active'
      AND a.due_at <= ?
      AND (sub.score IS NULL OR sub.graded_at IS NULL)
    GROUP BY a.title
    ORDER BY a.title
""", [export_time]).fetchall())

# --------------------------------------------------
# 6. Missing past-due assessments
# --------------------------------------------------
print("\n========== PAST-DUE ASSESSMENT NON-SUBMISSIONS ==========")
print(con.execute("""
    
WITH past_due AS (
    SELECT assessment_id, title, category
    FROM assessments
    WHERE due_at <= ?
),
active_students AS (
    SELECT student_id
    FROM enrollments
    WHERE status = 'active'
),
submitted AS (
    SELECT DISTINCT
        r.student_id,
        q.assessment_id
    FROM responses r
    JOIN questions q
        ON q.question_id = r.question_id

    UNION

    SELECT DISTINCT
        student_id,
        assessment_id
    FROM assignment_submissions
)
SELECT
    a.title,
    a.category,
    COUNT(*) AS students_without_submission,
    STRING_AGG(
        s.student_id,
        ', ' ORDER BY s.student_id
    ) AS student_ids
FROM active_students s
CROSS JOIN past_due a
LEFT JOIN submitted sub
    ON sub.student_id = s.student_id
   AND sub.assessment_id = a.assessment_id
WHERE sub.student_id IS NULL
GROUP BY a.title, a.category
ORDER BY a.title

""", [export_time]).fetchall())

# --------------------------------------------------
# 7. Section averages
# --------------------------------------------------
print("\n========== SECTION SUMMARY ==========")
try:
    with open("section_summary.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            print(row)
except FileNotFoundError:
    print("section_summary.csv not found. Run section_summary.py first.")

# --------------------------------------------------
# 8. Active test/sandbox accounts
# --------------------------------------------------
print("\n========== TEST / SANDBOX ACCOUNTS ==========")
print(con.execute("""
    SELECT s.student_id, s.name, s.email, e.section, e.status
    FROM students s
    JOIN enrollments e ON e.student_id = s.student_id
    WHERE e.status = 'active'
      AND (
          LOWER(s.name) LIKE '%test%'
          OR LOWER(s.name) LIKE '%sandbox%'
          OR LOWER(s.email) LIKE '%test%'
          OR LOWER(s.email) LIKE '%sandbox%'
      )
    ORDER BY s.student_id
""").fetchall())

con.close()
