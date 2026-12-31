"""Repeatable Day 2 checks using generated speech and the normal controller."""

import sys
import unittest

from audio_turns import BLOCK, RATE, Detector, Endpoint, VoiceTurns, recognize
from conversation import Conversation
from diagnostics import Trace
from setup_check import load_transcriber, make_speech
from speech_probe import _pcm


class Sink:
    active = False

    def close(self):
        pass


def generated_speech():
    model = load_transcriber("small")
    cases = [
        ("What is my project name?", "Lotus"),
        ("Um, what, what is my project name?", "Lotus"),
        ("What was my first question?", "My project is Lotus"),
        ("Okay, uh, what was my first question?", "My project is Lotus"),
        ("What do you see?", "screen or"),
        ("What, um, what do you see?", "screen or"),
    ]
    failures = []
    for sample, expected in cases:
        def unexpected(*args):
            raise AssertionError("Unexpected capture or tool")
        session = Conversation(lambda _: "Unknown", unexpected, search=unexpected)
        session.turn("My project is Lotus.")
        records = []
        spoken = []
        def synth(text):
            spoken.append(text)
            return make_speech(text)

        player = VoiceTurns(session, Trace(records.append), lambda data, emit: recognize(model, data, emit),
                            synth, lambda _: Sink())
        endpoint = Endpoint(player.begin, player.commit)
        vad = Detector()
        data = bytes(RATE) + _pcm(sample) + bytes(RATE*4)
        data += bytes(-len(data) % (2*BLOCK))
        try:
            for offset in range(0, len(data), 2*BLOCK):
                block = data[offset:offset + 2*BLOCK]
                endpoint.feed(block, vad(block))
            if player.job:
                player.job[0].result(timeout=45)
                player.poll()
                player.poll()
            heard = [e["text"] for e in records if e["event"] == "transcript.final"]
            audio = [e["commit_to_audio_ms"] for e in records if e["event"] == "playback.start"]
            control = Conversation(lambda _: "Unknown", unexpected, search=unexpected)
            control.turn("My project is Lotus.")
            typed = control.turn(sample)
            passed = len(heard) == len(audio) == 1 and spoken == [typed] and expected in typed
            print(f"{sample} -> {heard} -> {spoken} | simulated playback {audio} ms", flush=True)
            if not passed:
                failures.append(sample)
        finally:
            player.close()
    print(f"{len(cases)-len(failures)}/{len(cases)} generated samples matched typed controls.")
    return int(bool(failures))


if __name__ == "__main__":
    if sys.argv[1:] == ["--speech"]:
        sys.exit(generated_speech())
    unittest.main(module="test_day2", verbosity=2)
