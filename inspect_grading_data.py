
import duckdb

con = duckdb.connect("data/gradebook.duckdb", read_only=True)

queries = {
    "Active enrollments": """
        SELECT student_id, course_id, status
        FROM enrollments
        WHERE status = 'active'
        ORDER BY student_id
        LIMIT 5
    """,

    "Assessments": """
        SELECT assessment_id, title, category, due_at, points_possible
        FROM assessments
        ORDER BY due_at
    """,

    "Sample quiz responses": """
        SELECT
            r.student_id,
            r.question_id,
            r.score,
            r.submitted_at,
            r.graded_at
        FROM responses r
        JOIN questions q ON r.question_id = q.question_id
        WHERE q.assessment_id = 'quiz1'
        ORDER BY r.student_id, q.number
        LIMIT 10
    """,

    "Sample assignment submissions": """
        SELECT *
        FROM assignment_submissions
        ORDER BY student_id
        LIMIT 10
    """
}

for title, query in queries.items():
    print(f"\n{'=' * 60}")
    print(title)
    print("=" * 60)

    for row in con.execute(query).fetchall():
        print(row)

con.close()
