# Agent setup

## Tools
- Agent and model: Claude (Claude Opus 5.6) in the Claude app, working in its own cloud workspace and pushing to this repository through the GitHub connection.
- Recheck and fixes: Claude (Claude Opus 5.6) in Claude Code, Claude desktop app on Windows 11.
- Editor and extensions: a GitHub Codespace was created for the repository. The agent did not use it, and no extensions were needed.
- Python version: 3.13 in the agent's cloud workspace, 3.14.2 on Windows.

## Recreate the environment

```bash
git clone https://github.com/f20250639-rgb/curio_r1_decision_HarshitChaurasia
cd curio_r1_decision_HarshitChaurasia
python -m pip install -r requirements.txt
python smoke_test.py
python -m pytest -q tests
```

## Agent instructions and config
No project rules file or custom configuration was written for the agent. The instructions were the chat messages, the two task PDFs and the kit. Claude's built-in system prompt is not visible to the user.

## Logs
`agent/logs/2026-12-28_decision.md` holds the whole conversation, converted from the app's export. The note at its top says what was left out or redacted.

## Screen recording
Not included in this submission.
