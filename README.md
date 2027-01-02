# KEAL

KEAL is a Windows voice and vision assistant in development. The goal for Day 6 is a launchable desktop app you can test independently, with natural follow-ups, multilingual speech, source-backed search and permission-based camera and screen observations.

**Start here** · [Six-day delivery plan](docs/SIX_DAY_PLAN.md) · [Daily manual tests and sign-off](docs/ACCEPTANCE.md) · [Windows setup and model downloads](assistant/README.md)

## Pass 2 · January 1–6, 2027

[Combined Day 1 and Day 2 voice trial](docs/PASS2_DAY2.md) · [Day 1 simulation](docs/PASS2_DAY1.md) · [Research and failure analysis](docs/HARNESS_RESEARCH.md) · Both owner decisions are pending.

From the repository root on the prepared Windows laptop, run the following with headphones. Wait for the greeting, speak naturally, and press Ctrl+C to finish. Speech and chat run locally. Research sends public queries to free providers and returns supporting links. Screen access is simulated and the camera is disabled.

```powershell
Set-Location .\assistant
.\.venv\Scripts\python.exe conversation.py --voice --research --backend vulkan --trace
```

Keep `--research` for Day 2. Add `--offline` to suppress all web traffic or replace `--research` with `--simulate` for the original Day 1 checks. Google via SerpApi is optional and remains unverified without a key. Explicit Google requests require agreement before switching to free search. Use only harmless test data with diagnostic traces.

## Previous build

**Day 2 / D2-RC1 / 1 January 2027** - [Launch and manual checks](docs/DAY2.md) - [Developer evidence](docs/DAY2.md#developer-evidence). Both owner decisions are pending. Free retrieval was tested live. The Google case is blocked without a SerpApi key.

Typed and spoken turns now share clarification, arithmetic, conversation memory and web retrieval. Search and image requests can send the selected query to free providers. Use `--offline` for local-only conversation or `--google` with a configured SerpApi key to opt into credit use. From `assistant` run `.\.venv\Scripts\python.exe day2.py` for controlled checks or add `--speech` for generated speech.

| Day | What you should be able to demonstrate | Milestone |
|---|---|---|
| 1 | Speak to KEAL through simulated tools and verify saved conversations | [Harness, replay and memory](docs/SIX_DAY_PLAN.md#day-1) |
| 2 | Ask about OpenCode, then request a real search and check the sources | [Conversation and search](docs/SIX_DAY_PLAN.md#day-2) |
| 3 | Grant camera and desktop access separately, then inspect a symbol | [Vision](docs/SIX_DAY_PLAN.md#day-3) |
| 4 | Activate by voice and speak English, Hindi or Hinglish through a pause | [Listening](docs/SIX_DAY_PLAN.md#day-4) |
| 5 | Interrupt, correct and continue a spoken conversation across tools | [Backend release candidate](docs/SIX_DAY_PLAN.md#day-5) |
| 6 | Run the same tasks from an original Windows interface after a clean launch | [Desktop release](docs/SIX_DAY_PLAN.md#day-6) |

## Run the previous prototype without simulation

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
