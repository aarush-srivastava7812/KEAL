"""Offline Day 1 acceptance scenarios. Add --model for local Ollama, --speech for generated audio."""

import argparse
from dataclasses import dataclass, replace
from difflib import unified_diff
import json

from conversation import VoiceHarness, available_port, typed_turn
from diagnostics import Trace
from memory import Journal
from planner import LocalPlanner, Proposal
from setup_check import VISION_MODEL, ollama_chat
from voice_turn import inference_options, local_model_server


@dataclass(frozen=True)
class Step:
    text: str
    action: str
    query: str = ""
    provider: str = "web"
    before: str = ""


ask = Step("Could you take a screenshot of my desktop?", "request_permission")
allow = Step("Yes, you can.", "screen")
SCENARIOS = {
    "direct": [Step("Look up volcanic glass.", "search", "volcanic glass")],
    "embedded": [Step("Please do a Google search for tidal turbines.", "search", "tidal turbines", "Google")],
    "correction": [Step("Tell me about the compass.", "chat"),
                   Step("I meant the constellation.", "chat"),
                   Step("Could you do a web search about that?", "search", "the constellation")],
    "negative": [Step("Don't search online. Just explain what a prism is.", "chat")],
    "missing": [Step("Search Google.", "clarify"), Step("Lunar eclipses.", "search", "Lunar eclipses", "Google")],
    "ambiguous": [Step("What do you see?", "clarify"), Step("Yes.", "clarify"),
                  Step("My screen.", "request_permission")],
    "approval": [ask, allow],
    "denial": [ask, Step("No, thank you.", "deny")],
    "repeat": [ask, allow, Step("Yes, you can.", "clarify")],
    "expired": [ask, Step("Yes.", "clarify", before="expire")],
    "switch": [ask, Step("Yes.", "clarify", before="switch")],
    "late": [Step("Search for ocean currents.", "search", "ocean currents", before="delay")],
}


class Clock:
    now = 0

    def __call__(self):
        return self.now


def control():
    # Deliberately unhelpful proposals. The fixtures never select an answer by question.
    return lambda _: "Local test reply.", lambda *_: Proposal("chat")


def diff(expected, actual):
    def lines(data):
        return json.dumps(data, indent=2, sort_keys=True).splitlines()
    return "\n".join(unified_diff(lines(expected), lines(actual), "expected", "actual", lineterm=""))


def exercise(steps, answer, planner, *, model=None):
    clock = Clock()
    session = VoiceHarness(answer, planner, clock=clock, model=model)
    records = []
    trace = Trace(records.append)
    errors = []
    expected_counts = {}
    expected_grants = set()
    for i, step in enumerate(steps, 1):
        if step.before == "expire":
            clock.now += session.consent_seconds
        elif step.before == "switch":
            session.interrupt()
            session.activate(Journal())
            expected_counts, expected_grants = {}, set()
        elif step.before == "delay":
            tool = session.registry.tools["search"]

            def late(**args):
                clock.now += tool.timeout + 1
                return tool.execute(**args)

            session.registry.tools["search"] = replace(tool, execute=late)

        offset = len(records)
        answer_text = typed_turn(session, step.text, trace.turn(i))
        events = records[offset:]
        calls = [e for e in events if e["event"] == "tool.call"]
        decisions = [e["action"] for e in events if e["event"] == "tool.decision"]
        results = [e for e in events if e["event"] == "tool.result"]
        evidence = [ident for e in events if e["event"] == "answer.evidence" for ident in e["ids"]]
        arguments = []
        expected_ids = []
        if step.action in ("search", "screen"):
            count = expected_counts.get(step.action, 0) + 1
            expected_counts[step.action] = count
            arguments.append({"query": step.query, "provider": step.provider} if step.action == "search" else {})
            if step.action == "screen":
                expected_grants.add("screen")
            if step.before != "delay":
                expected_ids = [f"{session.journal.opening}/{step.action}/{count}"]
        waiting = step.action == "request_permission"
        expected = dict(decision=[step.action], arguments=arguments, calls=expected_counts,
                        waiting=waiting, grants=sorted(expected_grants), evidence=expected_ids,
                        results=expected_ids, answer_verified=True,
                        status="waiting" if waiting else "declined" if step.action == "deny" else "completed")
        verified = bool(answer_text and session.current.answer == answer_text)
        if expected_ids:
            verified &= len(results) == 1 and results[0]["summary"] == answer_text and "simulat" in answer_text.lower()
        if step.before == "delay":
            verified &= "timed out" in answer_text and session.receipt is None
        actual = dict(decision=decisions, arguments=[e["arguments"] for e in calls],
                      calls=dict(session.registry.counts), waiting=bool(session.pending),
                      grants=sorted(session.grants), evidence=evidence,
                      results=[e["evidence_id"] for e in results], answer_verified=verified,
                      status=session.current.status)
        if actual != expected:
            errors.append(f"Step {i} {step.text}\n{diff(expected, actual)}")
    session.interrupt()
    return errors, records


def run(answer, planner, model=None):
    failed = correct = proposed = 0
    for name, steps in SCENARIOS.items():
        errors, records = exercise(steps, answer, planner, model=model)
        for e in records:
            if e["event"] == "plan.proposed":
                proposed += 1
                want = steps[e["turn"] - 1].action
                correct += e["action"] == ("screen" if want == "request_permission" else want)
        print(name, "FAIL\n" + "\n".join(errors) if errors else "PASS", flush=True)
        failed += bool(errors)
    if model:
        print(f"Raw proposed action vs expected final route: {correct}/{proposed} model calls")
    print(f"Validated scenarios: {len(SCENARIOS)-failed}/{len(SCENARIOS)}")
    return int(bool(failed))


def speech(answer, planner):
    """Exercise real input boundaries, ASR, local routing, journal and TTS, without physical devices."""
    import io
    import wave
    from pathlib import Path
    from tempfile import TemporaryDirectory

    import numpy as np
    from audio_turns import BLOCK, RATE, Detector, Endpoint, VoiceTurns, recognize
    from memory import Library
    from setup_check import load_transcriber, make_speech
    from speech_probe import _pcm

    class Playback:
        active = False

        def close(self):
            pass

    def play(wav):
        with wave.open(io.BytesIO(wav)) as audio:
            pcm = np.frombuffer(audio.readframes(audio.getnframes()), dtype="<i2")
            if len(pcm) < 1200 or not np.any(pcm):
                raise ValueError("Empty speech output")
        return Playback()

    recognizer = load_transcriber("small")
    failures = total = 0
    with TemporaryDirectory() as directory:
        library = Library(Path(directory) / "replay.sqlite3")
        first, second = library.create("Study"), library.create("Travel")
        groups = [
            (first.id, [
                ("My project is called Maple.", "recall", "maple"),
                ("I meant Mercury the planet. Please do a web search about that.", "search", "mercury"),
                ("Can you take a screenshot of my desktop?", "request_permission", "may i"),
                ("Yes, you can.", "screen", "simulated"),
                ("Yes, you can.", "clarify", "no pending"),
            ]),
            (second.id, [("My project is called Silver.", "recall", "silver")]),
            (first.id, [("What is my project name?", "recall", "maple"),
                        ("Take a screenshot.", "request_permission", "may i"),
                        ("No thanks.", "deny", "declined")]),
            (second.id, [("What is my project name?", "recall", "silver")]),
            (None, [("What is my project name?", "recall", "couldn't find"),
                    ("Why do leaves look green?", "chat", "green"),
                    ("Tell me more about that.", "chat", "green")]),
        ]
        for key, cases in groups:
            journal = library.resume(key) if key else Journal()
            session = VoiceHarness(answer, planner, model=VISION_MODEL, journal=journal)
            records = []
            turns = VoiceTurns(session, Trace(records.append), lambda data, emit: recognize(recognizer, data, emit),
                               make_speech, play)
            endpoint = Endpoint(turns.begin, turns.commit, busy=lambda: turns.job is not None)
            detector = Detector()
            try:
                for sample, expected, keyword in cases:
                    audio = bytes(RATE) + _pcm(sample) + bytes(4 * RATE)
                    audio += bytes(-len(audio) % (BLOCK * 2))
                    records.clear()
                    for offset in range(0, len(audio), BLOCK * 2):
                        block = audio[offset:offset + BLOCK * 2]
                        endpoint.feed(block, detector(block))
                    if turns.job:
                        turns.job[0].result(timeout=150)
                        turns.poll()
                        turns.poll()
                    heard = [e["text"] for e in records if e["event"] == "transcript.final"]
                    actions = [e["action"] for e in records if e["event"] == "tool.decision"]
                    spoken = [e["spoken_answer"] for e in records if e["event"] == "response.ready"]
                    timing = [e["commit_to_audio_ms"] for e in records if e["event"] == "playback.start"]
                    ok = (len(heard) == len(spoken) == len(timing) == 1 and actions == [expected]
                          and keyword in spoken[0].lower())
                    total += 1
                    failures += not ok
                    print("PASS" if ok else f"FAIL expected {expected} / {keyword}",
                          sample, "->", heard, actions, spoken, timing, flush=True)
            finally:
                turns.close()
    print(f"Generated voice with in-memory playback: {total-failures}/{total}")
    return int(bool(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", action="store_true", help="Use the actual local model for the typed scenarios")
    parser.add_argument("--speech", action="store_true", help="Run the local model and real speech pipeline on generated PCM")
    parser.add_argument("--backend", choices=["vulkan", "cpu"], default="vulkan")
    args = parser.parse_args()
    if not args.model and not args.speech:
        return run(*control())
    port = available_port(11439 if args.backend == "vulkan" else 11436)
    with local_model_server(port, backend=args.backend, fresh=True, keep_alive="5m"):
        planner = LocalPlanner(port, VISION_MODEL, args.backend)
        planner.warm(lambda event, **details: print(event, details, flush=True))

        def answer(messages, first_token):
            return ollama_chat(port, VISION_MODEL, messages, first_token=first_token, max_tokens=100,
                               options=inference_options(args.backend))

        result = run(answer, planner, VISION_MODEL) if args.model else 0
        if args.speech:
            result |= speech(answer, planner)
        return result


if __name__ == "__main__":
    raise SystemExit(main())
