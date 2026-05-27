# Challenge 3: PadippuAI — Persistent Student Profile (Nova Pro + mem0) ⭐⭐

## Real-World Problem
A Class-12 student's application journey runs across many sessions:
- Today: explore eligible colleges
- Next week: shortlist top 5 and check fees
- Two weeks: apply to scholarships
- Next month: track status, attend counselling

Re-typing the profile every session is friction. Memory makes the agent continuous.

## Model
Amazon Nova Pro via Bedrock + `mem0_memory` (persistent semantic memory).

## What It Does
- Stores the student's profile (marks, category, income, district, preferred branch)
- Logs events with dates ("I applied to AICTE Pragati today")
- Recalls profile + events on demand across sessions
- Suggests the next ONE action based on what's missing or overdue

## Run It
```bash
pip install strands-agents strands-agents-tools python-dotenv
aws configure
python starter.py
```

Set `STUDENT_ID=alice` to keep multiple students' profiles separate.

## Example Session
```
--- Run 1 ---
You: I scored 480/600, BC, family income 2L, Madurai, want CSE
PadippuAI: Saved your profile.

You: I applied to AICTE Pragati today
PadippuAI: Logged.

You: Anna Univ Madurai shortlisted me
PadippuAI: Logged.

[quit and restart the script]

--- Run 2 ---
You: What is my profile?
PadippuAI: Marks 480/600 (80%), BC, family income INR 2,00,000,
           Madurai, preferred branch CSE.

You: What did I apply to?
PadippuAI: [2026-05-24] Applied to AICTE Pragati.
           [2026-05-24] Anna Univ Madurai shortlisted.

You: What should I do this week?
PadippuAI: Your AICTE Pragati application is filed but pending verification —
           check status weekly. Next: confirm TN First-Graduate certificate
           (deadline 07-31).
```

## What You'll Learn
- Wiring `mem0_memory` into a Strands agent
- The difference between **session history** (forgotten on exit) and **persistent memory**
- Designing a system prompt that tells the model **when to store** vs **when to retrieve**
- Per-user isolation with `student_id`

## Notes
- mem0 stores vectors locally — first run creates the index.
- The system prompt makes the agent record profile/events with consistent prefixes (`PROFILE:`, `EVENT [date]`) for clean retrieval.

## Bonus
- Add a `summarize_journey()` flow that prints a full timeline
- Add proactive reminders: at startup, check if any logged application is older than 14 days and surface it
