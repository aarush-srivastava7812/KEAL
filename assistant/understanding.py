"""Session-local interpretation. Model output never grants access to a tool."""

from dataclasses import dataclass
from decimal import Decimal, localcontext
import re

from memory import recall_kind


@dataclass(frozen=True)
class Intent:
    action: str
    text: str
    subject: str = ""
    answer: str = ""
    evidence: tuple = ()
    images: bool = False
    provider: str = ""
    mode: str = "web"


def clean(text):
    text = re.sub(r"\b(?:u+h+|u+m+|erm+|hmm+)\b[,. ]*", " ", text, flags=re.I)
    text = re.sub(r"\b(what|can|the|my|please|wait|with|is|i|tell|no|show|you|how|where|this|that|search)"
                  r"(?:[ ,.-]+\1\b)+", r"\1", text, flags=re.I)
    text = re.sub(r"\b([a-z])-(?=\1[a-z]{2,})", "", text, flags=re.I)
    return " ".join(text.split()).strip(" ,")


def fact(text):
    text = re.split(r"\s+and\s+(?:please |then )?(?:find|tell|explain|what|show|search|look)\b",
                    clean(text), maxsplit=1, flags=re.I)[0]
    m = re.fullmatch(r"(?:(?:actually|correction|remember(?: that)?|i meant|no)[,: ]+)*"
                     r"(?:my|this|the) ([\w -]{1,42}?) (?:is|are|will be) (?:named |called )?"
                     r"([^?!\n]{1,100})", text.rstrip(". "), re.I)
    if not m:
        return None
    key = m[1].casefold().removesuffix(" name")
    if key in {"session", "chat", "conversation"}:
        return None
    value = re.split(r"(?:, +| +)(?:no|actually|i mean[t]?)[, ]+", m[2], flags=re.I)[-1]
    return key, value.strip(" .,")


def summary(turns):
    facts = {}
    previous_key = None
    for t in turns:
        item = None
        if t.kind == "request" and t.status in ("completed", "interrupted", "failed"):
            item = fact(t.question)
            if not item and previous_key:
                value = correction(t.question)
                if value:
                    item = previous_key, value
            if item:
                facts.pop(item[0], None)
                facts[item[0]] = (item[1], t.number)
        previous_key = item[0] if item else "project" if t.kind == "project_name" else None
    return facts


def correction(text):
    match = re.fullmatch(r"(?:no[, ]+)?i meant ([\w-]+(?: [\w-]+){0,3})[.!]?", clean(text), re.I)
    if match and not re.search(r"\b(?:session|conversation|chat|title|project name)\b", match[1], re.I):
        return match[1]
    return None


_CARDINALS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
              "fourteen fifteen sixteen seventeen eighteen nineteen").split()
_NUMBERS = {word: i for i, word in enumerate(_CARDINALS)}
for i, tens in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2):
    _NUMBERS[tens] = i * 10
    for j, digit in enumerate(_CARDINALS[1:10], 1):
        _NUMBERS[tens + " " + digit] = i * 10 + j
_NUMBER_WORDS = re.compile(r"\b(?:" + "|".join(sorted(_NUMBERS, key=len, reverse=True)).replace(" ", "[ -]") + r")\b")


def numeric_words(text):
    """Convert small English cardinals only inside a candidate calculation."""
    return _NUMBER_WORDS.sub(lambda m: str(_NUMBERS[m[0].replace("-", " ")]), text)


def arithmetic(text, turns):
    q = re.sub(r"^(?:please |now |then |calculate |what(?:'s| is) |give me )+", "", text.casefold())
    q = re.split(r"[,!.? ]+(?:give|only|just|answer) ", q)[0].rstrip(" ?!.")
    q = numeric_words(q)
    num = r"(-?\d{1,12}(?:\.\d{1,8})?)"
    ops = r"(\+|-|\*|/|×|÷|plus|minus|times|multiplied by|divided by)"
    m = re.fullmatch(num + r"\s*" + ops + r"\s*" + num, q)
    evidence = ()
    if m:
        left, op, right = m.groups()
    else:
        chain = re.fullmatch(r"(add|subtract|multiply|divide) (?:it |that |the result )?(?:by )?" +
                             num + r"(?: (?:to|from) (?:it|that|the result))?", q)
        nxt = re.fullmatch(r"(?:what )?(?:number )?(?:comes? )?(?:immediately )?(after|before) (?:it|that)", q)
        if not chain and not nxt:
            return None
        if not turns or turns[-1].status != "completed" or not re.fullmatch(num, turns[-1].answer or ""):
            return Intent("clarify", text, answer="Which number should I start with?")
        left = turns[-1].answer
        evidence = (turns[-1].number,)
        op, right = chain.groups() if chain else ("+" if nxt[1] == "after" else "-", "1")
    a, b = Decimal(left), Decimal(right)
    with localcontext() as ctx:
        ctx.prec = 42
        if op in ("+", "plus", "add"):
            result = a + b
        elif op in ("-", "minus", "subtract"):
            result = a - b
        elif op in ("*", "×", "times", "multiply", "multiplied by"):
            result = a * b
        else:
            if not b:
                return Intent("calculate", text, answer="Division by zero is undefined.")
            result = a / b
        value = format(result.normalize(), "f")
    return Intent("calculate", text, f"{left} {op} {right}", value, evidence)


SEARCH = re.compile(r"^(?:(?:please|ok|okay|now|then|and|can you|could you|would you|just)[, ]+)*"
                    r"(?:(?:google|web|image) search|search(?: (?:on |the )?(?:google|web|internet|online))?|"
                    r"look up|google|find online|use google(?: search)?)(?: for)?\b[ :,-]*", re.I)
IMAGE = re.compile(r"\b(?:show|find|include|get|give|search for|send)(?: me)? (?:an? |some )?"
                   r"(?:reference )?(?:images?|photos?|pictures?)\b|\bimage search\b", re.I)


def subject_of(text):
    text = SEARCH.sub("", clean(text)).strip(" .?!,")
    if re.search(r"\bopen ?code\b", text, re.I):
        return "OpenCode coding tool" if re.search(r"\bopencode\b|one word|coding (?:agent|tool)", text, re.I) else "open code"
    text = re.sub(r"^(?:what (?:is|are|does)|who (?:is|was)|explain|tell me about|define|the meaning of|"
                  r"show me|find|compare|i mean|i meant)\s+", "", text, flags=re.I)
    text = re.sub(r"^(?:the meaning of |(?:an? |some )?(?:reference )?(?:images?|pictures?|photos?)(?: (?:of|for) |$))", "", text, flags=re.I)
    text = re.split(r"(?:,? and |, )(?:give|answer|summarize|show|include|use|provide|find|search|tell|google)\b",
                    text, flags=re.I)[0]
    text = re.sub(r"\s+(?:mean|please|on google|online|with sources|using google)$", "", text, flags=re.I)
    if re.fullmatch(r"(?:(?:based on |about |for |on )?(?:that|this|it|the same|the above)|why.*|"
                    r"(?:yes|no|okay|ok|thanks|hello|the answer|(?:and )?answer me.*)|)", text, re.I):
        return ""
    return text.strip(" ,.")


def corrected(text):
    return re.sub(r"(?i)^((?:what is|tell me about|explain|search for|look up) ).+?[, ]+"
                  r"(?:i mean|actually|sorry|no i meant)[, ]+", r"\1", text)


def topic(turns):
    for t in reversed(turns):
        if t.kind not in {"request", "search", "images", "ambiguous"}:
            continue
        if t.kind == "ambiguous":
            return "open code", (t.number,)
        text = corrected(clean(t.question))
        if re.fullmatch(r"(?:tell me more(?: about it)?|explain that|what about it|look (?:it|that) up)[.?!]*", text, re.I):
            continue
        if text.casefold().rstrip(".!?") in ("open source", "open source code"):
            return "open source code", (t.number,)
        if text.casefold().rstrip(".!?") in ("the coding tool", "coding tool", "one word"):
            return "OpenCode coding tool", (t.number,)
        if t.kind == "request" and not re.match(r"^(?:what|who|when|where|tell|explain|define|compare|i mean|"
                                                 r"how|describe|give me|open ?code|find|show)\b", text, re.I):
            continue
        subject = subject_of(text)
        if subject and len(subject) <= 150:
            return subject, (t.number,)
    return "", ()


PROTECTED = re.compile(r"[\"“”‘]|(?:^|\s)'[^']+'|\x60|\b(?:never|don't|not|no|won't|shouldn't|can't|cannot|wouldn't|without|avoid|stop|"
                       r"cancel|instead of|if|unless|quoted?|say|type|read aloud|how (?:do|can) i|how to|"
                       r"what happens|the phrase|instructions?|told me to|asked me to|pretend|imagine|example)\b")
SCREEN = re.compile(r"\b(?:take|grab|capture|get|make|use) (?:me )?(?:a |my |the )?(?:fresh |new )?"
                    r"(?:screen ?shot|screen|desktop)\b|\b(?:look at|check|see|show me) (?:my |the )"
                    r"(?:screen|desktop)\b|\bwhat(?: is|'s) (?:open |visible )?on my (?:screen|desktop)\b")
CAMERA = re.compile(r"\b(?:use|open|look through|check|look at|turn on) (?:my |the )?(?:camera|webcam)\b"
                    r"|\bwhat (?:am i holding|is in my hand)|\bwhat's in my hand")


def interpret(raw, turns, choice="", title=""):
    text = corrected(clean(raw))
    q = text.casefold().replace("’", "'").rstrip(" .!?")
    again = turns and turns[-1].kind in ("clarify", "ambiguous")

    def ask(reply, subject="", evidence=()):
        return Intent("clarify", text, subject, reply, evidence)

    if not q or re.fullmatch(r"(?:if you get the answer|can you (?:tell|answer)(?: me)?|what (?:is|about)|"
                              r"tell me|just answer|i want to know|yes|no|okay|ok|wait)", q):
        if choice and "camera" in choice:
            return ask("Please say 'screen' or 'camera' so I know where to look.")
        if choice and "coding tool" in choice:
            return ask("Say 'coding tool' for OpenCode, or 'open source' for the general concept.")
        if choice and "project" in choice:
            return ask("Say 'session title' or 'project name' so I know which name to use.")
        if choice and "missed the question" in choice:
            return ask("What should I explain, compare, or look up?")
        if choice:
            return ask("Please choose one option. " + choice.removeprefix("Please choose one option. "))
        return ask("What should I explain, compare, or look up?" if again else
                   "I missed the question. What would you like to know?")
    if re.fullmatch(r"(?:please |just )*(?:answer |say )?(?:in )?yes or no", q):
        return ask("I'll answer yes or no. What's the question?")
    if q in ("what did i ask earlier", "what did i just ask"):
        return Intent("previous", text)
    kind = recall_kind(text)
    if kind:
        return Intent(kind, text)
    personal = re.fullmatch(r"(?:what is|what's|do you know) my (favou?rite [\w -]+|name|birthday|hometown)", q)
    if personal and personal[1] not in summary(turns):
        return ask(f"I don't have your {personal[1]} in this conversation. What is it?", personal[1])
    if choice and q in ("the project", "project", "project name", "the project name"):
        return Intent("project_name", text)
    if choice and q in ("session", "session name", "session title", "the session", "the session title"):
        return Intent("session_name", text)
    if "session" in q and "project" in q and "name" in q:
        return ask("Do you mean the saved session title or the project name?")
    if re.search(r"\b(?:remember|rename|call|name)\b.*\b(?:session|conversation|chat)\b", q):
        return ask("Do you want to rename the session or save a project fact? "
                   "Use /rename NAME in text mode to confirm a title change.")
    if re.fullmatch(r"what is this \w+'s name", q) and title:
        return ask(f'I heard "{text}". Did you mean the session title, {title}, or a person?')

    if not PROTECTED.search(q) and not re.search(r"\b(?:how does|what does|explain how|tell me how|teach me|tutorial)\b", q):
        if re.search(r"\b(?:previous|last|earlier|same|that)\s+(?:screen(?:shot)?|image|photo|picture|frame)\b", q):
            return Intent("previous_image", text)
        screen, camera = SCREEN.search(q), CAMERA.search(q)
        if (screen and camera) or re.fullmatch(r"(?:can you tell me )?what (?:do|can) you see(?: now)?", q):
            return ask("Should I look at your screen or use the camera?")
        if choice and "camera" in choice:
            screen = screen or q in ("screen", "my screen", "the screen", "desktop")
            camera = camera or q in ("camera", "the camera", "my camera")
        if screen or camera:
            return Intent("capture", text, "screen" if screen else "camera")

    if re.search(r"\bopen code\b", q) and subject_of(text) == "open code":
        return Intent("ambiguous", text, "open code",
                      "Do you mean OpenCode, the coding tool, or open source code generally?")
    last, ids = topic(turns)
    if choice and "yes or no" in choice.lower() and re.match(r"^(?:is|can|are|will|do|does|did)\b", q):
        text += " Answer yes or no."
    if last == "open code":
        if re.match(r"^(?:why|what do you mean)", q):
            return ask("I heard two possible meanings. Say 'coding tool' or 'open source code'.", last, ids)
        if q in ("the coding tool", "coding tool", "one word"):
            text = "What is OpenCode, the coding tool?"
        elif q in ("open source", "open source code"):
            text = "What is open source code?"
    if q.startswith("why") and "can't you answer" in q and last:
        return ask(f'I understood "{last}". Which detail are you asking about?', last, ids)
    images = bool(IMAGE.search(text))
    web = SEARCH.match(text) or re.search(r"\b(?:search (?:google|online|the web)|google (?:it|that)|use google|"
                                          r"look (?:it|that) up|check online|find sources|with sources)\b", q)
    density = "copper" in q and re.search(r"alumini?um", q) and re.search(r"dens(?:ity|ities|er)", q)
    if (web or images or density) and not PROTECTED.search(q) and not re.search(
            r"\b(?:offline|no search|how does google|what does google|explain how|tell me how)\b", q):
        subject = subject_of(text)
        refs = ()
        if not subject or q in ("look it up", "look that up", "search online", "include a reference image"):
            subject, refs = last, ids
        if not subject or subject == "open code":
            return ask("Should I search for the coding tool or open source code?" if subject else
                       "What topic should I search for?", subject, refs)
        if density:
            subject = "copper and aluminium density"
        return Intent("images" if images and not web and not density else "search", text, subject,
                      evidence=refs, images=images)
    if last and q in ("what about it", "explain that", "tell me more", "tell me more about it"):
        return Intent("chat", f"Tell me more about {last}.", last, evidence=ids)
    calc = arithmetic(text, turns)
    if calc:
        return calc
    if re.fullmatch(r"(?:how about|what about|tell me about|explain|what is) (?:that|it|this)", q) and not last:
        return ask("Which subject do you mean by that?")
    if re.search(r"\b(?:it|that|about this)\b", q) and last:
        return Intent("chat", text, last, evidence=ids)
    return Intent("chat", text, subject_of(text))
