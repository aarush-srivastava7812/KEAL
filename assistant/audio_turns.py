"""The microphone and synthetic replays share the same boundaries and result handling."""

from collections import deque
from concurrent.futures import ThreadPoolExecutor
from copy import copy
import io
from queue import Empty, Full, Queue
import re
from threading import Event
import wave
from time import monotonic

from diagnostics import quiet, safe_text
from memory import MemoryFailure
from setup_check import load_transcriber, make_speech, pcm_wave, play_speech, transcribe


RATE = 16000
BLOCK = 1536
BLOCK_MS = BLOCK * 1000 // RATE
OLD_PAUSE = 9
PAUSE = 16


class MicBuffer:
    def __init__(self, capacity=32):
        self.queue = Queue(capacity)
        self.dropped = self.overflows = self.received = 0
        self.previous = (0, 0)

    def receive(self, data, frames, timing, status):
        # No logging, inference or waiting on the PortAudio callback thread.
        self.received += frames
        if status and status.input_overflow:
            self.overflows += 1
        try:
            self.queue.put_nowait(bytes(data))
        except Full:
            self.dropped += frames

    def report(self, emit, *, periodic=False):
        current = self.dropped, self.overflows
        if current != self.previous:
            emit("mic.loss", dropped_samples=current[0] - self.previous[0],
                 device_overflows=current[1] - self.previous[1], depth=self.queue.qsize())
            self.previous = current
        if periodic:
            emit("mic.queue", depth=self.queue.qsize(), capacity=self.queue.maxsize,
                 received_samples=self.received, dropped_samples=self.dropped, device_overflows=self.overflows)


class Detector:
    """Carry the bundled Silero v6 recurrent state across 96 ms input blocks."""
    def __init__(self, legacy=False):
        import numpy as np
        from faster_whisper.vad import get_vad_model

        self.model = get_vad_model()
        self.legacy = legacy
        self.h = np.zeros((1, 1, 128), dtype="float32")
        self.c = np.zeros_like(self.h)
        self.tail = np.zeros((1, 64), dtype="float32")

    def __call__(self, block):
        import numpy as np

        samples = np.frombuffer(block, dtype="<i2").astype("float32") / 32768
        if self.legacy:
            return float(self.model(samples).max())
        frames = samples.reshape(-1, 512)
        context = np.concatenate((self.tail, frames[:-1, -64:]))
        self.tail = frames[-1:, -64:].copy()
        inputs = {"input": np.concatenate((context, frames), axis=1), "h": self.h, "c": self.c}
        probabilities, self.h, self.c = self.model.session.run(None, inputs)
        return float(probabilities.max())


class Endpoint:
    def __init__(self, begin, commit, *, legacy=False, busy=None):
        self.busy = busy
        self.begin, self.commit = begin, commit
        self.pause = OLD_PAUSE if legacy else PAUSE
        self.lead = deque(maxlen=4 if legacy else 6)
        self.limit = 200 if legacy else 625
        self.parts = []
        self.voiced = self.quiet = self.index = 0
        self.emit = quiet

    def feed(self, block, probability):
        self.index += 1
        speech = probability >= 0.5
        self.lead.append(block)
        self.voiced = self.voiced + 1 if speech else 0
        if not self.parts:
            needed = 4 if self.busy and self.busy() else 2
            if self.voiced >= needed:
                self.emit = self.begin()
                self.parts = list(self.lead)
                self.quiet = 0
                self.emit("speech.start", onset_ms=(self.index - self.voiced) * BLOCK_MS,
                          buffered_from_ms=(self.index - len(self.parts)) * BLOCK_MS,
                          probability=round(probability, 3))
            return
        self.parts.append(block)
        if speech and self.quiet >= 3:
            self.emit("speech.resume", pause_ms=self.quiet * BLOCK_MS)
        self.quiet = 0 if speech else self.quiet + 1
        if self.quiet == 3:
            self.emit("speech.pause", tentative=True, quiet_ms=self.quiet * BLOCK_MS)
        if self.quiet >= self.pause or len(self.parts) >= self.limit:
            self.finish("silence" if self.quiet >= self.pause else "length_limit")

    def finish(self, reason):
        if self.parts:
            data = b"".join(self.parts)
            self.emit("speech.end", reason=reason, end_ms=self.index * BLOCK_MS,
                      quiet_ms=self.quiet * BLOCK_MS, samples=len(data) // 2)
            if reason != "session_stop":
                self.commit(data, self.emit)
            else:
                self.emit("turn.cancel", reason=reason)
            self.parts.clear()
            self.lead.clear()
            self.voiced = self.quiet = 0
            self.emit = quiet


def recognize(model, data, emit, *, legacy=False):
    return transcribe(model, pcm_wave(data, RATE), language="en", beam_size=3,
                      vad_filter=legacy, emit=emit)


class Preview:
    """Offer a provisional transcript while speaking. Never route a preview to a tool."""
    def __init__(self, model):
        self.model = model
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.job = None

    def poll(self, endpoint):
        if self.job:
            future, emit = self.job
            if not future.done():
                return
            self.job = None
            if emit is endpoint.emit:
                try:
                    text = future.result()
                    if text:
                        emit("transcript.partial", text=text, engine="base", provisional=True)
                except Exception as exc:
                    emit("preview.unavailable", error=type(exc).__name__)
        # Bound the extra CPU work. Never queue an older snapshot behind a newer one.
        size = len(endpoint.parts)
        if size in (20, 52, 84, 116) and endpoint.quiet < 3:
            data = pcm_wave(b"".join(endpoint.parts), RATE)
            self.job = (self.worker.submit(transcribe, self.model, data, language="en",
                                           beam_size=1, vad_filter=False), endpoint.emit)

    def close(self):
        self.worker.shutdown(wait=True, cancel_futures=True)


class VoiceTurns:
    """Save final requests immediately. Only the current draft may publish a reply."""
    def __init__(self, session, trace, recognize_audio, synthesize, play, notify=quiet):
        self.session, self.trace = session, trace
        self.recognize = recognize_audio
        self.synthesize, self.play, self.notify = synthesize, play, notify
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.turn = self.revision = 0
        self.job = self.playback = None

    def cancel(self, reason):
        if self.job:
            future, cancelled, emit, draft = self.job
            self.job = None
            cancelled.set()
            emit("turn.cancel", reason=reason)
            future.cancel()

            def discarded(done):
                try:
                    draft.interrupt()
                except MemoryFailure as error:
                    emit("memory.error", error=type(error).__name__)
                    self.notify("KEAL", str(error))
                emit("result.discarded", reason=reason,
                     state="cancelled" if done.cancelled() else "finished")

            future.add_done_callback(discarded)
        if self.playback:
            stream, emit = self.playback
            active = stream.active
            if active:
                stream.abort()
                emit("playback.cancel", reason=reason)
            else:
                emit("playback.end")
            stream.close()
            self.playback = None
            self.session.playback_finished("interrupted" if active else "completed")

    def begin(self):
        if self.job:
            self.revision += 1
        else:
            self.turn += 1
            self.revision = 1
        self.cancel("new_speech")
        return self.trace.turn(self.turn, self.revision)

    def commit(self, data, emit):
        draft = copy(self.session)
        draft.grants = self.session.grants.copy()
        revision = self.revision
        self.committed = monotonic()
        cancelled = Event()
        draft.cancelled = cancelled.is_set

        def work():
            question = self.recognize(data, emit)
            emit("transcript.final", text=question, source="speech", **draft.identity)
            if not question or cancelled.is_set():
                emit("speech.ignored", reason="cancelled" if cancelled.is_set() else "empty")
                return None
            if re.fullmatch(r"thank you[.!]?", question, re.I):
                emit("speech.check", reason="possible short background transcript")
            self.notify("You", question)
            # A follow-up about an interrupted question is a new request. An explicit
            # correction before playback replaces the previous revision in the count.
            revise = revision > 1 and bool(re.match(r"^(actually|i meant|no[,\s]+i said)\b", question, re.I))
            answer = draft.turn(question, emit=emit, voice=True, revise=revise)
            if cancelled.is_set():
                return None
            emit("tts.start", voice="af_heart")
            audio = self.synthesize(draft.result.spoken_answer)
            emit("tts.ready", wav_bytes=len(audio))
            return draft, answer, audio

        self.job = self.worker.submit(work), cancelled, emit, draft

    def poll(self):
        if self.playback and not self.playback[0].active:
            stream, emit = self.playback
            stream.close()
            emit("playback.end")
            self.playback = None
            self.session.playback_finished("completed")
        if not self.job or not self.job[0].done():
            return
        future, _, emit, draft = self.job
        self.job = None
        try:
            result = future.result()
            if result:
                self.session, answer, audio = result
                self.session.voice_ready(answer)
                self.notify("Assistant", draft.result.display())
                stream = self.play(audio)
                self.playback = stream, emit
                emit("playback.start", timing="software", commit_to_audio_ms=round((monotonic()-self.committed)*1000))
        except Exception as exc:
            if not isinstance(exc, MemoryFailure):
                draft.interrupt(failed=True)
            emit("turn.error", error=type(exc).__name__)
            message = str(exc) if isinstance(exc, MemoryFailure) else f"Voice turn failed ({type(exc).__name__}). Please try again."
            self.notify("Assistant", message)

    def close(self):
        try:
            self.cancel("session_stop")
        finally:
            self.worker.shutdown(wait=True, cancel_futures=True)
            self.session.interrupt()


def voice_session(session, trace):
    import numpy as np
    import sounddevice as sd

    def play(audio):
        with wave.open(io.BytesIO(audio)) as reply:
            sd.play(np.frombuffer(reply.readframes(reply.getnframes()), dtype="<i2"), reply.getframerate())
            return sd.get_stream()

    model = load_transcriber("small")
    detector = Detector()
    mic = MicBuffer()
    preview = None
    if trace.sink:
        try:
            preview = Preview(load_transcriber("base"))
        except (RuntimeError, OSError, ValueError) as exc:
            trace.emit("preview.unavailable", error=type(exc).__name__)
    greeting = make_speech("I'm ready. Go ahead.")
    turns = VoiceTurns(session, trace, lambda data, emit: recognize(model, data, emit),
                       make_speech, play, lambda who, text: print(f"{who}: {safe_text(text)}", flush=True))
    endpoint = Endpoint(turns.begin, turns.commit, busy=lambda: turns.job is not None)
    armed = Event()

    def receive(*args):
        # Start the device before the cue. Discard greeting echo and avoid a
        # second device startup just as the user begins speaking.
        if armed.is_set():
            mic.receive(*args)

    try:
        with sd.RawInputStream(samplerate=RATE, channels=1, dtype="int16", blocksize=BLOCK, callback=receive):
            trace.emit("greeting.start")
            play_speech(greeting)
            armed.set()
            trace.emit("mic.open", hz=RATE, block_ms=BLOCK_MS, silence_ms=PAUSE * BLOCK_MS)
            print("Listening. Speak naturally. Use headphones for interruption testing. Press Ctrl+C to exit.", flush=True)
            while True:
                try:
                    block = mic.queue.get(timeout=0.1)
                except Empty:
                    turns.poll()
                    continue
                mic.report(endpoint.emit if endpoint.parts else trace.emit, periodic=endpoint.index % 10 == 0)
                endpoint.feed(block, detector(block))
                if preview:
                    preview.poll(endpoint)
                turns.poll()
    finally:
        endpoint.finish("session_stop")
        mic.report(trace.emit, periodic=True)
        trace.emit("mic.closed")
        turns.close()
        if preview:
            preview.close()
