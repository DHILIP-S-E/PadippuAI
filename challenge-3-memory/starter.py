"""
PadippuAI — Challenge 3: Persistent Student Profile (Nova Pro + mem0)

Real problem:
  A Class-12 student's application journey runs across many sessions:
    - Today: explore eligible colleges
    - Next week: shortlist top 5 and check fees
    - Two weeks: apply to scholarships
    - Next month: track application status
  Re-entering the profile every time is friction. Memory makes the agent
  continuous: it remembers marks, category, applications filed, what was
  rejected, what's still open.

What this challenge does:
  - Stores the student's profile + each significant event as semantic memories
  - Recalls them on demand ("what did I apply to last week?")
  - Stays on disk between runs (mem0 default storage)

Run:
  pip install strands-agents strands-agents-tools python-dotenv
  aws configure
  python starter.py
  (Run it twice to verify memory persists.)
"""

import os
import sys
from datetime import date
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "..", ".env"))
os.environ["BYPASS_TOOL_CONSENT"] = "true"
sys.stdout.reconfigure(encoding="utf-8")

from strands import Agent, tool
from strands_tools import mem0_memory

MODEL = "us.amazon.nova-pro-v1:0"
STUDENT_ID = os.environ.get("STUDENT_ID", "default_student")


@tool
def today_iso() -> str:
    """Return today's date in YYYY-MM-DD format. Use this when logging an event
    (e.g. application filed, exam attended, interview scheduled)."""
    return date.today().isoformat()


SYSTEM_PROMPT = f"""You are PadippuAI's memory layer. Your job is to keep a continuous
profile of one Class-12 student's college / scholarship journey.

The student's user_id for memory operations is: {STUDENT_ID}

YOU HAVE TWO TOOLS:
  - mem0_memory: store and recall student information
  - today_iso: get today's date

WHEN THE STUDENT INTRODUCES THEMSELVES OR SHARES PROFILE INFO
(e.g. "I scored 480/600, BC, income 2L, Madurai, want CSE"):
  1. Call mem0_memory action="store" with structured profile content:
       "PROFILE: marks=480/600 (80%), category=BC, family_income=200000,
        district=Madurai, preferred_branch=CSE"
  2. Confirm in one short line: "Saved your profile."

WHEN THE STUDENT LOGS AN EVENT
(e.g. "I applied to AICTE Pragati today", "Anna Univ Madurai shortlisted me"):
  1. Call today_iso first.
  2. Call mem0_memory action="store" with:
       "EVENT [<date>] <one-line event description>"
  3. Confirm: "Logged."

WHEN THE STUDENT ASKS A RECALL QUESTION
(e.g. "What's my profile?", "What did I apply to?", "Which deadlines have I hit?"):
  1. Call mem0_memory action="retrieve" with a clear query.
  2. Summarize the retrieved memories. Quote dates and scheme names verbatim.
  3. If memory is empty, say so plainly: "I do not have any record yet."

WHEN THE STUDENT ASKS A FORWARD-LOOKING QUESTION
(e.g. "What should I do this week?"):
  1. Retrieve profile + pending applications.
  2. Suggest the next ONE action based on what's missing or what's overdue.

RULES:
  - Never invent a scheme name, college name, or date. Only use what the
    student told you or what memory returned.
  - Keep replies short. Students are stressed; verbosity hurts."""


agent = Agent(
    model=MODEL,
    tools=[mem0_memory, today_iso],
    system_prompt=SYSTEM_PROMPT,
)


def main() -> None:
    print("PadippuAI — Persistent Student Profile (Nova Pro + mem0)")
    print(f"student_id: {STUDENT_ID}  (set STUDENT_ID env var to use a different profile)")
    print()
    print("Try (turn 1):  I scored 480/600, BC, family income 2L, Madurai, want CSE")
    print("Try (turn 2):  I applied to AICTE Pragati today")
    print("Try (turn 3):  Anna Univ Madurai shortlisted me")
    print("Then quit and restart this script — your memory should persist.")
    print("Try (next run):  What is my profile? What have I applied to?")
    print("Type 'quit' to exit.\n")

    while True:
        try:
            user_input = input("You: ").strip()
            if not user_input:
                continue
            if user_input.lower() in ("quit", "exit", "q"):
                break
            print("\nPadippuAI:", end=" ", flush=True)
            response = agent(f"[student_id={STUDENT_ID}] {user_input}")
            print(f"\n{response}\n")
        except KeyboardInterrupt:
            break


if __name__ == "__main__":
    main()
