import streamlit as st
import pandas as pd
import os, json
from datetime import date, timedelta

DATA_DIR = "data"
STUDENTS_CSV = os.path.join(DATA_DIR, "students.csv")
SCHEDULE_CSV = os.path.join(DATA_DIR, "schedule.csv")
RATES_JSON = os.path.join(DATA_DIR, "rates.json")

os.makedirs(DATA_DIR, exist_ok=True)
if not os.path.exists(STUDENTS_CSV):
    pd.DataFrame(columns=["Name","Level","Mode","Days","Time","Hours_total","Hours_done","Notes"]).to_csv(STUDENTS_CSV, index=False)
if not os.path.exists(SCHEDULE_CSV):
    pd.DataFrame(columns=["Date","Student","Duration_min","Type","Rate_CLP","Status"]).to_csv(SCHEDULE_CSV, index=False)
if not os.path.exists(RATES_JSON):
    with open(RATES_JSON,"w") as f:
        json.dump({"private_90":15000,"private_60":10000,"group_90":12000}, f)

students = pd.read_csv(STUDENTS_CSV)
schedule = pd.read_csv(SCHEDULE_CSV)
with open(RATES_JSON) as f:
    rates = json.load(f)

def save_students(df): df.to_csv(STUDENTS_CSV, index=False)
def save_schedule(df): df.to_csv(SCHEDULE_CSV, index=False)
def save_rates(r): open(RATES_JSON,"w").write(json.dumps(r))

st.set_page_config(page_title="📚 Teacher Dashboard", layout="wide")
st.markdown("<style>button, input, select {font-size: 1.1em !important;} .stButton>button {padding:0.5em 1em;} </style>", unsafe_allow_html=True)

tabs = st.tabs(["👨‍🎓 Students","📅 Schedule","💸 Earnings","⚙️ Settings"])

with tabs[0]:
    st.subheader("Students")
    with st.form("add_student", clear_on_submit=True):
        c1,c2,c3 = st.columns(3)
        with c1:
            name = st.text_input("Name")
            level = st.selectbox("Level", ["A1","A2","B1","B2","C1","C2"], index=3)
        with c2:
            mode = st.selectbox("Mode", ["Online","In-person","Hybrid"])
            days = st.text_input("Days")
        with c3:
            time = st.text_input("Time")
            hours_total = st.number_input("Contract hours", min_value=0, value=30)
        notes = st.text_area("Notes")
        if st.form_submit_button("Add Student") and name:
            students = pd.concat([students, pd.DataFrame([{"Name":name,"Level":level,"Mode":mode,"Days":days,"Time":time,"Hours_total":hours_total,"Hours_done":0,"Notes":notes}])], ignore_index=True)
            save_students(students)
            st.success(f"Added {name}")
    st.dataframe(students, use_container_width=True)
    if not students.empty:
        sname = st.selectbox("Update hours for", students["Name"].unique())
        add_hours = st.number_input("Add hours", 0.0, 8.0, 1.5, 0.5)
        if st.button("Update Hours"):
            idx = students.index[students["Name"]==sname][0]
            students.at[idx,"Hours_done"] += add_hours
            save_students(students)
            st.success("Updated.")

with tabs[1]:
    st.subheader("Schedule")
    if students.empty:
        st.info("Add students first.")
    else:
        with st.form("add_class", clear_on_submit=True):
            c1,c2,c3,c4 = st.columns(4)
            with c1: d = st.date_input("Date", value=date.today())
            with c2: student = st.selectbox("Student", students["Name"].unique())
            with c3:
                duration = st.selectbox("Duration", [60,90], index=1)
                ctype = st.selectbox("Type", ["Private","Group"])
            with c4: status = st.selectbox("Status", ["Scheduled","Completed","Cancelled"], index=0)
            if st.form_submit_button("Add Class"):
                rate = rates["private_90"] if ctype=="Private" and duration==90 else rates["private_60"] if ctype=="Private" else rates["group_90"]
                schedule = pd.concat([schedule, pd.DataFrame([{"Date":d.isoformat(),"Student":student,"Duration_min":duration,"Type":ctype,"Rate_CLP":rate,"Status":status}])], ignore_index=True)
                save_schedule(schedule)
                if status=="Completed":
                    idx = students.index[students["Name"]==student][0]
                    students.at[idx,"Hours_done"] += duration/60.0
                    save_students(students)
                st.success("Added.")
    st.divider()
    if not schedule.empty:
        df = schedule.copy()
        df["Date"] = pd.to_datetime(df["Date"]).dt.date
        date_from = st.date_input("From", value=date.today().replace(day=1))
        date_to = st.date_input("To", value=date.today())
        status_filter = st.selectbox("Status Filter", ["All","Scheduled","Completed","Cancelled"])
        view = df[(df["Date"]>=date_from)&(df["Date"]<=date_to)]
        if status_filter!="All": view = view[view["Status"]==status_filter]
        st.dataframe(view.sort_values("Date"), use_container_width=True)
    else:
        st.info("No classes logged.")

with tabs[2]:
    st.subheader("Earnings")
    if schedule.empty:
        st.info("No data.")
    else:
        sch = schedule.copy()
        sch["Month"] = pd.to_datetime(sch["Date"]).dt.to_period("M").astype(str)
        sch["Earned"] = sch.apply(lambda r: r["Rate_CLP"] if r["Status"]=="Completed" else 0, axis=1)
        pivot = sch.groupby(["Month","Type","Duration_min"]).agg(Classes=("Student","count"),Earned_CLP=("Earned","sum")).reset_index()
        pivot["Earned_fmt"] = pivot["Earned_CLP"].apply(lambda x: f"$ {int(x):,}".replace(",", "."))
        st.dataframe(pivot, use_container_width=True)
        total = sch["Earned"].sum()
        st.metric("Total Earned", f"$ {int(total):,}".replace(",", "."))
        st.divider()
        cutoff = st.date_input("Payroll cutoff date", value=date.today().replace(day=25))
        period = st.selectbox("Period", ["Current month","Previous period"])
        today = date.today()
        if period=="Current month":
            start = today.replace(day=1); end = cutoff
        else:
            first_this = today.replace(day=1)
            last_prev = first_this - timedelta(days=1)
            start = last_prev.replace(day=26); end = today.replace(day=25)
        mask = (pd.to_datetime(sch["Date"]).dt.date >= start) & (pd.to_datetime(sch["Date"]).dt.date <= end)
        pay = sch.loc[mask & (sch["Status"]=="Completed")]
        st.metric("Projected Payroll", f"$ {int(pay['Rate_CLP'].sum()):,}".replace(",", "."))

with tabs[3]:
    st.subheader("Settings")
    rates["private_90"] = st.number_input("Private 90-min rate", value=rates.get("private_90",15000))
    rates["private_60"] = st.number_input("Private 60-min rate", value=rates.get("private_60",10000))
    rates["group_90"] = st.number_input("Group 90-min rate", value=rates.get("group_90",12000))
    if st.button("Save Rates"):
        save_rates(rates)
        st.success("Rates saved.")
    st.download_button("Download students.csv", open(STUDENTS_CSV,"rb"), file_name="students.csv")
    st.download_button("Download schedule.csv", open(SCHEDULE_CSV,"rb"), file_name="schedule.csv")