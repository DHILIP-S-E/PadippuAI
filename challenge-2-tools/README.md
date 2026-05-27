# Challenge 2: PadippuAI — College & Scholarship Tools (Nova Pro) ⭐⭐

## Real-World Problem
After 12th, a Tamil Nadu student has ~30 days to make a high-stakes decision: which college, which branch, which scholarships, which deadlines. The data is fragmented across TNEA portal PDFs, NSP forms, AICTE circulars, and college websites. Nobody assembles it.

This agent does. **9 tools total** — 1 built-in, 5 static, 1 NIRF dataset, **2 LIVE govt APIs**.

## Model
Amazon Nova Pro via Bedrock.

## Tools You Build
| # | Tool | Kind | What it does |
|---|------|------|--------------|
| 1 | `calculator` | **built-in** (`strands_tools`) | arithmetic for totals |
| 2 | `predict_eligible_colleges` | static CSV | TNEA 2024 closing-cutoff match |
| 3 | `match_scholarships` | static JSON | Rule-based NSP/AICTE/TN matcher |
| 4 | `estimate_fee` | static rule | Annual tuition by college type |
| 5 | `distance_from_home` | local math | Straight-line km between TN districts |
| 6 | `upcoming_deadlines` | static JSON | Sorted scheme deadlines |
| 7 | `get_nirf_rank` | **NIRF 2024 dataset** | National ranking lookup |
| 8 | `lookup_pincode` | 🌐 **LIVE** api.postalpincode.in | Pincode → district/state, real-time |
| 9 | `verify_ifsc` | 🌐 **LIVE** ifsc.razorpay.com | Verify bank IFSC before scholarship apply |

## Run It
```bash
pip install strands-agents strands-agents-tools requests python-dotenv
aws configure          # or set creds in ../.env
python starter.py
```

## Example Session
```
You: I scored 480/600, BC, family income 2L, Madurai, want CSE

[tool: predict_eligible_colleges]
[tool: match_scholarships]
[tool: upcoming_deadlines]

PadippuAI:
COLLEGES (top 5 by cutoff):
  1. Thiagarajar College of Engineering (Madurai) — CSE cutoff 195.0
  2. Anna University Regional Madurai — CSE cutoff 193.0
  3. Mepco Schlenk Virudhunagar — CSE cutoff 192.0
  ...

SCHOLARSHIPS (matched):
  - PMS-BC                   INR 48,000/yr   deadline 08-31
  - TN-FREE-EDU-FIRST-GRAD   full tuition    deadline 07-31

URGENT DEADLINES (next 90 days):
  2026-06-15 (in 22 days) [AICTE-PRAGATI] — not eligible (gender)
  2026-07-31 (in 68 days) [TN-FREE-EDU-FIRST-GRAD]

ACTION:
  This week: get first-graduate certificate from Tahsildar — TN waiver
  deadline is in 68 days and the cert takes 7-10 working days.
```

## What You'll Learn
- Defining `@tool` functions with typed args + docstrings (the agent reads them)
- Mixing **deterministic CSV/JSON lookups** with LLM reasoning
- Letting the agent **compose** multiple tools to answer one question
- Why static datasets beat unstable scrapers for production agents

## Honest Scope
- Cutoffs are 2024 vintage. 2026 actuals may shift ±2-3 points.
- Distance is straight-line, not road distance.
- Fee table is approximate, college-type bucketed.

## Bonus
- Add `compare_colleges(name_a, name_b)` that side-by-sides cutoff, fee, distance
- Add `branch_demand_trend(branch)` using year-over-year cutoff shifts (you'd need to add 2022, 2023 data)
