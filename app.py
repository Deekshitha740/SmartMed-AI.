import os
import re
import time
import hmac
import secrets
from datetime import datetime, timedelta, date
from zoneinfo import ZoneInfo
from functools import wraps

from flask import Flask, request, session
from flask import render_template_string
from flask import redirect, jsonify, abort, flash
from werkzeug.security import generate_password_hash
from werkzeug.security import check_password_hash
from firebase_admin import db
from firebase_config import weekly_schedule_ref

app = Flask(__name__)

app.config.update(
    SECRET_KEY=os.environ["SESSION_SECRET"],
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    MAX_CONTENT_LENGTH=8192
)

CAREGIVER_ID = os.environ.get(
    "CAREGIVER_ID", "CARE001"
).upper()

CAREGIVER_PASSWORD = os.environ["CAREGIVER_PASSWORD"]
DEVICE_KEY = os.environ["DEVICE_API_KEY"]

PATIENT_ID = os.environ.get(
    "DEVICE_PATIENT_ID", "PAT001"
).upper()

if min(len(app.secret_key), len(DEVICE_KEY)) < 32:
    raise RuntimeError("Configure strong keys")

if len(CAREGIVER_PASSWORD) < 12:
    raise RuntimeError("Use a longer caregiver password")

CAREGIVER_HASH = generate_password_hash(
    CAREGIVER_PASSWORD
)

DUMMY_HASH = generate_password_hash(
    secrets.token_hex(32)
)

TZ = ZoneInfo("Asia/Kolkata")

SLOTS = ["morning", "noon", "evening"]

ROOT = "SmartMed/v2/patients"

ATTEMPTS = {}


def valid_id(pid):
    return bool(re.fullmatch(
        r"[A-Z][A-Z0-9_-]{2,23}", pid
    ))


if not valid_id(CAREGIVER_ID):
    raise RuntimeError("Invalid caregiver ID")

if not valid_id(PATIENT_ID):
    raise RuntimeError("Invalid device patient ID")

if CAREGIVER_ID == PATIENT_ID:
    raise RuntimeError("Use separate IDs")


def patient_ref(pid):
    if not valid_id(pid):
        abort(404)

    return db.reference(ROOT).child(pid)


def csrf():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(32)

    return session["csrf"]


app.jinja_env.globals["csrf"] = csrf


@app.before_request
def check_csrf():
    if request.method == "POST":
        if request.endpoint != "device_sync":
            supplied = request.form.get("csrf", "")
            expected = session.get("csrf", "")

            if not expected or not hmac.compare_digest(
                supplied.encode(), expected.encode()
            ):
                abort(400, "Refresh page and retry")


@app.after_request
def secure_headers(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def login_required(function):

    @wraps(function)
    def wrapped(*args, **kwargs):

        if session.get("role") not in [
            "caregiver", "patient"
        ]:
            return redirect("/login")

        return function(*args, **kwargs)

    return wrapped


def caregiver_required(function):

    @wraps(function)
    @login_required
    def wrapped(*args, **kwargs):

        if session.get("role") != "caregiver":
            abort(403)

        return function(*args, **kwargs)

    return wrapped


def authorized_patient(pid):

    if session.get("role") != "caregiver":
        if session.get("uid") != pid:
            abort(403)

    p = patient_ref(pid).get()

    if not p or not p.get("name"):
        abort(404)

    return p


def fresh(device, now):

    last = device.get("last_seen", 0)

    return (
        isinstance(last, (int, float))
        and 0 <= now.timestamp() - last <= 45
    )


def schedule_status(entry, event, now):

    if not entry:
        return "Not scheduled"

    today = now.date().isoformat()

    if not entry["start"] <= today <= entry["end"]:
        return "Not scheduled"

    if event and event.get("revision") == entry["revision"]:
        return "Removal detected"

    target = datetime.combine(
        now.date(),
        datetime.strptime(entry["time"], "%H:%M").time(),
        TZ
    )

    if now < target:
        return "Upcoming"

    if now < target + timedelta(minutes=60):
        return "Due"

    return "No removal recorded"


def device_view(p, now):

    schedules = p.get("schedule", {})
    device = p.get("device", {})
    today = now.date().isoformat()

    events = p.get("events", {}).get(today, {})
    online = fresh(device, now)

    rows = []

    for slot in SLOTS:

        entry = schedules.get(slot, {})

        event = events.get(slot, {}).get(
            entry.get("revision", "")
        )

        rows.append({
            "slot": slot,
            "medicine": entry.get("medicine", ""),
            "dose": entry.get("dose", ""),
            "time": entry.get("time", ""),
            "start": entry.get("start", ""),
            "end": entry.get("end", ""),
            "status": schedule_status(entry, event, now),
            "sensor": device.get("sensors", {}).get(
                slot, "UNKNOWN"
            ) if online else "UNKNOWN"
        })

    history = []

    for day, slots in sorted(
        p.get("events", {}).items(), reverse=True
    )[:7]:

        for slot, revisions in slots.items():

            for event in revisions.values():

                history.append({
                    "slot": slot,
                    "medicine": event["medicine"],
                    "when": datetime.fromtimestamp(
                        event["at"], TZ
                    ).strftime("%d-%m-%Y %I:%M:%S %p")
                })

    return {
        "rows": rows,
        "online": online,
        "date": today,
        "clock": now.strftime("%d-%m-%Y %I:%M:%S %p"),
        "history": history[:21]
    }


BASE = """
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<meta name="viewport"
content="width=device-width, initial-scale=1.0">
<title>SmartMed AI</title>

<style>
*{box-sizing:border-box}

body{
    margin:0;
    font-family:Arial,sans-serif;
    background:#edf5f6;
    color:#173846;
}

header{
    background:#123b50;
    color:white;
    padding:20px;
    display:flex;
    justify-content:space-between;
    align-items:center;
    flex-wrap:wrap;
}

header h2{margin:0}

header a{
    color:white;
    margin-right:12px;
}

main{
    max-width:1100px;
    margin:auto;
    padding:20px;
}

.card{
    background:white;
    border-radius:15px;
    padding:22px;
    margin-bottom:18px;
    box-shadow:0 4px 15px #123b5010;
}

.grid{
    display:grid;
    grid-template-columns:
    repeat(auto-fit,minmax(240px,1fr));
    gap:15px;
}

.login{
    max-width:420px;
    margin:60px auto;
}

input,select{
    width:100%;
    padding:11px;
    border:1px solid #cddfe2;
    border-radius:8px;
    margin:6px 0 14px;
}

button,.button{
    display:inline-block;
    background:#087f84;
    color:white;
    border:none;
    padding:11px 18px;
    border-radius:8px;
    cursor:pointer;
    text-decoration:none;
    margin:4px 0;
}

.danger{
    background:#bd4848;
}

label{
    font-size:14px;
    font-weight:bold;
}

.status{
    background:#e5f1f1;
    color:#176c6e;
    padding:8px;
    border-radius:8px;
}

.notice{
    color:#755015;
    background:#fff4dc;
    border-radius:8px;
    padding:12px;
}

table{
    width:100%;
    border-collapse:collapse;
}

td,th{
    padding:12px;
    border-bottom:1px solid #ddd;
    text-align:left;
}

small{
    color:#60777e;
}

</style>
</head>

<body>

<header>

<h2>+ SmartMed AI</h2>

{% if session.get('role') %}

<div>
<a href="/">Dashboard</a>

{% if session.role == 'caregiver' %}
<a href="/legacy">Previous reports</a>
{% endif %}

<form action="/logout" method="post"
style="display:inline">

<input type="hidden" name="csrf"
value="{{csrf()}}">

<button>Logout</button>

</form>
</div>

{% endif %}

</header>

<main>

{% for message in get_flashed_messages() %}
<div class="notice">{{message}}</div>
{% endfor %}

"""


END = """
<p>
<small>
SmartMed AI college prototype.
IR sensors detect package removal,
not actual medicine consumption.
Use dummy medicine during testing.
</small>
</p>
</main>
</body>
</html>
"""


LOGIN = """

<div class="card login">

<h1>Welcome to SmartMed AI</h1>

<p>Caregiver and Patient Login</p>

<form method="post">

<input type="hidden" name="csrf"
value="{{csrf()}}">

<label>Caregiver ID / Patient ID</label>

<input name="uid"
placeholder="CARE001 or PAT001"
required>

<label>Password</label>

<input name="password"
type="password"
maxlength="128"
required>

<button style="width:100%">
Login
</button>

</form>

</div>

"""


CAREGIVER_PAGE = """

<h1>Caregiver Dashboard</h1>

<div class="card">

<h2>Register Patient</h2>

<form method="post" action="/register">

<input type="hidden" name="csrf"
value="{{csrf()}}">

<label>Patient ID</label>

<input name="pid"
placeholder="PAT001" required>

<label>Patient Name</label>

<input name="name"
placeholder="Enter patient name" required>

<label>Patient Password</label>

<input name="password"
type="password"
minlength="12"
maxlength="128"
required>

<button>Register Patient</button>

</form>

<p>Physical medicine box assigned to {{assigned}}</p>

</div>

<div class="card">

<h2>Registered Patients</h2>

{% for pid,p in patients.items() %}

<p>
<strong>{{pid}}</strong> - {{p.name}}

<a class="button"
href="/patient/{{pid}}">
Manage Patient
</a>
</p>

{% else %}

<p>No patients registered.</p>

{% endfor %}

</div>

"""


PATIENT_PAGE = """

<h1>{{p.name}}</h1>

<p>Patient ID: {{pid}}</p>

<div class="card">

<h2>Live Device Monitoring</h2>

<p id="clock">{{view.clock}}</p>

<h3 id="connection">
{{'ESP32 Online' if view.online else 'ESP32 Offline'}}
</h3>

<button type="button" id="enableSound">
Enable Reminder Sound
</button>

</div>

<h2>Medicine Schedule</h2>

<div class="grid">

{% for row in view.rows %}

<div class="card" id="card-{{row.slot}}">

<h2>{{row.slot|capitalize}}</h2>

<p class="medicine">
{{row.medicine or 'Not assigned'}}
</p>

<p class="dose">{{row.dose}}</p>

<h2 class="timing">{{row.time}}</h2>

<p class="status">{{row.status}}</p>

<p>
IR Sensor:
<strong class="sensor">{{row.sensor}}</strong>
</p>

{% if session.role == 'caregiver' %}

<hr>

<form method="post"
action="/schedule/{{pid}}">

<input type="hidden" name="csrf"
value="{{csrf()}}">

<input type="hidden" name="slot"
value="{{row.slot}}">

<label>Tablet Name</label>

<input name="medicine"
value="{{row.medicine}}"
maxlength="60" required>

<label>Prescribed Dosage</label>

<input name="dose"
value="{{row.dose}}"
maxlength="60" required>

<label>Medicine Time</label>

<input type="time"
name="time"
value="{{row.time}}"
required>

<label>Start Date</label>

<input type="date"
name="start"
value="{{row.start or view.date}}"
required>

<label>End Date</label>

<input type="date"
name="end"
value="{{row.end or view.date}}"
required>

<button>Save Schedule</button>

</form>

{% if row.medicine %}

<form method="post"
action="/delete/{{pid}}">

<input type="hidden" name="csrf"
value="{{csrf()}}">

<input type="hidden" name="slot"
value="{{row.slot}}">

<button class="danger">
Delete Medicine
</button>

</form>

{% endif %}

{% endif %}

</div>

{% endfor %}

</div>

<div class="card">

<h2>Recent Removal Observations</h2>
{% if session.role == 'caregiver' %}

<a class="button"
href="/history/{{pid}}?period=week">
View Weekly History
</a>

<a class="button"
href="/history/{{pid}}?period=month">
View Monthly History
</a>

{% endif %}
<div id="history"></div>

</div>

<script>

let audio = null;
let alarmTimer = null;
let due = false;

function beep(){

    if(!audio || audio.state !== "running") return;

    const oscillator = audio.createOscillator();
    const gain = audio.createGain();

    oscillator.frequency.value = 880;
    gain.gain.value = 0.08;

    oscillator.connect(gain);
    gain.connect(audio.destination);

    oscillator.start();
    oscillator.stop(audio.currentTime + 0.25);
}

function updateAlarm(){

    if(due && audio && !alarmTimer){

        beep();
        alarmTimer = setInterval(beep, 5000);

    } else if(!due && alarmTimer){

        clearInterval(alarmTimer);
        alarmTimer = null;
    }
}

document.getElementById("enableSound")
.onclick = async function(){

    audio = audio || new AudioContext();
    await audio.resume();

    this.textContent = "Sound Enabled";

    beep();
    updateAlarm();
};

let polling = false;

async function refreshData(){

    if(polling) return;

    polling = true;

    try{

        const response = await fetch(
            "/api/patient/" + {{pid|tojson}},
            {cache:"no-store",
             signal:AbortSignal.timeout(8000)}
        );

        if(!response.ok || response.redirected)
            throw Error("Sync failed");

        const data = await response.json();

        document.getElementById("clock")
        .textContent = data.clock;

        document.getElementById("connection")
        .textContent = data.online
            ? "ESP32 Online"
            : "ESP32 Offline";

        for(const row of data.rows){

            const card = document.getElementById(
                "card-" + row.slot
            );

            card.querySelector(".medicine")
            .textContent = row.medicine || "Not assigned";

            card.querySelector(".dose")
            .textContent = row.dose;

            card.querySelector(".timing")
            .textContent = row.time;

            card.querySelector(".status")
            .textContent = row.status;

            card.querySelector(".sensor")
            .textContent = row.sensor;
        }

        const log = document.getElementById("history");

        log.replaceChildren();

        for(const item of data.history){

            const line = document.createElement("p");

            line.textContent =
                item.when + " | " +
                item.slot + " | " +
                item.medicine +
                " | Removal detected";

            log.appendChild(line);
        }

        if(!data.history.length)
            log.textContent = "No observations yet";

        due = data.rows.some(
            row => row.status === "Due"
        );

        updateAlarm();

    } catch(error){

        document.getElementById("connection")
        .textContent = "Connection unverified";

        document.querySelectorAll(".sensor")
        .forEach(el => el.textContent = "UNKNOWN");

        due = false;
        updateAlarm();

    } finally {

        polling = false;
    }
}

refreshData();

setInterval(refreshData, 5000);

</script>

"""


def page(content, **kwargs):
    return render_template_string(
        BASE + content + END, **kwargs
    )


@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "GET":
        return page(LOGIN)

    uid = request.form.get(
        "uid", ""
    ).strip().upper()

    password = request.form.get("password", "")

    if not valid_id(uid) or len(password) > 128:
        abort(400)

    now = time.monotonic()

    for key in list(ATTEMPTS):

        ATTEMPTS[key] = [
            t for t in ATTEMPTS[key]
            if now - t < 600
        ]

        if not ATTEMPTS[key]:
            del ATTEMPTS[key]

    if uid not in ATTEMPTS and len(ATTEMPTS) >= 1000:
        return "Try again later", 429

    attempts = ATTEMPTS.setdefault(uid, [])

    if len(attempts) >= 6:
        return "Too many attempts. Try later.", 429

    attempts.append(now)

    if uid == CAREGIVER_ID:

        role = "caregiver"
        password_hash = CAREGIVER_HASH

    else:

        password_hash = patient_ref(uid).child(
            "password_hash"
        ).get()

        role = "patient" if password_hash else None

        password_hash = password_hash or DUMMY_HASH

    if check_password_hash(password_hash, password) and role:

        session.clear()
        session["role"] = role
        session["uid"] = uid
        session.permanent = True

        return redirect("/")

    flash("Invalid ID or password")

    return redirect("/login")


@app.post("/logout")
def logout():

    session.clear()

    return redirect("/login")


@app.get("/")
@login_required
def dashboard():

    if session["role"] == "patient":

        return redirect(
            "/patient/" + session["uid"]
        )

    patients = db.reference(ROOT).get() or {}

    return page(
        CAREGIVER_PAGE,
        patients=patients,
        assigned=PATIENT_ID
    )


@app.post("/register")
@caregiver_required
def register():

    pid = request.form.get(
        "pid", ""
    ).strip().upper()

    name = request.form.get("name", "").strip()
    password = request.form.get("password", "")

    if not valid_id(pid) or pid == CAREGIVER_ID:
        abort(400, "Invalid patient ID")

    if not 1 <= len(name) <= 80:
        abort(400, "Invalid patient name")

    if not 12 <= len(password) <= 128:
        abort(400, "Use a longer password")

    def create(old):

        if old is not None:
            raise ValueError("Patient exists")

        return {
            "name": name,
            "password_hash":
                generate_password_hash(password)
        }

    try:
        patient_ref(pid).transaction(create)

    except ValueError:

        flash("Patient ID already exists")
        return redirect("/")

    return redirect("/patient/" + pid)


@app.get("/patient/<pid>")
@login_required
def patient_page(pid):

    p = authorized_patient(pid)

    return page(
        PATIENT_PAGE,
        p=p,
        pid=pid,
        view=device_view(p, datetime.now(TZ))
    )


@app.get("/api/patient/<pid>")
@login_required
def patient_api(pid):

    return jsonify(device_view(
        authorized_patient(pid),
        datetime.now(TZ)
    ))


@app.post("/schedule/<pid>")
@caregiver_required
def save_schedule(pid):

    authorized_patient(pid)

    slot = request.form.get("slot", "")
    medicine = request.form.get("medicine", "").strip()
    dose = request.form.get("dose", "").strip()
    timing = request.form.get("time", "")
    start = request.form.get("start", "")
    end = request.form.get("end", "")

    try:

        valid = (
            slot in SLOTS
            and 1 <= len(medicine) <= 60
            and 1 <= len(dose) <= 60
            and re.fullmatch(
                r"([01]\d|2[0-3]):[0-5]\d", timing
            )
            and date.fromisoformat(start).isoformat() == start
            and date.fromisoformat(end).isoformat() == end
            and start <= end
        )

    except ValueError:

        valid = False

    if not valid:
        abort(400, "Check medication details")

    patient_ref(pid).child(
        "schedule"
    ).child(slot).set({

        "medicine": medicine,
        "dose": dose,
        "time": timing,
        "start": start,
        "end": end,
        "revision": secrets.token_hex(12)

    })

    flash("Medicine schedule saved")

    return redirect("/patient/" + pid)


@app.post("/delete/<pid>")
@caregiver_required
def delete_schedule(pid):

    authorized_patient(pid)

    slot = request.form.get("slot", "")

    if slot not in SLOTS:
        abort(400)

    patient_ref(pid).child(
        "schedule"
    ).child(slot).delete()

    return redirect("/patient/" + pid)

@app.get("/history/<pid>")
@caregiver_required
def patient_history_report(pid):

    p = authorized_patient(pid)

    period = request.args.get("period", "week")
    days = 30 if period == "month" else 7

    today = datetime.now(TZ).date()
    start = today - timedelta(days=days - 1)

    rows = []
    counts = {slot: 0 for slot in SLOTS}
    observed_days = set()

    for day, slots in (p.get("events") or {}).items():

        if not start.isoformat() <= day <= today.isoformat():
            continue

        for slot in SLOTS:

            for event in (slots.get(slot) or {}).values():

                stamp = event.get("at")

                if not isinstance(stamp, (int, float)):
                    continue

                when = datetime.fromtimestamp(stamp, TZ)

                rows.append({
                    "at": stamp,
                    "when": when.strftime("%d-%m-%Y %I:%M:%S %p"),
                    "slot": slot,
                    "medicine": event.get("medicine", "")
                })

                counts[slot] += 1
                observed_days.add(when.date())

    rows.sort(key=lambda r: r["at"], reverse=True)

    return page("""
    <h1>Patient History - {{pid}}</h1>

    <div class="card">
    <h2>{{p.name}}</h2>

    <a class="button" href="/patient/{{pid}}">
    Back to Dashboard</a>

    <a class="button" href="/history/{{pid}}?period=week">
    Weekly History</a>

    <a class="button" href="/history/{{pid}}?period=month">
    Monthly History</a>

    <h2>Last {{days}} Days</h2>

    <p>{{start}} to {{today}}</p>

    <h3>Total Removals: {{rows|length}}</h3>

    <p>Days with observations: {{active_days}}</p>
    <h2>Daily Medicine Removal Graph</h2>

<p>Number of recorded package removals per day</p>

<div style="overflow-x:auto">

<div id="dailyGraph" style="
display:flex;
align-items:flex-end;
gap:12px;
min-height:200px;
padding:15px;
border-bottom:2px solid #cccccc;">
</div>

</div>

<script>

(function(){

const records = {{rows|tojson}};

const startDate = new Date(
    {{start.isoformat()|tojson}} + "T00:00:00Z"
);

const totalDays = {{days}};

const values = [];

for(let i=0;i<totalDays;i++){

    const current = new Date(startDate);

    current.setUTCDate(
        current.getUTCDate()+i
    );

    const iso = current.toISOString().slice(0,10);

    const parts = iso.split("-");

    const key = parts[2]+"-"+parts[1]+"-"+parts[0];

    const count = records.filter(
        r => r.when.startsWith(key)
    ).length;

    values.push({
        label:parts[2]+"-"+parts[1],
        count:count
    });
}

const maximum = Math.max(
    1, ...values.map(v=>v.count)
);

const graph = document.getElementById("dailyGraph");

for(const value of values){

    const column = document.createElement("div");

    column.style.cssText =
    "min-width:44px;flex:1;text-align:center;";

    const number = document.createElement("strong");

    number.textContent = value.count;

    const bar = document.createElement("div");

    bar.style.cssText =
    "background:#087f84;" +
    "width:26px;" +
    "border-radius:5px 5px 0 0;" +
    "margin:5px auto;";

    bar.style.height =
    (value.count / maximum * 140) + "px";

    const label = document.createElement("small");

    label.textContent = value.label;

    column.appendChild(number);
    column.appendChild(bar);
    column.appendChild(label);

    graph.appendChild(column);
}

})();

</script>

    {% for slot, count in counts.items() %}

    <p>{{slot|capitalize}}: {{count}} observations</p>

    <div style="background:#e5eeee;height:20px;">
    <div style="background:#087f84;height:20px;
    width:{{count * 100 / max_count}}%;">
    </div>
    </div>

    {% endfor %}
    </div>

    <div class="card">
    <h2>Detailed Medicine History</h2>

    <div style="overflow-x:auto">
    <table>
    <tr>
    <th>Date and Time</th>
    <th>Compartment</th>
    <th>Tablet Name</th>
    <th>Status</th>
    </tr>

    {% for row in rows %}
    <tr>
    <td>{{row.when}}</td>
    <td>{{row.slot|capitalize}}</td>
    <td>{{row.medicine}}</td>
    <td>Removal detected</td>
    </tr>
    {% else %}
    <tr><td colspan="4">No records found</td></tr>
    {% endfor %}

    </table>
    </div>
    </div>

    <p>IR sensors detect package removal,
    not actual medicine consumption.</p>

    """,
    p=p,
    pid=pid,
    days=days,
    start=start,
    today=today,
    rows=rows,
    counts=counts,
    active_days=len(observed_days),
    max_count=max([1] + list(counts.values()))
    )
@app.get("/legacy")
@caregiver_required
def legacy():

    records = weekly_schedule_ref.get() or {}

    return page(
        """
        <div class="card">
        <h2>Previous Medicine Records</h2>
        <pre style="white-space:pre-wrap">
        {{records|tojson(indent=2)}}
        </pre>
        </div>
        """,
        records=records
    )
@app.post("/api/device/sync")

def device_sync():
    

    supplied = request.headers.get("X-API-Key", "")

    if not hmac.compare_digest(
        supplied.encode(),
        DEVICE_KEY.encode()
    ):
        return jsonify(error="Unauthorized"), 401

    incoming = request.get_json(silent=True)

    if not isinstance(incoming, dict):
        return jsonify(error="Invalid data"), 400

    for slot in SLOTS:
        if incoming.get(slot) not in ["PRESENT", "EMPTY"]:
            return jsonify(error="Invalid sensor"), 400

    now = datetime.now(TZ)
    today = now.date().isoformat()
    stamp = now.timestamp()

    def update(p):

        if not p or not p.get("name"):
            raise ValueError("Register patient")

        schedule = p.get("schedule", {})
        previous = p.get("device", {})

        events = p.setdefault("events", {})
        observed = events.setdefault(today, {})

        revisions = {
            s: schedule[s]["revision"]
            for s in SLOTS if s in schedule
        }

        for slot in SLOTS:

            entry = schedule.get(slot)

            if not entry:
                continue

            revision = entry["revision"]

            event = observed.get(slot, {}).get(revision)

            if (
                fresh(previous, now)
                and stamp - previous["last_seen"] <= 15
                and previous.get("date") == today
                and previous.get("revisions", {}).get(slot) == revision
                and previous.get("sensors", {}).get(slot) == "PRESENT"
                and incoming[slot] == "EMPTY"
                and schedule_status(entry, event, now) == "Due"
            ):

                observed.setdefault(slot, {})[revision] = {
                    "revision": revision,
                    "medicine": entry["medicine"],
                    "at": stamp
                }

        cutoff = (
            now.date() - timedelta(days=29)
        ).isoformat()

        p["events"] = {
            d: value for d, value in events.items()
            if d >= cutoff and value
        }

        p["device"] = {
            "last_seen": stamp,
            "date": today,
            "revisions": revisions,
            "sensors": {
                s: incoming[s] for s in SLOTS
            }
        }

        return p

    try:
        p = patient_ref(PATIENT_ID).transaction(update)

    except ValueError:
        return jsonify(
            error="Register configured patient first"
        ), 404

    view = device_view(p, now)

    return jsonify(
        patient_id=PATIENT_ID,
        date=today,
        rows=view["rows"],
        observation_window=60
    )


@app.get("/health")
def health():
    return jsonify(ok=True)


if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "10000")),
        debug=False
    )

