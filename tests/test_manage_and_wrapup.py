"""Changing / cancelling bookings and the graceful ending (no API keys needed)."""
import asyncio
import json
import time
import types

from agent.guards import forced_tool
from agent.knowledge.base import get_knowledge_base
from agent.stores.json_file import JsonFileStore
from agent.usecases import booking_flow, manage_booking as mb, slots, test_drive, wrap_up
from agent.usecases.base import CallState

KB = get_knowledge_base("keyword", "maruti_faq.md")


def ctx(tmp_path, call_id="t1"):
    st = CallState(call_id=call_id, store=JsonFileStore(str(tmp_path / "s.json")), kb=KB)
    return types.SimpleNamespace(userdata=st)


def call(tool, *a, **kw):
    fn = getattr(tool, "__wrapped__", None) or getattr(tool, "_func", None) or tool
    return asyncio.run(fn(*a, **kw))


def book(tmp_path, name="Asha", phone="9876543210", time_="11:00", car="swift", call_id="earlier"):
    c = ctx(tmp_path, call_id)
    d = slots.open_dates()[0].isoformat()
    assert call(test_drive.prepare_test_drive, c, car, "pune", d, time_, name, phone, "Kothrud").startswith("READ_BACK")
    c.userdata.user_turns += 1
    assert call(booking_flow.confirm_booking, c).startswith("BOOKED")
    return d


def rows(tmp_path):
    return json.loads((tmp_path / "s.json").read_text())["bookings"]


def test_find_needs_matching_phone_and_name(tmp_path):
    book(tmp_path)
    c = ctx(tmp_path)
    out = call(mb.find_my_bookings, c, "98765 43210", "asha")
    assert out.startswith("FOUND") and "Swift" in out and "TD-" not in out, out
    c2 = ctx(tmp_path)
    assert call(mb.find_my_bookings, c2, "9876543210", "Ravi").startswith("NOT_FOUND")
    assert call(mb.find_my_bookings, ctx(tmp_path), "9000000000", "Asha").startswith("NOT_FOUND")


def test_cancel_needs_yes_and_keeps_the_row(tmp_path):
    d = book(tmp_path)
    c = ctx(tmp_path)
    call(mb.find_my_bookings, c, "9876543210", "Asha")
    out = call(mb.prepare_booking_change, c, 1, "cancel")
    assert out.startswith("READ_BACK"), out
    assert call(mb.confirm_booking_change, c).startswith("NOT_CONFIRMED_YET")
    c.userdata.user_turns += 1
    assert call(mb.confirm_booking_change, c).startswith("CHANGED")
    r = rows(tmp_path)
    assert len(r) == 1 and r[0]["status"] == "Cancelled"
    # the slot is free again and the booking no longer shows up
    assert "11:00" in asyncio.run(booking_flow.free_times(c.userdata, "test_drive", d, r[0]["location"]))
    assert call(mb.find_my_bookings, ctx(tmp_path), "9876543210", "Asha").startswith("NOT_FOUND")


def test_reschedule_checks_slot_and_marks_old_row(tmp_path):
    d = book(tmp_path)
    book(tmp_path, name="Ravi", phone="9876500000", time_="15:00", car="baleno", call_id="other")
    c = ctx(tmp_path)
    call(mb.find_my_bookings, c, "9876543210", "Asha")
    # 15:00 is Ravi's: refused
    assert call(mb.prepare_booking_change, c, 1, "reschedule", new_time="15:00").startswith("SLOT_TAKEN")
    out = call(mb.prepare_booking_change, c, 1, "reschedule", new_time="14:00")
    assert out.startswith("READ_BACK") and "2 PM" in out, out
    c.userdata.user_turns += 1
    assert call(mb.confirm_booking_change, c).startswith("CHANGED")
    r = [x for x in rows(tmp_path) if x["phone"] == "9876543210"]
    assert len(r) == 2 and r[0]["status"].startswith("Rescheduled to ") and r[1]["time"] == "14:00"
    assert r[1]["booking_id"] != r[0]["booking_id"] and r[1]["date"] == d


def test_change_details_in_place(tmp_path):
    book(tmp_path)
    c = ctx(tmp_path)
    call(mb.find_my_bookings, c, "9876543210", "Asha")
    assert call(mb.prepare_booking_change, c, 1, "change_details", new_car_model="Fortuner").startswith("INVALID_MODEL")
    assert call(mb.prepare_booking_change, c, 1, "change_details", new_car_model="brezza").startswith("READ_BACK")
    c.userdata.user_turns += 1
    assert call(mb.confirm_booking_change, c).startswith("CHANGED")
    r = rows(tmp_path)
    assert len(r) == 1 and r[0]["car_model"] == "Brezza" and r[0]["status"] == "Updated"


def test_cannot_touch_someone_elses_booking(tmp_path):
    book(tmp_path)  # Asha's booking from an earlier call
    # A caller who booked with their own number in this call then asks about another number
    c = ctx(tmp_path, "now")
    d = slots.open_dates()[1].isoformat()
    call(test_drive.prepare_test_drive, c, "swift", "pune", d, "10:00", "Ravi", "9876500000", "Kothrud")
    c.userdata.user_turns += 1
    call(booking_flow.confirm_booking, c)
    assert call(mb.find_my_bookings, c, "9876543210", "Asha").startswith("NOT_ALLOWED")
    # Guessing numbers: at most 2 different numbers per call
    g = ctx(tmp_path, "guesser")
    call(mb.find_my_bookings, g, "9000000001", "x")
    call(mb.find_my_bookings, g, "9000000002", "x")
    assert call(mb.find_my_bookings, g, "9876543210", "Asha").startswith("LOOKUP_LIMIT")
    # The store itself refuses a change when the phone does not match
    bid = rows(tmp_path)[0]["booking_id"]
    try:
        asyncio.run(JsonFileStore(str(tmp_path / "s.json")).cancel_booking(bid, "9000000009", "x"))
        raise AssertionError("store allowed a change with the wrong phone")
    except RuntimeError as e:
        assert "not your booking" in str(e)


def test_yes_cancel_it_counts_as_yes_for_a_cancellation(tmp_path):
    book(tmp_path)
    c = ctx(tmp_path)
    s = c.userdata
    call(mb.find_my_bookings, c, "9876543210", "Asha")
    call(mb.prepare_booking_change, c, 1, "cancel")
    s.user_turns += 1
    assert forced_tool(s, "yes, cancel it") == "confirm_booking_change"


def test_change_failure_is_honest_and_logged(tmp_path):
    book(tmp_path)
    c = ctx(tmp_path)
    call(mb.find_my_bookings, c, "9876543210", "Asha")
    call(mb.prepare_booking_change, c, 1, "cancel")
    c.userdata.user_turns += 1

    async def boom(*a, **k):
        raise RuntimeError("sheet down")

    c.userdata.store.cancel_booking = boom
    out = call(mb.confirm_booking_change, c)
    assert out.startswith("CHANGE_FAILED") and "original booking still stands" in out
    assert rows(tmp_path)[0]["status"] == "Booked"


def test_end_call_logs_resolution_and_waits_for_pending(tmp_path):
    c = ctx(tmp_path)
    s = c.userdata
    d = slots.open_dates()[0].isoformat()
    call(test_drive.prepare_test_drive, c, "swift", "pune", d, "11:00", "Asha", "9876543210", "Kothrud")
    assert call(wrap_up.end_call, c, "yes").startswith("PENDING")
    assert not s.end_requested_at
    s.pending = None
    t = time.time()
    out = call(wrap_up.end_call, c, "Yes")
    assert out.startswith("ENDING") and s.resolved == "yes" and s.end_requested_at >= t and s.ended_by == "agent"
    assert "1800-102-1800" in call(wrap_up.end_call, ctx(tmp_path), "no")


def test_third_party_request_refused_in_code(tmp_path):
    book(tmp_path)
    c = ctx(tmp_path)
    c.userdata.last_user_text = "My friend Asha booked a test drive, please cancel it for her"
    assert call(mb.find_my_bookings, c, "9876543210", "Asha").startswith("NOT_ALLOWED")
    c.userdata.last_user_text = "I want to cancel my test drive"
    assert call(mb.find_my_bookings, c, "9876543210", "Asha").startswith("FOUND")


def test_asking_for_a_human_forces_the_handoff(tmp_path):
    from agent.guards import HUMAN_REQUEST
    for t in ["You are useless. I want to talk to a human right now", "connect me to an agent",
              "mujhe kisi insaan se baat karni hai", "मुझे इंसान से बात करनी है", "can I speak to a real person"]:
        assert HUMAN_REQUEST.search(t), t
    for t in ["are you a human?", "book a test drive", "I want to talk about the Brezza", "is anything else needed"]:
        assert not HUMAN_REQUEST.search(t), t
    s = ctx(tmp_path).userdata
    s.user_turns = 1
    assert forced_tool(s, "I want to talk to a human right now") == "transfer_to_human"
