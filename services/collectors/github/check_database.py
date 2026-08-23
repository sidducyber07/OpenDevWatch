import os
import sqlite3


CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))

PROJECT_ROOT = os.path.abspath(
    os.path.join(CURRENT_DIR, "../../../..")
)

DATABASE_PATH = os.path.join(
    PROJECT_ROOT,
    "data",
    "opendevwatch.db"
)


connection = sqlite3.connect(DATABASE_PATH)

cursor = connection.cursor()


cursor.execute(
    "SELECT COUNT(*) FROM repositories"
)

repository_count = cursor.fetchone()[0]


cursor.execute(
    "SELECT COUNT(*) FROM repository_snapshots"
)

snapshot_count = cursor.fetchone()[0]


print("=" * 50)
print("OpenDevWatch Database Status")
print("=" * 50)

print(f"Repositories: {repository_count}")
print(f"Snapshots:    {snapshot_count}")

print()
print("Latest repositories:")


cursor.execute("""
    SELECT
        full_name,
        stars,
        forks,
        primary_language
    FROM repositories
    ORDER BY stars DESC
    LIMIT 10
""")


repositories = cursor.fetchall()


for repository in repositories:

    print(
        f"{repository[0]} "
        f"| ⭐ {repository[1]} "
        f"| 🍴 {repository[2]} "
        f"| {repository[3]}"
    )


connection.close()

print("=" * 50)