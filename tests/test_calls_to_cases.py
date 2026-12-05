from evals.calls_to_cases import drafts_from_turns


def test_flag_becomes_draft_case():
    turns = [
        {"role": "assistant", "text": "Namaste, main Riya"},
        {"role": "user", "text": "Kal Pune mein Swift ka test drive"},
        {"role": "assistant", "text": "Sorry, Pune is not available"},
        {"role": "flag", "text": "Sorry, Pune is not available", "note": "Pune is supported"},
    ]
    d = drafts_from_turns(turns, "call-abc123")
    assert len(d) == 1 and d[0]["draft"] and d[0]["turns"] == ["Kal Pune mein Swift ka test drive"]
    assert d[0]["flagged_reply"].startswith("Sorry") and d[0]["tester_note"] == "Pune is supported"
