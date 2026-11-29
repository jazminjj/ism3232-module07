# test_agent.py
# Author: jazmin joseph


import database
from agent import SupportChatbot
from fake_model import FakeModel
from fallback_model import FallbackModel
from keyword_model import KeywordModel
from tools import DoGoodTools


class SilentModel:
    """A model that never has an answer. It stands in for Ollama being switched off."""

    def decide(self, instructions, history, tools):
        return None


def make_bot(tmp_path, model):
    """Build a chatbot over a fresh database with the sample rows."""
    db_file = tmp_path / "test.db"
    database.create_tables(db_file)
    return SupportChatbot("Sunny", "Be friendly.", DoGoodTools(db_file), model)


def ask_for_tool(name, arguments):
    """Build the decision a model returns when it wants a tool."""
    return {"tool": name, "arguments": arguments}


def test_model_chosen_lookup_answers_from_the_database(tmp_path):
    model = FakeModel(
        [
            ask_for_tool("look_up_donor", {"donor_id": "D101"}),
            {"text": "D101 is Bayview Community Fund."},
        ]
    )
    bot = make_bot(tmp_path, model)
    bot.respond("Tell me about donor D101")
    assert bot.history[1]["content"] == (
        "Donor D101: Bayview Community Fund, type foundation, status active, "
        "total donated $10,000.00, last gift 2026-10-03."
    )


def test_made_up_status_never_reaches_the_database(tmp_path):
    model = FakeModel(
        [
            ask_for_tool(
                "request_status_change",
                {"school_id": "S100", "new_status": "paused"},
            ),
            {"text": "What is the new status?"},
        ]
    )
    bot = make_bot(tmp_path, model)
    bot.respond("Please change the status of school S100")
    assert database.waiting_requests(bot.tools.db_file) == []
    assert bot.history[1]["content"] == "The user has not given that new status."


def test_keyword_model_answers_when_the_first_model_is_silent(tmp_path):
    model = FallbackModel(SilentModel(), KeywordModel())
    bot = make_bot(tmp_path, model)
    bot.respond("How many students are we serving?")
    assert bot.history[1]["content"] == "Active schools: 3. Students served: 190."
