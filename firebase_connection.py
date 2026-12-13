
import firebase_admin
from firebase_admin import credentials, db
from pathlib import Path

# Locate Firebase credentials
credential_path = (
    Path.home()
    / "Documents"
    / "firebase-credentials"
    / "smartmed-service-account.json.json"
)

# Firebase database URL
database_url = "https://smartmed-ai-f75ab-default-rtdb.asia-southeast1.firebasedatabase.app"

# Connect to Firebase
cred = credentials.Certificate(str(credential_path))

firebase_admin.initialize_app(cred, {
    "databaseURL": database_url
})

print("SmartMed connected to Firebase successfully!")

# Create a test record
test_ref = db.reference("SmartMed/connection_test")

test_ref.set({
    "project": "SmartMed AI",
    "connection": "Successful"
})

print("Test data uploaded successfully!")
