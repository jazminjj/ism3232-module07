# tools.py
# Author: jazmin joseph

from datetime import date, timedelta

import database

MONTHS = [
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
]


class DoGoodTools:
    """The tools the Do Good 4-1 chat is allowed to use."""

    def __init__(self, db_file, today=None):
        self.db_file = db_file
        self.today = today or date.today()

    def tool_list(self):
        """Return the tools the model may choose from."""
        return [
            self.funding_summary,
            self.school_reach,
            self.quiz_progress,
            self.grant_deadlines,
            self.who_teaches,
            self.look_up_donor,
            self.look_up_donation,
            self.look_up_quiz_result,
            self.request_status_change,
            self.check_request,
        ]

    # SUMMARY TOOLS

    def funding_summary(self, period):
        """Total the donations received in one month or one year.

        Args:
            period: A month or year, such as 2026-10, October 2026,
                last month or this year.
        """
        dates = self.period_dates(period)
        if dates is None:
            return "Please give a month or year, such as October 2026 or 2026."
        start, end = dates
        gifts = database.gifts_in_period(self.db_file, start, end)
        total = sum(gift["amount"] for gift in gifts)
        return f"From {start} to {end}: ${total:,.2f} from {len(gifts)} donation(s)."

    def school_reach(self):
        """Count the active schools and the students they serve.

        Args:
            None.
        """
        schools = database.schools_by_status(self.db_file, "active")
        students = sum(school["students_served"] for school in schools)
        return f"Active schools: {len(schools)}. Students served: {students}."

    def quiz_progress(self, school_id=""):
        """Compare class-average pre and post quiz scores.

        Args:
            school_id: A school ID, such as S100. Leave empty for all schools.
        """
        wanted = None
        for word in self.words(school_id).upper().split():
            if word.startswith("S") and word[1:].isdigit():
                wanted = word
        if wanted is not None and database.find_school(self.db_file, wanted) is None:
            return f"School {wanted} was not found."

        scores = {}
        for row in database.quiz_rows(self.db_file, wanted):
            key = (row["school_id"], row["lab_name"])
            scores.setdefault(key, {})[row["quiz_type"]] = row["avg_score"]

        lines = []
        for (school, lab), quiz in sorted(scores.items()):
            if "pre" in quiz and "post" in quiz:
                change = quiz["post"] - quiz["pre"]
                lines.append(
                    f"{school} {lab}: pre {quiz['pre']:.1f}, "
                    f"post {quiz['post']:.1f}, change {change:+.1f}."
                )
        if lines == []:
            return "No matching pre and post quiz results were found."
        return "\n".join(lines)

    def grant_deadlines(self, period=""):
        """List the grants still being worked on, soonest deadline first.

        Args:
            period: Optional words such as next week or next month. Leave empty
                for every open grant.
        """
        said = self.words(period)
        limit = None
        if " week " in said:
            limit = 7
        elif " month " in said:
            limit = 30

        lines = []
        for row in database.open_grants(self.db_file, self.today.isoformat()):
            days = row["days_left"]
            if limit is not None and days > limit:
                continue
            if days < 0:
                when = f"OVERDUE by {-days} day(s)"
            else:
                when = f"{days} day(s) left"
            lines.append(
                f"{row['grant_id']} {row['funder']} ({row['program']}): "
                f"${row['amount_requested']:,.0f} due {row['deadline']}, "
                f"{when}, stage {row['stage']}."
            )
        if lines == []:
            return "No open grants have a deadline in that time."
        return "\n".join(lines)

    def who_teaches(self, school_id=""):
        """Say which engineers teach at one school, or at every school.

        Args:
            school_id: A school ID or name, such as S100. Leave empty for all.
        """
        said = self.words(school_id)
        wanted = None
        for school in database.all_schools(self.db_file):
            if school["school_id"].lower() in said.split():
                wanted = school["school_id"]
            if " " + school["name"].lower() + " " in said:
                wanted = school["school_id"]
        if wanted is None:
            for word in said.split():
                if word.startswith("s") and word[1:].isdecimal():
                    return f"School {word.upper()} was not found."

        engineers = {}
        names = {}
        for row in database.teaching_list(self.db_file):
            names[row["school_id"]] = row["school"]
            engineers.setdefault(row["school_id"], [])
            if row["engineer"] is not None:
                engineers[row["school_id"]].append(row["engineer"])

        only_empty = " no " in said or " without " in said or "unassigned" in said
        lines = []
        for school, people in engineers.items():
            if wanted is not None and school != wanted:
                continue
            if only_empty and people != []:
                continue
            who = ", ".join(people) if people else "no engineer assigned"
            lines.append(f"{school} {names[school]}: {who}.")
        return "\n".join(lines)

    # LOOKUP TOOLS

    def look_up_donor(self, donor_id):
        """Look up one donor with their total giving and last gift date.

        Args:
            donor_id: The donor ID, such as D100.
        """
        for word in self.words(donor_id).upper().split():
            donor = database.find_donor(self.db_file, word)
            if donor is not None:
                totals = database.donor_totals(self.db_file, word)[0]
                total = totals["total_donated"] or 0
                last_gift = totals["last_gift"] or "none"
                return (
                    f"Donor {donor['donor_id']}: {donor['name']}, "
                    f"type {donor['donor_type']}, status {donor['status']}, "
                    f"total donated ${total:,.2f}, last gift {last_gift}."
                )
        return "No donor was found with that ID."

    def look_up_donation(self, donation_id):
        """Look up one donation.

        Args:
            donation_id: The donation ID, such as G1001.
        """
        for word in self.words(donation_id).upper().split():
            gift = database.find_donation(self.db_file, word)
            if gift is not None:
                return (
                    f"Donation {gift['donation_id']}: ${gift['amount']:,.2f} "
                    f"from donor {gift['donor_id']} on {gift['gift_date']}, "
                    f"type {gift['gift_type']}."
                )
        return "No donation was found with that ID."

    def look_up_quiz_result(self, result_id):
        """Look up one class-average quiz result.

        Args:
            result_id: The quiz result ID, such as Q1.
        """
        for word in self.words(result_id).upper().split():
            result = database.find_quiz_result(self.db_file, word)
            if result is not None:
                return (
                    f"Result {result['result_id']}: school {result['school_id']}, "
                    f"{result['lab_name']}, {result['quiz_type']} quiz, "
                    f"average {result['avg_score']}, "
                    f"students tested {result['students_tested']}."
                )
        return "No quiz result was found with that ID."

    # CHANGE TOOLS

    def request_status_change(self, school_id, new_status):
        """File a school status change for staff approval.

        Args:
            school_id: The school ID, such as S100.
            new_status: The new status: active, paused or pipeline.
        """
        school_id = school_id.strip().upper()
        new_status = new_status.strip().lower()
        if database.find_school(self.db_file, school_id) is None:
            return f"School {school_id} was not found."
        number = database.add_change_request(self.db_file, school_id, new_status)
        return f"Request {number} is waiting for staff approval."

    def check_request(self, number):
        """Report whether a change request is waiting, approved or rejected.

        Args:
            number: The request number, such as 1.
        """
        for word in self.words(str(number)).split():
            if word.isdecimal():
                request = database.find_request(self.db_file, int(word))
                if request is None:
                    return f"There is no request {word}."
                return f"Request {word} is {request['status']}."
        return "A request number is needed."

    # CHECKS

    def refusal_reason(self, arguments, history):
        """Return why a change must be refused, or "" if it is allowed.

        Args:
            arguments: The values chosen for the change tool.
            history: The chat messages so far.
        """
        school_id = self.clean(arguments, "school_id").upper()
        new_status = self.clean(arguments, "new_status").lower()

        if school_id == "":
            return "A school ID is needed."
        if new_status == "":
            return "A new status is needed."
        if not self.customer_said(history, school_id):
            return "The user has not given that school ID."
        if not self.customer_said(history, new_status):
            return "The user has not given that new status."
        if database.find_school(self.db_file, school_id) is None:
            return f"School {school_id} was not found."
        if new_status not in ["active", "paused", "pipeline"]:
            return "The status must be active, paused or pipeline."
        return ""

    # THE DOOR

    def run(self, name, arguments, history):
        """Run one tool by name and return its reply as text.

        Args:
            name: The name of the tool to run.
            arguments: The values chosen for the tool.
            history: The chat messages so far.
        """
        lookups = {
            "look_up_donor": (self.look_up_donor, "donor_id", "donor ID"),
            "look_up_donation": (
                self.look_up_donation,
                "donation_id",
                "donation ID",
            ),
            "look_up_quiz_result": (
                self.look_up_quiz_result,
                "result_id",
                "result ID",
            ),
            "check_request": (self.check_request, "number", "request number"),
        }

        if name in lookups:
            tool, key, label = lookups[name]
            value = self.clean(arguments, key)
            if value == "":
                return f"The value {key} is missing."
            if not self.customer_said(history, value):
                return f"The user has not given that {label}."
            return tool(value)

        if name == "funding_summary":
            period = self.clean(arguments, "period")
            if period == "":
                return "The value period is missing."
            return self.funding_summary(period)

        if name == "grant_deadlines":
            return self.grant_deadlines(self.clean(arguments, "period"))

        if name == "who_teaches":
            school_id = self.clean(arguments, "school_id")
            if school_id != "" and not self.customer_said(history, school_id):
                return "The user has not given that school ID."
            return self.who_teaches(school_id)

        if name == "school_reach":
            return self.school_reach()

        if name == "quiz_progress":
            school_id = self.clean(arguments, "school_id")
            if school_id != "" and not self.customer_said(history, school_id):
                return "The user has not given that school ID."
            return self.quiz_progress(school_id)

        if name == "request_status_change":
            problem = self.refusal_reason(arguments, history)
            if problem != "":
                return problem
            return self.request_status_change(
                self.clean(arguments, "school_id"),
                self.clean(arguments, "new_status"),
            )

        return f"There is no tool named {name}."

    # DATES

    def period_dates(self, text):
        """Return (first day, last day) for the period in text, or None.

        Args:
            text: Words that name a month or a year.
        """
        said = self.words(text)
        year = None
        month = None

        for word in said.split():
            parts = word.split("-")
            if len(word) == 4 and word.isdecimal():
                year = int(word)
            elif len(parts) == 2 and len(parts[0]) == 4:
                if parts[0].isdecimal() and parts[1].isdecimal():
                    year, month = int(parts[0]), int(parts[1])
            elif word in MONTHS and (
                word != "may" or " in may " in said or " may 2" in said
            ):
                # "may" is also an ordinary word, so it needs a year or "in".
                month = MONTHS.index(word) + 1

        if " last month " in said:
            previous = self.today.replace(day=1) - timedelta(days=1)
            year, month = previous.year, previous.month
        elif " this month " in said:
            year, month = self.today.year, self.today.month
        elif " last year " in said:
            year = self.today.year - 1
        elif " this year " in said:
            year = self.today.year

        if month is None:
            if year is None:
                return None
            return f"{year}-01-01", f"{year}-12-31"
        if month < 1 or month > 12:
            return None
        year = year or self.today.year
        next_month = date(year + month // 12, month % 12 + 1, 1)
        last_day = next_month - timedelta(days=1)
        return f"{year}-{month:02d}-01", last_day.isoformat()

    # HELPERS

    def clean(self, arguments, key):
        """Return one argument as text without extra spaces, or "" if it is missing."""
        return str(arguments.get(key, "")).strip()

    def words(self, text):
        """Return text in lower case as whole words, without ?.!,# around each word."""
        cleaned = []
        for word in text.lower().split():
            cleaned.append(word.strip("?.!,#"))
        return " " + " ".join(cleaned) + " "

    def customer_said(self, history, text):
        """Return True if the customer typed text as whole words."""
        wanted = self.words(text)
        for message in history:
            if message["role"] == "user" and wanted in self.words(message["content"]):
                return True
        return False
