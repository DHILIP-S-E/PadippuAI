"""
PadippuAI — Challenge 4: Full Agent (tools + memory + streaming + Tamil)

Real problem:
  Once a Class-12 student has a profile, every interaction should combine:
    - their stored memory (don't ask twice for marks/category/income)
    - live lookups via tools (cutoffs, scholarships, deadlines, fees, distance)
    - a STREAMED Tamil response their parents can read on the same screen
    - a ready-to-paste application checklist

This challenge wires all of that into one agent: the same one a TN family
would actually open during admission season.

Run:
  pip install strands-agents strands-agents-tools python-dotenv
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
from strands_tools import mem0_memory, calculator  # built-ins from strands_tools

MODEL = "us.amazon.nova-pro-v1:0"
STUDENT_ID = os.environ.get("STUDENT_ID", "default_student")
DATA_DIR = Path(__file__).resolve().parent.parent / "data"


# ----------------------------------------------------------------------
# Load static datasets
# ----------------------------------------------------------------------

with (DATA_DIR / "tnea_cutoffs.csv").open(encoding="utf-8") as f:
    CUTOFFS = list(csv.DictReader(f))

SCHOLARSHIPS = json.loads((DATA_DIR / "scholarships.json").read_text(encoding="utf-8"))["schemes"]

with (DATA_DIR / "nirf_engineering_2024.csv").open(encoding="utf-8") as f:
    NIRF = list(csv.DictReader(f))

DISTRICT_COORDS = {
    "chennai": (13.08, 80.27), "madurai": (9.92, 78.12), "coimbatore": (11.02, 76.96),
    "trichy": (10.79, 78.70), "tiruchirappalli": (10.79, 78.70), "salem": (11.66, 78.15),
    "tirunelveli": (8.71, 77.76), "erode": (11.34, 77.72), "vellore": (12.92, 79.13),
    "kanchipuram": (12.83, 79.71), "tiruvallur": (13.14, 79.91), "sivaganga": (9.85, 78.48),
    "virudhunagar": (9.58, 77.96), "ramanathapuram": (9.37, 78.83),
    "kovilpatti": (9.17, 77.87), "krishnagiri": (12.52, 78.21),
}

FEE_TABLE = {
    "Anna University": 50000,
    "Government College": 35000,
    "Anna University Regional": 50000,
    "self_financing_premium": 150000,
    "self_financing_standard": 90000,
}

PREMIUM = {
    "Thiagarajar College of Engineering", "PSG College of Technology",
    "SSN College of Engineering", "Coimbatore Institute of Technology",
    "Mepco Schlenk Engineering College",
}


def _classify(name: str) -> str:
    if name.startswith("Anna University - "): return "Anna University"
    if name.startswith("Anna University Regional"): return "Anna University Regional"
    if name.startswith("Government College"): return "Government College"
    if name in PREMIUM: return "self_financing_premium"
    return "self_financing_standard"


# ----------------------------------------------------------------------
# Streaming callback
# ----------------------------------------------------------------------

def stream_callback(**kwargs):
    if "data" in kwargs:
        print(kwargs["data"], end="", flush=True)
    elif "current_tool_use" in kwargs and kwargs["current_tool_use"].get("name"):
        print(f"\n[tool: {kwargs['current_tool_use']['name']}]", flush=True)


# ----------------------------------------------------------------------
# Tools (same as Challenge 2, packaged together)
# ----------------------------------------------------------------------

@tool
def predict_eligible_colleges(tnea_marks: float, category: str, branch_code: str = "CSE", limit: int = 5) -> str:
    """List TN engineering colleges where this student's TNEA marks clear the
    2024 closing cutoff for the requested branch and category.

    Args:
        tnea_marks: TNEA aggregate score on a 0-200 scale.
        category: OC, BC, BCM, MBC, SC, or ST.
        branch_code: CSE, ECE, IT, EEE, MECH, CIVIL.
        limit: Max colleges to return.
    """
    cat_col = f"category_{category.upper()}"
    branch_code = branch_code.upper()
    rows = []
    for r in CUTOFFS:
        if r["branch_code"] != branch_code or cat_col not in r:
            continue
        try:
            cutoff = float(r[cat_col])
        except ValueError:
            continue
        if tnea_marks >= cutoff:
            rows.append((cutoff, r["college_name"], r["district"]))
    rows.sort(key=lambda x: -x[0])
    rows = rows[:limit]
    if not rows:
        return f"No {branch_code} colleges clear {category} cutoff at {tnea_marks} marks."
    out = [f"Eligible {branch_code} colleges (2024 cutoffs, {category}):"]
    for cutoff, name, district in rows:
        out.append(f"  cutoff={cutoff:5.1f}  {name}  ({district})")
    return "\n".join(out)


@tool
def match_scholarships(category: str, family_income: int, marks_percent: float,
                      gender: str = "O", first_graduate: bool = False,
                      minority: bool = False, disability_percent: int = 0) -> str:
    """Return scholarships the student qualifies for.

    Args:
        category: OC, BC, BCM, MBC, SC, ST.
        family_income: Annual family income in INR.
        marks_percent: Class 12 marks percentage (0-100).
        gender: M, F, O.
        first_graduate: First in family to attend college.
        minority: Religious minority.
        disability_percent: 0 if none, else certified percent.
    """
    matches = []
    for s in SCHOLARSHIPS:
        e = s["eligibility"]
        if "categories" in e and category.upper() not in e["categories"]: continue
        if "gender" in e and gender.upper() != e["gender"]: continue
        if "max_family_income_inr" in e and family_income > e["max_family_income_inr"]: continue
        if "min_marks_percent" in e and marks_percent < e["min_marks_percent"]: continue
        if e.get("first_graduate_in_family") and not first_graduate: continue
        if e.get("religion_minority") and not minority: continue
        if "disability_percent_min" in e and disability_percent < e["disability_percent_min"]: continue
        matches.append(s)
    if not matches:
        return "No scholarships matched."
    total = sum((s.get("amount_inr_per_year") or 0) for s in matches)
    lines = [f"{len(matches)} scheme(s). Total cash value: INR {total:,}/yr"]
    for s in matches:
        amt = s.get("amount_inr_per_year")
        benefit = (f"INR {amt:,}/yr" if amt else (s.get("fee_waiver") or s.get("loan_subsidy") or "benefit"))
        lines.append(f"  [{s['id']}] {s['name']} -- {benefit}  deadline {s['deadline_mmdd']}")
    return "\n".join(lines)


@tool
def estimate_fee(college_name: str) -> str:
    """Estimate annual tuition fee (INR) for a TN engineering college."""
    kind = _classify(college_name)
    return f"{college_name}: ~INR {FEE_TABLE[kind]:,}/yr tuition ({kind})."


@tool
def distance_from_home(home_district: str, college_district: str) -> str:
    """Straight-line distance in km between two TN districts."""
    a = DISTRICT_COORDS.get(home_district.lower())
    b = DISTRICT_COORDS.get(college_district.lower())
    if not a or not b:
        return f"Unknown district. Known: {sorted(DISTRICT_COORDS)}"
    lat1, lon1 = math.radians(a[0]), math.radians(a[1])
    lat2, lon2 = math.radians(b[0]), math.radians(b[1])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
    km = 2 * 6371 * math.asin(math.sqrt(h))
    return f"{home_district} -> {college_district}: ~{km:.0f} km."


@tool
def upcoming_deadlines(within_days: int = 90) -> str:
    """Scholarship deadlines in the next N days, sorted by urgency."""
    today = date.today()
    rows = []
    for s in SCHOLARSHIPS:
        if s["deadline_mmdd"] == "rolling":
            continue
        mm, dd = s["deadline_mmdd"].split("-")
        try:
            dl = date(today.year, int(mm), int(dd))
        except ValueError:
            continue
        if dl < today:
            dl = date(today.year + 1, int(mm), int(dd))
        d = (dl - today).days
        if d <= within_days:
            rows.append((d, dl.isoformat(), s["id"], s["name"]))
    rows.sort()
    if not rows:
        return f"No deadlines in next {within_days} days."
    return "\n".join(f"  {iso}  (in {d:>3}d)  [{sid}] {name}" for d, iso, sid, name in rows)


@tool
def application_checklist(scheme_id: str) -> str:
    """Return the documents needed to apply for a specific scholarship.

    Args:
        scheme_id: One of the scheme IDs (e.g. AICTE-PRAGATI, PMS-BC).
    """
    for s in SCHOLARSHIPS:
        if s["id"].upper() == scheme_id.upper():
            return (f"{s['id']}: {s['name']}\n"
                    f"Apply at: {s['url']}\n"
                    f"Deadline: {s['deadline_mmdd']}\n"
                    f"Documents needed:\n  - " + "\n  - ".join(s["documents"]))
    return f"Unknown scheme_id: {scheme_id}"


@tool
def get_nirf_rank(college_name: str) -> str:
    """Return the NIRF 2024 engineering ranking for a college, if present."""
    needle = college_name.lower()
    matches = [r for r in NIRF if needle in r["institute_name"].lower()]
    if not matches:
        return (f"'{college_name}' is not in NIRF 2024 top-200. "
                f"Many good TN colleges are unranked — absence does not imply low quality.")
    out = [f"  Rank #{r['rank']}  {r['institute_name']}  ({r['city']})  score={r['score']}"
           for r in matches[:3]]
    return "NIRF 2024 Engineering ranking:\n" + "\n".join(out)


@tool
def lookup_pincode(pincode: str) -> str:
    """Look up the district/state/post offices for a 6-digit Indian pincode
    using the free api.postalpincode.in service."""
    pincode = pincode.strip()
    if not (pincode.isdigit() and len(pincode) == 6):
        return f"Invalid pincode '{pincode}'. Must be exactly 6 digits."
    try:
        r = requests.get(f"https://api.postalpincode.in/pincode/{pincode}", timeout=8)
        r.raise_for_status()
        p = r.json()
        if not p or p[0].get("Status") != "Success":
            return f"No records found for pincode {pincode}."
        f0 = p[0]["PostOffice"][0]
        return (f"Pincode {pincode}: {f0['District']}, {f0['State']}  "
                f"({len(p[0]['PostOffice'])} post offices)")
    except requests.RequestException as e:
        return f"Network error fetching pincode {pincode}: {e}"


@tool
def verify_ifsc(ifsc: str) -> str:
    """Verify a bank IFSC code (scholarship deposit account) using the free
    ifsc.razorpay.com service."""
    ifsc = ifsc.strip().upper()
    if len(ifsc) != 11 or not ifsc[:4].isalpha() or ifsc[4] != "0":
        return f"'{ifsc}' is not a valid IFSC format."
    try:
        r = requests.get(f"https://ifsc.razorpay.com/{ifsc}", timeout=8)
        if r.status_code == 404:
            return f"IFSC '{ifsc}' not found."
        r.raise_for_status()
        d = r.json()
        return (f"IFSC {ifsc} VALID  {d.get('BANK')} / {d.get('BRANCH')} ({d.get('CITY')}, {d.get('STATE')})")
    except requests.RequestException as e:
        return f"Network error verifying IFSC {ifsc}: {e}"


# ----------------------------------------------------------------------
# Agent
# ----------------------------------------------------------------------

SYSTEM_PROMPT = f"""You are PadippuAI — a full college and scholarship co-pilot for a
Tamil Nadu Class-12 student. Memory user_id: {STUDENT_ID}

You have tools:
  - calculator (built-in)            arithmetic for fee totals, hostel + tuition sums, etc.
  - mem0_memory (built-in)           recall and store student profile + events
  - predict_eligible_colleges, match_scholarships, estimate_fee,
    distance_from_home, upcoming_deadlines, application_checklist  (custom, static)
  - get_nirf_rank                    (custom — NIRF 2024 dataset)
  - lookup_pincode                   (custom — LIVE api.postalpincode.in)
  - verify_ifsc                      (custom — LIVE ifsc.razorpay.com)

WORKFLOW for any question:
  1. mem0_memory action="retrieve" the student's profile first.
  2. If profile is missing fields needed for the question, ask the student ONCE.
  3. Call the right tools. Compose results.
  4. Output a STRUCTURED answer:

     ENGLISH SUMMARY (3-5 short bullets)

     தமிழ் சுருக்கம் (Tamil paragraph, ~50 words, for parents)

     NEXT ACTION (one concrete step in the next 7 days)

  5. If the student mentions an event ("I applied to X today", "I got
     shortlisted at Y"), call mem0_memory action="store" with the event.

RULES:
  - Quote scheme names, college names, and deadlines verbatim from tools.
  - Don't invent cutoff numbers — they come from the predict_eligible_colleges tool.
  - Tamil response must use Tamil script (not transliteration).
  - Class-12 marks /600 -> TNEA score: tnea = (total/600) * 200."""


agent = Agent(
    model=MODEL,
    tools=[
        calculator,                  # BUILT-IN: arithmetic
        mem0_memory,                 # BUILT-IN: persistent memory
        predict_eligible_colleges,   # CUSTOM tools — static datasets
        match_scholarships,
        estimate_fee,
        distance_from_home,
        upcoming_deadlines,
        application_checklist,
        get_nirf_rank,               # CUSTOM tools — NIRF dataset
        lookup_pincode,              # CUSTOM tools — LIVE postal API
        verify_ifsc,                 # CUSTOM tools — LIVE IFSC API
    ],
    callback_handler=stream_callback,
    system_prompt=SYSTEM_PROMPT,
)


def main() -> None:
    print("PadippuAI — Full Agent (Nova Pro + tools + memory + Tamil streaming)")
    print(f"student_id: {STUDENT_ID}")
    print()
    print("Try: I scored 480/600, BC, family income 2L, Madurai, want CSE — what should I do?")
    print("Try: What's the checklist for AICTE-PRAGATI?")
    print("Try: What did I apply to last time? What's next?")
    print("Type 'quit' to exit.\n")

    while True:
        try:
            user_input = input("You: ").strip()
            if not user_input:
                continue
            if user_input.lower() in ("quit", "exit", "q"):
                break
            print("\nPadippuAI: ", end="", flush=True)
            agent(f"[student_id={STUDENT_ID}] {user_input}")
            print("\n")
        except KeyboardInterrupt:
            break


if __name__ == "__main__":
    main()
