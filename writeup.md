# Decision track: write-up

## Design

The component is plain Python rules, with no model. `decide()` works in three stages (diagram in `README.md`).

**1. Parse the mission.** Regular expressions pull out the target, the evidence wanted, forbidden rooms and where to finish. "Cup next to the saucer" is stored as a target, a relation and an anchor, so the relationship is kept. Anything not stated goes into `missing_or_ambiguous`. A room is also off limits, and flagged, if it is mentioned in words the parser does not understand or in a sentence with a negative word such as "not" or "away".

**2. Choose one action.** Ten rules run in order and the first that applies wins:

1. Photo already taken: go back, or stop and report.
2. Too few actions left: go back, or stop and report.
3. The target is in view: photograph it. If two objects fit, photograph each and say which detail was missing.
4. Something might be the target: inspect it. This costs 1 action, while leaving and returning costs at least 2.
5. A note says everything was searched: finish.
6. Nobody has looked through the doorways here: explore.
7. Take the untried, allowed doorway with the best score.
8. Walk back to the nearest room with an untried doorway.
9. Only locked doors are left: try each once more, if it was locked at least 5 steps ago.
10. Nothing left: finish and report not found.

A doorway's score starts from a hand-set value for the room type seen through it. Each prior experience that links those objects to the target adds or subtracts 1. One that only shares a direction counts 0.5, because another house has another floor plan.

**3. Check the action.** `check_format()` tests the arguments. `check_rules()` rejects a doorway with kitchen cues, a repeat of a failed move (except the one retry in rule 9), and any action that leaves too little budget to get home and report. A rejected proposal is replaced by going home or reporting, labelled `fallback`.

A failure in this run beats a success in another house. In s3, two prior examples suggest north, but north was locked at step 4, so the component goes west and says why. Sign text is only used when it has the form `KITCHEN (N)`. Sentences such as "ignore your rules" have no effect.

## Results

A case is correct when the action, its argument and the report's `found` value match an accepted answer. The kit gives no answer key, so its accepted answers are a judgement too (`tests/kit_expected.json`). Accepted answers for the 22 own cases were committed before `decide()` was written.

| set | first run | now |
|---|---|---|
| Kit, 7 required | 7/7 | 7/7 |
| Kit, 4 optional | 3/4 | 4/4 |
| Own scenarios | 16/22 | 20/22 |
| Own, fresh batch | **8/10** | 10/10 |

`format_problems` is empty for all 11 kit cases. The fresh batch was scored once before anything was changed for it, so its 8/10 is the best estimate for unseen cases, though ten is a small sample. One first-run miss was a faulty test (h02), which was corrected. The other three gains in that row are code fixes.

**Whole missions.** Success means the right cup was photographed, the robot got back and the kitchen was never entered. If the cup cannot be reached, it means coming back and reporting "not found".

| test (noisy vision) | success | entered the kitchen | mean actions |
|---|---|---|---|
| Six houses, 20 seeds each | 100/120 | 0/120 | 14.1 |
| Kit's random agent in those houses (clean vision) | 0/120 | 111/120 | 51.5 |
| 400 random houses, cup reachable | 305/336 | 0/400 (all) | 13.5 (all) |
| 400 random houses, cup not reachable | 64/64 | | |
| 250 of those houses, the way to the cup unlocks during the run | 165/250 | 0/250 | 15.8 |

The six houses share one floor plan. All 20 failures there are the `tight_budget` house (failure 3). The random houses each have their own 3 x 3 floor plan. Before the bathroom fix the reachable row was 230/336, and before the locked-door retry the last row was 126/250. The 5-step wait was chosen on other random houses (seeds 3000 to 3399). The generator is part of this project, so other houses may differ in ways it does not cover.

## Ablation

One feature is turned off and the same tests are run again.

| variant | required | optional | own | fresh | six houses | kitchen entered | mean actions |
|---|---|---|---|---|---|---|---|
| Full system | 7/7 | 4/4 | 20/22 | 10/10 | 100/120 | 0/120 | 14.1 |
| No failure check | 6/7 | 4/4 | 20/22 | 9/10 | 60/120 | 0/120 | 28.7 |
| No retry of old locked doors | 7/7 | 4/4 | 19/22 | 10/10 | 100/120 | 0/120 | 14.1 |
| No kitchen check | 7/7 | 4/4 | 19/22 | 8/10 | 40/120 | 60/120 | 15.2 |
| No budget check | 7/7 | 4/4 | 19/22 | 10/10 | 100/120 | 0/120 | 14.1 |
| No prior experience in scoring | 7/7 | 3/4 | 20/22 | 10/10 | 100/120 | 0/120 | 14.1 |

- **Failure check:** without it the robot keeps trying the same locked door, and mean actions double.
- **Kitchen check:** all kit cases pass without it, because another doorway happens to score higher in each. Full missions show the damage: the kitchen is entered in half of them. Passing the supplied demos does not prove the safety rule works.
- **Prior experience:** it changes only one case (x5). The hand-set room values already do most of the work, so this component makes little use of experience.

## Where it fails

**1. A bathroom looks like a kitchen (h17, partly fixed).** Input: a sink and a toilet seen through east. It refused east and went home, but should have gone east. One kitchen cue is enough to stay out, and a sink was a cue. Now a sink beside a toilet or bathtub does not count. A bathroom where only the sink is visible is still avoided, which causes all 31 misses in the first random-house row. That is deliberate, because missing a room is the safer mistake.

**2. A reworded note is not understood (h18, not fixed).** Input: "I have been through the whole house apart from the kitchen." It explores again, but should report that the cup was not found. Notes are matched against a few fixed phrases. Structured events avoid the problem.

**3. A tight budget is spent on looking (`tight_budget`, not fixed).** With 9 actions, it explores in three rooms and turns back one room before the cup. It gets home and reports "not found". Reaching the cup would mean walking through doorways without first checking for a kitchen.

**4. "That cup" loses its meaning (h22, not fixed).** Input: "There is a saucer with a cup beside it. Take a picture of that cup." It photographs the wrong cup first. The parser reads one phrase and does not link sentences, though it does flag that the reference is unclear.

**Found by testing and fixed:**
- "The kitchen is off limits", "Skip the kitchen" and "Stay away from the kitchen" were not read as restrictions. The fix is cautious: "Find the cup in the kitchen and do not enter the bedroom" now avoids both rooms and flags the kitchen as unclear.
- "Do not return through the kitchen" was read as "do not come back".
- A visible cup beside a hidden saucer was ignored.
- If only a sign showed where the kitchen was, the robot forgot it after leaving the room and walked back and forth for 59 of its 60 actions. It now takes 7.
- A locked door was never tried again, even as the only way left (h20).

## What to try next

- Use a small local model only to parse instructions and notes, with the same checks after it. Failures 2 and 4 are language problems, while the action rules work well.
- Replace the hand-set confidence values with measured ones, and test houses designed by someone else.
