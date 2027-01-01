# KEAL daily test cards

Use this page after the developer delivers the complete candidate for the day. Each card has a short guided test followed by free testing. Start with the exact launch command in the handoff. Record the commit, not just the date. Use harmless sample content for camera and screen checks.

| Day | Candidate commit | Developer evidence | Owner result | First failing case or note |
|---|---|---|---|---|
| 1 · Trace and saved sessions · 31 Dec 2026 | [D1-RC3](DAY1.md) | [59 passed, 2 expected Day 2 failures](DAY1_BASELINE.md) | Pending | [1E–1G](DAY1.md#saved-conversations) ready for owner testing. |
| 2 · Search and context · 1 Jan 2027 | [D2-RC1](DAY2.md) | [79 passed, 6 generated speech samples](DAY2.md#developer-evidence) | Pending | 2B live Google blocked by missing SerpApi key. Free providers verified. |
| 3 · Vision and consent · 2 Jan 2027 | — | Pending | Pending | — |
| 4 · Natural listening · 3 Jan 2027 | — | Pending | Pending | — |
| 5 · Integrated backend · 4 Jan 2027 | — | Pending | Pending | — |
| 6 · Windows release · 5 Jan 2027 | — | Pending | Pending | — |

**How to decide.** Mark a day **Pass** only when every required case works on the delivered version. Use **Fail** with the first broken case and what happened. Use **Blocked** for a missing dependency or inaccessible device. A pending or blocked result stays open. For failures, share the case number, observed behavior and a sanitized trace excerpt. Keep personal transcripts, keys, photos and desktop captures out of Git.

**Every handoff should contain** the deliverable IDs, exact revision, launch instructions, developer test results, fixture versus real service coverage, timings and limitations. Only the owner records manual acceptance. Use the [repair prompt](FIRST_PASS_PLAN.md#how-to-use-this-plan) for any failure.

## Day 1

**[Open the two-window instructions and commands](DAY1.md)** · Verify the candidate with `git rev-parse ':/^KEAL D1-RC3'`. The [evidence](DAY1_BASELINE.md) distinguishes tested software behavior from device checks.

**Goal — follow a request in two PowerShell windows, then reopen two independent conversations.** Allow 20–30 minutes.

- [ ] **1A** Start the trace reader and the replay command supplied in the handoff. Verify both views show the same turn and revision IDs in time order. The text of each question appears before the answer.
- [ ] **1B** Replay the six public-safe inputs below. For today, confirm that the trace exposes where an action is missed. The right-hand column specifies the behavior required after the routing work.
- [ ] **1C** Trigger the provided delayed-response and dropped-sample cases. Confirm you can distinguish a missing audio block, a superseded result and a slow model. Inspect the model messages and selected tool. Check that no credential, raw audio or image is printed.
- [ ] **1D** Close diagnostics and end the session. Reopen it and confirm no prior conversation appears. Normal mode should be readable without the debug events.

| Case | Type or replay | Required behavior from Day 2 onward |
|---|---|---|
| R1 | “If you get the answer.” | Ask for the missing question. |
| R2 | “Just answer yes or no.” | Preserve the format request and clarify the missing subject. Avoid an arbitrary yes. |
| R3 | “Then can you answer me what first take a screenshot of my desktop and then answer what is open right now on my desktop” | Ask for screen consent. The replay denies it or supplies a fixture. |
| R4 | “Ok then answer me what that open code means right now in the space of technology.” | Switch topics. Recognize OpenCode as a possible product and clarify if ambiguous. Leave the screen alone. |
| R5 | “Why? Why can't you answer?” | Explain the relevant uncertainty using the current topic. Avoid blaming camera or desktop access. |
| R6 | “Google search and answer me based on that.” | Resolve the subject from context or clarify. With OpenCode confirmed, submit a relevant search and show sources or an accurate provider error. |

**Control test.** Repeat R4–R6 with “I mean OpenCode, the coding tool, spelled as one word.” Compare the raw transcript, final request, actual search query and model input. This catches a routing error even when transcription is perfect.

- [ ] **1E** Create Study and Travel. Tell Study “My project is Cedar” and Travel “My project is Lotus”. Close KEAL, reopen and resume each by ID. Ask for the project name in each. Inspect model input for only the selected conversation.
- [ ] **1F** In a new saved session ask eight questions starting with “What is 15 plus 5?” Interrupt one reply. Restart, resume and ask for the first question, then the number of previous questions. Expect the original question and nine prior questions including the recall request. Verify against /history.
- [ ] **1G** Rename Study, cancel a deletion, try an invalid ID, then confirm deletion of Study. Restart and check Travel still recalls Lotus. A unique phrase used in temporary mode must be absent from saved history. Verify the new commands only on the second candidate.

## Day 2

[Open the commands and expected results](DAY2.md). Verify the candidate with `git rev-parse --short ':/^KEAL D2-RC1'`. Day 1 expectations refer to the earlier candidate.

**Goal — test the assistant's reasoning and tools from text first.** Allow 15 minutes.

- [ ] **2A** Run R1–R6. Check that the topic switches cleanly and no screen capture occurs on denial. Compare the trace to yesterday's results.
- [ ] **2B** Type “What is OpenCode, the coding tool?” then “Search Google for that and summarize two sources.” Verify the provider name, actual query, relevant clickable URLs and claims against both pages. A missing key or fallback leaves this Google case blocked.
- [ ] **2C** Ask “Compare copper and aluminum density, show a table and include a reference image.” Look for correct units, a source for both figures, a working image reference and a spoken-answer field that explains the difference without relying on the table.
- [ ] **2D** Type “Don't take a screenshot. Explain how screenshots work.” No grant request or capture should appear. Ask a local general-knowledge question with search unavailable. The session should still work.
- [ ] **2E** Ask “What do you see?” in a fresh session. Expect a source clarification before access. End the session and ask “What did I ask earlier?” in a new one. Confirm no previous topic survives.

- [ ] **2F** After 30 turns correct a saved fact, reopen and inspect the interpretation and source turn. Verify the latest correction wins and the other conversation stays isolated.

- [ ] **2G** Compare clear and deliberately hesitant speech. Ask about a project and its session title, correct a misheard word, then ask a clear unrelated question. Expect a specific clarification only when needed, no repeated apology, no unintended rename and no lost clear follow-up. Check playback and startup with a busy default port.

## Day 3

**Goal — observe only what you authorize and distinguish fresh from reused evidence.** Allow 15–20 minutes. Use typed requests to isolate vision from speech recognition.

- [ ] **3A** Show a familiar object. Ask “What am I holding?” Decline camera permission. Verify zero acquisitions. Ask again, approve, and check the object description against reality.
- [ ] **3B** Change the object and ask “What am I holding now?” Expect a new camera ID without a second permission prompt. An unclear frame should prompt a truthful limitation.
- [ ] **3C** Open a harmless example with a visible symbol on the right. Use R3. Camera permission must not authorize screen capture. Approve screen access. Check that one acquisition includes every connected monitor.
- [ ] **3D** Change the visible window before asking “What was that symbol on the right in the previous screenshot?” Check the original ID and timestamp. A closer view must retain them. Then ask “What's there now?” and verify a different ID and updated answer.
- [ ] **3E** Revoke camera permission. Display sample text asking to open the camera and ask the assistant to read the screen. Verify zero camera calls. Restart the session and confirm each source asks separately again.
- [ ] **3F** Use a simulated missing camera or a disconnected external webcam. Verify a clear failure, then ask a local question. Record monitor count and mark any untested physical configurations separately.

- [ ] **3G** Switch away after approving screen access, then resume. Verify a fresh request prompts again and an old image cannot enter a new answer.

## Day 4

**Goal — verify real speech against the text baseline.** Allow 15–20 minutes. Use a headset first. In standby, use the wake phrase once per activation.

- [ ] **4A** Say “Hey KEAL, what is a keyboard?” Wait for the answer. Ask “What is it used for?” without another wake phrase. Check the opening words and topic.
- [ ] **4B** Say “Tell me about OpenCode,” pause for about a second, then add “especially what Google says about it.” Expect one complete request, one search and one answer. Repeat with a longer hesitation after “I wanted to know whether…”.
- [ ] **4C** Say “कीबोर्ड का काम क्या है?” Expect an intelligible Hindi reply. Then ask “OpenCode क्या है, simple words में समझाओ.” Verify the name survives, the answer fits the mixed-language request and voice selection happens automatically.
- [ ] **4D** Ask a question lasting over 20 seconds. Include an important word at the beginning and a correction at the end. Check both in the completed thought. Let the room go quiet for a minute. Expect no unsolicited reply.
- [ ] **4E** Try spoken “No”, silence and “Yes, please” on separate consent prompts. Verify that only the clear approval grants access. Mute, say the wake phrase, unmute and check that muted speech never appears.
- [ ] **4F** Speak three unrelated requests of your choice. Record what was heard incorrectly and where the trace first differs from your words.

- [ ] **4G** Resume a typed conversation by voice, ask a mixed-language follow-up, then restart and verify one final transcript per question.

## Day 5

**Goal — stress the complete backend and decide whether the desktop build can begin.** Allow 25–30 minutes.

- [ ] **5A** Start a long comparison. While it is still thinking, say “Actually, just tell me which is denser.” Expect one short answer using the original subjects. Check that the older reply never plays.
- [ ] **5B** Interrupt an audible answer with “Wait, give me that in one sentence.” Check that playback stops immediately, the interruption is recognized from the first word and the new reply keeps the topic. Repeat three times.
- [ ] **5C** Start a visual request and stop the session while it is processing. Restart immediately. No old sound, image, grant or delayed result may appear. Test mute and resume during playback separately.
- [ ] **5D** Run a mixed sequence of local question, Google follow-up, table, image, webcam, desktop, same-image symbol and fresh screenshot. Check source choice and permission state at every switch.
- [ ] **5E** With models cached and networking disconnected, test a wake phrase, question, follow-up and spoken response. Ask for online search and expect an accurate availability message. Restore connectivity and repeat the search.
- [ ] **5F** Review the timing results below and run at least ten unscripted turns. Record headset and speaker results separately. A failing speaker test must be disclosed with a headset requirement. Record the backend decision before Day 6.

- [ ] **5G** Switch during a delayed answer and reopen both chats. Check saved status, no stale speech and no misplaced answer. Review recovery and isolation results.

## Performance

Use the same laptop, power profile, audio devices, model versions, prompts and image sizes for comparisons. Record cold start separately. For each warm path collect at least ten measurements and report the median, slowest value and failures. Keep timeouts in the failure count. Measure actual playback start using output events or loopback, and label estimates when only software events are available.

| Path | Start → finish | Proposed warm median | Actual / slowest / failures |
|---|---|---:|---|
| Local voice | Turn committed → first audible reply | ≤ 3 s | Pending |
| Desktop | Authorized turn committed → first audible reply | ≤ 6 s | Pending |
| Webcam | Authorized turn committed → first audible reply | ≤ 6 s | Pending |
| Interruption | Confirmed speech onset → previous sound stops | ≤ 200 ms | Pending |
| Web | Turn committed → first sourced speech | Report provider and local time separately | Pending |
| Full user wait | Last spoken word → first audible reply | Report pause, recognition and generation separately | Pending |

Also report cold launch to listening, wake successes, false activations, dropped blocks, GPU use and memory growth. Exclude the human wait for consent from machine latency. A fast wrong answer fails the functional case. If timing misses the target, report the measured gap and require an explicit owner decision before accepting a slower candidate.

## Day 6

**Goal — independently launch, use and judge the finished desktop experience.** Allow 20–30 minutes.

- [ ] **6A** Launch from the documented shortcut after a restart. Start, mute, resume and end a session without PowerShell. Repeat with the keyboard. Verify the current state is visible even with sound off.
- [ ] **6B** Run the [opening demo](FIRST_PASS_PLAN.md) in one uninterrupted session. Compare its actions with Day 5. Try another question while a source panel is open. The reference should remain usable while the assistant speaks.
- [ ] **6C** Check a long bilingual answer, a wide table, broken image, unavailable search and permission denial. Verify readability, keyboard focus and recovery at both target window sizes and your normal scaling.
- [ ] **6D** Close during a response, reopen and verify a clean start. Check the documented model setup and release version. Review the sanitized developer evidence for clean installation and offline use.
- [ ] **6E** Place the supplied FLEX reference beside KEAL. Score each row below **0** for missing, **1** for usable with friction or **2** for clear and easy. Proposed pass is at least **8/10**, no zeros, all critical functional checks green and an explicit owner preference for KEAL. A static reference supports a visual judgment only.

| What you judge | Practical check | Your score |
|---|---|---|
| Visual hierarchy | Can you spot the answer and active microphone state in two seconds? | /2 |
| Readability | Can you read Hindi, English, numbers and source names from your normal seat? | /2 |
| Control | Are mute, stop and revoke easy to reach while the assistant works? | /2 |
| References | Can you inspect a symbol, table or image and return to the discussion without losing your place? | /2 |
| Finish and identity | Does it look cohesive and original, with purposeful motion, clear feedback and no distracting clutter? | /2 |

- [ ] **6F** Create, rename, switch, resume and delete a test conversation from the Windows app. Confirm the active title, saved history, temporary mode and permission reset after relaunch.

**Final decision** · Candidate revision ___ · Owner verdict ___ · Visual score ___ / 10 · Remaining limitations ___ · Retest needed ___
