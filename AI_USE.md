# AI use

| agent and model | what you used it for | which files / parts |
|---|---|---|
| Claude (Claude Opus 5.6) in the Claude app | Comparing the three tracks | none |
| Claude (Claude Opus 5.6) in the Claude app | Writing the component | `round1/track2_decision/starter/decision.py` |
| Claude (Claude Opus 5.6) in the Claude app | Writing the scenarios, simulator test, ablation and pytest file | `tests/` |
| Claude (Claude Opus 5.6) in the Claude app | First drafts of the documents | `README.md`, `writeup.md`, `DECISIONS.md`, `DEVLOG.md`, `AI_USE.md`, `agent/SETUP.md` |
| Claude (Claude Opus 5.6) in Claude Code, desktop app | Rechecking the work, fixing the problems it found, adding tests | `decision.py`, `tests/random_houses.py`, `tests/test_decision.py`, `tests/results/` |
| Claude (Claude Opus 5.6) in Claude Code, desktop app | Completing the documents, including this file, and converting the chat log | all `.md` files, `agent/logs/` |

How you split the work before handing it to the agent:

The work was handed over in three large pieces: compare the tracks, build the Decision track, then recheck it and finish what was left. The agent chose the smaller steps inside each piece (parser, memory and checks, own scenarios, action chooser, simulator, ablation, documents).

One thing the agent got wrong, and how you caught it:

The write-up claimed that a room mentioned in unclear words is treated as off limits. That was false: "Stay away from the kitchen" set no restriction at all. It was caught when Harshit asked for the work to be rechecked and the agent tried new wordings. The agent found the exact fault, not Harshit.

One part you wrote or rewrote fully yourself, and why:

No part was written without the agent's help. The closest is `test_my_own_wording` in `tests/test_decision.py`. Harshit chose the sentence and typed the test from a layout the agent gave. The expected answer was wrong at first (`["BATHROOM"]`, for a sentence that forbids no room), and the agent corrected it to `[]`. The test checks that a room which is only mentioned is not treated as off limits.

Harshit also planned to write the fix for the wording problem, then asked the agent to do it.

If you used a mock instead of a real model (Decision track), say which behaviour you tested without one:

No model and no mock were used. All behaviour comes from rules.
