# 🎓 Builders Skill Sprint — AWS User Group Madurai

> A hands-on, build-in-public skill sprint by the **AWS User Group Madurai** community.
> Learn to build real AI agents with the **Strands Agents SDK**, **Ollama**, and **Amazon Nova Pro** on **Amazon Bedrock** — one capability at a time, across five challenges.

This repo is my submission for the sprint. The five challenges build **one cohesive product — PadippuAI** — so the learning compounds instead of resetting each week.

---

# Part 1 — The Sprint (AWS UG Madurai)

## 🌐 About the community

The **AWS User Group Madurai** runs the **Nova Month Builders Skill Sprint** — a community learning program where builders ship a working AI agent step by step, starting fully offline with Ollama and then scaling to the cloud with Amazon Bedrock + Nova Pro.

- **Organiser:** AWS User Group Madurai → [awsugmdu.in](https://www.awsugmdu.in/)
- **Theme:** Nova Month — getting started with AI Agents using the Strands SDK
- **Format:** 5 challenges, increasing in difficulty, build-in-public

## 🎯 The five challenges

| # | Challenge | Model | Difficulty |
|---|-----------|-------|-----------|
| 1 | First Agent — your first AI agent | Ollama (local) | ⭐ Easy |
| 2 | Tools — add callable tools | Bedrock (Nova Pro) | ⭐⭐ Medium |
| 3 | Memory — persistent profile | Bedrock (Nova Pro) | ⭐⭐ Medium |
| 4 | Full Agent — tools + memory + streaming | Bedrock (Nova Pro) | ⭐⭐⭐ Hard |
| 5 | Innovate — build your own MCP-powered agent | Bedrock (Nova Pro) | 🚀 Innovate |

## 🏆 Scoring

| Challenge | Points |
|-----------|--------|
| 1 — First Agent (Ollama) | 25 pts |
| 2 — Tools | 25 pts |
| 3 — Memory | 25 pts |
| 4 — Full Agent | 25 pts |
| 5 — Innovate (MCP) | 🏆 Best submission gets a special shoutout |

## 📝 How to participate

1. Build each challenge by completing the `starter.py` in its folder.
2. Run it in your terminal and screenshot the output.
3. Submit at **[awsugmdu.in](https://www.awsugmdu.in/)**.

## 📋 Prerequisites

- **Python 3.10+**
- **Ollama** (Challenge 1) — [ollama.com/download](https://ollama.com/download)
- **AWS account** with Amazon Nova Pro enabled in Bedrock (Challenges 2–5)
- Basic Python

## 🚀 Setup

```bash
# 1. Ollama (Challenge 1)
ollama serve                  # in a separate terminal
ollama pull llama3.2:3b       # one-time

# 2. Python env
python -m venv venv
. venv/bin/activate           # macOS/Linux
.\venv\Scripts\activate       # Windows PowerShell

# 3. Dependencies (covers all 5 challenges)
pip install strands-agents "strands-agents[ollama]" strands-agents-tools \
            boto3 python-dotenv "mcp[cli]"

# 4. AWS credentials (Challenges 2–5)
aws configure                 # confirm Nova Pro access in your Bedrock console

# 5. (Optional) put credentials in ./.env so the starters auto-load them
```

```bash
# Quick smoke test
cd challenge-1-first-agent
python starter.py
# Enter a sample profile: 480/600, BC, 200000, Madurai
```

---

# Part 2 — The Project (PadippuAI)

## 📌 What I built

**PadippuAI** ("Padippu" = *education* in Tamil) is a **college + scholarship co-pilot for Tamil Nadu Class-12 students**. Instead of five unrelated demos, every challenge adds one layer to the same product — ending in a reusable open-source MCP server.

## 🌾 Why it matters

- **1.5M+ TN students** take +2 every year — most are first-generation college-goers.
- **₹1.2 lakh crore** in welfare/scholarships goes **unclaimed** annually in India.
- The average TN student qualifies for 8–12 scholarships but applies to only 1–2.
- Family income, caste, and marks are **sensitive PII** — PadippuAI keeps them on-device wherever possible.

## 🧩 What each challenge contributes to PadippuAI

| # | Capability added | How it helps a student |
|---|------------------|------------------------|
| 1 | Offline eligibility pre-check (Ollama) | Private, rule-based scholarship match with a Tamil summary — no data leaves the laptop |
| 2 | 5 callable tools (Nova Pro) | Cutoff predictor, scholarship matcher, fee estimator, distance, deadlines |
| 3 | Persistent memory | Remembers marks, category, district, income across sessions |
| 4 | Full bilingual streaming agent | Tools + memory + streaming Tamil response for parents |
| 5 | **`tn-education` custom MCP server** | The missing open MCP — reusable by any agent (Claude Desktop, Cursor, others) |

The flagship deliverable is **Challenge 5**: a custom FastMCP server exposing 12 TN-education tools. See **[challenge-5-innovate-mcp-chatbot/BLOG.md](challenge-5-innovate-mcp-chatbot/BLOG.md)** for the full build write-up.

## 📁 Folder structure

```
novamonth-awsug/
├── README.md                                ← you are here
├── data/                                    ← shared static datasets
│   ├── tnea_cutoffs.csv                     (30 colleges × 6 branches)
│   ├── scholarships.json                    (10 NSP/AICTE/TN schemes)
│   ├── nirf_engineering_2024.csv
│   ├── college_fees.csv
│   ├── college_locations.csv
│   ├── placement_stats.csv
│   ├── career_pathways.json
│   └── README.md                            (data provenance)
├── challenge-1-first-agent/                 (Ollama, local)
│   ├── README.md
│   └── starter.py
├── challenge-2-tools/                       (Nova Pro + 5 @tool functions)
│   ├── README.md
│   └── starter.py
├── challenge-3-memory/                      (Nova Pro + mem0)
│   ├── README.md
│   └── starter.py
├── challenge-4-full-agent/                  (Nova Pro + Tamil streaming)
│   ├── README.md
│   └── starter.py
└── challenge-5-innovate-mcp-chatbot/        (Custom FastMCP server + Strands client)
    ├── README.md
    ├── BLOG.md
    ├── starter.py
    └── mcp_server.py
```

## ⚠️ Honest scope

- **Data is static.** Cutoffs are 2024 vintage; scholarship rules are encoded from public scheme docs. Refresh `data/` annually.
- **No auto-submit.** The agent prepares the application content + checklist; the student submits via the official portal (NSP, TNEA) themselves — those portals require Aadhaar OTP, by design.
- **Distance is straight-line**, not road distance.
- **Cutoff predictions are last-year matches**, not 2026 predictions.

---

## 🔗 Resources

- [Strands Agents SDK](https://github.com/strands-agents/sdk-python)
- [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)
- [Ollama](https://ollama.com)
- [Amazon Bedrock](https://aws.amazon.com/bedrock/)
- [TNEA official cutoff portal](https://cutoff.tneaonline.org)
- [scholarships.gov.in (NSP)](https://scholarships.gov.in)
- [AWS User Group Madurai](https://www.awsugmdu.in/)

Happy building! 🚀
