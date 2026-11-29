# test_tools.py
# Author: Jazmin Joseph

from datetime import date

import database
from tools import DoGoodTools


def make_tools(tmp_path):
    """Build tools over a fresh database with the sample rows."""
    db_file = tmp_path / "test.db"
    database.create_tables(db_file)
    return DoGoodTools(db_file)


def customer(text):
    """Build a history that holds one customer message."""
    return [{"role": "user", "content": text}]


def test_lookup_finds_the_id_inside_a_sentence(tmp_path):
    tools = make_tools(tmp_path)
    text = "Can you tell me about donor d100?"
    reply = tools.run("look_up_donor", {"donor_id": text}, customer(text))
    assert "Sample Foundation" in reply
    assert "$40,000.00" in reply


def test_status_change_waits_for_approval(tmp_path):
    tools = make_tools(tmp_path)
    reply = tools.run(
        "request_status_change",
        {"school_id": "S100", "new_status": "paused"},
        customer("Please change S100 to paused."),
    )
    assert reply == "Request 1 is waiting for staff approval."
    assert len(database.waiting_requests(tools.db_file)) == 1
    assert database.find_school(tools.db_file, "S100")["status"] == "active"


def test_unknown_tool_is_refused(tmp_path):
    tools = make_tools(tmp_path)
    reply = tools.run("delete_school", {"school_id": "S100"}, customer("Delete S100"))
    assert reply == "There is no tool named delete_school."
    assert database.find_school(tools.db_file, "S100") is not None


def test_missing_value_is_refused(tmp_path):
    tools = make_tools(tmp_path)
    reply = tools.run(
        "request_status_change", {"school_id": "S100"}, customer("Please change S100.")
    )
    assert reply == "A new status is needed."
    assert database.waiting_requests(tools.db_file) == []


def test_made_up_school_id_is_refused(tmp_path):
    tools = make_tools(tmp_path)
    reply = tools.run(
        "request_status_change",
        {"school_id": "S101", "new_status": "paused"},
        customer("Please change S100 to paused."),
    )
    assert "has not given that school ID" in reply
    assert database.waiting_requests(tools.db_file) == []


def test_funding_summary_totals_last_month(tmp_path):
    tools = make_tools(tmp_path)
    tools = DoGoodTools(tools.db_file, today=date(2026, 11, 29))
    text = "How much came in last month?"
    reply = tools.run("funding_summary", {"period": text}, customer(text))
    assert "$35,250.00 from 3 donation(s)" in reply


def test_school_reach_counts_only_active_schools(tmp_path):
    tools = make_tools(tmp_path)
    text = "How many students are we serving?"
    reply = tools.run("school_reach", {}, customer(text))
    assert reply == "Active schools: 3. Students served: 190."


def test_quiz_progress_shows_the_change_for_one_school(tmp_path):
    tools = make_tools(tmp_path)
    text = "How did S100 do on the quizzes?"
    reply = tools.run("quiz_progress", {"school_id": text}, customer(text))
    assert "change +23.5" in reply
    assert "S101" not in reply


def test_look_up_donor_includes_totals(tmp_path):
    tools = make_tools(tmp_path)
    text = "Tell me about donor d101"
    reply = tools.run("look_up_donor", {"donor_id": text}, customer(text))
    assert "Bayview Community Fund" in reply
    assert "total donated $10,000.00, last gift 2026-10-03" in reply


def test_made_up_donor_id_is_refused(tmp_path):
    tools = make_tools(tmp_path)
    reply = tools.run(
        "look_up_donor", {"donor_id": "D101"}, customer("Tell me about D100.")
    )
    assert reply == "The user has not given that donor ID."
