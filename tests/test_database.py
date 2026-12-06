# test_database.py
# Author: Jazmin Joseph

import database


def make_db(tmp_path):
    """Make a fresh database in a temporary folder for one test."""
    db_file = tmp_path / "test.db"
    database.create_tables(db_file)
    return db_file


def test_create_tables_twice_adds_no_duplicate_rows(tmp_path):
    db_file = make_db(tmp_path)
    database.create_tables(db_file)
    assert len(database.all_donors(db_file)) == 6
    assert len(database.all_donations(db_file)) == 7
    assert len(database.all_schools(db_file)) == 6
    assert len(database.all_quiz_results(db_file)) == 6


def test_find_donor_needs_the_exact_id(tmp_path):
    db_file = make_db(tmp_path)
    assert database.find_donor(db_file, "D100")["name"] == "Sample Foundation"
    assert database.find_donor(db_file, "D10") is None
    assert database.find_donor(db_file, "d100") is None
    assert database.find_donor(db_file, "D100 ") is None


def test_sql_in_a_donor_id_is_just_text(tmp_path):
    db_file = make_db(tmp_path)
    assert database.find_donor(db_file, "D100' OR '1'='1") is None
    assert database.find_donor(db_file, "D100'; DROP TABLE donors; --") is None
    assert len(database.all_donors(db_file)) == 6


def test_change_requests_get_numbers_and_wait(tmp_path):
    db_file = make_db(tmp_path)
    first = database.add_change_request(db_file, "S100", "paused")
    second = database.add_change_request(db_file, "S104", "active")
    assert first == 1
    assert second == 2
    assert database.find_request(db_file, first)["status"] == "waiting"
    assert len(database.waiting_requests(db_file)) == 2
    # Filing a request must not change the school yet.
    assert database.find_school(db_file, "S100")["status"] == "active"
    assert database.find_school(db_file, "S104")["status"] == "pipeline"


def test_approve_changes_the_status_once(tmp_path):
    db_file = make_db(tmp_path)
    database.add_change_request(db_file, "S100", "paused")
    assert database.approve_request(db_file, 1) == "Request 1 approved."
    assert database.find_school(db_file, "S100")["status"] == "paused"
    assert database.approve_request(db_file, 1) == "Request 1 is already approved."
    assert database.waiting_requests(db_file) == []


def test_reject_changes_nothing_and_cannot_be_approved_later(tmp_path):
    db_file = make_db(tmp_path)
    database.add_change_request(db_file, "S100", "paused")
    assert database.reject_request(db_file, 1) == "Request 1 rejected."
    assert database.find_school(db_file, "S100")["status"] == "active"
    assert database.approve_request(db_file, 1) == "Request 1 is already rejected."
    assert database.find_school(db_file, "S100")["status"] == "active"
    assert database.waiting_requests(db_file) == []


def test_status_report_counts_schools(tmp_path):
    db_file = make_db(tmp_path)
    report = database.status_report(db_file)
    assert report == [
        {"status": "active", "schools": 3, "students": 190},
        {"status": "paused", "schools": 1, "students": 30},
        {"status": "pipeline", "schools": 2, "students": 0},
    ]


def test_set_students_served(tmp_path):
    db_file = make_db(tmp_path)
    database.set_students_served(db_file, "S104", 25)
    assert database.find_school(db_file, "S104")["students_served"] == 25


def test_set_students_served_leaves_other_rows_alone(tmp_path):
    db_file = make_db(tmp_path)
    database.set_students_served(db_file, "S104", 25)
    other = database.find_school(db_file, "S101")
    assert other["students_served"] == 85
    assert other["status"] == "active"
    assert database.find_school(db_file, "S105")["students_served"] == 0
