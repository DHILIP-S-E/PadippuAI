"""
tn-education-mcp — a custom MCP server for Tamil Nadu engineering admissions.

Exposes TNEA cutoffs, NSP/AICTE/TN scholarships, NIRF rankings, fee structures,
placement statistics, location data, and career pathways as MCP tools.

Any MCP-compatible client (Claude Desktop, Strands, others) can connect over stdio.

Run standalone:
  python tn_education_mcp_server.py
  (Then connect from an MCP client.)

This is the C5 "innovate" deliverable: India's first open TN-education MCP server.

Tool surface (12 tools, grouped by capability layer):

  Cutoff Intelligence
    - search_colleges            : marks + category -> eligible colleges
    - list_branches_for_college  : full branch + cutoff matrix for one college
    - compare_colleges           : side-by-side comparison (cutoff + fee + placement)

  Government Scheme Discovery
    - list_scholarships          : filter by category / income / gender
    - get_scholarship            : full record for one scheme

  Location / District Intelligence
    - nearby_colleges            : colleges in or around a district (radius search)

  NIRF + Placement Intelligence
    - nirf_top_colleges          : top NIRF engineering institutes (TN or All India)
    - get_nirf_rank              : look up a single college's NIRF rank
    - get_placement_stats        : avg / median / highest package + recruiters

  Education ROI (Farm-economics analogue)
    - estimate_total_cost        : 4-year cost (tuition + hostel - scholarship)

  Career Pathways
    - career_pathways            : branch -> roles / higher-studies / govt exams

  Meta
    - dataset_info               : provenance, vintage, coverage of all datasets
"""

import csv
import json
import math
from pathlib import Path

from mcp.server.fastmcp import FastMCP

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _load_csv(name: str) -> list[dict]:
    with (DATA_DIR / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


CUTOFFS = _load_csv("tnea_cutoffs.csv")
FEES = {r["college_code"]: r for r in _load_csv("college_fees.csv")}
LOCATIONS = {r["college_code"]: r for r in _load_csv("college_locations.csv")}
PLACEMENTS = _load_csv("placement_stats.csv")
NIRF = _load_csv("nirf_engineering_2024.csv")
SCHOLARSHIPS = json.loads((DATA_DIR / "scholarships.json").read_text(encoding="utf-8"))["schemes"]
CAREERS = json.loads((DATA_DIR / "career_pathways.json").read_text(encoding="utf-8"))["pathways"]

COLLEGE_NAME_BY_CODE = {r["college_code"]: r["college_name"] for r in CUTOFFS}

mcp = FastMCP("tn-education")


# ---------- Cutoff Intelligence ----------------------------------------------------

@mcp.tool(structured_output=False)
def search_colleges(min_marks: float, category: str, branch_code: str = "CSE", limit: int = 10) -> str:
    """Find TN engineering colleges where the student's TNEA marks clear the
    2024 cutoff for the given branch and category.

    Args:
        min_marks: TNEA aggregate score on a 0-200 scale.
        category: OC, BC, BCM, MBC, SC, ST.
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
        if min_marks >= cutoff:
            rows.append({
                "college_code": r["college_code"],
                "college_name": r["college_name"],
                "district": r["district"],
                "branch": r["branch"],
                "cutoff_2024": cutoff,
            })
    rows.sort(key=lambda x: -x["cutoff_2024"])
    return json.dumps(rows[:limit], ensure_ascii=False, indent=2)


@mcp.tool(structured_output=False)
def list_branches_for_college(college_code: str) -> str:
    """Return all branches and category-wise 2024 cutoffs offered by a college.

    Args:
        college_code: TNEA college code (e.g. '1' for Anna University - CEG).
    """
    out = []
    for r in CUTOFFS:
        if r["college_code"] != str(college_code):
            continue
        out.append({
            "branch": r["branch"],
            "branch_code": r["branch_code"],
            "cutoffs_2024": {
                "OC": float(r["category_OC"]), "BC": float(r["category_BC"]),
                "BCM": float(r["category_BCM"]), "MBC": float(r["category_MBC"]),
                "SC": float(r["category_SC"]), "ST": float(r["category_ST"]),
            },
        })
    return json.dumps(out, ensure_ascii=False, indent=2)


@mcp.tool(structured_output=False)
def compare_colleges(college_codes: str, branch_code: str = "CSE", category: str = "BC") -> str:
    """Side-by-side compare 2-5 colleges on cutoff, fees, placement.

    Args:
        college_codes: comma-separated codes, e.g. "1,7,8".
        branch_code: branch to compare on.
        category: TNEA category for cutoff lookup.
    """
    codes = [c.strip() for c in college_codes.split(",") if c.strip()]
    cat_col = f"category_{category.upper()}"
    branch_code = branch_code.upper()
    out = []
    for code in codes[:5]:
        cutoff_row = next((r for r in CUTOFFS
                           if r["college_code"] == code and r["branch_code"] == branch_code), None)
        if not cutoff_row:
            out.append({"college_code": code, "note": f"no {branch_code} branch in dataset"})
            continue
        fee = FEES.get(code, {})
        plc = next((p for p in PLACEMENTS
                    if p["college_code"] == code and p["branch_code"] == branch_code), None)
        out.append({
            "college_code": code,
            "college_name": cutoff_row["college_name"],
            "district": cutoff_row["district"],
            "cutoff_2024_" + category.upper(): float(cutoff_row[cat_col]),
            "annual_tuition_inr": int(fee["annual_tuition_inr"]) if fee else None,
            "annual_hostel_inr": int(fee["annual_hostel_inr"]) if fee else None,
            "fee_type": fee.get("fee_type") if fee else None,
            "avg_package_lpa": float(plc["avg_package_lpa"]) if plc else None,
            "placement_percent": int(plc["placement_percent"]) if plc else None,
        })
    return json.dumps(out, ensure_ascii=False, indent=2)


# ---------- Scholarship Discovery --------------------------------------------------

@mcp.tool(structured_output=False)
def list_scholarships(category: str = "", income_below: int = 999_999_999,
                      gender: str = "") -> str:
    """List scholarship schemes matching the given filters. Empty fields = no filter.

    Args:
        category: OC, BC, BCM, MBC, SC, ST, or empty.
        income_below: Student's annual family income in INR (schemes with caps
                      above this remain eligible).
        gender: M, F, or empty.
    """
    out = []
    for s in SCHOLARSHIPS:
        e = s["eligibility"]
        if category and "categories" in e and category.upper() not in e["categories"]:
            continue
        if gender and "gender" in e and gender.upper() != e["gender"]:
            continue
        # Eligibility: scheme's income cap must be >= student's actual income
        if "max_family_income_inr" in e and income_below > e["max_family_income_inr"]:
            continue
        out.append({
            "id": s["id"], "name": s["name"], "authority": s["authority"],
            "amount_inr_per_year": s.get("amount_inr_per_year"),
            "fee_waiver": s.get("fee_waiver"),
            "loan_subsidy": s.get("loan_subsidy"),
            "deadline_mmdd": s["deadline_mmdd"],
            "eligibility": s["eligibility"],
            "documents": s["documents"],
            "url": s["url"],
        })
    return json.dumps(out, ensure_ascii=False, indent=2)


@mcp.tool(structured_output=False)
def get_scholarship(scheme_id: str) -> str:
    """Return the full record for a single scholarship by ID.

    Args:
        scheme_id: e.g. AICTE-PRAGATI, PMS-BC, TN-FREE-EDU-FIRST-GRAD.
    """
    for s in SCHOLARSHIPS:
        if s["id"].upper() == scheme_id.upper():
            return json.dumps(s, ensure_ascii=False, indent=2)
    return json.dumps({"error": f"unknown scheme_id: {scheme_id}"})


# ---------- Location Intelligence --------------------------------------------------

def _haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2)
    return 2 * r * math.asin(math.sqrt(a))


@mcp.tool(structured_output=False)
def nearby_colleges(district: str, branch_code: str = "CSE", radius_km: int = 100) -> str:
    """Return colleges located in the given district or within radius_km of it.

    Args:
        district: e.g. 'Madurai', 'Chennai', 'Coimbatore'.
        branch_code: CSE, ECE, IT, EEE, MECH, CIVIL.
        radius_km: search radius from district centroid if no direct match.
    """
    branch_code = branch_code.upper()
    district = district.strip().title()
    direct, seen = [], set()
    for r in CUTOFFS:
        if r["branch_code"] != branch_code or r["district"].title() != district:
            continue
        if r["college_code"] in seen:
            continue
        seen.add(r["college_code"])
        loc = LOCATIONS.get(r["college_code"], {})
        direct.append({
            "college_code": r["college_code"],
            "college_name": r["college_name"],
            "district": r["district"],
            "nearest_railway": loc.get("nearest_railway"),
            "bus_route": loc.get("bus_route"),
        })
    if direct:
        return json.dumps({"match_type": "direct_district", "results": direct},
                          ensure_ascii=False, indent=2)

    centroid = next((l for l in LOCATIONS.values() if l["district"].title() == district), None)
    if not centroid:
        return json.dumps({"match_type": "no_match",
                           "note": f"No colleges or coordinates known for district '{district}'."})
    lat0, lon0 = float(centroid["latitude"]), float(centroid["longitude"])
    near = []
    for r in CUTOFFS:
        if r["branch_code"] != branch_code or r["college_code"] in seen:
            continue
        loc = LOCATIONS.get(r["college_code"])
        if not loc:
            continue
        d = _haversine_km(lat0, lon0, float(loc["latitude"]), float(loc["longitude"]))
        if d <= radius_km:
            seen.add(r["college_code"])
            near.append({
                "college_code": r["college_code"],
                "college_name": r["college_name"],
                "district": r["district"],
                "distance_km": round(d, 1),
            })
    near.sort(key=lambda x: x["distance_km"])
    return json.dumps({"match_type": "radius", "results": near}, ensure_ascii=False, indent=2)


# ---------- NIRF + Placement Intelligence ------------------------------------------

@mcp.tool(structured_output=False)
def nirf_top_colleges(state: str = "Tamil Nadu", limit: int = 10) -> str:
    """Return top NIRF-ranked engineering institutes for the given state.

    Args:
        state: 'Tamil Nadu', 'All India', etc. 'All India' returns absolute NIRF ranking.
        limit: Number of institutes to return.
    """
    if state.lower() in ("all india", "india", "national"):
        rows = NIRF
    else:
        rows = [r for r in NIRF if r["state"].lower() == state.lower()]
    rows = sorted(rows, key=lambda r: int(r["rank"]))[:limit]
    return json.dumps([{
        "rank": int(r["rank"]),
        "institute_name": r["institute_name"],
        "city": r["city"],
        "state": r["state"],
        "score": float(r["score"]),
    } for r in rows], ensure_ascii=False, indent=2)


@mcp.tool(structured_output=False)
def get_nirf_rank(college_name: str) -> str:
    """Return the NIRF 2024 engineering rank for a college (partial match).

    Args:
        college_name: Full or partial college name.
    """
    needle = college_name.lower()
    matches = [r for r in NIRF if needle in r["institute_name"].lower()]
    if not matches:
        return json.dumps({"found": False, "query": college_name,
                           "note": "Not in NIRF 2024 top-200 engineering list."})
    return json.dumps({"found": True, "query": college_name,
                       "matches": [
                           {"rank": int(r["rank"]), "institute": r["institute_name"],
                            "city": r["city"], "state": r["state"], "score": float(r["score"])}
                           for r in matches[:5]
                       ]}, ensure_ascii=False, indent=2)


@mcp.tool(structured_output=False)
def get_placement_stats(college_code: str, branch_code: str = "CSE") -> str:
    """Return placement statistics for a college + branch combination.

    Args:
        college_code: TNEA code.
        branch_code: CSE, ECE, IT, EEE, MECH, CIVIL.
    """
    branch_code = branch_code.upper()
    row = next((p for p in PLACEMENTS
                if p["college_code"] == str(college_code) and p["branch_code"] == branch_code), None)
    if not row:
        return json.dumps({"error": f"no placement data for college {college_code}/{branch_code}"})
    return json.dumps({
        "college_code": row["college_code"],
        "college_name": COLLEGE_NAME_BY_CODE.get(row["college_code"]),
        "branch_code": branch_code,
        "avg_package_lpa": float(row["avg_package_lpa"]),
        "median_package_lpa": float(row["median_package_lpa"]),
        "highest_package_lpa": float(row["highest_package_lpa"]),
        "placement_percent": int(row["placement_percent"]),
        "top_recruiters": row["top_recruiters"].split(";"),
    }, ensure_ascii=False, indent=2)


# ---------- Education ROI / Cost Calculator ----------------------------------------

@mcp.tool(structured_output=False)
def estimate_total_cost(college_code: str, hosteller: bool = True,
                        scholarship_inr_per_year: int = 0) -> str:
    """Estimate 4-year cost of B.E. study at a TN college, net of scholarship.

    Args:
        college_code: TNEA code.
        hosteller: True if living in hostel, False for day-scholar.
        scholarship_inr_per_year: Expected scholarship amount per year in INR.
    """
    fee = FEES.get(str(college_code))
    if not fee:
        return json.dumps({"error": f"no fee data for college {college_code}"})
    tuition = int(fee["annual_tuition_inr"])
    hostel = int(fee["annual_hostel_inr"]) if hosteller else 0
    one_time = int(fee["one_time_fees_inr"])
    annual_gross = tuition + hostel
    annual_net = max(0, annual_gross - scholarship_inr_per_year)
    four_year_gross = annual_gross * 4 + one_time
    four_year_net = annual_net * 4 + one_time
    return json.dumps({
        "college_code": college_code,
        "college_name": COLLEGE_NAME_BY_CODE.get(str(college_code)),
        "fee_type": fee["fee_type"],
        "annual_tuition_inr": tuition,
        "annual_hostel_inr": hostel,
        "one_time_fees_inr": one_time,
        "annual_gross_inr": annual_gross,
        "annual_net_after_scholarship_inr": annual_net,
        "four_year_gross_inr": four_year_gross,
        "four_year_net_inr": four_year_net,
        "savings_from_scholarship_inr": scholarship_inr_per_year * 4,
    }, ensure_ascii=False, indent=2)


# ---------- Career Pathways --------------------------------------------------------

@mcp.tool(structured_output=False)
def career_pathways(branch_code: str) -> str:
    """Return industry roles, higher-studies options, and government exams for a branch.

    Args:
        branch_code: CSE, ECE, IT, EEE, MECH, CIVIL.
    """
    branch_code = branch_code.upper()
    pathway = CAREERS.get(branch_code)
    if not pathway:
        return json.dumps({"error": f"no pathway data for branch {branch_code}",
                           "known_branches": list(CAREERS.keys())})
    return json.dumps({"branch_code": branch_code, **pathway}, ensure_ascii=False, indent=2)


# ---------- Meta -------------------------------------------------------------------

@mcp.tool(structured_output=False)
def dataset_info() -> str:
    """Return metadata about all bundled TN-education datasets: source, vintage,
    coverage. Useful for clients that want to disclose provenance."""
    branches = sorted({r["branch_code"] for r in CUTOFFS})
    districts = sorted({r["district"] for r in CUTOFFS})
    colleges = sorted({r["college_name"] for r in CUTOFFS})
    return json.dumps({
        "cutoffs": {
            "source": "TNEA official portal (cutoff.tneaonline.org)",
            "vintage": "2024 Round-1 closing cutoffs",
            "marks_scale": "0-200 (TNEA aggregate)",
            "colleges_count": len(colleges),
            "branches": branches,
            "districts": districts,
        },
        "scholarships": {
            "source": "scholarships.gov.in (NSP), AICTE, TN Minorities Welfare",
            "schemes_count": len(SCHOLARSHIPS),
            "schemes": [s["id"] for s in SCHOLARSHIPS],
        },
        "nirf": {
            "source": "NIRF Engineering Ranking 2024 (nirfindia.org)",
            "records": len(NIRF),
        },
        "placements": {
            "source": "Curated from college placement reports (2023-24 batch).",
            "records": len(PLACEMENTS),
        },
        "fees": {
            "source": "College published fee structures + TN Fee Committee orders.",
            "records": len(FEES),
        },
        "locations": {
            "source": "OpenStreetMap district centroids + railway proximity.",
            "records": len(LOCATIONS),
        },
        "career_pathways": {
            "source": "AICTE Career Compass + TNPSC + ISRO/DRDO recruitment notifications.",
            "branches": list(CAREERS.keys()),
        },
        "disclaimer": "Static dataset. Verify deadlines and cutoffs on official portals before applying.",
    }, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    mcp.run()
