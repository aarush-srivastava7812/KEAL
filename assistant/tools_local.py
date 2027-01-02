"""Scoped tool registry. Simulations are the default, live adapters require registration."""

from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from time import monotonic


@dataclass(frozen=True)
class RequestRef:
    conversation: int | None
    opening: str
    number: int
    revision: int

    @classmethod
    def of(cls, journal, entry):
        return cls(journal.id, journal.opening, entry.number, entry.revision)


@dataclass(frozen=True)
class Call:
    request: RequestRef
    name: str
    arguments: dict


@dataclass(frozen=True)
class Pending:
    call: Call
    expires: float


@dataclass(frozen=True)
class Output:
    summary: str
    data: object = None


@dataclass(frozen=True)
class Receipt:
    call: Call
    evidence_id: str
    summary: str
    data: object = None


@dataclass(frozen=True)
class Tool:
    permission: str | None
    schema: dict
    execute: Callable[..., str | Output]
    timeout: float = 2.0
    simulated: bool = True

    def validate(self, arguments):
        if not isinstance(arguments, dict) or self.schema.keys() != arguments.keys():
            raise ValueError("Unexpected tool arguments")
        for field, check in self.schema.items():
            value = arguments[field]
            if not isinstance(value, str) or not value.isprintable() or not check(value):
                raise ValueError("Invalid tool argument")


def simulate_search(query, provider):
    return f"Simulated {provider} search for {query}. No online results were fetched."


def simulate_screen():
    return "Screen check simulated. No screenshot was taken."


BUILTINS = {
    "search": Tool(None, {"query": lambda s: 0 < len(s.strip()) <= 240,
                          "provider": lambda s: s in ("Google", "web")}, simulate_search),
    "screen": Tool("screen", {}, simulate_screen),
}


class StaleRun(RuntimeError):
    """An opening or revision has changed while work was in flight."""


class Registry:
    def __init__(self, opening, clock=monotonic):
        self.opening, self.clock = opening, clock
        self.tools = BUILTINS.copy()
        self.counts = Counter()
        self.last_call = None

    def check(self, call, current):
        if call.request.opening != self.opening or not current(call.request):
            raise StaleRun()
        if not isinstance(call.name, str) or call.name not in self.tools:
            raise ValueError("Unregistered tool")
        tool = self.tools[call.name]
        tool.validate(call.arguments)
        return tool

    def invoke(self, call, grants, current, emit):
        tool = self.check(call, current)
        if tool.permission and tool.permission not in grants:
            raise PermissionError("Missing grant")
        if self.last_call == call.request:
            raise ValueError("Already invoked for this request")
        self.last_call = call.request
        self.counts[call.name] += 1
        count = self.counts[call.name]
        start = self.clock()
        emit("tool.call", name=call.name, arguments=call.arguments, simulated=tool.simulated, count=count)
        pool = ThreadPoolExecutor(max_workers=1)
        try:
            def active():
                return self.clock() - start < tool.timeout and current(call.request)

            context = {} if tool.simulated else dict(active=active, emit=emit)
            future = pool.submit(tool.execute, **call.arguments, **context)
            value = future.result(timeout=tool.timeout)
            result = value if isinstance(value, Output) else Output(value)
            summary = result.summary
            self.check(call, current)
            elapsed = self.clock() - start
            if elapsed >= tool.timeout:
                raise TimeoutError()
            if not isinstance(summary, str) or not summary.strip():
                raise ValueError("Empty tool result")
            receipt = Receipt(call, f"{self.opening}/{call.name}/{count}", summary, result.data)
            emit("tool.result", name=call.name, simulated=tool.simulated, evidence_id=receipt.evidence_id,
                 elapsed_ms=round(elapsed * 1000), summary=summary)
            return receipt
        except Exception as exc:
            emit("tool.discarded", name=call.name, reason=type(exc).__name__)
            raise
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
