# app.py
# Author: jazmin joseph

from datetime import date

import streamlit as st

from agent import SupportChatbot
from database import (
    GIFT_TYPES,
    GRANT_STAGES,
    add_donation,
    add_donor,
    add_grant,
    add_instructor,
    all_donors,
    all_grants,
    all_instructors,
    all_schools,
    approve_request,
    assign_instructor,
    average_quiz_gain,
    create_tables,
    donor_totals,
    funding_by_month,
    grant_pipeline,
    open_grants,
    quiz_pre_post,
    reject_request,
    school_ids,
    schools_by_status,
    set_grant_stage,
    set_students_served,
    status_report,
    teaching_list,
    waiting_requests,
)
from fallback_model import FallbackModel
from keyword_model import KeywordModel
from ollama_model import OllamaModel
from settings import DB_FILE, INSTRUCTIONS, MODEL_NAME
from tools import DoGoodTools

COURSE_MODEL = "Course model, keyword rules if it is down"
KEYWORDS_ONLY = "Keyword rules only (no AI)"
EXAMPLES = {
    "Funding in October": "How much funding came in during October 2026?",
    "Students served": "How many students are we serving?",
    "S100 quiz progress": "Did S100 improve on the quiz?",
    "Donor D101": "What is the status of D101?",
}


def make_model(choice):
    """Return the model the sidebar asks for."""
    if choice == KEYWORDS_ONLY:
        return KeywordModel()
    return FallbackModel(OllamaModel(MODEL_NAME), KeywordModel())


def show(text):
    """Write text in the page. A $ is escaped so Streamlit does not read it as math."""
    st.markdown(text.replace("$", "\\$"))


create_tables(DB_FILE)
logo_col, title_col = st.columns([1, 5])
logo_col.image("dg41.png", width=100)
title_col.title("Do Good 4-1 Inc.")
choice = st.sidebar.radio("Model", [COURSE_MODEL, KEYWORDS_ONLY])
st.sidebar.caption(
    "If Ollama is not running, the keyword rules answer instead. "
    "They can look things up and file a school status change."
)

if "bot" not in st.session_state:
    tools = DoGoodTools(DB_FILE)
    st.session_state.bot = SupportChatbot(
        "Do Good's Assistant", INSTRUCTIONS, tools, KeywordModel()
    )
bot = st.session_state.bot
bot.model = make_model(choice)

dashboard_tab, chat_tab, staff_tab = st.tabs(["Dashboard", "Chat", "Staff"])

with dashboard_tab:
    this_year = date.today().year
    year = st.selectbox("Year", [this_year, this_year - 1])
    months = funding_by_month(DB_FILE, year)
    active = schools_by_status(DB_FILE, "active")
    students = sum(school["students_served"] for school in active)

    funding_col, schools_col, students_col, gain_col = st.columns(4)
    funding_col.metric(f"Funding in {year}", f"${sum(m['total'] for m in months):,.0f}")
    schools_col.metric("Active schools", len(active))
    students_col.metric("Students served", students)
    gain_col.metric("Average quiz gain", f"{average_quiz_gain(DB_FILE):+.1f} pts")

    st.subheader("Funding by month")
    if months == []:
        st.write(f"No donations in {year}.")
    else:
        st.bar_chart(months, x="month", y="total")

    st.subheader("Students served by status")
    st.bar_chart(status_report(DB_FILE), x="status", y="students")

    st.subheader("Quiz averages before and after each lab")
    st.bar_chart(quiz_pre_post(DB_FILE), x="lab", y=["pre", "post"])

    st.subheader("Donors")
    st.dataframe(donor_totals(DB_FILE), hide_index=True)

    st.subheader("Grant deadlines")
    st.caption("Negative days left means the deadline has passed.")
    open_list = open_grants(DB_FILE, date.today().isoformat())
    if open_list == []:
        st.write("No grants are being worked on.")
    else:
        st.dataframe(open_list, hide_index=True)

    st.subheader("Grant pipeline")
    st.dataframe(grant_pipeline(DB_FILE), hide_index=True)

    st.subheader("Who teaches where")
    st.dataframe(teaching_list(DB_FILE), hide_index=True)

with chat_tab:
    st.caption("Try a question:")
    clicked = ""
    for column, (label, question) in zip(st.columns(len(EXAMPLES)), EXAMPLES.items()):
        if column.button(label, key=f"example {label}", use_container_width=True):
            clicked = question
    for message in bot.history:
        if message["role"] != "tool":
            with st.chat_message(message["role"]):
                show(message["content"])
    typed = st.chat_input(
        "Ask Do Good's Assistant about funding, schools served, quiz results, or a status change"
    )
    user_message = clicked or typed
    if user_message:
        with st.spinner("Do Good's Assistant is thinking..."):
            bot.respond(user_message)
        st.rerun()

with staff_tab:
    if "notice" in st.session_state:
        if st.session_state.notice.startswith("Not "):
            st.error(st.session_state.notice)
        else:
            st.success(st.session_state.notice)
        del st.session_state.notice

    st.subheader("Waiting for approval")
    waiting = waiting_requests(DB_FILE)
    if waiting == []:
        st.write("Nothing is waiting.")
    for request in waiting:
        number = request["number"]
        text_col, approve_col, reject_col = st.columns([4, 1, 1])
        text_col.text(
            f"Request {number}: {request['school_id']} to {request['new_value']}"
        )
        if approve_col.button("Approve", key=f"approve{number}"):
            st.session_state.notice = approve_request(DB_FILE, number)
            st.rerun()
        if reject_col.button("Reject", key=f"reject{number}"):
            st.session_state.notice = reject_request(DB_FILE, number)
            st.rerun()

    st.subheader("Schools")
    st.dataframe(all_schools(DB_FILE))

    st.subheader("Schools by status")
    st.dataframe(status_report(DB_FILE))

    st.subheader("Update students served")
    with st.form("students"):
        school_id = st.selectbox("School", school_ids(DB_FILE))
        students = st.number_input("Students served", min_value=0, step=1)
        if st.form_submit_button("Save"):
            set_students_served(DB_FILE, school_id, int(students))
            st.session_state.notice = (
                f"School {school_id} now serves {int(students)} students."
            )
            st.rerun()

    st.subheader("Add a donation")
    with st.form("donation"):
        donors = all_donors(DB_FILE)
        donor = st.selectbox(
            "Donor", donors, format_func=lambda d: f"{d['donor_id']} {d['name']}"
        )
        amount = st.number_input("Amount ($)", min_value=0.0, step=50.0)
        gift_date = st.date_input("Gift date")
        gift_type = st.selectbox("Type", GIFT_TYPES)
        if st.form_submit_button("Add donation"):
            donor_id = donor["donor_id"] if donor else ""
            st.session_state.notice = add_donation(
                DB_FILE, donor_id, amount, gift_date.isoformat(), gift_type
            )
            st.rerun()

    st.subheader("Add a donor")
    with st.form("donor"):
        donor_name = st.text_input("Donor name")
        donor_type = st.selectbox(
            "Donor type", ["foundation", "corporate", "individual"]
        )
        if st.form_submit_button("Add donor"):
            st.session_state.notice = add_donor(DB_FILE, donor_name, donor_type)
            st.rerun()

    st.subheader("Add a grant")
    with st.form("grant"):
        funder = st.text_input("Funder")
        program = st.text_input("Program, such as STEAM Labs")
        requested = st.number_input("Amount requested ($)", min_value=0.0, step=500.0)
        deadline = st.date_input("Deadline")
        stage = st.selectbox("Stage", GRANT_STAGES)
        if st.form_submit_button("Add grant"):
            st.session_state.notice = add_grant(
                DB_FILE, funder, program, requested, deadline.isoformat(), stage
            )
            st.rerun()

    st.subheader("Move a grant to a new stage")
    with st.form("grant stage"):
        grants = all_grants(DB_FILE)
        grant = st.selectbox(
            "Grant",
            grants,
            format_func=lambda g: f"{g['grant_id']} {g['funder']} ({g['program']})",
        )
        new_stage = st.selectbox("New stage", GRANT_STAGES)
        if st.form_submit_button("Save stage"):
            grant_id = grant["grant_id"] if grant else ""
            st.session_state.notice = set_grant_stage(DB_FILE, grant_id, new_stage)
            st.rerun()

    st.subheader("Add an engineer")
    with st.form("engineer"):
        engineer_name = st.text_input("Engineer name")
        if st.form_submit_button("Add engineer"):
            st.session_state.notice = add_instructor(DB_FILE, engineer_name)
            st.rerun()

    st.subheader("Assign an engineer to a school")
    with st.form("assign"):
        teach_school = st.selectbox("School", school_ids(DB_FILE))
        engineers = all_instructors(DB_FILE)
        engineer = st.selectbox(
            "Engineer",
            engineers,
            format_func=lambda e: f"{e['instructor_id']} {e['name']}",
        )
        if st.form_submit_button("Assign"):
            engineer_id = engineer["instructor_id"] if engineer else ""
            st.session_state.notice = assign_instructor(
                DB_FILE, teach_school, engineer_id
            )
            st.rerun()
