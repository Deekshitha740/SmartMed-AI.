
from flask import Flask, render_template
from firebase_config import weekly_schedule_ref

app = Flask(__name__)

@app.route("/")
def dashboard():
    try:
        schedule = weekly_schedule_ref.get()

        if schedule is None:
            schedule = {}

        if isinstance(schedule, dict):
            sessions = list(schedule.values())
        elif isinstance(schedule, list):
            sessions = [item for item in schedule if item is not None]
        else:
            sessions = []

        total = len(sessions)
        completed = sum(
            1 for item in sessions
            if isinstance(item, dict)
            and str(item.get("status", "")).lower() == "completed"
        )
        pending = sum(
            1 for item in sessions
            if isinstance(item, dict)
            and str(item.get("status", "")).lower() == "pending"
        )
        missed = sum(
            1 for item in sessions
            if isinstance(item, dict)
            and str(item.get("status", "")).lower() == "missed"
        )

        error = None

    except Exception as e:
        total = completed = pending = missed = 0
        sessions = []
        error = str(e)

    return render_template(
        "index.html",
        total=total,
        completed=completed,
        pending=pending,
        missed=missed,
        sessions=sessions,
        error=error
    )


if __name__ == "__main__":
    app.run(debug=True)
