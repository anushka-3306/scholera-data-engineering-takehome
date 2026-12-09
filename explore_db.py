
import duckdb

# Connect to database in read-only mode
con = duckdb.connect(
    "data/gradebook.duckdb",
    read_only=True
)

# 1. List all tables
tables = con.execute("SHOW TABLES").fetchall()

print("\n========== DATABASE TABLES ==========")

for table in tables:
    print(table[0])

# 2. Count records in every table
print("\n========== TABLE RECORD COUNTS ==========")

for (table_name,) in tables:
    count = con.execute(
        f'SELECT COUNT(*) FROM "{table_name}"'
    ).fetchone()[0]

    print(f"{table_name}: {count} records")

# 3. Display table structures
print("\n========== TABLE SCHEMAS ==========")

for (table_name,) in tables:
    print(f"\n--- {table_name} ---")

    columns = con.execute(
        f'DESCRIBE "{table_name}"'
    ).fetchall()

    for column in columns:
        print(f"{column[0]} : {column[1]}")

con.close()
