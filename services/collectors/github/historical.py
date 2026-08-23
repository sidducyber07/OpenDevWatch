import os
import sqlite3
import gzip
import json
import time

import requests

from datetime import date, datetime, timezone


print("historical.py loaded")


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
# TEST DATE
# ==========================================

TARGET_DATE = date(2025, 1, 1)


# ==========================================
# NETWORK SETTINGS
# ==========================================

MAX_RETRIES = 5

CONNECT_TIMEOUT = 30
READ_TIMEOUT = 300

RETRY_DELAY = 10


# ==========================================
# DATABASE
# ==========================================

def get_connection():

    os.makedirs(DATA_DIR, exist_ok=True)

    return sqlite3.connect(DATABASE_PATH)


def create_tables():

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS repository_activity (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            repository_name TEXT NOT NULL,

            activity_date TEXT NOT NULL,

            push_events INTEGER DEFAULT 0,
            create_events INTEGER DEFAULT 0,
            fork_events INTEGER DEFAULT 0,
            watch_events INTEGER DEFAULT 0,
            issues_events INTEGER DEFAULT 0,
            pull_request_events INTEGER DEFAULT 0,

            total_events INTEGER DEFAULT 0,

            created_at TEXT NOT NULL,

            UNIQUE(repository_name, activity_date)
        )
    """)

    connection.commit()
    connection.close()

    print("Repository activity table ready.")


# ==========================================
# GET GH ARCHIVE FILE URL
# ==========================================

def get_hour_url(target_date, hour):

    date_string = target_date.strftime("%Y-%m-%d")

    return (
        f"https://data.gharchive.org/"
        f"{date_string}-{hour}.json.gz"
    )


# ==========================================
# PROCESS ONE HOUR
# ==========================================

def process_hour(target_date, hour, activity):

    url = get_hour_url(target_date, hour)

    for attempt in range(1, MAX_RETRIES + 1):

        print(
            f"Downloading hour {hour:02d}:00 "
            f"(attempt {attempt}/{MAX_RETRIES})"
        )

        response = None

        try:

            response = requests.get(
                url,
                stream=True,
                timeout=(
                    CONNECT_TIMEOUT,
                    READ_TIMEOUT
                )
            )

            if response.status_code != 200:

                print(
                    f"Failed hour {hour:02d}:00 "
                    f"(HTTP {response.status_code})"
                )

                return False

            response.raw.decode_content = False

            with gzip.GzipFile(
                fileobj=response.raw
            ) as gz_file:

                for line in gz_file:

                    try:

                        event = json.loads(
                            line.decode("utf-8")
                        )

                        repository = (
                            event.get("repo", {})
                            .get("name")
                        )

                        event_type = event.get("type")

                        if not repository:
                            continue

                        if repository not in activity:

                            activity[repository] = {
                                "push_events": 0,
                                "create_events": 0,
                                "fork_events": 0,
                                "watch_events": 0,
                                "issues_events": 0,
                                "pull_request_events": 0,
                                "total_events": 0
                            }

                        repo_activity = activity[repository]

                        repo_activity[
                            "total_events"
                        ] += 1

                        if event_type == "PushEvent":

                            repo_activity[
                                "push_events"
                            ] += 1

                        elif event_type == "CreateEvent":

                            repo_activity[
                                "create_events"
                            ] += 1

                        elif event_type == "ForkEvent":

                            repo_activity[
                                "fork_events"
                            ] += 1

                        elif event_type == "WatchEvent":

                            repo_activity[
                                "watch_events"
                            ] += 1

                        elif event_type == "IssuesEvent":

                            repo_activity[
                                "issues_events"
                            ] += 1

                        elif event_type == "PullRequestEvent":

                            repo_activity[
                                "pull_request_events"
                            ] += 1

                    except (
                        json.JSONDecodeError,
                        UnicodeDecodeError
                    ):

                        continue

            print(
                f"Completed hour {hour:02d}:00"
            )

            return True

        except requests.exceptions.RequestException as error:

            print()
            print(
                f"Network error for "
                f"{hour:02d}:00"
            )

            print(
                f"Error: {error}"
            )

            if attempt < MAX_RETRIES:

                wait_time = (
                    RETRY_DELAY * attempt
                )

                print(
                    f"Retrying in "
                    f"{wait_time} seconds..."
                )

                time.sleep(wait_time)

            else:

                print(
                    f"FAILED hour "
                    f"{hour:02d}:00 "
                    f"after {MAX_RETRIES} attempts."
                )

                return False

        except Exception as error:

            print()
            print(
                f"Unexpected error for "
                f"{hour:02d}:00"
            )

            print(
                f"Error: {error}"
            )

            return False

        finally:

            if response is not None:

                response.close()

    return False


# ==========================================
# PROCESS FULL DAY
# ==========================================

def collect_day(target_date):

    print("=" * 60)

    print(
        f"Collecting historical data: "
        f"{target_date}"
    )

    print("=" * 60)

    activity = {}

    successful_hours = 0

    failed_hours = []

    for hour in range(24):

        success = process_hour(
            target_date,
            hour,
            activity
        )

        if success:

            successful_hours += 1

        else:

            failed_hours.append(hour)

        # Small delay between requests.
        time.sleep(2)

    print()
    print("=" * 60)

    print(
        f"Repositories discovered: "
        f"{len(activity)}"
    )

    print(
        f"Successful hours: "
        f"{successful_hours}/24"
    )

    if failed_hours:

        failed_hour_text = ", ".join(
            f"{hour:02d}:00"
            for hour in failed_hours
        )

        print(
            f"Failed hours: "
            f"{failed_hour_text}"
        )

    else:

        print(
            "All 24 hours completed successfully."
        )

    print("=" * 60)

    return activity, failed_hours


# ==========================================
# SAVE ACTIVITY
# ==========================================

def save_activity(target_date, activity):

    connection = get_connection()

    cursor = connection.cursor()

    activity_date = target_date.isoformat()

    collected_at = (
        datetime.now(timezone.utc)
        .isoformat()
    )

    saved_count = 0

    for repository_name, metrics in activity.items():

        cursor.execute("""
            INSERT INTO repository_activity (
                repository_name,
                activity_date,

                push_events,
                create_events,
                fork_events,
                watch_events,
                issues_events,
                pull_request_events,

                total_events,

                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT(repository_name, activity_date)
            DO UPDATE SET

                push_events =
                    excluded.push_events,

                create_events =
                    excluded.create_events,

                fork_events =
                    excluded.fork_events,

                watch_events =
                    excluded.watch_events,

                issues_events =
                    excluded.issues_events,

                pull_request_events =
                    excluded.pull_request_events,

                total_events =
                    excluded.total_events,

                created_at =
                    excluded.created_at
        """, (
            repository_name,
            activity_date,

            metrics["push_events"],
            metrics["create_events"],
            metrics["fork_events"],
            metrics["watch_events"],
            metrics["issues_events"],
            metrics["pull_request_events"],

            metrics["total_events"],

            collected_at
        ))

        saved_count += 1

    connection.commit()

    connection.close()

    print()

    print(
        f"Saved {saved_count} "
        f"repository activity records."
    )


# ==========================================
# UPDATE HISTORICAL STATUS
# ==========================================

def update_historical_status(target_date):

    connection = get_connection()

    cursor = connection.cursor()

    processed_at = (
        datetime.now(timezone.utc)
        .isoformat()
    )

    cursor.execute("""
        UPDATE historical_collection_log

        SET
            status = 'completed',

            processed_at = ?

        WHERE snapshot_date = ?
    """, (
        processed_at,
        target_date.isoformat()
    ))

    connection.commit()

    connection.close()

    print(
        f"Historical status updated: "
        f"{target_date}"
    )


# ==========================================
# MAIN COLLECTOR
# ==========================================

def run_historical_collector():

    print("=" * 60)

    print(
        "OpenDevWatch Historical Collector Started"
    )

    print("=" * 60)

    create_tables()

    activity, failed_hours = collect_day(
        TARGET_DATE
    )

    save_activity(
        TARGET_DATE,
        activity
    )

    if failed_hours:

        print()

        print(
            "WARNING: Some hours failed."
        )

        print(
            "The historical date will remain "
            "pending until all 24 hours "
            "are successfully collected."
        )

    else:

        update_historical_status(
            TARGET_DATE
        )

    print()

    print("=" * 60)

    print(
        "Historical collection completed."
    )

    print("=" * 60)


# ==========================================
# START
# ==========================================

if __name__ == "__main__":

    print(
        "Starting historical collector..."
    )

    run_historical_collector()

    print(
        "Historical collector finished."
    )