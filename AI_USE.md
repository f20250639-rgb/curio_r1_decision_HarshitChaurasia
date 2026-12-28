# AI use

| agent and model | what you used it for | which files / parts |
|---|---|---|
| Claude (Claude Opus 5.6) in the Claude app | Comparing the three tracks | none |
| Claude (Claude Opus 5.6) in the Claude app | Writing the component | `round1/track2_decision/starter/decision.py` |
| Claude (Claude Opus 5.6) in the Claude app | Writing the scenarios, simulator test, ablation and pytest file | `tests/` |
| Claude (Claude Opus 5.6) in the Claude app | First drafts of the documents | `README.md`, `writeup.md`, `DECISIONS.md`, `DEVLOG.md`, `AI_USE.md`, `agent/SETUP.md` |

How you split the work before handing it to the agent:

TODO (Harshit)

One thing the agent got wrong, and how you caught it:

TODO (Harshit): something you found yourself while checking. Mistakes the agent found through its own tests are in `writeup.md` under "Found by testing and fixed".

One part you wrote or rewrote fully yourself, and why:

TODO (Harshit)

If you used a mock instead of a real model (Decision track), say which behaviour you tested without one:

No model and no mock were used. All behaviour comes from rules.
