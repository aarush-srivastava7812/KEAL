# KEAL D1-RC3 · Day 1 evidence

**31 December 2026, India local time.** Developer checks cover all seven deliverables. Owner acceptance is pending. Use the [manual guide](DAY1.md) with the revision printed by `git rev-parse ':/^KEAL D1-RC3'`. The previous candidate was §d42379d§. The original diagnostic candidate was `7d0a4c6`. No earlier day has an owner-approved build.

## D1-RC3 · Evening repair

The supplied trace showed the same generic model response on five turns. Prior interruption messages appeared as assistant dialogue. The repair removes that wording, filters known generic replies and asks a focused question for common ambiguities. Direct name and spoken history requests can bypass inference. History is displayed with a short spoken receipt. The new tests cover a forced repeated reply, saved names on restart and controlled voice playback. The original speech audio was unavailable. D2.6 covers further investigation. Owner acceptance remains pending.

## D1-RC2 · Saved conversations

**Result.** The suite ran 58 tests in 24.47 s. 56 passed and the same two expected Day 2 failures reproduced. Two shuffled runs with seeds 31122026 and 20270101 returned the same result in 23.96 s and 21.00 s. All 37 installed packages were compatible. No new dependency was needed. The full preflight and fixture-only replay both passed. The 1,200 ms synthetic pause still produced one current segment and two original segments. The Google key was absent. There were zero live searches.

### D1.5 · Durable requests

The original conversation lost the earliest exchange once a seventh pair completed. An error before the answer could leave no history of the question. The new SQLite journal saves the submitted request before inference in a short transaction. A second connection verified its pending state. A child process exited during an uncommitted update and deletion. On reopening, the request survived exactly once as interrupted with no partial answer. SQLite integrity and foreign keys passed.

Tests also covered simultaneous creation of the same name, Unicode-equivalent names, an occupied database, unsupported schemas, invalid IDs, repeated submissions, stale writers, deletion during a pending request, repeated corrections and failed synthesis. A stale writer cannot overwrite a newer opening. A failed save before inference made zero model calls. Known credential and embedded media examples were absent from the test database. This is best-effort masking. Keep sensitive material out of saved chats.

### D1.6 · Independent conversations

The [local model check](../assistant/memory_probe.py) drove the usual typed CLI in three fresh processes per backend. Each run used an isolated temporary folder. The times include program and server startup, all prompts and shutdown in each process. They are single observations.

| Qwen3-VL 2B backend | Create chats | Resume both, rename and delete one | Reopen survivor |
|---|---:|---:|---:|
| CPU | 9.22 s | 7.21 s | 6.59 s |
| Vulkan | 13.89 s | 13.08 s | 18.13 s |

Both backends returned Cedar in Study, Lotus in Travel, and Lotus after deleting Study. The model messages contained only the selected chat's facts. Fresh and temporary prompts had no prior context. The unique temporary phrase never returned. Only Travel and its turns remained in SQLite. A separate 100-turn test alternated between two chats on every request and checked every message sent to a controlled model. The final histories each contained 50 correctly ordered requests.

Switching cleared the pending consent prompt, separate device grants and the in-memory image in a controlled capture test. A newly attached trace reader saw only the active opening. Readers already attached can follow the whole run. The preflight checked device formats. No personal microphone, camera, screen or audible playback was used for Part 2.

### D1.7 · Exact recall

An automated run of the [owner card](DAY1.md#saved-conversations) used the real Vulkan model over four launches. The test injected an interrupt at the first model token of request 4. After a restart, the first question was exactly “What is 15 plus 5?” and the count was nine, including the interrupted question and the first recall request. The count question itself became request 10. The subsequent previous-question lookup selected request 10. Invalid IDs left the active chat unchanged. Cancellation kept the renamed conversation, confirmation removed it and the two survivors remained isolated.

Exact first, previous and count checks exercised empty histories and lengths 1, 5, 6, 7, 8 and 30. Repeated history requests store a compact receipt to prevent recursive transcript growth. A separate correction test recovered Maple after eight intervening ordinary requests and a restart. The model received turns 3, 6, 7, 8, 11 and 12 in order, with the corrected fact from turn 3. Ordinary chat selects up to six exchanges, including a directly matching older user fact when recognized. Broader retrieval, interpretation and summaries remain D2.5.

In a generated-audio run through `--voice --resume`, Silero and Whisper Small recognized an arithmetic question, Qwen answered 20, and a spoken first-question lookup repeated the recognized text. Both replies reached Kokoro and a simulated playback sink. Only the arithmetic question invoked Qwen. A fresh typed process counted the two voice requests. The second saved conversation stayed empty. Controlled interruption tests kept the subject, suppressed a late answer and counted an explicit replacement once.

Repeat from `assistant` in PowerShell. The memory check uses port 11442 by default. Choose a free alternative with `--port` if needed. Only the sanitized timing and failure summary is exported.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe day1.py memory --backend cpu --report
.\.venv\Scripts\python.exe day1.py memory --backend vulkan --report
```

## Earlier D1-RC1 measurements

The remaining sections document the original diagnostic candidate `7d0a4c6` and its earlier baseline `22dc4a5`. Device numbers and timing samples below are from that run.

## D1.1 · What ran on the laptop

- Python 3.13.2. The 10 original setup tests passed. The dependency check found all 37 installed packages compatible. The original synthetic speech and silence check passed. The structured source/table check took 12.14 s. The original two synthetic vision requests took 68.31 s in total and correctly returned WARNING and a blue circle.
- Preflight found the Base and Small caches, bundled Silero v6, full Kokoro weights, English and Hindi voice entries, portable Ollama 0.40.26 and the Qwen3-VL 2B Instruct manifest with all listed blob sizes. It checks file presence and sizes, not a cryptographic integrity audit.
- Windows reported input 1 and output 3, both defaulting to 44.1 kHz. Mono 16-bit input at 16 kHz and output at 24 kHz were supported. The actual output stream playing silence aborted in 5.3 ms. This measures the software abort call. No live microphone was recorded or audible playback assessed by the developer.
- An existing project Ollama process was initially listening on 11436. The later check found that port free and verified a temporary server there. An unknown port owner blocks model requests. Isolated benchmarks start a new process on a separate loopback port per modality and check ownership before inference.
- The local Google provider key was absent. No search credits were used. The live Google test is blocked. The separate fault injection always tests the missing-key branch.
- Real Kokoro `hf_alpha` produced about 1.9 s of non-silent Hindi audio. Whisper Small transcribed the synthetic “Hey Keel” candidate as “Hey Keele.” This establishes a spelling to test. Hindi intelligibility, wake recognition in a room, and false activations still need Day 4 testing.

### GPU investigation

The laptop reported an RTX 4050 with 6,141 MiB and driver 621.47. Earlier CUDA logs showed 29 of 29 layers offloaded. Model runner startup alone took 77.30 s and 85.68 s on two attempts with a 90 s client limit. A new CUDA trial with 2,048 context, batch 128, one parallel request and flash attention took 96.81 s to start the runner and still timed out at 130 s on a short text request. No driver change was made. Slow initialization explains one timeout mechanism. The specific cause of the remaining CUDA delay is unconfirmed.

The same portable runtime worked through Vulkan. The first exploratory trial took 21.13 s for text and 26.93 s for the first generated image after text. Subsequent isolated runs below had faster startup. These are individual samples, not a performance guarantee. The CPU remains the default. Use `--backend vulkan` on the tested laptop to try the faster warm image path. GPU mode requests a smaller context window and separate port 11439. A cold CPU text request can still be faster.

| Backend and request | Server ready | Cold request | Warm identical | Warm changed | Ollama VRAM |
|---|---:|---:|---:|---:|---:|
| CPU text | 2.855 s | 3.693 s | 0.147 s | 0.252 s | 0 MiB |
| Vulkan text | 4.738 s | 8.765 s | 0.093 s | 0.117 s | 1,723 MiB |
| CPU synthetic image | 2.729 s | 31.969 s | 0.211 s | 32.339 s | 0 MiB |
| Vulkan synthetic image | 4.758 s | 8.384 s | 0.129 s | 0.669 s | 1,723 MiB |

Both backends answered all six requests correctly. Each row starts a fresh Ollama process. Cold means the first model request in that process, with files and driver caches potentially warm. Server startup is separate. The timer runs from request submission through the final content, excluding capture, speech recognition and synthesis. For both backends, context was 2,048 tokens, batch 128, temperature zero and response cap 16 tokens. The text answer changed from 42 to 43. The 320×240 circle changed from blue to red. Repeating an identical prompt can reuse cached work, so use the changed image to estimate fresh-image cost. Day 5 needs more samples and full voice timings.

## D1.2 · Shared trace

The normal text entry point returned 42 and 43 on Vulkan. The first token arrived at 8.863 s and 0.114 s respectively. A direct screenshot request prompted for screen access. Denial made no capture. The normal CPU path answered 42 without trace lines. In a separate run, the producer and a second process received the same 110 diagnostic lines, including the session stop. Redaction tests checked both displays with dummy credentials, media and private reasoning fields. Default mode creates no pairing server.

A paced synthetic stream entered the voice loop through a simulated microphone. Real Silero, Whisper Base previews, Whisper Small final recognition, local Vulkan Qwen and Kokoro processed a two-part arithmetic question. The provisional text appeared before the end of speech. The full transcript reached the model once, it answered 42 and Kokoro returned 25,600 samples at 24 kHz. The second process followed it live. Zero dropped samples and zero device overflows appeared. This was a simulated playback sink. On this cold turn, the final transcript arrived about 2.55 s after commit, then model completion took 7.24 s and synthesis 0.95 s. Commit to simulated playback was about 10.8 s, excluding the pause. Live latency is still open.

## D1.3 · What the failures establish

**Speech.** The old loop ended a turn after nine 96 ms quiet blocks. New speech could supersede the outstanding result. The original code also recreated detector state on each block, performed another filter inside Whisper, silently ignored a full queue and capped audio near 19.2 seconds. The revised loop carries Silero state, buffers up to six lead-in blocks, uses one detection pass, measures queue loss, waits for sixteen quiet blocks and raises the safety cap to 60 seconds.

| Inserted silence on the same synthesized two-clause input | Original segments | Current segments |
|---|---:|---:|
| 250 ms | 1 | 1 |
| 1,200 ms | 2 | 1 |
| 2,000 ms | 2 | 2 |

At 1,200 ms the old first segment committed at audio time 4.512 s. The second onset was at 4.992 s, only 480 ms later. Recognition alone took over two seconds. This is enough to supersede the first result. The revised path recorded a 1,344 ms tentative pause and retained both clauses. Both paths preserved the key words when segments were decoded separately. The old secondary filter retained all samples in this particular run, so it was not demonstrated to be the cause. The longer pause window adds up to 672 ms of waiting versus the old setting. Pauses beyond it can still split speech and a later turn can still lose earlier context. Hardware loss, echo, real speaking style and the exact cause of the original incident remain unverified.

**Routing.** Two passes through the actual conversation logic produced the same 11 decisions. Both the long R3 desktop request and R6 Google follow-up went to chat with correct typed input. The direct permission control worked. The OpenCode spelling control still went to chat. The source matcher only handles a few sentence openings and the conversation path does not yet call the search provider. This failure is independent of speech recognition and of having a key. Day 2 must change those routes and update the two expected-failure tests.

**Faults.** A full one-block buffer reported exactly 1,536 dropped samples. The driver overflow counter remains separate because the number of driver-lost samples is unknown. A delayed model result was discarded after revision 2 took over. Only revision 2 was synthesized and played by the test double. A missing provider credential produced zero outbound requests. No camera or screenshot was taken. Cancelling a draft suppresses playback but does not immediately abort an in-flight model request.

## D1.4 · Repeat these checks

From `assistant` in PowerShell, run any of the following. The local benchmark can take a few minutes. The explicit CUDA benchmark is optional and can time out on this laptop.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
uv pip check --python .venv/Scripts/python.exe --offline --no-cache
.\.venv\Scripts\python.exe day1.py check --trace --report --delay-ms 1200
.\.venv\Scripts\python.exe day1.py replay --trace
.\.venv\Scripts\python.exe day1.py audio --pause-ms 1200 --trace --report
.\.venv\Scripts\python.exe day1.py benchmark --backend cpu --report
.\.venv\Scripts\python.exe day1.py benchmark --backend vulkan --report
```

The regression suite ran 29 tests. 27 passed, with 2 expected failures for Day 2 and zero unexpected failures. The checks include more than 60 seconds of synthetic silence, a 21-second continuous input marker, interrupted playback, stale previews, unauthorized viewers, message order, privacy and clean shutdown. The replay explicitly requires the known Day 1 routing gaps to remain reproducible. Replace those expectations when the routing work lands.

The diagnostic CLI returns 0 for completed checks, 1 for a failed check or unavailable required resource, 2 for argument errors and 130 for an interrupted diagnostic command. A provider inventory warning does not require a real search. Standard output includes the summary. `--report` saves it separately without the live transcript. Run the [manual card](DAY1.md) before making an acceptance decision.
