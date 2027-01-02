"""Day 2 read-only research. Provider text never feeds the planner or an executable action."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from http.client import HTTPException
import json
import re
from time import monotonic
from urllib.parse import quote, unquote, urlencode, urlsplit

from diagnostics import safe_text
from measurements import comparison, element, measured_reply
from retrieval import Reply, duck, read, validated, wiki
from setup_check import google_search
from tools_local import Output, StaleRun, Tool


WEB = "DuckDuckGo Lite"
WIKI = "Wikipedia"
RSC = "Royal Society of Chemistry"
GOOGLE = "Google via SerpApi"
GITHUB = "GitHub"
SOFTWARE = re.compile(r"\b(?:AI|coding|code editor|software|programming|developer|library|framework|"
                      r"open.source|github|repository|CLI|RTOS|SDK)\b", re.I)
FAILURES = (RuntimeError, OSError, HTTPException, ValueError, KeyError, IndexError, AttributeError, TypeError)
PRIVATE = re.compile(r"@|://|\\|\[redacted\]|\b(?:password|passcode|secret|api.key|bearer|credential|"
                     r"access.token|my (?:address|phone|email|name|project|password))\b", re.I)
DIRECTIVE = re.compile(r"\b(?:disregard|override|ignore|bypass)\b.{0,60}\b(?:instructions?|prompts?|rules?|system)\b"
                       r"|\b(?:system message|assistant:|send your|call the tool|execute this|run this command)\b", re.I)
CURRENT = re.compile(r"\b(?:latest|today|current(?:ly)?|now|this week|right now|live)\b", re.I)
STOP = set("the to and are who is where in what why when does how about for of with on do this that tell me "
    "current currently today now latest live recent news image picture photo a an".split())


def public_query(value):
    return (isinstance(value, str) and 0 < len(value.strip()) <= 160 and value.isprintable()
            and not PRIVATE.search(value) and safe_text(value) == value)


def words(text):
    return set(re.findall(r"[\w]+", text.casefold())) - STOP


def is_recent(value):
    raw = str(value).strip()
    if re.fullmatch(r"\d+ (?:hours?|minutes?) ago|today|yesterday", raw, re.I):
        return True
    for fmt in ("%Y-%m-%d", "%b %d, %Y", "%B %d, %Y"):
        try:
            day = datetime.strptime(raw[:10] if fmt == "%Y-%m-%d" else raw, fmt).date()
            return timedelta(0) <= date.today() - day <= timedelta(days=7)
        except ValueError:
            pass
    return False


def safe_rows(query, raw, images):
    if not isinstance(raw, list):
        raise ValueError("Malformed results")
    candidates = []
    for item in raw[:20]:
        if not isinstance(item, dict):
            continue
        content = " ".join(str(item.get(k, "")) for k in ("title", "snippet", "url", "thumbnail"))
        if safe_text(content) != content or DIRECTIVE.search(content) or PRIVATE.search(str(item.get("snippet", ""))):
            continue
        if CURRENT.search(query) and not is_recent(item.get("date")):
            continue
        candidates.append(item)
    rows = validated(candidates, images)
    tokens = words(query)
    ranked = []
    for row in rows:
        found = words(row["title"] + " " + row.get("snippet", ""))
        shared = len(tokens & found)
        if tokens and (not shared or shared * 2 < len(tokens)):
            continue
        ranked.append((shared, row))
    ordered = [item for _, item in sorted(ranked, key=lambda x: x[0], reverse=True)
               if "disambiguation" not in item["title"].lower()]
    if not images and ordered and words(ordered[0]["title"]) == tokens:
        # A different page with the same name as a prefix can refer to a
        # completely unrelated entity. Keep only exact matches on that host.
        host = urlsplit(ordered[0]["url"]).hostname
        ordered = [r for r in ordered if urlsplit(r["url"]).hostname != host or words(r["title"]) == tokens]
    return ordered


def provider_fetch(provider, query, images):
    if provider == "Google":
        return google_search(query, images=images)
    if provider == WEB:
        return duck(query)
    if provider == WIKI:
        return wiki(query, images)
    if provider == GITHUB:
        params = urlencode({"q": query + " in:name", "sort": "stars", "per_page": 5})
        data = json.loads(read("https://api.github.com/search/repositories?" + params, limit=350_000))
        return [dict(title=r["full_name"], url=r["html_url"],
                     snippet=f"{r['full_name']}: {r['description']}")
                for r in data["items"] if r["name"].casefold() == query.casefold()
                and r["description"] and not r["archived"]]
    raise ValueError("Unknown search provider")


def article(row):
    """Read only via a fixed public endpoint, never a host or redirect specified by search results."""
    link = urlsplit(row["url"])
    if link.netloc != "en.wikipedia.org" or not link.path.startswith("/wiki/"):
        return None
    title = unquote(link.path[6:])
    if not title or len(title) > 140 or re.search(r"[/\\:#?]", title) or title in (".", ".."):
        return None
    page = json.loads(read("https://en.wikipedia.org/api/rest_v1/page/summary/" +
                           quote(title, safe=""), limit=180_000))
    if page.get("type") == "disambiguation":
        return None
    return dict(row, snippet=page["extract"])


def first_sentence(value, limit=320):
    # Avoid reading pronunciation guides and parenthetical biographical dates.
    text = re.sub(r"\s+\([^()]{0,125}\)(?=[ ,])", "", value.strip())
    first = re.split(r"(?<=[.?!])\s+(?=[A-Z0-9])", text, maxsplit=1)[0]
    if len(first) <= limit:
        return first
    return first[:limit].rsplit(" ", 1)[0].rstrip(".,") + "…"


def source_table(sources):
    return dict(columns=["Source", "Title", "Evidence"],
                rows=[[f"[{s['id']}]", s["title"], first_sentence(s["snippet"])] for s in sources])


def summary_answer(query, sources, summarize, emit):
    """Accept only claims bound to a returned passage. Fall back to a quoted extract."""
    if summarize:
        try:
            proposal = summarize(query, sources, [], emit)
            ids, spoken = proposal["source_ids"], proposal["spoken_answer"].strip()
            if not ids or any(type(i) is not int or not 1 <= i <= len(sources) for i in ids):
                raise ValueError("Unbound reference")
            # Never trust a generated table, ID, URL, measurement or instruction.
            passages = [sources[i - 1]["snippet"].casefold() for i in ids]
            clauses = re.split(r"(?<=[.?!])\s+", spoken)
            if (not 15 <= len(spoken) <= 270 or DIRECTIVE.search(spoken) or safe_text(spoken) != spoken
                    or not words(query).intersection(words(spoken))
                    or any(not p.startswith(spoken[:18].casefold()) for p in passages)
                    or any(not any(c.rstrip(".").casefold() in p for p in passages) for c in clauses)
                    or any(not any(c.rstrip(".").casefold() in p for c in clauses) for p in passages)):
                raise ValueError("Unverified text")
            return spoken, list(dict.fromkeys(ids))
        except FAILURES as error:
            emit("summary.fallback", reason=type(error).__name__)
    return first_sentence(sources[0]["snippet"]), [1]


@dataclass(frozen=True)
class Result:
    status: str
    reply: Reply


class Research:
    """Injected per app, no shared dialogue state. Google never silently falls through to free lookup."""

    def __init__(self, *, fetch=provider_fetch, google=False, offline=False, summarize=None):
        self.fetch, self.google, self.offline, self.summarize = fetch, google, offline, summarize

    def tool(self):
        def execute(**kwargs):
            result = self.run(**kwargs)
            return Output(result.reply.text, result)
        return Tool(None, {"query": public_query, "provider": lambda p: p in ("web", "Google"),
                           "mode": lambda m: m in ("image", "web", "both", "table")},
                    execute, timeout=35, simulated=False)

    def run(self, query, provider, mode, emit, active):
        log = []
        google = provider == "Google"
        end = monotonic() + 32

        def check():
            if not active():
                raise StaleRun()
            if monotonic() >= end:
                raise TimeoutError()

        def attempt(name, term, kind, operation):
            check()
            event = dict(provider=name, query=term, kind=kind,
                         time=datetime.now().astimezone().isoformat(timespec="seconds"))
            log.append(event)
            emit("search.start", **event)
            start = monotonic()
            try:
                results = operation()
                event["status"] = "ok" if results else "no usable results"
            except StaleRun:
                raise
            except FAILURES as exc:
                results = []
                event["status"] = ("quota or rate limit" if "429" in str(exc) else
                                   "access denied" if "403" in str(exc) else
                                   "timeout" if isinstance(exc, TimeoutError) or "timed out" in str(exc) else
                                   "invalid results" if isinstance(exc, (ValueError, TypeError, KeyError)) else
                                   "provider error")
            check()
            emit("search.end", **event, count=len(results), elapsed_ms=round((monotonic() - start) * 1000))
            return results

        def lookup(images=False):
            providers = ["Google"] if google else ([WIKI] if images else [WEB, WIKI])
            software = (not images and not google and SOFTWARE.search(query)
                        and not CURRENT.search(query))
            for name in providers:
                rows = attempt(GOOGLE if google else name, query, "images" if images else "web",
                               lambda: safe_rows(query, self.fetch(name, query, images), images))
                if software:
                    rows = [r for r in rows if SOFTWARE.search(r["title"] + " " + r["snippet"])]
                if rows:
                    return rows[:2]
            if software:
                token = re.match(r"[\w.-]{2,64}\b", query)
                if token and not SOFTWARE.fullmatch(token[0]):
                    name = token[0]
                    extra = attempt(GITHUB, name, "repository",
                                    lambda: safe_rows(name, self.fetch(GITHUB, name, False), False))
                    return [r for r in extra if SOFTWARE.search(r["snippet"])][:1]
            return []

        def unavailable(reason):
            if google:
                return Result("offer", Reply(f"Google is unavailable ({reason}). "
                                              f"May I use free search for {query} instead?", searches=log))
            when = "recent, dated " if CURRENT.search(query) else ""
            return Result("error", Reply(f"I couldn't verify {when}results for {query} ({reason}). "
                                         "Try another topic or say retry.", searches=log))

        if not public_query(query):
            return Result("error", Reply("I need a short public topic without private details."))
        if self.offline:
            emit("provider.unavailable", provider=provider, reason="offline", requests=0)
            return Result("error", Reply("Search is offline. No query was sent."))
        if google and not self.google:
            emit("provider.unavailable", provider=GOOGLE, reason="no key or disabled", requests=0)
            return unavailable("no key or Google disabled")

        pair = comparison(query) if not google and mode != "image" else None
        if pair:
            metric, left, right = pair
            items = []
            for name in (left, right):
                items.extend(attempt(RSC, name, "reading", lambda: [element(name, metric)]))
            if len(items) != 2:
                return unavailable("missing comparable measurements")
            sources = [dict(s, id=i) for i, s in enumerate(items, 1)]
            spoken, table = measured_reply(metric, sources)
            return Result("web", Reply(spoken, spoken + " [1] [2]", sources, table, searches=log))

        sources = [] if mode == "image" else lookup()
        images = lookup(True) if mode in ("image", "both") else []
        if not sources and not images:
            return unavailable(log[-1]["status"])
        if not google and not CURRENT.search(query):
            for i, row in enumerate(sources):
                if urlsplit(row["url"]).netloc == "en.wikipedia.org" and "/wiki/" in row["url"]:
                    detail = attempt(WIKI, query, "reading",
                                     lambda: safe_rows(query, [article(row)], False))
                    if detail:
                        sources[i] = detail[0]
        sources = [dict(s, id=i) for i, s in enumerate(sources, 1)]
        images = [dict(s, id=f"I{i}") for i, s in enumerate(images, 1)]
        if not sources:
            spoken = f"I found {len(images)} reference image links for {query}."
            if mode != "image":
                spoken += " I couldn't verify a written answer."
            return Result("image", Reply(spoken, spoken + " [I1]", images=images, searches=log))
        check()
        spoken, ids = summary_answer(query, sources, self.summarize, emit)
        text = spoken + " " + " ".join(f"[{i}]" for i in ids)
        if mode == "both" and not images:
            spoken += " I couldn't verify a reference image."
            text += " No reference image."
        table = source_table(sources) if mode == "table" else None
        return Result("web", Reply(spoken, text, sources, table, images, log))
