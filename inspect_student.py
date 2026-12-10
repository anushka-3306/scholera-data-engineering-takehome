
import csv
import duckdb

from config import EXPORT_TIME
from grade_engine import DB_PATH, db_time

STUDENT_ID = "s1018"
export_time = db_time(EXPORT_TIME)

con = duckdb.connect(DB_PATH, read_only=True)

print("\n========== STUDENT PROFILE ==========")
print(con.execute("""
    SELECT s.student_id, s.name, e.section, e.status
    FROM students s
    JOIN enrollments e ON e.student_id = s.student_id
    WHERE s.student_id = ?
""", [STUDENT_ID]).fetchall())

print("\n========== CURRENT GRADE ==========")
with open("grades.csv", newline="", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        if row["student_id"] == STUDENT_ID:
            print(row)

print("\n========== ASSESSMENT AUDIT ==========")
with open("grade_audit.csv", newline="", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        if row["student_id"] == STUDENT_ID:
            print(row)

print("\n========== TOPIC-WISE PERFORMANCE ==========")
query = """
WITH ranked AS (
    SELECT
        r.*,
        q.topic,
        q.number AS question_number,
        q.points AS max_points,
        q.kind,
        a.title,
        a.category,
        a.due_at,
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
    WHERE r.student_id = ?
      AND a.due_at <= ?
)
SELECT
    topic,
    COUNT(*) AS questions_graded,
    SUM(score) AS points_earned,
    SUM(max_points) AS points_possible,
    ROUND(100.0 * SUM(score) / NULLIF(SUM(max_points), 0), 2) AS percentage
FROM ranked
WHERE rn = 1
  AND score IS NOT NULL
  AND graded_at IS NOT NULL
GROUP BY topic
ORDER BY percentage ASC
"""
for row in con.execute(query, [STUDENT_ID, export_time]).fetchall():
    print(row)

print("\n========== QUESTION-LEVEL EVIDENCE ==========")
details = """
WITH ranked AS (
    SELECT
        r.*,
        q.topic,
        q.number AS question_number,
        q.points AS max_points,
        q.kind,
        a.title,
        a.category,
        a.due_at,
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
    WHERE r.student_id = ?
      AND a.due_at <= ?
)
SELECT
    title, category, question_number, topic,
    score, max_points, answer, response_id
FROM ranked
WHERE rn = 1
ORDER BY title, question_number
"""
for row in con.execute(details, [STUDENT_ID, export_time]).fetchall():
    print(row)

print("\n========== PENDING ASSIGNMENT ==========")
print(con.execute("""
    SELECT
        a.title, a.due_at, sub.submission_id,
        sub.submitted_at, sub.score, sub.graded_at
    FROM assignment_submissions sub
    JOIN assessments a ON a.assessment_id = sub.assessment_id
    WHERE sub.student_id = ?
      AND sub.assessment_id = 'hw3'
""", [STUDENT_ID]).fetchall())

print("\n========== UPCOMING ASSESSMENTS ==========")
print(con.execute("""
    SELECT title, category, due_at, points_possible
    FROM assessments
    WHERE due_at > ?
    ORDER BY due_at
""", [export_time]).fetchall())

con.close()
