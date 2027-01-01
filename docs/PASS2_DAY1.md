# KEAL · Day 1 voice trial

Pass 2 · 1 January 2027 · [Manual card](ACCEPTANCE.md#day-1) · [Plan](SIX_DAY_PLAN.md#day-1)

## What you can tell a customer

> KEAL is a Windows voice prototype that listens in English and answers aloud on your computer. You can ask a question, follow up, correct a topic, do simple arithmetic, and return to separate saved conversations. A diagnostic view shows what it heard and which action it selected. This trial demonstrates web-search routing and screen permission using simulations. It cannot fetch current results, see your screen or take photos in this mode.

Model answers can be inaccurate. Do not demonstrate this as verified research, instant conversation, production-grade interruption handling, multilingual voice or autonomous desktop control. There is no wake word requirement. A running voice session listens until you stop it.

## Start the trial

Windows PowerShell, from any directory on this prepared laptop. Use headphones. The command opens the real microphone and speaker. It does not open the camera or capture a screen. Use harmless examples.

```powershell
Set-Location -LiteralPath 'D:\Opencode_\Voice-video-assitant\assistant'
.\.venv\Scripts\python.exe conversation.py --voice --simulate --backend vulkan --trace
```

Keep **`--simulate`**. Omitting it selects the older prototype, whose tool behavior and permissions differ. A fresh setup needs the existing [runtime and weights](../assistant/README.md#reinstall-the-setup-environment). If Vulkan is unavailable repeat with `--backend cpu`. If the default port is busy the app can pick another free loopback port.

Wait for “I'm ready. Go ahead.” Then speak normally. No beep or timed four-second recording. Pause at the end of a question. For the baseline let each reply finish before speaking. Try your own wording and topics. Press **Ctrl+C** to stop.

**Live diagnostics.** The same window displays events. To mirror them in a separate PowerShell window while the trial runs, use the command below. Run only one traced session at a time so the viewer attaches to the intended process.

```powershell
Set-Location -LiteralPath 'D:\Opencode_\Voice-video-assitant\assistant'
.\.venv\Scripts\python.exe day1.py watch
```

**Optional file.** Add `--save-trace` to the voice command to write a new JSONL file under `assistant\traces`. The path prints at startup. An existing `KEAL_TRACE_FILE` environment setting also enables file output with `--trace`. Use `Remove-Item Env:KEAL_TRACE_FILE -ErrorAction SilentlyContinue` to clear that setting in this shell. Files contain conversation text, prompts, selected facts and replies, including from temporary sessions. Common credentials are masked, personal details may remain. Keep them private. Trace files contain no raw audio or captures. Named chats save text separately in unencrypted local SQLite.

## How far can you test?

| Try your own variant | Expected behavior |
|---|---|
| “Why do leaves look green?” then “Tell me more about that.” | Spoken local explanation and follow-up. Check the facts yourself. |
| “What is 32 times 3?” then “Add 4 to that.” | 96 then 100. Simple two-operand calculations and short follow-ups only. |
| “My favorite color is violet.” then “What is my favorite color?” | Recalls the stated fact in this conversation. Try a correction and a different saved session. |
| “What was my first question?” or “How many questions have I asked?” | Local journal recall. Permission replies belong to the pending request. |
| “I meant Mercury the planet. Please do a web search about that.” | A spoken simulation naming the topic. Inspect the query. No pages or citations. |
| “Search Google.” then supply your own topic | It asks for a subject and uses it in one simulated Google request. |
| “What do you see?” then “Yes.” | It still needs a source. No screen or camera operation. |
| “Take a screenshot.” then “Yes, you can.” then repeat the approval | Exactly one simulated screen result. Another explicit screen request can reuse that opening's grant. No real screenshot. |
| Ask for a screen check in a fresh opening and say “No thanks” or wait over 30 seconds before agreeing | No tool call. A new screen request requires fresh consent. |
| “What's in my hand?” | An explicit camera-unavailable response. No photo. |

### Check saved sessions across restarts

To avoid colliding with existing names, use an isolated test library in the same PowerShell window. Run the first line **once**. Keep this shell open. Run the next lines one at a time, speaking after each greeting and pressing Ctrl+C between launches.

```powershell
$env:KEAL_MEMORY_DIR = Join-Path $env:LOCALAPPDATA ("KEAL\Tests\" + [guid]::NewGuid().ToString('N'))
.\.venv\Scripts\python.exe conversation.py --voice --simulate --backend vulkan --trace --new Study
.\.venv\Scripts\python.exe conversation.py --voice --simulate --backend vulkan --trace --new Travel
```

In Study say “My project is Aurora.” In Travel choose a different name. Note the printed `Active: #...` IDs. These commands prompt for the actual numbers so you need not guess.

```powershell
$study = Read-Host 'Study ID number'
.\.venv\Scripts\python.exe conversation.py --voice --simulate --backend vulkan --trace --resume $study
$travel = Read-Host 'Travel ID number'
.\.venv\Scripts\python.exe conversation.py --voice --simulate --backend vulkan --trace --resume $travel
```

Ask “What is my project name?” in each. Repeat the top command without `--new` or `--resume` for a temporary conversation. It should have neither name. If you lose the numbers, run `.\.venv\Scripts\python.exe conversation.py` and enter `/list` then `/exit` inside KEAL. Session selection is by launch options or text commands. Closing this PowerShell window clears the test directory override and leaves its local test files in place.

### Read the trace

1. `transcript.final` shows the committed words. Ignore provisional partials when deciding what ran.
2. `context.selected` and `planner.input` show relevant turns and what the local planner received. Simple arithmetic, journal lookups and approval checks can skip the model.
3. `plan.proposed` is the raw suggestion. `policy`, `interpretation` and `tool.decision` show the final route, subject and argument selection. A suggestion is not a call.
4. `permission` identifies approval, reuse or refusal. `tool.call` shows the simulated call count. `tool.result` and `answer.evidence` must agree on the ID.
5. `model.input` and `model.output` show the chat prompt and reply when used. `response.ready` shows spoken text. `playback.start` reports software time from committed turn.

Report the candidate revision, case number, what you said, the first incorrect stage and a sanitized excerpt. Only the owner marks the [four manual cases](ACCEPTANCE.md#day-1) passed.

## Developer evidence

**Candidate** P2-D1-RC1, implementation `806962e`. Original baseline `deb509c`. The previous plan and in-progress greeting and local trace changes were preserved separately in `8065173` and `09d6aaa`. Rollback reference for this pass is `09d6aaa`, an unaccepted prototype. To inspect it use a separate checkout and the corresponding setup instructions. No earlier owner sign-off is assumed.

**Environment.** Windows, Python 3.13.2, portable Ollama 0.40.26, Qwen3-VL 2B Instruct on Vulkan, RTX 4050 Laptop 6,141 MiB. Whisper Small CPU int8, Base preview with tracing, faster-whisper 1.2.1, CTranslate2 4.9.5, Silero v6, Kokoro ONNX 0.7.0 with af_heart, ONNX Runtime 1.32.0, sounddevice 0.5.3. Input 16 kHz mono and output 24 kHz mono supported. Ports 11436 and 11439 initially free. The sandbox could not verify the server owner via Windows tasklist. Repeating with normal Windows process visibility passed without bypassing the ownership check. No SerpApi key was present. Day 1 uses zero external web or visual adapters.

**Baseline and fixes.** 79 tests passed before changes. Replaying three embedded searches after a homophone correction routed all three to chat and twice referenced the older subject. An extended affirmative discarded the pending screen request. The new local model proposes an action and topic. The controller checks request wording, grounds the subject in user input, resolves corrections, validates calls and resumes scoped pending consent. Generic language patterns, permission rules, arithmetic and memory logic are deterministic. Chat answers come from the model. No topic-to-answer table is used by the harness. The old product-specific system hint was removed and the regression assertion now requires an unchanged system prompt. The legacy prototype still has specialized routing outside this trial.

**Reproduce** from the assistant directory. The first two commands require no live tools. The third uses local weights and generated speech with a playback sink. No private audio is needed.

```powershell
.\.venv\Scripts\python.exe -m unittest discover
.\.venv\Scripts\python.exe harness_replay.py
.\.venv\Scripts\python.exe -u -X utf8 harness_replay.py --model --speech
```

| Check | Observed on candidate |
|---|---|
| Regression suite | 98/98. Includes 19 additional tests, random subject strings, consent, stale work, trace masking, greeting timing and a real timeout. |
| Deterministic control | 12/12 scenarios. Neutral test planner, fake clock, expected/actual diffs on failure. Network and device adapters blocked. |
| Local model with simulated tools | 12/12 final scenarios. Raw proposed action agreed with the final expected route for 12/15 planner calls. These are known regression cases, not an unseen accuracy estimate. |
| Generated voice | 13/13 checks of route, expected answer fragment and non-silent output. Kokoro-generated input → detector → Whisper Small → controller → Kokoro → in-memory output. The model handles chat and proposals. The other routes include deterministic recall and approvals. |
| Restart | Two separate CLI processes, two named conversations and temporary mode. Both facts recovered separately, no temporary fact in SQLite, fresh screen prompt after resume. |
| Extra local-model checks | Both the answer and the simulated follow-up query changed after switching a programming language to a snake and a car brand to an animal. All three previously missed search forms used the corrected spelling. One extended approval triggered one simulated call. Duplicate approval triggered zero more. |

**Timing.** The final 13 generated turns took 4.38 s median and 6.69 s maximum from commitment to in-memory playback start. The configured silence interval is another 1.536 s. Physical output latency and real-room recognition remain unmeasured. The warm-up moved a 7.46 s model load to startup in this run. A longer follow-up in an earlier run took 17.12 s. Shorter requested replies helped in this sample, but length and accuracy still vary. No general latency guarantee.

**Open work.** Owner cases 1A–1D, real microphone clipping, speaker echo, sustained interruptions, uncommon phrasings, factual verification and broader held-out evaluation. The input model currently expects English. Do not infer live provider or device readiness from simulation.
