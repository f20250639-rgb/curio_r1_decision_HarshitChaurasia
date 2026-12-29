# Development log

## 2026-12-28
- Did: read the tasks and kit, compared the three tracks and picked Decision. Created the repository. The AI agent then built `decision.py`, 32 own scenarios, a simulator test, an ablation and drafts of the documents.
- Broke / got stuck on: the first run got 16 of 22 own scenarios. The parser missed "the kitchen is off limits". The simulator showed that a cup beside a hidden saucer was ignored. A second batch of scenarios showed that "skip the kitchen" was missed too. One of the tests (h02) was itself wrong.
- Did, later the same evening: had the agent recheck everything on a Windows computer. All saved results came out the same. Extra checks found more ignored ways of banning the kitchen, a misread "do not return through the kitchen", and bathrooms mistaken for kitchens. The agent fixed these and added tests and `tests/random_houses.py`. Reachable cups found in random houses went from 230 to 305 of 336.
- Did, last: asked the agent to finish everything it could. It added one retry of old locked doors (h20) and found a new bug: a kitchen known only from a sign made the robot walk back and forth until its actions ran out. Fixed, with a test.
- Next: read through all the code, record the video, add its link, and submit.

## 2026-12-29
- Did: went through the brief's submission list with the agent. Harshit decided to submit without the screen recording. The agent updated the records to say so and added the rest of the chat log.
- Did, later: Harshit added a test, `test_my_own_wording`, from a layout the agent gave.
- Broke / got stuck on: that test failed at first because its expected answer was wrong, not the robot's. The agent corrected it. `decision.py` was not changed.
- Next: send the submission form. After that, the ideas under "What to try next" in `writeup.md`.
