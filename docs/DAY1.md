# KEAL Day 1 · Manual test

**31 December 2026 · D1-RC1 · Allow 10–15 minutes.** Your decision covers the ability to follow a question and reproduce a failure. The long desktop request and Google follow-up are known routing failures. The [baseline measurements](DAY1_BASELINE.md) explain the evidence and limits.

## 1A · Match two PowerShell windows

Open two PowerShell windows in the KEAL repository. In **each window** run the following. Both hashes should match the candidate in the handoff. A fresh checkout needs the [local environment](../assistant/README.md#reinstall-the-setup-environment) first.

```powershell
Set-Location (Join-Path (git rev-parse --show-toplevel) 'assistant')
git rev-parse HEAD
git rev-parse ':/^KEAL D1-RC1'
```

**Window A** follows the current trace, or waits up to two minutes for one.

```powershell
.\.venv\Scripts\python.exe day1.py watch
```

**Window B** checks local files, ports and audio formats, replays the case twice and prints a summary. The first pass is visible live. The second checks that the same decisions occur in the same order. No microphone recording, camera, screenshot, audible playback or search request is needed here.

```powershell
.\.venv\Scripts\python.exe day1.py check --trace --report --delay-ms 1200
$LASTEXITCODE
```

Look for the same session ID, event numbers, timestamps and `T1.R1` in both windows. The number after T identifies the turn. The number after R identifies a revision. `T0.R0` covers the session and the input device. The summary appears only in B. The reader exits on `session.stop`. **Restart A for each new traced run.**

## 1B · Find the wrong action

Scroll up in either terminal. Compare the [six test inputs](ACCEPTANCE.md#day-1) with `transcript.final`, `tool.decision`, `model.input` and `turn.answer`, in that order.

| Find | What should be visible today |
|---|---|
| `T3.R1` | The entire embedded screenshot request is present. It wrongly selects `chat`. No permission prompt or capture follows. |
| `T4.R1` through `T6.R1` | The technology question enters history. The Google follow-up also goes to `chat`. No query is sent. |
| `T7.R1` through `T9.R1` | Control run with OpenCode explicitly spelled as one word. Inspect the messages in T9. The topic is present but the route is still wrong. |
| `T10.R1` and `T11.R1` | A short, direct screen request produces `pending` followed by `declined`. No acquisition occurs. |
| `replay.target` | Compare each desired action with the one observed. These differences are tracked for Day 2. |

## 1C · Read injected failures

| Find | Expected |
|---|---|
| `mic.loss` | Exactly 1,536 missing samples, one **injected** 96 ms block. A real device overflow has a separate counter. |
| `provider.unavailable` | A deliberately absent key and zero requests, even if a key exists on the machine. See `preflight.google` for the actual configuration. |
| `T13.R1` | A slow response starts, gets cancelled and finishes late. `result.discarded` follows. There is no playback for R1. |
| `T13.R2` | Only the current answer reaches `tts.ready` and simulated `playback.start`. The slow model and the lost audio block have distinct events. |

Expect a diagnostic `PASS` and exit code `0`. A missing Google key is allowed for Day 1 and blocks the live Google case on Day 2. Use this alternative for a **fixture-only** run without hardware inventory or installed model weights.

```powershell
.\.venv\Scripts\python.exe day1.py check --fixture-only --trace
```

## 1D · Restart and check normal mode

Start `watch` again in A. In B, launch the local model.

```powershell
.\.venv\Scripts\python.exe conversation.py --backend vulkan --trace
```

Type **What is 17 plus 25? Only give the number.** Then type **What number comes immediately after it? Only give the number.** Expect 42 and 43. The first `model.input` contains only the system instruction and the first question. The new session ID must differ. Type `/exit`. Check that A exits. Run the command below, ask one new question and confirm there are no trace lines. Type `/exit` again.

```powershell
.\.venv\Scripts\python.exe conversation.py
```

If Vulkan cannot start, omit `--backend vulkan` to use the CPU path. A port conflict can be worked around with `--port 11441` if that port is free. Leave unrelated processes running. Record a blocked device separately.

## Follow the speech investigation

**Repeatable control.** Run the command below in B to compare the same synthetic question with the original and current listeners. Optionally start A first. The program generates audio in memory, runs the real speech models and uses a simulated answer. Expect two original segments and one current segment at 1,200 ms. Try `250` and `2000` as well.

```powershell
.\.venv\Scripts\python.exe day1.py audio --pause-ms 1200 --trace --report
```

**Your voice.** Use headphones. Start A again. In B, run the following only when ready for microphone input. Wait for **Listening**. There is no beep.

```powershell
.\.venv\Scripts\python.exe conversation.py --voice --backend vulkan --trace
```

1. Say **“Please tell me what seventeen plus twenty-five is”**, pause for about one second, then say **“Give only the number.”** Check for one final transcript with both clauses, followed by an audible 42.
2. Say **“Please explain what OpenCode means in technology”**, pause for about one second, then **“Use Google search and answer me based on that.”** Check whether the first words, name and last clause reached the final transcript. The local model may still answer without search. Do not treat its answer as sourced.
3. Try a question of your choice. Watch for a provisional Base preview during longer speech. Only the final Small transcript is submitted. Press **Ctrl+C** to stop. A running inference may take time to finish. There is no fixed session length.

For joint testing, ask the developer to attach to `day1.py watch` in this same Windows account **while the traced session is running**. Keep the session open until the reader confirms it has joined. Additional readers can attach. No remote monitoring runs between chat turns. A late reader can see up to the last 512 events of the active session. Run one traced session at a time.

**Privacy.** Use harmless questions. Both consoles show sanitized conversation text and model messages, and terminal scrollback can remain after exit. Typed input may be echoed by the terminal. Never type real credentials. The local viewer uses a temporary pairing file without conversation content. KEAL deletes it on normal shutdown. Only `--report` writes a summary under the ignored `assistant/reports/` folder. The summary omits the transcript, model messages and media. Review it before sharing.

## Record your decision

Reply with **Day 1, commit, 1A–1D Pass / Fail / Blocked**, and the first unexpected event if any. Include the short turn ID, whether the voice test clipped your first or last words, and whether you heard the answer. If the transcript is right but the action is wrong, report the action separately. Only the owner updates the [acceptance verdict](ACCEPTANCE.md).
