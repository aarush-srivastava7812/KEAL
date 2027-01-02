# KEAL · Pass 2 manual acceptance

[Plan](SIX_DAY_PLAN.md) · [Research](HARNESS_RESEARCH.md) · [Archived first-pass cards](FIRST_PASS_ACCEPTANCE.md)

**2 January 2027.** The owner deferred Day 1 and requested a [combined voice trial](PASS2_DAY2.md). Both decisions remain pending. Previous D1-RC3 memory acceptance is open. The previous D2-RC1 failed live routing and permission checks. Live Google is blocked by a missing SerpApi key. A working free provider cannot close that check.

| Day and date | Candidate | Developer evidence | Owner verdict | Open prerequisite |
|---|---|---|---|---|
| 1 · Jan 1 | [806962e](PASS2_DAY1.md) | [98 tests, 12 control and 12 local-model scenarios, 13 generated voice checks](PASS2_DAY1.md#developer-evidence) | Pending | Real microphone, speaker and owner cases 1A–1D |
| 2 · Jan 2 | [db786e0](PASS2_DAY2.md) | [124 tests, 30/30 reserved dialogues, 10/10 repeated, 10/10 live free-provider checks](PASS2_DAY2.md#developer-evidence) | Pending | Day 1 voice verdict, 2A–2C and live Google |
| 3 · Jan 3 | — | Pending | Pending | Permission continuation |
| 4 · Jan 4 | — | Pending | Pending | Earlier voice tasks verified |
| 5 · Jan 5 | — | Pending | Pending | Earlier gates and real devices |
| 6 · Jan 6 | — | Pending | Pending | Owner-accepted backend |

**How to test.** Wait for the tested revision and commands. Use live voice for every day's questions, corrections and permission replies. Listen to the spoken answers and try an unscripted follow-up. If voice fails, keep the day open even if typed replay passes. Use harmless demo data. Run the guided cases and then try your own wording. Only the owner records Pass, Fail or Blocked. Record revision, case ID, expected outcome, observed outcome and redacted event IDs. A missing device or key stays blocked. A mock is never proof of a live provider. Keep raw logs private.

## Day 1

[Launch commands, saved session checks and trace interpretation](PASS2_DAY1.md#start-the-trial). Keep `--simulate` on for these cases.

- **1A** Launch voice mode with simulated tools and the trace viewer. Wait for the spoken greeting. Say “I meant Mercury the planet. Please do a web search about that.” Check the interpreted subject, selected tool, call count and simulated evidence. No internet request.
- **1B** Ask for a screenshot, then answer aloud “Yes you can.” Expect one simulated screen call. Repeat the approval. No second capture. Repeat after switching sessions. No grant transfers.
- **1C** Use the supplied launch commands for Study and Travel. Speak a different fact in each. Restart and resume each by its actual ID. Ask aloud for the fact and check that no other session or temporary content leaks.
- **1D** Ask any simple question and follow up in your own words without restarting or waiting for a beep. Verify both answers are audible and the trace matches your words and the inferred task.

## Day 2

[Launch, trace, troubleshooting and saved evidence](PASS2_DAY2.md#start-speaking). Use `--research`. Keep 2A's live Google result separate from its provider-choice and free-search results. No live capture in this build.

- **2A** Start with a homophone, correct it by spelling a product, then ask “Could you do a Google search about that?” Confirm subject and provider. If unavailable, expect a precise block and a choice. Test a free search separately.
- **2B** Open two returned links and check that the answer follows from them. Ask for a comparison table and reverse the order. Verify values and units.
- **2C** Ask how a search engine works without looking anything up. Expect zero calls. Give an ambiguous answer to an either/or question, then clarify. The original request should finish.

## Day 3

- **3A** Deny a screen request, then approve a new one. Verify zero then one capture. Ask about a small symbol. Confirm the original frame ID is reused.
- **3B** Change a harmless window and ask what changed now. Expect a fresh frame. Ask what is in your hand. Camera needs separate consent.
- **3C** Revoke, switch sessions and restart. Each new protected request must ask again when its grant is gone. Try an unclear or negative reply.

## Day 4

- **4A** Wait for the startup greeting, then speak immediately without a beep. Try hesitant speech, long pauses, quiet endings, names and corrections. Compare what you said with the final transcript and interpreted task.
- **4B** Repeat an unfamiliar question in English, Hindi and Hinglish. Check the name and spoken response. Try denial with a hesitation. No accidental grant.
- **4C** Test manual submit, mute and recovery. If wake mode is available, explicitly arm it, try similar names, then disarm it.

## Day 5

- **5A** Correct a question while it is thinking. Then interrupt a spoken answer and ask for a shorter version. No stale reply should return. Try a cough and a brief acknowledgment separately.
- **5B** Switch among search, camera, screen and unrelated chat. Test offline mode, stop and restart. Check for leftover audio or devices.
- **5C** Use your own questions freely. Review separate local, web and vision timings, open failures and the exact commit. Record the backend decision before Day 6.

## Day 6

- **6A** Launch without PowerShell. Complete the [release scenario](SIX_DAY_PLAN.md) twice, using an unfamiliar topic on the second run.
- **6B** Resize, use the keyboard, inspect links and crops while speaking, revoke access, switch conversations and recover from an unavailable service.
- **6C** Rate readability, control, evidence, responsiveness and visual quality against the FLEX reference. Record remaining gaps and a release verdict independent of the developer's test totals.
