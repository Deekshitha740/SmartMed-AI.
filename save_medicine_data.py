
import json
from pathlib import Path

# Seven days
days = [
    "Monday", "Tuesday", "Wednesday",
    "Thursday", "Friday", "Saturday", "Sunday"
]

# Three medicine sessions
sessions = ["Morning", "Afternoon", "Night"]

medicine_database = []

# Generate 21 records
for day in days:
    for session in sessions:

        record = {
            "day": day,
            "session": session,
            "medicine_name": "Not assigned",
            "time": "Not set",
            "status": "Pending"
        }

        medicine_database.append(record)

# Find the Database folder
project_folder = Path(__file__).resolve().parent.parent
database_folder = project_folder / "Database"

# Save records as JSON
file_path = database_folder / "weekly_medicine_data.json"

with open(file_path, "w") as file:
    json.dump(medicine_database, file, indent=4)

print("Medicine data saved successfully!")
print("Total records:", len(medicine_database))
print("Saved location:", file_path)
