import streamlit as st
import pandas as pd
import os
from datetime import date
import matplotlib.pyplot as plt
import gspread
from google.oauth2.service_account import Credentials

st.set_page_config(page_title="Attendance Checker", page_icon="✅")
st.title("✅ School Attendance Checker")
st.write("Mark who came to class today")

# --- GOOGLE SHEETS CONNECTION ---
@st.cache_resource
def get_client():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    try:
        info = dict(st.secrets["gcp_service_account"])
        creds = Credentials.from_service_account_info(info, scopes=scopes)
    except Exception:
        creds = Credentials.from_service_account_file("credentials.json", scopes=scopes)
    client = gspread.authorize(creds)
    return client

def get_spreadsheet():
    client = get_client()
    return client.open("AttendanceDB")

def get_sheet():
    return get_spreadsheet().sheet1

def get_student_sheet():
    spreadsheet = get_spreadsheet()
    try:
        student_sheet = spreadsheet.worksheet("Student")
    except gspread.WorksheetNotFound:
        student_sheet = spreadsheet.add_worksheet(title="Student", rows=1000, cols=2)
        student_sheet.append_row(["Class", "Name"])
    return student_sheet

def load_roster_from_sheet(class_name, roster_file):
    student_sheet = get_student_sheet()
    values = student_sheet.get_all_values()
    names = []
    for row in values[1:]:
        if len(row) >= 2 and row[0] == class_name and row[1].strip() != "":
            names.append(row[1].strip().upper())
    if len(names) == 0 and os.path.exists(roster_file):
        old_roster = pd.read_csv(roster_file)
        if "Name" in old_roster.columns:
            for old_name in old_roster["Name"].dropna().tolist():
                clean_old_name = str(old_name).strip().upper()
                if clean_old_name != "" and clean_old_name not in names:
                    student_sheet.append_row([class_name, clean_old_name])
                    names.append(clean_old_name)
    return pd.DataFrame({"Name": names})

def add_name_to_student_sheet(class_name, name):
    clean_name = name.strip().upper()
    student_sheet = get_student_sheet()
    values = student_sheet.get_all_values()
    for row in values[1:]:
        if len(row) >= 2 and row[0] == class_name and row[1].strip().upper() == clean_name:
            return
    student_sheet.append_row([class_name, clean_name])

def remove_name_from_student_sheet(class_name, name):
    clean_name = name.strip().upper()
    student_sheet = get_student_sheet()
    values = student_sheet.get_all_values()
    for i in range(len(values), 1, -1):
        row = values[i - 1]
        if len(row) >= 2 and row[0] == class_name and row[1].strip().upper() == clean_name:
            student_sheet.delete_rows(i)

def sync_class_to_sheet(today, class_name, new_rows):
    sheet = get_sheet()
    values = sheet.get_all_values()
    for i in range(len(values), 1, -1):
        row = values[i - 1]
        if len(row) >= 2 and row[0] == str(today) and row[1] == class_name:
            sheet.delete_rows(i)
    rows = [[r["Date"], r["Class"], r["Name"], r["Status"]] for r in new_rows]
    if rows:
        sheet.append_rows(rows)

def sync_one_to_sheet(today, class_name, name, status):
    sheet = get_sheet()
    values = sheet.get_all_values()
    for i in range(len(values), 1, -1):
        row = values[i - 1]
        if len(row) >= 3 and row[0] == str(today) and row[1] == class_name and row[2].upper() == name.strip().upper():
            sheet.delete_rows(i)
    sheet.append_row([str(today), class_name, name.strip().upper(), status])

def delete_one_from_sheet(today, class_name, name):
    sheet = get_sheet()
    values = sheet.get_all_values()
    for i in range(len(values), 1, -1):
        row = values[i - 1]
        if len(row) >= 3 and row[0] == str(today) and row[1] == class_name and row[2].upper() == name.strip().upper():
            sheet.delete_rows(i)

def clear_class_from_sheet(class_name):
    sheet = get_sheet()
    values = sheet.get_all_values()
    for i in range(len(values), 1, -1):
        row = values[i - 1]
        if len(row) >= 2 and row[1] == class_name:
            sheet.delete_rows(i)

def edit_name_in_sheet(today, class_name, old_name, new_name, status):
    delete_one_from_sheet(today, class_name, old_name)
    sheet = get_sheet()
    sheet.append_row([str(today), class_name, new_name.strip().upper(), status])

today = st.date_input("Date", date.today())
class_name = st.selectbox("Choose Class", ["DATA SCIENCE 1", "DATA SCIENCE 2", "DATA SCIENCE 3", "DATA SCIENCE 4",])

safe_name = class_name.replace(" ", "_")
FILE = f"attendance_{safe_name}.csv"
ROSTER_FILE = f"roster_{safe_name}.csv"

st.divider()

# --- 1. CLASS LIST ---
st.subheader(f"📝 Class List - {class_name} - Add Names Once")

try:
    roster = load_roster_from_sheet(class_name, ROSTER_FILE)
    roster.to_csv(ROSTER_FILE, index=False)
except Exception as e:
    st.error(f"Could not load Class List from Google Sheet: {e}")
    if os.path.exists(ROSTER_FILE):
        roster = pd.read_csv(ROSTER_FILE)
    else:
        roster = pd.DataFrame(columns=["Name"])

with st.form(f"roster_form_{safe_name}", clear_on_submit=True):
    new_student = st.text_input("Type new student name to add to this class list")
    add_clicked = st.form_submit_button("Add to Class List")
    if add_clicked:
        if new_student.strip() == "":
            st.warning("Type a name first!")
        elif new_student.strip().upper() in roster["Name"].tolist():
            st.warning(f"{new_student.strip().upper()} is already in this class list!")
        else:
            try:
                with st.spinner("Sending name to Google Sheet..."):
                    add_name_to_student_sheet(class_name, new_student)
                roster = pd.concat([roster, pd.DataFrame([{"Name": new_student.strip().upper()}])], ignore_index=True)
                roster.to_csv(ROSTER_FILE, index=False)
                st.success(f"Added {new_student.strip().upper()} to {class_name} and sent to Google Sheet Student tab")
                st.rerun()
            except Exception as e:
                st.error(f"Google Sheet failed, name was not added: {e}")

if len(roster) > 0:
    st.write(f"Students in {class_name}: {len(roster)}")
    st.dataframe(roster, use_container_width=True, hide_index=True)
    st.write("Remove a student who left the class:")
    name_to_remove = st.selectbox("Choose student to remove from Class List", roster["Name"].tolist(), key="remove_roster")
    if st.button("Remove from Class List FOREVER"):
        try:
            with st.spinner("Deleting name from Google Sheet..."):
                remove_name_from_student_sheet(class_name, name_to_remove)
            roster = roster[roster["Name"] != name_to_remove]
            roster.to_csv(ROSTER_FILE, index=False)
            st.success(f"Removed {name_to_remove} from {class_name} forever, also from Google Sheet Student tab.")
            st.rerun()
        except Exception as e:
            st.error(f"Google Sheet failed, name was not removed: {e}")
else:
    st.info("No class list yet. Type names above once, then you will never type them again.")

st.divider()

# --- 2. TICK LIST ---
st.subheader(f"✅ Tick Attendance - {class_name} - {today}")
st.write("Nothing is ticked yet. You must tick each student yourself.")

if len(roster) == 0:
    st.info("Add students to the Class List above first, then you can tick here.")
else:
    if os.path.exists(FILE):
        old_att = pd.read_csv(FILE)
        today_old = old_att[old_att["Date"] == str(today)]
    else:
        today_old = pd.DataFrame(columns=["Name", "Status"])

    marks = {}
    for i, row in roster.iterrows():
        s_name = row["Name"]
        if s_name in today_old["Name"].tolist():
            saved_status = today_old[today_old["Name"] == s_name]["Status"].values[0]
            default_index = 0 if saved_status == "Present" else 1
        else:
            default_index = None
        col_name, col_tick = st.columns([2, 3])
        col_name.write(f"**{s_name}**")
        marks[s_name] = col_tick.radio(
            f"Status for {s_name}",
            ["Present", "Absent"],
            horizontal=True,
            index=default_index,
            key=f"mark_{safe_name}_{i}_{str(today)}",
            label_visibility="collapsed"
        )

    if st.button("Save All Ticked Attendance", type="primary"):
        not_ticked = [n for n, s in marks.items() if s is None]
        if len(not_ticked) > 0:
            st.warning(f"Please tick these students first: {', '.join(not_ticked)}")
        else:
            new_rows = []
            for s_name, s_status in marks.items():
                new_rows.append({"Date": str(today), "Class": class_name, "Name": s_name, "Status": s_status})
            new_df = pd.DataFrame(new_rows)
            if os.path.exists(FILE):
                old_data = pd.read_csv(FILE)
                old_data = old_data[old_data["Date"] != str(today)]
                all_data = pd.concat([old_data, new_df], ignore_index=True)
            else:
                all_data = new_df
            all_data.to_csv(FILE, index=False)
            try:
                with st.spinner("Sending whole class to Google Sheet..."):
                    sync_class_to_sheet(today, class_name, new_rows)
                st.success(f"Saved! All {len(new_df)} students marked for {class_name} on {today} and sent to Google Sheet")
                st.rerun()
            except Exception as e:
                st.error(f"Saved to CSV, but Google Sheet failed: {e}")

st.divider()
st.subheader("Add One New Student (Not in list)")
with st.form(f"single_form_{safe_name}", clear_on_submit=True):
    name = st.text_input("Student Name")
    status = st.radio("Status", ["Present", "Absent",], horizontal=True, index=None)
    save_one = st.form_submit_button("Save Attendance")
    if save_one:
        if name == "":
            st.warning("Please type a student name first!")
        elif status is None:
            st.warning("Please choose Present or Absent!")
        else:
            clean_name = name.strip().upper()
            new_row = pd.DataFrame([{"Date": str(today), "Class": class_name, "Name": clean_name, "Status": status}])
            if os.path.exists(FILE):
                old_data = pd.read_csv(FILE)
                old_data = old_data[~((old_data["Date"] == str(today)) & (old_data["Name"] == clean_name))]
                all_data = pd.concat([old_data, new_row], ignore_index=True)
            else:
                all_data = new_row
            all_data.to_csv(FILE, index=False)
            if os.path.exists(ROSTER_FILE):
                r = pd.read_csv(ROSTER_FILE)
            else:
                r = pd.DataFrame(columns=["Name"])
            if clean_name not in r["Name"].tolist():
                r = pd.concat([r, pd.DataFrame([{"Name": clean_name}])], ignore_index=True)
                r.to_csv(ROSTER_FILE, index=False)
            try:
                add_name_to_student_sheet(class_name, clean_name)
                sync_one_to_sheet(today, class_name, clean_name, status)
                st.success(f"Saved! {clean_name} is {status} and sent to Google Sheet")
                st.rerun()
            except Exception as e:
                st.error(f"Saved to CSV, but Google Sheet failed: {e}")

st.divider()
st.subheader("Today's List")
if os.path.exists(FILE):
    data = pd.read_csv(FILE)
    today_data = data[data["Date"] == str(today)]
    if len(today_data) > 0:
        st.dataframe(today_data, use_container_width=True)
        present = len(today_data[today_data["Status"] == "Present"])
        absent = len(today_data[today_data["Status"] == "Absent"])
        col1, col2, col3 = st.columns(3)
        col1.metric("Present", present)
        col2.metric("Absent", absent)
    else:
        st.info("No students added yet for this class today.")
else:
    st.info("No attendance saved yet.")

st.divider()
st.subheader("Delete One Student - Only For Today")
st.write("This deletes ONLY today's attendance. The student will still be in the Class List tomorrow.")
if os.path.exists(FILE):
    data = pd.read_csv(FILE)
    data_today = data[data["Date"] == str(today)]
    if len(data_today) > 0:
        name_to_delete = st.selectbox("Choose student to delete", data_today["Name"].tolist())
        if st.button("Delete Selected Student"):
            idx = data[(data["Date"] == str(today)) & (data["Name"] == name_to_delete)].index[0]
            data = data.drop(idx)
            data.to_csv(FILE, index=False)
            try:
                delete_one_from_sheet(today, class_name, name_to_delete)
                st.success(f"Deleted {name_to_delete} for today only, also from Google Sheet!")
                st.rerun()
            except Exception as e:
                st.error(f"Deleted from CSV, but Google Sheet failed: {e}")
    else:
        st.write("No students to delete yet.")
else:
    st.write("No students to delete yet.")

if st.button("Clear All Data"):
    if os.path.exists(FILE):
        os.remove(FILE)
    try:
        with st.spinner("Clearing this class from Google Sheet..."):
            clear_class_from_sheet(class_name)
        st.success(f"Cleared {class_name} only, also from Google Sheet. Other classes are safe!")
        st.rerun()
    except Exception as e:
        st.error(f"Cleared CSV, but Google Sheet failed: {e}")

st.divider()
st.subheader("Edit Student Name")
if os.path.exists(FILE):
    data = pd.read_csv(FILE)
    data_today = data[data["Date"] == str(today)]
    if len(data_today) > 0:
        name_to_edit = st.selectbox("Choose student to edit", data_today["Name"].tolist(), key="edit_select")
        with st.form("edit_form", clear_on_submit=True):
            new_name = st.text_input("New correct name")
            update_clicked = st.form_submit_button("Update Name")
            if update_clicked:
                if new_name.strip() == "":
                    st.warning("Please type a new name first.")
                else:
                    idx = data[(data["Date"] == str(today)) & (data["Name"] == name_to_edit)].index[0]
                    old_status = data.at[idx, "Status"]
                    data.at[idx, "Name"] = new_name.strip().upper()
                    data.to_csv(FILE, index=False)
                    try:
                        remove_name_from_student_sheet(class_name, name_to_edit)
                        add_name_to_student_sheet(class_name, new_name)
                        edit_name_in_sheet(today, class_name, name_to_edit, new_name, old_status)
                        st.success(f"Changed {name_to_edit} to {new_name.strip().upper()}, also in Google Sheet!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Changed in CSV, but Google Sheet failed: {e}")
    else:
        st.write("No students to edit yet.")
else:
    st.write("No students to edit yet.")

st.divider()
st.subheader("Search & Download Report")
if os.path.exists(FILE):
    data = pd.read_csv(FILE)
    if len(data) > 0:
        search_name = st.text_input("Search student by name", key="search_name")
        if search_name:
            filtered = data[data["Name"].str.contains(search_name, case=False, na=False)]
            st.write(f"Found {len(filtered)} result(s):")
            st.dataframe(filtered)
        else:
            st.dataframe(data)
        csv = data.to_csv(index=False).encode('utf-8')
        st.download_button(label=f"Download {class_name} as CSV", data=csv, file_name=f"attendance_{safe_name}.csv", mime="text/csv")
    else:
        st.write("No data to search yet.")
else:
    st.write("No data yet.")

st.divider()
st.subheader("Filter by Date")
filter_date = st.date_input("Select Date to see attendance")
if os.path.exists(FILE):
    data = pd.read_csv(FILE)
    if len(data) > 0:
        filtered = data[data["Date"] == str(filter_date)]
        present_today = len(filtered[filtered["Status"].isin(["Present", ])])
        absent_today = len(filtered[filtered["Status"] == "Absent"])
        st.write(f"Showing attendance for: {filter_date} - {class_name}")
        col1, col2, col3 = st.columns(3)
        col1.metric("Present that day", present_today)
        col3.metric("Absent that day", absent_today)
        st.dataframe(filtered)
    else:
        st.write("No data yet.")
else:
    st.write("No data yet.")

st.divider()
st.subheader("Dashboard")
if os.path.exists(FILE):
    data = pd.read_csv(FILE)
    data = data[data["Date"] == str(today)]
    if len(data) > 0:
        total = len(data)
        present_count = len(data[data["Status"] == "Present"])
        absent_count = len(data[data["Status"] == "Absent"])
        col1, col2, col3 = st.columns(3)
        col1.metric("Total", total)
        col2.metric("Present", present_count)
        col3.metric("Absent", absent_count)
        st.write("### Attendance Chart")
        fig, ax = plt.subplots(figsize=(6, 4))
        colors = ["#00E676", "#FF1744"]
        bars = ax.bar(["Present", "Absent"], [present_count, absent_count], color=colors, edgecolor="white", linewidth=2, width=0.6)
        ax.set_ylabel("Number of Students", fontsize=12)
        ax.set_title(f"Present vs Absent - {class_name}", fontsize=14, fontweight="bold", pad=15)
        ax.set_facecolor("#F8F9FA")
        fig.patch.set_facecolor("white")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(axis="y", linestyle="--", alpha=0.3)
        highest = max(present_count, absent_count, 1)
        ax.set_ylim(0, highest + 1)
        for bar in bars:
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2, height + 0.1, int(height), ha="center", va="bottom", fontsize=14, fontweight="bold")
        plt.tight_layout()
        st.pyplot(fig)
    else:
        st.write(f"No data for dashboard yet for {class_name} today. It is fresh!")
else:
    st.write(f"No data for dashboard yet for {class_name}. It is fresh!")
