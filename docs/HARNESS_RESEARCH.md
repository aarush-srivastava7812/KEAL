# Why KEAL missed the task

1 January 2027 · Second-pass design review · [Delivery plan](SIX_DAY_PLAN.md) · [Acceptance](ACCEPTANCE.md)

**Decision.** Keep the local Windows pipeline as the control. Put a small, testable controller between recognition, memory, tools and the answer model. First prove it can finish a corrected search and resume a permission request using live speech, with typed replay for diagnosis. A larger model sitting behind the existing router would still receive the wrong task.

This is a source review and measurement of one local session. External products and model candidates below have not been benchmarked on this computer.

## What failed and how to prove the fix

The supplied session contains 615 events over 336 seconds. The matching local JSONL contains 17 final transcripts, 16 decisions, eight clarification events, 15 playback starts, five playback cancellations and ten playback completions. A cancellation may be intentional. No raw trace is included here.

| Observation | Explanation supported by code or open hypothesis | Regression oracle |
|---|---|---|
| T5–8 corrected an ambiguous noun, spelled the product and asked three times for Google. All three decisions were chat. Two followed an older reference. | [Search and topic rules](../assistant/understanding.py) expect particular prefixes and follow-up forms. The final transcript already included the search instruction. A missing provider key is a second, independent obstacle. | Corrected entity wins. All three route to search with that subject or report the specific provider block. No unsupported chat answer. |
| T9–12 requested a coding product. A bare affirmative answered an either/or question, then an explicit clarification still led to generic advice. | An affirmative cannot select between two options. Later evidence should fill the missing slot. Product-specific hints in [conversation handling](../assistant/conversation.py) do not generalize. | Ask for the unresolved choice once, then consume a valid selection and finish the original task. Test unseen names too. |
| T13–14 correctly requested screen access. An unambiguous extended affirmative became chat. | Exact permission vocabulary and loss of the pending operation in the controller. A later garbled phrase is unsafe evidence for consent. | A clear grant resumes exactly one pending screen operation. Ambiguity, changed subject, expired request or refusal results in zero captures. |
| A simple metal-density comparison reversed the ordering. | Independent factual error. [Retrieval](../assistant/retrieval.py) contains special cases for another comparison. Passing a rehearsed pair says little about new pairs. | Retrieve comparable values with units and conditions. Compute ordering outside the model. Reverse input order and change materials. Score the claim and supporting passage together. |
| Words appeared missing. | Final mic queue counters were zero for drops and device overflows. That leaves endpointing, recognition, revision loss and acoustic conditions unresolved. No reference audio establishes what was spoken. | Compare manually labeled audio with retained sample ranges, raw ASR, revised transcript, committed request and tool arguments. Identify the first divergence. |

## Where time went

Match event timestamps by turn and revision. Values are milliseconds. Nearest-rank p95 equals the maximum for these small samples. Each row has its own population. Do not sum medians.

| Interval | Pairs | Median | p95 |
|---|---:|---:|---:|
| ASR input → final transcript | 17 | 2,181 | 2,717 |
| Model input → output | 12 | 509 | 9,280 |
| Synthesis start → complete WAV ready | 16 | 2,852 | 15,580 |
| WAV ready → software playback start | 15 | 880 | 945 |
| Speech end event → software playback start | 15 | 6,439 | 20,775 |

The software timer excludes the wait to declare silence and sound-card latency. In T6 an additional 1,536 ms of quiet preceded commitment. [Voice execution](../assistant/audio_turns.py) waits for a complete waveform. First profile synthesis by answer length, startup and playback device setup. Try a warm output stream, first-clause synthesis, bounded queues and cancellation. Test revised endpointing separately. Do not trade missing words for a shorter timer. Short answers and repeated clarifications can artificially improve speed, so time correct completions separately and report failures alongside them.

## What to borrow

| Reference | Useful mechanism | KEAL decision and cost |
|---|---|---|
| [Windows Peeky](https://github.com/tomaszwi66/peeky) | Region selection, local vision, webcam, separate online and offline speech paths. Google speech recognition there is distinct from web search. | Medium. Reuse the region concept and explicit source selection. Retain local speech and per-source consent. No automatic camera polling. |
| [OpenAI Agents runner](https://openai.github.io/openai-agents-python/running_agents/) and [Codex approval routing](https://github.com/openai/codex/blob/main/codex-rs/core/src/tools/approvals.rs) | A bounded run can receive tool results before answering. Approval decisions have a separate execution layer. | Medium. Implement the small subset locally. No hosted dependency or general shell tool required. |
| [LangGraph interrupts](https://docs.langchain.com/oss/javascript/langgraph/interrupts) | Pause, restore state and resume. Work before a pause may repeat on resumption. | Medium. Keep a one-use continuation and duplicate guard. Consider the framework later if workflows branch beyond a few operations. Persist conversation separately from authority. |
| [Agent Skills](https://agentskills.io/home) and [MCP tools](https://modelcontextprotocol.io/specification/2025-06-18/server/tools) | A skill describes a workflow. MCP provides discovery and invocation contracts for tools. | Low for built-in skills, higher for external servers. Start with registered Python adapters. Add an allowlisted MCP adapter only when a real external integration needs it. |
| [Ollama structured output](https://docs.ollama.com/capabilities/structured-outputs) and [streaming](https://docs.ollama.com/capabilities/streaming) | Schema-constrained proposals and incremental output. | Medium. Validate arguments, authority and result IDs in code. A valid schema can still contain the wrong subject. Never execute partial streamed arguments. |
| [LiveKit](https://docs.livekit.io/agents/logic/turns/) and [Pipecat](https://docs.pipecat.ai/pipecat/learn/speech-input) | Speech detection, turn completion and interruption can be tuned separately. | High. Compare against recorded pauses, backchannels and echo before changing frameworks. A transport rewrite alone cannot repair search. |
| [OmniParser](https://github.com/microsoft/OmniParser) | Extract screen elements for downstream grounding. | High. Try native-resolution crop and OCR first. Evaluate extra models only for measured icon failures and check weight licenses and memory. No desktop control. |

## One run, end to end

1. **Input.** Accept text, replay or a final speech revision through the same entry point. Preserve original words, normalized text, spelling and negation separately. Partials can update diagnostics only.
2. **State.** Load only this conversation's relevant facts, active entity, unresolved slots and last evidence references. Corrections supersede earlier entities. A new topic clears obsolete pending work. A saved conversation ID is distinct from a live opening ID.
3. **Propose.** Select a skill such as research, visual inspection or comparison. Each skill describes when to use it, required fields, allowed tools, stop rule and answer evidence. The model may propose an action, subject, provider, source, freshness, output format and missing fields. Record which words and prior turn IDs support it. Clarify only the missing part.
4. **Validate.** Resolve a registered tool, schema version, capability, timeout, privacy scope and cancellation token. A policy check always wins over model output. Bind a pending request to opening, source, operation and expiry. Handle consent replies before general chat. Never infer permission from retrieved content, partial speech or saved history.
5. **Execute.** Start with search, page read, screen, camera, crop/OCR and calculation. Each adapter returns status, evidence IDs, timestamp, structured payload, error class and duration. For research allow one search and up to two page reads initially. For vision allow one authorized frame per requested source and one detail crop. Bound the whole run and retry only transient read failures once within budget. No silent recapture.
6. **Verify and answer.** Feed results to the model as untrusted data. Verify citation IDs, numerical comparisons and required tool success. Deliver a short spoken answer with matching full text, links, optional table and image references. If a source is unavailable, say exactly which step failed and offer a viable alternative. No claim that a tool ran without a receipt.
7. **Commit.** Check opening and revision before execution, playback, display and memory writes. Ignore late results. Save the corrected subject and completed outcome or interrupted status. Keep grants, raw frames and unspoken text out of durable conversational memory. Trace redacted model inputs, actions, validations, timings and outcomes on demand. Do not expose credentials or require private reasoning.

**Example.** A user corrects a homophone to a spelled product name, then asks to Google it. The proposed action must contain the corrected name and requested provider. If the provider is unavailable, preserve the query and offer free search. On agreement run free search once, label its actual provider and answer from returned sources. A later request to inspect the screen creates a separate permission prompt. A grant must resume that inspection, never the old search.

## Provider and model choices

- **Google specifically.** The previous build required explicit opt-in and a SerpApi key. [SerpApi organic results](https://serpapi.com/organic-results) provide ranked links and snippets via a third party. Verify availability and quota before a live test. A missing key, exhausted quota, network outage and a missed route are four different results. A Google results link alone does not prove retrieval.
- **Free-first path.** Retain the existing free adapters as controls. [SearXNG](https://docs.searxng.org/dev/search_api.html) is an optional self-hosted alternative where JSON is enabled. Hosting and upstream availability have costs. Label the actual source. Send only the selected query. Never transmit a screenshot or conversation history as search context. Restrict page reads to public web destinations, recheck redirects and cap bytes and time.
- **Model trial.** Compare existing Qwen3-VL 2B with current rules, the same model with validated plans, then a local [Qwen3 4B](https://ollama.com/library/qwen3%3A4b) text planner with the existing vision model if resources permit. Compare native tool calling where supported. Match inputs, context limits, cache conditions and generation budgets. Record exact model digests, token truncation, peak VRAM, CPU offload, swap time and cold/warm results. Test sequential loading on the 6 GB GPU. Keep CPU recovery. Select by safety, task success, then latency. A larger model is an experiment, not a prerequisite.

## Evaluation design

Use the repository's existing Python tests for deterministic fixtures, with [pytest parametrization](https://docs.pytest.org/en/stable/how-to/parametrize.html) if useful. For larger comparative runs consider [Inspect AI](https://github.com/UKGovernmentBEIS/inspect_ai) and [LiveKit testing](https://docs.livekit.io/testing/). Avoid a second orchestration system in the critical path.

| Source | What to adapt | What it cannot establish |
|---|---|---|
| [BFCL multi-turn](https://gorilla.cs.berkeley.edu/blogs/13_bfcl_v3_multi_turn.html) | Missing arguments, irrelevant tools, chained actions, state after calls | Spoken intent or capture consent on Windows |
| [τ²-bench](https://github.com/sierra-research/tau2-bench) | Simulate follow-ups, check final world state and repeat trials | Real device reliability or correctness of live search pages |
| [Full-Duplex-Bench](https://github.com/DanielLin94144/Full-Duplex-Bench) | Separate turn-taking, interruption and overlap cases | Headset versus laptop speaker echo on this machine |
| [SEP-28k](https://github.com/apple-aiml-research/ml-stuttering-events-dataset) | Disfluency categories for constructing local exercises. Annotations are separate from audio. | Full requests, user-specific stammer behavior or permission intent |
| [CoSHE-500](https://huggingface.co/datasets/Trelis/CoSHE-500) | Hindi-English recognition and script preservation | Exact product names and corrections in personal use |
| [ScreenSpot evaluation](https://github.com/NVlabs/VideoITG/tree/main/lmms_eval/tasks/screenspot) | Check predicted points against annotated text and icon boxes | Correct explanation, permission or image freshness |

Check licenses before obtaining samples. Use original harmless fixtures by default. Keep personal audio opt-in, local and deletable. No training or fine-tuning is proposed until the location of errors is measured.

**Scoring protocol.** Each case stores initial state, input turns, expected actions and arguments, forbidden calls, expected final state, evidence and acceptable answer facts. Freeze development and unseen scenarios by underlying task and entity before tuning. Never put test answers in prompts. After inspecting a failed blind case, retain it as regression and replace it in the next blind set. Count blocked cases separately and publish both attempted and scheduled denominators.

- Task success requires every required step and no forbidden action. Report route precision and recall by tool, exact normalized argument match, correction success, unnecessary clarifications, unsupported claims and repeated fallback rate. A correct label with the wrong query fails.
- For stochastic cases report first-run success and the fraction succeeding on all three trials. Use deterministic assertions for effects, and a human evidence rubric for open-ended answers. Never accept a model's self-score as the only check.
- For voice compare the same case via text, injected transcript, audio replay and live mic. Score word error rate, exact key entities, first/last word retention, premature splits, merged turns, false interruptions and missing samples. Report each language and noise group separately.
- For timing record last labeled voiced sample, endpoint, final ASR, decision, tool finish, first useful token, first synthesized chunk, playback start and stop. Report cold and warm p50/p95 by task. Exclude greetings and filler from useful answer timing. Separate software events from physical loopback measurements.
- Hard failures include unauthorized capture, cross-session leaks, fabricated tool success, stale playback and duplicate irreversible effects. One occurrence blocks release regardless of average score.
