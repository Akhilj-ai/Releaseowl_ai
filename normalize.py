#task-4

def normalize_status(records):

    resolved_statuses = ["closed", "resolved", "done"]
    open_statuses = ["new", "open", "in progress"]

    unknown_statuses = []

    for i in records:

        original_status = i.get("status")

        if not isinstance(original_status, str):
            unknown_statuses.append({
                "id": i.get("id"),
                "status": original_status
            })
            continue

        status = original_status.strip().lower()

        if status in resolved_statuses:
            i["status"] = "resolved"

        elif status in open_statuses:
            i["status"] = "open"

        else:
            unknown_statuses.append({
                "id": i.get("id"),
                "status": original_status
            })

    return records, unknown_statuses

