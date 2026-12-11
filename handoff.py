#task-9

from config import get_handoff_threshold


def identify_handoff_friction(records, threshold=None):
    active_threshold = get_handoff_threshold() if threshold is None else threshold
    flagged_records = []
    for i in records:
        owner_changes = i.get("owner_changes", 0)

        if owner_changes > active_threshold:
            flagged_records.append({
                "id": i["id"],
                "source": i["source"],
                "owner_changes": owner_changes,
                "reason": f"Record changed owners {owner_changes} times (threshold > {active_threshold})"
            })
    total_records = len(records)

    if total_records > 0:
        percentage = round((len(flagged_records) / total_records) * 100, 2)
    else:
        percentage = 0

    return flagged_records, percentage
