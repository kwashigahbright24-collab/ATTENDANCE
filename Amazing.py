import streamlit as st
import pandas as pd
from datetime import date
import gspread
from google.oauth2.service_account import Credentials

st.set_page_config(page_title="Attendance Checker", page_icon="✅")
st.title("✅ School Attendance Checker")

@st.cache_resource
def get_sheets():
    info = dict(st.secrets["gcp_service_account"])
    info["private_key"] = info["private_key"].replace("\\n", "\n")
    creds = Credentials.from_service_account_info(info, scopes=["https://www.googleapis.com/auth/spreadsheets"])
    book = gspread.authorize(creds).open_by_key("1x2-sMD2c1MDSL6-9h-oHq1eHqphlRSnllY2w5pwEwDU")
    return book.worksheet("Attendance"), book.worksheet("Students")

att_ws, stu_ws = get_sheets()

def load(ws, cols):
    rows = ws.get_all_records()
    df = pd.DataFrame(rows)
    for c in cols:
        if c not in df.columns:
            df[c] = ""
    return df[cols].astype(str)

def delete_matching(ws, check):
    values = ws.get_all_values()
    for i in range(len(values), 1, -1):
        if check(values[i-1]):
            ws.delete_rows(i)

today = st.date_input("Date", date.today())
class_name = st.selectbox("Choose Class", ["DATA SCIENCE 1","DATA SCIENCE 2","DATA SCIENCE 3","DATA SCIENCE 4"])

students = load(stu_ws, ["Class","Name"])
roster = students[students["Class"] == class_name]["Name"].tolist()
attendance = load(att_ws, ["Date","Class","Name","Status"])

st.divider()
st.subheader(f"📝 Class List - {class_name}")
with st.form("add_student", clear_on_submit=True):
    new_name = st.text_input("Type new student name")
    if st.form_submit_button("Add to Class List"):
        n = new_name.strip().upper()
        if not n:
            st.warning("Type a name first!")
        elif n in roster:
            st.warning("Already in this class list!")
        else:
            stu_ws.append_row([class_name, n])
            st.success(f"Added {n}")
            st.rerun()

if roster:
    st.write(f"Students in {class_name}: {len(roster)}")
    st.dataframe(pd.DataFrame({"Name": roster}), hide_index=True, use_container_width=True)
    remove_name = st.selectbox("Remove a student who left", roster)
    if st.button("Remove from Class List FOREVER"):
        delete_matching(stu_ws, lambda r: len(r) >= 2 and r[0] == class_name and r[1] == remove_name)
        delete_matching(att_ws, lambda r: len(r) >= 3 and r[1] == class_name and r[2] == remove_name)
        st.success(f"Removed {remove_name} everywhere")
        st.rerun()
else:
    st.info("No class list yet. Add names above.")

st.divider()
st.subheader(f"✅ Tick Attendance - {class_name} - {today}")
today_data = attendance[(attendance["Date"] == str(today)) & (attendance["Class"] == class_name)]
saved = dict(zip(today_data["Name"], today_data["Status"]))

if roster:
    marks = {}
    for i, name in enumerate(roster):
        c1, c2 = st.columns([2,3])
        c1.write(f"**{name}**")
        idx = 0 if saved.get(name) == "Present" else 1 if saved.get(name) == "Absent" else None
        marks[name] = c2.radio(name, ["Present","Absent"], horizontal=True, index=idx, key=f"m_{class_name}_{i}_{today}", label_visibility="collapsed")
    if st.button("Save All Ticked Attendance", type="primary"):
        missing = [n for n,s in marks.items() if s is None]
        if missing:
            st.warning(f"Tick these first: {', '.join(missing)}")
        else:
            delete_matching(att_ws, lambda r: len(r) >= 2 and r[0] == str(today) and r[1] == class_name)
            att_ws.append_rows([[str(today), class_name, n, s] for n,s in marks.items()])
            st.success("Saved permanently to Google Sheets!")
            st.rerun()

st.divider()
st.subheader("Today's List")
if not today_data.empty:
    st.dataframe(today_data, hide_index=True, use_container_width=True)
    c1,c2,c3 = st.columns(3)
    c1.metric("Total", len(today_data))
    c2.metric("Present", (today_data["Status"]=="Present").sum())
    c3.metric("Absent", (today_data["Status"]=="Absent").sum())
    delete_name = st.selectbox("Delete one student for today only", today_data["Name"].tolist())
    if st.button("Delete Selected Student"):
        delete_matching(att_ws, lambda r: len(r) >= 3 and r[0]==str(today) and r[1]==class_name and r[2]==delete_name)
        st.rerun()
else:
    st.info("No attendance saved for today yet.")

st.divider()
st.subheader("Search & Download Report")
class_data = attendance[attendance["Class"] == class_name]
search = st.text_input("Search student by name")
shown = class_data[class_data["Name"].str.contains(search, case=False, na=False)] if search else class_data
st.dataframe(shown, hide_index=True, use_container_width=True)
st.download_button("Download CSV", class_data.to_csv(index=False).encode(), f"attendance_{class_name.replace(' ','_')}.csv", "text/csv")
