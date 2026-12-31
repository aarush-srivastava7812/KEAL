"""Saved session acceptance checks using isolated SQLite files and controlled inference."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from threading import Event
import unittest
from unittest.mock import Mock, patch

from audio_turns import VoiceTurns
from conversation import Conversation, command, session_id, typed_turn
from diagnostics import Trace, quiet
from memory import Library, MemoryFailure, recall_kind
from setup_check import ROOT


class IsolatedLibrary(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.directory = Path(folder.name)
        self.path = self.directory / "conversations.sqlite3"
        self.store = Library(self.path)

    def sql(self, query, *args):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute(query, args).fetchall()

    def process(self, script, *args, lines=(), expected=0):
        env = dict(os.environ, KEAL_MEMORY_DIR=str(self.directory), PYTHONUTF8="1")
        entry = ["-c", script] if script else ["conversation.py"]
        result = subprocess.run([sys.executable, "-u", *entry, *args], cwd=ROOT, env=env,
                                input="\n".join(lines) + "\n", capture_output=True, encoding="utf-8", timeout=15)
        self.assertEqual(result.returncode, expected, result.stderr + result.stdout[-500:])
        return result.stdout + result.stderr


class DatabaseTests(IsolatedLibrary):
    def test_request_visible_to_another_connection_before_inference(self):
        def model(_):
            self.assertEqual(self.sql("SELECT number,question,status,answer FROM turns"),
                             [(1, "Remember Cedar", "pending", None)])
            return "Acknowledged"

        session = Conversation(model, journal=self.store.create("School"))
        session.turn("Remember Cedar")
        self.assertEqual(self.sql("SELECT number,status,answer FROM turns"), [(1, "completed", "Acknowledged")])
        self.assertEqual(self.sql("PRAGMA user_version"), [(1,)])

    def test_interrupted_write_rolls_back_and_prior_submission_survives_crash(self):
        self.process("""
from memory import Library
from conversation import Conversation
import os
store = Library()
def die(messages):
    with store.transaction() as db:
        db.execute("UPDATE turns SET answer='partial', status='completed'")
        db.execute("DELETE FROM conversations")
        os._exit(37)
Conversation(die, journal=store.create("Test")).turn("Question before crash?")
""", expected=37)
        resumed = self.store.resume(1)
        self.assertEqual(resumed.turns[0].question, "Question before crash?")
        self.assertEqual(resumed.turns[0].status, "interrupted")
        self.assertIsNone(resumed.turns[0].answer)
        self.assertEqual(self.sql("PRAGMA integrity_check"), [("ok",)])
        self.assertFalse(self.sql("PRAGMA foreign_key_check"))

    def test_duplicate_names_invalid_names_and_parameter_binding(self):
        a = self.store.create("  Révision   A  ")
        b = self.store.create("Tom's notes; DROP TABLE turns; --")
        for duplicate in ("RÉVISION A", "Re\u0301vision  a"):
            with self.subTest(name=duplicate), self.assertRaises(ValueError):
                self.store.create(duplicate)
            with self.assertRaises(ValueError):
                self.store.rename(b, duplicate)
        self.assertEqual(self.store.resume(b.id).name, b.name)
        for name in (" ", "\n", "two\nlines", "c" * 81, "api_key=something"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.store.create(name)
        self.store.rename(a, "名 " * 39 + "ab")
        self.assertEqual(len(a.name), 80)
        self.assertEqual(len(self.store.catalog()), 2)

    def test_concurrent_opening_and_duplicate_creation(self):
        def create():
            try:
                return self.store.create("One").id
            except ValueError:
                return None
        with ThreadPoolExecutor(max_workers=4) as workers:
            results = [f.result(timeout=10) for f in [workers.submit(create) for _ in range(4)]]
        self.assertEqual(results.count(1), 1)
        self.assertEqual(results.count(None), 3)
        self.assertEqual(len(self.store.catalog()), 1)

    def test_reopen_invalidates_old_writer_and_delete_invalidates_pending_results(self):
        old = self.store.create("Original")
        active = old.submit("First?", "request")
        newer = self.store.resume(old.id)
        self.assertEqual(newer.turns[0].status, "interrupted")
        with self.assertRaises(MemoryFailure):
            old.update(active, "completed", "Late answer")
        with self.assertRaises(MemoryFailure):
            old.submit("Second?", "request")
        with self.assertRaises(MemoryFailure):
            self.store.rename(old, "Stale")
        stale_selection, = self.store.catalog()
        self.store.rename(newer, "Renamed")
        with self.assertRaises(MemoryFailure):
            self.store.delete(stale_selection)
        new_turn = newer.submit("Question?", "request")
        self.store.delete(self.store.catalog()[0])
        with self.assertRaises(MemoryFailure):
            newer.update(new_turn, "completed", "Too late")
        self.assertFalse(self.sql("SELECT * FROM turns"))
        self.assertGreater(self.store.create("Renamed").id, old.id)

    def test_unrecognized_database_is_never_reset(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("CREATE TABLE other(value TEXT)")
            db.execute("INSERT INTO other VALUES('safe')")
            db.commit()
            for version in (0, 2):
                db.execute(f"PRAGMA user_version = {version}")
                with self.subTest(version=version), self.assertRaises(MemoryFailure):
                    self.store.create("Test")
                self.assertEqual(db.execute("SELECT * FROM other").fetchall(), [("safe",)])
                self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], version)

    def test_db_locked_before_request_prevents_inference_then_recovers(self):
        model = Mock(return_value="OK")
        session = Conversation(model, journal=self.store.create("Study"))
        with closing(sqlite3.connect(self.path)) as lock:
            lock.execute("BEGIN IMMEDIATE")
            with self.assertRaisesRegex(MemoryFailure, "BUSY"):
                session.turn("Question while locked?")
            self.assertFalse(session.journal.turns)
            model.assert_not_called()
            lock.rollback()
        session.turn("After unlock?")
        self.assertEqual(self.sql("SELECT number,question FROM turns"), [(1, "After unlock?")])

    def test_consecutive_corrections_keep_the_original_subject_after_restart(self):
        journal = self.store.create("Corrections")
        prompts = ["Explain the solar system.", "Actually, only the planets.", "I meant just two examples."]
        for index, question in enumerate(prompts):
            entry = journal.submit(question, "request", revise=index > 0)
            journal.update(entry, "completed" if index == 2 else "interrupted", "OK" if index == 2 else None)
        session = Conversation(Mock(), journal=self.store.resume(journal.id))
        self.assertEqual([m["content"] for m in session.history if m["role"] == "user"], prompts)
        self.assertEqual(session.journal.history_text().count("[superseded]"), 2)
        self.assertIn("1 earlier request ", session.turn("How many questions have I asked you?"))

    def test_repeat_completion_and_same_question_are_different_cases(self):
        journal = self.store.create("A")
        pending = journal.submit("Repeat?", "request")
        completed = journal.update(pending, "completed", "ok")
        for old in (pending, completed):
            with self.assertRaises(MemoryFailure):
                journal.update(old, "completed", "late")
        session = Conversation(lambda _: "ok", journal=journal)
        session.turn("Repeat?")
        self.assertIn("2 earlier", session.turn("How many questions have I asked you?"))
        self.assertEqual(self.sql("SELECT number FROM turns ORDER BY number"), [(1,), (2,), (3,)])

    def test_known_credentials_and_media_do_not_persist(self):
        journal = self.store.create("Private")
        with patch.dict(os.environ, SERPAPI_API_KEY="dummy-secret-for-test"):
            session = Conversation(lambda _: "Authorization: Bearer answer-secret", journal=journal)
            session.turn("api_key=question-secret and dummy-secret-for-test")
            session.turn("A data:image/png;base64,iVBORsecret")
        content = self.path.read_bytes()
        for value in (b"dummy-secret-for-test", b"answer-secret", b"question-secret", b"iVBORsecret"):
            self.assertNotIn(value, content)
        self.assertIn(b"[redacted]", content)


# Run the real argument parser and input loop in each child. Replace only the model server and inference.
CLI = """
from contextlib import nullcontext
import conversation as app
app.local_model_server = lambda *a, **k: nullcontext({"runtime": "fixture"})
def answer(port, model, messages, **kwargs):
    q = messages[-1]['content']
    if q == "Interrupt me":
        raise KeyboardInterrupt
    if q == 'Fail me':
        raise RuntimeError('controlled failure')
    kwargs['first_token']()
    return 'OK'
app.ollama_chat = answer
app.main()
"""


def events(output, event):
    return [json.loads(line.split(f" {event} ", 1)[1]) for line in output.splitlines() if f" {event} {{" in line]


class ConsoleTests(IsolatedLibrary):
    def test_1e_two_sessions_same_question_distinct_context_after_restart(self):
        first = self.process(CLI, "--trace", lines=["/new Study", "My project is Cedar", "/new Travel",
                                                   "My project is Lotus", "/exit"])
        again = self.process(CLI, "--trace", "--resume", "1",
                             lines=["What is my project?", "/resume 2", "What is my project?", "/exit"])
        self.assertEqual([r["conversation_id"] for r in events(first, "model.input")], [1, 2])
        self.assertEqual([len(r["messages"]) for r in events(first, "model.input")], [2, 2])
        saved = events(again, "model.input")
        self.assertEqual(len(saved), 2)
        for index, name in enumerate(("Cedar", "Lotus")):
            event = saved[index]
            self.assertEqual(event["conversation_id"], index + 1)
            self.assertNotEqual(event["opening_id"], events(first, "model.input")[index]["opening_id"])
            self.assertEqual(event["context_turns"], [1])
            self.assertEqual([m["content"] for m in event["messages"][1:]],
                             [f"My project is {name}", "OK", "What is my project?"])
        fresh = self.process(None, lines=["/history", "/exit"])
        self.assertIn("No earlier requests", fresh)
        self.assertNotIn("Lotus", fresh)
        self.assertNotIn("Cedar", fresh)

    def test_1f_eight_questions_interrupt_restart_exact_first_and_nine_count(self):
        self.process(CLI, "--new", "Recall", lines=[
            "What is 15 plus 5?", "Question 2", "Question 3", "Interrupt me", "Question 5",
            "Question 6", "Question 7", "Question 8", "/exit"])
        result = self.process(None, "--trace", "--resume", "1", lines=[
            "Okay, then what was my first question that I asked you?", "How many questions have I asked you?",
            "/history", "/exit"])
        self.assertIn('Your first question was "What is 15 plus 5?"', result)
        self.assertIn("9 earlier requests", result)
        self.assertIn("#4.1 [interrupted] You: Interrupt me", result)
        self.assertNotIn("runtime.ready", result)
        self.assertEqual([r["referenced_turns"] for r in events(result, "tool.decision")],
                         [[1], list(range(1, 10))])
        self.assertEqual(len(self.store.resume(1).turns), 10)

    def test_1g_rename_cancel_invalid_id_delete_and_temporary(self):
        result = self.process(CLI, lines=[
            "/new Study", "Cedar", "/new Travel", "Lotus", "/resume 1", "/rename Science",
            "/delete 1", "no", "/resume 999", "/history", "/list", "/delete 1", "YES",
            "UNIQUE_TEMP_PHRASE", "/resume 2", "/temporary", "TEMP_TWO", "/exit"])
        self.assertIn("Deletion cancelled", result)
        self.assertIn("Unknown conversation", result)
        self.assertIn("#1 Science", result)
        self.assertIn("You: Cedar", result)
        self.assertIn("Deleted #1.", result)
        after = self.process(None, lines=["/list", "/resume 2", "/history", "/exit"])
        self.assertIn("Lotus", after)
        for name in ("Science", "Cedar", "UNIQUE_TEMP_PHRASE", "TEMP_TWO"):
            self.assertNotIn(name, after)
            self.assertNotIn(name.encode(), self.path.read_bytes())
        self.assertEqual(self.sql("SELECT id,name FROM conversations"), [(2, "Travel")])

    def test_temporary_session_never_creates_database(self):
        result = self.process(CLI, lines=["Temporary phrase", "/history", "/temporary", "/history", "/exit"])
        self.assertIn("You: Temporary phrase", result)
        self.assertIn("No earlier requests", result)
        self.assertFalse(self.path.exists())

    def test_can_leave_a_stale_consent_prompt_after_reopen_in_another_process(self):
        capture = Mock(side_effect=AssertionError)
        session = Conversation(Mock(), capture, journal=self.store.create("Study"))
        session.turn("Take a screenshot.")
        elsewhere = self.store.resume(1)
        self.assertEqual(elsewhere.turns[0].status, "interrupted")
        command("/new Travel", session, self.store, Trace())
        self.assertEqual(session.journal.name, "Travel")
        self.assertFalse(session.pending or session.grants)
        self.assertEqual(len(self.store.catalog()), 2)
        capture.assert_not_called()

    def test_empty_commands_invalid_ids_and_unconfirmed_delete(self):
        result = self.process(CLI, "--new", "A", lines=[
            "/new", "/resume -1", "/delete 0", "/rename", "/temporary trailing", "/typo",
            "/history", "/delete 1"])
        self.assertIn("No earlier requests", result)
        self.assertEqual(len(self.store.catalog()), 1)
        self.assertFalse(self.sql("SELECT * FROM turns"))
        for value in ("", "01", "1 OR 1=1", "0", "+1", "1.0", "9223372036854775808", "1" * 5000):
            with self.subTest(value=value), self.assertRaises(ValueError):
                session_id(value)

    def test_model_failure_counted_without_stale_answer(self):
        output = self.process(CLI, "--new", "A", lines=["Fail me", "Second", "/history"])
        self.assertIn("controlled failure", output)
        self.assertEqual(self.sql("SELECT number,status,answer FROM turns ORDER BY number"),
                         [(1, "failed", None), (2, "completed", "OK")])

    def test_switch_forgets_grants_pending_consent_and_pixels(self):
        from PIL import Image
        capture = Mock(return_value=Image.new("RGB", (10, 10), "red"))
        model = Mock(return_value="fixture")
        session = Conversation(model, capture, journal=self.store.create("A"))
        session.turn("Take a screenshot.")
        session.turn("Yes.")
        self.assertIn("screen", session.grants)
        self.assertTrue(session.image)
        session.turn("What am I holding?")
        self.assertTrue(session.pending)
        command("/new B", session, self.store, Trace())
        before = model.call_count
        self.assertIn("subject", session.turn("What is that?"))
        self.assertEqual(model.call_count, before)
        session.turn("Explain a rainbow.")
        self.assertNotIn("images", model.call_args.args[0][-1])
        command("/resume 1", session, self.store, Trace())
        self.assertFalse(session.grants or session.pending or session.image)
        self.assertIn("2 earlier", session.turn("How many questions have I asked you?"))
        self.assertIn("May I", session.turn("Take a screenshot."))
        session.turn("No.")
        self.assertEqual(session.journal.turns[-1].status, "declined")
        self.assertEqual(len(session.journal.turns), 4)
        capture.assert_called_once_with("screen")
        self.assertNotIn(b"iVBOR", self.path.read_bytes())


class RecallTests(IsolatedLibrary):
    def test_spoken_names_and_history_after_restart(self):
        session = Conversation(lambda _: "OK", journal=self.store.create("Planning"))
        session.turn("My project is Cedar.")
        session = Conversation(Mock(side_effect=AssertionError), journal=self.store.resume(1))
        for question in ("Hello, what is the name of this project?", "What is this project named?"):
            self.assertIn("Cedar", session.turn(question))
        self.assertIn("Planning", session.turn("What is this session called?"))
        self.assertIn("My project is Cedar.", session.turn("Use slash history and show me whatever it tells you"))
        self.assertIsNone(recall_kind("Explain how to use slash history"))

    def test_generic_reply_does_not_feed_the_next_prompt(self):
        model = Mock(return_value="My reply was interrupted. Could you clarify what you're referring to?")
        session = Conversation(model)
        first = session.turn("No, no, the session or project title?")
        second = session.turn("Remember the session as Cedar")
        self.assertIn("project name", first)
        self.assertIn("rename", second)
        self.assertNotIn(first, str(model.call_args))
        self.assertNotIn("interrupted", str(model.call_args))
        model.return_value = "A tree."
        self.assertEqual(session.turn("What is a cedar?"), "A tree.")

    def test_common_variants_and_distinct_unrelated_prompts(self):
        cases = {
            "first": ("What was my first question?", "What is the first question I asked you?",
                      "Okay, then what was my first question that I asked you?", "What did I ask first?"),
            "previous": ("What did I ask you before this?", "What was the last question I asked you?",
                         "What was my previous question?", "Repeat my last request."),
            "count": ("How many questions have I asked you?", "How many questions did I ask so far?",
                      "Okay. Then how many questions have I asked you?", "Count my previous requests."),
            "history": ("Show me our conversation history.", "List my chat history."),
            None: ("What was my first pet?", "What is the first prime?",
                   "Don't count my questions.", "Explain 'what was my first question?'",
                   "How many questions have I asked you about physics?", "What did I ask in Travel?"),
        }
        for kind, examples in cases.items():
            for text in examples:
                with self.subTest(query=text):
                    self.assertEqual(recall_kind(text), kind)

    def test_empty_prior_boundary_and_latest_across_restarts(self):
        for query in ("What was my first question?", "What did I ask last?", "How many questions have I asked?"):
            with self.subTest(query=query):
                session = Conversation(Mock(side_effect=AssertionError))
                reply = session.turn(query)
                self.assertIn("earlier requests", reply)
                self.assertIn(query, session.turn("What was my previous question?"))
        for n in (1, 5, 6, 7, 8, 30):
            with self.subTest(n=n):
                active = self.store.create(f"Boundary {n}")
                session = Conversation(lambda _: "OK", journal=active)
                for i in range(n):
                    session.turn(f"Input #{i + 1}?")
                resumed = Conversation(Mock(side_effect=AssertionError), journal=self.store.resume(active.id))
                self.assertIn(f"Input #{n}?", resumed.turn("What was my last question?"))
                self.assertIn("Input #1?", resumed.turn("What was my first question?"))
                self.assertIn(f"{n + 2} earlier", resumed.turn("How many questions have I asked you?"))

    def test_repeated_history_is_linear_and_preserves_exact_text(self):
        session = Conversation(lambda _: "correct", journal=self.store.create("History"))
        session.turn("What is 8 × 3? हिन्दी")
        for _ in range(12):
            history = session.turn("Show me our conversation history")
            self.assertEqual(history.count("What is 8 × 3? हिन्दी"), 1)
        self.assertLess(len(self.store.resume(1).history_text()), 2500)

    def test_latest_explicit_fact_survives_context_eviction_and_corrections(self):
        session = Conversation(lambda _: "OK", journal=self.store.create("Long"))
        session.turn("My project is Cedar.")
        session.turn("Actually, my project is Maple.")
        for n in range(8):
            session.turn(f"Tell me about number {n}.")
        self.store.create("Elsewhere").submit("My project is Lotus.", "request")
        model = Mock(return_value="Maple")
        records = []
        resumed = Conversation(model, journal=self.store.resume(1))
        typed_turn(resumed, "What is my project name? Give only the name.", Trace(records.append).turn(1))
        messages = model.call_args.args[0]
        self.assertIn("Maple", str(messages))
        self.assertNotIn("Cedar", str(messages))
        self.assertNotIn("Lotus", str(messages))
        self.assertLessEqual(len(messages), 13)
        self.assertEqual(messages[-1]["content"], "What is my project name? Give only the name.")
        prompt, = [r for r in records if r["event"] == "model.input"]
        self.assertIn(2, prompt["context_turns"])
        self.assertEqual(prompt["context_turns"], sorted(prompt["context_turns"]))
        self.assertEqual(prompt["conversation_id"], 1)
        self.assertEqual(prompt["opening_id"], resumed.journal.opening)

    def test_100_alternating_turns_never_cross_prompts_or_row_numbers(self):
        for name in ("Cedar", "Lotus"):
            self.store.create(name)
        count = 0
        for i in range(100):
            identifier = i % 2 + 1
            label = "Cedar" if identifier == 1 else "Lotus"
            model = Mock(return_value=f"{label} answer")
            session = Conversation(model, journal=self.store.resume(identifier))
            session.turn(f"{label} question {i}")
            for message in model.call_args.args[0]:
                self.assertIn(label, message["content"])
                count += 1
        self.assertGreater(count, 1000)
        for identifier in (1, 2):
            saved = self.store.resume(identifier)
            self.assertEqual([t.number for t in saved.turns], list(range(1, 51)))
            self.assertTrue(all(saved.name in t.question and saved.name in t.answer for t in saved.turns))


class VoiceMemoryTests(IsolatedLibrary):
    def pipeline(self, model, *, synth=None, stream=None):
        session = Conversation(model, journal=self.store.create("Audio"))
        self.spoken = []
        self.records = []
        self.output = stream or Mock(active=False)
        def make(text):
            self.spoken.append(text)
            return b"audio"
        turns = VoiceTurns(session, Trace(self.records.append), lambda text, emit: text,
                           synth or make, lambda _: self.output)
        self.addCleanup(turns.close)
        return turns

    def speak(self, turns, text):
        turns.commit(text, turns.begin())
        turns.job[0].result(timeout=5)
        turns.poll()
        turns.poll()

    def interrupt_while_thinking(self, followup):
        entered, release = Event(), Event()
        requests = []
        def delayed(messages):
            requests.append(messages)
            if len(requests) == 1:
                entered.set()
                if not release.wait(5):
                    raise TimeoutError("No cancellation")
                return "Discard this"
            return "Latest"
        turns = self.pipeline(delayed)
        turns.commit("What is the sum of 15 plus 5?", turns.begin())
        try:
            self.assertTrue(entered.wait(5))
            self.assertEqual(self.sql("SELECT status FROM turns"), [("pending",)])
            turns.commit(followup, turns.begin())
        finally:
            release.set()
        turns.job[0].result(timeout=5)
        turns.poll()
        turns.poll()
        self.assertEqual(self.spoken, ["Latest"])
        self.assertIn("What is the sum of 15 plus 5?", str(requests[1]))
        self.assertNotIn("Discard this", str(requests[1]))
        self.assertEqual(requests[1][-1]["content"], followup)
        self.assertNotIn(b"Discard this", self.path.read_bytes())
        return turns

    def test_missing_question_after_interruption_is_retained(self):
        turns = self.interrupt_while_thinking("What is the answer for my question?")
        self.speak(turns, "What was my first question?")
        self.assertIn("15 plus 5", self.spoken[-1])
        self.assertEqual(self.sql("SELECT number,status FROM turns ORDER BY number"),
                         [(1, "interrupted"), (2, "completed"), (3, "completed")])

    def test_explicit_revision_counts_once_and_restarts_with_subject(self):
        turns = self.interrupt_while_thinking("Actually, give just the number.")
        self.speak(turns, "How many questions have I asked you?")
        self.assertIn("1 earlier request ", self.spoken[-1])
        self.assertEqual(self.sql("SELECT number,revision,status FROM turns ORDER BY number,revision"),
                         [(1, 1, "superseded"), (1, 2, "completed"), (2, 1, "completed")])
        fresh = self.store.resume(1)
        self.assertEqual(len(fresh.turns), 2)
        self.assertEqual(fresh.turns[0].prior_questions, ("What is the sum of 15 plus 5?",))

    def test_active_speech_interruption_preserves_text_but_marks_delivery(self):
        stream = Mock(active=True)
        turns = self.pipeline(lambda _: "Long answer", stream=stream)
        self.speak(turns, "Original?")
        self.assertEqual(self.sql("SELECT status FROM turns"), [("speaking",)])
        turns.begin()
        stream.abort.assert_called_once()
        self.assertEqual(self.sql("SELECT status,answer FROM turns"), [("interrupted", "Long answer")])
        self.assertNotIn("Long answer", str(turns.session.history))
        self.speak(turns, "What was my first question?")
        self.assertIn("Original?", self.spoken[-1])

    def test_empty_audio_and_consent_do_not_increment_count(self):
        turns = self.pipeline(Mock(side_effect=AssertionError))
        for text in ("", "Take a screenshot.", "No.", "How many questions have I asked you?"):
            self.speak(turns, text)
        self.assertIn("1 earlier request ", self.spoken[-1])
        self.assertEqual(self.sql("SELECT status FROM turns ORDER BY number"), [("declined",), ("completed",)])

    def test_spoken_history_shows_text_and_speaks_only_a_receipt(self):
        turns = self.pipeline(lambda _: "OK")
        self.speak(turns, "My project is Cedar.")
        self.speak(turns, "What is this project named?")
        self.assertIn("Cedar", self.spoken[-1])
        self.speak(turns, "Use slash history and show me whatever it tells you")
        self.assertIn("2 earlier requests", self.spoken[-1])
        self.assertNotIn("Cedar", self.spoken[-1])

    def test_synthesis_failure_can_be_recalled(self):
        turns = self.pipeline(lambda _: "Reply", synth=Mock(side_effect=ValueError("synthesis unavailable")))
        turns.commit("Remember the first question?", turns.begin())
        with self.assertRaises(ValueError):
            turns.job[0].result(timeout=5)
        turns.poll()
        self.assertEqual(self.sql("SELECT status FROM turns"), [("failed",)])
        self.assertIn("Remember the first question?", turns.session.turn("What was my first question?"))
