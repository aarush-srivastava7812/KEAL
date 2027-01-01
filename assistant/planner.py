"""Local structured proposals. No provider, device, or permission access here."""

from dataclasses import dataclass
import json
import re
from time import monotonic

from diagnostics import safe_text
from memory import recall_kind
from setup_check import ollama_chat, request_json
from understanding import CAMERA, PROTECTED, SCREEN, Intent, arithmetic, clean, fact, summary
from voice_turn import inference_options


WORKFLOWS = {
    "search": "Use for a request to look something up online, including embedded search instructions. "
              "Resolve the search topic, request a missing topic, then report only the simulated receipt.",
    "screen": "Use for a request to inspect the current desktop or take a screenshot. "
              "Wait for screen authorization and report only the simulated receipt.",
}
ACTIONS = (*WORKFLOWS, "camera", "chat", "clarify")
SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"type": "string", "enum": list(ACTIONS)},
        "subject": {"type": "string"},
    },
    "additionalProperties": False,
    "required": ["action", "subject"],
}
INSTRUCTIONS = (
    "Route only the current utterance. Return JSON action and subject. "
    "Default to chat for questions, corrections, statements, examples and denials. "
    "Use tools only when the user explicitly asks for them. "
    + " ".join(f"{name}: {description}" for name, description in WORKFLOWS.items())
    + " camera: user asks to see a physical object or use the webcam. "
    "clarify: only when intent is unclear. Never carry over an earlier action. "
    "For search or chat, copy the specific topic from the message, preserving names and qualifiers. "
    "Omit instructions, filler and pronouns. A correction replaces the old subject. "
    "If the user refers back, copy the latest corrected topic. If missing, use an empty string. "
    "For screen or camera leave subject empty. Never answer the question."
)


@dataclass(frozen=True)
class Proposal:
    action: str
    subject: str = ""

    @classmethod
    def parse(cls, value):
        if (not isinstance(value, dict) or set(value) != {"action", "subject"}
                or value["action"] not in ACTIONS or not isinstance(value["subject"], str)
                or len(value["subject"]) > 240 or not value["subject"].isprintable()):
            raise ValueError("Invalid planner output")
        return cls(value["action"], value["subject"].strip(" .?!,"))


class LocalPlanner:
    def __init__(self, port, model, backend):
        self.port, self.model, self.backend = port, model, backend

    def warm(self, emit):
        start = monotonic()
        request_json("local Ollama", f"http://127.0.0.1:{self.port}/api/generate",
                     {"model": self.model, "prompt": "", "stream": False, "keep_alive": "5m",
                      "options": {"num_ctx": 4096, **inference_options(self.backend)}},
                     timeout=90, local=True)
        emit("model.loaded", model=self.model, elapsed_ms=round((monotonic() - start) * 1000))

    def __call__(self, text, history, focus, emit):
        payload = {"recent_user_messages": history, "latest_topic": focus, "current": text}
        messages = [{"role": "system", "content": INSTRUCTIONS},
                    {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}]
        emit("planner.input", model=self.model, messages=messages)
        start = monotonic()
        output = ollama_chat(self.port, self.model, messages, structured=SCHEMA, max_tokens=96,
                             timeout=45, options=inference_options(self.backend))
        emit("planner.output", text=output, elapsed_ms=round((monotonic() - start) * 1000))
        return Proposal.parse(json.loads(output))


# Policy checks are deliberately independent of model classification. An intent
# is not permission, and a plausible topic must be grounded in the user's words.
# Match intent anywhere in a sentence. Do not treat mere names of providers or
# references to a feature as a command to invoke it.
_SEARCH = re.compile(
    r"\b(?:search(?:\s+(?:on\s+)?(?:the\s+)?(?:web|internet|google|online))?"
    r"|(?:web|google|online|internet)\s+search|look\s+(?:(?:it|that|this)\s+)?up"
    r"|(?:find|check|research)\s+online|(?:use\s+)?google(?:\s+for)?)\b", re.I)
_MENTION = re.compile(
    r"\b(?:how (?:does|do|can i|should i)|explain how|tell me how|what does|tutorial|"
    r"search (?:engines?|history|bar|algorithms?|results?)|(?:what|who) (?:is|owns) (?:a |the )?(?:web search|google|search))\b")
_ONLINE = re.compile(r"\b(?:browse|find|verify|check|consult|research|read|use|scan)\b.*?"
                     r"\b(?:online|web|internet)\b", re.I)
_VISUAL = re.compile(r"\b(?:what (?:do|can) you see|what are you looking at)\b")
_DISPLAY = re.compile(r"\b(?:screen ?shot|(?:my|the) (?:screen|desktop|display|monitor))\b")
_POINT = re.compile(r"^(?:(?:for|on|about|based on) )?(?:that|it|this|the same|the above|that topic)$", re.I)
_CORRECT = re.compile(r"\b(?:i mean[t]?|i said|actually|correction)\b[:, ]*", re.I)
REPLACEMENT = re.compile(r"^(?:(?:no|actually|sorry)[, ]+)*(?:i mean[t]?|i said|correction)\b[:, ]+", re.I)
_FILLER = re.compile(r"^(?:(?:please|me|for|about|on|of|find|out|what is|what are|who is|the meaning of|"
                     r"tell me about|explain|define|regarding|based on|do a|do an|a|the)\b[ ,:.-]*)+", re.I)
_END = re.compile(r"[, ]+(?:and |then )*(?:summarize|answer|tell me|explain|show|provide|give me)\b", re.I)
_SPELLING = re.compile(r"\b(?:[a-z][ .,/-]+){2,}[a-z]\b", re.I)


def consent_reply(text):
    """Only complete, unambiguous replies can authorize an existing request."""
    words = " ".join(re.sub(r"[,!.]+", " ", text.casefold().replace("’", "'")).split())
    if re.fullmatch(r"(?:no|nope|deny|cancel|stop|don't|do not)(?: .*)?", words):
        return "deny"
    if re.fullmatch(r"(?:(?:yes|yeah|yep|sure|okay|ok)(?: please)?(?: (?:you (?:can|may)|go ahead))?"
                    r"|(?:please )?(?:allow|go ahead|you can|you may))(?: please)?", words):
        return "allow"
    return None


def _key(text):
    return "".join(ch for ch in text.casefold() if ch.isalnum())


def _command(text):
    """Require an instruction, not a reference to the provider as a noun."""
    match = _SEARCH.search(text)
    if not match:
        return None
    before = text[:match.start()].casefold().rstrip(" ,")
    if PROTECTED.search(text.casefold().replace("’", "'")) or _MENTION.search(
            re.split(r"[.!?;]", before)[-1] + " " + match[0].lower()):
        return None
    if match[0].casefold() == "google" and re.search(r"\b(?:about|of|from|is|explain|describe|compare|by)$", before):
        return None
    if re.match(r"^search (?:engines?|history|bar|algorithms?|results?)\b", text[match.start():], re.I):
        return None
    return match


def _topic(text, proposed, match, focus):
    """Prefer a corrected span, then grounded model extraction, then command arguments."""
    source = text[:match.start()] if match else text
    corrections = list(_CORRECT.finditer(source))
    if corrections:
        source = source[corrections[-1].end():]
        source = re.sub(r"\b(?:(?:please|can you|could you|now|do|run|a|an|then|and)\s+)+$", "", source, flags=re.I)
        source = re.split(r"[.!?;]", source, maxsplit=1)[0].strip(" ,")
        if source and not _POINT.fullmatch(source):
            # A definite description can replace only the qualifier of a name.
            # Preserve the name only when both turns share that construction.
            prior = re.fullmatch(r"(.{1,60}?) the .+", focus[0], re.I)
            if prior and source.lower().startswith("the "):
                return f"{prior[1]} {source}", focus[1]
            return re.sub(r"^(?:tell me about|explain|what is) ", "", source, flags=re.I), ()
    if match:
        if match.re is _ONLINE and _key(proposed) and _key(proposed) in _key(match[0]):
            return proposed, ()
        if (_key(proposed) and _key(proposed) in _key(source) and not _POINT.fullmatch(proposed)
                and not re.fullmatch(r"(?:please|could you|can you|do|do a|go|explain|tell me)", proposed, re.I)):
            return proposed, ()
        tail = text[match.end():].strip(" .,?!:-")
        tail = _END.split(tail, maxsplit=1)[0]
        tail = _FILLER.sub("", tail).strip(" .,?!:-")
        if _POINT.fullmatch(tail) or re.match(r"^(?:it|this|that)\b", tail, re.I):
            return focus
        if not tail or re.fullmatch(r"(?:the )?(?:web|google|internet|online|please)", tail, re.I):
            if not re.search(r"\b(?:it|that|this)\b", match[0], re.I):
                return "", ()
            return focus
        spelling = _SPELLING.search(tail)
        if spelling:
            return re.sub("[^a-zA-Z]", "", spelling.group()).upper(), ()
        if _key(proposed) and _key(proposed) in _key(tail) and not _POINT.fullmatch(proposed):
            return proposed, ()
        return tail, ()
    if focus[0] and re.search(r"\b(?:it|that|this|more)\b", text, re.I):
        return focus
    if _key(proposed) and _key(proposed) in _key(text) and not _POINT.fullmatch(proposed):
        return _FILLER.sub("", proposed), ()
    return _FILLER.sub("", text).strip(" .?!,"), ()


def decide(raw, turns, focus, choice, planner, emit):
    text = clean(raw)
    if safe_text(text) != text:
        return Intent("clarify", safe_text(text), answer="Please leave out sensitive details and try again.")
    q = text.casefold().replace("’", "'").strip(" .!?")
    kind = recall_kind(text)
    if kind:
        return Intent(kind, text)
    calc = arithmetic(text, turns)
    if calc:
        return calc
    if consent_reply(raw) == "allow" or q in ("", "no", "no thanks", "deny", "cancel"):
        if choice == "visual":
            return Intent("visual", text, answer="Which source do you mean, screen or camera?")
        return Intent("clarify", text, answer="There is no pending permission request. What should I do?")
    if choice == "visual" and re.fullmatch(r"(?:(?:the|my) )?(?:screen|camera|desktop|webcam)", q):
        return Intent("camera" if "cam" in q else "screen", text)

    match = _command(text)
    blocked = PROTECTED.search(q) or _MENTION.search(q)
    # Local memory facts and arithmetic require neither inference nor an external tool.
    item = fact(text)
    if (item and not match and not re.search(r"\band\b", q)
            and re.match(r"^(?:my|remember|actually|correction|this project|the project)\b", q)):
        name, value = item
        return Intent("fact", text, name, f"Your {name} is {value}.")
    lookup = re.fullmatch(r"(?:what is|what's|do you (?:know|remember)|tell me) my ([\w -]+)", q)
    if lookup and not match:
        name = lookup[1].removesuffix(" name")
        facts = summary(turns)
        if name in facts:
            value, ref = facts[name]
            return Intent("fact", text, name, f"Your {name} is {value}.", (ref,))
        if name in ("name", "birthday", "hometown") or name.startswith(("favorite ", "favourite ")):
            return Intent("clarify", text, name, f"I don't know your {name} in this conversation. What is it?")

    recent = [t for t in turns if t.kind in ("request", "search")][-3:]
    history = [t.question[:240] for t in recent]
    emit("context.selected", turns=[t.number for t in recent], topic=focus[0], references=focus[1])
    try:
        proposal = planner(text, history, focus[0], emit)
        if not isinstance(proposal, Proposal) or proposal.action not in ACTIONS:
            raise ValueError("Invalid proposal")
    except (ValueError, OSError, RuntimeError) as exc:
        emit("policy", outcome="reject", reason=type(exc).__name__)
        return Intent("clarify", text, answer="I couldn't interpret that request locally. Please try again.")
    emit("plan.proposed", action=proposal.action, subject=proposal.subject)
    if not match and not blocked and proposal.action == "search":
        match = _ONLINE.search(text)
    screen = SCREEN.search(q) or (proposal.action == "screen" and _DISPLAY.search(q) and
                                  re.search(r"\b(?:read|analyze|inspect|examine|view|describe|see|show)\b", q))
    camera = CAMERA.search(q)
    if not blocked and not match:
        if (screen and camera) or (_VISUAL.search(q) and not screen and not camera):
            return Intent("visual", text, answer="Do you mean your screen or the camera?")
        if screen or camera:
            return Intent("screen" if screen else "camera", text)
    filling = choice in ("web", "Google") and not blocked and not re.search(
        r"\b(?:forget it|never mind|nevermind|instead|change the subject)\b", q)
    if match or filling:
        subject, refs = _topic(text, proposal.subject, match, focus) if match else (text.strip(" .?!,"), ())
        if not subject or _POINT.fullmatch(subject):
            provider = "Google" if "google" in q else "web"
            return Intent("topic", text, provider, "What topic should I search for?")
        if safe_text(subject) != subject or len(subject) > 240:
            return Intent("clarify", text, answer="Please give a shorter search topic without credentials.")
        provider = ("Google" if "google" in q else "web") if match else choice
        return Intent("search", text, subject, evidence=refs, provider=provider)

    subject, refs = _topic(text, proposal.subject, None, focus)
    if subject and REPLACEMENT.match(text):
        # Lead with the requested meaning. Small models tend to default to the
        # most familiar sense when the ambiguous name comes first.
        name, article, qualifier = subject.partition(" the ")
        if article and len(name.split()) <= 4:
            text = f"In one sentence, describe the {qualifier} called {name}."
        else:
            text = f"Explain {subject} in one sentence."
        refs = ()
    return Intent("chat", text, subject, evidence=refs)
