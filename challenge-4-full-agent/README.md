# Challenge 4: PadippuAI — Full Agent (Tools + Memory + Tamil Streaming) ⭐⭐⭐

## Real-World Problem
Every interaction during admission season should combine:
- The stored profile (don't ask twice for marks/category/income)
- Live tool lookups (cutoffs, scholarships, fees, distance, deadlines)
- A **streamed Tamil response** the parents can read on the same screen
- A ready-to-paste checklist for the next application

This challenge wires all of that into a single agent — the one a Tamil family would actually open during counselling week.

## Model
Amazon Nova Pro via Bedrock + 6 tools + `mem0_memory` + streaming.

## Tools
| Tool | Source |
|------|--------|
| `predict_eligible_colleges` | TNEA 2024 cutoff CSV |
| `match_scholarships` | NSP/AICTE/TN rule JSON |
| `estimate_fee` | College-type lookup |
| `distance_from_home` | Haversine over district coords |
| `upcoming_deadlines` | Scheme deadlines |
| `application_checklist(scheme_id)` | Documents needed per scheme |
| `mem0_memory` | Persistent profile + events |

## Run It
```bash
pip install strands-agents strands-agents-tools python-dotenv
aws configure
python starter.py
```

## Example Session
```
You: I scored 480/600, BC, family income 2L, Madurai, want CSE — what should I do?

[tool: mem0_memory]                # checks for existing profile
[tool: predict_eligible_colleges]
[tool: match_scholarships]
[tool: upcoming_deadlines]
[tool: mem0_memory]                # stores the new profile

PadippuAI: (streaming)

ENGLISH SUMMARY
  • You qualify for 7 CSE colleges, top option: TCE Madurai (cutoff 195.0, ~0 km).
  • 2 scholarships matched, total INR 48,000/yr cash + full TN first-graduate waiver.
  • Most urgent deadline: TN First-Graduate scheme — 2026-07-31 (in 68 days).
  • Tuition at TCE ~INR 1,50,000/yr; with TN waiver effective fee drops sharply.

தமிழ் சுருக்கம்
  உங்கள் மகனுக்கு 7 CSE கல்லூரிகள் கிடைக்கும். மதுரையிலேயே TCE சிறந்த தேர்வு.
  இரண்டு scholarship-கள் — மொத்தம் ₹48,000 வருடம். TN First-Graduate
  certificate ஜூலை 31-க்கு முன்னர் வாங்க வேண்டும்.

NEXT ACTION
  Visit your Tahsildar office this week with parents' education proof and
  request the First-Graduate certificate. Processing takes 7-10 working days.
```

## What You'll Learn
- Combining **tools + persistent memory + streaming** in one agent
- Why streaming matters when tool calls take 2-5s each
- Producing **structured, bilingual** output reliably
- Memory + tools handoff: agent checks memory first, asks only for missing fields

## Honest Scope
- Same as Challenge 2 (cutoffs are 2024 vintage, distance is straight-line)
- "Auto-file" is **not** done —x agent prepares checklist and content; student submits via official portal

## Bonus
- Add a `pdf_export()` tool that writes the bilingual summary to a one-page PDF
- Add proactive deadline reminders: at startup, retrieve memory and warn about any deadline < 14 days
