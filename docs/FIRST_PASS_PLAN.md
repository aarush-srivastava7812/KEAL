# KEAL • Six working days to a verifiable Windows build

**Day 6 demo.** Launch KEAL from Windows. Start a session, wake it by name and ask about OpenCode in a mix of Hindi and English. Pause, finish the question and ask it to check the web. Inspect the sources while it speaks. Interrupt for a one-sentence answer. Show an object, grant camera access, then request a screenshot and grant screen access separately. Ask about a small symbol, change the desktop, and ask what changed. Stop, reopen, and verify that KEAL asks for permission again.

Days 1–5 deliver the backend through PowerShell. Day 6 delivers the desktop interface and a repeatable release. Each day ends with a version the owner can test. Use the [daily acceptance cards](FIRST_PASS_ACCEPTANCE.md) to decide whether it passes.

## How to use this plan

The schedule starts on **31 December 2026**, using the laptop's local time in India (UTC+05:30). The six dates are consecutive calendar days. Developer verification covers D1.1 through D1.7. The [owner's manual decision](FIRST_PASS_ACCEPTANCE.md#day-1) is pending.

| Local date | Scheduled milestone |
|---|---|
| Thursday, 31 December 2026 | Day 1 · Trace, replay and saved conversations |
| Friday, 1 January 2027 | Day 2 · Conversation and search |
| Saturday, 2 January 2027 | Day 3 · Vision and consent |
| Sunday, 3 January 2027 | Day 4 · Listening and languages |
| Monday, 4 January 2027 | Day 5 · Backend release candidate |
| Tuesday, 5 January 2027 | Day 6 · Windows release candidate |

For each prompt in this project conversation, check the current local date and the acceptance record before selecting work. Report the scheduled day and any earlier unfinished or failed prerequisites when relevant. Dates are targets, not automatic acceptance or permission to skip work. If the calendar moves ahead while a milestone is open, keep its unfinished work visible and continue according to the user's current request.

Start with one prompt per day. Each prompt covers every numbered deliverable for that day. To split work across messages, name a single ID such as **D2.2**. Keep the same day's remaining items open. Ask for the daily handoff only after all items are implemented and checked.

> Implement Day 1 of the KEAL six-day plan. Read the latest acceptance record. Complete all Day 1 deliverables, run the automated and integration checks, fix failures, and give me the tested commit, launch command, evidence and Day 1 manual test card. Keep later milestones open.

For Days 2–6 use the same completion rules and pick the matching prompt. Each row includes all numbered deliverables for that day. The developer automatically sends the handoff after verification.

| Day | Copy into the project conversation |
|---|---|
| 2 | Implement D2.1–D2.6. Replay R1–R6 through the shared controller, verify search with real links, and deliver the tested text build and Day 2 card. |
| 3 | Implement D3.1–D3.5. Prove separate permissions, fresh captures and same-image detail with fixtures first. Deliver the checked vision build and Day 3 card. |
| 4 | Implement D4.1–D4.5. Show exactly where speech is lost, fix it and deliver the tested multilingual wake and listening build with the Day 4 card. |
| 5 | Implement D5.1–D5.5. Run interruption, timing, offline and endurance checks. Deliver the backend candidate, evidence and Day 5 card for my decision. |
| 6 | Use the backend revision I accepted. Implement D6.1–D6.5, verify the desktop demo twice and deliver the Windows candidate, release notes and Day 6 scorecard. |

For a problem reported while testing, use the repair prompt below.

> Day [number], case [ID] failed. I expected [result] and saw [actual behavior]. Reproduce it, add a regression check, fix the cause, rerun this day's checks and the affected earlier cases, and give me a replacement build and a short retest.

### Contract for every prompt

1. **Before work** identify the deliverable, user-visible outcome, dependencies and the test that would prove it. A planning request produces a decision record or plan. A diagnosis produces evidence, a reproducible case and a clearly stated conclusion or open question.
2. **Before handoff** finish the requested change through its normal entry point. Run relevant tests, inspect the result and repair failures. Report fixtures, real model runs and device runs separately. Preserve previously accepted workflows.
3. **Return evidence** in a short receipt with deliverable IDs, changed files, Git commit, exact command and working directory, expected result, actual result, timing and outstanding risks. Use a sanitized example or a local trace reference. Never put raw personal conversation, captures, credentials or private paths into the public repository.
4. **Finish the day** with one candidate commit, full regression results, a copyable launch command and that day's test card. The owner manually checks that exact version and decides pass or fail. A missing device, permission or provider is marked **blocked** for its live case. Continue independent work. A mock cannot close a live case.
5. **Handle a failure** by preserving the failing input as a safe fixture, fixing it and issuing a new candidate. Record the previous accepted commit so rollback is possible. Reopen affected checks when a later change alters their behavior. Keep the frontend behind the Day 5 backend acceptance decision.

Each day has one primary outcome. Reserve the final quarter of each working day for regression, fixes and owner testing. Day 6 is a target for a tested release candidate on the target laptop. If a required case is red at the deadline, ship a clearly labeled preview with a failing-case list and a last-known-good revision. Never mark the day accepted on the owner's behalf.

## What counts as meeting the FLEX benchmark

Krishna Daryani publicly describes wake-phrase activation, Hindi and English input including Hinglish, automatic language and voice choice, a local Ollama model and spoken replies. His post also describes offline operation. This is a creator-reported baseline. We have no independently timed FLEX build or complete inventory of later versions. The supplied screenshot informs the visual comparison. The owner judges the final side-by-side result. [Creator's public description](https://in.linkedin.com/in/krishna-daryani-1850a2334)

| Benchmark | Required KEAL proof |
|---|---|
| Wake by name | Start a local listening session, say “Hey KEAL” once, then ask follow-ups without repeating it. Use “keel” as the initial pronunciation. Muting or stopping disables wake detection. |
| Bilingual and mixed speech | Test spoken English, Hindi and Hinglish. Keep product names and corrections intact. Choose an intelligible matching reply voice automatically. |
| Local reasoning and speech | After caching models, disconnect networking for a complete wake, question, follow-up and audible answer. Report unavailable online search accurately. |
| Additional KEAL capabilities | Prove interruption, web and image references, tables, independent session permissions, fresh all-monitor capture, a same-frame detail view and shared diagnostics. |
| Better experience | Run the [Day 6 comparison](FIRST_PASS_ACCEPTANCE.md#day-6) with the owner's reference. Require objective usability checks and the owner's visual verdict. |

## Starting evidence and decisions

These are the pre-Day 1 observations. See the [Day 1 evidence](DAY1_BASELINE.md) for current measurements and changes.

- **Working starting points.** An English microphone question produced a local answer and Kokoro playback. A text follow-up retained its topic. The existing ten setup tests and dependency check pass. These tests primarily cover setup helpers. Run the new suite through the real conversation entry point.
- **Reproduced failures.** In a read-only replay with a model stub, the long screenshot request went straight to the model with no pending permission. The OpenCode topic and Google follow-up also arrived as ordinary chat. The live reason for clipped words is still open. The current loop makes independent short VAD calls, applies a second filter, drops full-queue blocks silently and can discard an unfinished turn when another starts. Trace each boundary before deciding which cause dominates. [Conversation code](../assistant/conversation.py) · [Setup checks](../assistant/setup_check.py)
- **Timing baseline.** A cold spoken answer was ready about 13.3 seconds after transcription. Two synthetic CPU images took about 79 seconds together. Those measurements cover different stages. GPU requests timed out, and the current portable launcher selects CPU. Rebenchmark with consistent timers before comparing versions. [Previous test notes](../assistant/README.md)
- **Hardware and cost.** Optimize for the checked Windows laptop, Ryzen 5, RTX 4050 with 6 GB VRAM and roughly 40 GB usable RAM. Start with the installed Whisper Small, Silero, Qwen3-VL 2B and full-precision Kokoro. Use free local inference. Send only the web query to a configured search provider. Keep camera, screen and audio processing local.
- **Scope boundary.** External tools are read-only. KEAL can manage its own local conversations. Tool calls answer a user question. No shell execution, desktop control, unattended camera monitoring or automatic cross-session memory. Use one original desktop experience. Reserve app implementation for Day 6.

## Saved conversation design

A saved conversation has a stable ID and a name. Every opening starts a fresh runtime with a new ID. Starting KEAL opens a blank conversation unless the owner selects a saved one. A named conversation autosaves locally after each committed change. Temporary mode stays in memory. Store text locally in SQLite under the Windows user profile, outside the repository. Ordinary SQLite provides plaintext storage. Never include personal history in Git or diagnostic exports.

Keep the ordered transcript as the source of truth. Each turn records its conversation ID, sequence, revision, final user text, response and status. Preserve the original question on interruption. Mark unfinished replies explicitly. Save the active topic and confirmed corrections per conversation. Rebuild the working context from recent turns and relevant older evidence within the model budget. Never use a global fallback when the selected conversation has no matching information.

On switch, close or restart, cancel outstanding work, release devices, clear images and invalidate pending requests and grants. Reopening restores conversation context only. Keep raw media, transient previews, credentials and diagnostic streams out of the database. Treat saved text as history, never as authority to run a tool.

## Day 1

### Trace a request and resume an independent conversation

**Daily question — can both of us inspect the same turn before the answer arrives?**

**D1-RC3 · Developer checks complete.** Use the [test commands](DAY1.md) and [diagnostic report](DAY1_BASELINE.md). Checkmarks below cover implementation and developer verification. Only the owner signs the daily acceptance card.

- [x] **D1.1 · Baseline and preflight.** Run the existing checks. Confirm model files, microphone format, playback device, GPU availability, Ollama version, port ownership and provider readiness without exposing keys. Record a cold and warm text and synthetic-image run. Time-box a GPU trial early. Check a Hindi voice and one wake-phrase candidate now so missing assets surface before Day 4.
- [x] **D1.2 · Shared trace.** Add opt-in PowerShell diagnostics with session, turn and revision IDs, timestamps, microphone queue depth, dropped samples, speech start, tentative pause, partial and final text, end reason, tool decision, permission, model input, first token, synthesized audio, playback and cancellation. Show the transcript as soon as it exists. A second local reader must follow the same events while the first terminal runs. Keep detailed content in memory by default. Redact credentials and omit raw media, hidden reasoning and base64. Use sanitized exports only by explicit choice.
- [x] **D1.3 · Reproducible replay.** Feed the [six-turn case](FIRST_PASS_ACCEPTANCE.md#day-1) through the real session logic with deterministic tool doubles. Add a synthetic audio input path, adjustable pauses and controllable slow completions. Record which words entered each stage, what action ran and whether the old result was discarded. Capture known failures as explicit regression targets.
- [x] **D1.4 · Repeatable daily checks.** Deliver a PowerShell-friendly command for preflight, replay and reporting, with useful exit status. Include a safe fixture-only mode that never opens a device or uses search credits. Save code and a sanitized baseline report. Document how to watch the shared trace during an active joint testing session.

### Part 2 · Saved conversations

- [x] **D1.5 · Local storage.** Create a versioned SQLite schema, stable IDs and atomic writes. Save the final user request before inference. Update that same turn on completion, cancellation or failure. Test restart, duplicate names and interrupted writes in a temporary database.
- [x] **D1.6 · Typed sessions.** Add PowerShell conversation commands `/new NAME`, `/list`, `/resume ID`, `/rename NAME`, `/temporary` and `/delete ID` with confirmation. Show the active ID and save state. Restore recent context and the current topic on resume. Reject invalid IDs without changing the active conversation. Demonstrate two topics with conflicting facts.
- [x] **D1.7 · Exact recall.** Retrieve first and last prior user requests, count prior questions and show `/history` for the selected ID. Count distinct submitted questions before the current request. Exclude controls, consent replies, previews and superseded revisions. Preserve interrupted questions once. Show the referenced turn numbers and active session in the trace.

**Developer gate.** Replay twice and compare the ordered decisions. Inject a dropped block, a slow answer and a missing credential. Show the diagnostic for each, check that secrets stay out of both displays, and reproduce the two known routing failures. Days 2 and 3 must close those failures. Also run cases 1E–1G after a process restart, verify zero cross-session prompt content, and prove a temporary conversation leaves no saved rows. If storage or isolation fails, keep the milestone open and carry the failed check forward first.

**Owner handoff.** [Day 1 test](FIRST_PASS_ACCEPTANCE.md#day-1) · two PowerShell windows, replay, live trace, confirmed causes, open hypotheses and [saved conversation checks](DAY1.md#saved-conversations).

## Day 2

**[D2-RC1 developer evidence and owner commands](DAY2.md)**. All six implementations are present. The live Google subcase of D2.3 remains blocked by a missing SerpApi key. Free retrieval passed. Day 1 and Day 2 owner decisions are pending.

### Give text and voice one conversation engine with working search

**Daily question — does the assistant understand the full question and choose the correct action?**

- [x] **D2.1 · Session controller.** Route typed and recognized text through the same entry point. Give the controller sole ownership of current turn, revision, pending consent, bounded recent history and current topic. Keep the latest instruction last. Preserve names such as OpenCode and distinguish the named tool from generic open source code when context is ambiguous. Clarify missing subjects. Never carry a prior desktop failure into a new topic.
- [x] **D2.2 · Action selection.** Support direct answers, clarification, web search, image search, desktop, camera and previous observation. Recognize requests embedded in long sentences and follow-ups like “Google that.” Validate typed actions outside the model. Test negation, quoted commands, topic changes and conflicting sources. A model guess, retrieved page or screenshot cannot grant permission. Route capture requests to a pending permission state using fakes until Day 3.
- [ ] **D2.3 · Working retrieval.** Connect the existing Google provider to the conversation path. Exercise a real user-approved public query, validate at least two distinct relevant links, then request an image explicitly. If Google access is missing, use a free, separately identified web provider when available, with fixtures for repeatable checks. Label the actual provider, query, time, URLs and failures. A fallback cannot pass the Google-specific case. Prevent accidental paid usage. [SerpApi free quota](https://serpapi.com/pricing) · [SearXNG](https://docs.searxng.org/)
- [x] **D2.4 · One answer format.** Return readable answer text, a self-contained spoken version, numbered sources, optional validated table cells and image thumbnails with attribution. Bind citations to returned results. Give a short uncertainty statement when the sources disagree or a key fact is missing. Print structured results in PowerShell now so Day 6 can render the same data.

- [x] **D2.5** **Context and interpretation.** Retrieve older turns by active ID only. Add a rolling summary with source turn IDs, refresh it after corrections and test conflicting facts after 30 turns. Show heard text, interpreted request, resolved subject, selected action and evidence before answering. Ask for clarification if ambiguous. Test follow-up arithmetic against exact calculations.

- [x] **D2.6 · Recover from unclear speech, 1 January.** Start with paired fluent and hesitant examples, repeated words, mid-sentence corrections, a misheard session title, ambiguous project references and two requests in one turn. Compare final transcripts with clean typed controls. Show the understood part and ask only for the missing detail. After a failed clarification, offer concrete alternatives. Verify a clear follow-up exits the loop. Separate session rename from saving a project fact and confirm any ambiguous change. Check for false interruptions during synthesis, delayed playback and unexpected speech detections. Trace cancellation and time to first audio. Test an occupied default port and automatic selection of a verified free port. Keep full listener tuning on Day 4.

**Developer gate.** Replay all six original turns, plus 12 paraphrases including four negative cases. Verify the long screenshot request reaches consent, OpenCode survives the search follow-up, and ordinary questions cause zero captures. Exercise empty results, malformed output, unsupported URLs, a timeout, missing key, quota exhaustion and a malicious search snippet. Check recovery on the very next question.

**Owner handoff.** [Day 2 test](FIRST_PASS_ACCEPTANCE.md#day-2) · typed questions, trace showing the actual route, real results where available and source-by-source evidence.

## Day 3

### Ask before looking, then answer from the correct image

**Daily question — can I trust which device was used and which image the answer describes?**

- [ ] **D3.1 · Consent lifecycle.** Use a shared, session-scoped permission manager for microphone-driven and text-driven requests. Tie each prompt to one source and the active request. Silence, ambiguity, refusal, timeout and stale replies make zero captures. On approval, resume the original question once. Handle revocation and reset both grants on stop. Prompt separately for each source in a comparison.
- [ ] **D3.2 · Acquisition.** Capture all monitors in one MSS operation with desktop origin, rectangles, DPI and orientation. Preserve the full-resolution original. Select a configured webcam, bound startup time, reject empty frames and release it on every exit. Run device work outside the audio callback. Assign source, time, session and capture IDs. Keep only the latest image per source in memory.
- [ ] **D3.3 · Detail and freshness.** Send a resized overview first. For tiny text or a symbol, inspect one validated crop from the same original with the same capture ID. Ask which symbol if several match. “Now” takes a fresh capture from the established source. “Previous screenshot” reuses the stored screen image even after camera use. Unrelated chat sends no image.
- [ ] **D3.4 · Recovery and speed.** Bound device, crop and inference work. Report capture, resize, encode and inference times separately. Test cancellation during capture, device unplug, camera in use, locked screen, mixed scaling, portrait and negative screen origins. Use synthetic layouts for unavailable hardware and label them. Cap ordinary tasks at one capture plus one crop. Compare sources only on an explicit request.

- [ ] **D3.5** **Visual memory.** Clear both permissions and frames on every switch. Restore prior textual answers as dated history. For a fresh observation request access again. Test that switching during capture cannot attach the old image to the new chat.

**Developer gate.** Run deterministic tests before any live trial. Assert exact device counts and pixel identity for repeat, reuse and reset. Put a camera instruction inside a screenshot and confirm zero camera calls. Stop and restart while capture is delayed. The old result must never appear. Defer personal hardware access until the owner approves the specific source in the test session.

**Owner handoff.** [Day 3 test](FIRST_PASS_ACCEPTANCE.md#day-3) · typed camera and desktop requests, fresh observations, an inspectable crop, visible grant state and a permission-reset demonstration.

## Day 4

### Hear complete English, Hindi and Hinglish requests without a beep

**Daily question — can I speak naturally, pause, and still see the full thought?**

- [ ] **D4.1 · Audio continuity.** Keep one low-latency input stream for the session. Preserve detector state across frames, retain a rolling lead-in, count discontinuities and drain input independently of model work. Compare current double filtering with one stateful detection pass on identical audio. Test 16 kHz and native-device resampling. Surface a missing or changed device and offer text immediately.
- [ ] **D4.2 · Turn boundaries.** Emit replaceable partial text and commit each segment once. Start tuning around 1.2 seconds after a complete thought, wait longer after fragments and preserve long questions across internal chunk boundaries. Support manual submit. Benchmark partial recognition against the current Whisper Small baseline before adding another engine.
- [ ] **D4.3 · Wake and languages.** Offer Start plus an optional local standby mode for “Hey KEAL”. Standby listens for activation only. Require explicit opt-in, show when the mic is armed, and discard standby audio. Detect language without forcing English on every turn. Preserve English product names in Hinglish. Test Hindi phonemization, correct script and automatic voice choice using local Kokoro voices. Include a manual language override for recovery. [Kokoro voice list](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md)
- [ ] **D4.4 · Replay suite.** Use safe prerecorded or synthesized samples for starts, endings, low volume, short yes/no, hesitations, noise, rapid speech and long questions. Vary silence lengths and include a correction before playback. Compare expected important words, final text, route, duplicate turns and dropped samples.

- [ ] **D4.5** **Voice continuity.** Use the same store for typed and spoken requests. Support resuming by name with disambiguation. Confirm destructive commands explicitly. Test English, Hindi and Hinglish across restarts and ensure provisional words never become saved facts.

**Developer gate.** Run 20 fixed utterances across the three language cases. Require at least 18 correct intents and preservation of every critical subject on the OpenCode and consent cases. Run 10 wake positives and 10 near-misses with a minimum of 9 positives and zero false activations on that set. Verify no response to 60 seconds of silence. Report per-language errors. A manual Start fallback keeps testing available while a failing wake case stays open.

**Owner handoff.** [Day 4 test](FIRST_PASS_ACCEPTANCE.md#day-4) · hands-free input, spoken permissions, partial text and a bilingual playback sample with no countdown.

## Day 5

### Freeze a backend that can be interrupted and independently tested

**Daily question — can I change my mind while KEAL thinks or speaks and get one relevant reply?**

- [ ] **D5.1 · Revision and interruption.** Keep the current question editable until the first audio is played. New speech before then revises the same request. Once audible, stop and flush playback, preserve the prior question and audible portion, and begin a new turn. If the heard portion is uncertain, mark it interrupted. Guard every tool, history, UI and audio commit by session and revision. A slow cancelled task must never block the next request indefinitely.
- [ ] **D5.2 · Latency.** Keep models warm when feasible, stream answer tokens and synthesize the first complete clause while the next is generated. Bound queued speech. Compare CPU and stable GPU configurations on identical prompts with VRAM readings. Keep the fastest correct configuration with a working CPU fallback. Benchmark headset first and check speaker echo separately.
- [ ] **D5.3 · Integration contract.** Freeze session events for idle, armed, listening, tentative pause, thinking, waiting for permission, speaking, muted, error and stopped. Include partial/final transcript, sources, tables, image references, timing and cancellation. Supply synthetic sessions for every state, narrow windows, long Hindi text and missing assets. The desktop client must call the same controller as PowerShell.
- [ ] **D5.4 · Release rehearsal.** Provide a one-command backend launch, dependency lock, hardware/model preflight, sanitized test report, cache setup and rollback instructions. Run a 30-minute mixed replay, 20 turns, 10 stop/restart cycles and a network-disconnected local round trip. Verify no orphaned devices, cross-session context or stale audio. Recheck previous days from a fresh process.

- [ ] **D5.5** **Recovery and isolation.** Test a locked database, interrupted write, schema upgrade and rollback, rapid switches during synthesis, deletion during inference and 100 alternating turns. Verify responses never enter another session. On save failure show unsaved state and preserve recoverable input. Benchmark retrieval and prompt size.

**Developer gate.** Pass all permission and race cases on every run. Include one delayed model, one interrupted capture, one queued answer, repeated mute/unmute and a failed playback device. Publish the [performance table](FIRST_PASS_ACCEPTANCE.md#performance) with cold and warm samples. Document limits before the owner starts. Give the owner an unrestricted-length session with a visible trace and an explicit stop control.

**Owner handoff.** [Day 5 test](FIRST_PASS_ACCEPTANCE.md#day-5) · test any questions, interruptions, language changes and tool switches from PowerShell. Confirm the backend candidate before Day 6 implementation.

## Day 6

### Ship an original desktop experience and prove it on Windows

**Daily question — would I choose this experience over the FLEX reference for real work?**

- [ ] **D6.1 · Morning shell.** Build one resizable, keyboard-accessible Windows workspace around the frozen backend. Prefer a thin local desktop client using the existing Python process. Confirm toolkit availability and DPI support in preflight. Entry action is Start. Keep microphone state, Mute, Stop, typed input and manual Submit reachable while processing. Show the current language and separate camera and screen grants with revoke actions.
- [ ] **D6.2 · Working conversation.** Use the owner's reference as a mood cue for a dark, high-contrast workspace. Give the active transcript and answer the largest area. A compact original sound indicator follows real input and output. Show a readable status alongside it. Keep source links, a scrollable comparison table, accessible image previews and an optional zoomed crop in a side panel. On narrow windows stack references below the answer. Diagnostics open on demand.
- [ ] **D6.3 · Polish and accessibility.** Use distinct type sizes, Devanagari-capable fonts, visible focus, text plus icons for every state and clear Allow/Decline controls. Test keyboard navigation, reduced motion, contrast, clipping, long answers, image failure, disconnected services and recovery. Make clicks visibly immediate. Verify state changes do not steal typing focus. Use 1280×720 and 1920×1080 plus 125% and 150% scaling where available.
- [ ] **D6.4 · Afternoon release.** Exercise the real backend from the desktop entry point. Verify a fresh checkout with documented caches and a one-click Windows launcher. Include setup, tested versions, attribution, sanitized screenshots using demo content, known limits, timing report, last accepted revision and release notes. Record the tested commit. Tag the accepted candidate once the owner signs off.

- [ ] **D6.5** **Saved conversations on Windows.** Provide New, Temporary, Resume, Rename and confirmed Delete. Display the active title, save status and per-session history. Demonstrate switching, closing and reopening with distinct facts and fresh permissions. Include these steps in both release rehearsals.

**Developer gate.** Exercise the full opening demo twice, including one offline local question and one live web request. Click Mute and Stop during processing, cancel a permission request, resize a populated table, reopen the app and verify a clean session. Confirm the desktop trace matches the same scripted PowerShell inputs. Use only original assets. Design reference for a compact voice state with an adjacent label was the [21st.dev voice control example](https://21st.dev/@assistant-ui/components/aui-voice).

**Owner handoff.** [Day 6 test](FIRST_PASS_ACCEPTANCE.md#day-6) · launch without a terminal, complete the scenario, compare with the supplied FLEX reference and record the verdict.

## Contingency decisions

| Trigger | Immediate action | What remains open |
|---|---|---|
| GPU timeout or insufficient VRAM | Limit the first hardware experiment to 45 minutes. Reduce context, cap image resolution, serialize heavy inference and keep CPU runnable. Benchmark a compatible alternative runtime separately. | Actual warm targets and GPU support |
| Google key unavailable, quota or network error | Test the provider contract with fixtures, show the actual status and offer a clearly labeled alternative or local answer. | Real Google results and images |
| Poor Hindi, Hinglish or name recognition | Compare the exact same sample across recognizers, keep raw and corrected text visible locally, and support an explicit correction. | Automatic language pass until retested |
| Audio feedback or false interruptions | Validate headset mode, test a supported echo canceller separately and retain a typed fallback. | Speaker mode until live verification |
| Unreadable icon, missing device or overloaded model | Use the same-image crop, request clarification or report unavailability. Keep the session usable. | Grounded answer for the failed case |
| Day 5 regression or insufficient Day 6 time | Fix consent, lost speech, stale replies and launch failures first. Defer decorative effects, extra visual themes and optional installers. Preserve one complete launch path. | Any unmet required case stays red |
| Owner unavailable for a live check | Deliver a reproducible candidate with exact instructions and separate automated evidence. Keep the owner decision pending. | Manual approval and any dependent release claim |

## Definition of release

A verified release has all six signed days, a repeatable launch on the target computer, passing mandatory cases, the owner's visual verdict and an honest timing report. Distinguish measured performance from goals. Zero unauthorized capture, cross-session data disclosure, stale playback or fabricated search attribution is mandatory. If any critical case fails, repair and rerun it before declaring the product verified.
