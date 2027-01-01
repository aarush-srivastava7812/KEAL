"""Opt-in, local turn diagnostics with optional redacted JSONL. No media."""

from collections import deque
from contextlib import contextmanager, nullcontext
from datetime import datetime
from functools import partial
import json
import os
from pathlib import Path
import re
import secrets
import socket
from socketserver import StreamRequestHandler, ThreadingTCPServer
import tempfile
from threading import Condition, Lock, Thread
from time import monotonic, sleep


_PRIVATE = re.compile(r"(?i)(api[ _-]?key|password|secret|token|authorization|credential|cookie)")
_ASSIGNMENT = re.compile(
    r"""(?i)(["']?[\w-]*(?:api[ _-]?key|password|secret|token|authorization|credential|cookie)"""
    r"""["']?\s*(?:[:=]|\bis\b)\s*)(?:bearer\s+|basic\s+)?(?:"[^"]*"|'[^']*'|[^\s&;,]+)"""
)
_CONTENT = re.compile(
    r"(?is)<(think|thinking|reasoning)>.*?(?:</\1>|$)|data:[^,\s]*;base64,[^\s]+|"
    r"[a-z0-9+/_-]{64,}={0,2}|\bbearer\s+[a-z0-9._~+/-]+=*|"
    r"\b(?:sk-|ghp_|github_pat_)[a-z0-9_-]{8,}|(?<=://)[^/\s@]+@"
)
_OMIT = {"audio", "pcm", "image", "images", "image_url", "base64", "thinking", "reasoning",
         "reasoning_content", "raw", "headers"}


def safe_text(text):
    """Mask common credential formats and configured secret values before either display."""
    for key, value in os.environ.items():
        if _PRIVATE.search(key) and value and (len(value) >= 5 or key == "SERPAPI_API_KEY"):
            text = text.replace(value, "[redacted]")
    text = _CONTENT.sub("[redacted]", text)
    return _ASSIGNMENT.sub(r"\1[redacted]", text)


def _clean(value):
    if isinstance(value, dict):
        return {k: "[redacted]" if _PRIVATE.search(k) else _clean(v)
                for k, v in value.items() if k.lower() not in _OMIT}
    if isinstance(value, (list, tuple)):
        return [_clean(x) for x in value]
    if isinstance(value, str):
        return safe_text(value)
    if value is None or isinstance(value, (int, float, bool)):
        return value
    return "[omitted]"


def quiet(*args, **kwargs):
    pass


class Trace:
    def __init__(self, sink=None):
        self.sink = sink
        self.session = secrets.token_hex(5)
        self.start = monotonic()
        self.seq = 0
        self.lock = Lock()

    def turn(self, number, revision=1):
        return partial(self.emit, turn=number, revision=revision)

    def emit(self, event, *, turn=0, revision=0, **fields):
        if self.sink is None:
            return
        with self.lock:
            self.seq += 1
            self.sink(dict(session=self.session, seq=self.seq, turn=turn, revision=revision,
                           timestamp=datetime.now().astimezone().isoformat(timespec="milliseconds"),
                           ms=round((monotonic() - self.start) * 1000), event=event, **_clean(fields)))


def display(record):
    data = record.copy()
    clock = data.pop("timestamp")
    header = (f"{clock} +{data.pop('ms')}ms {data.pop('session')} #{data.pop('seq')} "
              f"T{data.pop('turn')}.R{data.pop('revision')} {data.pop('event')}")
    return header + (" " + json.dumps(data, ensure_ascii=False) if data else "")


class _Subscriber(StreamRequestHandler):
    def handle(self):
        self.request.settimeout(2)
        stream = self.server
        try:
            if not secrets.compare_digest(self.rfile.readline(100).strip(), stream.ticket):
                return
            # Existing viewers can follow switches. Late viewers only replay
            # events from the conversation that is currently open.
            with stream.changed:
                last = stream.opening_start
            while True:
                with stream.changed:
                    stream.changed.wait_for(lambda: stream.closed or stream.count > last)
                    if stream.closed and last == stream.count:
                        return
                    lines = list(stream.lines)[-(stream.count - last):]
                    last = stream.count
                self.wfile.write(b"".join(lines))
        except OSError:
            return


class _LiveStream(ThreadingTCPServer):
    """A slow viewer cannot block audio. Advertise only a temporary local pairing ticket."""
    daemon_threads = False

    def __init__(self):
        super().__init__(("127.0.0.1", 0), _Subscriber)
        self.changed = Condition()
        self.lines = deque(maxlen=512)
        self.count = 0
        self.opening = None
        self.opening_start = 0
        self.closed = False
        self.ticket = secrets.token_hex(32).encode("ascii")

    def publish(self, line, opening=None):
        with self.changed:
            if opening and opening != self.opening:
                if self.opening is not None:
                    self.opening_start = self.count
                self.opening = opening
            self.lines.append((line + "\n").encode("utf-8"))
            self.count += 1
            self.changed.notify_all()

    @contextmanager
    def serve(self):
        # Python 3.13 restricts mkdtemp directories to the current user on Windows.
        with self, tempfile.TemporaryDirectory(prefix="keal-watch-") as directory:
            thread = Thread(target=self.serve_forever, args=(0.05,), daemon=True)
            thread.start()
            try:
                Path(directory, "pair").write_bytes(
                    str(self.server_address[1]).encode("ascii") + b" " + self.ticket)
                yield
            finally:
                with self.changed:
                    self.closed = True
                    self.changed.notify_all()
                self.shutdown()
                thread.join()


@contextmanager
def tracing(enabled, mode, observer=None, *, save=False):
    log = None

    def sink(record):
        if log:
            log.write(json.dumps(record) + "\n")
        if enabled:
            line = display(record)
            stream.publish(line, record.get("opening_id") if record["event"] == "conversation.active" else None)
            print(line, flush=True)
        if observer:
            observer(record)

    trace = Trace(sink if enabled or observer else None)
    if enabled:
        stream = _LiveStream()
    with stream.serve() if enabled else nullcontext():
        path = os.getenv("KEAL_TRACE_FILE") if enabled else None
        if enabled and save:
            directory = Path(__file__).resolve().parent / "traces"
            directory.mkdir(exist_ok=True)
            path = directory / f"{mode}-{datetime.now():%Y%m%d-%H%M%S}-{trace.session}.jsonl"
        if path:
            print(f"Saving local trace with conversation text to {path}", flush=True)
        with open(path, "x", encoding="utf-8", buffering=1) if path else nullcontext() as log:
            trace.emit("session.start", mode=mode)
            try:
                yield trace
            finally:
                trace.emit("session.stop")


def watch(timeout=120, write=None):
    """Attach to a running trace or wait for the next one. Stop with that session."""
    write = write or (lambda line: print(line, flush=True))
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        for file in Path(tempfile.gettempdir()).glob("keal-watch-*/pair"):
            received = False
            try:
                port, ticket = file.read_bytes().split()
                if not re.fullmatch(b"[0-9a-f]{64}", ticket) or not 0 < int(port) <= 65535:
                    continue
                with socket.create_connection(("127.0.0.1", int(port)), timeout=1) as client:
                    client.sendall(ticket + b"\n")
                    with client.makefile("r", encoding="utf-8") as reader:
                        for line in reader:
                            received = True
                            client.settimeout(None)
                            write(line.rstrip("\n"))
                if received:
                    return
            except (OSError, ValueError):
                if received:
                    raise RuntimeError("Trace connection interrupted.") from None
        sleep(0.1)
    raise RuntimeError("No active KEAL trace. Start a command with --trace in another terminal.")
