#task-5

def remove_duplicates(records):

    unique_records = []
    duplicates = []

    seen = set()

    for i in records:

        key = (i["source"], i["id"])

        if key not in seen:
            seen.add(key)
            unique_records.append(i)

        else:
            duplicates.append(i)

    return unique_records, duplicates
