#task-22

def average_owner_changes(records):
    if not records:
        return 0.0

    total = 0
    for i in records:
        total += i["owner_changes"]
    return total / len(records)
