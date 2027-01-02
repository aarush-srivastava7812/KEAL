"""Real public web and generated-voice probes. No user recordings, devices or paid calls."""
import argparse
import re
from time import monotonic

from audio_turns import BLOCK, RATE, Detector, Endpoint, VoiceTurns, recognize
from conversation import VoiceHarness, available_port, typed_turn
from diagnostics import Trace
from memory import Journal
from planner import LocalPlanner
from research import Research
from setup_check import VISION_MODEL, answer_with_sources, load_transcriber, make_speech, ollama_chat
from speech_probe import _pcm
from voice_turn import inference_options, local_model_server


# Oracles only. Do not pass expected words to a planner, provider or summarizer.
LIVE = (
    ("Search for Ada Lovelace.", r"mathematic|comput|program|analytical"),
    ("Look up photosynthesis.", r"light|energy|photoautotroph"),
    ("Search for the Pacific Ocean.", r"largest|deepest|earth|oceanic|oceans"),
    ("Search the web for OpenCode coding tool.", r"coding|software"),
    ("Please search online for Saturn planet.", r"planet|rings|solar system"),
    ("Can you look up the Eiffel Tower?", r"tower|paris|france"),
    ("Please search for Codex in AI.", r"coding|software|program|code generation"),
    ("Compare the density of iron and copper.", r"Copper is about 1\.14 times"),
    ("Which is denser, gold or silver?", r"Gold is about"),
    ("Find a picture of an otter.", r"image link"),
)


def session(port, model, backend):
    options = inference_options(backend)

    def answer(messages, first_token):
        return ollama_chat(port, model, messages, first_token=first_token, max_tokens=100, options=options)

    def summarize(query, sources, images, emit):
        text = (f"Topic: {query}. Select one short sentence copied exactly from the best source. "
                "Only cite that source. Do not add facts or generate a table.")
        return answer_with_sources(port, model, text, sources, images, emit=emit, options=options)

    planner = LocalPlanner(port, model, backend)
    planner.warm(lambda event, **data: print(event, data, flush=True))
    return VoiceHarness(answer, planner, model=model, research=Research(summarize=summarize))


def live(c):
    errors = []
    for i, (question, check) in enumerate(LIVE, 1):
        c.activate(Journal())
        events = []
        begin = monotonic()
        typed_turn(c, question, Trace(events.append).turn(i))
        result = c.result
        citations = re.findall(r"\[(I?\d+)\]", result.text)
        ids = {str(s["id"]) for s in result.sources + result.images}
        valid = bool(citations) and set(citations) <= ids and bool(re.search(check, result.spoken_answer, re.I))
        if result.table:
            valid &= len(result.table["rows"]) == len(result.sources) == 2
        print(f"{i}. {'PASS' if valid else 'FAIL'} {question} ({monotonic()-begin:.2f}s)", flush=True)
        print(result.display(), flush=True)
        for item in result.sources:
            print(f"  [{item['id']}] {item['snippet'][:250]}", flush=True)
        if not valid:
            errors.append(i)
    print(f"Live checks {len(LIVE)-len(errors)}/{len(LIVE)}. Review passages above. Failures {errors}")
    return int(len(errors) > 1)


def speech(c):
    import io
    import wave
    from unittest.mock import Mock
    import numpy as np

    samples = (
        ("My project is called Cedar.", "cedar"),
        ("What is my project name?", "cedar"),
        ("Take a screenshot.", "may i"),
        ("Yes, you can.", "simulated"),
        ("Yes, you can.", "no pending"),
        ("Please do a Google search for photosynthesis.", "free search"),
        ("Yes please.", "energy|light|plants|photosynthesis"),
        ("Show me the sources.", "references"),
        ("Can I see a table?", "table"),
        ("Convert three kilometers to meters.", "3000|3,000"),
        ("Search the web.", "topic"),
        ("Never mind.", "cancel"),
        ("What is thirty two times three?", r"^96$"),
        ("Add four to that.", r"^100$"),
        ("I meant Codex, spelled C O D E X, in AI.", "use CODEX in AI"),
        ("Please do a Google search about that.", "free search for CODEX in AI"),
        ("No thanks.", "cancel"),
    )

    def sink(wav):
        with wave.open(io.BytesIO(wav)) as data:
            buf = np.frombuffer(data.readframes(data.getnframes()), dtype="<i2")
            if len(buf) < 1200 or not np.any(buf):
                raise ValueError("Empty speech")
        return Mock(active=False)

    c.activate(Journal())
    model = load_transcriber("small")
    events = []
    turns = VoiceTurns(c, Trace(events.append), lambda data, emit: recognize(model, data, emit), make_speech, sink)
    endpoint = Endpoint(turns.begin, turns.commit, busy=lambda: turns.job is not None)
    detector = Detector()
    failures = []
    try:
        for i, (question, wanted) in enumerate(samples, 1):
            data = bytes(RATE) + _pcm(question) + bytes(4 * RATE)
            data += bytes(-len(data) % (2*BLOCK))
            events.clear()
            for off in range(0, len(data), 2*BLOCK):
                frame = data[off:off + 2*BLOCK]
                endpoint.feed(frame, detector(frame))
            if turns.job:
                turns.job[0].result(timeout=160)
                turns.poll()
                turns.poll()
            heard = [e["text"] for e in events if e["event"] == "transcript.final"]
            started = [e["commit_to_audio_ms"] for e in events if e["event"] == "playback.start"]
            sent = [e["provider"] for e in events if e["event"] == "search.start"]
            c = turns.session
            reply = c.result
            ok = (len(heard) == len(started) == 1 and reply and re.search(wanted, reply.spoken_answer, re.I)
                  and (i == 7 or not sent))
            if i in (7, 8, 9):
                ok = ok and bool(reply.sources) and (i != 9 or bool(reply.table))
            if i >= 4:
                ok = ok and c.registry.counts["screen"] == 1
            if not ok:
                failures.append(i)
            print(i, "PASS" if ok else "FAIL", heard, reply.spoken_answer if reply else "(no answer)",
                  sent, started, flush=True)
    finally:
        turns.close()
    print(f"Generated research speech {len(samples)-len(failures)}/{len(samples)}. Failures {failures}")
    return int(bool(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=["cpu", "vulkan"], default="vulkan")
    parser.add_argument("--model", default=VISION_MODEL)
    parser.add_argument("--speech", action="store_true", help="Use generated input instead of ten typed web tasks")
    args = parser.parse_args()
    port = available_port(11439 if args.backend == "vulkan" else 11436)
    with local_model_server(port, backend=args.backend, fresh=True, keep_alive="5m"):
        c = session(port, args.model, args.backend)
        return speech(c) if args.speech else live(c)


if __name__ == "__main__":
    raise SystemExit(main())
