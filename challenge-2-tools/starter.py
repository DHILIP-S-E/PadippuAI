"""
PadippuAI — Challenge 2: College & Scholarship Tools (Nova Pro + 8 tools)

Real problem:
  After 12th, a Tamil student has ~30 days to make a high-stakes decision:
  which college, which branch, which scholarships to apply for, which
  deadlines to hit. The information is fragmented across portals.

What this challenge does:
  Wires 8 tools that the agent can compose — mostly deterministic + 2 live:
    1. predict_eligible_colleges  — TNEA 2024 cutoffs CSV
    2. match_scholarships         — scholarships.json eligibility rules
    3. estimate_fee               — per-year fee estimate by college type
    4. distance_from_home         — straight-line distance
    5. upcoming_deadlines         — sorted deadlines for matched schemes
    6. get_nirf_rank              — NIRF 2024 rank lookup (CSV)
    7. lookup_pincode             — LIVE api.postalpincode.in (free, no key)
    8. verify_ifsc                — LIVE ifsc.razorpay.com (free, no key)

Plus the built-in `calculator` from strands_tools.

Run:
  pip install strands-agents strands-agents-tools requests python-dotenv
  aws configure
  python starter.py
"""

import os
import sys
import csv
import json
import math
from datetime import date
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "..", ".env"))
os.environ["BYPASS_TOOL_CONSENT"] = "true"
sys.stdout.reconfigure(encoding="utf-8")

from strands import Agent, tool
from strands_tools import calculator  # built-in tool — shows built-in vs custom contrast

MODEL = "us.amazon.nova-pro-v1:0"
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# ----------------------------------------------------------------------
# Load static datasets once
# ----------------------------------------------------------------------

with (DATA_DIR / "tnea_cutoffs.csv").open(encoding="utf-8") as f:
    CUTOFFS = list(csv.DictReader(f))

SCHOLARSHIPS = json.loads((DATA_DIR / "scholarships.json").read_text(encoding="utf-8"))["schemes"]

with (DATA_DIR / "nirf_engineering_2024.csv").open(encoding="utf-8") as f:
    NIRF = list(csv.DictReader(f))

# Approx district coordinates (lat, lon) for straight-line distance
DISTRICT_COORDS = {
    "chennai": (13.08, 80.27), "madurai": (9.92, 78.12), "coimbatore": (11.02, 76.96),
    "trichy": (10.79, 78.70), "tiruchirappalli": (10.79, 78.70), "salem": (11.66, 78.15),
    "tirunelveli": (8.71, 77.76), "erode": (11.34, 77.72), "vellore": (12.92, 79.13),
    "kanchipuram": (12.83, 79.71), "tiruvallur": (13.14, 79.91), "sivaganga": (9.85, 78.48),
    "virudhunagar": (9.58, 77.96), "ramanathapuram": (9.37, 78.83),
    "kovilpatti": (9.17, 77.87), "krishnagiri": (12.52, 78.21),
}

# Per-year fee estimates (INR) by college type, based on TN govt 2024 fee structure
FEE_TABLE = {
    "Anna University": 50000,             # govt
    "Government College": 35000,
    "Anna University Regional": 50000,
    "self_financing_premium": 150000,     # TCE, PSG, SSN, CIT
    "self_financing_standard": 90000,     # most private colleges
}


def _premium_colleges() -> set[str]:
    return {
        "Thiagarajar College of Engineering",
        "PSG College of Technology",
        "SSN College of Engineering",
        "Coimbatore Institute of Technology",
        "Mepco Schlenk Engineering College",
    }


def _classify_college(name: str) -> str:
    if name.startswith("Anna University - "):
        return "Anna University"
    if name.startswith("Anna University Regional"):
        return "Anna University Regional"
    if name.startswith("Government College"):
        return "Government College"
    if name in _premium_colleges():
        return "self_financing_premium"
    return "self_financing_standard"


# ----------------------------------------------------------------------
# Tools
# ----------------------------------------------------------------------

@tool
def predict_eligible_colleges(tnea_marks: float, category: str, branch_code: str = "CSE", limit: int = 10) -> str:
    """List TN engineering colleges where this student's TNEA marks are at or
    above the 2024 closing cutoff for the requested branch and category.

    Args:
        tnea_marks: Student's TNEA aggregate score on a 0-200 scale.
        category: One of OC, BC, BCM, MBC, SC, ST.
        branch_code: Branch code (CSE, ECE, IT, EEE, MECH, CIVIL). Default CSE.
        limit: Maximum number of colleges to return.
    """
    cat_col = f"category_{category.upper()}"
    branch_code = branch_code.upper()
    rows = []
    for r in CUTOFFS:
        if r["branch_code"] != branch_code:
            continue
        if cat_col not in r:
            continue
        try:
            cutoff = float(r[cat_col])
        except (ValueError, KeyError):
            continue
        if tnea_marks >= cutoff:
            rows.append((float(r[cat_col]), r["college_name"], r["district"], r["branch"]))
    rows.sort(key=lambda x: -x[0])
    rows = rows[:limit]
    if not rows:
        return (f"No {branch_code} colleges where marks {tnea_marks} clear the "
                f"{category} 2024 cutoff. Consider a lower-demand branch or wider search.")
    out = [f"Eligible {branch_code} colleges for {category} at {tnea_marks} marks (TNEA 2024 cutoffs):"]
    for cutoff, name, district, branch in rows:
        out.append(f"  cutoff={cutoff:5.1f}  {name}  ({district})")
    out.append(f"\nTotal: {len(rows)} option(s). 2024 data — actual 2026 cutoffs may shift +/- 2-3 points.")
    return "\n".join(out)


@tool
def match_scholarships(category: str, family_income: int, marks_percent: float,
                      gender: str = "O", first_graduate: bool = False,
                      minority: bool = False, disability_percent: int = 0) -> str:
    """Return scholarships the student qualifies for based on bundled NSP/AICTE/TN rules.

    Args:
        category: OC, BC, BCM, MBC, SC, or ST.
        family_income: Annual family income in INR.
        marks_percent: Class 12 marks as a percentage (0-100).
        gender: M, F, or O.
        first_graduate: True if student is first in family to attend college.
        minority: True if from a religious minority community.
        disability_percent: 0 if no disability, else certified percentage.
    """
    matches = []
    for s in SCHOLARSHIPS:
        e = s["eligibility"]
        if "categories" in e and category.upper() not in e["categories"]:
            continue
        if "gender" in e and gender.upper() != e["gender"]:
            continue
        if "max_family_income_inr" in e and family_income > e["max_family_income_inr"]:
            continue
        if "min_marks_percent" in e and marks_percent < e["min_marks_percent"]:
            continue
        if e.get("first_graduate_in_family") and not first_graduate:
            continue
        if e.get("religion_minority") and not minority:
            continue
        if "disability_percent_min" in e and disability_percent < e["disability_percent_min"]:
            continue
        matches.append(s)

    if not matches:
        return "No scholarships matched the supplied profile."
    total = sum((s.get("amount_inr_per_year") or 0) for s in matches)
    lines = [f"{len(matches)} scholarship(s) matched. Total cash value: INR {total:,}/yr"]
    for s in matches:
        amt = s.get("amount_inr_per_year")
        benefit = (f"INR {amt:,}/yr" if amt else (s.get("fee_waiver") or s.get("loan_subsidy") or "benefit"))
        lines.append(f"  [{s['id']}] {s['name']}")
        lines.append(f"      benefit: {benefit}    deadline: {s['deadline_mmdd']}")
        lines.append(f"      docs: {', '.join(s['documents'])}")
    return "\n".join(lines)


@tool
def estimate_fee(college_name: str) -> str:
    """Estimate annual tuition fee in INR for a TN engineering college.

    Args:
        college_name: Exact college name as shown in cutoff results.
    """
    kind = _classify_college(college_name)
    fee = FEE_TABLE[kind]
    note = {
        "Anna University": "Govt — lowest fee. Hostel ~INR 25-35k/yr extra.",
        "Government College": "Govt — lowest fee. Hostel ~INR 20-30k/yr extra.",
        "Anna University Regional": "Govt regional campus. Hostel ~INR 25-35k/yr extra.",
        "self_financing_premium": "Self-financing premium. Includes some hostel/mess in some cases.",
        "self_financing_standard": "Self-financing. Hostel typically INR 60-90k/yr extra.",
    }[kind]
    return f"{college_name}\n  Estimated tuition: INR {fee:,}/yr\n  {note}"


@tool
def distance_from_home(home_district: str, college_district: str) -> str:
    """Straight-line distance in km between the student's home district and the
    college's district. Approximate; not road distance.

    Args:
        home_district: Student's home district name in Tamil Nadu.
        college_district: District where the college is located.
    """
    a = DISTRICT_COORDS.get(home_district.lower())
    b = DISTRICT_COORDS.get(college_district.lower())
    if not a or not b:
        return f"Unknown district. Known: {sorted(DISTRICT_COORDS)}"
    lat1, lon1 = math.radians(a[0]), math.radians(a[1])
    lat2, lon2 = math.radians(b[0]), math.radians(b[1])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
    km = 2 * 6371 * math.asin(math.sqrt(h))
    return f"{home_district} -> {college_district}: ~{km:.0f} km (straight line)."


@tool
def upcoming_deadlines(within_days: int = 90) -> str:
    """List scholarship deadlines in the next N days, sorted by urgency.

    Args:
        within_days: Look-ahead window in days. Default 90.
    """
    today = date.today()
    rows = []
    for s in SCHOLARSHIPS:
        mmdd = s["deadline_mmdd"]
        if mmdd == "rolling":
            continue
        mm, dd = mmdd.split("-")
        try:
            dl = date(today.year, int(mm), int(dd))
        except ValueError:
            continue
        if dl < today:
            dl = date(today.year + 1, int(mm), int(dd))
        days_left = (dl - today).days
        if days_left <= within_days:
            rows.append((days_left, dl.isoformat(), s["id"], s["name"]))
    rows.sort()
    if not rows:
        return f"No scholarship deadlines in the next {within_days} days."
    lines = [f"Deadlines in the next {within_days} days:"]
    for days_left, iso, sid, name in rows:
        lines.append(f"  {iso}  (in {days_left:>3} days)  [{sid}] {name}")
    return "\n".join(lines)


@tool
def get_nirf_rank(college_name: str) -> str:
    """Return the NIRF 2024 engineering ranking for a college, if present.

    Args:
        college_name: Full college name (partial match supported).
    """
    needle = college_name.lower()
    matches = [r for r in NIRF if needle in r["institute_name"].lower()]
    if not matches:
        return (f"'{college_name}' is not in the NIRF 2024 top-200 engineering list. "
                f"Absence does not mean low quality; many good TN colleges are unranked.")
    out = []
    for r in matches[:3]:
        out.append(f"  Rank #{r['rank']}  {r['institute_name']}  ({r['city']}, {r['state']})  score={r['score']}")
    return "NIRF 2024 Engineering ranking:\n" + "\n".join(out)


@tool
def lookup_pincode(pincode: str) -> str:
    """Look up the district, state, and post offices for a 6-digit Indian pincode.
    Uses the free api.postalpincode.in service (no API key needed).

    Args:
        pincode: 6-digit Indian PIN code, e.g. '625001' for Madurai Main.
    """
    pincode = pincode.strip()
    if not (pincode.isdigit() and len(pincode) == 6):
        return f"Invalid pincode '{pincode}'. Must be exactly 6 digits."
    try:
        r = requests.get(f"https://api.postalpincode.in/pincode/{pincode}", timeout=8)
        r.raise_for_status()
        payload = r.json()
        if not payload or payload[0].get("Status") != "Success":
            return f"No records found for pincode {pincode}."
        offices = payload[0]["PostOffice"][:5]
        first = offices[0]
        body = "\n".join(f"  - {o['Name']}  ({o['BranchType']}, {o['DeliveryStatus']})" for o in offices)
        return (f"Pincode {pincode}:\n"
                f"  District: {first['District']}\n"
                f"  State:    {first['State']}\n"
                f"  Country:  {first['Country']}\n"
                f"  Post offices in this PIN ({len(offices)} of {len(payload[0]['PostOffice'])}):\n{body}")
    except requests.RequestException as e:
        return f"Network error fetching pincode {pincode}: {e}"


@tool
def verify_ifsc(ifsc: str) -> str:
    """Verify a bank IFSC code and return the branch details. Scholarships
    deposit into a bank account, so verifying the IFSC catches typos before
    the application is filed. Uses the free ifsc.razorpay.com service.

    Args:
        ifsc: 11-character IFSC code, e.g. 'SBIN0001234'.
    """
    ifsc = ifsc.strip().upper()
    if len(ifsc) != 11 or not ifsc[:4].isalpha() or ifsc[4] != "0":
        return f"'{ifsc}' is not a valid IFSC format (expected 4 letters + '0' + 6 chars)."
    try:
        r = requests.get(f"https://ifsc.razorpay.com/{ifsc}", timeout=8)
        if r.status_code == 404:
            return f"IFSC '{ifsc}' not found. Double-check with the student's passbook."
        r.raise_for_status()
        d = r.json()
        return (f"IFSC {ifsc}  VALID\n"
                f"  Bank:    {d.get('BANK')}\n"
                f"  Branch:  {d.get('BRANCH')}\n"
                f"  Address: {d.get('ADDRESS')}\n"
                f"  City:    {d.get('CITY')}, {d.get('STATE')}\n"
                f"  UPI:     {'yes' if d.get('UPI') else 'no'}    NEFT: {'yes' if d.get('NEFT') else 'no'}")
    except requests.RequestException as e:
        return f"Network error verifying IFSC {ifsc}: {e}"


# ----------------------------------------------------------------------
# Agent
# ----------------------------------------------------------------------

SYSTEM_PROMPT = """You are PadippuAI — a college and scholarship advisor for Tamil Nadu
Class-12 students applying to engineering colleges.

You have nine tools:
  - calculator (built-in)                  arithmetic — fee + hostel totals etc.
  - predict_eligible_colleges(tnea_marks, category, branch_code, limit)
  - match_scholarships(category, family_income, marks_percent, gender,
                       first_graduate, minority, disability_percent)
  - estimate_fee(college_name)
  - distance_from_home(home_district, college_district)
  - upcoming_deadlines(within_days)
  - get_nirf_rank(college_name)            NIRF 2024 engineering rank lookup
  - lookup_pincode(pincode)                LIVE — postal pincode -> district/state
  - verify_ifsc(ifsc)                      LIVE — verifies bank IFSC before scholarship apply

Workflow when a student gives a profile (marks, category, income, district):
  1. Call predict_eligible_colleges for their preferred branch.
  2. Call match_scholarships with the full profile.
  3. For the top 3 colleges, optionally call estimate_fee + distance_from_home.
  4. Call upcoming_deadlines so they don't miss applications.
  5. Output:

     COLLEGES (top 3 by cutoff):
       1. <name>  (<district>, ~<km> km, fee ~INR <X>)
       2. ...

     SCHOLARSHIPS (matched):
       - <id>  INR <X>/yr  deadline <date>
       - ...

     URGENT DEADLINES (next 90 days):
       - ...

     ACTION:
       <one sentence — what to do this week>

RULES:
  - Cutoffs are from 2024. Say so. Do not predict 2026 cutoffs precisely.
  - Quote scholarship amounts and deadlines verbatim from tool output.
  - Never invent a college name or scheme name.
  - Class-12 marks to TNEA score: tnea = (maths/100)*100 + ((phy+chem)/200)*100.
    If the user gives total marks /600, estimate TNEA as (total/600)*200."""


agent = Agent(
    model=MODEL,
    tools=[
        calculator,                  # BUILT-IN tool from strands_tools
        predict_eligible_colleges,   # CUSTOM tools — static data
        match_scholarships,
        estimate_fee,
        distance_from_home,
        upcoming_deadlines,
        get_nirf_rank,               # CUSTOM tools — NIRF dataset
        lookup_pincode,              # CUSTOM tools — LIVE postal API
        verify_ifsc,                 # CUSTOM tools — LIVE IFSC API
    ],
    system_prompt=SYSTEM_PROMPT,
)


def main() -> None:
    print("PadippuAI — College & Scholarship Advisor (Nova Pro + 5 tools)")
    print("All data is from the bundled ../data/ folder — no live APIs.")
    print()
    print("Try: I scored 480/600, BC, family income 2L, Madurai, want CSE")
    print("Try: What scholarships am I eligible for if I am SC and income 1.5L?")
    print("Try: Which deadlines are in the next 60 days?")
    print("Type 'quit' to exit.\n")

    while True:
        try:
            user_input = input("You: ").strip()
            if not user_input:
                continue
            if user_input.lower() in ("quit", "exit", "q"):
                break
            print("\nPadippuAI:", end=" ", flush=True)
            response = agent(user_input)
            print(f"\n{response}\n")
        except KeyboardInterrupt:
            break


if __name__ == "__main__":
    main()
