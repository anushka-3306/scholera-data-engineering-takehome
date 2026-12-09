
import duckdb

con = duckdb.connect(
    "data/gradebook.duckdb",
    read_only=True
)

query = """
SELECT
    s.student_id,
    s.name,
    s.email,
    e.course_id,
    e.status
FROM students s
JOIN enrollments e
    ON s.student_id = e.student_id
WHERE s.student_id IN ('s9001', 's9002')
"""

for row in con.execute(query).fetchall():
    print(row)

con.close()
