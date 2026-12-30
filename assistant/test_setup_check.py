import io
import json
import os
import unittest
from unittest.mock import MagicMock, Mock, call, patch
import wave

from setup_check import (CaptureSession, answer_with_sources, compare_microphone_models,
                         fixture_results, google_search, mic_clip, search_items)


class MicrophoneTests(unittest.TestCase):
    @patch("setup_check.play_speech")
    @patch("setup_check.time.sleep")
    @patch("sounddevice.RawInputStream")
    @patch("sounddevice.query_devices", return_value={"default_samplerate": 16000})
    def test_clip_keeps_speech_from_before_the_cue_finishes(self, devices, input_stream, sleep, play):
        stream = MagicMock()
        status = Mock(input_overflow=False)

        def send(sample):
            callback = input_stream.call_args.kwargs["callback"]
            callback(sample, 1, None, status)

        input_stream.return_value = stream
        stream.__enter__.side_effect = lambda: send(b"\x01\x00")

        def wait(seconds):
            if seconds == 0.25:
                send(b"\x02\x00")
            if seconds == 4:
                send(b"\x04\x00")

        sleep.side_effect = wait
        play.side_effect = lambda _cue: send(b"\x03\x00")

        with wave.open(io.BytesIO(mic_clip()), "rb") as clip:
            self.assertEqual(clip.readframes(clip.getnframes()), b"\x02\x00\x03\x00\x04\x00")

    @patch("setup_check.play_speech")
    @patch("setup_check.make_speech")
    @patch("setup_check.transcribe", side_effect=["base result", "small result"])
    @patch("setup_check.mic_clip", return_value=b"same audio")
    @patch("setup_check.load_transcriber", side_effect=["base model", "small model"])
    def test_comparison_records_once_and_uses_the_same_settings(self, load, record, transcribe, speak, play):
        compare_microphone_models("en")
        self.assertEqual(load.call_args_list, [call("base"), call("small")])
        record.assert_called_once_with()
        self.assertEqual(transcribe.call_args_list, [
            call("base model", b"same audio", language="en", beam_size=5),
            call("small model", b"same audio", language="en", beam_size=5),
        ])


class CapturePermissionTests(unittest.TestCase):
    def test_no_capture_on_denial_or_ambiguous_answer(self):
        session = CaptureSession()
        ask = Mock(side_effect=["no", "yes or no", ""])
        capture = Mock()
        for _ in range(3):
            self.assertIsNone(session.observe("camera", ask, capture))
        capture.assert_not_called()

    def test_grants_are_independent_and_reused_only_for_the_current_session(self):
        session = CaptureSession()
        ask = Mock(side_effect=["Yes.", "No.", "Yes, please!"])
        capture = Mock(side_effect=["frame one", "frame two", "screen one"])
        self.assertEqual(session.observe("camera", ask, capture), "frame one")
        self.assertEqual(session.observe("camera", ask, capture), "frame two")
        self.assertIsNone(session.observe("screen", ask, capture))
        self.assertEqual(session.observe("screen", ask, capture), "screen one")
        self.assertEqual([item.args[0] for item in ask.call_args_list], ["camera", "screen", "screen"])
        session.end()
        with self.assertRaises(ValueError):
            session.observe("camera", ask, capture)
        new_ask = Mock(return_value="No.")
        self.assertIsNone(CaptureSession().observe("camera", new_ask, capture))
        new_ask.assert_called_once_with("camera")
        self.assertEqual(capture.call_count, 3)

    def test_device_failure_keeps_the_original_grant(self):
        session = CaptureSession()
        ask = Mock(return_value="yes")
        capture = Mock(side_effect=[RuntimeError("unavailable"), "next frame"])
        with self.assertRaisesRegex(RuntimeError, "unavailable"):
            session.observe("screen", ask, capture)
        self.assertEqual(session.observe("screen", ask, capture), "next frame")
        ask.assert_called_once_with("screen")


class SearchAndAnswerTests(unittest.TestCase):
    def test_google_web_and_image_metadata(self):
        results, images = fixture_results()
        self.assertEqual(results[0]["url"], "https://example.com/copper")
        self.assertEqual(images[0]["url"], "https://example.com/metals")
        self.assertEqual(images[0]["thumbnail"], "https://example.com/metals.jpg")

    def test_invalid_source_and_thumbnail_urls_are_rejected(self):
        self.assertEqual(search_items({"organic_results": [{"title": "Local file", "link": "file:///test"}]}), [])
        images = {"images_results": [{"title": "Image", "link": "https://example.com", "thumbnail": "data:image/png;base64,eA=="}]}
        self.assertEqual(search_items(images, images=True), [])

    @patch("setup_check.request_json")
    def test_missing_search_key_blocks_the_request(self, request):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "SERPAPI_API_KEY"):
                google_search("copper")
        request.assert_not_called()

    @patch("setup_check.ollama_chat")
    def test_answer_preserves_sources_table_and_images(self, chat):
        results, images = fixture_results()
        table = {"columns": ["Metal", "Density"], "rows": [["Copper", "8.96 g/cm³"], ["Aluminum", "2.70 g/cm³"]]}
        chat.return_value = json.dumps({"spoken_answer": "Copper is denser.", "source_ids": [1, 2], "table": table})
        answer = answer_with_sources(11436, "local", "Compare densities", results, images)
        self.assertEqual(answer["spoken_answer"], "Copper is denser.")
        self.assertEqual(answer["source_ids"], [1, 2])
        self.assertEqual(answer["table"], table)
        self.assertEqual(answer["images"], images)
        self.assertEqual(answer["search_results"][1]["url"], "https://example.com/aluminum")

    @patch("setup_check.ollama_chat")
    def test_out_of_range_sources_and_malformed_tables_are_rejected(self, chat):
        results, images = fixture_results()
        chat.return_value = json.dumps({"spoken_answer": "Copper.", "source_ids": [3], "table": None})
        with self.assertRaisesRegex(RuntimeError, "invalid source"):
            answer_with_sources(11436, "local", "Compare densities", results, images)
        chat.return_value = json.dumps({"spoken_answer": "Copper.", "source_ids": [1],
                                        "table": {"columns": ["Metal"], "rows": [["Copper", "Aluminum"]]}})
        with self.assertRaisesRegex(RuntimeError, "invalid table"):
            answer_with_sources(11436, "local", "Compare densities", results, images)
