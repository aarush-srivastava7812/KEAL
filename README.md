# KEAL

KEAL is a Windows voice and vision assistant in development. The goal for Day 6 is a launchable desktop app you can test independently, with natural follow-ups, multilingual speech, source-backed search and permission-based camera and screen observations.

**Start here** · [Six-day delivery plan](docs/SIX_DAY_PLAN.md) · [Daily manual tests and sign-off](docs/ACCEPTANCE.md) · [Windows setup and model downloads](assistant/README.md)

## Current build

**Day 1 · D1-RC2 · 31 December 2026** · [Test saved conversations](docs/DAY1.md#saved-conversations) · [Run the two-window trace](docs/DAY1.md) · [Inspect the evidence](docs/DAY1_BASELINE.md). Owner acceptance is pending. From `assistant`, run `.\.venv\Scripts\python.exe day1.py check --fixture-only` to reproduce the faults without hardware or search. The diagnostic pass includes two known conversation failures.

The prototype runs in PowerShell. It has a local one-question voice path, experimental continuous conversation, and separate search and vision checks. A live English question was answered using Whisper Small, Qwen3-VL 2B and Kokoro-82M. The latest review reproduced a missed desktop request and a search follow-up that went straight to the model. Continuous speech still loses words in some sessions. The six milestones below are release targets.

| Day | What you should be able to demonstrate | Milestone |
|---|---|---|
| 1 | Follow the trace, replay a failure and resume independent saved conversations | [Trace, replay and memory](docs/SIX_DAY_PLAN.md#day-1) |
| 2 | Ask about OpenCode, then request a real search and check the sources | [Conversation and search](docs/SIX_DAY_PLAN.md#day-2) |
| 3 | Grant camera and desktop access separately, then inspect a symbol | [Vision](docs/SIX_DAY_PLAN.md#day-3) |
| 4 | Activate by voice and speak English, Hindi or Hinglish through a pause | [Listening](docs/SIX_DAY_PLAN.md#day-4) |
| 5 | Interrupt, correct and continue a spoken conversation across tools | [Backend release candidate](docs/SIX_DAY_PLAN.md#day-5) |
| 6 | Run the same tasks from an original Windows interface after a clean launch | [Desktop release](docs/SIX_DAY_PLAN.md#day-6) |

## Run the existing prototype

Follow the [setup guide](assistant/README.md#reinstall-the-setup-environment) on a fresh machine. Model weights, the portable runtime, personal data and credentials stay local. From the repository root in PowerShell, run the checks and start a text session.

```powershell
Set-Location .\assistant
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe conversation.py
```

KEAL starts in temporary mode. Type `/new Study` for a new locally saved chat, `/list` for IDs, `/resume 1` to reopen an ID, `/history` for the transcript and `/help` for all commands. Text in a named chat autosaves in unencrypted SQLite under `%LOCALAPPDATA%\KEAL`. Type `/exit` to leave.

For continuous voice, use a headset and run `.\.venv\Scripts\python.exe conversation.py --voice`. Use `--resume 1` with your saved ID in either mode. Add `--trace` to see the turn events and `--backend vulkan` to try the tested RTX 4050 profile. Press **Ctrl+C** to exit voice mode. The separate `voice_turn.py` probe uses a beep and records one question.

## Working agreement

Use the daily prompt in the [plan](docs/SIX_DAY_PLAN.md#how-to-use-this-plan). Every implementation request ends with something runnable or inspectable, verification evidence, and an exact next check. The developer runs all feasible checks first. The tester receives one complete daily build and records the result in the [scorecard](docs/ACCEPTANCE.md). An unchecked item is still open.
