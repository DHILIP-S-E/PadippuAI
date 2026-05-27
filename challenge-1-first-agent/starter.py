"""
PadippuAI — Challenge 1: Offline Eligibility Pre-Check (Ollama, local)

Real problem:
  Family income, caste, marks — these are sensitive. The student/parent should
  be able to see a quick scholarship/college pre-check WITHOUT sending any of
  it to a cloud. Ollama runs the LLM locally; the profile stays on disk.

What this challenge does:
  1. Takes the student's profile (marks, category, income, district, gender)
  2. Loads scholarship rules from ../data/scholarships.json (deterministic)
  3. Returns the rule-based ELIGIBLE list (no LLM needed for the math)
  4. Then asks the LOCAL Ollama model to write a plain-Tamil one-paragraph
     summary the student can read to their parent

Run:
  ollama serve                    # in another terminal
  ollama pull llama3.2:3b
  python starter.py
"""

import json
from pathlib import Path

from strands import Agent
from strands.models.ollama import OllamaModel

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SCHOLARSHIPS = json.loads((DATA_DIR / "scholarships.json").read_text(encoding="utf-8"))["schemes"]


def parse_int(prompt: str, default: int | None = None) -> int:
    raw = input(prompt).strip()
    if not raw and default is not None:
        return default
    return int(raw.replace(",", ""))


def collect_profile() -> dict:
    print("\n--- Student profile (stays on your machine) ---")
    return {
        "name": input("Name: ").strip() or "Student",
        "marks_total": parse_int("Marks scored (out of 600): "),
        "category": input("Category [OC/BC/BCM/MBC/SC/ST]: ").strip().upper() or "OC",
        "gender": input("Gender [M/F/O]: ").strip().upper() or "O",
        "family_income": parse_int("Annual family income (INR): "),
        "district": input("District: ").strip() or "Madurai",
        "first_graduate": input("First graduate in family? [y/N]: ").strip().lower() == "y",
        "minority": input("Religious minority? [y/N]: ").strip().lower() == "y",
        "disability_percent": parse_int("Disability % [0 if none]: ", default=0),
    }


def check_eligibility(profile: dict) -> list[dict]:
    marks_percent = profile["marks_total"] / 600 * 100
    matches = []
    for s in SCHOLARSHIPS:
        e = s["eligibility"]
        if "categories" in e and profile["category"] not in e["categories"]:
            continue
        if "gender" in e and profile["gender"] != e["gender"]:
            continue
        if "max_family_income_inr" in e and profile["family_income"] > e["max_family_income_inr"]:
            continue
        if "min_marks_percent" in e and marks_percent < e["min_marks_percent"]:
            continue
        if e.get("first_graduate_in_family") and not profile["first_graduate"]:
            continue
        if e.get("religion_minority") and not profile["minority"]:
            continue
        if "disability_percent_min" in e and profile["disability_percent"] < e["disability_percent_min"]:
            continue
        matches.append(s)
    return matches


def main() -> None:
    profile = collect_profile()
    eligible = check_eligibility(profile)

    print("\n--- Rule-based pre-check (deterministic, no LLM) ---")
    if not eligible:
        print("No matching scholarships from the bundled rules.")
    else:
        total = sum((s.get("amount_inr_per_year") or 0) for s in eligible)
        for s in eligible:
            amt = s.get("amount_inr_per_year")
            amt_str = f"INR {amt:,}/yr" if amt else (s.get("fee_waiver") or s.get("loan_subsidy") or "benefit")
            print(f"  [{s['id']:<20}] {s['name']}  -- {amt_str}  (deadline {s['deadline_mmdd']})")
        print(f"\nTotal cash value: INR {total:,}/yr  ({len(eligible)} scheme(s))")

    print("\n--- Local LLM (Ollama) writes a Tamil summary for parents ---\n")
    model = OllamaModel(host="http://localhost:11434", model_id="llama3.2:3b")
    agent = Agent(
        model=model,
        tools=[],
        system_prompt=(
            "You write short, warm explanations IN TAMIL (Tamil script) for parents "
            "of Class-12 students. Keep it to ONE paragraph, ~80 words. No emojis. "
            "Mention the scholarship names verbatim in English where they appear, "
            "and use Tamil for the explanation. No promises about admission."
        ),
    )

    facts = (
        f"Student: {profile['name']}, marks {profile['marks_total']}/600, "
        f"category {profile['category']}, district {profile['district']}, "
        f"family income INR {profile['family_income']:,}.\n"
        f"Eligible schemes: {', '.join(s['name'] for s in eligible) if eligible else 'none'}.\n"
        f"Total benefit: INR {sum((s.get('amount_inr_per_year') or 0) for s in eligible):,}/yr."
    )
    agent(f"Write a Tamil summary for the parent based on these facts:\n{facts}")
    print("\n")


if __name__ == "__main__":
    main()
