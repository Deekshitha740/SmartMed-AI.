
import firebase_admin
from firebase_admin import credentials, db
from pathlib import Path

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

# Select weekly schedule
ref = db.reference("SmartMed/weekly_schedule")

# Display sessions
sessions = ref.get()

print("\nSMARTMED WEEKLY SCHEDULE")

for index, session in enumerate(sessions):
    print(
        index,
        session["day"],
        session["session"],
        "-",
        session["status"]
    )

# Select a session
index = int(input("\nEnter session number (0-20): "))

if 0 <= index < len(sessions):

    selected_session = sessions[index]

    print("\nSelected:", selected_session["day"], selected_session["session"])

    print("1. Package Removal Detected")
    print("2. Pending")

    choice = input("Enter your choice: ")

    if choice == "1":
        new_status = "Package Removal Detected"
    elif choice == "2":
        new_status = "Pending"
    else:
        print("Invalid choice")
        exit()

    # Update Firebase
    ref.child(str(index)).update({
        "status": new_status
    })

    print("\nFirebase status updated successfully!")

else:
    print("Invalid session number!")
