
import duckdb

con = duckdb.connect(
    "data/gradebook.duckdb",
    read_only=True
)

print("\n========== QUIZ/MIDTERM SUBMISSION TIMESTAMPS ==========")

query = """
SELECT
    r.student_id,
    a.assessment_id,
    a.title,
    MIN(r.submitted_at) AS first_response,
    MAX(r.submitted_at) AS last_response,
    COUNT(*) AS response_count,
    COUNT(DISTINCT r.submitted_at) AS distinct_timestamps,
    a.due_at
FROM responses r
JOIN questions q
    ON r.question_id = q.question_id
JOIN assessments a
    ON q.assessment_id = a.assessment_id
GROUP BY
    r.student_id,
    a.assessment_id,
    a.title,
    a.due_at
ORDER BY a.due_at, r.student_id
"""

for row in con.execute(query).fetchall():
    print(row)


print("\n========== ASSIGNMENT SUBMISSION TIMESTAMPS ==========")

query = """
SELECT
    s.student_id,
    a.assessment_id,
    a.title,
    s.submitted_at,
    a.due_at,
    CASE
        WHEN s.submitted_at > a.due_at THEN 'LATE'
        ELSE 'ON TIME'
    END AS submission_status
FROM assignment_submissions s
JOIN assessments a
    ON s.assessment_id = a.assessment_id
ORDER BY a.due_at, s.student_id
"""

for row in con.execute(query).fetchall():
    print(row)

con.close()
