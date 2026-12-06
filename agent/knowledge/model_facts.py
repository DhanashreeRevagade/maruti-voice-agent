"""Verified facts for each of the 17 current models, as structured data.

Every value was read from Maruti's own model page (marutisuzuki.com for Arena, nexaexperience.com
for NEXA), the official brochure PDF linked from that page (see BROCHURES; values marked "brochure"),
or Maruti's own press releases for crash-test ratings (see PRESS), on 6 Dec 2026, and copied as stated.
"not in the official brochure's feature list" means the brochure's full feature table does not list it. `None` means the official page does not state it,
which is NOT the same as "the car does not have it": Riya then says the dealer will confirm.
Where a page contradicts itself the value is None and the conflict is listed in `conflicts`.

Two things are built from this file, so there is one place to correct a fact:
  * one knowledge-base entry per model ("What are the specifications and features of the X?"),
    loaded next to the markdown entries (see knowledge/base.py);
  * the model-detail and model-comparison tools used in the test drive and new car flows.

To add or fix a fact: edit the model's dict below and bump VERIFIED. Tests check that every model
has a source URL, that prices agree with the price entries in maruti_faq.md, and that a
comparison never contains an opinion word.
"""

from __future__ import annotations

from .model_details import DETAILS

VERIFIED = "2026-12-06"

_A = "https://www.marutisuzuki.com/content/dam/msil/arena/in/en/assets/cars/"
_N = "https://www.nexaexperience.com/content/dam/msil/nexa/in/en/assets/cars/"
BROCHURES = {
    # e VITARA: specs from the web brochure https://www.nexaexperience.com/content/dam/msil/nexa/in/en/assets/cars/evitara/documents/e%20VITARA%20Web%20Brochure%20Sep%2726.pdf
    "S-Presso": _A + "s-presso/documents/S-presso-Brochure.pdf",
    "Alto K10": _A + "alto-k10/documents/AltoK10-KV-Brochure.pdf",
    "Celerio": _A + "celerio/documents/Arena-Celerio-Brochure.pdf",
    "Wagon R": _A + "wagonr/documents/Arena-Wagon-r-Brochure.pdf",
    "Eeco": _A + "eeco/document/Arena-Eeco-Brochure.pdf",
    "Swift": _A + "swift/brochures/Swift%20Brochure%20-%20Vertical%20-%205th%20Oct.pdf",
    "Dzire": _A + "dzire/brochures/Dzire_brochure_Vertical.pdf",
    "Brezza": _A + "brezza/brochures/Brezza%20Brochure.pdf",
    "Ertiga": _A + "ertiga/document/Arena-Ertiga-Brochure.pdf",
    "Victoris": _A + "Victoris/brochures/Victoris_Brochure_Vertical_Aug-26.pdf",
    "Baleno": _N + "newbaleno/download-brochure/The-Stunning-New-Baleno-Brochure.pdf",
    "Fronx": _N + "fronx/documents/NEXA-Fronx-Brochure.pdf",
    "Grand Vitara": _N + "grand-vitara/sigma/documents/NEXA-Grand-Vitara-brochure.pdf",
    "XL6": _N + "xl6/Documents/NEXA-Xl6-Brochure.pdf",
    "Jimny": _N + "jimny/documents/NEXA-Jimny-Brochure.pdf",
    "Invicto": _N + "invicto/documents/NEXA-Invicto-Brochure.pdf",
    "e VITARA": "https://www.nexaexperience.com/content/dam/msil/ev/in/en/assets/cars/e-vitara/brochure/NEXA-eVITARA-Brochure-Mobile-.pdf",
}
_P = "https://www.marutisuzuki.com/corporate/media/press-releases/"
# Values marked "as listed/reported by <site>" come from these review sites (her rule of 6 Dec 2026)
THIRD_PARTY = {
    "Victoris": "https://www.v3cars.com/news/maruti-suzuki-victoris-ground-clearance-and-boot-space-revealed",
    "Fronx": "https://www.91wheels.com/what-is-the-ground-clearance-of-maruti-suzuki-fronx/199330",
    "XL6": "https://www.v3cars.com/variant-explained/maruti-suzuki-nexa-xl6-petrol-variants-explained-which-one-to-buy",
}
# Crash-test ratings come only from Maruti's own press releases.
PRESS = {
    "Dzire": _P + "2025/june/maruti-suzuki-all-new-dzire-becomes-india-first-5-star-bharat-ncap-rated-sedan",
    "Brezza": _P + "2026/july/maruti-suzukis-upcoming-new-brezza-receives-5-star-bharat-ncap-safety-rating",
    "Invicto": _P + "2025/september/maruti-suzuki-invicto-indias-premium-strong-hybrid-uv-secures-5star-safety-rating",
    "e VITARA": _P + "2025/december/indias-first-global-ev-maruti-suzuki-e-vitara-receives-5-star-bharat-ncap-safety-rating",
}


def sources(model: str) -> str:
    """Every official source behind a model's facts, for the panel and the knowledge base."""
    out = [MODELS[model]["url"]]
    if model in BROCHURES:
        out.append("brochure " + BROCHURES[model])
    if model in PRESS:
        out.append("crash test " + PRESS[model])
    if model in THIRD_PARTY:
        out.append("review site " + THIRD_PARTY[model])
    return "; ".join(out)

# Order and wording of the fields in answers and comparisons.
FIELDS = [
    ("network", "Showroom network"),
    ("body", "Body type"),
    ("seats", "Seating"),
    ("fuels", "Fuel options"),
    ("transmissions", "Transmission"),
    ("price", "Starting ex-showroom price"),
    ("mileage", "Claimed mileage"),
    ("boot", "Boot space"),
    ("tank", "Fuel tank / battery"),
    ("clearance", "Ground clearance"),
    ("size", "Size"),
    ("colours", "Colours"),
    ("ncap", "Crash test rating"),
    ("airbags", "Airbags"),
    ("safety", "Other safety features"),
    ("infotainment", "Touchscreen"),
    ("sunroof", "Sunroof"),
    ("adas", "ADAS"),
]
# Short list used when two cars are compared aloud or on screen.
COMPARE_FIELDS = ["network", "body", "seats", "fuels", "transmissions", "price", "mileage", "boot",
                  "clearance", "ncap", "airbags", "infotainment", "sunroof", "adas"]

MODELS: dict[str, dict] = {
    "S-Presso": dict(
        network="Arena", url="https://www.marutisuzuki.com/arena/s-presso", body="Hatchback", seats="5 in petrol variants, 4 in CNG variants (brochure)",
        fuels="Petrol and factory S-CNG", transmissions="5-speed manual or Auto Gear Shift (AGS)",
        price="Rs 3,49,900", mileage="about 25.30 km per litre petrol, 32.73 km per kg CNG",
        boot="about 239 litres", tank="27 litres", clearance=None,
        size="3565 x 1520 x 1567 mm (length x width x height), wheelbase 2380 mm",
        colours="7: Solid Sizzle Orange, Solid Fire Red, Bluish Black, Pearl Starry Blue, Metallic Granite Grey, Solid White, Metallic Silky Silver",
        ncap=None, airbags="dual airbags (the page does not say 6)",
        safety="ABS with EBD, ESP, Hill Hold Assist, reverse parking sensors, HEARTECT platform",
        infotainment="SmartPlay Studio (size not stated)", sunroof="not in the official brochure's feature list", adas="not in the official brochure's feature list"),
    "Alto K10": dict(
        network="Arena", url="https://www.marutisuzuki.com/arena/alto-k10", body="Hatchback", seats="5 in petrol variants, 4 in CNG variants (brochure)",
        fuels="Petrol and factory S-CNG", transmissions="5-speed manual, Auto Gear Shift (AGS) in select variants",
        price="Rs 3,69,900", mileage="about 24.39 km per litre petrol, 24.90 AGS, 33.40 km per kg CNG",
        boot="214 litres", tank="27 litres", clearance=None,
        size="3530 x 1490 x 1520 mm, wheelbase 2380 mm",
        colours="7 named: Silky Silver, Granite Grey, Sizzling Red, Speedy Blue, Premium Earth Gold, Solid White, Bluish Black",
        ncap=None, airbags="6, standard in all variants",
        safety="ESP, ABS with EBD, 3-point ELR seat belts, reverse parking sensor, HEARTECT platform",
        infotainment="7-inch touchscreen", sunroof="not in the official brochure's feature list", adas="not in the official brochure's feature list"),
    "Celerio": dict(
        network="Arena", url="https://www.marutisuzuki.com/arena/celerio", body="Hatchback", seats="5",
        fuels="Petrol and factory S-CNG", transmissions="5-speed manual or Auto Gear Shift (AGS)",
        price="Rs 4,69,900", mileage="about 26.00 km per litre petrol (ARAI), 34.43 km per kg CNG",
        boot="292 litres", tank="32 litres petrol (CNG tank 60 litres water equivalent)", clearance=None,
        size="3695 x 1655 x 1555 mm, wheelbase 2435 mm",
        colours="7: Metallic Speedy Blue, Metallic Glistening Grey, Pearl Arctic White, Metallic Silky Silver, Solid Fire Red, Pearl Caffeine Brown, Pearl Bluish Black",
        ncap=None, airbags="6, standard across all variants",
        safety="ABS with EBD, Hill Hold Assist, reverse parking sensors, 3-point rear middle seat belt, HEARTECT platform",
        infotainment="7-inch SmartPlay Studio touchscreen", sunroof="not in the official brochure's feature list", adas="not in the official brochure's feature list"),
    "Wagon R": dict(
        network="Arena", url="https://www.marutisuzuki.com/arena/wagon-r", body="Hatchback", seats="5",
        fuels="Petrol (1.0 and 1.2 litre) and factory S-CNG", transmissions="5-speed manual or Auto Gear Shift (AGS)",
        price="Rs 4,98,900", mileage="23.56 km per litre (1.2 manual), 24.43 (1.2 AGS), about 33.47 km per kg CNG",
        boot=None, tank="32 litres petrol, 60 litres CNG", clearance="approximately 165 mm",
        size="3655 x 1620 x 1675 mm, wheelbase 2435 mm",
        colours="7 solid colours and 2 dual-tone: Solid White, Metallic Silky Silver, Metallic Magma Grey, Pearl Metallic Gallant Red, Pearl Metallic Pool Side, Pearl Metallic Nutmeg Brown, Pearl Bluish Black",
        ncap=None, airbags=None, safety="ABS with EBD, ESP, Hill Hold Assist, HEARTECT platform",
        infotainment="17.78 cm SmartPlay Studio with 4 speakers", sunroof="not in the official brochure's feature list", adas="not in the official brochure's feature list",
        conflicts=["boot space (the page gives 355 and 341 litres, the brochure 336 litres petrol)", "airbags (the page says both 6 and dual)"]),
    "Eeco": dict(
        network="Arena", url="https://www.marutisuzuki.com/arena/eeco", body="Van", seats="5 or 6 seats",
        fuels="Petrol and factory S-CNG", transmissions="5-speed manual only (no automatic)",
        price="Rs 5,30,900", mileage="19.71 km per litre petrol, 26.78 km per kg CNG",
        boot=None, tank="32 litres petrol (S-CNG tank 65 litres)", clearance=None,
        size="3675 x 1475 x 1825 mm, wheelbase 2350 mm",
        colours="5: Solid White, Metallic Silky Silver, Bluish Black, Metallic Glistening Grey, Metallic Brisk Blue",
        ncap=None, airbags="6, standard on passenger variants",
        safety="ABS with EBD, ESP, reverse parking sensors, 3-point ELR seat belts for all rear seats",
        infotainment=None, sunroof="not in the official brochure's feature list", adas="not in the official brochure's feature list"),
    "Swift": dict(
        network="Arena", url="https://www.marutisuzuki.com/arena/swift", body="Hatchback", seats="5",
        fuels="Petrol and factory S-CNG", transmissions="5-speed manual or Auto Gear Shift (AGS)",
        price="Rs 5,83,900", mileage="24.8 km per litre manual, 25.75 automatic, 32.85 km per kg CNG",
        boot="265 litres", tank="37 litres", clearance="163 mm (unladen, brochure)",
        size="3860 x 1735 x 1520 mm, wheelbase 2450 mm",
        colours="9, including three with a Midnight Black roof: Sizzling Red, Luster Blue, Novel Orange, Magma Grey, Splendid Silver, Pearl Arctic White",
        ncap=None, airbags="6, standard across all variants",
        safety="ABS with EBD, ESP, Hill Hold Assist, reverse camera, ISOFIX child seat anchors, HEARTECT platform",
        infotainment="9-inch SmartPlay Pro+", sunroof="not in the official brochure's feature list", adas="not in the official brochure's feature list"),
    "Dzire": dict(
        network="Arena", url="https://www.marutisuzuki.com/arena/dzire", body="Sedan", seats="5",
        fuels="Petrol and factory S-CNG", transmissions="5-speed manual or Auto Gear Shift (AGS)",
        price="Rs 6,33,600", mileage="24.79 km per litre manual, 25.71 AGS, 33.73 km per kg CNG",
        boot="382 litres", tank="37 litres petrol", clearance="163 mm (unladen, brochure)",
        size="3995 x 1735 x 1525 mm, wheelbase 2450 mm", colours=None,
        ncap="5-star Bharat NCAP (India's first 5-star Bharat NCAP sedan, June 2025) and 5-star Global NCAP", airbags="6, across all variants",
        safety="ESP with Hill Hold Assist, ABS with EBD, tyre pressure monitoring, ISOFIX, 360-degree view camera, HEARTECT platform",
        infotainment="9-inch (22.86 cm) SmartPlay Pro+", sunroof="electric sunroof", adas="not in the official brochure's feature list"),
    "Brezza": dict(
        network="Arena", url="https://www.marutisuzuki.com/arena/brezza", body="SUV", seats="5",
        fuels="Petrol (K15C Smart Hybrid and a Boosterjet turbo) and underbody S-CNG",
        transmissions="Boosterjet turbo: 6-speed manual; K15C: 6-speed manual or automatic",
        price="Rs 7,54,900 (introductory price, terms apply)", mileage=None,
        boot=None, tank="48 litres", clearance=None, size="3995 mm long, 1685 mm high (width not readable in the brochure)", colours="single colours include Pearl Arctic White, Splendid Silver, Sizzling Red, Magma Grey and Bluish Black; dual-tone Pearl Arctic White, Sizzling Red and Lustrous Beige with a Bluish Black roof",
        ncap="5-star Bharat NCAP for adult and child protection (July 2026)", airbags="6, standard across the range",
        safety="Blind View Monitoring, Rear Cross Traffic Alert, Exit Warning Support, ESP, Hill Hold Assist, front and rear parking sensors",
        infotainment="25.65 cm (10.1-inch) touchscreen with premium audio", sunroof="electric sunroof (the page does not say which variants)", adas=None),
    "Ertiga": dict(
        network="Arena", url="https://www.marutisuzuki.com/arena/ertiga", body="MPV", seats="7",
        fuels="Petrol with Smart Hybrid, and factory S-CNG in VXI and ZXI",
        transmissions="6-speed automatic with paddle shifters; the page FAQ also lists a 5-speed manual",
        price="Rs 8,95,000", mileage="around 20.51 km per litre petrol, 26.11 km per kg CNG",
        boot="209 litres, up to 803 litres with the third row folded", tank="45 litres",
        clearance="approximately 185 mm", size="4395 x 1735 x 1690 mm, wheelbase 2740 mm",
        colours="Pearl Metallic Auburn Red, Pearl Arctic White, Splendid Silver, Metallic Magma Grey, Pearl Metallic Oxford Blue, Dignity Brown, and Bluish Black in all variants except LXI",
        ncap=None, airbags="6, standard",
        safety="HEARTECT platform, Hill Hold Assist, ABS with EBD, tyre pressure monitoring",
        infotainment="17.78 cm SmartPlay Pro", sunroof=None, adas=None),
    "Victoris": dict(
        network="Arena", url="https://www.marutisuzuki.com/arena/victoris", body="SUV", seats="5",
        fuels="Petrol Smart Hybrid, Strong Hybrid and underbody S-CNG",
        transmissions="5-speed manual, 6-speed automatic with paddle shifters, e-CVT (Strong Hybrid); ALLGRIP Select AWD with the automatic",
        price="Rs 10,59,900", mileage="petrol 21.18 km per litre manual, 21.06 automatic, 19.07 ALLGRIP automatic; Strong Hybrid 28.65; CNG 27.02 km per kg",
        boot="439 litres petrol, 320 litres CNG, as reported by V3Cars (Sep 2025), not stated by Maruti", tank="45 litres petrol (CNG 55 litres water equivalent)", clearance="210 mm, as reported by V3Cars (Sep 2025), not stated by Maruti",
        size="4360 x 1795 x 1655 mm, wheelbase 2600 mm",
        colours="10 combinations: 7 single colours (Eternal Blue, Sizzling Red, Mystic Green, Bluish Black, Splendid Silver, Magma Grey, Pearl Arctic White) and 3 dual-tone with a Bluish Black roof",
        ncap="5-star Bharat NCAP", airbags="6, standard",
        safety="360-degree HD camera with 11 views, front parking assist, electronic parking brake with Brake Hold",
        infotainment="SmartPlay Pro X (size not stated)", sunroof="panoramic sunroof (variants not stated)",
        adas="Advanced Level 2 ADAS"),
    "Baleno": dict(
        network="NEXA", url="https://www.nexaexperience.com/baleno", body="Premium hatchback", seats="5",
        fuels="Petrol and S-CNG (Delta and Zeta)", transmissions="Manual or automatic (AMT / AGS)",
        price="about Rs 5.99 lakh (the page shows Rs 5.99 lakh to 9.99 lakh)", mileage="23.80 km per litre manual, 24.77 AMT; CNG 33.61 km per kg manual, 34.47 AMT (brochure)",
        boot="318 litres", tank="37 litres petrol (CNG 55 litres water equivalent)", clearance=None, size="3990 x 1745 x 1530 mm, wheelbase 2520 mm", colours="7: Enigmatic Teal Green (new), NEXA Blue, Opulent Red, Arctic White, Splendid Silver, Grandeur Grey, Bluish Black",
        ncap=None, airbags="6",
        safety="automatic emergency braking, lane keep assist, adaptive cruise control, high beam assist, ESP with Hill Hold Assist",
        infotainment="SmartPlay Pro+ (size not stated)", sunroof="not in the official brochure's feature list", adas="ADAS Level 2+ (adaptive cruise, lane keep assist, emergency braking) on the top variant only, per the brochure"),
    "Fronx": dict(
        network="NEXA", url="https://www.nexaexperience.com/fronx", body="SUV", seats="5",
        fuels="Petrol (1.2 litre Dual Jet with Smart Hybrid, 1.0 litre Boosterjet turbo) and S-CNG",
        transmissions="manual, Auto Gear Shift (AGS) or 6-speed automatic with paddle shifters",
        price="Rs 6,94,900", mileage="1.2 litre 21.79 km per litre manual, 22.89 automatic; 1.0 turbo 21.5 manual, 20.01 automatic; CNG 28.51 km per kg",
        boot="308 litres", tank="37 litres petrol (CNG 55 litres water equivalent)", clearance="190 mm, as listed by 91wheels, not stated by Maruti", size="3995 x 1765 x 1550 mm, wheelbase 2520 mm",
        colours="7 base colours (Arctic White, Earthen Brown, Opulent Red, Splendid Silver, Grandeur Grey, Bluish Black, NEXA Blue) in 10 combinations including roof colours",
        ncap=None, airbags="6, front, side and curtain",
        safety="HEARTECT platform, Hill Hold Assist, ABS with EBD, ESP, 360-degree camera, head-up display",
        infotainment="9-inch (22.86 cm) SmartPlay Pro+", sunroof="not in the official brochure's feature list", adas="not in the official brochure's feature list"),
    "Grand Vitara": dict(
        network="NEXA", url="https://www.nexaexperience.com/grand-vitara", body="SUV", seats="5",
        fuels="Strong Hybrid, petrol with Smart Hybrid, and factory S-CNG (Delta and Zeta)",
        transmissions="e-CVT (Strong Hybrid), manual and 6-speed automatic with paddle shifters; ALLGRIP SELECT 4x4 in Alpha and Alpha (O)",
        price="Rs 10,76,500", mileage="Strong Hybrid up to 27.97 km per litre, Smart Hybrid 19.38 to 21.11, CNG 26.6 km per kg",
        boot="265 to 373 litres", tank="45 litres", clearance="210 mm", size="4345 x 1795 x 1645 mm, wheelbase 2600 mm",
        colours="10: NEXA Blue, Arctic White, Splendid Silver, Grandeur Grey, Chestnut Brown, Opulent Red, Midnight Black and 3 dual-tone with a black roof",
        ncap=None, airbags="6, standard (front, side and curtain)",
        safety="Hill Descent Control, Hill Hold Assist, tyre pressure monitoring, 360-degree camera, electronic parking brake, Suzuki TECT platform",
        infotainment="22.86 cm SmartPlay Pro+", sunroof="panoramic sunroof (listed with the ALLGRIP SELECT 4x4 variants)", adas="not in the official brochure's feature list"),
    "XL6": dict(
        network="NEXA", url="https://www.nexaexperience.com/xl6", body="Premium MPV", seats="6",
        fuels="Petrol and factory S-CNG (Zeta)", transmissions="5-speed manual or 6-speed automatic with paddle shifters",
        price="Rs 11,67,300", mileage="20.97 km per litre manual, 20.27 automatic, 26.32 km per kg CNG",
        boot="209 litres behind the third row, 550 litres with it folded, as listed by V3Cars (Sep 2025), not stated by Maruti", tank="45 litres petrol (CNG 60 litres water equivalent)", clearance="180 mm, as listed by V3Cars (Sep 2025), not stated by Maruti", size="4485 x 1775 x 1745 mm, wheelbase 2740 mm",
        colours="10: NEXA Blue, Arctic White, Splendid Silver, Grandeur Grey, Bluish Black, Brave Khaki and Opulent Red (Zeta and Alpha only), plus Splendid Silver, Opulent Red and Brave Khaki with a Bluish Black roof (Alpha+ only)",
        ncap=None, airbags="6, standard",
        safety="360-degree view camera, HEARTECT platform, ESP, Hill Hold Assist, tyre pressure monitoring",
        infotainment="17.78 cm SmartPlay Pro", sunroof="not in the official brochure's feature list", adas="not in the official brochure's feature list"),
    "Jimny": dict(
        network="NEXA", url="https://www.nexaexperience.com/jimny", body="Off-roading SUV", seats="4",
        fuels="Petrol (1.5 litre)", transmissions="5-speed manual or 4-speed automatic; ALLGRIP PRO 4x4 with low-range gears",
        price="Rs 12,69,000", mileage="16.94 km per litre manual, 16.39 automatic",
        boot="211 litres with the rear seat up, 332 litres folded", tank="40 litres", clearance="210 mm",
        size="3985 x 1645 x 1720 mm, wheelbase 2590 mm",
        colours="7 listed: Kinetic Yellow and Sizzling Red (each with a Bluish Black roof), NEXA Blue, Bluish Black, Granite Gray, Pearl Arctic White, and Sizzling Red (Zeta only)",
        ncap=None, airbags="6, standard across all variants",
        safety="Hill Hold Assist, Hill Descent Control, brake limited slip differential",
        infotainment="touchscreen (size not stated)", sunroof="not in the official brochure's feature list", adas="not in the official brochure's feature list"),
    "Invicto": dict(
        network="NEXA", url="https://www.nexaexperience.com/invicto", body="Premium MPV", seats="7 or 8 (Zeta+), 7 (Alpha+)",
        fuels="Strong Hybrid (2.0 litre)", transmissions="e-CVT",
        price="Rs 25,27,400", mileage="23.24 km per litre",
        boot=None, tank=None, clearance=None, size=None,
        colours="4: NEXA Blue (Celestial), Stellar Bronze, Majestic Silver, Mystic White",
        ncap="5-star Bharat NCAP (September 2025)", airbags="6 (front, side and curtain)",
        safety="360-degree view camera, Suzuki Connect with e-Call button, tyre pressure monitoring",
        infotainment="SmartPlay Magnum+ (size not stated)", sunroof="panoramic sunroof on Alpha+", adas=None),
    "e VITARA": dict(
        network="NEXA", url="https://www.nexaexperience.com/e-vitara", body="Electric SUV", seats="5",
        fuels="Electric (no petrol)", transmissions="Electric drive (four drive modes: Eco, Normal, Sports, Snow)",
        price="about Rs 16.19 lakh", mileage="ARAI certified range 543 km (61 kWh battery)",
        boot=None, tank="49 kWh (Delta, 440 km certified range) or 61 kWh (Zeta and Alpha, 543 km) battery; DC fast charge 10 to 80 percent in about 45 minutes", clearance=None,
        size="4275 x 1800 x 1640 mm, wheelbase 2700 mm, turning radius 5.2 m (web brochure)",
        colours="10: 4 dual-tone and 6 single-tone, including Arctic White, Splendid Silver, NEXA Blue, Land Breeze Green, Opulent Red",
        ncap="5-star Bharat NCAP for adult and child protection (December 2025)", airbags="7, including a driver knee airbag",
        safety="ESP, rear camera, parking sensors, acoustic vehicle alerting system",
        infotainment="25.65 cm (10.1-inch) display", sunroof="sunroof with fixed glass", adas="ADAS Level 2 with 15 plus features"),
}

NOT_STATED = "not stated on Maruti's official page or brochure"


def value(model: str, key: str) -> str:
    v = MODELS[model].get(key)
    return v if v else NOT_STATED


def missing(model: str) -> list[str]:
    """Labels of the fields the official page does not state (what the dealer has to confirm)."""
    m = MODELS[model]
    return [label for key, label in FIELDS if not m.get(key)]


def entry_answer(model: str) -> str:
    m = MODELS[model]
    parts = []
    d = DETAILS.get(model, {})
    if d.get("price_range"):
        parts.append(f"Price: {d['price_range']}.")
    if d.get("engine"):
        parts.append(f"Engine: {d['engine']}.")
    if d.get("highlights"):
        parts.append("Highlight features: " + ", ".join(d["highlights"]) + ".")
    for key, label in FIELDS:
        if m.get(key):
            parts.append(f"{label}: {m[key]}.")
    gaps = [label.lower() for key, label in FIELDS if not m.get(key)]
    tail = ""
    if m.get("conflicts"):
        tail += " The official page gives conflicting values for " + "; ".join(m["conflicts"]) + ", so the dealer will confirm."
    if gaps:
        tail += " Not stated on Maruti's official page or brochure: " + ", ".join(gaps) + ". The dealer will confirm these."
    return f"Facts for the {model} ({m['network']} showroom). " + " ".join(parts) + tail


def kb_entries() -> list[tuple[str, str, str, dict]]:
    """(question, answer, source, meta) for every model, ready for the knowledge base."""
    out = []
    for name, m in MODELS.items():
        out.append((
            f"What are the specifications, features, colours, seats, boot space and safety rating of the {name}?",
            entry_answer(name),
            f"{sources(name)} (fetched 6 Dec 2026)",
            {"category": "specs", "models": name, "type": "official", "verified": VERIFIED, "status": "approved"},
        ))
    return out


def comparison(a: str, b: str) -> list[tuple[str, str, str]]:
    """Rows of (label, value for a, value for b) from verified facts only."""
    labels = dict(FIELDS)
    rows = [(labels[k], value(a, k), value(b, k)) for k in COMPARE_FIELDS]
    extra = []
    for label, key in (("Price range", "price_range"), ("Engine", "engine")):
        extra.append((label, DETAILS[a].get(key) or NOT_STATED, DETAILS[b].get(key) or NOT_STATED))
    hl = lambda m: ", ".join(DETAILS[m]["highlights"][:4]) or NOT_STATED  # noqa: E731
    extra.append(("Highlight features", hl(a), hl(b)))
    return rows[:6] + extra[:2] + rows[6:] + extra[2:]
