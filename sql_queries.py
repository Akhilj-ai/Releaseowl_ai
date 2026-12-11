#task-18

import sqlite3
from database import get_connection

OPEN_RECORDS_BY_SOURCE_SQL = """
SELECT source, COUNT(*) AS open_count
FROM records
WHERE LOWER(status) = 'open'
GROUP BY source
ORDER BY open_count DESC, source ASC;
""".strip()

TOP_FIVE_OWNER_CHANGES_SQL = """
SELECT id, source, title, status, priority, owner_changes, category
FROM records
ORDER BY owner_changes DESC, source ASC, id ASC
LIMIT 5;
""".strip()

CATEGORIES_WITH_FIVE_OR_MORE_SQL = """
SELECT category, COUNT(*) AS record_count
FROM records
WHERE category IS NOT NULL AND TRIM(category) != ''
GROUP BY category
HAVING COUNT(*) >= 5
ORDER BY record_count DESC, category ASC;
""".strip()


def run_query(sql, db_path=None):
    conn = get_connection(db_path=db_path)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(sql).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_open_records_by_source(db_path=None):
    return run_query(OPEN_RECORDS_BY_SOURCE_SQL, db_path=db_path)


def get_top_five_owner_changes(db_path=None):
    return run_query(TOP_FIVE_OWNER_CHANGES_SQL, db_path=db_path)


def get_categories_with_at_least_five_records(db_path=None):
    return run_query(CATEGORIES_WITH_FIVE_OR_MORE_SQL, db_path=db_path)
