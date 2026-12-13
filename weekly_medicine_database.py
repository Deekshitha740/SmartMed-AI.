
# SmartMed AI - Weekly Medicine Database

days = [
    "Monday", "Tuesday", "Wednesday",
    "Thursday", "Friday", "Saturday", "Sunday"
]

sessions = ["Morning", "Afternoon", "Night"]

medicine_database = []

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


# Display all medicine records

for record in medicine_database:

    print(record)

print("\nTotal medicine sessions:",
      len(medicine_database))
