#task-17
#task-18
#task-19
#task-20
#task-22
#task-23
#task-24
#task-25

import json
import tempfile
from pathlib import Path

from analysis_runs import execute_analysis_run, get_run_findings
from config import get_settings
from connector import fetch_all_records, fetch_page_with_retry
from database import get_connection, save_validated_records
from metrics import average_owner_changes
from mock_api import MockHTTPError
from sql_queries import (
    get_categories_with_at_least_five_records,
    get_open_records_by_source,
    get_top_five_owner_changes,
)


def main():
    with tempfile.TemporaryDirectory() as tmpdir:
        demo_db = str(Path(tmpdir) / "demo.db")

        print("#task-23 settings:", json.dumps(get_settings(), indent=2))

        first = save_validated_records("data/sample_records.json", db_path=demo_db)
        second = save_validated_records("data/sample_records.json", db_path=demo_db)
        conn = get_connection(db_path=demo_db)
        row_count = conn.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        conn.close()
        print("#task-17 first import:", first, "second import:", second, "rows:", row_count)

        print("#task-18 open by source:", get_open_records_by_source(db_path=demo_db))
        print("#task-18 top 5 owner changes:", get_top_five_owner_changes(db_path=demo_db))
        print("#task-18 categories >= 5:", get_categories_with_at_least_five_records(db_path=demo_db))

        with open("data/sample_records.json", "r", encoding="utf-8") as f:
            sample_records = json.load(f)["records"]

        run_a = execute_analysis_run(sample_records, handoff_threshold=3, db_path=demo_db)
        run_b = execute_analysis_run(sample_records[:3], handoff_threshold=3, db_path=demo_db)
        print("#task-19 run A:", run_a["run_id"], "findings:", run_a["findings_count"])
        print("#task-19 run B:", run_b["run_id"], "findings:", run_b["findings_count"])
        print("#task-20 fetched run B findings:", get_run_findings(run_b["run_id"], db_path=demo_db)["findings_count"])

        print("#task-22 empty:", average_owner_changes([]))
        print("#task-22 single:", average_owner_changes([{"owner_changes": 4}]))
        print("#task-22 several:", average_owner_changes([{"owner_changes": 1}, {"owner_changes": 2}, {"owner_changes": 6}]))

        print("#task-24 connector count:", len(fetch_all_records()))
        try:
            fetch_page_with_retry(1, failure=401, max_retries=1)
        except MockHTTPError as err:
            print("#task-24 handled 401:", err)

        run_t5 = execute_analysis_run(sample_records, handoff_threshold=5, db_path=demo_db)
        h3 = [f for f in run_a["findings"] if f["type"] == "handoff_friction"]
        h5 = [f for f in run_t5["findings"] if f["type"] == "handoff_friction"]
        print("#task-25 handoff threshold=3:", len(h3), "threshold=5:", len(h5))


if __name__ == "__main__":
    main()
