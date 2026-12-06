# database.py
# Author: jazmin joseph

import sqlite3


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


# STAFF TABS FUNCTIONS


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
