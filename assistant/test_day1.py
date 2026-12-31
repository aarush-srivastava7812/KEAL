"""Day 1 regression tests. No devices, network providers or Ollama required."""

from contextlib import redirect_stdout
from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
from threading import Event
import unittest
from unittest.mock import Mock, patch

from audio_turns import BLOCK, PAUSE, Detector, Endpoint, MicBuffer, Preview, VoiceTurns
from conversation import Conversation, SYSTEM, typed_turn
import day1
from diagnostics import Trace, _LiveStream, display, safe_text, tracing, watch
from preflight import _server, preflight
from replay import CASES, CONTROL, fake_model, no_capture, replay, scripted
from setup_check import ROOT, ollama_chat
from voice_turn import listener_owner, local_model_server


class ReplayTests(unittest.TestCase):
    def test_same_ordered_decisions_and_all_faults(self):
        report = replay(delay_ms=5)
        self.assertEqual(report["failures"], [])
        self.assertEqual(report["runs"], 2)
        self.assertEqual(report["lost_samples"], 1536)
        self.assertEqual(report["ordered_decisions"][-2:], ["request_permission", "deny"])

    def test_real_prompt_and_transcript_order(self):
        records = []
        scripted(Trace(records.append))
        for i, text in enumerate(CASES + CONTROL, 1):
            events = [r for r in records if r["turn"] == i]
            names = [e["event"] for e in events]
            self.assertLess(names.index("transcript.final"), names.index("interpretation"))
            self.assertLess(names.index("interpretation"), names.index("tool.decision"))
            self.assertLess(names.index("tool.decision"), names.index("turn.answer"))
            self.assertEqual(events[names.index("interpretation")]["heard"], text)
            if i == 7:
                messages = events[names.index("model.input")]["messages"]
                self.assertTrue(messages[0]["content"].startswith(SYSTEM["content"]))
                self.assertIn("opencode.ai", messages[0]["content"])
                self.assertEqual(messages[-1], dict(role="user", content=text))
            if i == 9:
                self.assertIn("OpenCode", events[names.index("tool.decision")]["query"])

    def test_d2_embedded_screenshot_should_request_screen(self):
        session = Conversation(lambda m: "fixture", no_capture)
        session.turn(CASES[2])
        self.assertEqual(session.pending, ("screen", CASES[2]))

    def test_d2_confirmed_search_should_reach_search(self):
        records = []
        scripted(Trace(records.append))
        self.assertIn("search", [e["action"] for e in records
                                if e["turn"] == 9 and e["event"] == "tool.decision"])

    def test_fresh_session_discards_user_context_and_permissions(self):
        first = Conversation(lambda m: "answer", no_capture)
        first.turn("private subject")
        first.turn("Take a screenshot.")
        second = Conversation(lambda m: "answer", no_capture)
        self.assertFalse(second.pending or second.history or second.grants or second.image)
        self.assertNotEqual(Trace().session, Trace().session)

    def test_fixture_only_and_summary_do_not_use_devices_or_services(self):
        with tempfile.TemporaryDirectory() as directory, patch("day1.ROOT", Path(directory)), \
                patch("day1.preflight", side_effect=AssertionError), \
                patch("setup_check.request_json", side_effect=AssertionError), \
                patch("subprocess.Popen", side_effect=AssertionError), \
                patch.dict(sys.modules, {"sounddevice": None, "mss": None, "cv2": None}), \
                redirect_stdout(io.StringIO()):
            self.assertEqual(day1.main(["check", "--fixture-only", "--delay-ms", "0"]), 0)
            self.assertFalse(list(Path(directory).iterdir()))
            self.assertEqual(day1.main(["check", "--fixture-only", "--report", "--delay-ms", "0"]), 0)
            report, = (Path(directory) / "reports").glob("*.json")
            body = report.read_text()
            self.assertNotIn("messages", body)
            self.assertNotIn(CASES[2], body)
            self.assertTrue(json.loads(body)["replay"]["checks"]["late_reply_discarded"])


class SharedTraceTests(unittest.TestCase):
    def test_two_processes_identical_events_and_clean_shutdown(self):
        # Keep the test reader isolated from any real active session.
        with tempfile.TemporaryDirectory() as root:
            env = dict(os.environ, TMP=root, TEMP=root, TMPDIR=root, PYTHONUTF8="1")
            reader = [sys.executable, "-u", "day1.py", "watch", "--timeout", "10"]
            with subprocess.Popen(reader, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  encoding="utf-8") as watcher:
                try:
                    self.assertIn("Waiting", watcher.stdout.readline())
                    result = subprocess.run([sys.executable, "day1.py", "replay", "--trace", "--delay-ms", "15"],
                                            cwd=ROOT, env=env, capture_output=True, timeout=15, encoding="utf-8")
                    output, errors = watcher.communicate(timeout=15)
                finally:
                    if watcher.poll() is None:
                        watcher.kill()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(watcher.returncode, 0, errors)
            self.assertEqual([l for l in result.stdout.splitlines() if "ms " in l], output.splitlines())
            self.assertIn("T13.R1 result.discarded", output)
            self.assertIn("T13.R2 playback.start", output)
            self.assertNotIn("T13.R1 playback.start", output)
            self.assertIn("session.stop", output.splitlines()[-1])
            self.assertFalse(list(Path(root).glob("keal-watch-*")))

    def test_no_media_secrets_or_reasoning_in_either_display(self):
        records, primary, secondary = [], io.StringIO(), []
        connected = Event()

        def read(line):
            secondary.append(line)
            connected.set()

        with tempfile.TemporaryDirectory() as root, patch.object(tempfile, "tempdir", root), \
                patch.dict(os.environ, SERPAPI_API_KEY="sample-value-never-display"), \
                ThreadPoolExecutor(max_workers=1) as worker, redirect_stdout(primary):
            with tracing(True, "test", records.append) as trace:
                reader = worker.submit(watch, 5, read)
                self.assertTrue(connected.wait(3))
                trace.turn(1)("model.input", messages=[{
                    "content": "hello sample-value-never-display, api_key=badValue&foo=2 "
                               "Authorization: Bearer hiddenvalue <think>private</think> "
                               "data:image/png;base64,hiddenbytes",
                    "images": ["imageData"], "audio": b"wave", "thinking": "secretthought",
                    "password": "passwordText", "pcm": [123], "reasoning": "private steps",
                }])
            reader.result(timeout=5)
        self.assertEqual(primary.getvalue().splitlines(), secondary)
        self.assertEqual(primary.getvalue().splitlines(), [display(r) for r in records])
        for sensitive in ("sample-value", "badValue", "hiddenvalue", "private", "hiddenbytes", "imageData",
                          "wave", "secretthought", "passwordText", "123]"):
            self.assertNotIn(sensitive, primary.getvalue())
        self.assertIn("hello", primary.getvalue())
        self.assertNotIn("hidden", safe_text("hello <think>hidden"))
        self.assertNotIn("payload", safe_text("https://user:payload@host.com"))
        self.assertNotIn("secret456", safe_text("my API key is secret456"))

    def test_late_reader_cannot_replay_another_conversation(self):
        seen = []
        attached = Event()

        def read(line):
            seen.append(line)
            attached.set()

        with tempfile.TemporaryDirectory() as root, patch.object(tempfile, "tempdir", root), \
                ThreadPoolExecutor(max_workers=1) as worker, redirect_stdout(io.StringIO()):
            with tracing(True, "text") as trace:
                trace.emit("conversation.active", opening_id="first")
                trace.emit("model.input", text="Cedar")
                trace.emit("conversation.active", opening_id="second")
                trace.emit("model.input", text="Lotus")
                reader = worker.submit(watch, 5, read)
                self.assertTrue(attached.wait(3))
            reader.result(timeout=5)
        self.assertNotIn("Cedar", str(seen))
        self.assertIn("second", seen[0])
        self.assertIn("Lotus", str(seen))
        self.assertIn("session.stop", seen[-1])

    def test_ticket_required_and_only_loopback(self):
        stream = _LiveStream()
        with stream.serve():
            self.assertEqual(stream.server_address[0], "127.0.0.1")
            stream.publish("private")
            with socket.create_connection(stream.server_address, timeout=3) as sock:
                sock.sendall(b"wrong\n")
                self.assertEqual(sock.recv(100), b"")

    def test_disabled_never_creates_stream(self):
        with patch("diagnostics._LiveStream", side_effect=AssertionError), redirect_stdout(io.StringIO()) as out:
            with tracing(False, "text") as trace:
                typed_turn(Conversation(fake_model, no_capture, model="test"), "Hello", trace.turn(1))
            self.assertFalse(out.getvalue())


class VoiceTests(unittest.TestCase):
    def test_silence_does_not_start_a_turn(self):
        begin = Mock(side_effect=AssertionError)
        endpoint = Endpoint(begin, Mock())
        detector = Detector()
        silence = bytes(BLOCK * 2)
        for _ in range(630):
            endpoint.feed(silence, detector(silence))
        begin.assert_not_called()

    def test_twenty_seconds_no_forced_split_and_stop_never_submits(self):
        records = []
        commit = Mock()
        endpoint = Endpoint(lambda: Trace(records.append).turn(1), commit)
        for _ in range(220):
            endpoint.feed(bytes(BLOCK * 2), 0.99)
        endpoint.finish("session_stop")
        commit.assert_not_called()
        self.assertEqual(records[-1]["event"], "turn.cancel")
        self.assertEqual(records[-1]["reason"], "session_stop")

    def test_queue_counts_real_loss_and_reports_hardware_overflow_separately(self):
        records = []
        emit = Trace(records.append).turn(1)
        mic = MicBuffer(1)
        mic.receive(b"first", 5, None, None)
        mic.receive(b"second", 9, None, Mock(input_overflow=True))
        mic.report(emit)
        mic.report(emit, periodic=True)
        self.assertEqual([r["event"] for r in records], ["mic.loss", "mic.queue"])
        self.assertEqual(records[0]["device_overflows"], 1)
        self.assertEqual(records[0]["dropped_samples"], 9)
        self.assertEqual(mic.queue.get(), b"first")

    def test_pause_reproduces_split_and_current_preserves_lead_in(self):
        for legacy, count in ((True, 2), (False, 1)):
            chunks = []
            records = []
            trace = Trace(records.append)
            endpoint = Endpoint(lambda: trace.turn(len(chunks) + 1),
                                lambda data, emit: chunks.append(data), legacy=legacy)
            sequence = [0] * 4 + [1] * 9 + [0] * 14 + [1] * 6 + [0] * PAUSE
            for probability in sequence:
                endpoint.feed(bytes([probability, 0]) * BLOCK, probability)
            self.assertEqual(len(chunks), count)
            if not legacy:
                self.assertTrue(chunks[0].startswith(bytes(4 * 2 * BLOCK)))
                self.assertEqual(len(chunks[0]), len(sequence) * BLOCK * 2)
                self.assertIn("speech.resume", [r["event"] for r in records])

    def test_preview_cannot_submit_or_leak_into_later_turn(self):
        records = []
        trace = Trace(records.append)
        endpoint = Endpoint(lambda: trace.turn(1), lambda *_: None)
        preview = Preview(Mock())
        try:
            with patch("audio_turns.transcribe", return_value="possible question"):
                for _ in range(20):
                    endpoint.feed(bytes(2 * BLOCK), 1)
                preview.poll(endpoint)
                preview.job[0].result(timeout=3)
                endpoint.feed(bytes(2 * BLOCK), 1)
                preview.poll(endpoint)
                self.assertEqual(records[-1]["text"], "possible question")
                for _ in range(31):
                    endpoint.feed(bytes(2 * BLOCK), 1)
                preview.poll(endpoint)
                preview.job[0].result(timeout=3)
                endpoint.finish("test")
                preview.poll(endpoint)
                self.assertEqual(sum(r["event"] == "transcript.partial" for r in records), 1)
                self.assertNotIn("tool.decision", [r["event"] for r in records])
        finally:
            preview.close()

    def test_interrupt_active_audio_and_fail_empty_transcript_safely(self):
        records = []
        output = Mock(active=True)
        turns = VoiceTurns(Conversation(lambda m: "answer", no_capture), Trace(records.append),
                           Mock(side_effect=["a question", ""]), lambda text: b"fixture", lambda _: output)
        try:
            for _ in range(2):
                emit = turns.begin()
                turns.commit(b"audio", emit)
                turns.job[0].result(timeout=3)
                turns.poll()
            output.abort.assert_called_once()
            output.close.assert_called_once()
            self.assertIn("playback.cancel", [r["event"] for r in records])
            self.assertEqual(sum(r["event"] == "tts.ready" for r in records), 1)
        finally:
            turns.close()


class RuntimeTests(unittest.TestCase):
    def test_first_content_ignores_reasoning_and_empty_chunks(self):
        lines = [{"message": {"thinking": "private"}}, {"message": {"content": "42"}},
                 {"message": {"content": "."}, "done": True}]
        with patch("setup_check.build_opener") as opener:
            opener.return_value.open.return_value = io.BytesIO(b"".join(json.dumps(x).encode() + b"\n" for x in lines))
            callback = Mock()
            self.assertEqual(ollama_chat(1, "fixture", [], first_token=callback), "42.")
            callback.assert_called_once()
            opener.return_value.open.return_value = io.BytesIO(b'{"message":{"content":"incomplete"}}\n')
            with self.assertRaisesRegex(RuntimeError, "stopped"):
                ollama_chat(1, "fixture", [], first_token=callback)

    def test_unknown_port_is_never_contacted(self):
        with patch("subprocess.check_output", side_effect=[
                b" TCP  127.0.0.1:11436    0.0.0.0:0    LISTENING    72\n", b'"other.exe","72"']):
            self.assertEqual(listener_owner(11436), (72, "other"))
        with patch("voice_turn.listener_owner", return_value=(72, "other")), \
                patch("voice_turn.request_json", side_effect=AssertionError):
            with self.assertRaisesRegex(RuntimeError, "occupied"):
                with local_model_server(11436):
                    self.fail()
        with patch("preflight.listener_owner", return_value=(72, "other")):
            self.assertFalse(_server(11436)["ready"])

    def test_preflight_degraded_and_exit_code(self):
        with patch("preflight._devices", return_value={"input": {"supported": False}}), \
                patch("preflight._gpu", return_value={"status": "unavailable"}), \
                patch("preflight._models", return_value={"small": False}), \
                patch("preflight._server", side_effect=RuntimeError("no service")), \
                patch.dict(os.environ, SERPAPI_API_KEY="dummy-never-export"):
            result = preflight()
        self.assertCountEqual(result["failures"], ["models", "devices", "ollama"])
        self.assertNotIn("dummy-never-export", json.dumps(result))
        with patch("day1.preflight", return_value=result), redirect_stdout(io.StringIO()), \
                patch("sys.stderr", new=io.StringIO()):
            self.assertEqual(day1.main(["preflight"]), 1)
