
import firebase_admin
from firebase_admin import credentials, db
from pathlib import Path
from datetime import datetime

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

# Get current date and time
now = datetime.now()
current_day = now.strftime("%A")
current_time = now.strftime("%H:%M")

print("Current day:", current_day)
print("Current time:", current_time)

# Read weekly schedule from Firebase
ref = db.reference("SmartMed/weekly_schedule")
sessions = ref.get()

if not sessions:
    print("No medicine schedule found!")
    exit()

updated_count = 0

# Check today's sessions
for index, session in enumerate(sessions):

    if session["day"] == current_day:

        scheduled_time = session["time"]
        status = session["status"]

        if (
            scheduled_time != "Not set"
            and scheduled_time <= current_time
            and status == "Pending"
        ):

            ref.child(str(index)).update({
                "status": "Missed"
            })

            print(
                session["session"],
                "- Marked as Missed"
            )

            updated_count += 1

print("\nMissed-session detection completed!")
print("Total sessions marked missed:", updated_count)
