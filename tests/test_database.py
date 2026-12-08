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


def test_funding_by_month_totals_each_month(tmp_path):
    db_file = make_db(tmp_path)
    assert database.funding_by_month(db_file, 2026) == [
        {"month": "2026-03", "total": 15000.0},
        {"month": "2026-09", "total": 5000.0},
        {"month": "2026-10", "total": 35250.0},
        {"month": "2026-11", "total": 100.0},
    ]
    assert database.funding_by_month(db_file, 2024) == []


def test_quiz_pre_post_pairs_each_lab(tmp_path):
    db_file = make_db(tmp_path)
    rows = database.quiz_pre_post(db_file)
    assert rows[0] == {"lab": "S100 Intro to Coding", "pre": 48.0, "post": 71.5}
    assert len(rows) == 3


def test_average_quiz_gain(tmp_path):
    db_file = make_db(tmp_path)
    assert round(database.average_quiz_gain(db_file), 1) == 22.5


def test_reset_database_restores_the_sample_rows(tmp_path):
    db_file = make_db(tmp_path)
    database.add_change_request(db_file, "S100", "paused")
    database.approve_request(db_file, 1)
    database.add_donor(db_file, "New Donor", "individual")
    database.reset_database(db_file)
    assert database.find_school(db_file, "S100")["status"] == "active"
    assert database.waiting_requests(db_file) == []
    assert len(database.all_donors(db_file)) == 6


def test_add_donation_gets_the_next_id_and_counts_in_totals(tmp_path):
    db_file = make_db(tmp_path)
    assert database.add_donation(db_file, "D105", 400, "2026-12-01", "individual") == (
        "Donation G1008 added."
    )
    assert database.find_donation(db_file, "G1008")["amount"] == 400
    assert database.donor_totals(db_file, "D105")[0]["total_donated"] == 500


def test_add_donation_refuses_bad_values(tmp_path):
    db_file = make_db(tmp_path)
    assert database.add_donation(db_file, "D999", 50, "2026-12-01", "grant").startswith(
        "Not added"
    )
    assert database.add_donation(db_file, "D100", 0, "2026-12-01", "grant").startswith(
        "Not added"
    )
    assert database.add_donation(db_file, "D100", 50, "12/01/2026", "grant").startswith(
        "Not added"
    )
    assert database.add_donation(db_file, "D100", 50, "2026-12-01", "gift").startswith(
        "Not added"
    )
    assert len(database.all_donations(db_file)) == 7


def test_add_donor_refuses_a_duplicate_name(tmp_path):
    db_file = make_db(tmp_path)
    assert database.add_donor(db_file, "New Donor", "foundation") == "Donor D106 added."
    assert database.add_donor(db_file, "new donor", "foundation").startswith(
        "Not added"
    )
    assert database.add_donor(db_file, " ", "foundation").startswith("Not added")


def test_open_grants_count_the_days_left(tmp_path):
    db_file = make_db(tmp_path)
    rows = database.open_grants(db_file, "2026-12-07")
    assert [row["grant_id"] for row in rows] == ["GR100", "GR101"]
    assert rows[0]["days_left"] == 13


def test_overdue_grants_have_negative_days_and_stage_changes_remove_them(tmp_path):
    db_file = make_db(tmp_path)
    assert database.add_grant(db_file, "Late Fund", "Robotics", 500, "2026-12-01") == (
        "Grant GR104 added."
    )
    first = database.open_grants(db_file, "2026-12-07")[0]
    assert first["grant_id"] == "GR104"
    assert first["days_left"] == -6
    assert database.set_grant_stage(db_file, "GR104", "submitted") == (
        "Grant GR104 is now submitted."
    )
    ids = [row["grant_id"] for row in database.open_grants(db_file, "2026-12-07")]
    assert "GR104" not in ids


def test_grant_pipeline_totals_each_stage(tmp_path):
    db_file = make_db(tmp_path)
    report = database.grant_pipeline(db_file)
    assert {"stage": "awarded", "grants": 1, "amount": 5000.0} in report
    assert {"stage": "drafting", "grants": 1, "amount": 30000.0} in report


def test_teaching_list_shows_schools_with_no_engineer(tmp_path):
    db_file = make_db(tmp_path)
    rows = database.teaching_list(db_file)
    assert rows[0] == {
        "school_id": "S100",
        "school": "Sample Elementary",
        "engineer": "Sample Engineer",
    }
    s103 = [row for row in rows if row["school_id"] == "S103"]
    assert s103 == [
        {"school_id": "S103", "school": "Oakwood Academy", "engineer": None}
    ]


def test_assign_instructor_adds_once_and_checks_ids(tmp_path):
    db_file = make_db(tmp_path)
    assert database.assign_instructor(db_file, "S103", "E100") == (
        "Sample Engineer now teaches at S103."
    )
    assert database.assign_instructor(db_file, "S103", "E100").startswith(
        "Not assigned"
    )
    assert database.assign_instructor(db_file, "S999", "E100").startswith(
        "Not assigned"
    )
    assert database.assign_instructor(db_file, "S103", "E999").startswith(
        "Not assigned"
    )
    assert database.add_instructor(db_file, "New Engineer") == "Engineer E102 added."
