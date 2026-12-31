# KEAL D1-RC1 · Diagnostic evidence

**31 December 2026, India local time.** The four implementation checks are complete. Owner acceptance is pending. Use the [manual guide](DAY1.md) with the revision printed by `git rev-parse ':/^KEAL D1-RC1'`. The previous repository baseline is `22dc4a5`. No earlier day has an owner-approved build.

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
