# Challenge 5 (Innovate): `tn-education` — Custom MCP Server + Memory + Bilingual Agent 🎓

## Real-World Problem
No existing MCP server lets an agent query Tamil Nadu engineering cutoffs, scholarships, NIRF rankings, fees, placement statistics, or career pathways in a structured way. Every team building an admissions assistant rebuilds the same scrapers and rule encoders from scratch.

This challenge **builds the missing infrastructure**: a custom MCP server (`tn-education`) that exposes 13 admissions tools, a persistent student-memory layer, and a bilingual Nova Pro agent that uses both.

Any agent — Strands, Claude Desktop, Cursor, future MCP clients — can connect over stdio.

## Model + Protocol
Amazon Nova Pro via Bedrock + **custom FastMCP server** over stdio + **file-based student memory**.

## What This Folder Ships

### 1. `mcp_server.py` — the MCP server (12 tools)

| Layer | Tool | Returns |
|------|------|---------|
| **Cutoff** | `search_colleges(min_marks, category, branch_code, limit)` | Colleges where marks clear 2024 cutoff |
| | `list_branches_for_college(college_code)` | All branches + category-wise cutoffs |
| | `compare_colleges(college_codes, branch_code, category)` | Side-by-side cutoff/fee/placement |
| **Scholarships** | `list_scholarships(category, income_below, gender)` | Filtered scholarship schemes |
| | `get_scholarship(scheme_id)` | Full record for one scheme |
| **Location** | `nearby_colleges(district, branch_code, radius_km)` | Colleges in district + radius fallback |
| **NIRF + Placements** | `nirf_top_colleges(state, limit)` | NIRF 2024 ranking |
| | `get_nirf_rank(college_name)` | One college's NIRF rank |
| | `get_placement_stats(college_code, branch_code)` | Avg/median/highest package + recruiters |
| **ROI** | `estimate_total_cost(college_code, hosteller, scholarship_inr_per_year)` | 4-year net cost |
| **Careers** | `career_pathways(branch_code)` | Roles + higher studies + govt exams |
| **Meta** | `dataset_info()` | Provenance + freshness |

### 2. `starter.py` — the Strands agent (with inlined memory layer)
Spawns the MCP server as a subprocess, loads all 12 tools, wires them into a Nova Pro agent with a bilingual English + Tamil system prompt. Includes a small file-based memory layer (Mem0/FAISS analogue, zero extra deps) that persists student name, marks, category, gender, district, family income, shortlisted colleges, and applied scholarships into `memory.json`. Heuristic profile capture writes new facts to memory as the student types.

### 3. `BLOG.md` — long-form build narrative
Capability-by-capability walkthrough written for AWS User Group Madurai. See [`BLOG.md`](./BLOG.md).

## Project Structure
```
challenge-5-innovate-mcp-chatbot/
├── README.md          # this file
├── starter.py         # entry point — Strands agent + memory layer
├── mcp_server.py      # FastMCP server (12 tools) — spawned as subprocess
├── BLOG.md            # long-form capability walkthrough
└── memory.json        # created at runtime by starter.py

../data/               # shared datasets (used by mcp_server.py)
├── tnea_cutoffs.csv
├── scholarships.json
├── nirf_engineering_2024.csv
├── college_fees.csv
├── college_locations.csv
├── placement_stats.csv
└── career_pathways.json
```

`mcp_server.py` is a **separate file because the MCP stdio protocol spawns it
as a subprocess** — it cannot be inlined into starter.py. Every other concern
(memory, agent loop, prompts) lives in `starter.py` to match the workshop's
README + starter.py convention.

## Run It
```bash
pip install strands-agents "mcp[cli]" python-dotenv
aws configure                 # AWS creds with Bedrock + Nova Pro access
python starter.py
```

The MCP server starts automatically as a stdio subprocess. Cleanly terminates on exit.

## In-session commands
| Command | Effect |
|---------|--------|
| `/memory` | Show current remembered student profile |
| `/reset`  | Wipe `memory.json` |
| `quit` / `exit` / `q` | Leave |

## Example Session
```
============================================================
 PadippuAI — Challenge 5: Custom TN-education MCP server
 MCP server:    mcp_server.py  (12 tools)
 Memory file:   memory.json
============================================================

[MCP connected — 12 tools loaded from tn-education]

You: I'm Priya, scored 480/600, BC, girl, from Madurai. Family income 1.8 lakh.
[memory] remembered twelfth_total=480/600 -> tnea_marks=160.0
[memory] remembered category=BC
[memory] remembered gender=F
[memory] remembered home_district=Madurai
[memory] remembered family_income_inr=180000

PadippuAI: Saved your profile. Want me to start with eligible CSE colleges in Madurai?

You: Yes — show me CSE colleges I can get.
[tool: search_colleges(min_marks=160, category=BC, branch_code=CSE)]

ENGLISH SUMMARY
  • 12 CSE colleges match for BC at TNEA 160.
  • In Madurai: TCE (cutoff 195) — out of reach.
  • Reachable in Madurai: Latha Mathavan (151), Solamalai (142).

தமிழ் சுருக்கம்
  மதுரையில் இரு கல்லூரிகள் கிடைக்கும். வெளியூரில் சேராமலேயே
  படிக்க முடியும்.

ACTION
  Visit Latha Mathavan campus open day this Saturday.

---

You: What scholarships am I eligible for?
[tool: list_scholarships(category=BC, income_below=180000, gender=F)]

ENGLISH SUMMARY
  • PMS-BC: ₹48,000/year, deadline 31 Aug.
  • AICTE-PRAGATI: ₹50,000/year for girls, deadline 31 Oct.
  • TN-FREE-EDU-FIRST-GRAD: full tuition waiver via college.

ACTION
  Aadhaar-linked SBI/Indian Bank account before 15 July.

---

You: Estimate 4-year cost at Latha Mathavan with PMS-BC scholarship.
[tool: estimate_total_cost(college_code=28, hosteller=true, scholarship_inr_per_year=48000)]

ENGLISH SUMMARY
  • Latha Mathavan — Self-Financed.
  • Annual gross ₹83,000; net after PMS-BC ₹35,000.
  • Four-year net: ₹1,50,000.

ACTION
  Apply on scholarships.gov.in same day TNEA admission letter is received.
```

## What You'll Learn
- Building a **FastMCP** server from scratch with 13 typed tools
- Exposing CSV + JSON data as MCP tools, no hardcoded logic
- Spawning the MCP server as a stdio subprocess from a Strands agent
- Building a **persistent memory layer** without Mem0/FAISS dependencies
- Bilingual UX (English + Tamil) for first-generation students and their parents
- The **reusability win**: the same MCP server works with Claude Desktop, other agents, future workshops

## Reuse The MCP Server Elsewhere
Point any MCP client at:
```
command: python
args:    [path/to/mcp_server.py]
```

For Claude Desktop, add to `claude_desktop_config.json`:
```json
{
  "mcpServers": {
    "tn-education": {
      "command": "python",
      "args": ["/abs/path/to/mcp_server.py"]
    }
  }
}
```

## Honest Scope
- Server is read-only — does not file applications anywhere.
- Data refreshes are manual (edit the CSV/JSON; restart server).
- Single-process stdio. Not a hosted HTTP MCP (could be added).
- Memory capture is heuristic regex, not LLM-extracted — predictable on purpose.

## Bonus
- Add a `branch_trend(college_code, branch_code, year_from, year_to)` tool
- Add hostel-mess fee transparency tool
- Publish the MCP server as a `pip` package: `pip install tn-education-mcp`
- Submit to the official MCP server registry
- Add a hosted HTTP MCP transport for phone-app clients

See [`BLOG.md`](./BLOG.md) for the full capability-by-capability build narrative.
