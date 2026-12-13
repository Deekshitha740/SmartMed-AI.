
import json
from pathlib import Path

# Find JSON file
project_folder = Path(__file__).resolve().parent.parent
json_path = project_folder / "Database" / "weekly_medicine_data.json"

# Sample testing timings
session_times = {
    "Morning": "08:00",
    "Afternoon": "13:00",
    "Night": "20:00"
}

# Read existing data
with open(json_path, "r") as file:
    medicine_data = json.load(file)

# Assign timings
for session in medicine_data:
    session["time"] = session_times[session["session"]]

# Save updated data
with open(json_path, "w") as file:
    json.dump(medicine_data, file, indent=4)

print("Timings assigned successfully!")
print("Total sessions updated:", len(medicine_data))
