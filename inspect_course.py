
import duckdb

con = duckdb.connect(
    "data/gradebook.duckdb",
    read_only=True
)

EXPORT_TIME = "2026-11-20 12:00:00"

def show(title, query):
    print(f"\n{'=' * 70}")
    print(title)
    print("=" * 70)

    cursor = con.execute(query)
    columns = [x[0] for x in cursor.description]
    rows = cursor.fetchall()

    print(" | ".join(columns))

    for row in rows:
        print(" | ".join(str(x) for x in row))

    print(f"\nTotal rows: {len(rows)}")


# 1. Enrollment status distribution
show(
    "ENROLLMENT STATUS DISTRIBUTION",
    """
    SELECT status, COUNT(*) AS student_count
    FROM enrollments
    GROUP BY status
    ORDER BY status
    """
)

# 2. Students by section and status
show(
    "STUDENTS BY SECTION",
    """
    SELECT
        section,
        status,
        COUNT(*) AS student_count
    FROM enrollments
    GROUP BY section, status
    ORDER BY section, status
    """
)

# 3. Dropped students
show(
    "DROPPED STUDENTS",
    """
    SELECT
        e.student_id,
        s.name,
        e.section,
        e.enrolled_at,
        e.dropped_at,
        e.status
    FROM enrollments e
    JOIN students s
        ON e.student_id = s.student_id
    WHERE e.status != 'active'
    ORDER BY e.student_id
    """
)

# 4. Assessment schedule
show(
    "ASSESSMENT SCHEDULE AT EXPORT TIME",
    f"""
    SELECT
        assessment_id,
        title,
        category,
        due_at,
        points_possible,
        CASE
            WHEN due_at < TIMESTAMP '{EXPORT_TIME}'
                THEN 'PAST DUE'
            ELSE 'UPCOMING'
        END AS assessment_status
    FROM assessments
    ORDER BY due_at
    """
)

# 5. Quiz count
show(
    "QUIZ DISTRIBUTION",
    """
    SELECT
        COUNT(*) AS total_quizzes,
        SUM(points_possible) AS total_possible_points
    FROM assessments
    WHERE category = 'quiz'
    """
)

# 6. Course and section information
show(
    "COURSE AND SECTION SUMMARY",
    """
    SELECT
        course_id,
        section,
        COUNT(*) AS enrolled_records,
        COUNT(DISTINCT student_id) AS unique_students
    FROM enrollments
    GROUP BY course_id, section
    ORDER BY course_id, section
    """
)

con.close()
