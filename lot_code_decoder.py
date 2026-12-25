"""
Lot Code Decoder for IPPS
Supports: Procter & Gamble (P&G), Georgia Pacific (GP), Kimberly-Clark, and Private Labels

"""

from datetime import datetime, timedelta
import re
import calendar

# ---------------------------------------------------------------------------
# Brand → Manufacturer mapping
# Dictionary to map the brands to the manufacturers 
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
# P&G plant identifiers (longer codes checked first to avoid partial matches)
# Simple Dictionary composed of tuples that can be expanded with more plants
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
    ("X",    "Oxnard"),
    ("C",    "Cape Girardeau"),
    ("M",    "Mehoopany"),
    ("A",    "Albany"),
]

# ---------------------------------------------------------------------------
# Georgia Pacific plant identifiers
# Simple dictionary with plants matched to identifiers for GP
# ---------------------------------------------------------------------------
GP_PLANTS = {
    "PAL": "Palatka",
    "CRO": "Crossett",
    "SAV": "Savannah",
    "NAH": "Naheola",
    "PLT": "Plattsburgh",
    "PTH": "Port Hudson",
    "COP": "COP",
    "GB":  "Green Bay",
    "HAL": "Halsey",
    "WAU": "Wauna",
    "MSK": "Muskogee",
}

# ---------------------------------------------------------------------------
# Kimberly Clark plant identifiers (longer codes checked first to avoid partial matches)
# Simple Dictionary composed of tuples that can be expanded with more plants
# ---------------------------------------------------------------------------
KC_PLANTS = [
    ("NM", "New Milford"),
    ("N", "New Milford"),
    ("MO", "Mobile"),
    ("MT", "Marinette"),
    ("CE", "Chester"),
    ("C",  "Chester"),
    ("HV", "Canada"),
    ("H",  "Canada"),
    ("R",  "Mexico"),
    ("BI", "Beach Island"),
    ("BA", "Mexico"),
    ("B",  "Beach Island"),
    ("JE", "Jenks"),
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
        raise ValueError(f"P&G lot code too short: '{lot_code}'")

    # Year: first digit
    year_digit = code[0]
    if not year_digit.isdigit():
        raise ValueError(f"Expected digit for year, got '{year_digit}'")
    year = 2020 + int(year_digit)  # 4→2024, 5→2025, etc.

    # Julian date: next 3 digits
    julian_str = code[1:4]
    if not julian_str.isdigit():
        raise ValueError(f"Expected 3-digit Julian date, got '{julian_str}'")
    julian_day = int(julian_str)
    produced = datetime(year, 1, 1) + timedelta(days=julian_day - 1)

    # Plant: remaining characters — skip any leading non-letter characters
    # (e.g. an extra digit between the date and the plant code) before
    # matching identifiers.
    # Try the raw remainder first so numeric identifiers like "4555" can
    # match before the leading digits are stripped away.
    # Ignore whitespace between groups (e.g. "6246 455500 1855").
    remainder = re.sub(r'\s+', '', code[4:])
    letter_match = re.match(r'^[^A-Za-z]*([A-Za-z].*)$', remainder)
    plant_source = letter_match.group(1) if letter_match else remainder

    plant = None
    for source in (remainder, plant_source):
        for identifier, plant_name in PG_PLANTS:
            if source.startswith(identifier):
                plant = plant_name
                break
        if plant:
            break

    if plant is None:
        raise ValueError(f"Unknown P&G plant identifier: '{plant_source}' in code '{lot_code}'")
    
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
        raise ValueError(f"GP lot code too short: '{lot_code}'")

    # Date: first 6 digits — MMDDYY
    date_str = code[:6]
    if not date_str.isdigit():
        raise ValueError(f"Expected 6-digit date (MMDDYY), got '{date_str}'")
    produced = datetime.strptime(date_str, "%m%d%y")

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
        raise ValueError(f"Unknown Georgia Pacific plant identifier: '{remainder[:3]}' in code '{lot_code}'")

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
        raise ValueError(f"Could not find plant letter(s) in Kimberly-Clark code: '{lot_code}'")

    letters, remainder = match.groups()

    plant = None
    matched_identifier = None
    for identifier, plant_name in KC_PLANTS:
        if letters.startswith(identifier):
            plant = plant_name
            matched_identifier = identifier
            break

    if plant is None:
        raise ValueError(f"Unknown Kimberly-Clark plant letters: '{letters}'")
    if letters != matched_identifier:
        raise ValueError(f"Unexpected characters after plant code '{matched_identifier}' in Kimberly-Clark code: '{lot_code}'")

    if len(remainder) < 4:
        raise ValueError(f"Kimberly-Clark date portion too short: '{remainder}'")

    if remainder[0] in ("2", "3"):
        year_str = remainder[0:2]
        year = 2000 + int(year_str)
        julian_str = remainder[2:5]
    else:
        year_str = remainder[0]
        year = 2020 + int(year_str)
        julian_str = remainder[1:4]

    if not julian_str.isdigit() or len(julian_str) != 3:
        raise ValueError(f"Could not parse Julian date from Kimberly-Clark code: '{remainder}'")

    julian_day = int(julian_str)
    if not (1 <= julian_day <= 366):
        raise ValueError(f"Invalid Julian day '{julian_str}' in Kimberly-Clark code: '{lot_code}'")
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
        raise ValueError(f"Could not find plant letter in Kimberly-Clark code: '{code}'")

    letters = match.group(1)
    plant = None
    for identifier, plant_name in KC_PLANTS:
        if letters.startswith(identifier):
            plant = plant_name
            break
    if plant is None:
        plant = f"Unknown ('{letters}')"

    # Date: pulls out the DD/MM/YY chunk wherever it sits in the string
    date_match = re.search(r'(\d{1,2})/(\d{1,2})/(\d{2})', code)
    if not date_match:
        raise ValueError(f"Could not find a date in Kimberly-Clark Mexico code: '{code}'")

    day, month, year = date_match.groups()
    try:
        produced = datetime.strptime(f"{day}/{month}/{year}", "%d/%m/%y")
    except ValueError:
        
        raise ValueError(f"Invalid date '{date_match.group(0)}' in code: '{code}'")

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

class NotALotCode(ValueError):
    """The code can't be a lot code we know, and no typo fix would make it
    one, so it fails without trying look-alike swaps or the AI."""


# A plain printed date, optionally with a time: "12.20.25 09:35",
# "12/20/25", "12-20-2025 9:35:08". Some store brands print this instead
# of a lot code. It isn't a private-label format we know (real Sofidel
# codes are a longer run of digits with the date in the middle), and
# reading it as Sofidel gives a wrong date (12.20.25 came out as 2023).
_PRINTED_DATE = re.compile(r'\d{1,2}([./-])\d{1,2}\1\d{2}(?:\d{2})?(?:\s+\d{1,2}:\d{2}(?::\d{2})?)?')


def get_pl_manufacturer(lot_code: str) -> str | None:
    code = lot_code.strip()

    # Kruger: starts with SHMD, SLMD, EMD, or MMD
    if code.startswith(("SHMD", "SLMD", "EMD", "MMD")):
        return "Kruger"

    # First Quality: starts with LH or AN
    if code.startswith(("LH", "AN")):
        return "First Quality"

    # Clearwater: starts with one of the known plant combos
    if code.startswith(CLEARWATER_PLANTS):
        return "Clearwater"

    # Irving: no letters except exactly one trailing letter; anything else
    # (digits, spaces, colons, semicolons, periods, ...) is allowed before it
    if re.fullmatch(r'[^A-Za-z]+[A-Za-z]', code):
        return "Irving"

     # Sofidel: digits, periods, spaces, colons, optionally ending in a
    # single trailing letter+digits batch/line code (e.g. "S1883", "S1884")
    # — confirmed as a legitimate suffix on real Sofidel codes, not a typo.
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
    if _PRINTED_DATE.fullmatch(lot_code.strip()):
        raise NotALotCode(
            f"'{lot_code}' looks like a printed date and time, not a private-label lot code "
            "format we know. Check the photo for the real lot code.")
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
        raise ValueError(f"Could not identify private label manufacturer for code: '{lot_code}'")


def decode_time_kruger(lot_code: str, reference_date: datetime) -> dict:
    code = lot_code.strip().replace(" ", "")

    # Try a recognizable 4-digit year (20XX) first, so a fully-written year
    # like "2026" isn't truncated to just its first two digits ("20").
    match = re.match(r'^(SHMD|SLMD|EMD|MMD)(\d{3})((?:20\d{2})|\d{2})', code)
    if not match:
        raise ValueError(f"Could not parse Kruger lot code: '{lot_code}'")

    plant, julian_str, year_str = match.groups()
    julian_day = int(julian_str)
    year = int(year_str) if len(year_str) == 4 else 2000 + int(year_str)

    if not (1 <= julian_day <= 366):
        raise ValueError(f"Invalid Julian day '{julian_str}' in Kruger code: '{lot_code}'")
    if not (2020 <= year <= 2030):
        raise ValueError(f"Implausible year '{year_str}' in Kruger code: '{lot_code}'")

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

    # Try a recognizable 4-digit year (20XX) first, so a fully-written year
    # like "2026" isn't truncated to just its first two digits ("20"). Falls
    # back to a plain 2-digit year — this also protects against run-together
    # trailing digits (e.g. "...DEC252222") being misread as part of the year.
    date_match = re.search(r'(\d{2})\s?([A-Za-z]{3})\s?((?:20\d{2})|\d{2})', code)
    if not date_match:
        raise ValueError(f"Could not find a date in First Quality code: '{lot_code}'")

    day, month_abbr, year_str = date_match.groups()
    monthIdx = MONTHS_ABBR.index(month_abbr.upper()) if month_abbr.upper() in MONTHS_ABBR else -1
    if monthIdx == -1:
        raise ValueError(f"Could not parse date '{day}{month_abbr}{year_str}' in First Quality code: '{lot_code}'")

    year = int(year_str) if len(year_str) == 4 else 2000 + int(year_str)
    produced = datetime(year, monthIdx + 1, int(day))
    if produced.day != int(day):
        raise ValueError(f"Could not parse date in First Quality code: '{lot_code}'")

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
        raise ValueError(f"Could not find a date in Clearwater code: '{lot_code}'")

    month, day, year = date_match.groups()
    month_int, day_int = int(month), int(day)

    if not (1 <= month_int <= 12):
        raise ValueError(f"Invalid month '{month}' in Clearwater code: '{lot_code}'")
    if not (1 <= day_int <= 31):
        raise ValueError(f"Invalid day '{day}' in Clearwater code: '{lot_code}'")

    date_str = f"{month}/{day}/{year}"
    try:
        produced = datetime.strptime(date_str, "%m/%d/%y")
    except ValueError:
        raise ValueError(f"Invalid date '{date_str}' in Clearwater code: '{lot_code}'")

    _check_date_plausibility(produced, reference_date, lot_code)

    return {
        "manufacturer": "Clearwater",
        "lot_code": lot_code,
        "date_produced": produced.strftime("%B %d, %Y"),
        "age": _age_string(produced, reference_date),
    }

def _decode_ddmmy_digits(lot_code: str, reference_date: datetime, manufacturer: str) -> dict:
    """Shared Sofidel/Irving date decoding. Ignores every non-digit character,
    then reads (1-indexed) digits 5-6 = day, 7-8 = month, 9 = year digit."""
    digits = re.sub(r'[^0-9]', '', lot_code.strip())

    if len(digits) < 9:
        raise ValueError(f"{manufacturer} lot code too short: '{lot_code}'")

    day = int(digits[4:6])
    month = int(digits[6:8])
    year = 2020 + int(digits[8])

    if not (1 <= month <= 12):
        raise ValueError(f"Invalid month '{month}' in {manufacturer} code: '{lot_code}'")
    max_day = calendar.monthrange(year, month)[1]
    if not (1 <= day <= max_day):
        raise ValueError(f"Invalid day '{day}' for month {month} in {manufacturer} code: '{lot_code}'")

    produced = datetime(year, month, day)

    _check_date_plausibility(produced, reference_date, lot_code)

    return {
        "manufacturer": manufacturer,
        "lot_code": lot_code,
        "date_produced": produced.strftime("%B %d, %Y"),
        "age": _age_string(produced, reference_date),
    }

def decode_time_irving(lot_code: str, reference_date: datetime) -> dict:
    # Same date layout as Sofidel; the only difference is the trailing letter.
    if not re.search(r'[A-Za-z]$', lot_code.strip()):
        raise ValueError(f"Irving lot code must end in a letter: '{lot_code}'")
    return _decode_ddmmy_digits(lot_code, reference_date, "Irving")

def decode_time_sofidel(lot_code: str, reference_date: datetime) -> dict:
    return _decode_ddmmy_digits(lot_code, reference_date, "Sofidel")

def _check_date_plausibility(produced: datetime, reference_date: datetime, lot_code: str, max_days_future: int = 0) -> None:
    """Raise if the decoded production date is in the future relative to
    the reference date. Catches cases where a code got misidentified as the
    wrong manufacturer and still produced a valid-looking but nonsensical
    date. (No limit on how old a product can be.)"""
    age_days = (reference_date - produced).days
    if age_days < -max_days_future:
        raise ValueError(
            f"Decoded date {produced.strftime('%B %d, %Y')} is in the future "
            f"relative to the reference date "
            f"({reference_date.strftime('%B %d, %Y')}) — likely a "
            f"misidentified manufacturer or corrupted code: '{lot_code}'"
        )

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

    # Private label codes identify their own manufacturer from the code itself,
    # so they skip the normal BRAND_TO_MANUFACTURER lookup.
    if brand.strip().lower() == "private label":
        return decode_pl(lot_code, reference_date)

    manufacturer = get_manufacturer(brand)
    if manufacturer is None:
        raise ValueError(
            f"Unknown brand '{brand}'. Add it to BRAND_TO_MANUFACTURER or "
            "specify the manufacturer directly."
        )

    if manufacturer == "P&G":
        return decode_pg(lot_code, reference_date)
    elif manufacturer == "Georgia Pacific":
        return decode_gp(lot_code, reference_date)
    elif manufacturer == "Kimberly-Clark":
        return decode_kc(lot_code, reference_date)
    else:
        raise ValueError(f"No decoder implemented for manufacturer '{manufacturer}'")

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
