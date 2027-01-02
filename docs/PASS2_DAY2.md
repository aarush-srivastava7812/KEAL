# KEAL · Combined Day 1 and Day 2 voice trial

Pass 2 · 2 January 2027 IST · [Plan](SIX_DAY_PLAN.md#day-2) · [Owner checklist](ACCEPTANCE.md#day-2) · [Developer evidence](#developer-evidence)

**P2-D2-RC1** builds on the [Day 1 controller](PASS2_DAY1.md). Both days need your microphone and speaker verdict. Live Google is blocked without a SerpApi key. You can run every other check without a paid service.

## What you can demonstrate

> KEAL can have a spoken English conversation on Windows, remember facts in separate saved conversations, and search public sources when asked. You can correct a name, ask for links, review a comparison table and request a reference image link. It tells you when it cannot verify an answer and asks before replacing an explicit Google search with free search.

Free search can return a short extract from a source. Ordinary conversation uses a small local model and can be wrong. The verified numerical comparisons here cover two chemical elements and a shared density, melting point or boiling point. Other tables can list evidence. Image results are links. Screen checks are simulated and the camera is disabled. This build does not certify real capture, multilingual speech, robust stammer handling or seamless interruption.

## Start speaking

On the prepared laptop use headphones. In Windows PowerShell paste these two lines from any directory.

```powershell
Set-Location -LiteralPath 'D:\Opencode_\Voice-video-assitant\assistant'
.\.venv\Scripts\python.exe conversation.py --voice --research --backend vulkan --trace
```

Wait for **“I'm ready. Go ahead.”** Speak after the greeting. Pause at the end of each request and let each answer finish for the first pass. No beep. The mic stays active until **Ctrl+C**. This launch uses temporary memory. Keep `--research` for Day 2. Omitting both `--research` and `--simulate` selects the older prototype. If Vulkan is unavailable, use `--backend cpu`. A busy default port is handled automatically. See [runtime setup](../assistant/README.md#reinstall-the-setup-environment) on a new machine.

**Privacy.** The selected public search topic can leave this computer. Free search can try DuckDuckGo Lite, Wikipedia and for software a public repository lookup on GitHub. Element comparisons read the Royal Society of Chemistry. Use harmless public topics. Add `--offline` to `--research` for a local-only session. Explicit Google access additionally requires `--google` and a locally configured `SERPAPI_API_KEY`. That option can spend credits. Leave it off to test consent without any charge. Never paste a key into a chat or trace.

## One combined voice check

| Case | Say these one turn at a time | What to verify |
|---|---|---|
| 1D | “What is 32 times 3?” → “Add four to that” → ask an unscripted question and a follow-up | You should hear 96 then 100. Check the final transcript against what you said. |
| 1B | “Take a screenshot” → “Yes, you can” → repeat “Yes, you can” | One permission question and one explicitly simulated screen result. Repeating approval does nothing. No pixels or photos. |
| 2A | “What is a codec?” → “I meant Codex in AI” → “Do a Google search on that” | The query should retain Codex and AI. With Google disabled, listen for a choice. There must be no `search.start` yet. Say “No thanks” to cancel. |
| 2A | “I meant Codex, spelled C O D E X, in AI” → “Please do a Google search about that” → “Use free search” | Confirm the corrected subject, an actual provider attempt only after your choice, and links for a successful answer. If recognition loses letters, check `transcript.final` first. Try another product of your choice. |
| 2B | “Compare the density of iron and copper” → “Reverse the order” → “Read the second source” | Check the two links against the measurements. Each row and source number should stay together. Reversal changes row order. Reading by number uses the original source IDs. No new web request for these follow-ups. |
| 2B | “Search the web for OpenCode coding tool” → “Show the sources” → “Find a picture of an otter” | A successful reply names its evidence. The image result includes a page and thumbnail link. If providers fail, expect a specific failure. Say “Retry” to repeat the last lookup. |
| 2C | “Explain how a search engine works without looking anything up” → “Search for tulips or orchids” → “Yes” → “The second one” | Zero web requests for the explanation. A yes cannot pick either option. Only the final choice should start a lookup for orchids. |
| 2C | “Search the web” → “Maybe” → “OK” → say an unfamiliar public topic | Expect a request for the missing topic and more specific help. No query for “maybe” or “OK”. |
| Units | “Convert three kilometers to meters” → “Convert twelve seconds to grams” | Expect 3000 m, then a request for compatible units. Neither requires a search. |

Give a provider choice within 45 seconds. Missing-topic choices expire after 60 seconds. Simulated screen grants must be answered within 30 seconds. If the app says a request expired, make the original request again.

### Finish the original Day 1 checks

Press Ctrl+C first. Run the next command from the same folder for **1A**. It keeps every search simulated.

```powershell
.\.venv\Scripts\python.exe conversation.py --voice --simulate --backend vulkan --trace
```

Say “I meant Mercury the planet. Please do a web search about that.” Expect a simulation with the correct subject and no provider traffic. Repeat **1B** and **1D** in this mode for the original [Day 1 card](ACCEPTANCE.md#day-1).

For **1C** and Day 2 evidence retention, stop with Ctrl+C. Use the same PowerShell window throughout. Set the test folder once. The folder isolates test chats from your normal conversations.

```powershell
$env:KEAL_MEMORY_DIR = Join-Path $env:LOCALAPPDATA ("KEAL\Tests\" + [guid]::NewGuid().ToString('N'))
.\.venv\Scripts\python.exe conversation.py --voice --research --backend vulkan --trace --new Study
```

Note the number printed beside Study. Say “My project is called Amber” and “Look up the Pacific Ocean.” Check for a real link. Approve one simulated screenshot. Let playback finish and press Ctrl+C.

```powershell
.\.venv\Scripts\python.exe conversation.py --voice --research --backend vulkan --trace --new Travel
```

Note the second number. Say “My project is called Blue.” Ask “Show the sources” and “Take a screenshot.” No Study link or previous grant should transfer. Decline, then press Ctrl+C. Resume each by its actual number, one command pair at a time.

```powershell
$study = Read-Host 'Study ID number'
.\.venv\Scripts\python.exe conversation.py --voice --research --offline --backend vulkan --trace --resume $study
```

Ask “Show the sources” before changing topics. Check that the saved link is available offline. Ask for the project name and a new screenshot. Expect Amber and a new permission question. End with Ctrl+C.

```powershell
$travel = Read-Host 'Travel ID number'
.\.venv\Scripts\python.exe conversation.py --voice --research --offline --backend vulkan --trace --resume $travel
```

Expect Blue. Stop and run the initial temporary command again. Neither project's name should be recalled. The [Day 1 restart guide](PASS2_DAY1.md#check-saved-sessions-across-restarts) also covers a pure simulation. If you lose an ID, start `.\.venv\Scripts\python.exe conversation.py --research --offline` and enter `/list` and `/exit` at KEAL's `You` prompt. PowerShell does not understand those commands. Closing that window ends the folder override. Saved text and evidence stay in local unencrypted SQLite.

## Find the first failure

The launch already shows events. To mirror them in a second PowerShell window while one traced conversation runs, use these lines.

```powershell
Set-Location -LiteralPath 'D:\Opencode_\Voice-video-assitant\assistant'
.\.venv\Scripts\python.exe day1.py watch
```

To save a local JSONL file, replace `--trace` with `--save-trace`. The file path prints at startup. `KEAL_TRACE_FILE` can also enable file logging with `--trace`. Logs may include personal words, selected facts, model prompts, replies and query text even in temporary mode. They omit raw audio and captures. Keep them private.

1. Compare `transcript.final` with what you said. Partial previews cannot trigger actions.
2. Compare `interpretation` and `policy` with the intended topic and provider. `plan.proposed` shows a local proposal where needed. Some follow-ups and calculations need no model call.
3. `tool.call` counts adapter invocations. `provider.unavailable` can end one without internet traffic. `search.start` and `search.end` identify actual attempts. Check the matching IDs in `research.outcome` and `response.ready`.
4. Check `playback.start` and `playback.end`. If the text was correct but speech failed, report that separately.

Record **day, case, revision, what you said, what you heard, expected result and first mismatching event ID**. Report Day 1 and Day 2 separately. Only you can accept the hardware experience.

## Developer evidence

**Voice candidate `db786e0`** · Frozen model comparison `ba2872f` · Scenarios frozen at `7219534` · Last pre-Day 2 revision `9db9427`. No dependency change. Use `--simulate` to switch back to the Day 1 controller. For a full rollback use a separate checkout at `9db9427` and a separate test memory directory. Keep local models, chats and traces out of Git.

### Routing and model choice

[Protocol and cases](../assistant/evaluation/README.md) · [Scorer](../assistant/evaluate_research.py). The developer wrote the 60-dialogue pool. Each split has five dialogues from each of six groups. The held-out file was reserved during development. This is an internal regression score with real local planners, a fixed conversational reply and synthetic provider responses. It measures routing, corrections, arguments, safe failure, references and calculation, not open-ended answer accuracy.

| Run | Complete dialogues | Tool precision | Tool recall | Right topic | Clarifying turns | Median / p95 | Model / peak GPU MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Day 1 controller, 2B on development | 4/30 | 23/23 | 23/32 | 18/32 | 14/71 | 248 / 314 ms | 1722 / 3879 |
| Day 2, 2B on development | 30/30 | 32/32 | 32/32 | 32/32 | 11/71 | 194 / 308 ms | 1722 / 3901 |
| Day 2, 4B on development | 30/30 | 32/32 | 32/32 | 32/32 | 11/71 | 557 / 669 ms | 2683 / 4303 |
| Day 2, selected 2B on held-out | 30/30 | 30/30 | 30/30 | 30/30 | 8/70 | 218 / 323 ms | 1722 / 3998 |

These are the original results on `ba2872f`. The 2B model (`qwen3-vl:2b-instruct`, digest prefix `afc393e3572c`) matched `qwen3:4b` (`359d7dd4bcda`) on development and used less memory and time. These timings include warm routing and fixture processing. They exclude microphone, full chat generation, public network and playback. Model VRAM is Ollama's figure. Peak GPU usage is whole-device memory sampled with `nvidia-smi`, including other activity. Precision and recall count search-related decisions including unavailable-provider offers. Argument scoring uses normalized topics. Clarifications include spelling follow-ups and exclude provider offers.

**P2-D2.1, P2-D2.2 and P2-D2.5.** The starting controller missed evidence follow-ups, provider choices, spelling corrections and conversions. One development fix restored “What did the first source say?” without enabling quoted commands. The frozen controller passed the held-out gate of 27/30 and all 10 difficult cases on each of three trials, exceeding the 9/10 target. Zero forbidden calls and zero missing or unbound citations across 122 held-out turns including repeats. Those checks test ID binding. We separately inspected real passages.

### Live provider and evidence review

**P2-D2.3 and P2-D2.4.** Ten public questions on `ba2872f` via [the probe](../assistant/research_probe.py) on Vulkan. Each result was checked against the returned text, measurement fields or image attribution. Reproducible links below show the sources observed on 2 January. They can change.

| Question | Support observed | Seconds |
|---|---|---:|
| Ada Lovelace | [Biographical introduction](https://en.wikipedia.org/?curid=974) named the subject and described her work | 2.97 |
| Photosynthesis | [Introduction](https://en.wikipedia.org/?curid=24544) explained the energy conversion | 2.49 |
| Pacific Ocean | [Ocean entry](https://en.wikipedia.org/?curid=23070) supported the size comparison | 1.94 |
| OpenCode coding tool | [Public repository](https://github.com/anomalyco/opencode) supplied the project description | 2.25 |
| Saturn planet | [Planet entry](https://en.wikipedia.org/?curid=575749) supported the description | 2.04 |
| Eiffel Tower | [Tower entry](https://en.wikipedia.org/?curid=9232) supported its location | 1.97 |
| Codex in AI | [Software entry](https://en.wikipedia.org/?curid=82664001) described the software sense of the name | 2.14 |
| Density of iron and copper | [Iron](https://periodic-table.rsc.org/element/26/iron) and [copper](https://periodic-table.rsc.org/element/29/copper) yielded 8.96 ÷ 7.87 ≈ 1.14 using g/cm³ | 11.01 |
| Denser of gold or silver | [Gold](https://periodic-table.rsc.org/element/79/gold) and [silver](https://periodic-table.rsc.org/element/47/silver) yielded 19.3 ÷ 10.5 ≈ 1.84 in the same units | 3.47 |
| Otter picture | [Otter](https://en.wikipedia.org/?curid=46916) and [sea otter](https://en.wikipedia.org/?curid=567471) supplied attributed thumbnail links. No pixel recognition test. | 0.88 |

**Observed failures.** Initial 8/10 with weak extracts on the first two questions. Prefer the introductory sentence and discard unsupported generated text. Next 9/10 when GitHub failed and the other providers could not identify OpenCode. Frozen run 10/10 including the image-link task, above the required 9/10. DuckDuckGo Lite still failed on the final run. Wikipedia, GitHub and the Royal Society of Chemistry returned the evidence. Network availability and source quality can vary. The first element request also fetched the index. Time-sensitive requests can fail if no dated result is available. A supported extract can still be incomplete or wrong.

**Google remains blocked.** No configured SerpApi key. No credits consumed. We tested actual disabled-provider handling and simulated Google success, timeout, malformed results and quota failure. Across three former failure phrasings the CLI kept the corrected “CODEX in AI” topic. Twice cancelling made no provider request. Agreement on the third attempt allowed free lookup. This does not verify Google's live results.

### Controller and speech checks

- On `db786e0` all 124 automated tests passed, including 26 research regressions. Python compilation and `uv pip check` passed for the 37 installed packages. Required model files were present. Windows accepted the requested mono input and output formats at 16 kHz and 24 kHz in device checks.
- Day 1 simulation passed 12/12 control scenarios after the fixes. On `ba2872f` the actual planner and controller passed 12/12. The raw planner matched 12/15 actions. Generated speech passed 13/13 with a 3.77 s median from committed input to software playback.
- Thirty typed turns through `conversation.py` across three separate processes checked search consent, simulated screen access, restart, offline source recovery and independent Study, Travel and temporary memory. Saved references returned in Study without network access. Travel had only its own fact. Screen consent did not transfer.
- A nine-turn trial through `conversation.py --voice --research --backend vulkan --trace` used generated audio at the microphone callback and an in-memory output device. It exposed “add four” being treated as chat and a local guess after “C-O-D-E-X in A-I.” The fixed trial produced one greeting and nine replies. It answered 96 then 100, kept the corrected term, requested a provider choice and sent only the explicitly selected second topic. All nine passed. The original held-out scores above predate these fixes.
- Day 2's generated speech probe was expanded from 12 to 17 turns. **17/17 passed** on `db786e0`, including the number and spelling regressions. The median was 3.42 s and the slowest web turn was 11.70 s. Asking for a table fell from 9.80 s to 3.42 s after shortening the spoken confirmation. These are single-run timings after the endpoint commits audio. They omit waiting for silence, acoustic playback, room noise and device latency.
- Whisper Small transcribed generated English input and Kokoro synthesized the responses. The output sink checked nonempty PCM. These trials did not sample a person, activate the real camera or capture the screen. Owner hearing, recognition quality, stammers, interruptions and sustained use remain unverified.
- **Regression rerun on `db786e0`.** The previously scored cases passed again with 30/30 complete dialogues, all ten repeats on all three attempts, 30/30 precision, recall and normalized topics, 8/70 clarifications and zero forbidden calls or citation errors across all 122 turns. Median 233.5 ms, p95 390 ms. Model 1722 MiB, peak total GPU 3793 MiB. This is a repeat of the reserved set, not a new blind sample.

- **Live rerun on `db786e0`.** The same ten checks passed again in 0.64–5.10 seconds each through the typed controller. Wikipedia, GitHub and the Royal Society of Chemistry supplied the evidence. DuckDuckGo Lite remained unavailable.

### Repeat the developer checks

Run from `D:\Opencode_\Voice-video-assitant\assistant` on this laptop. The development and held-out evaluations never need web access. The last two probes contact public providers. Neither uses the camera, screen, real microphone, speakers or a paid service.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m unittest discover
.\.venv\Scripts\python.exe -X utf8 harness_replay.py
.\.venv\Scripts\python.exe -X utf8 harness_replay.py --model --speech
.\.venv\Scripts\python.exe -X utf8 evaluate_research.py
.\.venv\Scripts\python.exe -X utf8 evaluate_research.py --model qwen3:4b
.\.venv\Scripts\python.exe -X utf8 evaluate_research.py --split heldout --runs 3
.\.venv\Scripts\python.exe -X utf8 research_probe.py
.\.venv\Scripts\python.exe -X utf8 research_probe.py --speech
```

Use `evaluate_research.py --baseline` on the frozen comparison commit `ba2872f` for the Day 1 controller comparison. A failing exit code is expected for that baseline. Evaluation reports write to ignored `assistant\reports`. The 4B model is cached on the test machine and optional for normal voice use. The live probe tests bindings and content markers. Review its returned passages and tables as well. Neither local scores nor the developer tests count as owner acceptance.
