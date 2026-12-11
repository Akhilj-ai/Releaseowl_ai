#Task-3


from datetime import datetime
Allowed_sources = ["Salesforce","ServiceNow","Jira"]
required_fields = [
    "id",
    "source",
    "title",
    "status",
    "priority",
    "created_at",
    "owner_changes"
]

def validate_records(records):
    accepted = []
    rejected = []

    for i in records:
        reasons = []

        for field in required_fields:
            if field not in i or i[field] is None:
                reasons.append(f"Missing required field: {field}")

        if "source" in i:
            if i["source"] not in Allowed_sources:
                reasons.append("Invalid source name")

        if "created_at" in i:
            try:
                datetime.fromisoformat(
                    i["created_at"].replace("Z","+00:00")
                )
            except (ValueError, AttributeError):
                reasons.append("Invalid created_at timestamp")

        if "owner_changes" in i:
            try:
                if (
                    isinstance(i["owner_changes"], bool)
                    or not isinstance(i["owner_changes"], int)
                    or i["owner_changes"] < 0
                ):
                    reasons.append("owner_changes must be a non-negative integer")
            except TypeError:
                reasons.append("Invalid owner_changes value")

        if reasons:
            rejected.append({
                "records": i,
                "reasons": reasons
            })
        else:
            accepted.append(i)

    return accepted, rejected