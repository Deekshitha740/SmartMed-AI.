
import json
from pathlib import Path

# Locate the medicine database
project_folder = Path(__file__).resolve().parent.parent

file_path = (
    project_folder
    / "Database"
    / "weekly_medicine_data.json"
)

# Read medicine records
with open(file_path, "r") as file:
    medicine_database = json.load(file)

# Count medicine statuses
detected = 0
pending = 0
missed = 0

for record in medicine_database:

    status = record["status"]

    if status == "Package Removal Detected":
        detected += 1

    elif status == "Pending":
        pending += 1

    elif status == "Missed":
        missed += 1

# Display weekly report
print("\n===== SMARTMED WEEKLY REPORT =====")

print("Total sessions:", len(medicine_database))

print("Package removals detected:", detected)

print("Pending sessions:", pending)

print("Missed sessions:", missed)

print("=================================")
