"""State for one research opening. Only completed topics and evidence survive a restart."""

from dataclasses import dataclass, replace
import json
import re

from diagnostics import safe_text
from measurements import comparison, convert
from planner import REPLACEMENT, consent_reply, decide
from research import PRIVATE, first_sentence, public_query, source_table
from retrieval import Reply
from understanding import Intent, PROTECTED, clean


CANCEL = re.compile(r"(?:(?:no|nope)[, ]*)?(?:cancel(?: that)?|stop|never ?mind|forget it|no thanks|no thank you|no|nope)")
UNDECIDED = re.compile(r"(?:maybe|i (?:do not|don't) know|not sure|whatever|either|not really|huh|yes or no|)")
FREE = re.compile(r"(?:(?:yes|please|ok|okay|sure)[, ]+)*(?:use |try |do |switch to |go with )?"
                  r"(?:the |a )?(?:free (?:option|provider|search|one|web search)|duckduckgo|web search)"
                  r"(?: instead| please)?")
RETRY = re.compile(r"(?:(?:please|run|do|repeat|the|that|web|same|another|search|lookup|try) )*"
                   r"(?:retry|try again|search again|again|repeat the search|repeat that search)")
IMAGE_REQUEST = re.compile(r"\b(?:show|find|get|give|include|display|search for|send)(?: me)? (?:an? |some |the )?"
                           r"(?:reference )?(?:images?|pictures?|photos?)(?: (?:of|for))?\b", re.I)
SPELLING = re.compile(r"\b(?:[a-z][ .,/~-]+){2,}[a-z]\b", re.I)
ONE_WORD = re.compile(r"(?:[,.:]\s*(?:as |in )?|\bas )one word\b", re.I)
FOLLOW = re.compile(r"^(?:about |on |for |of )?(?:this|it|that|the same|that topic|the same topic)(?: online)?$", re.I)
GUARD = re.compile(r"\b(?:didn't|did not|don't|do not|shouldn't|won't|should not|do n't|cannot|can't|"
                   r"without|avoid|never|stop|cancel|pretend|imagine|unless|instead of|if|don't ever|"
                   r"told me to|asked me to|repeat the words|read the phrase|translate)\b|[“”\x22\x60]|(?:^| )'[^']+'")
NEW_QUESTION = re.compile(r"^(?:what|why|how|when|who|which|where|is|can|could|would|tell|please explain|"
                           r"explain|instead|new topic|take|use (?:my|the)|open|show|check my)\b")
SOURCE_WORDS = re.compile(r"\b(?:sources?|citations?|links?|references?|evidence|references)\b|where did (?:that|it) come from")


@dataclass(frozen=True)
class Waiting:
    kind: str
    provider: str
    topic: str
    mode: str
    until: float
    tries: int = 0
    options: tuple = ()


def stripped(text):
    return text.strip(" .?!,:").replace("’", "'")


def normalize_topic(text, previous=""):
    value = stripped(text)
    spelling = SPELLING.search(value)
    if spelling:
        name = re.sub("[^a-zA-Z]", "", spelling[0]).upper()
        prefix = re.sub(r"\b(?:spelled|spelling|spell it|that's|that is)\b[ ,:]*$", "",
                        value[:spelling.start()], flags=re.I).strip(" ,.")
        suffix = value[spelling.end():].strip(" ,.")
        suffix = re.sub(r"\b(?:[A-Z][ .-]+)+[A-Z]\b",
                        lambda m: re.sub("[^A-Z]", "", m[0]), suffix)
        if suffix and not re.match(r"(?:and |please |do |search )", suffix, re.I):
            return f"{name} {suffix}"
        for prior in (prefix, previous):
            qualifier = re.search(r"\b" + re.escape(name) + r"\b(.+)$", prior, re.I)
            if qualifier and qualifier[1].strip(" ,."):
                return name + " " + qualifier[1].strip(" ,.")
        return name
    corrections = list(re.finditer(r"\b(?:i mean[t]?|i said|actually|correction)\b[:, ]*", value, re.I))
    if corrections:
        value = value[corrections[-1].end():]
    value = re.sub(r"^(?:(?:about|for|on|of|find|what is|who is|please|an?)\b[ ,:]*)+", "", value, flags=re.I)
    return re.sub(r"[, ]+(?:please|online|for me|with sources|and (?:show|give|tell|summarize|include)\b.*)$",
                  "", value, flags=re.I).strip(" ,.")


class ResearchDialogue:
    """Copied per voice draft. Never mutate a previous reply or the session's permission state."""
    def __init__(self, journal, clock):
        self.clock = clock
        self.waiting = None
        self.last = None
        self.focus = ("", ())
        for turn in reversed(journal.turns):
            if not turn.research or turn.status != "completed":
                continue
            try:
                data = json.loads(turn.research)
                topic = data["topic"]
                if not public_query(topic):
                    continue
                self.focus = (topic, (turn.number,))
                if data.get("reply"):
                    self.last = (topic, data["provider"], data["mode"], Reply(**data["reply"]), turn.number)
                break
            except (ValueError, TypeError, KeyError):
                continue

    def snapshot(self, turn, focus):
        if turn.kind not in ("request", "search", "reverse") or not public_query(focus[0]):
            return None
        data = {"topic": focus[0]}
        if self.last and self.last[0] == focus[0] and self.last[3]:
            _, provider, mode, reply, _ = self.last
            data.update(provider=provider, mode=mode, reply=reply.data())
        return json.dumps(data, ensure_ascii=False)

    def ask(self, waiting, text):
        if waiting.tries > 2:
            self.waiting = None
            return Intent("decline", text, answer="I cancelled that search. You can start again with a new topic.")
        self.waiting = waiting
        if waiting.tries >= 2:
            message = ("Say the first or second option, or type a correction." if waiting.options else
                       "Say use free search or cancel, or type your choice." if waiting.kind == "offer" else
                       "Say a specific topic, say cancel, or enter your topic in text mode.")
        elif waiting.options:
            message = f"Which should I look up, {waiting.options[0]} or {waiting.options[1]}?"
        elif waiting.kind == "offer":
            message = "Should I use free search instead, or cancel?"
        else:
            message = "What topic should I search for?" if not waiting.tries else "I still need a name or topic to search for."
        return Intent("clarify", text, answer=message)

    def lookup(self, text, topic, provider="web", mode="web", evidence=()):
        if not topic or FOLLOW.fullmatch(topic):
            return self.ask(Waiting("topic", provider, "", mode, self.clock() + 60), text)
        if PRIVATE.search(text) or not public_query(topic):
            return Intent("clarify", text, answer="Please give a short public topic without private details.")
        options = re.split(r"\s+or\s+", topic, flags=re.I)
        if len(options) == 2 and not comparison(topic) and not re.search(r"\b(?:which|compare|difference)\b", topic, re.I):
            return self.ask(Waiting("choice", provider, topic, mode, self.clock() + 60, options=tuple(options)), text)
        return Intent("search", text, topic, evidence=evidence, provider=provider, mode=mode)

    def resume(self, text, q):
        wait, self.waiting = self.waiting, None
        if CANCEL.fullmatch(q):
            return Intent("decline", text, answer="Search cancelled.")
        if self.clock() >= wait.until:
            if consent_reply(text) or FREE.fullmatch(q):
                return Intent("clarify", text, answer="That search request expired. What should I look up?")
            return None
        if wait.kind == "offer":
            if consent_reply(text) == "allow" or FREE.fullmatch(q):
                return self.lookup(text, wait.topic, "web", wait.mode)
            if consent_reply(text) == "deny":
                return Intent("decline", text, answer="I won't switch search providers.")
        if UNDECIDED.fullmatch(q) or consent_reply(text) == "allow":
            return self.ask(replace(wait, tries=wait.tries+1), text)
        if wait.options:
            for i, name in enumerate(wait.options):
                if q in (name.lower(), ("first", "second")[i], ("the first one", "the second one")[i]):
                    return self.lookup(text, name, wait.provider, wait.mode)
        if wait.kind == "topic" and not (NEW_QUESTION.match(q) or PROTECTED.search(q) or GUARD.search(q)
                                         or re.search(r"\b(?:my|mine|me|i|we|our)\b", q)
                                         or re.search(r"\b(?:search|look up|google|camera|screen)\b", q)):
            return self.lookup(text, normalize_topic(text), wait.provider, wait.mode)
        return None

    def plan(self, raw, turns, focus, choice, planner, emit):
        text = clean(raw)
        q = stripped(text).casefold()
        if safe_text(text) != text:
            self.waiting = None
            return Intent("clarify", text, answer="Please leave out sensitive details and try again.")
        calc = convert(text)
        if calc:
            self.waiting = None
            return calc
        if self.waiting:
            answered = self.resume(text, q)
            if answered:
                return answered
        if self.last and re.fullmatch(r"(?:now |please )?(?:reverse|swap|flip)(?: the)?(?: table| rows?| order| them| it)*", q):
            return Intent("reverse", text)
        if GUARD.search(q):
            return Intent("chat", text)
        if self.last and RETRY.fullmatch(q):
            topic, provider, mode, _, number = self.last
            return self.lookup(text, topic, provider, mode, (number,))
        if not re.search(r"\b(?:search (?:for|the|on)|google|look (?:it |that )?up|find online|do a search)\b", q):
            if SOURCE_WORDS.search(q) and not re.search(r"\b(?:find|look up|compare|search|online)\b", q):
                if re.search(r"\b(?:first|one|1)\b", q):
                    return Intent("first", text)
                if re.search(r"\b(?:second|two|2)\b", q):
                    return Intent("second", text)
                if re.search(r"\b(?:show|give|list|read|what|which|where|display|cite|your|links?|sources?)\b", q):
                    return Intent("sources", text)
            if "table" in q and not re.search(r"\b(?:compare|what is|versus|vs|search|look up)\b", q):
                return Intent("table", text)
        image = IMAGE_REQUEST.search(text)
        if image and not PROTECTED.search(q) and not re.search(r"\b(?:search|google|compare|look up)\b", text[:image.start()], re.I):
            topic = re.sub(r"\s+(?:on|using|from|via|with) google(?: images)?$", "",
                           normalize_topic(text[image.end():]), flags=re.I)
            if not topic or FOLLOW.fullmatch(topic):
                topic = focus[0]
            return self.lookup(text, topic, "Google" if "google" in q else "web", mode="image")

        pair = comparison(q)
        if pair and not PROTECTED.search(q):
            return self.lookup(text, q, mode="table")
        joined = ""
        if ONE_WORD.search(text):
            name, suffix = ONE_WORD.split(text, maxsplit=1)
            name = re.split(r"\b(?:what is|look up|search for|i meant|explain|what|about|tell me)\b", name, flags=re.I)[-1]
            name = re.sub(r"\s+(?:is|means?)$", "", stripped(name), flags=re.I)
            if 1 < len(name.split()) <= 4 and not re.search(r"\b(?:in|as|answer|respond|use|give|say)\b", name, re.I):
                joined = ("".join(name.split()) + " " + stripped(suffix)).strip()
                text = text[:text.lower().rfind(name.lower())] + joined
        intent = decide(text, turns, focus, choice, planner, emit)
        if joined and intent.action in ("chat", "search"):
            intent = replace(intent, subject=joined)
        if intent.action == "topic":
            return self.lookup(text, "", intent.subject)
        if intent.action == "search":
            topic = normalize_topic(text if SPELLING.search(text) else intent.subject, focus[0])
            # Keep explicit scope even if a small planner extracted only the name.
            tail = re.search(r"\b" + re.escape(topic) + r"\s+((?:in|for|the)\s+[\w -]{1,55})[.?!]*$", text, re.I)
            if tail and not re.search(r"\b(?:for me|for that|online|please|the web|the internet)\b", tail[1], re.I):
                topic += " " + tail[1]
            mode = "both" if image else "table" if "table" in q else "web"
            if re.search(r"\b(?:image|picture|photo) search\b", q):
                topic = re.sub(r"^(?:images?|pictures?|photos?) (?:of |for )?", "", topic, flags=re.I)
                mode = "image"
            return self.lookup(text, topic, intent.provider, mode, intent.evidence)
        if intent.action == "chat" and REPLACEMENT.match(text):
            topic = normalize_topic(text, focus[0])
            if SPELLING.search(text):
                if len(topic.split()) == 1:
                    # Spelling fixes the transcription but may not resolve the meaning.
                    return replace(intent, subject=topic, answer=f"I heard {topic}. Which field do you mean?")
                # A spelling correction by itself supplies context. It gives no
                # evidence for a definition and does not authorize a lookup.
                return replace(intent, subject=topic, text=topic, answer=f"I'll use {topic}.")
        if intent.action == "chat" and focus[0] and re.fullmatch(r"in (?:the )?[\w -]{2,45}", q):
            topic = f"{focus[0]} {stripped(text)}"
            return replace(intent, subject=topic, text=f"Explain {topic} in one sentence.", evidence=focus[1])
        return intent

    def accept(self, intent, number, result, emit):
        reply = result.reply
        if result.status == "offer":
            self.waiting = Waiting("offer", "Google", intent.subject, intent.mode, self.clock() + 45)
        self.last = (intent.subject, intent.provider, intent.mode, reply if reply.sources or reply.images else None, number)
        emit("research.outcome", status=result.status, query=intent.subject, provider=intent.provider,
             ids=[s["id"] for s in reply.sources + reply.images])
        return reply

    def reference(self, action, emit):
        if not self.last or not self.last[3]:
            emit("tool.decision", action="none")
            return Reply("I have no verified links for that yet. What should I search for?")
        _, _, _, old, number = self.last
        emit("tool.decision", action=action, referenced_turns=[number])
        if action in ("first", "second"):
            index = int(action == "second")
            if len(old.sources) <= index:
                return Reply(f"I don't have a {action} written source.")
            s = old.sources[index]
            spoken = first_sentence(s["snippet"])
            return Reply(spoken, f"{spoken} [{s['id']}]", sources=[s])
        if action in ("table", "reverse"):
            table = old.table or source_table(old.sources)
            if not table["rows"]:
                return Reply("I need written evidence to create a table.")
            if action == "reverse":
                table = dict(table, rows=table["rows"][::-1])
                self.last = (*self.last[:3], replace(old, table=table), number)
            spoken = ("I've reversed the row order." if action == "reverse" else
                      f"The table has {len(table['rows'])} source rows." if len(table["rows"]) != 1 else
                      "The table shows the one source I found.")
            return Reply(spoken, old.text, old.sources, table, old.images)
        return Reply("Here are the references from the previous search.", sources=old.sources, images=old.images)
