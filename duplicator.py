#task-5

def remove_duplicates(records):

    unique_records = []
    duplicates = []

    seen = set()

    for record in records: #one record after one

        key = (record["source"], record["id"]) 

        if key not in seen:
            seen.add(key)
            unique_records.append(record)

        else:
            duplicates.append(record)

    return unique_records, duplicates
