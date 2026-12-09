
import duckdb

con = duckdb.connect(
    "data/gradebook.duckdb",
    read_only=True
)


def run_check(title, query):
    print(f"\n{'=' * 65}")
    print(title)
    print("=" * 65)

    cursor = con.execute(query)

    columns = [desc[0] for desc in cursor.description]
    rows = cursor.fetchall()

    if not rows:
        print("No issues found.")
    else:
        print(" | ".join(columns))

        for row in rows:
            print(" | ".join(str(value) for value in row))

        print(f"\nTotal records found: {len(rows)}")



# 1. Check duplicate primary IDs
duplicate_checks = {
    "students": "student_id",
    "enrollments": "student_id, course_id",
    "assessments": "assessment_id",
    "questions": "question_id",
    "responses": "response_id",
    "assignment_submissions": "submission_id",
    "regrades": "regrade_id"
}

for table, columns in duplicate_checks.items():
    run_check(
        f"Duplicate IDs: {table}",
        f"""
        SELECT {columns}, COUNT(*) AS occurrences
        FROM {table}
        GROUP BY {columns}
        HAVING COUNT(*) > 1
        """
    )


# 2. Responses referencing invalid students
run_check(
    "Responses with invalid student IDs",
    """
    SELECT r.*
    FROM responses r
    LEFT JOIN students s
        ON r.student_id = s.student_id
    WHERE s.student_id IS NULL
    """
)


# 3. Responses referencing invalid questions
run_check(
    "Responses with invalid question IDs",
    """
    SELECT r.*
    FROM responses r
    LEFT JOIN questions q
        ON r.question_id = q.question_id
    WHERE q.question_id IS NULL
    """
)


# 4. Assignment submissions with invalid students
run_check(
    "Invalid assignment student references",
    """
    SELECT a.*
    FROM assignment_submissions a
    LEFT JOIN students s
        ON a.student_id = s.student_id
    WHERE s.student_id IS NULL
    """
)


# 5. Assignment submissions with invalid assessments
run_check(
    "Invalid assignment assessment references",
    """
    SELECT a.*
    FROM assignment_submissions a
    LEFT JOIN assessments x
        ON a.assessment_id = x.assessment_id
    WHERE x.assessment_id IS NULL
    """ 
)


# 6. Response scores outside valid range
run_check(
    "Invalid response scores",
    """
    SELECT
        r.response_id,
        r.student_id,
        r.question_id,
        r.score,
        q.points AS maximum_points
    FROM responses r
    JOIN questions q
        ON r.question_id = q.question_id
    WHERE r.score < 0
       OR r.score > q.points
    """
)


# 7. Assignment scores outside valid range
run_check(
    "Invalid assignment scores",
    """
    SELECT
        s.submission_id,
        s.student_id,
        s.assessment_id,
        s.score,
        a.points_possible
    FROM assignment_submissions s
    JOIN assessments a
        ON s.assessment_id = a.assessment_id
    WHERE s.score < 0
       OR s.score > a.points_possible
    """
)


# 8. Inconsistent grading status
run_check(
    "Responses with inconsistent grading fields",
    """
    SELECT *
    FROM responses
    WHERE (score IS NULL AND graded_at IS NOT NULL)
       OR (score IS NOT NULL AND graded_at IS NULL)
    """
)


run_check(
    "Assignments with inconsistent grading fields",
    """
    SELECT *
    FROM assignment_submissions
    WHERE (score IS NULL AND graded_at IS NOT NULL)
       OR (score IS NOT NULL AND graded_at IS NULL)
    """
)

con.close()
