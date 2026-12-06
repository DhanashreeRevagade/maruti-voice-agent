"""Detail facts for each model: price range, engine, highlight features, interior, safety and
driving aids, colour names. Read from the official model pages (Arena: marutisuzuki.com, NEXA:
nexaexperience.com) on 6 Dec 2026, and from the Swift brochure PDF. Same rule as model_facts.py:
a missing key means "not stated on the official page", never "the car does not have it".

`highlights` are the features the page itself puts forward, in its words. Where two official
values disagree, the field is left out and the model is listed in CONFLICTS for the dealer.
"""

from __future__ import annotations

DETAILS: dict[str, dict] = {
    "S-Presso": dict(
        price_range="from Rs 3.49 lakh ex-showroom (upper price not stated)",
        engine="998 cc K10C dual-jet dual-VVT petrol, 49 kW at 5500 rpm, 89 Nm",
        highlights=["C-shaped tail lamps", "SUV-inspired front", "SmartPlay Studio touchscreen",
                    "239 litre boot", "Auto Gear Shift", "idle start-stop on petrol"],
        interior=["SmartPlay Studio touchscreen", "steering-mounted audio and voice controls"],
        safety=["dual airbags", "ABS with EBD", "ESP", "Hill Hold Assist", "reverse parking sensors", "HEARTECT platform"],
        colour_count=7,
        colours="Solid Sizzle Orange, Solid Fire Red, Bluish Black, Pearl Starry Blue, Metallic Granite Grey, Solid White, Metallic Silky Silver"),
    "Alto K10": dict(
        price_range="from Rs 3.69 lakh ex-showroom (upper price not stated)",
        engine="998 cc petrol, 50.4 kW at 5600 rpm, 89 Nm",
        highlights=["6 airbags as standard", "7-inch SmartPlay Studio touchscreen", "Auto Gear Shift",
                    "digital speedometer", "reverse parking sensor", "HEARTECT platform"],
        interior=["7-inch touchscreen with smartphone navigation", "steering-mounted audio and voice control"],
        safety=["6 airbags", "ESP", "ABS with EBD", "reverse parking sensor"],
        colour_count=7,
        colours="Silky Silver, Granite Grey, Sizzling Red, Speedy Blue, Premium Earth Gold, Solid White, Bluish Black"),
    "Celerio": dict(
        price_range="from Rs 4.69 lakh ex-showroom (upper price not stated)",
        engine="998 cc petrol, 50.4 kW at 5600 rpm, 91.1 Nm",
        highlights=["6 airbags", "stereoscopic instrument cluster", "all-black interiors", "60:40 rear split seats",
                    "Auto Gear Shift", "engine push start-stop button"],
        interior=["7-inch SmartPlay Studio touchscreen", "60:40 rear split seats", "premium all-black interiors"],
        safety=["6 airbags", "ABS with EBD", "Hill Hold Assist", "reverse parking sensors"],
        colour_count=7,
        colours="Metallic Speedy Blue, Metallic Glistening Grey, Pearl Arctic White, Metallic Silky Silver, Solid Fire Red, Pearl Caffeine Brown, Pearl Bluish Black"),
    "Wagon R": dict(
        price_range="from Rs 4.98 lakh ex-showroom (upper price not stated)",
        engine="1.2 litre 1197 cc petrol, 66.9 kW at 6000 rpm; a 1.0 litre 998 cc option also exists",
        highlights=["floating roof design", "electrically retractable mirrors", "dual split headlamps with DRLs",
                    "tall-boy spacious cabin", "6 airbags", "17.78 cm SmartPlay Studio with 4 speakers"],
        interior=["17.78 cm SmartPlay Studio with navigation", "4 speakers", "steering-mounted controls", "swivel seat"],
        safety=["ABS with EBD", "ESP", "Hill Hold Assist", "HEARTECT platform"],
        colour_count=9, colours="7 solid colours (Solid White, Metallic Silky Silver, Metallic Magma Grey, Pearl Metallic Gallant Red, Pearl Metallic Pool Side, Pearl Metallic Nutmeg Brown, Pearl Bluish Black) and 2 dual-tone options"),
    "Eeco": dict(
        price_range="about Rs 5.31 lakh to Rs 6.48 lakh ex-showroom",
        engine="1197 cc K12N petrol, 105.5 Nm, with a CNG option",
        highlights=["5 or 6 seater options", "large boot space", "air conditioner with heater",
                    "3-point ELR seat belts for all rear seats", "6 airbags as standard"],
        interior=["air conditioner with heater", "5 or 6 seats"],
        safety=["6 airbags", "ABS with EBD", "ESP", "reverse parking sensors"],
        colour_count=5, colours="Solid White, Metallic Silky Silver, Bluish Black, Metallic Glistening Grey, Metallic Brisk Blue"),
    "Swift": dict(
        price_range="from Rs 5.84 lakh ex-showroom (upper price not stated)",
        engine="1.2 litre Z-Series 1197 cc petrol, 60 kW at 5700 rpm, 112.4 Nm; CNG 51.3 kW, 101.8 Nm",
        highlights=["9 inch SmartPlay Pro+ with wireless Android Auto and Apple CarPlay", "wireless charger",
                    "Advanced Cruise Control", "6 airbags in all variants", "projector LED headlamps with DRLs",
                    "dual-tone alloy wheels"],
        interior=["Auto Climate Control and rear AC vents (ZXi variants)", "wireless charger", "multi-information display",
                  "60:40 rear split seats", "4 speakers and 2 tweeters"],
        safety=["6 airbags", "ABS with EBD", "ESP", "Hill Hold Assist", "reverse camera", "ISOFIX"],
        colour_count=9, colours="Sizzling Red, Luster Blue, Novel Orange, Magma Grey, Splendid Silver, Pearl Arctic White, and 3 dual-tone options with a Midnight Black roof"),
    "Dzire": dict(
        price_range="from Rs 6.34 lakh ex-showroom (upper price not stated)",
        engine="1.2 litre 1197 cc petrol, 66 kW at 5700 rpm, 111.7 Nm",
        highlights=["electric sunroof", "9 inch SmartPlay Pro+ with Surround Sense by ARKAMYS", "automatic climate control",
                    "wireless charger", "360 degree camera", "5-star Global NCAP rating"],
        interior=["automatic climate control with rear AC vents", "9 inch SmartPlay Pro+ with ARKAMYS Surround Sense",
                  "wireless charger", "dual-tone interior", "Suzuki Connect", "keyless entry"],
        safety=["6 airbags", "ESP with Hill Hold Assist", "ABS with EBD", "TPMS", "cruise control", "360 degree camera", "ISOFIX"],
        colour_count=None, colours=None),
    "Brezza": dict(
        price_range="from Rs 7.55 lakh ex-showroom, introductory price (upper price not stated)",
        engine="Boosterjet turbo petrol, K15C petrol and S-CNG options (cc, power and torque not stated)",
        highlights=["electric sunroof", "ventilated front seats", "64-colour ambient lighting", "360 view camera",
                    "SmartPlay Pro X with built-in Alexa", "wireless charger with active cooling"],
        interior=["Premium sound system with ARKAMYS tuning", "64-colour ambient lighting", "ventilated front seats",
                  "wireless charger with active cooling", "auto AC panel", "SmartPlay Pro X with navigation"],
        safety=["6 airbags", "ESP", "Hill Hold Assist", "TPMS", "360 view camera", "front and rear parking sensors",
                "Blind View Monitoring", "Rear Cross Traffic Alert", "Exit Warning Support"],
        colour_count=None, colours=None),
    "Ertiga": dict(
        price_range="from Rs 8.95 lakh ex-showroom (upper price not stated)",
        engine="1.5 litre K15C 1462 cc petrol with Smart Hybrid, 75.8 kW at 6000 rpm, 139 Nm; factory CNG",
        highlights=["7 seater with Smart Flexi seating", "3rd row AC with 3 stage control", "6-speed automatic with paddle shifters",
                    "SmartPlay Pro 17.78 cm with Surround Sense by ARKAMYS", "cruise control", "TFT multi-information display"],
        interior=["17.78 cm SmartPlay Pro with ARKAMYS Surround Sense", "3rd row AC", "rear AC vents", "USB Type-C fast charger",
                  "Metallic Teak wooden finish dashboard", "TFT display with turn-by-turn navigation"],
        safety=["6 airbags", "ABS with EBD", "Hill Hold Assist", "TPMS", "cruise control", "HEARTECT platform"],
        colour_count=7, colours="Pearl Metallic Auburn Red, Pearl Arctic White, Splendid Silver, Metallic Magma Grey, Pearl Metallic Oxford Blue, Dignity Brown, Bluish Black (not in LXI)"),
    "Victoris": dict(
        price_range="from Rs 10.60 lakh ex-showroom (upper price not stated)",
        engine="1.5 litre K15C petrol Smart Hybrid 75.8 kW, 139 Nm; CNG; strong hybrid 68 kW, 122 Nm",
        highlights=["Advanced Level 2 ADAS", "panoramic sunroof", "Infinity by Harman speakers with Dolby Atmos",
                    "64-colour ambient lighting", "360 degree HD camera with 11 views", "powered tailgate with gesture control"],
        interior=["Infinity by Harman speakers with Dolby Atmos", "64-colour ambient lighting", "26.03 cm digital cluster",
                  "ventilated seats", "wireless charging", "SmartPlay Pro X with Alexa Auto", "dual-tone interiors"],
        safety=["6 airbags", "Advanced Level 2 ADAS", "360 degree HD camera with 11 views", "front parking sensor",
                "Electronic Parking Brake with Brake Hold", "Suzuki-Tect high-strength steel body"],
        colour_count=10, colours="7 single colours (Eternal Blue, Sizzling Red, Mystic Green, Bluish Black, Splendid Silver, Magma Grey, Pearl Arctic White) and 3 with a Bluish Black roof"),
    "Baleno": dict(
        price_range="Rs 5.99 lakh to Rs 9.99 lakh ex-showroom",
        engine="Z12E series petrol with S-CNG option (cc, power and torque not stated)",
        highlights=["ADAS Level 2", "6 airbags", "Head Up Display", "360 view camera", "front ventilated seats",
                    "SmartPlay Pro+ with Surround Sense by ARKAMYS"],
        interior=["SmartPlay Pro+ with ARKAMYS Surround Sense", "automatic climate control with rear AC vent",
                  "front ventilated seats", "wireless charging dock with active cooling", "leatherette seats", "Head Up Display"],
        safety=["6 airbags", "ADAS Level 2", "ESP with Hill Hold Assist", "360 view camera", "Adaptive Cruise Control", "High Beam Assist"],
        colour_count=None, colours=None),
    "Fronx": dict(
        price_range="Rs 6.95 lakh to Rs 12.08 lakh ex-showroom",
        engine="1.2 litre K-Series Dual Jet 88 hp, 113 Nm, and 1.0 litre turbo Boosterjet petrol; CNG option",
        highlights=["Head Up Display", "360 view camera", "wireless charging dock", "Surround Sense by ARKAMYS",
                    "cruise control", "SmartPlay Pro+ 22.86 cm touchscreen"],
        interior=["SmartPlay Pro+ 22.86 cm with Surround Sense by ARKAMYS", "rear AC vents", "wireless charging dock", "Head Up Display"],
        safety=["6 airbags", "ABS with EBD", "ESP", "Hill Hold Assist", "360 view camera", "cruise control", "HEARTECT platform"],
        colour_count=10, colours="7 base colours (Arctic White, Earthen Brown, Opulent Red, Splendid Silver, Grandeur Grey, Bluish Black, NEXA Blue) and dual-tone combinations"),
    "Grand Vitara": dict(
        price_range="Rs 10.77 lakh to Rs 19.77 lakh ex-showroom",
        engine="strong hybrid (e-CVT), smart hybrid and CNG options (cc, power and torque not stated)",
        highlights=["panoramic sunroof", "Head Up Display", "360 view camera", "ventilated seats",
                    "Premium Sound System by Clarion", "AllGrip Select 4x4"],
        interior=["Premium Sound System by Clarion", "ambient lighting", "wireless charging dock", "17.78 cm digital instrument cluster",
                  "22.86 cm SmartPlay Pro+ with Android Auto and Apple CarPlay", "ventilated seats", "8-way power driver seat"],
        safety=["6 airbags", "Hill Hold Assist", "Hill Descent Control", "TPMS", "360 view camera", "Electronic Parking Brake"],
        colour_count=10, colours="NEXA Blue, Arctic White, Splendid Silver, Grandeur Grey, Chestnut Brown, Opulent Red, Midnight Black and 3 dual-tone options"),
    "XL6": dict(
        price_range="Rs 11.67 lakh to Rs 14.73 lakh ex-showroom",
        engine="1.5 litre K-Series Dual Jet Dual VVT petrol with CNG option (power and torque not stated)",
        highlights=["6 seater", "360 view camera", "cruise control", "SmartPlay Pro 17.78 cm",
                    "quad chamber LED reflector headlamps", "6 airbags"],
        interior=["premium sound system", "auto climate control", "17.78 cm SmartPlay Pro with wired Android Auto and Apple CarPlay",
                  "17.78 cm coloured multi-information display"],
        safety=["6 airbags", "ESP", "Hill Hold Assist", "TPMS", "360 view camera", "cruise control"],
        colour_count=10, colours=None),
    "Jimny": dict(
        price_range="Rs 12.69 lakh to Rs 14.77 lakh ex-showroom",
        engine="1.5 litre K15B 1462 cc petrol, 104.8 PS at 6000 rpm, 134.2 Nm",
        highlights=["Hill Descent Control", "Brake LSD", "210 mm ground clearance", "adaptive cruise control on automatic",
                    "LED headlamps", "6 airbags"],
        interior=["automatic climate control", "touchscreen infotainment (size not stated)"],
        safety=["6 airbags", "Hill Hold Assist", "Hill Descent Control", "Brake LSD", "ABS"],
        colour_count=7, colours="Kinetic Yellow with Bluish Black roof, Sizzling Red with Bluish Black roof, NEXA Blue, Bluish Black, Granite Gray, Pearl Arctic White, Sizzling Red (Zeta only)"),
    "Invicto": dict(
        price_range="Rs 25.27 lakh to Rs 29.05 lakh ex-showroom",
        engine="2.0 litre strong hybrid with e-CVT (power, torque and battery not stated)",
        highlights=["7 or 8 seater (Zeta+), 7 seater (Alpha+)", "panoramic sunroof (Alpha+)", "ventilated seats",
                    "8-way power driver seat with memory", "360 view camera", "ambient lighting"],
        interior=["SmartPlay Magnum+ with premium sound", "ambient lighting", "auto climate control with rear AC vents",
                  "ventilated seats", "8-way power driver seat with memory", "digital multi-information display"],
        safety=["6 airbags", "360 view camera with dynamic guidelines", "TPMS", "Suzuki Connect with e-Call", "cruise control (Zeta+)",
                "Electronic Power Brake"],
        colour_count=4, colours="NEXA Blue Celestial, Stellar Bronze, Majestic Silver, Mystic White"),
    "e VITARA": dict(
        price_range="Rs 16.19 lakh to Rs 20.21 lakh ex-showroom",
        engine="electric: 61 kWh battery, 543 km ARAI claimed range (motor power, torque and charging time not stated)",
        highlights=["ADAS Level 2 with 15+ features", "543 km claimed range", "5-star BNCAP rating",
                    "ventilated front seats", "10.1 inch infotainment", "drive modes Eco, Normal, Sports, Snow"],
        interior=["multi-colour ambient lighting", "wireless charger", "26.04 cm (10.25 inch) multi-information display",
                  "ventilated front seats", "10-way power driver seat", "25.65 cm (10.1 inch) infotainment"],
        safety=["6 airbags and a driver knee airbag", "ADAS Level 2 (lane departure warning, adaptive cruise, high beam assist, emergency braking)",
                "ESP", "rear camera with parking sensors", "AVAS pedestrian alert"],
        colour_count=10, colours="10 combinations (6 single colour, 4 dual-tone)"),
}

# Variant-level facts that an official page or brochure states. Rows: label -> {variant: value}.
# A variant not named in a row is "not stated" for that row.
VARIANTS: dict[str, dict] = {
    "Swift": dict(
        order=["LXi", "VXi", "VXi (O)", "ZXi", "ZXi+"], source="Swift brochure (Maruti Suzuki)",
        rows={
            "Air conditioning": {"LXi": "Manual", "VXi": "Manual", "VXi (O)": "Manual", "ZXi": "Automatic", "ZXi+": "Automatic"},
            "LED projector and auto headlamps": {"LXi": "No", "VXi": "No", "VXi (O)": "No", "ZXi": "Yes", "ZXi+": "Yes"},
            "Airbags": {v: "6" for v in ["LXi", "VXi", "VXi (O)", "ZXi", "ZXi+"]},
        }),
    "Ertiga": dict(
        order=["LXI", "VXI", "ZXI"], source="Ertiga page",
        rows={"Factory CNG": {"VXI": "Yes", "ZXI": "Yes"},
              "Bluish Black colour": {"LXI": "No", "VXI": "Yes", "ZXI": "Yes"}}),
    "Dzire": dict(order=["VXI", "ZXI"], source="Dzire page", rows={"Factory CNG": {"VXI": "Yes", "ZXI": "Yes"}}),
    "Baleno": dict(order=["Delta", "Zeta"], source="Baleno page", rows={"S-CNG": {"Delta": "Yes", "Zeta": "Yes"}}),
    "Grand Vitara": dict(order=["Delta", "Zeta"], source="Grand Vitara page", rows={"CNG": {"Delta": "Yes", "Zeta": "Yes"}}),
    "Jimny": dict(order=["Zeta", "Alpha"], source="Jimny page",
                  rows={"Sizzling Red colour": {"Zeta": "Yes"},
                        "Claimed mileage (manual / automatic)": {"Zeta": "16.94 / 16.39 km per litre", "Alpha": "16.94 / 16.39 km per litre"}}),
    "Invicto": dict(order=["Zeta+", "Alpha+"], source="Invicto page",
                    rows={"Seats": {"Zeta+": "7 or 8", "Alpha+": "7"}, "Panoramic sunroof": {"Alpha+": "Yes"}}),
}

# Fields whose official values disagree or are missing everywhere, for the dealer / scrape list.
CONFLICTS = {
    "S-Presso": "starting price (page text Rs 3.49 lakh, page metadata Rs 4.27 lakh); boot 239 vs 240 litres",
    "Alto K10": "power (50.4 kW vs 65.7 bhp)", "Celerio": "power (68.5 PS vs 66 bhp)",
    "Wagon R": "boot 355 vs 341 litres; airbags 6 vs dual", "Eeco": "starting price (page text vs metadata)",
    "Swift": "starting price in page metadata", "Dzire": "starting price and petrol power (66 kW vs 60 kW)",
    "Ertiga": "power and torque (75.8 kW vs 103 bhp)", "Victoris": "starting price (Rs 10.60 lakh vs Rs 10.49 lakh in metadata)",
    "Fronx": "variant count (13 vs 14)",
}


def price_range(model: str) -> str | None:
    return DETAILS.get(model, {}).get("price_range")


def colour_summary(model: str) -> str | None:
    d = DETAILS.get(model, {})
    n, names = d.get("colour_count"), d.get("colours")
    if names and n:
        return f"{n} colours: {names}"
    return names or (f"{n} colours" if n else None)


def groups(model: str) -> dict[str, list[str]]:
    """Grouped detail for the panel and the spoken menu, only what the page states."""
    d = DETAILS.get(model, {})
    out = {"Highlights": d.get("highlights") or [], "Interior and comfort": d.get("interior") or [],
           "Safety and driving aids": d.get("safety") or []}
    if d.get("engine"):
        out["Engine"] = [d["engine"]]
    c = colour_summary(model)
    if c:
        out["Colours"] = [c]
    return {k: v for k, v in out.items() if v}
