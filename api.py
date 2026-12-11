import json
from fastapi import Body, FastAPI, HTTPException, Query

from analysis_runs import DEFAULT_REFERENCE_DATE, execute_analysis_run, get_run_findings
from logger import get_logger
from normalize import normalize_status
from validate import validate_records

app = FastAPI()
logger = get_logger("api")

#task-13
def get_available_records():
    with open("data/sample_records.json","r") as file:
        data = json.load(file)

    records = data["records"]

    accepted, rejected = validate_records(records)
    normalized, unknown_statuses = normalize_status(accepted)

    available_records = [
        i for i in normalized
        if i["status"] in ["open", "resolved"]
    ]

    return available_records

@app.get("/records")

def get_records(
    source: str = None,
    status: str = None,
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0)
):
    records = get_available_records()

    if source:
        records = [
            i for i in records
            if i["source"].lower() == source.lower()
        ]

    if status:
        records = [
            i for i in records
            if i["status"].lower() == status.lower()
        ]

    records.sort(key= lambda i: (i["source"], i["id"]))

    total = len(records)   #total records before pagonation

    records = records[offset:offset + limit]  #pagination

    return {
        "total_records": len(records),
        "limit": limit,
        "offset": offset,
        "records": records
    }

@app.get("/health")

#task-11
def health_check():
    return{
        "task": "Task-11",
        "status": "healthy",
        "message": "API is running successfully Working!!!!!"
    }

#task_12

@app.post("/records")
def ingest_records(records: list[dict]):

    accepted, rejected = validate_records(records)

    final_accepted = []
    final_rejected = rejected.copy()

    for i in accepted:
        normalized, unknown_statuses = normalize_status([i])

        if unknown_statuses:
            final_rejected.append({
                "record": i,
                "reasons": [
                    f"Unknown status: {unknown_statuses[0]['status']}"
                ]
            })
        else:
            final_accepted.extend(normalized)

    for item in final_rejected:
        rec = item.get("record") or item.get("records") or {}
        logger.warning(
            "Ingestion validation failure source=%s id=%s reasons=%s",
            rec.get("source"),
            rec.get("id"),
            item.get("reasons"),
        )

    logger.info(
        "Record ingestion processed: received=%d accepted=%d rejected=%d",
        len(records),
        len(final_accepted),
        len(final_rejected),
    )

    return{
        "accepted_count": len(final_accepted),
        "rejected_count": len(final_rejected),
        "accepted_records": final_accepted,
        "rejected_records": final_rejected
    }


#task-19
#task-20
@app.post("/runs")
def create_analysis_run(
    records: list[dict] | None = Body(default=None),
    reference_date: str = Query(default=DEFAULT_REFERENCE_DATE),
    handoff_threshold: int | None = Query(default=None, ge=0),
):
    if records is None:
        with open("data/sample_records.json", "r", encoding="utf-8") as file:
            records = json.load(file)["records"]

    return execute_analysis_run(
        records=records,
        reference_date=reference_date,
        handoff_threshold=handoff_threshold,
    )


#task-20
@app.get("/runs/{run_id}/findings")
def read_run_findings(run_id: str):
    result = get_run_findings(run_id)
    if result is None:
        logger.warning("Requested findings for unknown run_id=%s", run_id)
        raise HTTPException(
            status_code=404,
            detail=f"Analysis run '{run_id}' not found",
        )
    return result