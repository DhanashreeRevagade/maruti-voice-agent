"""Fast checks of the hard rules (no API keys needed): python -m pytest tests"""
import asyncio
import types
from pathlib import Path

from agent.knowledge.base import get_knowledge_base
from agent.stores.json_file import JsonFileStore
from agent.usecases import booking_flow, slots, test_drive, troubleshooting
from agent.usecases.base import CallState

KB = get_knowledge_base("keyword", "maruti_faq.md")


def ctx(tmp_path):
    st = CallState(call_id="test", store=JsonFileStore(str(tmp_path / "s.json")), kb=KB)
    return types.SimpleNamespace(userdata=st)


def run(coro):
    return asyncio.run(coro)


def call(tool, *a, **kw):
    fn = getattr(tool, "__wrapped__", None) or getattr(tool, "_func", None) or tool
    return run(fn(*a, **kw))


def test_kb_hits_and_misses():
    assert "3 years" in KB.search("what is the warranty")[0].answer
    assert any("1,000 km" in e.answer for e in KB.search("when is free service"))
    assert KB.search("who won the cricket match") == []


def test_price_questions_go_to_dealer_entry():
    hits = KB.search("What is the on-road price of a Grand Vitara in Chennai?")
    assert len(hits) == 1 and "dealer" in hits[0].answer
    assert any("2,500" in e.answer for e in KB.search("how much does a paid service cost"))


def test_safety_detection():
    for s in ["my brakes feel soft", "airbag light is on", "ब्रेक काम नहीं कर रहा", "gaadi se dhua aa raha hai"]:
        assert troubleshooting.is_safety_issue(s), s
    assert not troubleshooting.is_safety_issue("AC is not cooling")


def test_time_and_phone_rules():
    assert slots.norm_time("3 pm") == "15:00" and slots.norm_time("3") == "15:00"
    assert slots.norm_time("9 am") is None and slots.norm_time("18:00") is None
    assert slots.norm_phone("+91 98765 43210") == "9876543210"
    assert slots.norm_phone("12345") is None


def test_booking_needs_yes_and_blocks_double_booking(tmp_path):
    c = ctx(tmp_path)
    d = slots.open_dates()[0].isoformat()
    out = call(test_drive.prepare_test_drive, c, "swift", "pune", d, "11:00", "Asha", "9876543210")
    assert out.startswith("READ_BACK"), out
    # same turn: model tries to confirm before the customer answered
    assert call(booking_flow.confirm_booking, c).startswith("NOT_CONFIRMED_YET")
    c.userdata.user_turns += 1  # customer said "yes"
    assert call(booking_flow.confirm_booking, c).startswith("BOOKED")
    out2 = call(test_drive.prepare_test_drive, c, "baleno", "pune", d, "11:00", "Ravi", "9876500000")
    assert out2.startswith("SLOT_TAKEN"), out2


def test_invalid_inputs_rejected(tmp_path):
    c = ctx(tmp_path)
    out = call(test_drive.prepare_test_drive, c, "Fortuner", "Chennai", "2020-01-01", "9 pm", "", "123")
    assert out.startswith("INVALID") and "model" in out and "city" in out and "mobile" in out


def test_language_detection():
    from agent.main import looks_english, unsupported_script

    assert looks_english("What is the on-road price of a Grand Vitara?")
    assert looks_english("My car won't start, it just makes a clicking sound")
    assert not looks_english("Meri car ka AC thanda nahi kar raha")
    assert not looks_english("मेरी गाड़ी का AC ठंडा नहीं कर रहा")
    assert unsupported_script("எனக்கு ஒரு டெஸ்ட் டிரைவ் வேண்டும்")
    assert not unsupported_script("मुझे test drive चाहिए")
