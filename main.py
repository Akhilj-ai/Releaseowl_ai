#task-2

import json
def load_records(file_path):
    try:
        with open(file_path, "r") as file:
            data = json.load(file)
            records = data["records"]

            if not records:
                print("the json file contains an empty list")
                return[]
            print("Records loaded successfully")
            return records
    except FileExistsError:
        print("Error: File not found")
    except json.JSONDecodeError:
        print("Error: invalid Json Format")
    except KeyError:
        print("Error: 'records' field is missing")
        return[]
    
records = load_records("data/sample_records.json")
print("total records:", len(records))

#task-3

from validate import validate_records
accepted, rejected = validate_records(records)
print("Accepted records:", len(accepted))
print("Rejected records:", len(rejected))

for item in rejected:
    print(item["record"]["id"],":", item["reasons"])

#task-4

from normalize import normalize_status

normalized_records, unknown_statuses = normalize_status(accepted)

print("Total normalized records:", len(normalized_records))

print("\nUnknown statuses:")
for item in unknown_statuses:
    print(item)

print("\nSample normalized records:")
for i in normalized_records[:5]:
    print(i["id"], ":", i["status"])

#task-5

from duplicator import remove_duplicates

unique_records, duplicates = remove_duplicates(normalized_records)

print("Original records:", len(normalized_records))
print("Unique records:",len(unique_records))
print("Duplicate records:",len(duplicates))

print("Duplicate detqils:")

for record in duplicates:
    print(record["source"], "-" , record["id"])

#task-6

from summary import generate_summary

summary = generate_summary(unique_records)
print("\n------SUMMARY-----------------------------------------------------")

print("Total records:" , summary["total_records"])
print("Open records:", summary["open_records"])
print("Resolved records:" , summary["resolved_records"])

print("Records by source:")
print(summary["source_counts"])

print("Records by priority:")
print(summary["priority_counts"])

#task-7

from resolution_time import calculate_resolution_times
resolution_times, missing_dates, invalid_dates, average_hours = (
    calculate_resolution_times(unique_records)
)
print("\n-------Resolution Time------------------------------")
print("Individual resolution times:")
for item in resolution_times:
    print(item["id"], ":" , item["resolution_hours"], "hours")

print("Records with missing resolution dates:")
print(missing_dates)

print("Records with invalid dates:")
print(invalid_dates)

print("Average resolution time:", average_hours, "hours")

#task- 8

from aging import identify_aging_records

reference_date = "2026-12-09T00:00:00"

aging_records = identify_aging_records(
    unique_records,
    reference_date 
)
print("\n---------Aging records--------------------------------------")
for i in aging_records:
    print(
        i["id"],
        "-",
        i["age_days"],
        "days"
    )
print("total aging records:", len(aging_records))


#task-9
from handoff import identify_handoff_friction
flagged_records, percentage = identify_handoff_friction(unique_records)
print("\n----------------------Handoff Friction---------------------------------")

for i in flagged_records:
    print(
        i["id"],
        "|  Source:", i["source"] ,
        "|  Owner changes:" , i["owner_changes"] ,
        "|  Evidence:" , i["reason"] 
    )

print("Total flagged records:", len(flagged_records))
print("Handoff friction perecentage: ", percentage,"%")


#task- 10

from repeated_work import repeated_work

repeated_categories = repeated_work(unique_records)

print("\n-------------------Repeated Work-----------------------")

for item in repeated_categories:
    print("\nCategory:" , item["category"])
    print("Record count:", item["record_count"])
    print("Record IDs",item["record_ids"])
    print("Reason:",item["reason"])

print("Total repeated categories:", len(repeated_categories))