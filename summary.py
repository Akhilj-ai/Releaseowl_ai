#task-6

def generate_summary(records):
    total_records = len(records)

    open_records = 0 #giving counter 0 
    resolved_records = 0

    source_counts = {}
    priority_counts = {}

    for i in records:
        status = i["status"]

        if status == "open":
            open_records +=1
        
        elif status == "resolved":
            resolved_records +=1
        
        source = i["source"]

        if source not in source_counts:
            source_counts[source] = 0
        
        source_counts[source] += 1

        priority = i["priority"]

        if priority not in priority_counts:
            priority_counts[priority] = 0

        priority_counts[priority] += 1

    summary = {
        "total_records": total_records,
        "open_records": open_records,
        "resolved_records": resolved_records,
        "source_counts": source_counts,
        "priority_counts": priority_counts
    }

    return summary