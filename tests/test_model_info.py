"""Model facts, comparison and test drive model checks (no API keys needed)."""
import re
import types

from agent.claims import OPINION, Grounding, check
from agent.knowledge import model_facts as F
from agent.knowledge.base import get_knowledge_base
from agent.stores.json_file import JsonFileStore
from agent.usecases import model_info, slots, test_drive
from agent.usecases.base import CallState
from tests.test_tools import call

KB = get_knowledge_base("keyword", "maruti_faq.md")
OFFICIAL = re.compile(r"^https://www\.(marutisuzuki|nexaexperience)\.com/")


def ctx(tmp_path):
    return types.SimpleNamespace(userdata=CallState(call_id="t", store=JsonFileStore(str(tmp_path / "s.json")), kb=KB))


def test_every_model_has_an_official_source_and_the_core_fields():
    assert set(F.MODELS) == set(slots.TEST_DRIVE_MODELS)
    for name, m in F.MODELS.items():
        assert OFFICIAL.match(m["url"]), name
        for key in ("network", "body", "fuels", "transmissions", "price", "airbags"):
            assert m.get(key) or key == "airbags" and m.get("conflicts"), (name, key)
        assert m["network"] in ("Arena", "NEXA")


def test_network_matches_the_arena_nexa_entry_and_prices_match_the_price_entries():
    nets = " ".join(e.answer for e in KB.entries if e.question.startswith("What is the difference between Arena"))
    arena, nexa = nets.split("Nexa, the premium network")
    for name, m in F.MODELS.items():
        assert (name in arena) == (m["network"] == "Arena"), name
        assert (name in nexa) == (m["network"] == "NEXA"), name
        entry = next(e for e in KB.entries if e.question == f"What is the starting price of the {name}?")
        want = re.sub(r"[^0-9.]", "", m["price"].split("(")[0].replace("about", ""))
        have = re.sub(r"[^0-9.]", "", entry.answer.split("ex-showroom")[0])
        assert want[:5] == have[:5] or want in have or want.replace(".", "") in have.replace(",", ""), (name, want, have)


def test_facts_contain_no_opinions_and_missing_fields_are_stated_as_not_stated():
    for name in F.MODELS:
        text = F.entry_answer(name)
        assert not OPINION.search(text.lower()), (name, OPINION.search(text.lower()).group(0))
    # Baleno: most fields are not on the page, so the sheet says so instead of guessing
    ans = F.entry_answer("Baleno")
    assert "Not stated on Maruti's official page" in ans and "boot space" in ans
    # conflicting page values are never presented as one number
    assert "conflicting" in F.entry_answer("Wagon R") and "355" in F.entry_answer("Wagon R")


def test_model_questions_find_the_named_models_sheet():
    def top(q):
        return [e.meta.get("models") for e in KB.search(q) if e.meta.get("category") == "specs"]
    assert top("What is the boot space of the Swift") == ["Swift"] or top("Swift boot space") == ["Swift"]
    assert top("Compare Swift and Baleno") == ["Swift", "Baleno"]
    assert top("colours of the e VITARA") == ["e VITARA"]
    assert top("How much ground clearance does the Jimny have") == ["Jimny"]
    assert top("grand vitara sunroof") == ["Grand Vitara"]
    assert KB.search("Swift price")[0].meta["category"] == "price"  # price questions keep their own rule


def test_grand_vitara_cng_and_dzire_rating_are_in_the_sheet():
    gv = F.entry_answer("Grand Vitara")
    assert "S-CNG" in gv and "210 mm" in gv and "265 to 373 litres" in gv
    assert "5-star Global NCAP" in F.entry_answer("Dzire") and "5-star Bharat NCAP" in F.entry_answer("e VITARA")
    hits = KB.search("which cars have cng")
    assert any("Grand Vitara" in e.answer and "CNG" in e.answer for e in hits)


def test_get_model_details_and_compare_tools(tmp_path):
    c = ctx(tmp_path)
    out = call(model_info.get_model_details, c, "grand vitara")
    assert out.startswith("MODEL_FACTS") and "NEXA" in out and "210 mm" in out and "dealer" in out
    assert call(model_info.get_model_details, c, "Tata Nexon").startswith("UNKNOWN_MODEL")
    cmp = call(model_info.compare_models, c, "Swift", "Baleno")
    assert cmp.startswith("COMPARISON") and "Arena" in cmp and "NEXA" in cmp and "Do NOT rank the cars" in cmp
    assert "not stated on Maruti's official page" in cmp  # unknowns are named, not filled
    assert call(model_info.compare_models, c, "Swift", "Swift").startswith("UNKNOWN_MODEL")
    # what a tool said can be repeated by Riya; an unsourced claim about the same car cannot
    g = Grounding(cmp, "", "compare Swift and Baleno", last_user="compare Swift and Baleno")
    assert check("The Swift is sold through Arena and the Baleno through NEXA.", g) is None
    assert check("The Swift is better than the Baleno.", g)


def test_unknown_is_not_no(tmp_path):
    """The Swift page does not list a sunroof: the sheet says 'not stated', never 'no'."""
    c = ctx(tmp_path)
    out = call(model_info.get_model_details, c, "Swift")
    assert "Not stated on Maruti's official page" in out and "sunroof" in out.lower()
    assert "no sunroof" not in out.lower()


def test_test_drive_confirms_model_at_centre_and_tells_the_network(tmp_path, monkeypatch):
    c = ctx(tmp_path)
    d = slots.open_dates()[0].isoformat()
    ok = call(test_drive.check_test_drive_slots, c, "Delhi", d, "Saket", "", "Invicto")
    assert ok.startswith("SLOTS") and "NEXA" in ok and "demo car" in ok
    monkeypatch.setitem(slots.UNAVAILABLE_AT, ("Delhi", "Saket"), {"Invicto"})
    no = call(test_drive.check_test_drive_slots, c, "Delhi", d, "Saket", "", "Invicto")
    assert no.startswith("MODEL_NOT_AT_CENTRE") and "Okhla" in no and "Saket" not in no.split("Centres in Delhi")[-1]
    bad = call(test_drive.prepare_test_drive, c, "Invicto", "Delhi", d, "11:00", "Kabir", "9811122233", "Saket")
    assert bad.startswith("INVALID") and "Okhla" in bad
    fine = call(test_drive.prepare_test_drive, c, "Invicto", "Delhi", d, "11:00", "Kabir", "9811122233", "Okhla")
    assert fine.startswith("READ_BACK") and "(NEXA)" in fine
    assert c.userdata.pending["details"] == "NEXA showroom"


def test_swift_is_an_arena_car_in_the_read_back(tmp_path):
    c = ctx(tmp_path)
    d = slots.open_dates()[0].isoformat()
    out = call(test_drive.prepare_test_drive, c, "Swift", "Pune", d, "12:00", "Asha", "9876543210")
    assert "Swift (Arena)" in out


def test_warm_up_rooms_are_recognised_from_the_job_not_the_unjoined_room():
    from agent.main import is_warm_room
    assert is_warm_room("warm-ab12cd34") and not is_warm_room("call-ab12cd34") and not is_warm_room("")
