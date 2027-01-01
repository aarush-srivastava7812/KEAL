# KEAL Day 1 · Manual test

**31 December 2026 · D1-RC3 · Allow 20–30 minutes.** Start with [the new saved conversation checks](#saved-conversations) to test Part 2. Cases 1A–1D below cover the trace and replay. The long desktop request and Google follow-up are known routing failures. See the [developer evidence](DAY1_BASELINE.md) for measured results and limits.

## 1A · Match two PowerShell windows

Open two PowerShell windows in the KEAL repository. In **each window** run the following. Both hashes should match the candidate in the handoff. A fresh checkout needs the [local environment](../assistant/README.md#reinstall-the-setup-environment) first.

```powershell
Set-Location (Join-Path (git rev-parse --show-toplevel) 'assistant')
git rev-parse HEAD
git rev-parse ':/^KEAL D1-RC3'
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

Scroll up in either terminal. Compare the [six test inputs](FIRST_PASS_ACCEPTANCE.md#day-1) with `transcript.final`, `tool.decision`, `model.input` and `turn.answer`, in that order.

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

## Saved conversations

Use **one PowerShell window** in the repository. These commands create a new test folder under your Windows profile. It stays selected for this PowerShell window across KEAL restarts. Keep that window open until you finish 1G. Closing it restores the default location for future terminals. Test conversations stay in that test folder. The normal library is `%LOCALAPPDATA%\KEAL\conversations.sqlite3`.

```powershell
Set-Location (Join-Path (git rev-parse --show-toplevel) 'assistant')
git rev-parse HEAD
git rev-parse ':/^KEAL D1-RC3'
$env:KEAL_MEMORY_DIR = Join-Path $env:LOCALAPPDATA ("KEAL\Tests\" + [guid]::NewGuid().ToString('N'))
$env:KEAL_MEMORY_DIR
.\.venv\Scripts\python.exe conversation.py --backend vulkan --trace
```

Both hashes should match the handoff. If you need CPU, omit `--backend vulkan`. To **restart**, type `/exit` inside KEAL, then rerun **only the final launch line** in the same PowerShell window. Type each line below at the KEAL prompt. Wait for the next prompt before continuing. The IDs assume a fresh test folder. Always use the numbers shown by `/list`, especially before deleting anything.

### 1E · Two chats, two answers

```text
/new Study
My project is Cedar.
/new Travel
My project is Lotus.
/list
/exit
```

Expect Study #1 and Travel #2, one request each. Restart. Expect `Temporary (memory only)` and an empty `/history`. Now try the following.

```text
/resume 1
What is my project name? Give only the name.
/resume 2
What is my project name? Give only the name.
/history
```

Expect **Cedar**, then **Lotus**. Inspect each `model.input` line. Study should supply only Cedar, Travel only Lotus. Check `conversation_id`, `opening_id` and `context_turns`. Reopening keeps the conversation number and changes the opening ID. The earlier terminal scrollback still exists. Travel's `/history` should contain only its two requests.

### 1F · Exact recall after interruption

Type `/new Recall`. Ask the following eight questions. On **question 4**, press **Ctrl+C once** just after `model.input` appears, while KEAL is still generating. At an idle prompt Ctrl+C closes the session. Use `/history` to check for `#4.1 [interrupted]`. If the reply already finished, use a fresh test name and repeat this case with its ID.

```text
What is 15 plus 5?
What is 2 plus 3?
What is 8 minus 3?
List the first 30 primes and explain how you found them.
What is 6 plus 1?
What is 4 times 3?
What comes after 9?
What is 20 minus 2?
```

Check `/history` for eight numbered requests, then restart. Resume Recall with its ID, normally `/resume 3`. Ask exactly these questions in order.

```text
What was my first question?
How many questions have I asked you?
/history
What was my previous question?
```

- Expect **“What is 15 plus 5?”** and **9 earlier requests**. The nine include the interrupted question once and the first recall request. The count excludes itself. The following `/history` displays ten requests. The previous question is now the count question.
- Check `tool.decision` for `action` set to `recall` and `referenced_turns` equal to `[1]`, then `[1,2,3,4,5,6,7,8,9]`. Exact recall reads saved text directly. It needs no model input. The trace's `T` number restarts with the process. `request_number` belongs to the conversation.
- Each submitted statement, question or natural-language recall request counts once, including failed attempts. Slash commands, consent replies, previews and superseded revisions add nothing. A repeated question submitted again counts again.

### 1G · Rename, cancel, delete and forget

Verify that #1 is **your disposable Study test**. Respond to the deletion prompt with `no` the first time. A missing ID must leave the active chat unchanged.

```text
/resume 1
/rename Science
/delete 1
no
/resume 999999
/list
/history
```

Expect a cancellation, an unknown-ID message, a star on Science and Cedar still in its history. Check the name in the next prompt before typing `YES`. This permanently deletes the selected chat and all its messages from the library.

```text
/delete 1
YES
/temporary
Remember the test phrase violet bicycle 749.
/history
/exit
```

The temporary history should show the phrase. Restart. Check `/list` for Travel and Recall only. Try `/resume 1` and expect rejection. Resume Travel, ask for the project name and expect **Lotus**. Inspect `/history` in both survivors. Neither should include the temporary phrase or Cedar.

### Optional voice and repeatable checks

After closing text mode, try the following in the same window, using Travel's actual ID. Wait for **Listening**, ask **“What was my first question?”** and expect the original Lotus statement. Use headphones. Press Ctrl+C to stop. Resume in text and verify the new request appears once. Session management commands are typed. Voice mode selects a session at launch.

```powershell
.\.venv\Scripts\python.exe conversation.py --voice --resume 2 --backend vulkan --trace
```

To repeat the developer checks at any time, use the following. The first command uses controlled responses. The second launches three processes with the local model. Both use disposable databases and leave your library alone. Expect `OK`, then an empty `failures` list and exit code 0.

```powershell
.\.venv\Scripts\python.exe -m unittest test_memory -v
.\.venv\Scripts\python.exe day1.py memory --backend vulkan --report
$LASTEXITCODE
```

**Storage and limits.** Named conversations autosave text in ordinary, unencrypted SQLite. Temporary is the default. `/new NAME` begins an empty saved chat and leaves any temporary text behind. Use `--new "Study notes"` or `--resume 2` at startup in either mode. Open a saved chat in one process at a time. The newest opening owns writes. Use `/resume ID` to recover after a crash. Check `/history` before resubmitting a failed request.

The full transcript is available through `/history`. Ordinary answers use up to six recent exchanges, with room for a directly matching older “My … is …” fact. Open-ended recall and summaries remain Day 2 work. No saved session restores a camera or screen grant, pending permission or pixels. Saved text can include descriptions of what you showed KEAL. Use harmless examples and avoid secrets. Recognizable credentials are masked on a best-effort basis.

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

For joint testing, ask the developer to attach to `day1.py watch` in this same Windows account **while the traced session is running**. Keep the session open until the reader confirms it has joined. Additional readers can attach. No remote monitoring runs between chat turns. A late reader can see up to 512 events from the current opening. Already connected readers continue across switches until the process ends. Run one traced session at a time.

**Privacy.** Use harmless questions. Both consoles show sanitized conversation text and model messages, and terminal scrollback can remain after exit. Typed input may be echoed by the terminal. Never type real credentials. The local viewer uses a temporary pairing file without conversation content. KEAL deletes it on normal shutdown. Only `--report` writes a summary under the ignored `assistant/reports/` folder. The summary omits the transcript, model messages and media. Review it before sharing.

## Record your decision

Reply with **Day 1, commit, 1A–1G Pass / Fail / Blocked**. Include the first unexpected case, session ID, request number, expected result and actual behavior. If testing voice, mention any clipped words or missing playback. Share only sanitized examples. Only the owner updates the [acceptance verdict](ACCEPTANCE.md).
