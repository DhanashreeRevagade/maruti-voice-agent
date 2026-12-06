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
    assert "Not stated on Maruti's official page" in ans and "ground clearance" in ans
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
    """A fact missing from page and brochure is 'not stated', never 'no'; a feature missing from the
    brochure's full feature table is said exactly that way."""
    c = ctx(tmp_path)
    out = call(model_info.get_model_details, c, "Eeco")
    assert "Not stated on Maruti's official page" in out and "touchscreen" in out.lower()
    out = call(model_info.get_model_details, c, "Swift")
    assert "sunroof: not in the official brochure's feature list" in out.lower()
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
    assert fine.startswith("READ_BACK") and "NEXA showroom" in fine
    assert c.userdata.pending["details"] == "NEXA showroom"


def test_swift_is_an_arena_car_in_the_read_back(tmp_path):
    c = ctx(tmp_path)
    d = slots.open_dates()[0].isoformat()
    out = call(test_drive.prepare_test_drive, c, "Swift", "Pune", d, "12:00", "Asha", "9876543210")
    assert "Arena showroom" in out


def test_warm_up_rooms_are_recognised_from_the_job_not_the_unjoined_room():
    from agent.main import is_warm_room
    assert is_warm_room("warm-ab12cd34") and not is_warm_room("call-ab12cd34") and not is_warm_room("")


# ---- brief, menu, feature groups, variants, and "retrieved info is always spoken" ----
import asyncio  # noqa: E402

from agent.knowledge import model_details as D  # noqa: E402


def test_every_model_has_detail_facts_and_no_opinion_words():
    assert set(D.DETAILS) == set(F.MODELS)
    for name, d in D.DETAILS.items():
        assert d["highlights"] and d["engine"] and d["price_range"], name
        text = " ".join(d["highlights"] + d["interior"] + d["safety"] + [d["engine"]])
        assert not OPINION.search(text), (name, OPINION.search(text))


def test_overview_is_a_short_brief_then_a_menu_and_full_facts_on_screen(tmp_path):
    c = ctx(tmp_path)
    out = call(model_info.get_model_details, c, "Invicto")
    assert out.startswith("MODEL_FACTS") and "SAY NOW" in out
    b = c.userdata.brief
    assert "premium mpv" in b.lower() and "NEXA" in b and "Rs 25.27 lakh" in b and "Highlight features" in b
    assert len(b) < 600  # short enough to say aloud
    assert "colours" in out and "dealer" in out and "waiting period" in out
    assert c.userdata.cards_turn == c.userdata.user_turns  # the card was shown this turn


def test_topics_give_the_group_and_unknown_stays_unknown(tmp_path):
    c = ctx(tmp_path)
    assert "Clarion" in call(model_info.get_model_details, c, "Grand Vitara", "interior")
    assert "Hill Descent" in call(model_info.get_model_details, c, "Grand Vitara", "safety")
    colours = call(model_info.get_model_details, c, "Invicto", "colours")
    assert "Stellar Bronze" in colours
    dz = call(model_info.get_model_details, c, "Dzire", "colours")  # page lists no colour names
    assert "does not state" in dz and "dealer" in dz


def test_comparison_includes_price_range_engine_and_highlights():
    labels = [r[0] for r in F.comparison("Swift", "Grand Vitara")]
    assert {"Price range", "Engine", "Highlight features"} <= set(labels)


def test_variant_comparison_uses_only_verified_rows_and_falls_back_to_the_dealer(tmp_path):
    c = ctx(tmp_path)
    ok = call(model_info.compare_variants, c, "Swift", "LXi", "ZXi")
    assert ok.startswith("VARIANT_COMPARISON") and "Rs 1,78,000 more" in ok and "Do NOT rank" in ok
    assert "automatic AC" in ok  # what the higher variant adds, from the brochure and price page
    top = call(model_info.compare_variants, c, "Swift", "base", "top")
    assert top.startswith("VARIANT_COMPARISON") and "LXi MT" in top and "ZXi+ AMT" in top
    assert call(model_info.compare_variants, c, "Dzire", "ZXi", "ZXi plus").count("Rs 68,600 more") == 1
    miss = call(model_info.compare_variants, c, "e VITARA", "base", "top")  # no variant prices published
    assert miss.startswith("VARIANT_DATA_MISSING") and "dealer" in miss
    assert call(model_info.compare_variants, c, "Swift", "Platinum", "ZXi").startswith("VARIANT_DATA_MISSING")
    assert call(model_info.compare_variants, c, "Tata Nexon", "a", "b").startswith("UNKNOWN_MODEL")


def test_variant_summary_is_short_and_explains_price_steps(tmp_path):
    from agent.knowledge import variants as VR

    assert set(VR.V) == set(F.MODELS)
    for m in F.MODELS:
        s = VR.summary(m)
        assert s and len(s) < 520, (m, len(s))
        assert not OPINION.search(s), (m, s)
    sw = VR.summary("Swift")
    assert "15 variants" in sw and "Rs 5.84 lakh" in sw and "Rs 8.96 lakh" in sw
    assert "automatic costs about Rs 45,000 more" in sw and "CNG adds about" in sw
    assert "does not list the feature differences" in VR.summary("Ertiga")
    c = ctx(tmp_path)
    out = call(model_info.get_model_details, c, "Swift", "variants")
    assert out.startswith("VARIANTS") and "Do NOT read" in out and "ZXi+ AMT" in out
    assert c.userdata.brief.startswith("The Swift has 15 variants")


def test_spare_parts_and_demo_rule_entries_are_safe():
    sp = KB.search("Are genuine spare parts available?")[0]
    assert "service centre" in sp.answer and "stock" in sp.answer and sp.meta["type"] == "official"
    assert "stock of a particular part" in sp.answer  # no stock claim
    demo = next(e for e in KB.entries if e.question.startswith("Is the car I want available for a test drive"))
    assert demo.meta["type"] == "demo" and "dealer confirms" in demo.answer


class _Item(types.SimpleNamespace):
    pass


async def _run(chunks, st, tool_out="MODEL_FACTS (status: success). x"):
    from agent.main import MarutiAgent

    async def stream():
        for ch in chunks:
            yield ch

    items = [_Item(type="message", role="user", text_content="tell me about the Invicto"),
             _Item(type="function_call_output", output=tool_out)]
    me = types.SimpleNamespace(instructions="")
    out = []
    async for x in MarutiAgent._checked(me, stream(), types.SimpleNamespace(items=items), st):
        out.append(x)
    return "".join(out)


def _state(tmp_path):
    s = ctx(tmp_path).userdata
    s.user_turns, s.cards_turn, s.on_guard = 1, 1, None
    s.reply_lang = "en"
    s.brief = "The Invicto is a premium MPV sold through NEXA. Highlight features: ventilated seats."
    return s


def test_retrieved_info_is_never_left_unspoken(tmp_path):
    st = _state(tmp_path)
    st.reply_lang = "en"
    spoken = asyncio.run(_run([], st))  # model said nothing after the tool result
    assert "premium MPV" in spoken and "NEXA" in spoken
    st.reply_lang = "hi"
    assert "स्क्रीन" in asyncio.run(_run([], st))
    st.reply_lang = "mr"
    assert "स्क्रीन" in asyncio.run(_run([], st))


def test_blocked_sentence_after_retrieval_points_to_the_screen_not_to_no_info(tmp_path):
    st = _state(tmp_path)
    st.brief = ""
    spoken = asyncio.run(_run(["The Invicto is the best family car in India. "], st))
    assert "on your screen" in spoken and "don't have verified" not in spoken
    st.cards_turn = -1  # no card this turn: the plain fallback applies
    assert "don't have verified" in asyncio.run(_run(["The Invicto is the best family car in India. "], st))


def test_new_car_visit_request_is_not_answered_from_the_faq_first(tmp_path):
    """Regression: 'new Grand Vitara hybrid ... visit the showroom' was forced to search_faq (the word
    'hybrid') and never reached the booking."""
    from agent.guards import forced_tool

    st = ctx(tmp_path).userdata
    for text in ("I want to buy a new Grand Vitara hybrid in Bengaluru, I'd like to visit the showroom on 2026-12-07 at 11.",
                 "मुझे Ertiga लेनी है, loan चाहिए और पुरानी Alto exchange करनी है, Mumbai में",
                 "I want a callback about the new Swift CNG"):
        st.forced_at_turn = -5
        assert forced_tool(st, text) is None, text
    st.forced_at_turn = -5
    assert forced_tool(st, "Does the Grand Vitara hybrid have a sunroof?") == "search_faq"


def test_null_centre_means_the_first_centre(tmp_path):
    c = ctx(tmp_path)
    d = slots.open_dates()[0].isoformat()
    out = call(test_drive.check_test_drive_slots, c, "Mumbai", d, "null", "")
    assert not out.startswith("INVALID_CENTRE")


def test_model_questions_are_routed_to_the_model_tools(tmp_path):
    from agent.guards import forced_tool

    st = ctx(tmp_path).userdata
    cases = [("Compare the Swift and the Grand Vitara", "compare_models"),
             ("Swift ani Brezza ची तुलना करा", "compare_models"),
             ("Tell me about the Victoris", "get_model_details"),
             ("मुझे Invicto के बारे में बताइए", "get_model_details"),
             ("What is the price of the Baleno?", "search_faq"),
             ("Does the Dzire have a sunroof?", "search_faq"),
             ("How many variants does the Dzire have?", "get_model_details"),
             ("Swift के base और top variant में क्या फर्क है?", "compare_variants"),
             ("difference between Swift VXi and ZXi variant", "compare_variants"),
             ("Which car should I buy under 8 lakh for city driving?", "search_faq"),
             ("मेरे लिए कौन सी गाड़ी अच्छी रहेगी, 7 सीटर चाहिए", "search_faq"),
             ("Which car should I buy for bad village roads?", "search_faq"),
             ("Which car should I buy?", None),
             ("Should I go to NEXA or Arena?", "search_faq")]
    for text, want in cases:
        st.forced_at_turn = -5
        assert forced_tool(st, text) == want, text


def test_suggest_models_matches_needs_from_facts_only(tmp_path):
    c = ctx(tmp_path)
    seven = call(model_info.suggest_models, c, 0, 7)
    assert seven.startswith("MATCHES") and "Ertiga" in seven and "Invicto" in seven and "Swift" not in seven
    cng = call(model_info.suggest_models, c, 8, 0, "cng")
    assert cng.startswith("MATCHES") and "Jimny" not in cng and "e VITARA" not in cng
    for line in cng.split("\n")[1:4]:
        lakh = float(line.split("from Rs ")[1].split(" lakh")[0])
        assert lakh <= 8.0, line
    ev = call(model_info.suggest_models, c, 0, 0, "electric", "", False, "city", 20)
    assert "e VITARA" in ev and "General car knowledge" in ev and "lowest running cost" in ev
    assert "best" not in ev.lower().replace("do not call any model the best", "")
    assert call(model_info.suggest_models, c, 3, 7).startswith("NO_MATCH")
    auto = call(model_info.suggest_models, c, 6, 0, "", "", True)
    assert "MATCHES" in auto and "Eeco" not in auto
    rough = call(model_info.suggest_models, c, 0, 0, "", "suv", False, "rough roads")
    assert "210 mm" in rough


def test_arena_nexa_and_fuel_advice_entries():
    nx = KB.search("Should I buy from NEXA or Arena? why is NEXA more expensive")[0]
    assert "different models" in nx.answer and "relationship manager" in nx.answer and nx.meta["type"] == "official"
    fuel = next(e for e in KB.entries if e.question.startswith("Which fuel is right for me"))
    assert fuel.meta["type"] == "general" and "e VITARA" in fuel.answer


def test_a_blocked_read_back_is_replaced_by_the_exact_read_back(tmp_path):
    """A read-back with a misheard phone number is blocked; Riya then says the verified read-back."""
    c = ctx(tmp_path)
    d = slots.open_dates()[0].isoformat()
    call(test_drive.prepare_test_drive, c, "Invicto", "Delhi", d, "11:00", "Kabir", "9811122233", "Saket")
    st = c.userdata
    st.on_guard, st.reply_lang = None, "en"
    st.cards_turn = st.user_turns
    rb = "READ_BACK (status: success). Details: " + st.brief
    spoken = asyncio.run(_run(["Kabir, the Invicto test drive at NEXA Saket is ready for mobile 98112 2233. "], st, rb))
    assert "NEXA showroom" in spoken and "Shall I book it?" in spoken and "98112" not in spoken


def test_nexa_or_arena_question_finds_the_networks_entry_even_with_prices():
    top = KB.search("Why should I go to NEXA instead of Arena if prices are similar")[0]
    assert top.question.startswith("Should I buy from NEXA or Arena")


def test_variants_follow_up_uses_the_model_in_the_conversation_and_cross_model_variant_compare(tmp_path):
    from agent.guards import forced_tool

    c = ctx(tmp_path)
    call(model_info.get_model_details, c, "Invicto")
    st = c.userdata
    st.forced_at_turn = -5
    assert forced_tool(st, "Yes, I would like to know about variants.") == "get_model_details"
    out = call(model_info.compare_variants, c, "Baleno", "Alpha (O) AGS", "ZXi AMT", "Swift")
    assert out.startswith("VARIANT_COMPARISON") and "Baleno Alpha (O) AGS" in out and "Swift ZXi AMT" in out
    assert "Rs 1,92,100 more" in out
    v = KB.search("What are the variants and prices of the Invicto?")[0]
    assert v.question == "What variants does the Invicto come in?" and "Rs 25.27 lakh" in v.answer and "Alpha Plus" in v.answer


def test_trim_features_from_review_sites_are_labelled(tmp_path):
    """What a higher trim adds comes from a named review site and is labelled as such."""
    from agent.knowledge import trims as TR
    c = ctx(tmp_path)
    out = call(model_info.compare_variants, c, "Swift", "VXi", "ZXi+")
    assert "as listed by CarDekho" in out and "cruise control" in out and "9-inch touchscreen" in out
    assert TR.trim_of("Grand Vitara", "Alpha+ (O) Strong Hybrid") == "Alpha+ (O)"
    assert TR.trim_of("Baleno", "Alpha (O) AGS") == "Alpha (O)" and TR.trim_of("Baleno", "Alpha AGS") == "Alpha"
    more, _ = TR.difference("Baleno", "Alpha", "Alpha (O)")
    assert any("ADAS" in x for x in more)
    out = call(model_info.get_model_details, c, "Dzire", "variants")
    assert "as listed by Autocar India" in out and "single-pane sunroof" in out


def test_brochure_facts_and_sources():
    assert F.MODELS["Swift"]["boot"] == "265 litres" and "Bharat NCAP" in F.MODELS["Dzire"]["ncap"]
    assert "49 kWh (Delta" in F.MODELS["e VITARA"]["tank"] and "2700 mm" in F.MODELS["e VITARA"]["size"]
    assert "brochure https://" in F.sources("Baleno") and "press-releases" in F.sources("Brezza")


def test_suggest_models_reads_text_arguments(tmp_path):
    """A real call sent automatic="null" and budget "20" as text; that must not break the tool."""
    c = ctx(tmp_path)
    out = call(model_info.suggest_models, c, "20", "5", "petrol", "mpv", "null", "both", "0")
    assert out.startswith(("MATCHES", "NO_MATCH")) and "Error" not in out
    assert call(model_info.suggest_models, c, "20 lakh", "", "", "", "false").startswith("MATCHES")
