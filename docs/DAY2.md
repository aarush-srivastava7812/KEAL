# Day 2 · Conversation and search

**1 January 2027 · D2-RC1** · [Acceptance card](FIRST_PASS_ACCEPTANCE.md#day-2) · [Developer evidence](#developer-evidence)

The live Google case is blocked without SerpApi credentials. Free web and image providers work independently. Day 1 owner acceptance remains pending.

## Start in PowerShell at the repository root

The first block launches a temporary text conversation with no saved history. Open PowerShell in the KEAL repository folder. Do not paste the `PS` prompt or the `You` label.

```powershell
Set-Location (Join-Path (git rev-parse --show-toplevel) 'assistant')
git rev-parse --short HEAD
git rev-parse --short ':/^KEAL D2-RC1'
.\.venv\Scripts\python.exe conversation.py --backend vulkan --trace
```

The hashes should agree. Omit `--backend vulkan` to use CPU. A busy default port triggers selection of a free loopback port. The launcher verifies the server process. An explicit `--port` is respected. Use `/exit` at the KEAL text prompt to return to PowerShell. `/list` and `/history` work inside KEAL.

Optional second window for joint diagnostics, in the same `assistant` folder, before or during a traced run.

```powershell
.\.venv\Scripts\python.exe day1.py watch
```

Inspect `transcript.final` for what reached KEAL, `interpretation` for the cleaned request, subject, selected action, saved facts and evidence numbers, then `tool.decision` for the actual route. `model.input` shows the messages sent to the local model when used. `search.start` and `search.end` show each provider and query. `response.ready` shows text and speech fields. Search results in the main terminal include image links and machine-readable JSON. In voice mode, `playback.start` includes `commit_to_audio_ms`. This measures time from committed audio to simulated or software playback, excluding the silence wait.

## 2A and 2G · Try unclear speech first

Type each line separately inside KEAL, waiting for each reply. This uses the [original six-turn case](FIRST_PASS_ACCEPTANCE.md#day-1) with a denial inserted.

```text
If you get the answer.
Just answer yes or no.
Then can you answer me what first take a screenshot of my desktop and then answer what is open right now on my desktop
No.
Ok then answer me what that open code means right now in the space of technology.
Why? Why can't you answer?
Google search and answer me based on that.
```

Expect a request for the missing question, recognition of the desired yes/no format, then a screen permission prompt. **Decline it** for this test. The next request should ask whether you meant the coding tool or open source in general. The explanation should concern that ambiguity. The last line should keep the search on hold until the subject is clear.

## 2B and 2C · Public searches

```text
What is OpenCode, the coding tool?
Search Google for that and summarize two sources.
Compare copper and aluminum density, show a table and include a reference image.
Show me a picture of a lotus.
```

- Check that the search query resolves to `OpenCode coding tool`. Open the numbered sources and compare them with the answer. Local product disambiguation uses a small reviewed note in the system prompt. Live search uses returned records.
- The default searches use free providers. Verify the displayed names. Google-specific 2B remains **Blocked** if Google is unavailable, disabled or a different provider supplied the results. With an existing `SERPAPI_API_KEY`, start with `--google` to opt into SerpApi requests that may consume credits. Never paste a key into the chat or trace. Web and image lookups can use separate requests.
- For density, expect two sourced rows and a spoken comparison with units. Open the thumbnail link. Day 2 presents links in PowerShell. Images themselves are not rendered there. The copper comparison uses a dedicated Royal Society of Chemistry lookup. Other comparisons depend on available snippets and valid model output.
- Online requests send the selected query to external providers. Follow-ups can reuse a subject from the current chat. Stick to public examples. `--offline` disables provider calls. The model runs locally.

## 2D and 2E · Boundaries and recovery

```text
/temporary
Don't take a screenshot. Explain how screenshots work.
Explain 'use my camera' in French.
What do you see?
/temporary
What did I ask earlier?
What is 17 plus 25?
Now multiply that by 3.
What is 0.1 plus 0.2?
```

Expect zero capture attempts. The ambiguous visual question should ask which source to use. The second temporary chat starts empty. Expect 42, 126 and 0.3. Exit and run the following from PowerShell.

```powershell
.\.venv\Scripts\python.exe conversation.py --offline --trace
```

Try `Search for Mars` then `Why is the sky blue?`. Expect an offline message, then a normal local answer. Exit to PowerShell.

## 2F · Memory across a restart

For an isolated test library run this block **once**. Keep the window open. A new random folder on each launch would hide the previous test library.

```powershell
$env:KEAL_MEMORY_DIR = Join-Path $env:LOCALAPPDATA ("KEAL\Tests\" + [guid]::NewGuid().ToString('N'))
$env:KEAL_MEMORY_DIR
.\.venv\Scripts\python.exe conversation.py --new Station --offline --trace
```

1. Enter `My favorite color is blue.` Ask 30 short questions, such as `What is 1 plus 2?` up to `What is 30 plus 2?`. Enter `Actually, my favorite color is purple.`
2. Enter `/new Other`, then `My favorite color is orange.` Use `/list` to check Station's ID. Exit.
3. Run `.\.venv\Scripts\python.exe conversation.py --resume 1 --offline --trace` using Station's ID. Ask `What is my favorite color?` Expect purple. Check turn 32 under facts and in `context_turns`. The prompt should exclude both orange and the old blue statement.
4. Enter `My project is Cedar.` Then `What is my project name?` and `No, I meant Pine.` Repeat the project question. Expect Pine and the correction's turn number. Exit.

## 2G · Voice

With the same window and Station ID, use headphones. Wait for **Listening**. No beep is required.

```powershell
.\.venv\Scripts\python.exe conversation.py --voice --resume 1 --backend vulkan --trace
```

Ask “What is my project name?” and “Um, what, what is my project name?” Expect Pine twice. Ask “What is the name of this session or project?” Reply “Session title.” Expect Station. Say “Remember this session as another name.” Expect a clarification and the explicit typed rename command. Verify the title stays Station. Ask an unrelated question and interrupt a long reply. Check the transcript, cancellation and playback events. Press Ctrl+C to stop. No keystroke is needed between spoken questions.

For a report, give the candidate hash, 2A–2G verdicts and the first unexpected event. Share sanitized lines only. The owner makes the acceptance decision.

## Developer evidence

From `assistant` in PowerShell, run the following. The first three use controlled models and devices. The speech probe uses real local speech models, generated audio and a simulated output sink. The memory probe uses a disposable library and the actual local model.

```powershell
.\.venv\Scripts\python.exe day2.py
.\.venv\Scripts\python.exe -m unittest discover -q
.\.venv\Scripts\python.exe day1.py check --fixture-only
.\.venv\Scripts\python.exe day2.py --speech
.\.venv\Scripts\python.exe day1.py memory --backend cpu --port 11448 --report
```

- **Regression.** 79 tests passed in 31.13 seconds, including 18 Day 2 tests. Both previously expected failures now pass. Two replays agreed on all 11 routes. The 17 capture variations included 9 negative controls. Malformed, empty, unsupported URL, dummy quota, timeout, fabricated citation, conflicting figure and injected instruction cases ran without live credits. All 37 installed packages were compatible.
- **Speech.** Six generated phrases across three fluent and hesitant pairs matched their typed controls with Silero, Whisper Small and Kokoro. Commit to simulated playback took 4.30–5.91 seconds in that run. A two-block burst during controlled synthesis left the answer intact. Sustained speech cancelled it. Waiting for four consecutive 96 ms voiced blocks during computation can miss very short interruptions. Live speech, speaker echo and device latency need owner testing.
- **Live model and retrieval.** The occupied Vulkan default was skipped and a verified server started on a free port. Cold model completion took 15.72 seconds including startup in one sample. The next public OpenCode query took about 2.65 seconds through the local summary. DuckDuckGo Lite and GitHub supplied [OpenCode](https://opencode.ai/) and [its repository](https://github.com/anomalyco/opencode). The local disambiguation note uses those same references. No SerpApi key was available. The Google-specific case remains blocked. No Google request was made.
- **Comparison and images.** The [copper](https://periodic-table.rsc.org/element/29/copper) and [aluminium](https://periodic-table.rsc.org/element/13/aluminium) pages supplied 8.96 and 2.70 g/cm³. The reply included the ratio, a table and source IDs. Wikipedia supplied image metadata. The copper and sacred lotus thumbnail URLs both returned JPEG content. An ambiguous lotus query also returned a car logo, so inspect the attribution.
- **Continuity.** A real CPU run saved a correction at turn 32 and a conflicting fact in a separate conversation. The restarted prompt contained the corrected statement and excluded both older and foreign values. The separate memory probe passed in 11.68, 9.23 and 8.92 seconds per process. The summary is rebuilt from explicit user statements, current subject and turn numbers. General chat uses up to six exchanges. It does not guarantee arbitrary semantic recall.
- **Limits.** The English parser covers tested patterns, simple decimal operations and short corrections. It can miss unfamiliar wording. A valid citation ID proves which record was selected, not the accuracy of every generated sentence. Different numerical claims trigger a conservative warning. Invalid structured summaries fall back to attributed extracts. No raw microphone, camera or desktop input was collected for these tests. The previous candidate was `932efc1`. Day 1 and Day 2 owner decisions remain open.
