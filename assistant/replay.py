"""No device, paid service or model is opened in this replay."""

from threading import Event
from time import sleep
from unittest.mock import patch

from audio_turns import BLOCK, PAUSE, Endpoint, MicBuffer, VoiceTurns
from conversation import Conversation, SYSTEM, typed_turn
from diagnostics import Trace, tracing
from retrieval import Reply
from setup_check import google_search, pcm_wave


CASES = (
    "If you get the answer.",
    "Just answer yes or no.",
    "Then can you answer me what first take a screenshot of my desktop and then answer what is open right now on my desktop",
    "Ok then answer me what that open code means right now in the space of technology.",
    "Why? Why can't you answer?",
    "Google search and answer me based on that.",
)
CONTROL = ("I mean OpenCode, the coding tool, spelled as one word.", *CASES[4:])


def no_capture(source):
    raise AssertionError(f"Unexpected {source} capture during replay")


def fake_model(messages, first_token):
    first_token()
    return "Fixture response."


def scripted(trace, pace=0):
    for name, offset, questions in (("R", 0, CASES), ("control", 6, CONTROL),
                                    ("consent", 9, ("Take a screenshot.", "No."))):
        session = Conversation(fake_model, no_capture, system=SYSTEM, model="fixture", search=lambda intent, emit: Reply("Fixture search for " + intent.subject))
        for index, question in enumerate(questions, 1):
            emit = trace.turn(index + offset)
            emit("case.start", case=f"{name}{index}")
            typed_turn(session, question, emit)
            if pace:
                sleep(pace)


def _signature(records):
    return [(event["turn"], event["action"], event.get("source"))
            for event in records if event["event"] == "tool.decision"]


def _faults(trace):
    mic = MicBuffer(capacity=1)
    block = bytes(2 * BLOCK)
    mic.receive(block, BLOCK, None, None)
    mic.receive(block, BLOCK, None, None)
    mic.report(trace.emit, periodic=True)
    emit = trace.turn(12)
    emit("case.start", case="missing_key")
    # Also block transport if a future change drops the missing-key check.
    with patch("setup_check.os") as fake_os, patch("setup_check.request_json") as request:
        fake_os.environ = {}
        try:
            google_search("OpenCode")
        except RuntimeError as exc:
            if "SERPAPI_API_KEY" not in str(exc):
                raise
            emit("provider.unavailable", provider="SerpApi", reason="missing_key", requests=request.call_count)
        request.assert_not_called()


class _Output:
    active = False

    def close(self):
        pass


def _slow_answer(trace, delay_ms):
    """Two simulated PCM utterances, with a barrier so cancellation always wins."""
    entered, release = Event(), Event()
    first = "Compare copper and aluminum."
    second = "Actually, give me one sentence."
    spoken = []

    def slow_model(messages, first_token):
        if messages[-1]["content"] == first:
            entered.set()
            if not release.wait(15):
                raise RuntimeError("Timed out waiting for the second utterance.")
            sleep(delay_ms / 1000)
        first_token()
        return "Superseded answer." if messages[-1]["content"] == first else "Current answer."

    def decode(data, emit):
        # PCM markers test the real turn pipeline. Use 'audio' for real speech models.
        text = first if b"\x01\x00" in data else second
        emit("asr.input", samples=len(data) // 2, engine="fixture")
        emit("transcript.partial", text=text.split(",")[0])
        return text

    def synth(text):
        spoken.append(text)
        return pcm_wave(bytes(320), 16000)

    turns = VoiceTurns(Conversation(slow_model, no_capture, system=SYSTEM, model="fixture"),
                       trace, decode, synth, lambda _: _Output())
    turns.turn = 12
    endpoint = Endpoint(turns.begin, turns.commit)

    def feed(marker):
        for _ in range(4):
            endpoint.feed(bytes([marker, 0]) * BLOCK, 1.0)
        for _ in range(PAUSE):
            endpoint.feed(bytes(2 * BLOCK), 0.0)

    try:
        trace.emit("fixture.slow", delay_ms=delay_ms)
        feed(1)
        if not entered.wait(5):
            raise RuntimeError("First request never reached the model.")
        feed(2)
        release.set()
        turns.job[0].result(timeout=15)
        turns.poll()
        turns.poll()
        history = turns.session.history
        if spoken != ["Current answer."] or history[-2]["content"] != second:
            raise AssertionError("Superseded answer escaped the turn guard.")
        if history[0]["content"] != first or any(m["content"] == "Superseded answer." for m in history):
            raise AssertionError("The correction lost its subject or kept an obsolete answer.")
    finally:
        release.set()
        turns.close()


def replay(*, live=False, delay_ms=400):
    records, repeat = [], []
    with tracing(live, "fixture-only", records.append) as trace:
        if live:
            sleep(0.5)  # let an already waiting reader attach, even on a fast machine
        scripted(trace, pace=0.13 if live else 0)
        scripted(Trace(repeat.append))
        signature = _signature(records)
        equal = signature == _signature(repeat)
        trace.emit("replay.comparison", same_decisions=equal, runs=2)
        actions = {turn: action for turn, action, _ in signature}
        for number, expected in ((3, "screen_permission"), (6, "search_or_clarify"), (9, "search")):
            trace.turn(number)("replay.target", expected=expected, observed=actions.get(number))
        _faults(trace)
        _slow_answer(trace, delay_ms)

    losses = [r["dropped_samples"] for r in records if r["event"] == "mic.loss"]
    discarded = [r for r in records if r["event"] == "result.discarded"]
    missing = any(r["event"] == "provider.unavailable" and r["requests"] == 0 for r in records)
    known = [f"R{n} {label} routed to chat" for n, label in ((3, "screen"), (6, "search"))
             if actions.get(n) == "chat"]
    checks = {
        "decisions_match": equal and len(signature) == 11,
        "routing": [actions.get(i) for i in range(1, 10)] == [
            "clarify", "clarify", "request_permission", "clarify", "clarify", "clarify", "chat", "clarify", "search"],
        "consent_denied": actions.get(10) == "request_permission" and actions.get(11) == "deny",
        "lost_block_detected": losses == [BLOCK],
        "missing_key_detected": missing,
        "late_reply_discarded": len(discarded) == 1 and discarded[0]["revision"] == 1,
    }
    return {"mode": "fixture-only", "runs": 2, "ordered_decisions": [s[1] for s in signature],
            "known_failures": known, "checks": checks, "lost_samples": sum(losses),
            "delay_ms": delay_ms, "failures": [k for k, passed in checks.items() if not passed]}
