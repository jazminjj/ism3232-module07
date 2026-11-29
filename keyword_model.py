# keyword_model.py
# Jazmin Joseph


class KeywordModel:
    """A stand-in model that decides with keyword rules. It needs no AI."""

    def decide(self, instructions, history, tools):
        """Return a reply or a tool request, based on the last message."""
        last = history[-1]
        if last["role"] == "tool":
            return {"text": last["content"]}
        sentence = last["content"]
        text = sentence.lower()
        words = [word.strip("?.!,#") for word in text.split()]

        # A request number is checked first, because "change request 1"
        # asks about a request and does not file a new one.
        if "request" in words and any(word.isdecimal() for word in words):
            return {"tool": "check_request", "arguments": {"number": sentence}}

        asks_for_change = any(
            word in words for word in ["change", "set", "mark", "update"]
        )
        if asks_for_change and "quiz" not in text and "score" not in text:
            school_id = self.find_id(words, "s")
            new_status = ""
            for status in ["active", "paused", "pipeline"]:
                if status in words:
                    new_status = status
            # "How did donations change?" names neither, so it is not a request.
            if school_id != "" or new_status != "":
                return {
                    "tool": "request_status_change",
                    "arguments": {"school_id": school_id, "new_status": new_status},
                }

        if self.find_id(words, "q"):
            return {
                "tool": "look_up_quiz_result",
                "arguments": {"result_id": sentence},
            }
        if "quiz" in text or "score" in text:
            school_id = self.find_id(words, "s")
            return {"tool": "quiz_progress", "arguments": {"school_id": school_id}}
        if self.find_id(words, "g"):
            return {
                "tool": "look_up_donation",
                "arguments": {"donation_id": sentence},
            }
        if self.find_id(words, "d"):
            return {"tool": "look_up_donor", "arguments": {"donor_id": sentence}}
        funding_words = ["fund", "raise", "came in", "how much", "donation"]
        if any(word in text for word in funding_words):
            return {"tool": "funding_summary", "arguments": {"period": sentence}}
        if "donor" in text:
            return {"tool": "look_up_donor", "arguments": {"donor_id": sentence}}
        reach_words = ["student", "school", "reach", "serving"]
        if any(word in text for word in reach_words):
            return {"tool": "school_reach", "arguments": {}}
        if "hello" in words:
            return {"text": "Hello! How can I help you today?"}
        return {
            "text": "I'm not sure how to help with that. I can check funding, "
            "donors, schools served, quiz progress or change requests."
        }

    def find_id(self, words, letter):
        """Return the first word that is the letter followed by digits, or ""."""
        for word in words:
            if word.startswith(letter) and word[1:].isdecimal():
                return word
        return ""
