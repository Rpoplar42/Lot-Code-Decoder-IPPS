"""
Lot Code Decoder for IPPS
Supports: Procter & Gamble (P&G), Georgia Pacific (GP), Kimberly-Clark, and Private Labels

"""

from datetime import datetime, timedelta
import re
import calendar

# ---------------------------------------------------------------------------
# Brand → Manufacturer mapping
# ---------------------------------------------------------------------------
BRAND_TO_MANUFACTURER = {
    # P&G brands
    "bounty":       "P&G",
    "charmin":      "P&G",
    "puffs":        "P&G",
    "vicks":        "P&G",
    "tide":         "P&G",
    "pampers":      "P&G",
    # Georgia Pacific brands
    "sparkle":      "Georgia Pacific",
    "angel soft":   "Georgia Pacific",
    "quilted northern": "Georgia Pacific",
    "brawny":       "Georgia Pacific",
    "dixie":        "Georgia Pacific",
    "vanity fair":  "Georgia Pacific",
    #Kimberly Clark brands
    "kleenex":      "Kimberly-Clark",
    "scott":        "Kimberly-Clark",
    "cottonelle":   "Kimberly-Clark",
    "viva":         "Kimberly-Clark",
    "huggies":      "Kimberly-Clark",
    "pull-ups":     "Kimberly-Clark",
    "goodnites":    "Kimberly-Clark",
    "poise":        "Kimberly-Clark",
    "depend":       "Kimberly-Clark",
    "kotex":        "Kimberly-Clark",
}

# ---------------------------------------------------------------------------
# P&G plant identifiers 
# ---------------------------------------------------------------------------
PG_PLANTS = [
    ("U019", "Oxnard"),
    ("U017", "Cape Girardeau"),
    ("U020", "Green Bay"),
    ("U011", "Mehoopany"),
    ("U018", "Albany"),
    ("4555", "Box Elder"),
    ("XX",   "Oxnard"),
    ("BE",   "Box Elder"),
    ("GB",   "Green Bay"),
    ("C",    "Cape Girardeau"),
    ("M",    "Mehoopany"),
    ("A",    "Albany"),
]

# ---------------------------------------------------------------------------
# Georgia Pacific plant identifiers
# ---------------------------------------------------------------------------
GP_PLANTS = {
    "PAL": "Palatka",
    "CRO": "Crossett",
    "SAV": "Savannah",
    "NAH": "Naheola",
    "PLT": "Plattsburgh",
    "PTH": "Port Hudson",
    "COP": "COP (Unknown)",
    "GB":  "Green Bay",
    "HAL": "Halsey",
    "WAU": "Wauna",
    "MSK": "Muskogee",
}

# ---------------------------------------------------------------------------
# Kimberly Clark plant identifiers 
# ---------------------------------------------------------------------------
KC_PLANTS = [
    ("MO", "Mobile"),
    ("MT", "Marinette"),
    ("C",  "Chester"),
    ("H",  "Canada"),
    ("R",  "Mexico"),
    ("BI", "Beach Island"),
    ("B",  "Beach Island"),
    ("J",  "Jenks"),
]
    
MONTHS_ABBR = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def get_manufacturer(brand: str) -> str | None:
    return BRAND_TO_MANUFACTURER.get(brand.strip().lower())


def _age_string(produced: datetime, reference: datetime) -> str:
    delta = reference - produced
    days = delta.days
    if days < 0:
        return f"{abs(days)} day(s) in the future"
    if days == 0:
        return "produced today"
    weeks, rem = divmod(days, 7)
    if days < 7:
        return f"{days} day(s) old"
    if weeks < 8:
        return f"{weeks} week(s), {rem} day(s) old"
    months = days // 30
    return f"~{months} month(s) old ({days} days)"


# ---------------------------------------------------------------------------
# P&G decoder, takes in the lot code and the reference date
# ---------------------------------------------------------------------------

def decode_pg(lot_code: str, reference_date: datetime) -> dict:
    code = lot_code.strip()

    if len(code) < 4:
        raise ValueError("Unknown")

    # Year: first digit
    year_digit = code[0]
    if not year_digit.isdigit():
        raise ValueError("Unknown")
    year = 2020 + int(year_digit)

    # Julian date: next 3 digits
    julian_str = code[1:4]
    if not julian_str.isdigit():
        raise ValueError("Unknown")
    julian_day = int(julian_str)
    produced = datetime(year, 1, 1) + timedelta(days=julian_day - 1)

    remainder = code[4:]
    letter_match = re.match(r'^[^A-Za-z]*([A-Za-z].*)$', remainder)
    plant_source = letter_match.group(1) if letter_match else remainder

    plant = None
    for identifier, plant_name in PG_PLANTS:
        if plant_source.startswith(identifier):
            plant = plant_name
            break

    if plant is None:
        raise ValueError("Unknown")
    
    _check_date_plausibility(produced, reference_date, lot_code)

    return {
        "manufacturer": "Procter & Gamble",
        "lot_code": lot_code,
        "date_produced": produced.strftime("%B %d, %Y"),
        "plant": plant,
        "age": _age_string(produced, reference_date),
    }


# ---------------------------------------------------------------------------
# Georgia Pacific decoder
# ---------------------------------------------------------------------------

def decode_gp(lot_code: str, reference_date: datetime) -> dict:
    code = lot_code.strip()
    code = lot_code.replace(" ", "")

    if len(code) < 6:
        raise ValueError("Unknown")

    # Date: first 6 digits — MMDDYY
    date_str = code[:6]
    if not date_str.isdigit():
        raise ValueError("Unknown")
    try:
        produced = datetime.strptime(date_str, "%m%d%y")
    except ValueError:
        raise ValueError("Unknown")

    # Plant: next 2–3 letters
    remainder = code[6:].upper()
    plant = None
    # Try 3-letter codes first, then 2-letter
    for length in (3, 2):
        candidate = remainder[:length]
        if candidate in GP_PLANTS:
            plant = GP_PLANTS[candidate]
            break

    if plant is None:
        raise ValueError("Unknown")

    _check_date_plausibility(produced, reference_date, lot_code)

    return {
        "manufacturer": "Georgia Pacific",
        "lot_code": lot_code,
        "date_produced": produced.strftime("%B %d, %Y"),
        "plant": plant,
        "age": _age_string(produced, reference_date),
    }

# ---------------------------------------------------------------------------
# Kimberly Clark decoder
# ---------------------------------------------------------------------------

def decode_kc(lot_code: str, reference_date: datetime) -> dict:
    code = lot_code.strip()
    code = code.replace(" ", "")

    if "/" in code:
        return _decode_kc_mexico(code, reference_date)

    match = re.match(r'^([A-Za-z]+)(.*)$', code)
    if not match:
        raise ValueError("Unknown")

    letters, remainder = match.groups()

    plant = None
    matched_identifier = None
    for identifier, plant_name in KC_PLANTS:
        if letters.startswith(identifier):
            plant = plant_name
            matched_identifier = identifier
            break

    if plant is None:
        raise ValueError("Unknown")
    if letters != matched_identifier:
        raise ValueError("Unknown")

    if len(remainder) < 4:
        raise ValueError("Unknown")

    if remainder[0] in ("2", "3"):
        year_str = remainder[0:2]
        year = 2000 + int(year_str)
        julian_str = remainder[2:5]
    else:
        year_str = remainder[0]
        year = 2020 + int(year_str)
        julian_str = remainder[1:4]

    if not julian_str.isdigit() or len(julian_str) != 3:
        raise ValueError("Unknown")

    julian_day = int(julian_str)
    if not (1 <= julian_day <= 366):
        raise ValueError("Unknown")
    produced = datetime(year, 1, 1) + timedelta(days=julian_day - 1)

    _check_date_plausibility(produced, reference_date, lot_code)

    return {
        "manufacturer": "Kimberly-Clark",
        "lot_code": lot_code,
        "date_produced": produced.strftime("%B %d, %Y"),
        "plant": plant,
        "age": _age_string(produced, reference_date),
    }

def _decode_kc_mexico(code: str, reference_date: datetime) -> dict:
    match = re.match(r'^([A-Za-z]+)', code)
    if not match:
        raise ValueError("Unknown")

    letters = match.group(1)
    plant = None
    matched_identifier = None
    for identifier, plant_name in KC_PLANTS:
        if letters.startswith(identifier):
            plant = plant_name
            matched_identifier = identifier
            break

    if plant is None:
        raise ValueError("Unknown")
    if letters != matched_identifier:
        raise ValueError("Unknown")

    date_match = re.search(r'(\d{1,2})/(\d{1,2})/(\d{2})', code)
    if not date_match:
        raise ValueError("Unknown")

    day, month, year = date_match.groups()
    try:
        produced = datetime.strptime(f"{day}/{month}/{year}", "%d/%m/%y")
    except ValueError:
        raise ValueError("Unknown")

    _check_date_plausibility(produced, reference_date, code)

    return {
        "manufacturer": "Kimberly-Clark",
        "lot_code": code,
        "date_produced": produced.strftime("%B %d, %Y"),
        "plant": plant,
        "age": _age_string(produced, reference_date),
    }

# ---------------------------------------------------------------------------
# Private Label manufacturer identification
# ---------------------------------------------------------------------------

CLEARWATER_PLANTS = ("LE BRT", "SH BHT", "SH HHT", "EL BRT", "LV BRT")

def get_pl_manufacturer(lot_code: str) -> str | None:
    code = lot_code.strip()

    # Kruger: starts with SHMD, EMD, or MMD
    if code.startswith(("SHMD", "EMD", "MMD")):
        return "Kruger"

    # First Quality: starts with LH or AN
    if code.startswith(("LH", "AN")):
        return "First Quality"

    # Clearwater: starts with one of the known plant combos
    if code.startswith(CLEARWATER_PLANTS):
        return "Clearwater"

    # Irving: all digits with exactly one trailing letter
    if re.fullmatch(r'\d+[A-Za-z]', code):
        return "Irving"

     # Sofidel: digits, periods, spaces, colons, optionally ending in a
    # single trailing letter+digits batch/line code (e.g. "S1883", "S1884")
    if re.fullmatch(r'[\d.\s:]+(?:\s?[A-Za-z]\d{2,4})?', code):
        return "Sofidel"

    # Georgia Pacific: 6-digit date followed by a 2-3 letter plant code
    if re.match(r'^\d{6}\s?[A-Za-z]{2,3}', code):
        return "Georgia Pacific"

    return None


# ---------------------------------------------------------------------------
# Private Label decoder
# ---------------------------------------------------------------------------

def decode_pl(lot_code: str, reference_date: datetime) -> dict:
    pl_manufacturer = get_pl_manufacturer(lot_code)

    if pl_manufacturer == "Georgia Pacific":
        return decode_gp(lot_code, reference_date)
    elif pl_manufacturer == "Kruger":
        return decode_time_kruger(lot_code, reference_date)
    elif pl_manufacturer == "First Quality":
        return decode_time_first_quality(lot_code, reference_date)
    elif pl_manufacturer == "Clearwater":
        return decode_time_clearwater(lot_code, reference_date)
    elif pl_manufacturer == "Irving":
        return decode_time_irving(lot_code, reference_date)
    elif pl_manufacturer == "Sofidel":
        return decode_time_sofidel(lot_code, reference_date)
    else:
        raise ValueError("Unknown")


def decode_time_kruger(lot_code: str, reference_date: datetime) -> dict:
    code = lot_code.strip().replace(" ", "")

    match = re.match(r'^(SHMD|EMD|MMD)(\d{3})((?:20\d{2})|\d{2})', code)
    if not match:
        raise ValueError("Unknown")

    plant, julian_str, year_str = match.groups()
    julian_day = int(julian_str)
    year = int(year_str) if len(year_str) == 4 else 2000 + int(year_str)

    if not (1 <= julian_day <= 366):
        raise ValueError("Unknown")
    if not (2020 <= year <= 2030):
        raise ValueError("Unknown")

    produced = datetime(year, 1, 1) + timedelta(days=julian_day - 1)

    _check_date_plausibility(produced, reference_date, lot_code)

    return {
        "manufacturer": "Kruger",
        "lot_code": lot_code,
        "date_produced": produced.strftime("%B %d, %Y"),
        "age": _age_string(produced, reference_date),
    }

def decode_time_first_quality(lot_code: str, reference_date: datetime) -> dict:
    code = lot_code.strip()
    date_match = re.search(r'(\d{2})\s?([A-Za-z]{3})\s?((?:20\d{2})|\d{2})', code)
    if not date_match:
        raise ValueError("Unknown")

    day, month_abbr, year_str = date_match.groups()
    monthIdx = MONTHS_ABBR.index(month_abbr.upper()) if month_abbr.upper() in MONTHS_ABBR else -1
    if monthIdx == -1:
        raise ValueError("Unknown")

    year = int(year_str) if len(year_str) == 4 else 2000 + int(year_str)
    produced = datetime(year, monthIdx + 1, int(day))
    if produced.day != int(day):
        raise ValueError("Unknown")

    _check_date_plausibility(produced, reference_date, lot_code)

    return {
        "manufacturer": "First Quality",
        "lot_code": lot_code,
        "date_produced": produced.strftime("%B %d, %Y"),
        "age": _age_string(produced, reference_date),
    }

def decode_time_clearwater(lot_code: str, reference_date: datetime) -> dict:
    code = lot_code.strip()

    date_match = re.search(r'(\d{1,2})/(\d{1,2})/(\d{2})', code)
    if not date_match:
        raise ValueError("Unknown")

    month, day, year = date_match.groups()
    month_int, day_int = int(month), int(day)

    if not (1 <= month_int <= 12):
        raise ValueError("Unknown")
    if not (1 <= day_int <= 31):
        raise ValueError("Unknown")

    date_str = f"{month}/{day}/{year}"
    try:
        produced = datetime.strptime(date_str, "%m/%d/%y")
    except ValueError:
        raise ValueError("Unknown")

    _check_date_plausibility(produced, reference_date, lot_code)

    return {
        "manufacturer": "Clearwater",
        "lot_code": lot_code,
        "date_produced": produced.strftime("%B %d, %Y"),
        "age": _age_string(produced, reference_date),
    }

def decode_time_irving(lot_code: str, reference_date: datetime) -> dict:
    code = lot_code.strip()

    match = re.fullmatch(r'(\d+)([A-Za-z])', code)
    if not match:
        raise ValueError("Unknown")

    digits, letter = match.groups()

    if len(digits) < 5:
        raise ValueError("Unknown")

    # digit 1: year digit
    # digits 2-4: 3-digit Julian day
    year_digit = digits[1]
    julian_str = digits[2:5]

    if not year_digit.isdigit() or not julian_str.isdigit():
        raise ValueError("Unknown")

    year = 2020 + int(year_digit)
    julian_day = int(julian_str)

    if not (1 <= julian_day <= 366):
        raise ValueError("Unknown")

    produced = datetime(year, 1, 1) + timedelta(days=julian_day - 1)

    _check_date_plausibility(produced, reference_date, lot_code)

    return {
        "manufacturer": "Irving",
        "lot_code": lot_code,
        "date_produced": produced.strftime("%B %d, %Y"),
        "age": _age_string(produced, reference_date),
    }

def decode_time_sofidel(lot_code: str, reference_date: datetime) -> dict:
    digits = re.sub(r'[^0-9]', '', lot_code.strip())

    if len(digits) < 9:
        raise ValueError("Unknown")

    # digits 4-5: day
    # digits 6-7: month
    # digit 8: year digit
    day = int(digits[4:6])
    month = int(digits[6:8])
    year = 2020 + int(digits[8])

    if not (1 <= month <= 12):
        raise ValueError("Unknown")
    max_day = calendar.monthrange(year, month)[1]
    if not (1 <= day <= max_day):
        raise ValueError("Unknown")

    produced = datetime(year, month, day)

    _check_date_plausibility(produced, reference_date, lot_code)

    return {
        "manufacturer": "Sofidel",
        "lot_code": lot_code,
        "date_produced": produced.strftime("%B %d, %Y"),
        "age": _age_string(produced, reference_date),
    }

def _check_date_plausibility(produced: datetime, reference_date: datetime, lot_code: str, max_days_future: int = 0) -> None:
    age_days = (reference_date - produced).days
    if age_days < -max_days_future:
        raise ValueError("Unknown")

# ---------------------------------------------------------------------------
# Main public interface
# ---------------------------------------------------------------------------

def decode(brand: str, reference_date_str: str, lot_code: str) -> dict:
    try:
        reference_date = datetime.strptime(reference_date_str.strip(), "%m/%d/%Y")
    except ValueError:
        raise ValueError(
            f"Invalid reference date '{reference_date_str}'. Use MM/DD/YYYY format."
        )

    if brand.strip().lower() == "private label":
        return decode_pl(lot_code, reference_date)

    manufacturer = get_manufacturer(brand)
    if manufacturer is None:
        raise ValueError("Unknown")

    if manufacturer == "P&G":
        return decode_pg(lot_code, reference_date)
    elif manufacturer == "Georgia Pacific":
        return decode_gp(lot_code, reference_date)
    elif manufacturer == "Kimberly-Clark":
        return decode_kc(lot_code, reference_date)
    else:
        raise ValueError("Unknown")

def print_result(result: dict) -> None:
    print("-" * 40)
    for key, value in result.items():
        label = key.replace("_", " ").title()
        print(f"  {label:<18} {value}")
    print("-" * 40)


# ---------------------------------------------------------------------------
# Interactive CLI
# ---------------------------------------------------------------------------

KNOWN_BRANDS = sorted(BRAND_TO_MANUFACTURER.keys()) + ["private label"]

def prompt(label: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    value = input(f"  {label}{suffix}: ").strip()
    return value if value else default


def cli():
    print("\n" + "=" * 50)
    print("  IPPS Lot Code Decoder")
    print("=" * 50)
    print(f"  Known brands: {', '.join(KNOWN_BRANDS)}")
    print("  Type 'quit' or 'q' at any prompt to exit.")
    print("  Press Enter with no input to re-use the last reference date.")
    print("=" * 50)

    last_date = datetime.today().strftime("%m/%d/%Y")

    while True:
        print()

        # Brand
        brand = prompt("Brand")
        if brand.lower() in ("quit", "q", ""):
            break

        # Reference date (default = last used or today)
        date_input = prompt("Reference date (MM/DD/YYYY)", default=last_date)
        if date_input.lower() in ("quit", "q"):
            break
        last_date = date_input  # remember for next round

        # Lot code
        lot_code = prompt("Lot code")
        if lot_code.lower() in ("quit", "q", ""):
            break

        # Decode
        try:
            result = decode(brand, last_date, lot_code)
            print()
            print_result(result)
        except (ValueError, NotImplementedError) as e:
            print(f"\n  ⚠  Error: {e}")

        # Ask to decode another code for the same brand/date
        while True:
            another = input("\n  Decode another lot code for the same brand & date? (y/n): ").strip().lower()
            if another == "y":
                lot_code = prompt("Lot code")
                if lot_code.lower() in ("quit", "q", ""):
                    break
                try:
                    result = decode(brand, last_date, lot_code)
                    print()
                    print_result(result)
                except (ValueError, NotImplementedError) as e:
                    print(f"\n  ⚠  Error: {e}")
            else:
                break

    print("\n  Goodbye!\n")


if __name__ == "__main__":
    cli()
