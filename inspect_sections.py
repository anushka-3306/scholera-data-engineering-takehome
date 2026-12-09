
import duckdb

con = duckdb.connect(
    "data/gradebook.duckdb",
    read_only=True
)

print("ENROLLMENT SCHEMA")
print(con.execute("DESCRIBE enrollments").fetchall())

print("\nSAMPLE ENROLLMENTS")
for row in con.execute("""
    SELECT *
    FROM enrollments
    LIMIT 8
""").fetchall():
    print(row)

con.close()
