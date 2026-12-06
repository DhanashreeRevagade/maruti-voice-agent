"""What each trim (LXi, VXi, ZXi ...) adds over the one below it, from trusted car-review sites.

Maruti's price pages show only two or three highlights per variant, so callers asking "what do I get
in the ZXi over the VXi" got no answer. These lists come from independent automotive publications
(Autocar India, CarDekho, ZigWheels, 91wheels, V3Cars, Cars24) and are ALWAYS labelled with the site
and the article date, so Riya says "as listed by Autocar India" and the dealer confirms. Rules:
  * Maruti's own figure wins: an item that contradicts the official page or brochure was left out
    (for example older articles listing fewer airbags; every model below now has 6 airbags or more as
    standard per its brochure or page).
  * A model with no current trustworthy breakdown is simply absent (S-Presso, Alto K10, Eeco).
  * `parent` says which trim a trim builds on, so branches like "ZXi (O) = ZXi + sunroof" work.
Collected 6 Dec 2026.
"""

from __future__ import annotations

# model -> dict(site, date, url, trims=[(trim, parent, [features it adds over parent])])
TRIMS: dict[str, dict] = {
    "Swift": dict(site="CarDekho", date="May 2024",
                  url="https://www.cardekho.com/india-car-news/this-is-what-each-variant-of-the-2024-maruti-swift-offers-32467.htm",
                  trims=[
        ("LXi", None, ["halogen projector headlights", "LED tail lights", "14-inch steel wheels", "manual AC", "keyless entry",
                       "power windows all round", "ESP", "Hill Hold Assist", "reverse parking sensors", "ISOFIX"]),
        ("VXi", "LXi", ["wheel covers", "body-coloured mirrors and door handles", "7-inch touchscreen",
                        "wireless Android Auto and Apple CarPlay", "4 speakers", "electrically adjustable mirrors", "day/night mirror"]),
        ("VXi (O)", "VXi", ["push-button start", "electrically folding mirrors", "Suzuki Connect"]),
        ("ZXi", "VXi (O)", ["LED projector headlights", "LED DRLs", "15-inch alloy wheels", "60:40 split rear seat", "2 tweeters",
                            "automatic climate control", "rear AC vents", "wireless phone charger", "driver seat height adjust",
                            "rear wiper and washer", "auto headlamps", "rear USB A and C ports"]),
        ("ZXi+", "ZXi", ["precision-cut alloy wheels", "LED fog lamps", "leather-wrapped steering", "coloured MID",
                         "9-inch touchscreen", "ARKAMYS sound", "cruise control", "auto-folding mirrors", "rear parking camera"]),
    ]),
    "Dzire": dict(site="Autocar India", date="Nov 2024",
                  url="https://www.autocarindia.com/auto-features/new-maruti-dzire-variant-wise-features-trims-and-prices-explained-433515",
                  trims=[
        ("LXi", None, ["projector halogen headlights", "LED tail lights", "14-inch steel wheels", "black and beige interior",
                       "all four power windows", "keyless entry", "manual AC", "6 airbags", "ESP", "Hill Hold Assist",
                       "reverse parking sensors", "rear defogger"]),
        ("VXi", "LXi", ["wheel covers", "electrically adjustable and folding mirrors", "7-inch touchscreen",
                        "wireless Android Auto and Apple CarPlay", "4 speakers", "steering-mounted controls", "driver seat height adjust",
                        "rear armrest with cupholders", "rear AC vents"]),
        ("ZXi", "VXi", ["auto LED headlights", "LED DRLs", "15-inch alloy wheels", "push-button start", "wireless phone charger",
                        "automatic AC", "6 speakers including 2 tweeters", "connected car tech", "reverse camera", "TPMS"]),
        ("ZXi+", "ZXi", ["dual-tone alloys", "LED fog lamps", "leatherette steering", "9-inch touchscreen", "ARKAMYS sound",
                         "single-pane sunroof", "coloured MID", "cruise control", "auto-folding mirrors", "360-degree camera"]),
    ]),
    "Baleno": dict(site="Autocar India", date="Oct 2026",
                   url="https://www.autocarindia.com/auto-features/2026-maruti-baleno-variants-and-features-explained-441020",
                   trims=[
        ("Sigma", None, ["6 airbags", "ESP with Hill Hold", "rear defogger", "keyless entry", "60:40 split rear seats",
                         "power windows all round", "15-inch wheels with covers", "halogen projector headlamps", "LED tail lights"]),
        ("Delta", "Sigma", ["TPMS", "rear AC vents", "rear fast-charging USB A and C", "steering-mounted audio controls",
                            "electrically folding mirrors", "7-inch touchscreen", "wireless Android Auto and Apple CarPlay", "4 speakers"]),
        ("Zeta", "Delta", ["rear camera", "Suzuki Connect", "rear wiper and washer", "telescopic steering", "driver seat height adjust",
                           "push-button start", "automatic climate control", "wireless charger", "9-inch touchscreen",
                           "6-speaker ARKAMYS sound", "auto LED projector headlights", "16-inch alloy wheels", "LED DRLs"]),
        ("Alpha", "Zeta", ["360-degree camera", "head-up display", "cruise control", "auto-dimming mirror", "auto-folding mirrors",
                           "Clarion sound system", "leather-wrapped steering", "front ventilated seats", "semi-leatherette seats",
                           "precision-cut alloy wheels"]),
        ("Alpha (O)", "Alpha", ["Level 2 ADAS: adaptive cruise control, lane keep assist, lane departure warning, emergency braking"]),
    ]),
    "Fronx": dict(site="CarDekho", date="Jan 2023, airbag items left out (6 airbags are now standard per the brochure)",
                  url="https://www.cardekho.com/india-car-news/heres-what-each-variant-of-the-maruti-fronx-features-30288.htm",
                  trims=[
        ("Sigma", None, ["halogen projector headlamps", "16-inch steel wheels", "dual-tone interior", "keyless entry",
                         "60:40 rear seats", "auto AC", "ESP", "Hill Hold Assist", "ISOFIX"]),
        ("Delta", "Sigma", ["electrically adjustable and folding mirrors", "steering-mounted controls", "7-inch touchscreen",
                            "Android Auto and Apple CarPlay", "4 speakers"]),
        ("Delta Plus", "Delta", ["auto LED headlamps", "LED DRLs", "alloy wheels"]),
        ("Zeta", "Delta Plus", ["rear wiper and washer", "wireless charger", "paddle shifters (automatic)", "telescopic steering",
                                "push-button start", "driver seat height adjust", "rear AC vents", "rear fast-charging sockets",
                                "2 tweeters", "Suzuki Connect", "rear parking camera"]),
        ("Alpha", "Zeta", ["dual-tone paint", "leather-wrapped steering", "cruise control", "auto-folding mirrors",
                           "9-inch touchscreen", "wireless Android Auto and Apple CarPlay", "head-up display", "360-degree camera",
                           "auto-dimming mirror"]),
    ]),
    "Brezza": dict(site="Autocar India", date="Jul 2026",
                   lineup=("Engines by trim, as listed by CarDekho (Jul 2026): LXi with the 1.5 petrol manual, CNG manual or "
                           "1.0 turbo manual; VXi and ZXi add the 1.5 petrol automatic; ZXi+ as the 1.5 petrol automatic or "
                           "1.0 turbo manual. "
                           "https://www.cardekho.com/india-car-news/2026-maruti-brezza-variantwise-powertrain-options-explained-36372.htm"),
                   url="https://www.autocarindia.com/auto-features/which-variant-of-the-2026-maruti-suzuki-brezza-should-you-buy-440839",
                   trims=[
        ("LXi", None, ["6 airbags", "ESP", "Hill Hold Assist"]),
        ("VXi", "LXi", ["7-inch touchscreen", "wireless Android Auto and Apple CarPlay", "ARKAMYS sound", "steering-mounted controls",
                        "automatic climate control", "driver seat height adjust", "rear defogger",
                        "reverse camera, 16-inch alloys and folding mirrors (turbo Boosterjet)"]),
        ("ZXi", "VXi", ["electric sunroof", "push-button start", "LED projector headlamps", "60:40 split rear seat", "roof rails",
                        "wireless charger", "ambient lighting",
                        "cruise control, front parking sensors, blind-spot warning, rear cross-traffic alert and TPMS (turbo Boosterjet)"]),
        ("ZXi+", "ZXi", ["10.1-inch touchscreen", "ARKAMYS Surround Sense", "Suzuki Connect", "LED fog lamps", "LED DRLs",
                         "360-degree camera", "ventilated front seats", "leatherette upholstery", "64-colour ambient lighting",
                         "16-inch diamond-cut alloys", "blind-spot warning", "rear cross-traffic alert", "Alexa Auto"]),
    ]),
    "Victoris": dict(site="Autocar India", date="Sep 2025",
                     url="https://www.autocarindia.com/auto-features/maruti-victoris-variants-and-features-explained-437003",
                     trims=[
        ("LXi", None, ["6 airbags", "ESP", "traction control", "Hill Hold Assist", "ISOFIX", "17-inch steel wheels",
                       "7-inch touchscreen", "wireless Android Auto and Apple CarPlay", "push-button start", "auto AC", "rear AC vents"]),
        ("VXi", "LXi", ["reverse camera", "TPMS", "roof rails", "connected tail lights", "electric mirrors", "seat height adjust",
                        "rear USB-C chargers", "PM 2.5 filter", "2 tweeters", "paddle shifters (automatic)", "cruise control",
                        "10.25-inch driver display (strong hybrid)"]),
        ("ZXi", "VXi", ["LED DRLs", "auto headlights", "LED fog lamps", "17-inch alloy wheels", "rear wiper",
                        "powered tailgate with gesture control", "auto-dimming mirror", "10.25-inch driver display", "leatherette seats"]),
        ("ZXi (O)", "ZXi", ["panoramic sunroof"]),
        ("ZXi+", "ZXi", ["Level 2 ADAS", "machined 17-inch alloys", "10.1-inch touchscreen", "ventilated front seats",
                         "head-up display", "Dolby Atmos", "front USB-C chargers", "terrain modes (AllGrip)"]),
        ("ZXi+ (O)", "ZXi+", ["panoramic sunroof"]),
    ]),
    "Grand Vitara": dict(site="Autocar India", date="2026 (variant page)",
                         url="https://www.autocarindia.com/cars/maruti-suzuki/grand-vitara/variants",
                         trims=[
        ("Sigma", None, ["6 airbags", "ESP", "rear parking sensors", "LED tail lamps", "4.2-inch display", "push-button start"]),
        ("Delta", "Sigma", ["7-inch touchscreen", "Apple CarPlay and Android Auto", "4 speakers", "rear camera", "TPMS",
                            "cruise control", "Suzuki Connect", "automatic with paddle shifters", "CNG option"]),
        ("Delta+", "Delta", ["strong hybrid", "7-inch colour display", "drive modes"]),
        ("Zeta", "Delta", ["dual-tone paint options", "LED headlamps", "ambient lighting", "front ventilated seats", "air purifier",
                           "wireless charger", "9-inch touchscreen", "6-speaker Clarion sound"]),
        ("Zeta (O)", "Zeta", ["panoramic sunroof"]),
        ("Zeta+", "Zeta", ["strong hybrid"]),
        ("Zeta+ (O)", "Zeta+", ["panoramic sunroof"]),
        ("Alpha", "Zeta", ["head-up display", "8-way powered driver seat", "360-degree camera", "leatherette seats",
                           "machined alloy wheels"]),
        ("Alpha (O)", "Alpha", ["panoramic sunroof"]),
        ("Alpha+", "Alpha", ["strong hybrid", "remote AC via app", "puddle lamps"]),
        ("Alpha+ (O)", "Alpha+", ["panoramic sunroof"]),
    ]),
    "XL6": dict(site="V3Cars", date="Sep 2025",
                url="https://www.v3cars.com/variant-explained/maruti-suzuki-nexa-xl6-petrol-variants-explained-which-one-to-buy",
                trims=[
        ("Zeta", None, ["6 airbags", "ESP", "Hill Hold Assist", "7-inch SmartPlay Pro touchscreen", "cruise control",
                        "2nd-row AC vents", "push-button start"]),
        ("Alpha", "Zeta", ["360-degree camera", "IR-cut windscreen", "UV-cut windows", "auto headlamps", "auto-folding mirrors",
                           "voice commands", "leather-wrapped steering", "leather upholstery"]),
        ("Alpha Plus", "Alpha", ["TPMS", "ventilated front seats", "rear spoiler", "chrome side detailing"]),
    ]),
    "Ertiga": dict(site="Cars24", date="Dec 2024, airbag items left out (6 airbags are standard per the brochure)",
                   url="https://www.cars24.com/news/reviews/maruti-suzuki-ertiga-variants-explained-lxi-vxi-zxi-zxi-plus",
                   trims=[
        ("LXi", None, ["6 airbags", "Hill Hold Assist", "ESP"]),
        ("VXi", "LXi", ["driver auto window", "day/night mirror", "electric folding mirrors", "Bluetooth", "4 speakers",
                        "steering-mounted controls", "paddle shifters (automatic)", "2nd-row armrest",
                        "2nd-row roof AC with 3-speed control", "remote keyless entry", "2nd-row 12V socket"]),
        ("ZXi", "VXi", ["rear wiper and washer", "7-inch SmartPlay Studio touchscreen", "wired Android Auto and Apple CarPlay",
                        "Suzuki Connect", "smart keyless entry", "3rd-row 12V socket", "front fog lamps"]),
        ("ZXi+", "ZXi", ["auto headlamps", "7-inch SmartPlay Pro touchscreen", "wireless Android Auto and Apple CarPlay",
                         "cruise control", "rear parking camera"]),
    ]),
    "Wagon R": dict(site="91wheels", date="Jul 2024, airbag items left out (the official page conflicts on airbags)",
                    url="https://www.91wheels.com/expert-review/maruti-suzuki-wagon-r-variants-explained-which-offers-the-most-value",
                    trims=[
        ("LXi", None, ["front power windows", "manual AC", "ESP", "rear parking sensors", "central locking"]),
        ("VXi", "LXi", ["60:40 rear seats", "day/night mirror", "tilt steering", "remote keyless entry", "rear power windows",
                        "Bluetooth", "2 speakers", "electric mirrors", "body-coloured door handles"]),
        ("ZXi", "VXi", ["1.2 litre engine", "steering-mounted audio controls"]),
        ("ZXi+", "ZXi", ["tachometer", "7-inch touchscreen", "wired Apple CarPlay and Android Auto", "4 speakers",
                         "front fog lamps", "alloy wheels", "electrically retractable mirrors", "rear wiper and washer",
                         "dual-tone paint (optional)"]),
    ]),
    "Celerio": dict(site="91wheels", date="Aug 2024, airbag items left out (6 airbags are standard per the official page)",
                    url="https://91wheels.com/expert-review/maruti-celerio-variants-explained-prices-and-features",
                    trims=[
        ("LXi", None, ["power steering", "rear parking sensors", "AC", "ABS", "fuel consumption display"]),
        ("VXi", "LXi", ["body-coloured mirrors and door handles", "full wheel covers", "day/night mirror", "60:40 rear seat",
                        "rear parcel shelf"]),
        ("ZXi", "VXi", ["15-inch alloy wheels (manual)", "4 speakers", "SmartPlay Dock", "remote keyless entry",
                        "steering-mounted audio controls", "tilt steering", "rear wiper and washer", "rear defogger"]),
        ("ZXi+", "ZXi", ["front fog lamps", "driver seat height adjust", "push-button start with smart key",
                         "electrically folding mirrors", "7-inch touchscreen", "Android Auto and Apple CarPlay"]),
    ]),
    "Invicto": dict(site="ZigWheels", date="Jul 2023",
                    url="https://zigwheels.com/news-features/general-news/maruti-invicto-variant-wise-feature-split-detailed/50348",
                    trims=[
        ("Zeta Plus", None, ["LED automatic headlights", "alloy wheels", "ambient lighting", "2nd-row captain seats (7-seater)",
                             "automatic climate control", "paddle shifters", "cruise control", "8-inch touchscreen", "6 speakers",
                             "Apple CarPlay and Android Auto", "6 airbags", "rear camera", "electronic parking brake with auto hold"]),
        ("Alpha Plus", "Zeta Plus", ["panoramic sunroof", "leatherette seats", "powered tailgate", "8-way powered driver seat",
                                     "2nd-row climate control", "10.1-inch touchscreen", "wireless Apple CarPlay", "TPMS",
                                     "360-degree camera", "front and rear parking sensors", "auto-dimming mirror", "ISOFIX"]),
    ]),
    "e VITARA": dict(site="Autocar India", date="Feb 2026",
                     url="https://www.autocarindia.com/auto-features/variants-and-features-of-maruti-e-vitara-explained-440239",
                     trims=[
        ("Delta", None, ["49 kWh battery", "10.25-inch driver display", "10.1-inch touchscreen", "wireless Android Auto and Apple CarPlay",
                         "4 speakers", "automatic climate control with rear vents", "7 airbags", "front and rear parking sensors",
                         "TPMS", "electronic parking brake with auto hold", "sliding and reclining rear seats", "LED projector headlights",
                         "LED fog lamps", "18-inch alloy wheels", "drive modes", "regenerative braking levels"]),
        ("Zeta", "Delta", ["61 kWh battery", "wireless phone charger", "rear parking camera", "parcel tray"]),
        ("Alpha", "Zeta", ["Level 2 ADAS", "360-degree camera", "ventilated front seats", "10-way powered driver seat",
                           "fixed glass roof", "8-speaker Infinity sound with subwoofer", "semi-leatherette seats"]),
    ]),
}


def _key(s: str) -> str:
    s = s.lower().replace("plus", "+").replace(" ", "")
    return s


def trim_of(model: str, variant: str) -> str | None:
    """The trim a variant belongs to: 'ZXi+ AMT' -> 'ZXi+', 'Alpha (O) AGS' -> 'Alpha (O)'."""
    t = TRIMS.get(model)
    if not t or not variant:
        return None
    v = _key(variant)
    best = None
    for name, _p, _f in t["trims"]:
        k = _key(name)
        if v.startswith(k) and (len(v) == len(k) or not v[len(k)] in "+(") and (not best or len(k) > len(_key(best))):
            best = name
    return best


def _chain(model: str, trim: str) -> list[str]:
    parents = {n: p for n, p, _ in TRIMS[model]["trims"]}
    out = []
    while trim:
        out.append(trim)
        trim = parents.get(trim)
    return out


def features(model: str, trim: str) -> list[str]:
    adds = {n: f for n, _, f in TRIMS[model]["trims"]}
    out: list[str] = []
    for t in reversed(_chain(model, trim)):
        out += [x for x in adds[t] if x not in out]
    return out


def difference(model: str, low: str, high: str) -> tuple[list[str], list[str]]:
    """(what `high` has that `low` lacks, what `low` has that `high` lacks) at trim level."""
    a, b = features(model, low), features(model, high)
    return [x for x in b if x not in a], [x for x in a if x not in b]


def label(model: str) -> str:
    t = TRIMS[model]
    return f"as listed by {t['site']} ({t['date']}), not by Maruti"


def describe(model: str) -> str:
    t = TRIMS[model]
    parts = []
    for name, parent, adds in t["trims"]:
        parts.append(f"{name}: " + ", ".join(adds) if not parent else f"{name} adds over {parent}: " + ", ".join(adds))
    lineup = (" " + t["lineup"]) if t.get("lineup") else ""
    return (f"Trim-wise features of the {model}, {label(model)}. " + ". ".join(parts) + "." + lineup
            + " The dealer confirms the final list.")


def kb_entries() -> list[tuple[str, str, str, dict]]:
    out = []
    for m, t in TRIMS.items():
        out.append((f"What features does each variant of the {m} get, and what does each trim add?", describe(m),
                    f"{t['url']} ({t['site']}, {t['date']}; third-party, collected 6 Dec 2026)",
                    {"category": "variant-features", "models": m, "type": "third-party", "verified": "2026-12-06",
                     "status": "approved"}))
    return out


def rows(model: str) -> list[list[str]]:
    return [[n, ("base trim" if not p else f"over {p}"), ", ".join(f)] for n, p, f in TRIMS[model]["trims"]]

