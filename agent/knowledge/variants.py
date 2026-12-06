"""Every variant of every model with its ex-showroom price and the highlights Maruti's own price page
shows for it. Read from marutisuzuki.com/arena/<model>/price and nexaexperience.com/<model>/price on
6 Dec 2026. Prices are ex-showroom "starting at" figures; the on-road price is higher and the dealer
confirms it. The e VITARA price page lists no variant prices, so it has names only.

What Riya says aloud is built from this file (`summary()`): how many variants, the price span, what
the price steps come from (automatic, CNG or hybrid cost more, measured from these prices) and what
the top variants add. She never reads the list. The full table goes to the side panel.
"""

from __future__ import annotations

import re
from statistics import median

P, CNG, SH, HY, EV, FFV = "Petrol", "S-CNG", "Petrol Smart Hybrid", "Strong Hybrid", "Electric", "Flex fuel"
SOURCE = {"Arena": "https://www.marutisuzuki.com/arena/{slug}/price", "NEXA": "https://www.nexaexperience.com/{slug}/price"}

# model -> list of (variant, fuel, transmission, price in rupees, highlights shown on the price page)
V: dict[str, list[tuple]] = {
    "S-Presso": [
        ("Std (O) MT", P, "MT", 349900, "dual airbags, ABS with EBD, ESP"),
        ("LXi (O) MT", P, "MT", 387400, "dual airbags, ABS with EBD, ESP"),
        ("VXi (O) MT", P, "MT", 437400, "full wheel covers, SmartPlay dock"),
        ("LXi (O) CNG", CNG, "MT", 469400, "dual airbags, ABS with EBD, ESP"),
        ("VXi (O) AGS", P, "AT", 482400, "full wheel covers, Hill Hold Assist"),
        ("VXi+ (O) MT", P, "MT", 487400, "electrically adjustable mirrors, SmartPlay Studio 17.78 cm touchscreen"),
        ("VXi (O) CNG", CNG, "MT", 519400, "full wheel covers, SmartPlay dock"),
        ("VXi+ (O) AGS", P, "AT", 532400, "electrically adjustable mirrors, SmartPlay Studio 17.78 cm touchscreen")],
    "Alto K10": [
        ("Std (O)", P, "MT", 369900, "6 airbags, reverse parking sensors, ABS with EBD"),
        ("LXi (O) MT", P, "MT", 399900, "ABS with EBD"),
        ("VXi (O) MT", P, "MT", 452400, "SmartPlay dock"),
        ("LXi (O) CNG", CNG, "MT", 484400, "ABS with EBD"),
        ("VXi (O) AGS", P, "AT", 497400, "ABS with EBD"),
        ("VXi+ (O) MT", P, "MT", 499900, "17.78 cm SmartPlay Studio"),
        ("VXi (O) CNG", CNG, "MT", 534400, "ABS with EBD"),
        ("VXi+ (O) AGS", P, "AT", 544900, "17.78 cm SmartPlay Studio")],
    "Celerio": [
        ("LXi MT", P, "MT", 469900, "ABS with EBD"),
        ("VXi MT", P, "MT", 518400, "ABS with EBD"),
        ("VXi AGS", P, "AT", 563400, "Hill Hold Assist"),
        ("ZXi MT", P, "MT", 573400, "SmartPlay dock (USB, FM, AUX, Bluetooth)"),
        ("VXi CNG", CNG, "MT", 597900, "ABS with EBD"),
        ("ZXi AGS", P, "AT", 618400, "SmartPlay dock (USB, FM, AUX, Bluetooth)"),
        ("ZXi+ MT", P, "MT", 630400, "ABS with EBD"),
        ("ZXi+ AGS", P, "AT", 675400, "Hill Hold Assist")],
    "Wagon R": [
        ("LXi MT", P, "MT", 498900, "6 airbags, ESP, idle start-stop"),
        ("VXi MT", P, "MT", 556900, "remote keyless entry"),
        ("LXi CNG", CNG, "MT", 598900, "ESP, dual-tone interiors"),
        ("VXi AGS", P, "AT", 599400, "Hill Hold Assist"),
        ("ZXi MT", P, "MT", 599900, "SmartPlay dock"),
        ("ZXi AGS", P, "AT", 645900, "Hill Hold Assist"),
        ("VXi CNG", CNG, "MT", 654400, "remote keyless entry, ESP"),
        ("ZXi+ MT", P, "MT", 654900, "17.78 cm SmartPlay Studio"),
        ("ZXi+ AGS", P, "AT", 699900, "17.78 cm SmartPlay Studio, Hill Hold Assist"),
        ("ZXi+ MT FFV (Bioflex)", FFV, "MT", 723900, "17.78 cm SmartPlay Studio, ESP")],
    "Eeco": [
        ("5 Seater Standard", P, "MT", 530900, "digital speedometer, 6 airbags"),
        ("6 Seater Standard", P, "MT", 557400, "6 seats, 6 airbags"),
        ("5 Seater AC", P, "MT", 563800, "air conditioner, 6 airbags"),
        ("Ambulance Shell", P, "MT", 647100, "3+1 patient seating, space for first aid kit"),
        ("5 Seater AC CNG", CNG, "MT", 648300, "air conditioner, 26.78 km per kg"),
        ("Ambulance", P, "MT", 811500, "3+1 patient seating, oxygen cylinder clamp")],
    "Swift": [
        ("LXi MT", P, "MT", 583900, "keyless entry, 6 airbags"),
        ("VXi MT", P, "MT", 667900, "SmartPlay Pro 17.78 cm touchscreen, Hill Hold Assist"),
        ("VXi (O) MT", P, "MT", 693900, "SmartPlay Pro 17.78 cm touchscreen"),
        ("VXi AMT", P, "AT", 712900, "SmartPlay Pro 17.78 cm touchscreen"),
        ("VXi (O) AMT", P, "AT", 738900, "SmartPlay Pro 17.78 cm touchscreen"),
        ("VXi CNG", CNG, "MT", 757400, "SmartPlay Pro 17.78 cm touchscreen"),
        ("ZXi MT", P, "MT", 761900, "automatic AC, LED projector and auto headlamps (brochure)"),
        ("VXi (O) CNG", CNG, "MT", 783400, "SmartPlay Pro 17.78 cm touchscreen"),
        ("VXi CNG AGS", CNG, "AT", 802400, "SmartPlay Pro 17.78 cm touchscreen"),
        ("ZXi AMT", P, "AT", 806900, "automatic AC, LED projector and auto headlamps (brochure)"),
        ("VXi (O) CNG AGS", CNG, "AT", 828400, "SmartPlay Pro 17.78 cm touchscreen"),
        ("ZXi+ MT", P, "MT", 843900, "automatic AC, LED projector and auto headlamps, dual-tone colour option"),
        ("ZXi CNG", CNG, "MT", 851400, "automatic AC (brochure)"),
        ("ZXi+ AMT", P, "AT", 888900, "automatic AC, LED projector and auto headlamps, dual-tone colour option"),
        ("ZXi CNG AGS", CNG, "AT", 896400, "automatic AC (brochure)")],
    "Dzire": [
        ("LXi MT", P, "MT", 633600, "6 airbags, ABS with EBD and Brake Assist, dual-tone interiors"),
        ("VXi MT", P, "MT", 730100, "6 airbags, dual-tone interiors"),
        ("VXi AMT", P, "AT", 775100, "Hill Hold Assist"),
        ("VXi CNG", CNG, "MT", 821100, "6 airbags, dual-tone interiors"),
        ("ZXi MT", P, "MT", 830700, "LED headlamps, alloy wheels, push start with smart key"),
        ("VXi CNG AGS", CNG, "AT", 863100, "6 airbags, dual-tone interiors"),
        ("ZXi AMT", P, "AT", 875700, "LED headlamps, alloy wheels, push start with smart key"),
        ("ZXi+ MT", P, "MT", 899300, "360 view HD camera, cruise control, electric sunroof"),
        ("ZXi CNG", CNG, "MT", 921700, "LED headlamps, alloy wheels, push start with smart key"),
        ("ZXi+ AMT", P, "AT", 944300, "360 view HD camera, cruise control, electric sunroof"),
        ("ZXi CNG AGS", CNG, "AT", 963700, "LED headlamps, alloy wheels, push start with smart key")],
    "Brezza": [
        ("VXI AT", P, "AT", 1060900, "SmartPlay Pro with ARKAMYS tuning, 4 speakers, steering-mounted controls"),
        ("ZXI AT", P, "AT", 1205500, "electric sunroof, wireless charger, projector LED headlamps"),
        ("ZXI+ AT", P, "AT", 1375500, "front ventilated seats, SmartPlay Pro X, 360 degree camera")],
    "Ertiga": [
        ("LXi MT", SH, "MT", 895000, "ABS with EBD and Brake Assist, Hill Hold"),
        ("VXi MT", SH, "MT", 998800, "dual-tone interiors"),
        ("VXi CNG", CNG, "MT", 1097300, "dual-tone interiors"),
        ("ZXi MT", SH, "MT", 1106500, "dual-tone interiors"),
        ("VXi AT", SH, "AT", 1133800, "dual-tone interiors"),
        ("ZXi+ MT", SH, "MT", 1184100, "dual-tone interiors"),
        ("ZXi CNG", CNG, "MT", 1205000, "dual-tone interiors"),
        ("ZXi AT", SH, "AT", 1241500, "dual-tone interiors"),
        ("ZXi+ AT", SH, "AT", 1319100, "dual-tone interiors")],
    "Victoris": [
        ("LXI MT", P, "MT", 1059900, "7 inch SmartPlay Pro touchscreen, 6 airbags, push start"),
        ("LXI CNG MT", CNG, "MT", 1164900, "6 airbags, push start"),
        ("VXI MT", P, "MT", 1179900, "Suzuki Connect, TPMS, connected tail lamp"),
        ("VXI CNG MT", CNG, "MT", 1284900, "Suzuki Connect, TPMS"),
        ("VXI AT", P, "AT", 1340900, "Suzuki Connect, TPMS"),
        ("ZXI MT", P, "MT", 1377300, "LED projector headlamps, 10.25 inch digital cluster, powered tailgate with gesture control"),
        ("ZXI (O) MT", P, "MT", 1384400, "panoramic sunroof, powered tailgate"),
        ("ZXI CNG MT", CNG, "MT", 1482300, "Suzuki Connect, TPMS"),
        ("ZXI AT", P, "AT", 1533300, "LED projector headlamps, 10.25 inch digital cluster, powered tailgate"),
        ("ZXI (O) AT", P, "AT", 1540400, "panoramic sunroof, powered tailgate"),
        ("ZXI+ MT", P, "MT", 1554300, "SmartPlay Pro X, 8-speaker Infinity sound"),
        ("ZXI+ (O) MT", P, "MT", 1563400, "8-speaker Infinity sound, 64-colour ambient light"),
        ("VXI Strong Hybrid", HY, "AT", 1642900, "Suzuki Connect, TPMS"),
        ("ZXI+ AT (ADAS)", P, "AT", 1749300, "8-speaker Infinity sound, 64-colour ambient light, Level 2 ADAS"),
        ("ZXI+ (O) AT (ADAS)", P, "AT", 1758400, "Level 2 ADAS, panoramic sunroof, 8-speaker Infinity sound"),
        ("ZXI Strong Hybrid", HY, "AT", 1800300, "LED projector headlamps, 10.25 inch digital cluster, powered tailgate"),
        ("ZXI (O) Strong Hybrid", HY, "AT", 1859300, "panoramic sunroof, powered tailgate"),
        ("ZXI+ AT AllGrip", P, "AT", 1884300, "8-speaker Infinity sound, 64-colour ambient light"),
        ("ZXI+ (O) AT AllGrip", P, "AT", 1942300, "Level 2 ADAS, panoramic sunroof, AllGrip"),
        ("ZXI+ Strong Hybrid", HY, "AT", 1967300, "8-speaker Infinity sound, 64-colour ambient light"),
        ("ZXI+ (O) Strong Hybrid", HY, "AT", 1998900, "8-speaker Infinity sound, panoramic sunroof")],
    "Baleno": [
        ("Sigma MT", P, "MT", 598900, "halogen projector headlamps, reverse parking sensors, 6 airbags"),
        ("Delta MT", P, "MT", 699900, "steering-mounted audio controls, electric folding mirrors"),
        ("Delta AGS", P, "AT", 749900, "steering-mounted audio controls, electric folding mirrors"),
        ("Delta CNG", CNG, "MT", 792400, "steering-mounted audio controls, 60:40 split rear seat"),
        ("Zeta MT", P, "MT", 799900, "TPMS, wireless charger, SmartPlay Pro+"),
        ("Delta CNG AGS", CNG, "AT", 842400, "SmartPlay Pro, reverse parking sensors"),
        ("Zeta AGS", P, "AT", 849900, "TPMS, wireless charger, SmartPlay Pro+"),
        ("Zeta CNG MT", CNG, "MT", 892400, "TPMS, wireless charger, SmartPlay Pro+"),
        ("Alpha MT", P, "MT", 909900, "ventilated seats, wireless charger, Clarion sound system"),
        ("Zeta CNG AGS", CNG, "AT", 942400, "SmartPlay Pro+, LED projector headlamps"),
        ("Alpha (O) MT", P, "MT", 949900, "Level 2 ADAS, ventilated seats"),
        ("Alpha AGS", P, "AT", 959900, "ventilated seats, Clarion sound system"),
        ("Alpha (O) AGS", P, "AT", 999000, "Level 2 ADAS, ventilated seats")],
    "Fronx": [
        ("Sigma MT", P, "MT", 694900, "halogen projector headlamps, Hill Hold Assist, 6 airbags"),
        ("Delta MT", P, "MT", 779900, "17.78 cm SmartPlay Pro"),
        ("Sigma CNG", CNG, "MT", 798900, "Hill Hold Assist, 6 airbags"),
        ("Delta Plus", P, "MT", 819500, "LED multi-reflector headlamps"),
        ("Delta AGS", P, "AT", 829900, "17.78 cm SmartPlay Pro"),
        ("Delta Plus AGS", P, "AT", 869500, "LED multi-reflector headlamps"),
        ("Delta CNG", CNG, "MT", 878900, "17.78 cm SmartPlay Pro"),
        ("Delta Plus DiTC", SH, "MT", 901900, "LED multi-reflector headlamps"),
        ("Zeta MT", SH, "MT", 980900, "LED multi-reflector headlamps, 17.78 cm SmartPlay Pro"),
        ("Alpha MT Dual Tone", SH, "MT", 1079900, "22.86 cm SmartPlay Pro+"),
        ("Zeta AT", SH, "AT", 1108900, "17.78 cm SmartPlay Pro"),
        ("Alpha AT Dual Tone", SH, "AT", 1207900, "22.86 cm SmartPlay Pro+")],
    "Grand Vitara": [
        ("Sigma MT", P, "MT", 1076500, "6 airbags, rear parking sensors, Hill Hold Assist"),
        ("Delta MT", P, "MT", 1214700, "SmartPlay Pro, Suzuki Connect, TPMS"),
        ("Delta MT CNG", CNG, "MT", 1304700, "SmartPlay Pro, Suzuki Connect, TPMS"),
        ("Delta AT", P, "AT", 1349700, "Electronic Parking Brake, paddle shifters, TPMS"),
        ("Zeta MT", P, "MT", 1400400, "auto headlamps, air purifier, front ventilated seats"),
        ("Zeta (O) MT", P, "MT", 1404500, "auto headlamps, air purifier, front ventilated seats"),
        ("Zeta MT CNG", CNG, "MT", 1480400, "air purifier, front ventilated seats"),
        ("Zeta AT", P, "AT", 1535400, "Electronic Parking Brake, front ventilated seats"),
        ("Zeta (O) AT", P, "AT", 1544500, "Electronic Parking Brake, front ventilated seats"),
        ("Alpha MT", P, "MT", 1550100, "8-way powered driver seat, leatherette seats, 17 inch alloys"),
        ("Alpha (O) MT", P, "MT", 1554100, "8-way powered driver seat, leatherette seats"),
        ("Delta+ Strong Hybrid", HY, "AT", 1668300, "EV mode, air purifier, front ventilated seats"),
        ("Alpha AT", P, "AT", 1685100, "8-way powered driver seat, Electronic Parking Brake"),
        ("Alpha (O) AT", P, "AT", 1689100, "8-way powered driver seat, Electronic Parking Brake"),
        ("Zeta+ Strong Hybrid", HY, "AT", 1812000, "EV mode, front ventilated seats"),
        ("Alpha AllGrip", P, "AT", 1820100, "AllGrip 4x4, drive mode selector, 8-way powered driver seat"),
        ("Zeta+ (O) Strong Hybrid", HY, "AT", 1870700, "EV mode, front ventilated seats"),
        ("Alpha (O) AllGrip", P, "AT", 1878000, "AllGrip 4x4, drive mode selector"),
        ("Alpha+ Strong Hybrid", HY, "AT", 1970600, "Head Up Display, 8-way powered driver seat"),
        ("Alpha+ (O) Strong Hybrid", HY, "AT", 1977400, "Head Up Display, 8-way powered driver seat")],
    "XL6": [
        ("Zeta MT", SH, "MT", 1167300, "cruise control, 17.78 cm SmartPlay, ESP with Hill Hold"),
        ("Alpha MT", SH, "MT", 1263800, "360 view camera, cruise control"),
        ("Zeta CNG", CNG, "MT", 1265800, "cruise control, ESP with Hill Hold"),
        ("Zeta AT", SH, "AT", 1302300, "cruise control, 17.78 cm SmartPlay"),
        ("Alpha Plus MT Dual Tone", SH, "MT", 1337500, "360 view camera, cruise control"),
        ("Alpha AT", SH, "AT", 1398800, "360 view camera, cruise control"),
        ("Alpha Plus AT Dual Tone", SH, "AT", 1472500, "360 view camera, cruise control")],
    "Jimny": [
        ("Zeta PRO", P, "MT", 1269000, "rear view camera, 6 airbags, 17.78 cm touchscreen"),
        ("Alpha PRO Dual Tone", P, "MT", 1371100, "LED headlamp washers, cruise control, 22.86 cm touchscreen"),
        ("Zeta PRO AT", P, "AT", 1375000, "rear view camera, 17.78 cm touchscreen"),
        ("Alpha PRO AT Dual Tone", P, "AT", 1477100, "LED headlamp washers, cruise control, 22.86 cm touchscreen")],
    "Invicto": [
        ("Zeta Plus 7 seater", HY, "AT", 2527400, "2nd-row captain seats, roof AC vents for rows 2 and 3, drive modes"),
        ("Zeta Plus 8 seater", HY, "AT", 2562300, "2nd-row 60:40 bench, roof AC vents for rows 2 and 3, drive modes"),
        ("Alpha Plus 7 seater", HY, "AT", 2895500, "panoramic sunroof with ambient lights, 360 view camera, ventilated front seats")],
    # battery, range and power per variant from the official e VITARA web brochure (Sep 2026)
    "e VITARA": [("Delta", EV, "AT", 0, "49 kWh battery, 440 km certified range, 105.8 kW"),
                 ("Zeta", EV, "AT", 0, "61 kWh battery, 543 km certified range, 128 kW"),
                 ("Alpha", EV, "AT", 0, "61 kWh battery, 543 km certified range, 128 kW, sunroof with fixed glass")],
}

NOTES = {
    "Brezza": "The price page lists only three automatic variants from Rs 10.61 lakh, while the model page shows an introductory price from Rs 7.55 lakh, so the dealer confirms manual and CNG variant prices.",
    "e VITARA": "The price page names Delta, Zeta and Alpha but lists no variant prices (the model page gives Rs 16.19 lakh to Rs 20.21 lakh); it mentions an introductory battery-as-a-service offer, which the NEXA dealer explains.",
    "Eeco": "Passenger variants go up to Rs 6.48 lakh; the two ambulance variants cost more.",
    "Invicto": "The price page lists the top variant at Rs 28,95,500 while the header range goes to Rs 29.05 lakh.",
}


def rupees(n: int) -> str:
    """Indian grouping: 135000 -> 'Rs 1,35,000'."""
    s = str(int(n))
    head, tail = s[:-3], s[-3:]
    while len(head) > 2:
        tail = head[-2:] + "," + tail
        head = head[:-2]
    return "Rs " + (head + "," if head else "") + tail


def _regular(r) -> bool:
    return "Ambulance" not in r[0]


def lakh(rupees: int) -> str:
    return f"Rs {rupees / 100000:.2f} lakh"


def _trim(name: str) -> str:
    """The trim level of a variant, without fuel or gearbox: 'ZXi+ AMT' -> 'zxi+'."""
    n = name.lower()
    n = re.sub(r"\b(mt|amt|ags|at|cng|5mt|dual tone|strong hybrid|allgrip|ditc|ffv|\(bioflex\)|\(adas\)|2w|4w)\b", " ", n)
    n = n.replace("plus", "+")
    return re.sub(r"\s+", "", n)


def _premium(model: str, test) -> int | None:
    """Median extra price of a variant matching `test` over the same trim's petrol manual."""
    rows = V.get(model, [])
    base = {_trim(r[0]): r[3] for r in rows if r[2] == "MT" and r[1] in (P, SH) and r[3]}
    diffs = [r[3] - base[_trim(r[0])] for r in rows if test(r) and _trim(r[0]) in base and r[3]]
    return int(median(diffs)) if diffs else None


def price_steps(model: str) -> list[str]:
    """Why prices differ, measured from the official prices (no opinion)."""
    out = []
    at = _premium(model, lambda r: r[2] == "AT" and r[1] in (P, SH))
    cng = _premium(model, lambda r: r[1] == CNG and r[2] == "MT")
    if at:
        out.append(f"the automatic costs about {rupees(round(at, -3))} more than the same manual variant")
    if cng:
        out.append(f"CNG adds about {rupees(round(cng, -3))} over the same petrol variant")
    hy = [r[3] for r in V.get(model, []) if r[1] == HY]
    if hy and any(r[1] != HY for r in V[model]):
        out.append(f"strong hybrid variants start at {lakh(min(hy))}")
    return out


def summary(model: str) -> str:
    """The short spoken variant overview: count, span, fuels, why prices differ, what top variants add."""
    rows = V.get(model)
    if not rows:
        return ""
    priced = [r for r in rows if r[3] and _regular(r)]
    if not priced:
        return f"The {model} comes in {len(rows)} variants: {', '.join(r[0] for r in rows)}. " + NOTES.get(model, "")
    lo, hi = min(priced, key=lambda r: r[3]), max(priced, key=lambda r: r[3])
    fuels = sorted({r[1] for r in rows}, key=[P, SH, CNG, HY, FFV, EV].index)
    s = (f"The {model} has {len(rows)} variants, from {lakh(lo[3])} ex-showroom for the {lo[0]} to {lakh(hi[3])} for the "
         f"{hi[0]}, in {', '.join(fuels)}. ")
    steps = price_steps(model)
    if steps:
        s += "Price steps: " + "; ".join(steps) + ". "
    top = max((r for r in priced if r[1] in (P, SH, HY) and r[4]), key=lambda r: r[3], default=None)
    same = sum(1 for r in rows if top and r[4] == top[4])
    if top and same * 2 < len(rows):
        s += f"The top variants add {top[4]}. "
    else:
        s += "The price page does not list the feature differences between variants, so the dealer confirms them. "
    return s + NOTES.get(model, "")


def find(model: str, name: str) -> tuple | None:
    """A variant by name, or 'base' / 'top'. A bare trim ('ZXi') gives its lowest-priced variant."""
    rows = V.get(model) or []
    x = (name or "").lower().strip()
    if not rows or not x:
        return None
    priced = sorted([r for r in rows if r[3] and _regular(r)], key=lambda r: r[3]) or rows
    if x in ("base", "lowest", "entry", "low", "low end", "lowend", "cheapest", "bottom"):
        return priced[0]
    if x in ("top", "highest", "high", "high end", "highend", "top end", "fully loaded", "best"):
        main = [r for r in priced if r[1] in (P, SH, HY, EV)] or priced  # the top trim, not the dearest CNG combo
        return main[-1]
    flat = re.sub(r"[^a-z0-9+()]", "", x.replace("plus", "+"))
    for r in rows:
        if re.sub(r"[^a-z0-9+()]", "", r[0].lower().replace("plus", "+")) == flat:
            return r
    t = _trim(x)
    same = [r for r in sorted(rows, key=lambda r: r[3]) if _trim(r[0]) == t]
    return same[0] if same else None


def table(model: str) -> list[list[str]]:
    return [[r[0], r[1], "Automatic" if r[2] == "AT" else "Manual", lakh(r[3]) if r[3] else "not listed", r[4] or "-"]
            for r in V.get(model, [])]


def source(model: str, network: str, slug: str) -> str:
    return SOURCE[network].format(slug=slug)


def kb_entries() -> list[tuple[str, str, str, dict]]:
    """One knowledge-base entry per model: the short summary, then every variant with its price."""
    from .model_facts import MODELS

    out = []
    for m, rows in V.items():
        f = MODELS[m]
        listing = "; ".join(
            f"{r[0]} ({r[1]}, {'automatic' if r[2] == 'AT' else 'manual'}): {lakh(r[3]) if r[3] else 'price not listed'}"
            for r in rows)
        out.append((
            f"What variants does the {m} come in?",
            summary(m) + " All variants with ex-showroom prices: " + listing + ".",
            source(m, f["network"], f["url"].rstrip("/").split("/")[-1]) + " (fetched 6 Dec 2026)",
            {"category": "variants", "models": m, "type": "official", "verified": "2026-12-06", "status": "approved"}))
    return out
