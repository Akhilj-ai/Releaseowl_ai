#task-19
#task-20
#task-24

import copy
import json
import sqlite3
import uuid
from datetime import datetime, timezone

from aging import identify_aging_records
from config import (
    get_aging_days_threshold,
    get_handoff_threshold,
    get_repeated_work_threshold,
)
from database import get_connection, init_db
from duplicator import remove_duplicates
from handoff import identify_handoff_friction
from logger import get_logger
from normalize import normalize_status
from repeated_work import repeated_work
from validate import validate_records

logger = get_logger("analysis_runs")

DEFAULT_REFERENCE_DATE = "2026-12-09T00:00:00+00:00"


def to_naive_utc_iso(timestamp):
    dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt.isoformat()


def prepare_records(raw_records):
    records_copy = copy.deepcopy(raw_records)
    accepted, rejected = validate_records(records_copy)

    for item in rejected:
        rec = item.get("records") or item.get("record") or {}
        logger.warning(
            "Analysis validation failure source=%s id=%s reasons=%s",
            rec.get("source"),
            rec.get("id"),
            item.get("reasons"),
        )

    normalized, unknown_statuses = normalize_status(accepted)
    unknown_keys = {(item.get("id"), item.get("status")) for item in unknown_statuses}
    for item in unknown_statuses:
        logger.warning(
            "Analysis validation failure id=%s reasons=['Unknown status: %s']",
            item.get("id"),
            item.get("status"),
        )

    valid_normalized = [
        rec for rec in normalized if (rec.get("id"), rec.get("status")) not in unknown_keys
    ]
    unique_records, duplicates = remove_duplicates(valid_normalized)
    return unique_records, len(rejected) + len(unknown_statuses), len(duplicates)


def build_aging_findings(unique_records, reference_date, aging_threshold_days):
    naive_ref = to_naive_utc_iso(reference_date)
    utc_records = []
    for rec in unique_records:
        cloned = dict(rec)
        cloned["created_at"] = to_naive_utc_iso(rec["created_at"])
        utc_records.append(cloned)

    if aging_threshold_days == 7:
        aging_items = identify_aging_records(utc_records, naive_ref)
    else:
        ref_dt = datetime.fromisoformat(naive_ref)
        aging_items = []
        for rec in utc_records:
            if rec.get("status", "").strip().lower() != "open":
                continue
            created_dt = datetime.fromisoformat(rec["created_at"])
            age_days = (ref_dt - created_dt).total_seconds() / 86400
            if age_days > aging_threshold_days:
                aging_items.append({
                    "id": rec["id"],
                    "source": rec["source"],
                    "created_at": rec["created_at"],
                    "age_days": round(age_days, 2),
                })
        aging_items.sort(key=lambda item: item["age_days"], reverse=True)

    findings = []
    for item in aging_items:
        findings.append({
            "type": "aging_work",
            "explanation": (
                f"Open record {item['source']}/{item['id']} has been open for "
                f"{item['age_days']} days (threshold > {aging_threshold_days} days)."
            ),
            "rule_threshold": aging_threshold_days,
            "observed_value": item["age_days"],
            "supporting_records": [{"source": item["source"], "id": item["id"]}],
        })
    return findings


def build_handoff_findings(unique_records, handoff_threshold):
    flagged, _ = identify_handoff_friction(unique_records, threshold=handoff_threshold)
    findings = []
    for item in flagged:
        findings.append({
            "type": "handoff_friction",
            "explanation": (
                f"Record {item['source']}/{item['id']} changed owners "
                f"{item['owner_changes']} times (threshold > {handoff_threshold})."
            ),
            "rule_threshold": handoff_threshold,
            "observed_value": item["owner_changes"],
            "supporting_records": [{"source": item["source"], "id": item["id"]}],
        })
    return findings


def build_repeated_work_findings(unique_records, repeated_work_threshold):
    by_category = {}
    for rec in unique_records:
        category = rec.get("category")
        if not category:
            continue
        by_category.setdefault(category, []).append({
            "source": rec["source"],
            "id": rec["id"],
        })

    if repeated_work_threshold == 5:
        repeated_items = repeated_work(unique_records)
    else:
        repeated_items = [
            {"category": cat, "record_count": len(refs)}
            for cat, refs in by_category.items()
            if len(refs) >= repeated_work_threshold
        ]

    findings = []
    for item in repeated_items:
        category = item["category"]
        count = item["record_count"]
        findings.append({
            "type": "repeated_work",
            "explanation": (
                f"Category '{category}' appeared in {count} records "
                f"(threshold >= {repeated_work_threshold})."
            ),
            "rule_threshold": repeated_work_threshold,
            "observed_value": count,
            "supporting_records": by_category.get(category, []),
        })
    return findings


def execute_analysis_run(
    records,
    reference_date=DEFAULT_REFERENCE_DATE,
    handoff_threshold=None,
    aging_threshold_days=None,
    repeated_work_threshold=None,
    db_path=None,
    run_id=None,
):
    resolved_run_id = run_id or str(uuid.uuid4())
    active_handoff = get_handoff_threshold() if handoff_threshold is None else handoff_threshold
    active_aging = get_aging_days_threshold() if aging_threshold_days is None else aging_threshold_days
    active_repeated = (
        get_repeated_work_threshold()
        if repeated_work_threshold is None
        else repeated_work_threshold
    )

    unique_records, rejected_count, duplicate_count = prepare_records(records)

    findings = []
    findings.extend(build_aging_findings(unique_records, reference_date, active_aging))
    findings.extend(build_handoff_findings(unique_records, active_handoff))
    findings.extend(build_repeated_work_findings(unique_records, active_repeated))

    created_at = datetime.now(timezone.utc).isoformat()
    init_db(db_path=db_path)
    connection = get_connection(db_path=db_path)
    try:
        connection.execute(
            """
            INSERT INTO analysis_runs (
                run_id, created_at, reference_date,
                handoff_threshold, aging_threshold_days, repeated_work_threshold, total_records
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                resolved_run_id,
                created_at,
                reference_date,
                active_handoff,
                active_aging,
                active_repeated,
                len(unique_records),
            ),
        )
        for finding in findings:
            connection.execute(
                """
                INSERT INTO findings (
                    run_id, finding_type, explanation, rule_threshold, observed_value, supporting_records_json
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    resolved_run_id,
                    finding["type"],
                    finding["explanation"],
                    finding["rule_threshold"],
                    finding["observed_value"],
                    json.dumps(finding["supporting_records"]),
                ),
            )
        connection.commit()
    finally:
        connection.close()

    logger.info(
        "Analysis run completed run_id=%s accepted_records=%d rejected=%d duplicates=%d findings=%d",
        resolved_run_id,
        len(unique_records),
        rejected_count,
        duplicate_count,
        len(findings),
    )

    return {
        "run_id": resolved_run_id,
        "created_at": created_at,
        "reference_date": reference_date,
        "handoff_threshold": active_handoff,
        "aging_threshold_days": active_aging,
        "repeated_work_threshold": active_repeated,
        "total_records": len(unique_records),
        "findings_count": len(findings),
        "findings": findings,
    }


#task-20
def get_run_findings(run_id, db_path=None):
    init_db(db_path=db_path)
    connection = get_connection(db_path=db_path)
    connection.row_factory = sqlite3.Row
    try:
        run_row = connection.execute(
            """
            SELECT run_id, created_at, reference_date, handoff_threshold,
                   aging_threshold_days, repeated_work_threshold, total_records
            FROM analysis_runs
            WHERE run_id = ?
            """,
            (run_id,),
        ).fetchone()
        if run_row is None:
            return None

        finding_rows = connection.execute(
            """
            SELECT finding_type, explanation, rule_threshold, observed_value, supporting_records_json
            FROM findings
            WHERE run_id = ?
            ORDER BY id ASC
            """,
            (run_id,),
        ).fetchall()
    finally:
        connection.close()

    findings = [
        {
            "type": row["finding_type"],
            "explanation": row["explanation"],
            "rule_threshold": row["rule_threshold"],
            "observed_value": row["observed_value"],
            "supporting_records": json.loads(row["supporting_records_json"]),
        }
        for row in finding_rows
    ]

    return {
        "run_id": run_row["run_id"],
        "created_at": run_row["created_at"],
        "reference_date": run_row["reference_date"],
        "handoff_threshold": run_row["handoff_threshold"],
        "aging_threshold_days": run_row["aging_threshold_days"],
        "repeated_work_threshold": run_row["repeated_work_threshold"],
        "total_records": run_row["total_records"],
        "findings_count": len(findings),
        "findings": findings,
    }
