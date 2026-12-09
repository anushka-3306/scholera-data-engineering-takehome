
import duckdb

con = duckdb.connect(
    "data/gradebook.duckdb",
    read_only=True
)

def check(title, query):
    print(f"\n{'=' * 75}")
    print(title)
    print("=" * 75)

    cursor = con.execute(query)
    columns = [x[0] for x in cursor.description]
    rows = cursor.fetchall()

    if not rows:
        print("No issues found.")
        return

    print(" | ".join(columns))

    for row in rows:
        print(" | ".join(str(x) for x in row))

    print(f"\nTotal records: {len(rows)}")


# 1. Duplicate student-question responses
check(
    "Multiple responses for same student and question",
    """
    SELECT student_id, question_id, COUNT(*) AS total
    FROM responses
    GROUP BY student_id, question_id
    HAVING COUNT(*) > 1
    """
)

# 2. Duplicate assignment submissions
check(
    "Multiple submissions for same student and assessment",
    """
    SELECT student_id, assessment_id, COUNT(*) AS total
    FROM assignment_submissions
    GROUP BY student_id, assessment_id
    HAVING COUNT(*) > 1
    """
)

# 3. Regrades without matching responses
check(
    "Regrades without matching responses",
    """
    SELECT r.*
    FROM regrades r
    LEFT JOIN responses x
      ON r.student_id = x.student_id
     AND r.question_id = x.question_id
    WHERE x.response_id IS NULL
    """
)

# 4. Regrades with inconsistent old scores
check(
    "Regrade old score does not match response score",
    """
    SELECT
        g.regrade_id,
        g.student_id,
        g.question_id,
        g.old_score,
        x.score AS response_score,
        g.new_score,
        g.regraded_at
    FROM regrades g
    JOIN responses x
      ON g.student_id = x.student_id
     AND g.question_id = x.question_id
    WHERE g.old_score IS DISTINCT FROM x.score
    """
)

# 5. Regrades with invalid score ranges
check(
    "Regrades outside question score limits",
    """
    SELECT
        g.regrade_id,
        g.old_score,
        g.new_score,
        q.points
    FROM regrades g
    JOIN questions q
      ON g.question_id = q.question_id
    WHERE g.old_score < 0
       OR g.old_score > q.points
       OR g.new_score < 0
       OR g.new_score > q.points
    """
)

# 6. Regrade timestamp problems
check(
    "Invalid regrade timestamps",
    """
    SELECT *
    FROM regrades
    WHERE requested_at > regraded_at
       OR regraded_at IS NULL
    """
)

# 7. Assessment points vs question points
check(
    "Assessment total differs from question total",
    """
    SELECT
        a.assessment_id,
        a.title,
        a.points_possible,
        SUM(q.points) AS question_points
    FROM assessments a
    JOIN questions q
      ON a.assessment_id = q.assessment_id
    GROUP BY a.assessment_id, a.title, a.points_possible
    HAVING a.points_possible != SUM(q.points)
    """
)

# 8. Assignments that unexpectedly have questions
check(
    "Assignments containing questions",
    """
    SELECT
        a.assessment_id,
        a.title,
        COUNT(q.question_id) AS question_count
    FROM assessments a
    JOIN questions q
      ON a.assessment_id = q.assessment_id
    WHERE a.category = 'assignment'
    GROUP BY a.assessment_id, a.title
    """
)

# 9. Enrollment status inconsistencies
check(
    "Enrollment timestamp inconsistencies",
    """
    SELECT *
    FROM enrollments
    WHERE (status = 'dropped' AND dropped_at IS NULL)
       OR (status = 'active' AND dropped_at IS NOT NULL)
    """
)

# 10. Ungraded response records
check(
    "Ungraded responses",
    """
    SELECT
        a.assessment_id,
        a.title,
        COUNT(*) AS ungraded_responses
    FROM responses r
    JOIN questions q ON r.question_id = q.question_id
    JOIN assessments a ON q.assessment_id = a.assessment_id
    WHERE r.score IS NULL OR r.graded_at IS NULL
    GROUP BY a.assessment_id, a.title
    """
)

# 11. Ungraded assignment submissions
check(
    "Ungraded assignment submissions",
    """
    SELECT
        a.title,
        COUNT(*) AS ungraded_submissions
    FROM assignment_submissions s
    JOIN assessments a ON s.assessment_id = a.assessment_id
    WHERE s.score IS NULL OR s.graded_at IS NULL
    GROUP BY a.title
    """
)

# 12. Assessment category distribution
check(
    "Assessment category summary",
    """
    SELECT
        category,
        COUNT(*) AS assessment_count,
        SUM(points_possible) AS total_possible_points
    FROM assessments
    GROUP BY category
    ORDER BY category
    """
)

con.close()
