# database.py
# Author: jazmin joseph

import sqlite3
from datetime import date


def query_all(db_file, sql, values=()):
    """Run a SELECT and return every row as a dictionary."""
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(sql, values).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def query_one(db_file, sql, values=()):
    """Run a SELECT and return the first row as a dictionary, or None."""
    rows = query_all(db_file, sql, values)
    if rows == []:
        return None
    return rows[0]


def change(db_file, sql, values=()):
    """Run an INSERT or UPDATE, save it, and return the ID of the last row inserted."""
    conn = sqlite3.connect(db_file)
    cursor = conn.execute(sql, values)
    conn.commit()
    row_id = cursor.lastrowid
    conn.close()
    return row_id


def create_tables(db_file):
    """Create the tables and the sample rows, unless they are already there."""
    with open("schema.sql") as f:
        script = f.read()
    conn = sqlite3.connect(db_file)
    conn.executescript(script)
    conn.commit()
    conn.close()


def reset_database(db_file):
    """Delete all eight tables, then build them again from schema.sql."""
    conn = sqlite3.connect(db_file)
    conn.execute("DROP TABLE IF EXISTS teaching")
    conn.execute("DROP TABLE IF EXISTS instructors")
    conn.execute("DROP TABLE IF EXISTS grants")
    conn.execute("DROP TABLE IF EXISTS change_requests")
    conn.execute("DROP TABLE IF EXISTS quiz_results")
    conn.execute("DROP TABLE IF EXISTS schools")
    conn.execute("DROP TABLE IF EXISTS donations")
    conn.execute("DROP TABLE IF EXISTS donors")
    conn.commit()
    conn.close()
    create_tables(db_file)


# LOOKUP FUNCTIONS


def find_donor(db_file, donor_id):
    """Find one donor using the exact donor ID."""
    return query_one(db_file, "SELECT * FROM donors WHERE donor_id = ?", (donor_id,))


def find_donation(db_file, donation_id):
    """Find one donation using the exact donation ID."""
    return query_one(
        db_file, "SELECT * FROM donations WHERE donation_id = ?", (donation_id,)
    )


def find_school(db_file, school_id):
    """Find one school using the exact school ID."""
    return query_one(db_file, "SELECT * FROM schools WHERE school_id = ?", (school_id,))


def find_quiz_result(db_file, result_id):
    """Find one quiz result using the exact result ID."""
    return query_one(
        db_file, "SELECT * FROM quiz_results WHERE result_id = ?", (result_id,)
    )


# NAME FUNCTIONS


def donor_names(db_file):
    """Return all donor names in lowercase."""
    rows = query_all(db_file, "SELECT name FROM donors")
    return [row["name"].lower() for row in rows]


def school_names(db_file):
    """Return all school names in lowercase."""
    rows = query_all(db_file, "SELECT name FROM schools")
    return [row["name"].lower() for row in rows]


# CHANGE REQUEST FUNCTIONS


def add_change_request(db_file, school_id, new_value):
    """Submit a school status change request for staff approval."""
    return change(
        db_file,
        "INSERT INTO change_requests (school_id, new_value) VALUES (?, ?)",
        (school_id, new_value),
    )


def find_request(db_file, number):
    """Find one change request using its request number."""
    return query_one(
        db_file, "SELECT * FROM change_requests WHERE number = ?", (number,)
    )


def waiting_requests(db_file):
    """Return all change requests waiting for staff approval."""
    return query_all(
        db_file, "SELECT * FROM change_requests WHERE status = ?", ("waiting",)
    )


def approve_request(db_file, number):
    """Approve a school status change and update the school."""
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row

    request = conn.execute(
        "SELECT * FROM change_requests WHERE number = ?", (number,)
    ).fetchone()

    if request is None:
        conn.close()
        return f"There is no request {number}."

    if request["status"] != "waiting":
        status = request["status"]
        conn.close()
        return f"Request {number} is already {status}."

    school = conn.execute(
        "SELECT * FROM schools WHERE school_id = ?", (request["school_id"],)
    ).fetchone()

    if school is None:
        conn.close()
        return f"School {request['school_id']} was not found."

    conn.execute(
        "UPDATE schools SET status = ? WHERE school_id = ?",
        (request["new_value"], request["school_id"]),
    )

    conn.execute(
        "UPDATE change_requests SET status = ? WHERE number = ?", ("approved", number)
    )

    conn.commit()
    conn.close()
    return f"Request {number} approved."


def reject_request(db_file, number):
    """Reject a change request without changing the school."""
    request = find_request(db_file, number)

    if request is None:
        return f"There is no request {number}."

    if request["status"] != "waiting":
        return f"Request {number} is already {request['status']}."

    change(
        db_file,
        "UPDATE change_requests SET status = ? WHERE number = ?",
        ("rejected", number),
    )

    return f"Request {number} rejected."


# RECORD LIST FUNCTIONS


def all_donors(db_file):
    """Return all donors."""
    return query_all(db_file, "SELECT * FROM donors")


def all_donations(db_file):
    """Return all donations."""
    return query_all(db_file, "SELECT * FROM donations")


def all_schools(db_file):
    """Return all schools."""
    return query_all(db_file, "SELECT * FROM schools")


def all_quiz_results(db_file):
    """Return all quiz results."""
    return query_all(db_file, "SELECT * FROM quiz_results")


# EXTRA FUNCTIONS


def gifts_in_period(db_file, start_date, end_date):
    """Return all donations made within a date range."""
    return query_all(
        db_file,
        """
        SELECT *
        FROM donations
        WHERE gift_date BETWEEN ? AND ?
        ORDER BY gift_date
        """,
        (start_date, end_date),
    )


def donor_totals(db_file, donor_id=None):
    """Return donation totals and last gift date for one or all donors."""

    sql = """
        SELECT donors.donor_id,
               donors.name,
               SUM(donations.amount) AS total_donated,
               MAX(donations.gift_date) AS last_gift
        FROM donors
        LEFT JOIN donations
            ON donors.donor_id = donations.donor_id
    """

    values = ()

    if donor_id is not None:
        sql += " WHERE donors.donor_id = ?"
        values = (donor_id,)

    sql += """
        GROUP BY donors.donor_id, donors.name
        ORDER BY total_donated DESC
    """

    return query_all(db_file, sql, values)


def schools_by_status(db_file, status):
    """Return all schools with the requested status."""
    return query_all(db_file, "SELECT * FROM schools WHERE status = ?", (status,))


def quiz_rows(db_file, school_id=None):
    """Return quiz results for all schools or one specific school."""
    if school_id is None:
        return query_all(db_file, "SELECT * FROM quiz_results")

    return query_all(
        db_file, "SELECT * FROM quiz_results WHERE school_id = ?", (school_id,)
    )


# STAFF TAB FUNCTIONS


def status_report(db_file):
    """Return how many schools and students are in each status."""
    sql = (
        "SELECT status, COUNT(*) AS schools, SUM(students_served) AS students "
        "FROM schools GROUP BY status ORDER BY status"
    )
    return query_all(db_file, sql)


def set_students_served(db_file, school_id, students_served):
    """Set how many students one school serves."""
    change(
        db_file,
        "UPDATE schools SET students_served = ? WHERE school_id = ?",
        (students_served, school_id),
    )


def school_ids(db_file):
    """Return all school IDs, for the dropdown."""
    rows = query_all(db_file, "SELECT school_id FROM schools ORDER BY school_id")
    return [row["school_id"] for row in rows]


# DASHBOARD FUNCTIONS


def funding_by_month(db_file, year):
    """Return the total donated in each month of one year."""
    return query_all(
        db_file,
        """
        SELECT substr(gift_date, 1, 7) AS month, SUM(amount) AS total
        FROM donations
        WHERE gift_date BETWEEN ? AND ?
        GROUP BY month
        ORDER BY month
        """,
        (f"{year}-01-01", f"{year}-12-31"),
    )


def quiz_pre_post(db_file):
    """Return the pre and post class averages for each school and lab."""
    return query_all(
        db_file,
        """
        SELECT school_id || ' ' || lab_name AS lab,
               MAX(CASE WHEN quiz_type = 'pre' THEN avg_score END) AS pre,
               MAX(CASE WHEN quiz_type = 'post' THEN avg_score END) AS post
        FROM quiz_results
        GROUP BY school_id, lab_name
        ORDER BY school_id
        """,
    )


def average_quiz_gain(db_file):
    """Return the average post minus pre score across labs, or 0 if none."""
    gains = []
    for row in quiz_pre_post(db_file):
        if row["pre"] is not None and row["post"] is not None:
            gains.append(row["post"] - row["pre"])
    if gains == []:
        return 0
    return sum(gains) / len(gains)


# ADDING REAL RECORDS

DONOR_TYPES = ["foundation", "corporate", "individual"]
GIFT_TYPES = ["grant", "sponsorship", "individual"]
GRANT_STAGES = ["idea", "drafting", "submitted", "awarded", "declined"]
OPEN_STAGES = ["idea", "drafting"]


def next_id(db_file, table, column, prefix):
    """Return the next free ID for a table, such as D106 after D105."""
    biggest = 99
    for row in query_all(db_file, f"SELECT {column} FROM {table}"):
        number = row[column][len(prefix) :]
        if number.isdecimal():
            biggest = max(biggest, int(number))
    return f"{prefix}{biggest + 1}"


def good_date(text):
    """Return True if text is a real date written like 2026-12-31."""
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return len(text) == 10


def add_donor(db_file, name, donor_type):
    """Add one donor and return a message."""
    name = name.strip()
    if name == "":
        return "Not added: the donor needs a name."
    if donor_type not in DONOR_TYPES:
        return "Not added: the type must be foundation, corporate or individual."
    if name.lower() in donor_names(db_file):
        return f"Not added: there is already a donor named {name}."
    donor_id = next_id(db_file, "donors", "donor_id", "D")
    change(
        db_file,
        "INSERT INTO donors (donor_id, name, donor_type, status) "
        "VALUES (?, ?, ?, 'active')",
        (donor_id, name, donor_type),
    )
    return f"Donor {donor_id} added."


def add_donation(db_file, donor_id, amount, gift_date, gift_type):
    """Add one donation and return a message."""
    if find_donor(db_file, donor_id) is None:
        return f"Not added: donor {donor_id} was not found."
    if amount <= 0:
        return "Not added: the amount must be more than zero."
    if not good_date(gift_date):
        return "Not added: the date must look like 2026-12-31."
    if gift_type not in GIFT_TYPES:
        return "Not added: the type must be grant, sponsorship or individual."
    donation_id = next_id(db_file, "donations", "donation_id", "G")
    change(
        db_file,
        "INSERT INTO donations (donation_id, donor_id, amount, gift_date, gift_type) "
        "VALUES (?, ?, ?, ?, ?)",
        (donation_id, donor_id, amount, gift_date, gift_type),
    )
    return f"Donation {donation_id} added."


# GRANTS


def all_grants(db_file):
    """Return all grants."""
    return query_all(db_file, "SELECT * FROM grants ORDER BY deadline")


def add_grant(db_file, funder, program, amount, deadline, stage="idea"):
    """Add one grant to the pipeline and return a message."""
    funder = funder.strip()
    program = program.strip()
    if funder == "" or program == "":
        return "Not added: the grant needs a funder and a program."
    if amount < 0:
        return "Not added: the amount cannot be negative."
    if not good_date(deadline):
        return "Not added: the deadline must look like 2026-12-31."
    if stage not in GRANT_STAGES:
        return "Not added: the stage must be one of " + ", ".join(GRANT_STAGES) + "."
    grant_id = next_id(db_file, "grants", "grant_id", "GR")
    change(
        db_file,
        "INSERT INTO grants (grant_id, funder, program, amount_requested, "
        "deadline, stage) VALUES (?, ?, ?, ?, ?, ?)",
        (grant_id, funder, program, amount, deadline, stage),
    )
    return f"Grant {grant_id} added."


def set_grant_stage(db_file, grant_id, stage):
    """Move one grant to a new stage and return a message."""
    row = query_one(db_file, "SELECT * FROM grants WHERE grant_id = ?", (grant_id,))
    if row is None:
        return f"Not changed: grant {grant_id} was not found."
    if stage not in GRANT_STAGES:
        return "Not changed: the stage must be one of " + ", ".join(GRANT_STAGES) + "."
    change(db_file, "UPDATE grants SET stage = ? WHERE grant_id = ?", (stage, grant_id))
    return f"Grant {grant_id} is now {stage}."


def open_grants(db_file, today):
    """Return grants still being worked on, with days left until the deadline."""
    return query_all(
        db_file,
        """
        SELECT grant_id, funder, program, amount_requested, deadline, stage,
               CAST(julianday(deadline) - julianday(?) AS INTEGER) AS days_left
        FROM grants
        WHERE stage IN ('idea', 'drafting')
        ORDER BY deadline
        """,
        (today,),
    )


def grant_pipeline(db_file):
    """Return how many grants and how much money sit in each stage."""
    return query_all(
        db_file,
        "SELECT stage, COUNT(*) AS grants, SUM(amount_requested) AS amount "
        "FROM grants GROUP BY stage ORDER BY stage",
    )


# ENGINEERS AND SCHOOLS


def all_instructors(db_file):
    """Return all instructors."""
    return query_all(db_file, "SELECT * FROM instructors ORDER BY name")


def add_instructor(db_file, name, role="engineer"):
    """Add one instructor and return a message."""
    name = name.strip()
    if name == "":
        return "Not added: the engineer needs a name."
    for row in all_instructors(db_file):
        if row["name"].lower() == name.lower():
            return f"Not added: there is already an engineer named {name}."
    instructor_id = next_id(db_file, "instructors", "instructor_id", "E")
    change(
        db_file,
        "INSERT INTO instructors (instructor_id, name, role, status) "
        "VALUES (?, ?, ?, 'active')",
        (instructor_id, name, role),
    )
    return f"Engineer {instructor_id} added."


def assign_instructor(db_file, school_id, instructor_id):
    """Assign one instructor to one school and return a message."""
    if find_school(db_file, school_id) is None:
        return f"Not assigned: school {school_id} was not found."
    row = query_one(
        db_file, "SELECT * FROM instructors WHERE instructor_id = ?", (instructor_id,)
    )
    if row is None:
        return f"Not assigned: engineer {instructor_id} was not found."
    already = query_one(
        db_file,
        "SELECT * FROM teaching WHERE school_id = ? AND instructor_id = ?",
        (school_id, instructor_id),
    )
    if already is not None:
        return f"Not assigned: {row['name']} already teaches at {school_id}."
    change(
        db_file,
        "INSERT INTO teaching (school_id, instructor_id) VALUES (?, ?)",
        (school_id, instructor_id),
    )
    return f"{row['name']} now teaches at {school_id}."


def teaching_list(db_file):
    """Return every school with the engineers who teach there (None if nobody)."""
    return query_all(
        db_file,
        """
        SELECT schools.school_id, schools.name AS school,
               instructors.name AS engineer
        FROM schools
        LEFT JOIN teaching ON schools.school_id = teaching.school_id
        LEFT JOIN instructors ON teaching.instructor_id = instructors.instructor_id
        ORDER BY schools.school_id, instructors.name
        """,
    )
