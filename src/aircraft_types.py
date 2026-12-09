"""
Aircraft type + ICAO wake-turbulence category assignment for FUK (December 2026 timetable;
originally built for June 2023).

No aircraft types are printed in the timetable, so we assign them with a
documented FLEET-BASED HEURISTIC (grounded in published JAL/ANA/LCC fleet
facts; extended Dec 2026 for new FUK operators), not per-flight scraping. This keeps the study reproducible.

Rule of thumb requested by the user:
    narrow-body jet  -> Medium   (ICAO "M")
    wide-body  jet   -> Heavy    (ICAO "H")
Small regional jets/turboprops are also Medium for separation purposes here
(FUK June 2023 and Dec 2026 have no A380/B747, so there is no "Super/Jumbo" category).

Each flight maps to: (icao_type, wake_category).
  wake_category in {"H", "M"}  (Heavy / Medium)
"""

import re

# --- Wake category constants ------------------------------------------------
HEAVY = "H"   # wide-body
MEDIUM = "M"  # narrow-body / regional

# --- Airlines whose ENTIRE FUK fleet is narrow-body (always Medium) ---------
# SKY=Skymark (737-800), SFJ=StarFlyer (A320), APJ=Peach (A320),
# GK=Jetstar Japan (A320/A321), 9C=Spring (A320), JTA (737-800),
# SNA=Solaseed (737-800), 7C=Jeju (737-800), BX=Air Busan (A321),
# TW=T'way (737-800), LJ=Jin Air (737-800), RS=Air Seoul (A321),
# VZ=Thai Vietjet (A320), VJ=Vietjet (A320/A321), 5J=Cebu (A320/A321),
# FD=Thai AirAsia (A320), AMX=Amakusa (ATR42), ORC=Oriental Air Bridge
# (ATR/DHC), IBX=IBEX (CRJ700), FDA=Fuji Dream (E170/E175).
ALL_NARROWBODY_PREFIXES = {
    "SKY", "SFJ", "APJ", "GK", "9C", "JTA", "SNA", "7C", "BX", "TW",
    "LJ", "RS", "VZ", "VJ", "5J", "FD", "AMX", "ORC", "IBX", "FDA",
    "ADO", "MM", "IT",  # AirDo(737), Peach/MM, Tigerair Taiwan(A320)
    # added for Dec 2026: UO=HK Express (A320/A321), HB=Greater Bay (737),
    # ZE=Eastar Jet (737), RF=Aero K (A320), AK=AirAsia (A320/A321),
    # JX=Starlux (A321neo on FUK)
    "UO", "HB", "ZE", "RF", "AK", "JX",
}

# --- International wide-body operators at FUK (long/medium haul -> Heavy) ----
# SQ(A350/787), TG(A350/777), HA(A330), CA(A330), BR(A330/787),
# CI(A330/A350), CX(A330/350), HX(A330), VN(A321/A350 - route-dependent),
# UA(737 to GUM - Medium!), KE/OZ(A330/777 widebody on some, 737 on others).
# UO (HK Express) removed Dec 2026: all-A320-family fleet, now in the narrow-body set.
# MH (Malaysia Airlines, A330 on KUL-FUK) added Dec 2026.
INTL_WIDEBODY_PREFIXES = {"SQ", "TG", "HA", "CA", "BR", "CI", "CX", "HX", "MU", "KN", "PR", "MH"}

# Route IATA codes that are always long-haul wide-body regardless of carrier.
WIDEBODY_ROUTES = {"SIN", "BKK", "DMK", "HAN", "SGN", "HNL", "HKG", "MFM", "PEK", "PKX", "PVG"}


def _airline_prefix(flight_no):
    """Extract the alpha airline prefix from a flight number, e.g. 'ANA240'->'ANA'."""
    m = re.match(r"([A-Z]+)", flight_no)  # leading letters
    if m:
        return m.group(1)
    # numeric-leading codes like '7C1407', '9C6538', '5J923'
    m = re.match(r"(\d[A-Z])", flight_no)
    return m.group(1) if m else ""


def assign_type(flight_no, sector, iata):
    """
    Return (icao_type, wake_category) for one flight.

    Logic order:
      1. ANA/JAL on Tokyo-Haneda trunk  -> wide-body Heavy (777/787/A350).
      2. ANA/JAL on major trunk (ITM/SPK/OKA) -> 767/787 Heavy.
      3. International wide-body operators or wide-body routes -> Heavy.
      4. Everything else (all LCCs, regional, SKY/SFJ, UA-Guam, KE/OZ 737) -> Medium.
    """
    pfx = _airline_prefix(flight_no)                       # airline code
    num = re.sub(r"\D", "", flight_no)                     # numeric part
    n = int(num) if num else 0

    # 1) ANA/JAL Haneda trunk: these carry the biggest FUK domestic metal.
    if pfx in {"ANA", "JAL"} and iata == "HND":
        return ("B789", HEAVY)                             # 787-9 class widebody

    # 2) ANA/JAL other high-volume trunk routes often get 767/787 widebody.
    if pfx in {"ANA", "JAL"} and iata in {"ITM", "SPK", "OKA"}:
        return ("B763", HEAVY)                             # 767-300 class widebody

    # 3) International long/medium-haul wide-body.
    #    LCC narrowbody carriers always win, even on medium-haul routes
    #    (FD/Thai AirAsia, VJ/Vietjet, VZ/Thai Vietjet, 5J/Cebu, UA-Guam 737).
    if pfx in ALL_NARROWBODY_PREFIXES or pfx in {"UA", "VN"}:
        pass  # fall through to the narrow-body default in step 4
    elif sector == "INT" and (pfx in INTL_WIDEBODY_PREFIXES or iata in WIDEBODY_ROUTES):
        return ("A333", HEAVY)                             # A330-300 class widebody

    # 4) Default: narrow-body / regional -> Medium.
    #    Pick a representative ICAO type for realism in BlueSky.
    if pfx in {"FDA"}:
        return ("E170", MEDIUM)                            # Fuji Dream regional jet
    if pfx in {"IBX"}:
        return ("CRJ7", MEDIUM)                            # IBEX CRJ700
    if pfx in {"ORC"}:
        return ("AT46", MEDIUM)                            # Oriental Air Bridge ATR
    if pfx in {"AMX"}:
        return ("AT45", MEDIUM)                            # Amakusa ATR42
    if pfx in {"SFJ", "APJ", "GK", "9C", "BX", "RS", "VZ", "VJ", "5J", "MM", "IT",
               "UO", "RF", "AK", "JX"}:
        return ("A320", MEDIUM)                            # Airbus narrowbody LCC
    # SKY/JTA/SNA/7C/TW/LJ/ADO/ANA/JAL short domestic default:
    return ("B738", MEDIUM)                                # 737-800 class narrowbody


# Quick self-report of the resulting mix.
if __name__ == "__main__":
    from flight_data import build_flights
    from collections import Counter
    flights = build_flights(include_cancelled=False, daily_only=True)
    cat = Counter()
    typ = Counter()
    for f in flights:
        t, w = assign_type(f.flight_no, f.sector, f.iata)
        cat[w] += 1
        typ[t] += 1
    total = sum(cat.values())
    print(f"Daily-operating movements classified: {total}")
    for w in ("H", "M"):
        print(f"  {w}: {cat[w]}  ({100*cat[w]/total:.1f}%)")
    print("By ICAO type:", dict(typ))
