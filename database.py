#task-16
#task-17
#task-19
#task-23
#task-24

import json
import sqlite3
from pathlib import Path

from config import get_db_path
from duplicator import remove_duplicates
from logger import get_logger
from normalize import normalize_status
from validate import validate_records

logger = get_logger("database")


def get_connection(db_path=None):
    resolved_path = db_path or get_db_path()
    if resolved_path != ":memory:":
        Path(resolved_path).parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(resolved_path)


def create_table(db_path=None):
    connection = get_connection(db_path=db_path)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS records(
            id TEXT NOT NULL,
            source TEXT NOT NULL,
            title TEXT,
            status TEXT NOT NULL,
            priority TEXT,
            created_at TEXT NOT NULL,
            resolved_at TEXT,
            owner_changes INTEGER NOT NULL,
            category TEXT,
            PRIMARY KEY (source, id)
        )
    """)
    connection.commit()
    connection.close()


#task-19
def create_runs_tables(db_path=None):
    connection = get_connection(db_path=db_path)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS analysis_runs (
            run_id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            reference_date TEXT NOT NULL,
            handoff_threshold INTEGER NOT NULL,
            aging_threshold_days INTEGER NOT NULL,
            repeated_work_threshold INTEGER NOT NULL,
            total_records INTEGER NOT NULL
        )
    """)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS findings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT NOT NULL,
            finding_type TEXT NOT NULL,
            explanation TEXT NOT NULL,
            rule_threshold REAL NOT NULL,
            observed_value REAL NOT NULL,
            supporting_records_json TEXT NOT NULL,
            FOREIGN KEY (run_id) REFERENCES analysis_runs(run_id)
        )
    """)
    connection.commit()
    connection.close()


def init_db(db_path=None):
    create_table(db_path=db_path)
    create_runs_tables(db_path=db_path)


#task-17
# When the same (source, id) arrives again, update the existing row in place
# so status/resolved_at changes are reflected without creating duplicates.
def insert_records(records, db_path=None):
    connection = get_connection(db_path=db_path)
    inserted = 0
    updated = 0

    try:
        for i in records:
            existing = connection.execute(
                "SELECT 1 FROM records WHERE source = ? AND id = ?",
                (i["source"], i["id"]),
            ).fetchone()
            if existing:
                updated += 1
            else:
                inserted += 1

            connection.execute(
                """
                INSERT INTO records (
                    id, source, title, status, priority, created_at, resolved_at, owner_changes, category
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(source, id) DO UPDATE SET
                    title = excluded.title,
                    status = excluded.status,
                    priority = excluded.priority,
                    created_at = excluded.created_at,
                    resolved_at = excluded.resolved_at,
                    owner_changes = excluded.owner_changes,
                    category = excluded.category
                """,
                (
                    i["id"],
                    i["source"],
                    i.get("title"),
                    i["status"],
                    i.get("priority"),
                    i["created_at"],
                    i.get("resolved_at"),
                    i["owner_changes"],
                    i.get("category"),
                ),
            )
        connection.commit()
    finally:
        connection.close()

    logger.info(
        "Database upsert complete: processed=%d inserted=%d updated=%d",
        len(records),
        inserted,
        updated,
    )
    return {"inserted": inserted, "updated": updated}


def save_validated_records(file_path="data/sample_records.json", db_path=None):
    with open(file_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    records = data["records"]

    accepted, rejected = validate_records(records)
    for item in rejected:
        rec = item.get("records") or item.get("record") or {}
        logger.warning(
            "Validation failure source=%s id=%s reasons=%s",
            rec.get("source"),
            rec.get("id"),
            item.get("reasons"),
        )

    normalized, unknown_statuses = normalize_status(accepted)
    unknown_ids = {(item.get("id"), item.get("status")) for item in unknown_statuses}
    for item in unknown_statuses:
        logger.warning(
            "Validation failure id=%s reasons=['Unknown status: %s']",
            item.get("id"),
            item.get("status"),
        )

    valid_normalized = [
        rec for rec in normalized if (rec.get("id"), rec.get("status")) not in unknown_ids
    ]
    unique_records, duplicates = remove_duplicates(valid_normalized)

    create_table(db_path=db_path)
    insert_records(unique_records, db_path=db_path)

    logger.info(
        "Ingestion complete from file=%s: total=%d accepted=%d rejected=%d duplicates=%d",
        file_path,
        len(records),
        len(unique_records),
        len(rejected) + len(unknown_statuses),
        len(duplicates),
    )
    return len(unique_records), len(rejected), len(duplicates)
