
import firebase_admin
from firebase_admin import credentials, db
from pathlib import Path

# Firebase service account location
CREDENTIAL_PATH = Path(
    r"C:\Users\Admin\Documents\firebase-credentials\smartmed-service-account.json.json"
)

# Firebase Realtime Database URL
DATABASE_URL = (
    "https://smartmed-ai-f75ab-default-rtdb."
    "asia-southeast1.firebasedatabase.app"
)

# Initialize Firebase only once
if not firebase_admin._apps:
    cred = credentials.Certificate(str(CREDENTIAL_PATH))

    firebase_admin.initialize_app(
        cred,
        {"databaseURL": DATABASE_URL}
    )

# Database reference
weekly_schedule_ref = db.reference("SmartMed/weekly_schedule")

print("Firebase connected successfully!")
