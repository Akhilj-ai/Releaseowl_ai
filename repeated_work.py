#task-10

def repeated_work(records):
    category_counts ={}

    for i in records:
        category = i.get("category")

        if not category:
            continue

        if category not in category_counts:
            category_counts[category] = []

        category_counts[category].append(i["id"])

    repeated_categories = []
    for category, record_ids in category_counts.items():
        if len(record_ids) >= 5:
            repeated_categories.append({
            "category": category,
            "record_count": len(record_ids),
            "record_ids": record_ids,
            "reason": (
                f"This category has {len(record_ids)} records. "
                "The repeated pattern deserves investigation "
                "to identify possible process improvements."
            )
        })
    return repeated_categories