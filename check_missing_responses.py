
import duckdb

con = duckdb.connect("data/gradebook.duckdb", read_only=True)

query = """
WITH active_students AS (
    SELECT DISTINCT student_id
    FROM enrollments
    WHERE status = 'active'
),
assessed_questions AS (
    SELECT
        a.assessment_id,
        a.title,
        q.question_id,
        q.number,
        q.topic
    FROM assessments a
    JOIN questions q
        ON a.assessment_id = q.assessment_id
    WHERE a.category IN ('quiz', 'midterm')
    AND a.due_at <= TIMESTAMP '2026-11-20 12:00:00'
),
student_question_grid AS (
    SELECT
        s.student_id,
        aq.assessment_id,
        aq.title,
        aq.question_id,
        aq.number,
        aq.topic
    FROM active_students s
    CROSS JOIN assessed_questions aq
),
latest_responses AS (
    SELECT
        student_id,
        question_id,
        score,
        graded_at,
        ROW_NUMBER() OVER (
            PARTITION BY student_id, question_id
            ORDER BY graded_at DESC NULLS LAST,
                     submitted_at DESC,
                     response_id DESC
        ) AS rn
    FROM responses
)
SELECT
    g.student_id,
    g.assessment_id,
    g.title,
    g.question_id,
    g.number,
    g.topic,
    CASE
        WHEN r.question_id IS NULL THEN 'MISSING RESPONSE'
        WHEN r.score IS NULL OR r.graded_at IS NULL THEN 'UNGRADED'
    END AS issue
FROM student_question_grid g
LEFT JOIN latest_responses r
    ON g.student_id = r.student_id
   AND g.question_id = r.question_id
   AND r.rn = 1
WHERE r.question_id IS NULL
   OR r.score IS NULL
   OR r.graded_at IS NULL
ORDER BY g.assessment_id, g.student_id, g.number;
"""

rows = con.execute(query).fetchall()

print("Total missing/ungraded question records:", len(rows))

for row in rows:
    print(row)

con.close()
