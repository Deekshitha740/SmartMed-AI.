
import os
import json
import firebase_admin
from firebase_admin import credentials, db

DATABASE_URL = (
    "https://smartmed-ai-f75ab-default-rtdb."
    "asia-southeast1.firebasedatabase.app"
)

if not firebase_admin._apps:
    firebase_credentials = os.environ.get("FIREBASE_CREDENTIALS")

    if firebase_credentials:
        credential_data = json.loads(firebase_credentials)
        cred = credentials.Certificate(credential_data)
    else:
        raise ValueError(
            "Firebase credentials are not configured."
        )

    firebase_admin.initialize_app(
        cred,
        {"databaseURL": DATABASE_URL}
    )

weekly_schedule_ref = db.reference(
    "SmartMed/weekly_schedule"
)

print("Firebase connected successfully!")
