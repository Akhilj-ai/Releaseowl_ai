#task-21
#task-25

import json
import logging
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import anyio

from analysis_runs import execute_analysis_run, get_run_findings
from api import app
from config import get_db_path, get_external_api_token, get_external_api_url, get_handoff_threshold
from connector import fetch_all_records, fetch_page_with_retry
from database import get_connection, init_db, insert_records, save_validated_records
from duplicator import remove_duplicates
from handoff import identify_handoff_friction
from logger import get_logger
from metrics import average_owner_changes
from mock_api import MockHTTPError
from normalize import normalize_status
from sql_queries import (
    get_categories_with_at_least_five_records,
    get_open_records_by_source,
    get_top_five_owner_changes,
)
from validate import validate_records


async def send_asgi_request(method, path, body=b""):
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("utf-8"),
        "query_string": b"",
        "headers": [(b"content-type", b"application/json")],
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
    }
    sent = []
    body_sent = False

    async def receive():
        nonlocal body_sent
        if not body_sent:
            body_sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        sent.append(message)

    await app(scope, receive, send)
    start_msg = next(m for m in sent if m["type"] == "http.response.start")
    raw_body = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
    return start_msg["status"], json.loads(raw_body.decode("utf-8"))


class MemoryLogHandler(logging.Handler):
    def __init__(self):
        super().__init__()
        self.messages = []

    def emit(self, record):
        self.messages.append(self.format(record))


def make_record(
    record_id="REC-1",
    source="Salesforce",
    status="Open",
    created_at="2026-12-08T10:00:00",
    resolved_at=None,
    owner_changes=1,
    category="Access Management",
):
    return {
        "id": record_id,
        "source": source,
        "title": f"Issue {record_id}",
        "status": status,
        "priority": "High",
        "created_at": created_at,
        "resolved_at": resolved_at,
        "owner_changes": owner_changes,
        "category": category,
    }


class TestSupportService(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.temp_dir.name) / "test_records.db")
        self.env_patcher = patch.dict(
            os.environ,
            {
                "DB_PATH": self.db_path,
                "EXTERNAL_API_URL": "https://test-api.local/records",
                "EXTERNAL_API_TOKEN": "super-secret-token-123",
                "HANDOFF_THRESHOLD": "3",
            },
        )
        self.env_patcher.start()

    def tearDown(self):
        self.env_patcher.stop()
        self.temp_dir.cleanup()

    # Expected: valid records pass validation and Closed/In Progress normalize to resolved/open.
    def test_valid_input(self):
        records = [
            make_record("A1", "Salesforce", "Closed", resolved_at="2026-12-08T12:00:00"),
            make_record("A2", "Jira", " In Progress "),
        ]
        accepted, rejected = validate_records(records)
        normalized, unknown = normalize_status(accepted)

        self.assertEqual(len(accepted), 2)
        self.assertEqual(rejected, [])
        self.assertEqual(unknown, [])
        self.assertEqual([r["status"] for r in normalized], ["resolved", "open"])

    # Expected: malformed created_at timestamp is rejected with 'Invalid created_at timestamp'.
    def test_invalid_timestamp(self):
        records = [make_record("BAD-1", "ServiceNow", created_at="not-a-timestamp")]
        accepted, rejected = validate_records(records)

        self.assertEqual(accepted, [])
        self.assertEqual(len(rejected), 1)
        self.assertIn("Invalid created_at timestamp", rejected[0]["reasons"])

    # Expected: same (source, id) deduplicates to 1; same id across different sources stays 2;
    # importing twice into SQLite keeps 2 rows and updates status in place.
    def test_duplicate_handling_and_safe_reimport(self):
        records = [
            make_record("ID-1", "Salesforce", "open"),
            make_record("ID-1", "Salesforce", "open"),
            make_record("ID-1", "Jira", "open"),
        ]
        unique, duplicates = remove_duplicates(records)
        self.assertEqual(len(unique), 2)
        self.assertEqual(len(duplicates), 1)

        init_db(db_path=self.db_path)
        self.assertEqual(insert_records(unique, db_path=self.db_path), {"inserted": 2, "updated": 0})
        self.assertEqual(insert_records(unique, db_path=self.db_path), {"inserted": 0, "updated": 2})

        updated = [make_record("ID-1", "Salesforce", "resolved", resolved_at="2026-12-08T15:00:00", owner_changes=2)]
        insert_records(updated, db_path=self.db_path)

        conn = get_connection(db_path=self.db_path)
        try:
            count = conn.execute("SELECT COUNT(*) FROM records").fetchone()[0]
            sf_row = conn.execute(
                "SELECT status, resolved_at, owner_changes FROM records WHERE source='Salesforce' AND id='ID-1'"
            ).fetchone()
        finally:
            conn.close()

        self.assertEqual(count, 2)
        self.assertEqual(sf_row, ("resolved", "2026-12-08T15:00:00", 2))

    # Expected: importing sample_records.json twice keeps exactly 19 rows in SQLite.
    def test_repeated_sample_import(self):
        first = save_validated_records("data/sample_records.json", db_path=self.db_path)
        second = save_validated_records("data/sample_records.json", db_path=self.db_path)

        conn = get_connection(db_path=self.db_path)
        try:
            count = conn.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        finally:
            conn.close()

        self.assertEqual(first, (19, 2, 1))
        self.assertEqual(second, (19, 2, 1))
        self.assertEqual(count, 19)

    # Expected: empty lists return empty outputs, 0 percentage, 0.0 average, and 0 findings.
    def test_empty_input(self):
        self.assertEqual(validate_records([]), ([], []))
        self.assertEqual(normalize_status([]), ([], []))
        self.assertEqual(remove_duplicates([]), ([], []))
        self.assertEqual(identify_handoff_friction([]), ([], 0))
        self.assertEqual(average_owner_changes([]), 0.0)

        run_result = execute_analysis_run([], db_path=self.db_path)
        self.assertEqual(run_result["total_records"], 0)
        self.assertEqual(run_result["findings_count"], 0)
        self.assertEqual(run_result["findings"], [])

    # Expected: at threshold=3, 3 is not flagged and 4+ is flagged; at threshold=5, only 6 is flagged.
    def test_exact_handoff_threshold(self):
        records = [
            make_record("H3", "Jira", owner_changes=3),
            make_record("H4", "Jira", owner_changes=4),
            make_record("H5", "Jira", owner_changes=5),
            make_record("H6", "Jira", owner_changes=6),
        ]

        flagged_3, pct_3 = identify_handoff_friction(records, threshold=3)
        self.assertEqual([r["id"] for r in flagged_3], ["H4", "H5", "H6"])
        self.assertEqual(pct_3, 75.0)

        flagged_5, pct_5 = identify_handoff_friction(records, threshold=5)
        self.assertEqual([r["id"] for r in flagged_5], ["H6"])
        self.assertEqual(pct_5, 25.0)

    # Expected: two runs keep separate run_ids and findings; unknown run returns None / HTTP 404.
    def test_run_isolation_and_findings_endpoint(self):
        run1_records = [make_record("R1-1", "Jira", status="Open", owner_changes=5, category="Network")]
        run2_records = [
            make_record(f"R2-{i}", "Salesforce", status="Resolved", resolved_at="2026-12-08T12:00:00", owner_changes=1)
            for i in range(1, 6)
        ]

        run1 = execute_analysis_run(run1_records, db_path=self.db_path)
        run2 = execute_analysis_run(run2_records, db_path=self.db_path)

        self.assertNotEqual(run1["run_id"], run2["run_id"])
        self.assertEqual([f["type"] for f in get_run_findings(run1["run_id"], db_path=self.db_path)["findings"]], ["handoff_friction"])
        self.assertEqual([f["type"] for f in get_run_findings(run2["run_id"], db_path=self.db_path)["findings"]], ["repeated_work"])
        self.assertIsNone(get_run_findings("missing-run", db_path=self.db_path))

        status, body = anyio.run(send_asgi_request, "GET", f"/runs/{run1['run_id']}/findings")
        self.assertEqual(status, 200)
        finding = body["findings"][0]
        self.assertEqual(set(finding.keys()), {"type", "explanation", "rule_threshold", "observed_value", "supporting_records"})
        self.assertEqual(finding["supporting_records"], [{"source": "Jira", "id": "R1-1"}])

        status_404, _ = anyio.run(send_asgi_request, "GET", "/runs/missing-run/findings")
        self.assertEqual(status_404, 404)

    # Expected: SQL queries return open counts per source, top 5 owner_changes, and Access Management (9).
    def test_three_sql_queries(self):
        save_validated_records("data/sample_records.json", db_path=self.db_path)

        self.assertEqual(
            get_open_records_by_source(db_path=self.db_path),
            [
                {"source": "Jira", "open_count": 3},
                {"source": "Salesforce", "open_count": 3},
                {"source": "ServiceNow", "open_count": 1},
            ],
        )
        top5 = get_top_five_owner_changes(db_path=self.db_path)
        self.assertEqual(len(top5), 5)
        self.assertEqual(top5[0]["id"], "SF04")
        self.assertEqual(top5[0]["owner_changes"], 5)
        self.assertEqual(
            get_categories_with_at_least_five_records(db_path=self.db_path),
            [{"category": "Access Management", "record_count": 9}],
        )

    # Expected: [] -> 0.0, [4] -> 4.0, [1, 2, 6] -> 3.0.
    def test_average_owner_changes(self):
        self.assertEqual(average_owner_changes([]), 0.0)
        self.assertEqual(average_owner_changes([{"owner_changes": 4}]), 4.0)
        self.assertEqual(
            average_owner_changes([{"owner_changes": 1}, {"owner_changes": 2}, {"owner_changes": 6}]),
            3.0,
        )

    # Expected: env settings load dynamically; logs contain 401 and run_id but never token or title payload.
    def test_config_and_safe_logging(self):
        self.assertEqual(get_db_path(), self.db_path)
        self.assertEqual(get_external_api_url(), "https://test-api.local/records")
        self.assertEqual(get_external_api_token(), "super-secret-token-123")
        self.assertEqual(get_handoff_threshold(), 3)

        handlers = []
        for name in ("connector", "analysis_runs", "database", "api"):
            lgr = get_logger(name)
            h = MemoryLogHandler()
            h.setFormatter(logging.Formatter("%(levelname)s | %(message)s"))
            for flt in lgr.handlers[0].filters:
                h.addFilter(flt)
            lgr.addHandler(h)
            handlers.append((lgr, h))

        try:
            with self.assertRaises(MockHTTPError):
                fetch_page_with_retry(1, failure=401)

            secret_title = "PRIVATE_PAYLOAD_TEXT"
            rec = make_record("LOG-1", "Salesforce", owner_changes=4)
            rec["title"] = secret_title
            run_res = execute_analysis_run([rec], db_path=self.db_path)

            logs = "\n".join(m for _, h in handlers for m in h.messages)
            self.assertIn("401", logs)
            self.assertIn(run_res["run_id"], logs)
            self.assertNotIn("super-secret-token-123", logs)
            self.assertNotIn(secret_title, logs)
        finally:
            for lgr, h in handlers:
                lgr.removeHandler(h)

    # Expected: connector gathers 6 records over 3 pages; 401 does not retry; 429 and timeout retry.
    def test_connector_pagination_and_retries(self):
        records = fetch_all_records()
        self.assertEqual(len(records), 6)

        with patch("connector.get_mock_page_with_failure", side_effect=MockHTTPError(401)) as fn:
            with self.assertRaises(MockHTTPError):
                fetch_page_with_retry(1, failure=401, max_retries=3)
            self.assertEqual(fn.call_count, 1)

        with patch("connector.get_mock_page_with_failure", side_effect=MockHTTPError(429)) as fn:
            with self.assertRaises(MockHTTPError):
                fetch_page_with_retry(1, failure=429, max_retries=2)
            self.assertEqual(fn.call_count, 3)

        with patch("connector.get_mock_page_with_failure", side_effect=TimeoutError("timeout")) as fn:
            with self.assertRaises(TimeoutError):
                fetch_page_with_retry(1, failure="timeout", max_retries=2)
            self.assertEqual(fn.call_count, 3)

    # Expected: /health 200, POST /records returns 1 accepted / 1 rejected, POST /runs + GET findings 200.
    def test_api_endpoints(self):
        status_h, body_h = anyio.run(send_asgi_request, "GET", "/health")
        self.assertEqual(status_h, 200)
        self.assertEqual(body_h["status"], "healthy")

        payload = json.dumps([
            make_record("API-1", "Salesforce", "Done", owner_changes=4),
            make_record("API-2", "Salesforce", "PendingReview", owner_changes=1),
        ]).encode("utf-8")
        status_p, body_p = anyio.run(send_asgi_request, "POST", "/records", payload)
        self.assertEqual(status_p, 200)
        self.assertEqual(body_p["accepted_count"], 1)
        self.assertEqual(body_p["rejected_count"], 1)

        run_payload = json.dumps([
            make_record("API-3", "Jira", "Open", created_at="2026-11-20T10:00:00", owner_changes=4)
        ]).encode("utf-8")
        status_r, body_r = anyio.run(send_asgi_request, "POST", "/runs", run_payload)
        self.assertEqual(status_r, 200)

        status_f, body_f = anyio.run(send_asgi_request, "GET", f"/runs/{body_r['run_id']}/findings")
        self.assertEqual(status_f, 200)
        self.assertEqual({f["type"] for f in body_f["findings"]}, {"aging_work", "handoff_friction"})

    # Expected: changing handoff threshold from 3 to 5 drops handoff findings on sample data from 4 to 0.
    def test_walkthrough_threshold_3_to_5(self):
        with open("data/sample_records.json", "r", encoding="utf-8") as f:
            sample = json.load(f)["records"]

        run_3 = execute_analysis_run(sample, handoff_threshold=3, db_path=self.db_path)
        run_5 = execute_analysis_run(sample, handoff_threshold=5, db_path=self.db_path)

        h3 = [f for f in run_3["findings"] if f["type"] == "handoff_friction"]
        h5 = [f for f in run_5["findings"] if f["type"] == "handoff_friction"]

        self.assertEqual(len(h3), 4)
        self.assertEqual({f["supporting_records"][0]["id"] for f in h3}, {"J01", "SF03", "SF04", "J03"})
        self.assertEqual(len(h5), 0)


if __name__ == "__main__":
    unittest.main()
