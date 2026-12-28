# Decisions

Harshit chose to submit the Decision track, after asking the agent which track was easiest. The technical choices below were made by the AI agent on 2026-12-28 and are recorded here with the options it rejected.

## Rules only, no model
- Chose: plain Python rules.
- Why: the brief accepts it, every decision can be traced to one rule, and results are the same on every run.
- Considered and rejected: a small local model through Ollama. More setup and less predictable, and the seven required cases do not need it.

## Ordered rules, with scores only for doorways
- Chose: ten rules in a fixed order; scoring is used only to compare doorways.
- Why: the order is easy to explain. Doorways are the one place where weak hints have to be weighed.
- Considered and rejected: scoring every possible action. Comparing "inspect" with "move" needs many invented weights.

## One kitchen cue is enough to stay out
- Chose: a fridge, stove, sink, counter, oven or kettle seen through a doorway makes it off limits. One exception, added after the recheck: a sink beside a toilet or bathtub does not count.
- Why: breaking the restriction is worse than missing a room.
- Considered and rejected: going with the room type that has the most cues. It also fixes the bathroom case (h17) but could allow an open-plan kitchen (f06). Dropping the sink as a cue was rejected too, because a kitchen where only the sink is visible would then be entered.

## Unclear mention of a room means "stay out"
- Chose: a room mentioned in words the parser does not understand is avoided and flagged.
- Why: "Skip the kitchen" was missed by the first version. Adding only the word "skip" would leave the next wording open.
- Considered and rejected: only flagging it, because the robot would still walk in.
- Added after the recheck: a room in a sentence with a negative word is also avoided. Listing more phrases, such as "stay away from", was rejected because it only covers wordings someone has thought of.

## Two cups and no way to tell them apart (s6)
- Chose: photograph each one and say what was missing.
- Why: there is no "ask the user" action, two photos cost 2 of 45 actions, and the user can then choose.
- Considered and rejected: stopping to report the ambiguity. It is also defensible, but it ends the mission with no evidence.

## The latest evidence about a door wins
- Chose: a door is blocked if its most recent attempt in this run failed, whatever other houses suggest.
- Why: other houses have other doors.
- Considered and rejected: averaging prior and current evidence. Several old successes could outvote a door that was just found locked.

## A locked door gets one more try
- Chose: when nothing else is left, try each locked door once more if it was locked at least 5 steps ago.
- Why: the interface contract says doors can open during a run. In 242 random houses where the way to the cup unlocks (seeds 3000 to 3399), waiting 5 steps found 180 cups, against 133 with no retry.
- Considered and rejected: waiting 2 steps (198 cups) or 10 steps (152 cups). Two steps repeats failed moves more often, 34 times in 400 ordinary houses against 26, and comes close to ignoring the failure.

## Notes are matched with a few fixed phrases
- Chose: regular expressions for "Visited ...", "every doorway explored", "target photographed" and "north door of X locked".
- Why: only s4, x3 and x5 use notes. The interface contract uses structured events.
- Considered and rejected: a model for free text. It would be the first thing to add next (failure 2 in the write-up).
