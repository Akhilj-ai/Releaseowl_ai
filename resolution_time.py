#task-7

from datetime import datetime


def calculate_resolution_times(records):

    resolution_times = []
    missing_dates = []
    invalid_dates = []

    for i in records:

        if i.get("status") != "resolved":
            continue

        created_at = i.get("created_at")
        resolved_at = i.get("resolved_at")

        if not resolved_at:
            missing_dates.append(i["id"])
            continue

        try:
            created_time = datetime.fromisoformat(created_at)
            resolved_time = datetime.fromisoformat(resolved_at)

        except (ValueError, TypeError):
            invalid_dates.append(i["id"])
            continue

        if resolved_time < created_time:
            invalid_dates.append(i["id"])
            continue

        hours = (resolved_time - created_time).total_seconds() / 3600

        resolution_times.append({
            "id": i["id"],
            "resolution_hours": round(hours, 2)
        })

    if resolution_times:
        average_hours = round(
            sum(item["resolution_hours"] for item in resolution_times)
            / len(resolution_times),
            2
        )
    else:
        average_hours = 0

    return resolution_times, missing_dates, invalid_dates, average_hours
