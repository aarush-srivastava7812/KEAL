# KEAL · Six days to a verifiable assistant

**Pass 2 · 1–6 January 2027 · India local time.** [Research and failure analysis](HARNESS_RESEARCH.md) · [Owner test cards](ACCEPTANCE.md) · [Previous plan](FIRST_PASS_PLAN.md) · [Previous results](FIRST_PASS_ACCEPTANCE.md)

**The release test.** Correct a misheard product, request a real search, inspect supporting links, interrupt the answer, ask about a screen symbol, switch to camera with separate permission, then resume the saved conversation after restarting. KEAL must remember the subject and ask again before capture. Repeat with an unfamiliar topic chosen by the owner.

The earlier D1-RC3 memory work still needs owner acceptance. D2-RC1 passed 79 automated checks but failed live use. Keep those tests and replay the failures. The Google integration previously lacked a key. Old vision, speech, integration and desktop milestones remain unverified. No pass carries over automatically.

## How to use this plan

| Local date | Milestone | What the owner receives |
|---|---|---|
| Fri 1 Jan | 1 · Harness foundation | Live microphone conversation with spoken replies, a visible decision record, simulated tools and repeatable failures |
| Sat 2 Jan | 2 · Intelligence and search | Corrected requests, actual retrieval, verifiable answers and a model comparison |
| Sun 3 Jan | 3 · Vision and consent | Camera and screen tools, scoped grants, detail and freshness |
| Mon 4 Jan | 4 · Speech and pauses | Measured recognition, natural turn boundaries and multilingual checks |
| Tue 5 Jan | 5 · Real-time backend | Interruption, latency, recovery and backend acceptance candidate |
| Wed 6 Jan | 6 · Windows product | Original desktop experience, packaged launch and comparative demo |

**Scheduling rule.** Pass 2 Days 1 and 2 are ready for a [combined voice trial](PASS2_DAY2.md). Both owner decisions and a successful live Google request remain open. If acceptance runs late, carry unfinished items ahead of dependent work and report schedule risk. Never convert a deadline into acceptance. Keep five backend stages. Desktop implementation requires owner acceptance of the integrated backend and closure of earlier required failures.

**Voice acceptance every day.** Deliver a single voice launch command and live trace. Exercise the day's tasks through speech input and spoken replies, including an unscripted follow-up. Typed tests and recorded audio help isolate failures. Neither substitutes for owner microphone testing. A broken voice path keeps the milestone open.

**Every prompt.** Check local date and [status](ACCEPTANCE.md), name the relevant pass, IDs, unresolved prerequisites, observable result and proof. For diagnosis deliver a reproduction or a bounded hypothesis. For planning deliver inspectable decisions. For implementation verify through the normal entry point, fix failures, rerun regressions and separate fake, recorded, live model, network and hardware evidence. Commit coherent tested milestones and push to the configured KEAL GitHub remote. Verify remote revision. Exclude personal traces, recordings, screenshots, keys, models and memory databases.

**Handoff.** Give IDs completed and open, exact revision, files, working directory, pasteable PowerShell launch and trace commands, prerequisites, expected versus observed outcomes, counts, timings, known limits and rollback revision. Deliver the daily manual card only when the day's required checks are complete. Only the owner signs off. A blocked service stays visible even if another provider works. Use P2-D1.1 style IDs to distinguish earlier commits.

## Day 1

**1 Jan · Framework and foundation · developer checks complete.** [P2-D1-RC1 evidence](PASS2_DAY1.md#developer-evidence) · [Owner decision pending](ACCEPTANCE.md#day-1). Prove one complete request before adding features. Work in the existing Python project. No framework migration or new model download tonight.

- [x] **P2-D1.1** Record the baseline revision, local changes, model/runtime versions, provider readiness, ports and hardware. Preserve greeting and trace changes separately. Reproduce the old search, wrong-topic and consent failures from sanitized typed cases. Record failing behavior before repair.
- [x] **P2-D1.2** Define request, revision, pending action, permission, tool call, result, evidence and answer records. Connect the existing microphone and Whisper final transcripts to the shared controller alongside text and replay. Speak a ready greeting and use Kokoro for replies and permission questions. Keep listening across turns without a beep or relaunch. Label simulated results aloud. Bind each run to a live opening and a saved or temporary conversation.
- [x] **P2-D1.3** Register simulated search and screen tools with schemas, permissions, timeouts and call counters. Add two workflow descriptions. Run propose → validate → wait if needed → execute → inspect result → answer. Reject unknown tools, malformed arguments, stale work and duplicate grants. No real device or provider access in this mode.
- [x] **P2-D1.4** Create 12 deterministic scenarios covering direct search, embedded search, correction then pronoun, negative search, missing subject, ambiguous selection, screen approval, denial, repeated approval, expiry, session switch and delayed result. Assert arguments, count, answer evidence and final state. Use a fake clock. Preserve the old suite.
- [x] **P2-D1.5** Display and optionally save a redacted trace with turn ID, original and interpreted text, selected history, proposed action, policy outcome, actual calls, result IDs and timing. Add one-command replay and a readable expected/actual diff. Verify two named sessions, temporary mode and restart.

**Exit.** 12/12 fixtures with the test planner, zero live search or capture calls in simulation and no new regressions. Verify audio replay through recognition, controller and synthesis before handoff. Require live voice cases 1A–1D for owner acceptance. Report current model performance separately, even if poor. A scripted plan proves controller behavior only. If time expires after one working search, record partial progress and finish the remaining foundation before Day 2.

> Next step for Day 1 is the owner's live microphone check. Report the first failing case, expected result and actual behavior.

## Day 2

**2 Jan · Intelligence and web evidence.** [P2-D2-RC1 verification](PASS2_DAY2.md#developer-evidence) uses the Day 1 controller. The checks below cover implementation. A live Google result remains blocked by the absent key. Day 1 and Day 2 microphone acceptance is pending.

- [x] **P2-D2.1** Freeze 30 development and 30 held-out multi-turn cases before tuning. Balance direct tasks, embedded requests, corrections, unresolved references, provider failures and no-tool negatives. Include unfamiliar names, negation, quotations, repeated requests and estimates requiring units.
- [x] **P2-D2.2** Compare existing routing with structured local proposals on identical inputs. Evaluate the 4B candidate if it fits. Preserve user wording, spelled names and active topic. Validate arguments. Ask one targeted question when needed. After two unresolved attempts offer explicit choices or text correction. Never repeat a generic refusal.
- [x] **P2-D2.3** Implement live search, bounded reading and calculation adapters. Distinguish Google via configured SerpApi, free providers, offline and unavailable. Require agreement before substituting a different provider for an explicit Google request. Handle quota, timeout, malformed results, duplicates, stale dates and instructions embedded in pages.
- [x] **P2-D2.4** Return supporting links, actual provider, concise speech text, optional table and referenced images. Keep numerical comparisons reproducible. Use source IDs and refuse unsupported conclusions. Detect token-limit truncation. Retain corrected topic and source references across turns and saved sessions.
- [x] **P2-D2.5** Compare blind task success, tool precision/recall, argument correctness, clarification rate, peak memory and timing. Inspect ten live questions against sources. Repeat ten difficult cases three times. Publish failures and model choice.

**Exit.** At least 27/30 blind tasks and 9/10 repeated cases on all three attempts. All three old explicit search forms routed correctly, zero invented citations or forbidden calls. At least 9/10 live answers supported. Live Google requires its own successful run or remains blocked. No special cases for test names.

> Run the combined voice trial and record separate verdicts for 1A–1D and 2A–2C. Keep the live Google check blocked until it returns verifiable results through SerpApi.

## Day 3

**3 Jan · Vision tools · high.** Test spoken requests and spoken permission replies. Run with fake devices before real consent-based checks.

- [ ] **P2-D3.1** Bind each pending capture to source, opening, request and expiry. Accept clear natural agreement only for a single active prompt. Handle denial, unclear speech, negated agreement, repeated replies, timeout, topic change, revoke, stop, restart and switching sessions. Never persist grants.
- [ ] **P2-D3.2** Add screen and webcam adapters with bounded acquisition and cleanup. Test multiple monitors, mixed DPI, negative coordinates, locked display, camera busy, unplug and empty frames. Store latest authorized original per source in memory. Clear on revocation and exit.
- [ ] **P2-D3.3** Deliver overview, same-frame detail crop and optional OCR. Record source, frame ID, time and region. Distinguish previous frame, new observation and explicit comparison. Ask which symbol if ambiguous. Never send frames to search.
- [ ] **P2-D3.4** Measure acquisition, encoding, model loading and inference separately. Compare resizing and crop strategies on 20 labeled scenes. Include tiny text, icons, unclear scenes and changed content. Exercise cancellation before and after capture.
- [ ] **P2-D3.5** Run at least 24 consent and lifecycle cases and one approved live check per available source. Record hardware blockers independently.

**Exit.** 24/24 permission cases, exact capture counts and frame identities, at least 18/20 scene tasks. Zero capture before consent or after revoke. A fixture cannot certify a physical camera.

> Start Pass 2 Day 3. Complete P2-D3.1–D3.5 and prove consent, same-frame details, fresh observations and recovery.

## Day 4

**4 Jan · Hearing the complete question · high.** Keep the verified typed path as the control.

- [ ] **P2-D4.1** Regression-test the Day 1 speech path through the shared controller. Keep provisional text advisory. Maintain a continuous input stream, lead-in buffer and sample accounting. Record discontinuities, device changes, resampling, retained spans and endpoint reasons. Make audio retention separately opt-in.
- [ ] **P2-D4.2** Create 36 labeled audio exercises across English, Hindi and Hinglish, including starts, endings, quiet speech, pauses, stammers, spelling, self-corrections, short grants, refusals, noise and long questions. Separate real recordings from synthetic tests. Compare Whisper Base and Small on identical clips.
- [ ] **P2-D4.3** Compare current silence policy against adaptive waits for incomplete thoughts. Preserve revisions across chunk boundaries. Add manual submit and text recovery. Check that permission replies are never executed from partial transcripts.
- [ ] **P2-D4.4** Verify a spoken ready cue once the mic is usable, no beep, no self-trigger, local Kokoro output and language override. Exercise Hindi pronunciation and English names. Evaluate optional local wake mode separately with positive and negative clips. Keep standby off unless explicitly armed.
- [ ] **P2-D4.5** Show where each discrepancy first appeared. Report per-language word error, entity retention, early endpoints, merged requests, duplicate turns and downstream task outcomes.

**Exit.** At least 33/36 complete key-intent and entity matches, at least 10/12 per language group, zero false grants or duplicate executions. Zero unexplained sample loss in controlled replay. Live stammer and microphone quality require owner confirmation. Mark unverified wake or language support explicitly.

> Start Pass 2 Day 4. Complete P2-D4.1–D4.5 and show exactly where speech is lost using matched text and audio.

## Day 5

**5 Jan · Interruptible backend and release rehearsal · very high.**

- [ ] **P2-D5.1** Make pre-playback corrections supersede pending work. During playback stop and flush output, keep only heard context or mark it interrupted. Distinguish real interruption from cough, echo and backchannel. Check opening and revision at every effect.
- [ ] **P2-D5.2** Profile warm output, clause streaming, bounded synthesis, CPU versus GPU, contention and model swaps. Keep web claims behind evidence checks. Test at least 30 warm local questions and 20 interruptions. Separate first-run, web, camera and screen timings.
- [ ] **P2-D5.3** Freeze the shared event contract for listening, thinking, permission, speaking, muted, stopped, error, citations, images, tables and revisions. Verify all states through PowerShell. Include a separate trace viewer and offline mode.
- [ ] **P2-D5.4** Run a 30-minute mixed soak, ten restarts, offline round trip, port collision, provider loss, device changes and two-session isolation. Check stuck workers, active devices, memory growth and late responses. Provide preflight, dependency lock, model cache instructions, one-command launch and rollback.
- [ ] **P2-D5.5** Rerun all required earlier gates on the chosen revision. Publish the scorecard including failures. Obtain the owner's backend verdict before desktop work.

**Exit.** Proposed performance gates for correct warm local answers from speech-end event to useful playback are median ≤3 seconds and p95 ≤6 seconds. Also publish last-voiced-sample latency. Interruption to software playback stop p95 ≤350 ms from detected onset. Require 20/20 cancellations with no stale output, no crashes, leaks or orphan devices. A miss is an open performance issue. Do not shorten recognition by clipping requests.

> Start Pass 2 Day 5. Complete P2-D5.1–D5.5, measure interruption and latency, and deliver the backend candidate for my decision.

## Day 6

**6 Jan · Windows release candidate · high.** Start only after backend acceptance. Use the frontend workflow skill and the supplied FLEX image as a comparison reference. Visual superiority is an owner judgment.

- [ ] **P2-D6.1** Select a thin Windows client compatible with the tested backend. Build an original, resizable conversation workspace with one-click Start, speaking/listening status, mute, stop, typed input, submit and visible separate grants with revoke.
- [ ] **P2-D6.2** Integrate conversation creation, rename, resume, delete and temporary mode. Show partial and committed text, interpreted task, progress, spoken answer, sources, tables, image detail and optional diagnostics. All actions use the same controller.
- [ ] **P2-D6.3** Test keyboard access, visible focus, contrast, reduced motion, Devanagari, long content, missing assets, error recovery and responsiveness during speech. Verify 1280×720 and 1920×1080 at available 125% and 150% scaling.
- [ ] **P2-D6.4** Verify clean setup with documented caches, one-click launch, two end-to-end demos and an unfamiliar owner task. Deliver sanitized screenshots, versioned setup, limits, attribution and rollback. Tag only after acceptance.

**Exit.** Both demos complete on the accepted backend, no terminal needed for routine use, no unresolved required safety failures. Compare readability, discoverability, interruption control, evidence and responsiveness against the reference. Record unverified capabilities honestly.

> Start Pass 2 Day 6 on my accepted backend. Complete P2-D6.1–D6.4, rehearse twice and deliver the Windows candidate and scorecard.

## If a check fails

> Pass 2 Day [number], case [ID] failed. Expected [outcome], observed [behavior]. Reproduce it, add a regression, fix the first failing stage, rerun affected gates and send the replacement revision and shortest retest.

Protect the shared controller, tool truthfulness, consent, isolation and tests first. If time runs short, defer external MCP servers, extra model downloads, advanced visual parsing and animation polish. Carry unmet required goals forward explicitly. Never label an incomplete build a verified FLEX equivalent.
