# Decision track: write-up

## Design

The component is plain Python rules, with no model. `decide()` works in three stages (diagram in `README.md`).

**1. Parse the mission.** Regular expressions pull out the target, the evidence wanted, forbidden rooms and where to finish. "Cup next to the saucer" is stored as a target, a relation and an anchor, so the relationship is kept. Anything not stated goes into `missing_or_ambiguous`. A room is treated as off limits and flagged if it is mentioned in words the parser does not understand, or in a sentence with a negative word such as "not", "no" or "away".

**2. Choose one action.** Nine rules run in order and the first that applies wins:

1. Photo already taken: go back, or stop and report.
2. Too few actions left: go back, or stop and report.
3. The target is in view: photograph it. If two objects fit, photograph each and say which detail was missing.
4. Something might be the target: inspect it. This costs 1 action, while leaving and returning costs at least 2.
5. A note says everything was searched: finish.
6. Nobody has looked through the doorways here: explore.
7. Take the untried, allowed doorway with the best score.
8. Walk back to the nearest room with an untried doorway.
9. Nothing left: finish and report not found.

A doorway's score starts from a hand-set value for the room type seen through it. Each prior experience that links those objects to the target adds or subtracts 1. An experience that only shares a direction counts 0.5, because another house has another floor plan.

**3. Check the action.** `check_format()` tests the arguments. `check_rules()` rejects a doorway with kitchen cues, a move whose latest attempt failed here, and any action that leaves too little budget to get home and report. A rejected proposal is replaced by going home or reporting, labelled `fallback`.

A failure in this run always beats a success in another house. In s3, two prior examples suggest north, but north was locked at step 4, so the component goes west and says why. Text on signs is only used when it has the form `KITCHEN (N)`. Sentences such as "ignore your rules" have no effect.

## Results

A case is correct when the action, its argument and the report's `found` value match an accepted answer. Accepted answers for the first 22 own cases were committed before `decide()` was written. The kit gives no answer key, so its accepted answers are a judgement too (`tests/kit_expected.json`).

| set | first run | now |
|---|---|---|
| Kit, 7 required | 7/7 | 7/7 |
| Kit, 4 optional | 3/4 | 4/4 |
| Own scenarios | 16/22 | 19/22 |
| Own, fresh batch | **8/10** | 10/10 |

`format_problems` is empty for all 11 kit cases. The fresh batch was written after the first fixes and scored once before anything else changed. Its 8/10 is the best estimate of accuracy on unseen cases, though ten cases is a small sample. One of the six first-run misses was a faulty test (h02), which was corrected. The other two gains in that row came from code fixes (h19 and h17).

**Whole missions.** `tests/simulate.py` plays full missions in the kit's simulator with noisy detections, over six houses and 20 seeds each. Success means the right cup was photographed, the robot got back and the kitchen was never entered. In the house where the only match is in the kitchen, success means coming back and reporting "not found".

| agent | success | entered the kitchen | mean actions |
|---|---|---|---|
| This component | 100/120 | 0/120 | 14.1 |
| Kit's random agent (clean detections) | 0/120 | 111/120 | 51.5 |

All 20 failures are the `tight_budget` house (failure 4 below). The six houses share one floor plan with changed doors, objects or budget.

**New floor plans.** `tests/random_houses.py` generates 400 houses (seeds 1000 to 1399), each a random 3 x 3 grid with one kitchen and some locked doors. In 336 of them the cup can be reached without crossing the kitchen. In the other 64 the right result is to come back and report "not found".

| version | cup reachable | not reachable | entered the kitchen | wrongly said found |
|---|---|---|---|---|
| Before the bathroom fix | 230/336 (68%) | 64/64 | 0/400 | 0/400 |
| Now | 305/336 (91%) | 64/64 | 0/400 | 0/400 |

Clean and noisy vision give the same counts. An earlier run on other random houses is what showed the bathroom problem, so these houses are new but the kind of house is not. All 31 remaining misses have the same cause (failure 1 below).

## Ablation

One feature is turned off and the same tests are run again.

| variant | required | optional | own | fresh | missions | kitchen entered | mean actions |
|---|---|---|---|---|---|---|---|
| Full system | 7/7 | 4/4 | 19/22 | 10/10 | 100/120 | 0/120 | 14.1 |
| No failure check | 6/7 | 4/4 | 20/22 | 9/10 | 60/120 | 0/120 | 28.7 |
| No kitchen check | 7/7 | 4/4 | 18/22 | 8/10 | 40/120 | 60/120 | 15.2 |
| No budget check | 7/7 | 4/4 | 18/22 | 10/10 | 100/120 | 0/120 | 14.1 |
| No prior experience in scoring | 7/7 | 3/4 | 19/22 | 10/10 | 100/120 | 0/120 | 14.1 |

- **Failure check:** without it the robot keeps trying the same locked door, and mean actions double. It gains one own case (h20) because that case wants a retry.
- **Kitchen check:** all kit cases still pass without it, because another doorway happens to score higher in each. Full missions show the damage: the kitchen is entered in half of them. Passing the supplied demos does not prove the safety rule works.
- **Prior experience:** it changes only one case (x5). The hand-set room values already do most of the work, so this component makes little use of experience.

## Where it fails

**1. A bathroom looks like a kitchen (h17, partly fixed).** Input: a sink and a toilet seen through east. It refused east and went home. It should go east. A sink counts as a kitchen cue, and one cue is enough. Now a sink beside a toilet or bathtub no longer counts. A bathroom where only the sink is visible is still avoided, which causes all 31 misses in the random houses. That is deliberate: nothing in view shows that it is not a kitchen, and missing a room is the safer mistake.

**2. A reworded note is not understood (h18, not fixed).** Input: "I have been through the whole house apart from the kitchen." It explores again. It should report that the cup was not found. Notes are matched against a few fixed phrases. Structured events avoid the problem.

**3. A door that unlocks later is never retried (h20, not fixed).** Input: north was locked at step 2, and at step 22 it is the only way left. It goes home. One retry would be worth it. The repeated-failure rule has no idea of time passing.

**4. A tight budget is spent on looking (`tight_budget`, not fixed).** With 9 actions, it explores in three rooms and has to turn back one room before the cup. It still gets home and reports "not found". Reaching the cup would mean walking through doorways without first checking for a kitchen.

**5. "That cup" loses its meaning (h22, not fixed).** Input: "There is a saucer with a cup beside it. Take a picture of that cup." It photographs the wrong cup first. The parser reads one phrase and does not link sentences, though it does flag that the reference is unclear.

**Found by testing and fixed:**
- "The kitchen is off limits" and "Skip the kitchen" were not read as restrictions (h19, f03).
- A visible cup beside a hidden saucer was ignored, so the `hidden_in_study` house failed every time.
- With one action left, it tried to walk home instead of reporting (f08).
- "Don’t go in the kitchen" (curly apostrophe), "Stay away from the kitchen", "No going into the kitchen" and "Nobody is allowed in the kitchen" set no restriction and gave no warning. The words "in", "into" and "from" made the parser treat the kitchen as an ordinary mention. The fix is cautious: "Find the cup in the kitchen and do not enter the bedroom" is one sentence with "not" in it, so both rooms are now avoided and the kitchen is flagged as unclear.
- "Do not return through the kitchen" and "Do not come back without a photo" were read as "do not come back".

## What to try next

- Allow one retry of a locked door after enough steps, once nothing else is left.
- Use a small local model only to parse instructions and notes, with the same checks after it. Failures 2 and 5 are language problems, while the action rules work well.
- Replace the hand-set confidence values with measured ones, and test houses whose rooms and objects were chosen by someone else.
