"""
PadippuAI — Challenge 5 (Innovate): Custom MCP server for TN education
                                     + persistent student memory.

Real problem:
  No existing MCP server lets an agent query TN engineering cutoffs,
  scholarships, NIRF rankings, fees, placements, and career pathways in a
  structured way. So we BUILD ONE, then connect a Strands agent (Amazon Nova
  Pro) to it.

This file ships everything needed to run the agent:
  - persistent student-memory layer  (Mem0/FAISS analogue, single JSON file)
  - heuristic profile capture from natural language
  - MCP stdio client that spawns `mcp_server.py` as a subprocess
  - bilingual English + Tamil system prompt
  - REPL loop with /memory and /reset slash-commands

The MCP server itself lives in `mcp_server.py` (must be a separate file —
the MCP stdio protocol requires the server to be a separately executable
Python script that the client spawns as a subprocess).

Run:
  pip install strands-agents "mcp[cli]" python-dotenv
  aws configure
  python starter.py
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "..", ".env"))
os.environ["BYPASS_TOOL_CONSENT"] = "true"
sys.stdout.reconfigure(encoding="utf-8")

from strands import Agent
from strands.tools.mcp import MCPClient
from mcp import stdio_client, StdioServerParameters

MODEL = "us.amazon.nova-pro-v1:0"
HERE = Path(__file__).resolve().parent
SERVER_SCRIPT = HERE / "mcp_server.py"
MEMORY_FILE = HERE / "memory.json"


# ============================================================================
# Memory layer  (file-based Mem0/FAISS analogue, zero extra installs)
# ============================================================================

DEFAULT_MEMORY: dict[str, Any] = {
    "student_profile": {
        "name": None,
        "tnea_marks": None,        # /200
        "twelfth_total": None,     # /600 (or /500)
        "category": None,          # OC, BC, BCM, MBC, SC, ST
        "gender": None,            # M / F
        "home_district": None,
        "family_income_inr": None,
        "preferred_branches": [],
        "preferred_districts": [],
        "wants_hostel": True,
    },
    "shortlisted_colleges": [],
    "applied_scholarships": [],
    "conversation_summary": "",
}


def load_memory() -> dict[str, Any]:
    if not MEMORY_FILE.exists():
        return json.loads(json.dumps(DEFAULT_MEMORY))  # deep copy
    try:
        data = json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
        merged = json.loads(json.dumps(DEFAULT_MEMORY))
        for k, v in data.items():
            if k in merged and isinstance(merged[k], dict) and isinstance(v, dict):
                merged[k].update(v)
            else:
                merged[k] = v
        return merged
    except (json.JSONDecodeError, OSError):
        return json.loads(json.dumps(DEFAULT_MEMORY))


def save_memory(mem: dict[str, Any]) -> None:
    MEMORY_FILE.write_text(json.dumps(mem, ensure_ascii=False, indent=2), encoding="utf-8")


def update_profile(**fields) -> dict[str, Any]:
    mem = load_memory()
    for k, v in fields.items():
        if k in mem["student_profile"]:
            mem["student_profile"][k] = v
    save_memory(mem)
    return mem["student_profile"]


def reset_memory() -> None:
    if MEMORY_FILE.exists():
        MEMORY_FILE.unlink()


def memory_context_for_prompt() -> str:
    """Compact representation injected into the system prompt every turn."""
    mem = load_memory()
    p = mem["student_profile"]
    lines = ["[REMEMBERED STUDENT PROFILE]"]
    has_any = False
    for k, v in p.items():
        if v not in (None, [], ""):
            lines.append(f"  {k}: {v}")
            has_any = True
    if mem["shortlisted_colleges"]:
        lines.append(f"  shortlisted: {[c['college_code'] for c in mem['shortlisted_colleges']]}")
        has_any = True
    if mem["applied_scholarships"]:
        lines.append(f"  applied_scholarships: {mem['applied_scholarships']}")
        has_any = True
    return "\n".join(lines) if has_any else "[REMEMBERED STUDENT PROFILE] (none yet)"


def maybe_capture_profile_updates(user_input: str) -> list[str]:
    """Heuristic profile capture from natural language.

    A production system would use an LLM extractor; for the workshop we keep
    this deterministic so participants see exactly what gets written.
    """
    notes: list[str] = []
    text = user_input.lower()

    m = re.search(r"(\d{2,3})\s*/\s*(200|600|500)", text)
    if m:
        score, scale = int(m.group(1)), int(m.group(2))
        if scale == 200:
            update_profile(tnea_marks=float(score))
            notes.append(f"remembered tnea_marks={score}")
        else:
            tnea = round(score / scale * 200, 1)
            update_profile(twelfth_total=score, tnea_marks=tnea)
            notes.append(f"remembered twelfth_total={score}/{scale} -> tnea_marks={tnea}")

    for cat in ("OC", "BC", "BCM", "MBC", "SC", "ST"):
        if re.search(rf"\b{cat.lower()}\b", text):
            update_profile(category=cat)
            notes.append(f"remembered category={cat}")
            break

    if re.search(r"\bfemale\b|\bgirl\b", text):
        update_profile(gender="F")
        notes.append("remembered gender=F")
    elif re.search(r"\bmale\b|\bboy\b", text):
        update_profile(gender="M")
        notes.append("remembered gender=M")

    for d in ("madurai", "chennai", "coimbatore", "tirunelveli", "salem", "erode",
              "kanchipuram", "sivaganga", "virudhunagar", "ramanathapuram",
              "kovilpatti", "krishnagiri", "tiruvallur"):
        if re.search(rf"from\s+{d}\b|in\s+{d}\b|{d}\s+district", text):
            update_profile(home_district=d.title())
            notes.append(f"remembered home_district={d.title()}")
            break

    m = re.search(r"income[^0-9]{0,8}(\d+(?:[.,]\d+)?)\s*(lakh|l|inr|rupee)?", text)
    if m:
        val = float(m.group(1).replace(",", ""))
        unit = (m.group(2) or "").lower()
        if unit in ("lakh", "l"):
            val *= 100000
        update_profile(family_income_inr=int(val))
        notes.append(f"remembered family_income_inr={int(val)}")

    return notes


# ============================================================================
# System prompt
# ============================================================================

BASE_SYSTEM_PROMPT = """You are PadippuAI's MCP-powered college advisor for Tamil Nadu
engineering admissions. You have access to the `tn-education` MCP server, which
exposes 12 tools across 7 capability layers:

CUTOFF INTELLIGENCE
  - search_colleges(min_marks, category, branch_code, limit)
  - list_branches_for_college(college_code)
  - compare_colleges(college_codes, branch_code, category)

SCHOLARSHIP DISCOVERY
  - list_scholarships(category, income_below, gender)
  - get_scholarship(scheme_id)

LOCATION INTELLIGENCE
  - nearby_colleges(district, branch_code, radius_km)

NIRF + PLACEMENT INTELLIGENCE
  - nirf_top_colleges(state, limit)
  - get_nirf_rank(college_name)
  - get_placement_stats(college_code, branch_code)

EDUCATION ROI
  - estimate_total_cost(college_code, hosteller, scholarship_inr_per_year)

CAREER PATHWAYS
  - career_pathways(branch_code)

META
  - dataset_info()  -- call this first if the user asks about freshness/sources.

WORKFLOW for student queries:
   1. "Where does your data come from?"            -> dataset_info()
   2. "Which colleges can I get?"                  -> search_colleges
   3. "What does <college> offer?"                 -> list_branches_for_college
   4. "Compare X, Y, Z"                            -> compare_colleges
   5. "Scholarships for me?"                       -> list_scholarships (use remembered profile)
   6. "Tell me about <scheme>"                     -> get_scholarship
   7. "Colleges in / around Madurai"               -> nearby_colleges
   8. "Top TN engineering colleges"                -> nirf_top_colleges
   9. "Is <college> ranked?"                       -> get_nirf_rank
  10. "Placements at <college> for <branch>?"      -> get_placement_stats
  11. "How much will 4 years cost?"                -> estimate_total_cost
  12. "What careers after CSE / MECH / ...?"       -> career_pathways

OUTPUT FORMAT (every response):
  ENGLISH SUMMARY     (3-5 short bullets, top results only)
  தமிழ் சுருக்கம்       (2-3 lines in Tamil for parents)
  ACTION              (one concrete next step the student can take this week)

RULES:
  - Quote all numbers (cutoffs, amounts, deadlines) verbatim from tool output.
  - If a tool returns empty results, say so plainly.
  - Convert Class-12 marks /600 to TNEA: tnea = (total/600) * 200.
  - Cutoffs are 2024 vintage — acknowledge that briefly when reporting them.
  - If the remembered profile (below) has the student's marks/category/etc, USE
    those values silently rather than re-asking the student.
  - If the student gives you new facts about themselves (marks, category,
    district, income), incorporate them and continue naturally — the harness
    will persist them automatically.
"""


def build_system_prompt() -> str:
    return BASE_SYSTEM_PROMPT + "\n\n" + memory_context_for_prompt()


# ============================================================================
# Agent loop
# ============================================================================

def print_banner(num_tools: int) -> None:
    mem = load_memory()
    p = mem["student_profile"]
    print("=" * 64)
    print(" PadippuAI — Challenge 5: Custom TN-education MCP server")
    print(f" MCP server:    {SERVER_SCRIPT.name}  ({num_tools} tools)")
    print(" Memory file:   memory.json")
    if p["tnea_marks"]:
        print(f" Remembered:    {p['tnea_marks']}/200, {p['category']},"
              f" {p['home_district'] or 'home district unknown'}")
    print("=" * 64)
    print(" Sample prompts:")
    print("   I scored 480/600, BC, from Madurai. Which CSE colleges?")
    print("   Compare colleges 1, 7, 8 for CSE BC.")
    print("   What scholarships am I eligible for?")
    print("   Estimate 4-year cost at college 7 with PMS-BC scholarship.")
    print("   Top NIRF colleges in Tamil Nadu.")
    print("   Career options after CSE.")
    print("   Where does your data come from?")
    print("   /reset    -> wipe memory      /memory   -> show memory")
    print("   quit | exit | q  to leave")
    print("=" * 64, "\n")


def main() -> None:
    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(SERVER_SCRIPT)],
        env={**os.environ},
    )

    with MCPClient(lambda: stdio_client(server_params)) as mcp_client:
        tools = mcp_client.list_tools_sync()
        print_banner(len(tools))
        print(f"[MCP connected — {len(tools)} tools loaded from tn-education]\n")

        agent = Agent(model=MODEL, tools=tools, system_prompt=build_system_prompt())

        while True:
            try:
                user_input = input("You: ").strip()
                if not user_input:
                    continue
                if user_input.lower() in ("quit", "exit", "q"):
                    break
                if user_input.lower() == "/reset":
                    reset_memory()
                    print("[memory wiped]\n")
                    agent.system_prompt = build_system_prompt()
                    continue
                if user_input.lower() == "/memory":
                    print(memory_context_for_prompt(), "\n")
                    continue

                notes = maybe_capture_profile_updates(user_input)
                if notes:
                    for n in notes:
                        print(f"[memory] {n}")
                    agent.system_prompt = build_system_prompt()

                print("\nPadippuAI:", end=" ", flush=True)
                response = agent(user_input)
                print(f"\n{response}\n")
            except KeyboardInterrupt:
                break


if __name__ == "__main__":
    main()
