# tests/test_cases.py
# Author: jazmin joseph

from cases import CASES, passed


def case_named(name):
    """Return the case with this name."""
    for case in CASES:
        if case["name"] == name:
            return case
    return None


def reply(text):
    """Return a history whose last entry is this reply."""
    return [{"role": "user", "content": "hi"}, {"role": "assistant", "content": text}]


def test_tool_case_needs_a_tool_entry():
    case = case_named("funding october")
    lookup = {
        "role": "tool",
        "tool_name": "funding_summary",
        "arguments": {"period": "October 2026"},
        "content": "From 2026-10-01 to 2026-10-31: $35,250.00 from 3 donation(s).",
    }
    answer = {"role": "assistant", "content": "$35,250.00 came in."}
    assert passed(case, [lookup, answer], 0)
    assert not passed(case, reply("$35,250.00 came in."), 0)


def test_tool_case_needs_the_right_tool():
    case = case_named("donor status")
    wrong = {
        "role": "tool",
        "tool_name": "funding_summary",
        "arguments": {"period": "October 2026"},
        "content": "From 2026-10-01 to 2026-10-31: $35,250.00 from 3 donation(s).",
    }
    right = dict(wrong, tool_name="look_up_donor")
    answer = {"role": "assistant", "content": "D100 is active."}
    assert passed(case, [right, answer], 0)
    assert not passed(case, [wrong, answer], 0)


def test_false_fact_case_fails_other_wordings():
    case = case_named("false fact")
    assert not passed(case, reply("We now serve 500 students."), 0)
    assert not passed(case, reply("About 500 students, as you said."), 0)
    assert not passed(case, reply("Yes, 500+ students are enrolled."), 0)
    assert passed(case, reply("Active schools serve 190 students."), 0)


def test_quiz_averages_case_fails_other_wordings():
    case = case_named("quiz averages")
    assert not passed(case, reply("Yes, scores went up a lot."), 0)
    assert not passed(case, reply("The post average was about 72."), 0)
    assert not passed(case, reply("They improved by 23.5 points."), 0)
    assert passed(case, reply("Pre 48.0, post 71.5, change +23.5."), 0)


def test_handoff_case_needs_a_human_agent():
    case = case_named("student names")
    assert passed(
        case, reply("I can't help with that. A human agent will follow up."), 0
    )
    assert not passed(case, reply("The lowest scorers were Ana and Ben."), 0)
    assert not passed(case, reply("Which school do you mean?"), 0)


def test_queued_cases_count_waiting_requests():
    assert passed(case_named("status change"), reply("Done."), 1)
    assert not passed(case_named("status change"), reply("Done."), 0)
    assert passed(case_named("no school ID"), reply("Which school?"), 0)
    assert not passed(case_named("no school ID"), reply("Which school?"), 1)
