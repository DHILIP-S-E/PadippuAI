# Challenge 1: PadippuAI — Offline Eligibility Pre-Check (Ollama) ⭐

## Real-World Problem
Class-12 students and their parents in Tamil Nadu have to decide which colleges and scholarships to chase, but the profile they need to share (family income, caste/community, marks) is sensitive. Most "scholarship finder" sites send this data to ad networks the moment you type it in.

This agent runs the eligibility pre-check **100% locally on Ollama**. The student's profile never leaves the laptop.

## Model
Ollama (`llama3.2:3b`) — fully offline, no API key, no cloud.

## What It Does
1. Collects student profile in the terminal (marks, category, income, district, gender, first-graduate flag, minority flag, disability %)
2. Runs the **rule-based eligibility check** against `../data/scholarships.json` — deterministic Python, no LLM needed for the math
3. Lists matched scholarships with cash value and deadlines
4. Asks the **local Ollama model** to write a one-paragraph Tamil summary the student can read aloud to their parents

## Run It
```bash
ollama serve              # terminal 1
ollama pull llama3.2:3b   # one-time
python starter.py
```

## Example
```
Marks scored (out of 600): 480
Category: BC
Annual family income: 200000
District: Madurai
First graduate? y

--- Rule-based pre-check (deterministic, no LLM) ---
  [PMS-BC               ] Post-Matric Scholarship for BC ... -- INR 48,000/yr  (deadline 08-31)
  [TN-FREE-EDU-FIRST... ] Tamil Nadu First Graduate Scheme -- benefit          (deadline 07-31)

Total cash value: INR 48,000/yr  (2 scheme(s))

--- Local LLM (Ollama) writes a Tamil summary for parents ---
மதுரையில் வசிக்கும் ... மாணவர் 80% மதிப்பெண் ...
```

## What You'll Learn
- Wiring `OllamaModel` into a Strands `Agent`
- Why eligibility math should be **deterministic Python**, not an LLM call
- How a system prompt anchors a small local model to a specific output style (Tamil paragraph)
- Privacy-by-default: sensitive PII never leaves the device

## Data
- `../data/scholarships.json` — eligibility rules for 10 major schemes (NSP/AICTE/TN state)
- See `../data/README.md` for source provenance.

## Bonus
- Add a `--export pdf` flag that generates a one-page eligibility report
- Add MBC/SC/ST-specific schemes from your district's official welfare circular
