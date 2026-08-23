import os
import sqlite3

import requests

from datetime import datetime, timezone


print("repositories.py loaded")


# ==========================================
# PROJECT PATHS
# ==========================================

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))

PROJECT_ROOT = os.path.abspath(
    os.path.join(CURRENT_DIR, "../../../..")
)

DATA_DIR = os.path.join(PROJECT_ROOT, "data")

DATABASE_PATH = os.path.join(
    DATA_DIR,
    "opendevwatch.db"
)


# ==========================================
# GITHUB API CONFIGURATION
# ==========================================

GITHUB_API_URL = "https://api.github.com"

HEADERS = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "OpenDevWatch"
}


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_connection():

    os.makedirs(
        DATA_DIR,
        exist_ok=True
    )

    connection = sqlite3.connect(
        DATABASE_PATH
    )

    return connection


# ==========================================
# CREATE DATABASE TABLES
# ==========================================

def create_tables():

    connection = get_connection()

    cursor = connection.cursor()


    # --------------------------------------
    # MAIN REPOSITORIES TABLE
    # --------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS repositories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            github_id INTEGER UNIQUE NOT NULL,

            owner TEXT NOT NULL,
            name TEXT NOT NULL,

            full_name TEXT UNIQUE NOT NULL,

            description TEXT,

            html_url TEXT,

            primary_language TEXT,

            stars INTEGER DEFAULT 0,

            forks INTEGER DEFAULT 0,

            open_issues INTEGER DEFAULT 0,

            created_at TEXT,

            updated_at TEXT,

            first_discovered_at TEXT
        )
    """)


    # --------------------------------------
    # DAILY REPOSITORY SNAPSHOTS
    # --------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS repository_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            repository_id INTEGER NOT NULL,

            snapshot_date TEXT NOT NULL,

            stars INTEGER DEFAULT 0,

            forks INTEGER DEFAULT 0,

            open_issues INTEGER DEFAULT 0,

            collected_at TEXT NOT NULL,

            FOREIGN KEY (repository_id)
                REFERENCES repositories(id),

            UNIQUE(
                repository_id,
                snapshot_date
            )
        )
    """)


    connection.commit()

    connection.close()

    print(
        "Database tables ready."
    )


# ==========================================
# DISCOVER GITHUB REPOSITORIES
# ==========================================

def discover_repositories():

    print(
        "Searching GitHub repositories..."
    )


    url = (
        f"{GITHUB_API_URL}"
        f"/search/repositories"
    )


    parameters = {
        "q": "stars:>100",
        "sort": "updated",
        "order": "desc",
        "per_page": 50
    }


    response = requests.get(
        url,
        headers=HEADERS,
        params=parameters,
        timeout=30
    )


    response.raise_for_status()


    data = response.json()


    repositories = data.get(
        "items",
        []
    )


    print(
        f"Found "
        f"{len(repositories)} "
        f"repositories."
    )


    return repositories


# ==========================================
# SAVE REPOSITORY
# ==========================================

def save_repository(repository):

    connection = get_connection()

    cursor = connection.cursor()


    # Current UTC time
    now = (
        datetime.now(timezone.utc)
        .isoformat()
    )


    cursor.execute("""
        INSERT INTO repositories (

            github_id,

            owner,
            name,
            full_name,

            description,
            html_url,

            primary_language,

            stars,
            forks,
            open_issues,

            created_at,
            updated_at,

            first_discovered_at

        )

        VALUES (
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
        )


        ON CONFLICT(github_id)

        DO UPDATE SET

            owner = excluded.owner,

            name = excluded.name,

            full_name = excluded.full_name,

            description = excluded.description,

            html_url = excluded.html_url,

            primary_language =
                excluded.primary_language,

            stars = excluded.stars,

            forks = excluded.forks,

            open_issues =
                excluded.open_issues,

            created_at =
                excluded.created_at,

            updated_at =
                excluded.updated_at

    """, (

        repository["id"],

        repository["owner"]["login"],

        repository["name"],

        repository["full_name"],

        repository.get(
            "description"
        ),

        repository["html_url"],

        repository.get(
            "language"
        ),

        repository.get(
            "stargazers_count",
            0
        ),

        repository.get(
            "forks_count",
            0
        ),

        repository.get(
            "open_issues_count",
            0
        ),

        repository.get(
            "created_at"
        ),

        repository.get(
            "updated_at"
        ),

        now

    ))


    connection.commit()


    cursor.execute("""
        SELECT id

        FROM repositories

        WHERE github_id = ?
    """, (
        repository["id"],
    ))


    database_repository = (
        cursor.fetchone()
    )


    repository_id = (
        database_repository[0]
    )


    connection.close()


    return repository_id


# ==========================================
# CREATE DAILY SNAPSHOT
# ==========================================

def save_snapshot(
    repository_id,
    repository
):

    connection = get_connection()

    cursor = connection.cursor()


    # Exact current UTC date
    today = (
        datetime.now(timezone.utc)
        .date()
        .isoformat()
    )


    # Exact collection time
    now = (
        datetime.now(timezone.utc)
        .isoformat()
    )


    cursor.execute("""
        INSERT INTO repository_snapshots (

            repository_id,

            snapshot_date,

            stars,

            forks,

            open_issues,

            collected_at

        )

        VALUES (
            ?, ?, ?, ?, ?, ?
        )


        ON CONFLICT(
            repository_id,
            snapshot_date
        )

        DO UPDATE SET

            stars =
                excluded.stars,

            forks =
                excluded.forks,

            open_issues =
                excluded.open_issues,

            collected_at =
                excluded.collected_at

    """, (

        repository_id,

        today,

        repository.get(
            "stargazers_count",
            0
        ),

        repository.get(
            "forks_count",
            0
        ),

        repository.get(
            "open_issues_count",
            0
        ),

        now

    ))


    connection.commit()

    connection.close()


# ==========================================
# MAIN COLLECTOR
# ==========================================

def run_collector():

    print("=" * 50)

    print(
        "OpenDevWatch "
        "GitHub Collector Started"
    )

    print("=" * 50)


    create_tables()


    repositories = (
        discover_repositories()
    )


    for repository in repositories:


        repository_id = (
            save_repository(
                repository
            )
        )


        save_snapshot(
            repository_id,
            repository
        )


        print(

            f"Collected: "

            f"{repository['full_name']} "

            f"⭐ "

            f"{repository['stargazers_count']}"

        )


    print("=" * 50)

    print(
        "Collection completed successfully."
    )

    print("=" * 50)


# ==========================================
# START PROGRAM
# ==========================================

if __name__ == "__main__":

    print(
        "Starting OpenDevWatch collector..."
    )


    run_collector()


    print(
        "OpenDevWatch collector finished."
    )