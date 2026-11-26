# 3-minute demo script

Run from the recorded traces, so it works with no key and no network:

    PYTHONPATH=scripts .venv/bin/streamlit run scripts/app/replay_demo.py

Pick the question from the dropdown. The screen says "RECORDED RUN" on purpose: say so out loud in the first sentence.
The recorded runs show the plain-language rewrite where one passed the checks (3 of 6; the others show the verified original, which is the safety net). On demo-1 open "Show sources" once to show the exact quote behind each numbered reference, and "Show exact wording" for the verified original.

## Main path (about 3 minutes)

| Time | Pick | Say | Point at |
|---|---|---|---|
| 0:00 | none | "Policy documents are long and similar. This tool answers questions about four health policies, quotes the clause, and refuses when the text does not say. It is decision support, not insurance advice." | The warning banner |
| 0:20 | demo-1 AYUSH (Care Classic) | "A plain clause question. It finds the benefit, quotes it, and adds the conditions: the claim must be admissible as in-patient care, the practitioner must be licensed, treatment in India." | The bracketed citation after each sentence |
| 0:55 | demo-3 missing field (ReAssure) | "A cost question without ages. It does not guess a price. The analyzer sees the missing field and asks for it." | The one-line question back: who is covered |
| 1:20 | demo-5 cost comparison | "With ages 62 and 60, Delhi, 10 lakh, the agent calls the cost engine. The model does not do arithmetic. Care Classic comes out lower." | The assumption note: eldest member's age was used because the wording does not say |
| 2:00 | demo-2 indirect (blacklisted hospital) | "A story, not a clause. It finds the exclusion and the accident exception, and says what the passages do not cover: how stabilization is measured." | "Probably only partly", and the quoted clause |
| 2:40 | none | "Numbers: on 65 final questions the default answers 48 correctly and never wrongly abstains. The improved RAG baseline wrongly abstained 20 times. Everything is in the README, section 4, including the limits." | README, section 4 |

## Backups, if there is time or a question

- demo-4 not stated (claim settlement ratio): shows the refusal with what it searched. Use it if asked "does it make things up".
- demo-6 compare four policies on pre-existing waiting period: a table with one citation per row. Aspire shows 12, 24 or 36 months, so use it to show the answer follows each document, not one guess.

## Things to check before the interview

1. Replay all six once. Confirm the screen shows the question, answer and citations for each.
2. demo-5 prints "GST is 0". Know why: read what the cost engine says about GST for these rate charts before you are asked.
3. demo-5 says Delhi is in zone 1 and applies a 35% loading on a Zone 3 base. Be ready to explain in one line where that comes from in the wording.
4. The numbers in the last line come from the README results section. If you re-run anything, update them first.
