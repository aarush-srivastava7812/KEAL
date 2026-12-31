"""Compare the old and current microphone pipelines on identical, generated PCM."""

import io
import re

from audio_turns import BLOCK, RATE, Detector, Endpoint, recognize
from conversation import Conversation, SYSTEM
from retrieval import Reply
from setup_check import load_kokoro, load_transcriber, make_speech, transcribe


FIRST = "Please explain what OpenCode means in technology."
SECOND = "Use Google search and answer me based on that."


def _pcm(text):
    import numpy as np
    from faster_whisper.audio import decode_audio

    samples = decode_audio(io.BytesIO(make_speech(text)), RATE)
    return (np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes()


def _keywords(text):
    letters = re.sub("[^a-z]", "", text.casefold())
    return [word for word in ("please", "opencode", "technology", "google", "search", "that")
            if word in letters]


def compare_audio(trace, pause_ms):
    import numpy as np

    model = load_transcriber("small")
    pcm = bytes(RATE) + _pcm(FIRST) + bytes(2 * RATE * pause_ms // 1000) + _pcm(SECOND) + bytes(4 * RATE)
    pcm += bytes(-len(pcm) % (2 * BLOCK))
    trace.emit("fixture.speech", expected=[FIRST, SECOND], pause_ms=pause_ms, samples=len(pcm) // 2)
    summary = {"pause_ms": pause_ms, "failures": []}
    number = 0

    def begin():
        nonlocal number
        number += 1
        return trace.turn(number)

    def fake(messages, first_token):
        first_token()
        return "Fixture answer."

    for label, legacy in (("legacy", True), ("current", False)):
        detector = Detector(legacy)
        trace.emit("probe.start", pipeline=label)
        texts = []
        session = Conversation(fake, system=SYSTEM, model="fixture",
                               search=lambda intent, emit: Reply("Fixture search."))

        def commit(data, emit):
            text = recognize(model, data, emit, legacy=legacy)
            emit("transcript.final", source=label, text=text)
            texts.append(text)
            if text:
                session.turn(text, emit=emit)

        endpoint = Endpoint(begin, commit, legacy=legacy)
        for offset in range(0, len(pcm), BLOCK * 2):
            block = pcm[offset:offset + BLOCK * 2]
            endpoint.feed(block, detector(block))
        endpoint.finish("end_of_fixture")
        summary[label] = {"segments": len(texts), "keywords_by_segment": [_keywords(x) for x in texts]}
        print(f"{label}: {texts}", flush=True)
        if not legacy and _keywords(" ".join(texts)) != _keywords(FIRST + SECOND):
            summary["failures"].append("missing keywords")
        if not legacy and pause_ms <= 1200 and len(texts) != 1:
            summary["failures"].append("unexpected split")

    samples, rate = load_kokoro().create("नमस्ते, आप कैसे हैं?", voice="hf_alpha", lang="hi")
    summary["hindi"] = dict(voice="hf_alpha", ms=round(1000 * len(samples) / rate),
                            non_silent=bool(len(samples) and np.max(np.abs(samples)) > 0.01))
    if not summary["hindi"]["non_silent"]:
        summary["failures"].append("Hindi synthesis")
    wake = transcribe(model, make_speech("Hey Keel, what is a keyboard?"),
                      language="en", beam_size=3, vad_filter=False)
    trace.emit("probe.wake", recognized=wake)
    print(f"Wake candidate: {wake}", flush=True)
    summary["wake"] = {"engine": "Whisper Small", "candidate_match": bool(
        re.match(r"^hey[,\s]+(?:keal|keel|keele)\b", wake, re.I))}
    return summary
