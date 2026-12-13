
import streamlit as st
import pandas as pd
import firebase_admin
from firebase_admin import credentials, db
from pathlib import Path

# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="SmartMed AI",
    page_icon="💊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==========================================
# CUSTOM BLUE AND WHITE DESIGN
# ==========================================

st.markdown("""
<style>

.stApp {
    background-color: #F3F7FC;
}

/* Main content */
.block-container {
    padding-top: 2rem;
    padding-bottom: 2rem;
}

/* Main headings */
h1 {
    color: #123B67 !important;
    font-weight: 800 !important;
}

h2, h3 {
    color: #194B7A !important;
    font-weight: 700 !important;
}

/* Sidebar */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #103B69, #082747);
}

[data-testid="stSidebar"] * {
    color: white !important;
}

/* Sidebar radio buttons */
[data-testid="stSidebar"] label {
    font-size: 16px;
    font-weight: 600;
}

/* Metric cards */
[data-testid="stMetric"] {
    background: white;
    border-radius: 15px;
    padding: 22px 18px;
    border-left: 5px solid #2586D8;
    box-shadow: 0 4px 14px rgba(20, 65, 110, 0.08);
}

[data-testid="stMetricLabel"] {
    color: #56718F !important;
    font-weight: 600;
}

[data-testid="stMetricValue"] {
    color: #123B67 !important;
    font-size: 30px;
    font-weight: 800;
}

/* Buttons */
.stButton > button {
    background-color: #1676C5;
    color: white;
    border-radius: 9px;
    border: none;
    padding: 10px 20px;
    font-weight: 600;
}

.stButton > button:hover {
    background-color: #105B9C;
    color: white;
}

/* Dataframes */
[data-testid="stDataFrame"] {
    background: white;
    border-radius: 12px;
}

/* Information boxes */
.stAlert {
    border-radius: 12px;
}

/* Select boxes */
[data-baseweb="select"] {
    border-radius: 8px;
}

</style>
""", unsafe_allow_html=True)


# ==========================================
# FIREBASE CONNECTION
# ==========================================

@st.cache_resource
def connect_firebase():

    if not firebase_admin._apps:

        credential_path = (
            Path.home()
            / "Documents"
            / "firebase-credentials"
            / "smartmed-service-account.json.json"
        )

        if not credential_path.exists():
            raise FileNotFoundError(
                f"Credential file not found: {credential_path}"
            )

        cred = credentials.Certificate(str(credential_path))

        firebase_admin.initialize_app(
            cred,
            {
                "databaseURL":
                "https://smartmed-ai-f75ab-default-rtdb.asia-southeast1.firebasedatabase.app"
            }
        )

    return db.reference("SmartMed/weekly_schedule")


# ==========================================
# LOAD FIREBASE DATA
# ==========================================

@st.cache_data(ttl=10)
def load_data():

    reference = connect_firebase()
    data = reference.get()

    if not data:
        return pd.DataFrame()

    if isinstance(data, dict):
        records = list(data.values())
    elif isinstance(data, list):
        records = data
    else:
        return pd.DataFrame()

    records = [
        item for item in records
        if isinstance(item, dict)
    ]

    df = pd.DataFrame(records)

    columns = [
        "day",
        "session",
        "medicine_name",
        "time",
        "status"
    ]

    for column in columns:
        if column not in df.columns:
            df[column] = "Not assigned"

    df = df[columns].copy()

    for column in columns:
        df[column] = df[column].fillna("Not assigned").astype(str)

    df["status"] = df["status"].replace({
        "Detected": "Package Removal Detected",
        "Package Removed": "Package Removal Detected"
    })

    return df


# ==========================================
# SIDEBAR
# ==========================================

st.sidebar.markdown("# 💊 SmartMed AI")
st.sidebar.markdown("### Medicine Monitoring")

st.sidebar.markdown("---")

page = st.sidebar.radio(
    "MAIN MENU",
    [
        "🏠 Dashboard",
        "📅 Weekly Schedule",
        "📊 Reports",
        "ℹ️ About Project"
    ]
)

st.sidebar.markdown("---")

st.sidebar.markdown("### System Status")

if st.sidebar.button("🔄 Refresh Dashboard", use_container_width=True):
    load_data.clear()
    st.rerun()

st.sidebar.markdown("---")
st.sidebar.caption("SmartMed AI | 2026")


# ==========================================
# HEADER
# ==========================================

st.markdown(
    "<h1>💊 SmartMed AI</h1>",
    unsafe_allow_html=True
)

st.markdown(
    "<p style='color:#66809C;font-size:17px;'>"
    "Intelligent Medicine Monitoring Dashboard"
    "</p>",
    unsafe_allow_html=True
)

st.divider()


# ==========================================
# FIREBASE DATA
# ==========================================

try:

    with st.spinner("Loading SmartMed data..."):
        df = load_data()

    firebase_connected = True

except Exception as error:

    firebase_connected = False
    df = pd.DataFrame()

    st.error("Firebase connection failed.")
    st.code(str(error))


# ==========================================
# CALCULATE STATUS
# ==========================================

if not df.empty:

    total = len(df)

    pending = (df["status"] == "Pending").sum()

    detected = (
        df["status"] == "Package Removal Detected"
    ).sum()

    missed = (df["status"] == "Missed").sum()

else:

    total = 0
    pending = 0
    detected = 0
    missed = 0


# ==========================================
# DASHBOARD PAGE
# ==========================================

if page == "🏠 Dashboard":

    st.subheader("Dashboard Overview")

    if firebase_connected:
        st.success("🟢 Firebase Connected Successfully")
    else:
        st.error("🔴 Firebase Disconnected")

    st.markdown("### Session Statistics")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "📅 Total Sessions",
        total
    )

    c2.metric(
        "⏳ Pending",
        pending
    )

    c3.metric(
        "🔵 Package Removal Detected",
        detected
    )

    c4.metric(
        "⚠️ Missed",
        missed
    )

    st.markdown("---")

    if not df.empty:

        left, right = st.columns(2)

        with left:

            st.subheader("📊 Medicine Status")

            status_data = pd.DataFrame({
                "Status": [
                    "Pending",
                    "Package Removal Detected",
                    "Missed"
                ],
                "Sessions": [
                    pending,
                    detected,
                    missed
                ]
            })

            st.bar_chart(
                status_data.set_index("Status")
            )

        with right:

            st.subheader("📈 Weekly Overview")

            daily = (
                df.groupby("day")
                .size()
                .reset_index(name="Sessions")
            )

            day_order = [
                "Monday",
                "Tuesday",
                "Wednesday",
                "Thursday",
                "Friday",
                "Saturday",
                "Sunday"
            ]

            daily["day"] = pd.Categorical(
                daily["day"],
                categories=day_order,
                ordered=True
            )

            daily = daily.sort_values("day")

            st.bar_chart(
                daily.set_index("day")
            )

        st.markdown("---")

        st.subheader("📋 Recent Medicine Schedule")

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info("No medicine schedule found in Firebase.")


# ==========================================
# WEEKLY SCHEDULE PAGE
# ==========================================

elif page == "📅 Weekly Schedule":

    st.subheader("📅 Seven-Day Medicine Schedule")

    if not df.empty:

        days = [
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
            "Saturday",
            "Sunday"
        ]

        for day in days:

            day_data = df[df["day"] == day]

            with st.expander("📆 " + day):

                if not day_data.empty:

                    st.dataframe(
                        day_data,
                        use_container_width=True,
                        hide_index=True
                    )

                else:

                    st.info("No sessions available.")

    else:

        st.warning("No weekly schedule available.")


# ==========================================
# REPORTS PAGE
# ==========================================

elif page == "📊 Reports":

    st.subheader("📊 Weekly Medicine Report")

    if not df.empty:

        report1, report2, report3 = st.columns(3)

        report1.metric("Total", total)
        report2.metric("Detected", detected)
        report3.metric("Missed", missed)

        st.markdown("---")

        st.subheader("Day-wise Report")

        daily_report = (
            df.groupby(["day", "status"])
            .size()
            .unstack(fill_value=0)
        )

        st.dataframe(
            daily_report,
            use_container_width=True
        )

        csv_file = df.to_csv(index=False).encode("utf-8")

        st.download_button(
            "⬇️ Download Weekly Report",
            csv_file,
            "SmartMed_Weekly_Report.csv",
            "text/csv"
        )

    else:

        st.info("No report data available.")


# ==========================================
# ABOUT PROJECT PAGE
# ==========================================

elif page == "ℹ️ About Project":

    st.subheader("About SmartMed AI")

    st.markdown("""
    ### 💊 Intelligent Medicine Monitoring System

    SmartMed AI is an IoT-based project designed to
    monitor scheduled medicine package removal.

    **Main Features**

    - Seven-day medicine organizer
    - Three daily monitoring sessions
    - IR sensor-based package removal detection
    - ESP32 microcontroller
    - LCD / OLED display
    - Buzzer alerts
    - Firebase Realtime Database
    - Python-based data analysis
    - Streamlit monitoring dashboard

    **Technologies Used**

    Python | Firebase | Streamlit | ESP32 | IoT | Machine Learning
    """)

    st.info(
        "Package removal detection does not prove that "
        "medicine was consumed."
    )


# ==========================================
# FOOTER
# ==========================================

st.divider()

st.markdown(
    "<center style='color:#71869D;'>"
    "💊 SmartMed AI | Intelligent Medicine Monitoring System"
    "</center>",
    unsafe_allow_html=True
)


