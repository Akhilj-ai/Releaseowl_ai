#task-8

from datetime import datetime

def identify_aging_records(records, reference_date):
    aging_records = []

    reference_time = datetime.fromisoformat(reference_date)
    for i in records:
        if i.get("status", "").strip().lower() != "open":
            continue

        created_time = datetime.fromisoformat(i["created_at"])
        age_days = (reference_time - created_time).total_seconds() / 86400

        if age_days > 7 :
            aging_records.append({
                "id": i["id"],
                "source": i["source"],
                "created_at": i["created_at"],
                "age_days": round(age_days, 2)          
           })
            
    aging_records.sort(
        key= lambda i: i["age_days"],
        reverse = True
    )

    return aging_records
