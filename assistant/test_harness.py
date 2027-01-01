"""Safety, lifecycle and regression tests for the Pass 2 voice harness."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from dataclasses import replace
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from audio_turns import VoiceTurns, voice_session
from conversation import VoiceHarness, typed_turn
from diagnostics import Trace, quiet, tracing
from harness_replay import SCENARIOS, Step, control, exercise
from memory import Journal, Library
from planner import Proposal
from tools_local import Call, Registry, RequestRef, StaleRun


class ReplayTests(unittest.TestCase):
    def test_replay_is_isolated_and_repeatable(self):
        self.assertEqual(12, len(SCENARIOS))
        with patch("conversation.retrieve", side_effect=AssertionError), \
                patch("conversation.capture_image", side_effect=AssertionError), \
                patch("socket.socket", side_effect=AssertionError):
            for name, steps in SCENARIOS.items():
                with self.subTest(name=name):
                    for _ in range(2):
                        errors, events = exercise(steps, *control())
                        self.assertFalse(errors, errors)
                        self.assertTrue(all(e["simulated"] for e in events if e["event"] == "tool.call"))

    def test_injected_failure_prints_argument_diff(self):
        errors, _ = exercise([Step("Search for violet", "search", "wrong")], *control())
        self.assertIn("--- expected", errors[0])
        self.assertIn("+++ actual", errors[0])
        self.assertIn("violet", errors[0])

    def test_original_failures_under_misleading_planner(self):
        session = VoiceHarness(lambda _: "Answer", lambda *_: Proposal("chat", "codecs"))
        for line in ("What are codecs?", "I meant Codex in AI."):
            session.turn(line)
        for question in ("Do a Google search, find what is Codex. C O D E X.",
                         "Please do a Google search on that.",
                         "Explain that so go do a Google search about that."):
            session.turn(question)
            self.assertEqual(session.receipt.call.arguments, {"query": "CODEX", "provider": "Google"})
        session.turn("Take a screenshot of my desktop.")
        self.assertIn("simulated", session.turn("Yes you can."))
        self.assertEqual(session.registry.counts, {"screen": 1, "search": 3})

    def test_unseen_subjects_and_fresh_corrections(self):
        for _ in range(8):
            topic = "Probe-" + uuid4().hex[:8]
            c = VoiceHarness(lambda _: "Local", lambda *_: Proposal("search", "old topic"))
            c.turn("What is the old topic?")
            c.turn(f"No, I meant {topic}.")
            c.turn("Would you please do a search on the web about that?")
            self.assertEqual(c.receipt.call.arguments["query"], topic)
            c.turn(f"I meant {topic} in space. Please do a web search about that.")
            self.assertEqual(c.receipt.call.arguments["query"], topic + " in space")

    def test_fresh_subject_after_missing_query(self):
        c = VoiceHarness(lambda _: "OK", lambda *_: Proposal("search", "old topic"))
        c.turn("Explain an old topic.")
        self.assertIn("topic", c.turn("Search Google."))
        c.turn("Another subject.")
        self.assertEqual(c.receipt.call.arguments, {"query": "Another subject", "provider": "Google"})

    def test_corrected_meaning_reaches_both_answer_and_search(self):
        model = Mock(return_value="Local explanation")
        for name in ("Orion", "Argus", "Mistral"):
            for prefix in ("No, I meant", "Actually, I meant", "I mean"):
                c = VoiceHarness(model, lambda *_: Proposal("chat", f"{name} the ship"))
                c.turn(f"Describe {name} the ship.")
                c.turn(f"{prefix} the satellite.")
                prompt = model.call_args.args[0]
                self.assertIn(f"the satellite called {name}", prompt[-1]["content"])
                self.assertNotIn("ship", str(prompt))
                c.turn("Look that up.")
                self.assertEqual(c.receipt.call.arguments["query"], f"{name} the satellite")
                self.assertIn("ship", c.journal.history_text())

    def test_negative_and_quoted_instructions_cannot_use_tools(self):
        for action in ("search", "screen", "camera"):
            c = VoiceHarness(lambda _: "Local", lambda *_: Proposal(action, "made up"))
            c.grants.add("screen")
            for text in ("Don't take a screenshot.", "I didn't ask for a web search.",
                         "Do not search for recipes. Define an ingredient.",
                         "Tell me about Google Maps.", "What is a search engine?",
                         "How do I capture my screen?", 'Translate "take a screenshot".',
                         "Why do rivers bend?", "Compare two search engines.",
                         "Never use the camera.", "Explain how to search online."):
                with self.subTest(text=text, action=action):
                    c.turn(text)
                    self.assertFalse(c.registry.counts)
                    self.assertIsNone(c.pending)

    def test_reject_invalid_model_proposals(self):
        for payload in (None, {"action": "shell", "subject": "hello"}, {"action": "screen"},
                        {"action": "chat", "subject": "x", "extra": 1},
                        {"action": "search", "subject": ["x"]}, {"action": "search", "subject": "\n"}):
            with self.assertRaises(ValueError):
                Proposal.parse(payload)
        c = VoiceHarness(Mock(side_effect=AssertionError), Mock(side_effect=ValueError))
        self.assertIn("interpret", c.turn("Search for earth"))
        self.assertFalse(c.registry.counts)

    def test_camera_and_uncertain_approval_are_closed(self):
        c = VoiceHarness(*control())
        self.assertIn("disabled", c.turn("What is in my hand?"))
        for text in ("Yes but no", "Maybe", "Sure if it is safe", "Yes, you can't", "Yes?",
                     "No, do not.", "Go ahead and use my camera", "I guess", "yes and yes"):
            c.turn("Take a screenshot.")
            c.turn(text)
            c.turn("Yes")
            self.assertFalse(c.registry.counts, text)
            self.assertFalse(c.grants, text)

    def test_change_of_subject_cancels_wait_and_new_opening_clears_grants(self):
        c = VoiceHarness(*control())
        c.turn("Take a screenshot.")
        self.assertEqual(c.turn("12 plus 4"), "16")
        c.turn("Yes")
        self.assertFalse(c.registry.counts)
        c.turn("Take a screenshot.")
        c.turn("Go ahead.")
        c.turn("Check my screen again.")
        self.assertEqual(c.registry.counts["screen"], 2)
        c.activate(Journal())
        self.assertIn("May I", c.turn("Check my screen."))
        self.assertFalse(c.grants)

    def test_real_trace_has_provenance_and_masks_credentials(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "trace.jsonl"
            with patch.dict(os.environ, KEAL_TRACE_FILE=str(path)), redirect_stdout(io.StringIO()):
                with tracing(True, "text") as trace:
                    c = VoiceHarness(*control())
                    typed_turn(c, "Tell me about Mars.", trace.turn(1))
                    typed_turn(c, "Look it up.", trace.turn(2))
                    typed_turn(c, "Search for password=DoNotRecord", trace.turn(3))
                    self.assertEqual(c.registry.counts["search"], 1)
                with self.assertRaises(FileExistsError), tracing(True, "text"):
                    pass
            raw = path.read_text(encoding="utf8")
            self.assertNotIn("DoNotRecord", raw)
            events = list(map(json.loads, raw.splitlines()))
            fields = {e["event"]: e for e in events if e["turn"] == 2}
            self.assertEqual(fields["context.selected"]["turns"], [1])
            self.assertEqual(fields["interpretation"]["heard"], "Look it up.")
            self.assertEqual(fields["interpretation"]["subject"], "Mars")
            self.assertEqual(fields["tool.call"]["count"], 1)
            self.assertEqual(fields["policy"]["outcome"], "search")
            self.assertEqual(fields["answer.evidence"]["ids"], [fields["tool.result"]["evidence_id"]])
            self.assertEqual(events[-1]["event"], "session.stop")


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.r = Registry("opening")
        self.call = Call(RequestRef(None, "opening", 1, 1), "screen", {})

    def invoke(self, call):
        return self.r.invoke(call, {"screen"}, lambda _: True, quiet)

    def test_unknown_malformed_and_unapproved_never_reach_executor(self):
        for name, args in (("other", {}), ("search", {}), ("screen", {"target": "extra"}),
                           ("search", {"query": "", "provider": "web"}),
                           ("search", {"query": 12, "provider": "web"}),
                           ("search", {"query": "ok", "provider": "custom"})):
            with self.assertRaises(ValueError):
                self.invoke(replace(self.call, name=name, arguments=args))
        with self.assertRaises(PermissionError):
            self.r.invoke(self.call, set(), lambda _: True, quiet)
        self.assertFalse(self.r.counts)

    def test_reject_stale_request_and_duplicate_call(self):
        with self.assertRaises(StaleRun):
            self.invoke(replace(self.call, request=replace(self.call.request, opening="old")))
        with self.assertRaises(StaleRun):
            self.r.invoke(self.call, {"screen"}, lambda ref: ref.revision == 2, quiet)
        self.invoke(self.call)
        with self.assertRaises(ValueError):
            self.invoke(self.call)
        self.assertEqual(self.r.counts["screen"], 1)

    def test_stale_after_dispatch(self):
        current = Mock(side_effect=[True, False])
        records = []
        with self.assertRaises(StaleRun):
            self.r.invoke(self.call, {"screen"}, current, Trace(records.append).emit)
        self.assertEqual([e["event"] for e in records], ["tool.call", "tool.discarded"])

    def test_real_timeout_releases_waiter(self):
        release = Event()
        self.r.tools["screen"] = replace(self.r.tools["screen"], execute=lambda: release.wait(3), timeout=.02)
        try:
            with self.assertRaises(TimeoutError):
                self.invoke(self.call)
        finally:
            release.set()

    def test_switch_during_planning_cannot_publish_into_other_journal(self):
        entered, release = Event(), Event()

        def plan(*_):
            entered.set()
            release.wait(5)
            return Proposal("search", "glaciers")

        c = VoiceHarness(lambda _: "answer", plan)
        with ThreadPoolExecutor(1) as pool:
            future = pool.submit(c.turn, "Search for glaciers.")
            self.assertTrue(entered.wait(3))
            c.activate(Journal())
            release.set()
            with self.assertRaises(StaleRun):
                future.result(timeout=3)
        self.assertFalse(c.journal.turns or c.registry.counts)


class VoiceTests(unittest.TestCase):
    def test_restart_memory_and_opening_permissions(self):
        with TemporaryDirectory() as root:
            path = Path(root) / "test.sqlite3"
            sessions = []
            for name, value in (("Study", "blue"), ("Travel", "red")):
                c = VoiceHarness(*control(), journal=Library(path).create(name))
                c.turn(f"My favorite color is {value}.")
                c.turn("Check my screen.")
                c.turn("Yes.")
                sessions.append((c.journal.id, value))
            c.activate(Journal())
            self.assertNotIn("red", c.turn("What is my favorite color?"))
            for key, value in sessions:
                c.activate(Library(path).resume(key))
                self.assertIn(value, c.turn("What is my favorite color?"))
                self.assertIn("May I", c.turn("Check my screen."))

    def test_pending_approval_across_voice_drafts(self):
        c = VoiceHarness(*control())
        output = Mock(return_value=Mock(active=False))
        turns = VoiceTurns(c, Trace(), lambda text, _: text, lambda text: text, output)
        try:
            for question in ("Take a screenshot.", "Yes you can.", "Yes you can."):
                turns.commit(question, turns.begin())
                turns.job[0].result(timeout=3)
                turns.poll()
                turns.poll()
            self.assertEqual(c.registry.counts["screen"], 1)
            self.assertEqual(len(c.journal.turns), 2)
            self.assertEqual(output.call_count, 3)
            self.assertIn("simulated", output.call_args_list[1].args[0])
        finally:
            turns.close()

    def test_voice_loop_greeting_before_first_input(self):
        device = Mock()
        events = []
        heard = []
        def feed():
            device.RawInputStream.call_args.kwargs["callback"](b"cue", 1, None, None)
        def trace(event):
            events.append(event["event"])
            if event["event"] == "mic.open":
                device.RawInputStream.call_args.kwargs["callback"](b"user", 1, None, None)
        def detect(block):
            heard.append(block)
            raise KeyboardInterrupt
        device.RawInputStream.return_value = io.BytesIO()
        with patch.dict("sys.modules", sounddevice=device), \
                patch("audio_turns.load_transcriber"), patch("audio_turns.Detector", return_value=detect), \
                patch("audio_turns.make_speech", return_value=b"ready"), \
                patch("audio_turns.play_speech", side_effect=lambda _: feed()) as cue, \
                redirect_stdout(io.StringIO()), self.assertRaises(KeyboardInterrupt):
            voice_session(VoiceHarness(*control()), Trace(trace))
        cue.assert_called_once_with(b"ready")
        self.assertEqual(heard, [b"user"])
        self.assertLess(events.index("greeting.start"), events.index("mic.open"))
        self.assertIn("mic.closed", events)
