
import json
from pathlib import Path

# Locate the JSON database
project_folder = Path(__file__).resolve().parent.parent
file_path = project_folder / "Database" / "weekly_medicine_data.json"

# Read existing records
with open(file_path, "r") as file:
    medicine_database = json.load(file)

# Get session details
day = input("Enter day: ").strip().title()
session = input("Enter session (Morning/Afternoon/Night): ").strip().title()

# Simulate a sensor event
event = input("Was package removal detected? (yes/no): ").strip().lower()

# Update matching record
found = False

for record in medicine_database:

    if record["day"] == day and record["session"] == session:

        if event == "yes":
            record["status"] = "Package Removal Detected"
        elif event == "no":
            record["status"] = "Pending"
        else:
            print("Invalid event entered.")
            break

        found = True
        print("Status updated:", record["status"])
        break

if found:
    with open(file_path, "w") as file:
        json.dump(medicine_database, file, indent=4)

    print("Database saved successfully!")

elif event in ["yes", "no"]:
    print("Medicine session not found.")
