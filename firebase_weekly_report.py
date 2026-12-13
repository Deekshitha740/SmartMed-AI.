
import firebase_admin
from firebase_admin import credentials, db
from pathlib import Path
from collections import Counter

# Firebase credentials
credential_path = (
    Path.home()
    / "Documents"
    / "firebase-credentials"
    / "smartmed-service-account.json.json"
)

database_url = "https://smartmed-ai-f75ab-default-rtdb.asia-southeast1.firebasedatabase.app"

# Connect to Firebase
if not firebase_admin._apps:
    cred = credentials.Certificate(str(credential_path))
    firebase_admin.initialize_app(cred, {
        "databaseURL": database_url
    })

# Get weekly data
ref = db.reference("SmartMed/weekly_schedule")
sessions = ref.get()

if not sessions:
    print("No weekly data found!")
    exit()

# Count statuses
status_count = Counter(
    session["status"] for session in sessions
)

print("\n========== SMARTMED WEEKLY REPORT ==========")

print("Total sessions:", len(sessions))
print("Package Removal Detected:", status_count["Package Removal Detected"])
print("Pending:", status_count["Pending"])
print("Missed:", status_count["Missed"])

print("\n========== DAY-WISE REPORT ==========")

days = [
    "Monday", "Tuesday", "Wednesday",
    "Thursday", "Friday", "Saturday", "Sunday"
]

for day in days:
    daily_sessions = [
        session for session in sessions
        if session["day"] == day
    ]

    daily_count = Counter(
        session["status"] for session in daily_sessions
    )

    print("\n", day)
    print("Detected:", daily_count["Package Removal Detected"])
    print("Pending:", daily_count["Pending"])
    print("Missed:", daily_count["Missed"])

print("\n============================================")
print("Weekly report generated successfully!")
