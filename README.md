# Releaseowl_ai

Support record ingestion, analysis, SQLite persistence, and FastAPI service for tasks 1-25.

## Files

- `data/sample_records.json`: mock Salesforce, ServiceNow, and Jira records
- `validate.py`, `normalize.py`, `duplicator.py`: validation, status normalization, `(source, id)` deduplication
- `summary.py`, `resolution_time.py`, `aging.py`, `handoff.py`, `repeated_work.py`, `metrics.py`: analysis functions
- `mock_api.py`, `connector.py`: paginated mock API and retry handling
- `database.py`, `sql_queries.py`: SQLite storage, safe upsert re-imports, and SQL queries
- `analysis_runs.py`: run-level isolation (`run_id`) and findings storage
- `api.py`: FastAPI endpoints (`/health`, `/records`, `/runs`, `/runs/{run_id}/findings`)
- `config.py`, `.env.example`, `.gitignore`: environment variable settings
- `logger.py`: logging without tokens or full record payloads
- `tests/test_assessment.py`: unit and API tests

## Setup

```bash
uv sync
cp .env.example .env
```

Environment variables (`.env`):
- `DB_PATH=data/records.db`
- `EXTERNAL_API_URL=https://mock-external-api.example.com/v1/records`
- `EXTERNAL_API_TOKEN=replace-with-your-api-token`
- `HANDOFF_THRESHOLD=3`
- `AGING_DAYS_THRESHOLD=7`
- `REPEATED_WORK_THRESHOLD=5`
- `LOG_LEVEL=INFO`

## Run the API

```bash
.venv/bin/uvicorn api:app --reload
```

## Run Tests and Demo

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python demo_tasks_17_to_25.py
```

## API Requests

Health check:
```bash
curl -s http://127.0.0.1:8000/health #health url
```

Ingest records:
```bash
curl -s -X POST http://127.0.0.1:8000/records \ #records url
  -H "Content-Type: application/json" \
  -d '[{"id":"SF99","source":"Salesforce","title":"SSO timeout","status":"In Progress","priority":"High","created_at":"2026-12-01T10:00:00","resolved_at":null,"owner_changes":4,"category":"Access Management"}]'
```

Filter and paginate records:
```bash
curl -s "http://127.0.0.1:8000/records?source=Jira&status=open&limit=5&offset=0" #after filtering and pagination
```

Run analysis and read findings:
```bash
curl -s -X POST "http://127.0.0.1:8000/runs?reference_date=2026-12-09T00:00:00%2B00:00" #after run analysis
curl -s http://127.0.0.1:8000/runs/<run_id>/findings
```

## Handoff Threshold Change (3 to 5)

Changing `HANDOFF_THRESHOLD` from `3` to `5` (or passing `handoff_threshold=5`) changes `handoff_friction` findings on `data/sample_records.json` from 4 records (`J01`, `SF03`, `SF04`, `J03`) to 0 records because the rule checks `owner_changes > threshold` and the highest count in the sample file is 5. Both thresholds are covered in `tests/test_assessment.py`.

## Assumptions and Known Limitations

- Reference date defaults to `2026-12-09T00:00:00+00:00` for repeatable aging calculations.
- `connector.py` reads config from env vars and calls `mock_api.py` instead of a live network API.
- `main.py` runs as a top-level script for tasks 2-10, catches `FileExistsError` instead of `FileNotFoundError`, and reads `item["record"]["id"]` while `validate.py` stores `"records"`.
- `GET /records` in `api.py` reads directly from `data/sample_records.json` and returns the sliced length as `total_records`.


**For README.md and some files, i used 
Chatgpt-- for information,
antigravity-- for error resolving, 
claude-- for finally testing and deploy**

And Thank you Sir for giving me this opportunity to showcase my skills. And with This Assignment I Learned many things like real world development, testing, deployment etc.**# Releaseowl_ai
