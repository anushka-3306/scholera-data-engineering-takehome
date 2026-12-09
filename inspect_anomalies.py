
import duckdb

con = duckdb.connect(
    "data/gradebook.duckdb",
    read_only=True
)

# A. Inspect all response versions involved in regrades
print("\n========== REGRADE RESPONSE HISTORY ==========")

query = """
SELECT
    r.student_id,
    s.name,
    q.question_id,
    r.response_id,
    r.score,
    r.graded_at,
    g.old_score,
    g.new_score,
    g.reason
FROM responses r
JOIN students s
    ON r.student_id = s.student_id
JOIN questions q
    ON r.question_id = q.question_id
LEFT JOIN regrades g
    ON r.student_id = g.student_id
   AND r.question_id = g.question_id
WHERE q.assessment_id = 'midterm'
  AND EXISTS (
      SELECT 1
      FROM regrades x
      WHERE x.student_id = r.student_id
        AND x.question_id = r.question_id
  )
ORDER BY r.student_id, r.graded_at
"""

for row in con.execute(query).fetchall():
    print(row)


# B. Inspect ungraded midterm responses
print("\n========== UNGRADED MIDTERM RESPONSES ==========")

query = """
SELECT
    r.response_id,
    r.student_id,
    s.name,
    q.question_id,
    q.topic,
    q.points,
    r.score,
    r.graded_at
FROM responses r
JOIN students s
    ON r.student_id = s.student_id
JOIN questions q
    ON r.question_id = q.question_id
WHERE q.assessment_id = 'midterm'
  AND (r.score IS NULL OR r.graded_at IS NULL)
ORDER BY r.student_id, q.number
"""

for row in con.execute(query).fetchall():
    print(row)


# C. Inspect ungraded assignment submissions
print("\n========== UNGRADED ASSIGNMENT SUBMISSIONS ==========")

query = """
SELECT
    sub.submission_id,
    sub.student_id,
    s.name,
    a.assessment_id,
    a.title,
    sub.submitted_at,
    a.due_at,
    sub.score,
    sub.graded_at
FROM assignment_submissions sub
JOIN students s
    ON sub.student_id = s.student_id
JOIN assessments a
    ON sub.assessment_id = a.assessment_id
WHERE sub.assessment_id = 'hw3'
  AND (sub.score IS NULL OR sub.graded_at IS NULL)
ORDER BY sub.student_id
"""

for row in con.execute(query).fetchall():
    print(row)


con.close()
