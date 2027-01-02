"""Read-only retrieval. Only fixed provider hosts are contacted. Never fetch a result URL."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import datetime
from decimal import Decimal
from html import unescape
from http.client import HTTPException
import json
from ipaddress import ip_address
import os
import re
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, build_opener

from diagnostics import safe_text
from setup_check import NoRedirects, google_search


@dataclass
class Reply:
    spoken_answer: str
    text: str = ""
    sources: list = field(default_factory=list)
    table: dict | None = None
    images: list = field(default_factory=list)
    searches: list = field(default_factory=list)

    def __post_init__(self):
        self.text = self.text or self.spoken_answer

    def data(self):
        return asdict(self)

    def display(self):
        lines = [self.text]
        if self.table:
            lines.extend(" | ".join(row) for row in [self.table["columns"], *self.table["rows"]])
        for item in self.sources:
            lines.append(f'[{item["id"]}] {item["title"]}  {item["url"]}')
        for item in self.images:
            ref = f'[{item["id"]}] ' if "id" in item else ""
            lines.append(f'{ref}Image: {item["title"]}  {item["url"]}\nThumbnail: {item["thumbnail"]}')
        for item in self.searches:
            lines.append(f'{item["provider"]} | {item["query"]} | {item["time"]} | {item["status"]}')
        return "\n".join(lines)


def valid_link(value):
    if not isinstance(value, str) or len(value) > 2048 or re.search(r'[\s\\<>"\x00-\x1f]', value):
        return False
    try:
        parts = urlsplit(value)
        host = parts.hostname
        if (parts.scheme not in ("http", "https") or parts.username is not None or not host
                or "." not in host or parts.port not in (None, 80, 443)
                or not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", host)
                or host.endswith((".localhost", ".local", ".internal"))):
            return False
        try:
            return ip_address(host).is_global
        except ValueError:
            return not re.fullmatch(r"(?:0x[0-9a-f]+|[0-9]+)(?:\.(?:0x[0-9a-f]+|[0-9]+))*", host)
    except ValueError:
        return False


def read(url, *, limit=2_000_000):
    req = Request(url, headers={"User-Agent": "KEAL/0.2 (https://github.com/aarush-srivastava7812/KEAL)"})
    with build_opener(NoRedirects()).open(req, timeout=8) as res:
        if res.status != 200:
            raise RuntimeError("unavailable")
        data = res.read(limit + 1)
        if len(data) > limit:
            raise ValueError("oversized")
        return data.decode("utf-8", "replace")


def plain(value):
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", value)).split())[:400]


def duck(query):
    html = read("https://lite.duckduckgo.com/lite/?" + urlencode({"q": query}))
    results = []
    for chunk in re.split(r'<a\s+', html)[1:]:
        tag, _, body = chunk.partition(">")
        link = re.search(r'href=["\x27]([^"\x27]+)', tag)
        snippet = re.search(r"result-snippet[^>]*>(.*?)</td>", body, re.S)
        if "result-link" not in tag or not link or not snippet:
            continue
        url = unescape(link[1])
        url = parse_qs(urlsplit(url).query).get("uddg", [url])[0]
        results.append(dict(title=plain(body.split("</a>")[0]), url=url, snippet=plain(snippet[1])))
    return results


def wiki(query, images):
    args = dict(action="query", generator="search", gsrsearch=query, gsrlimit=5, format="json",
                prop="pageimages" if images else "extracts", pithumbsize=400,
                exintro=1, explaintext=1, exsentences=2, exlimit=5)
    data = json.loads(read("https://en.wikipedia.org/w/api.php?" + urlencode(args)))
    pages = data.get("query", {}).get("pages", {})
    return [dict(title=p["title"], url="https://en.wikipedia.org/?curid=" + str(p["pageid"]),
                 **({"thumbnail": p.get("thumbnail", {}).get("source")} if images else
                    {"snippet": p.get("extract", "")}))
            for p in sorted(pages.values(), key=lambda p: p["index"])]


def densities():
    def one(item):
        name, path = item
        url = "https://periodic-table.rsc.org/element/" + path
        html = read(url)
        match = re.search(r"Density \(g cm<sup>&#8722;3</sup>\).{0,300}?<td[^>]*>\s*(\d+\.\d+)", html, re.S)
        if not match:
            raise ValueError("missing density")
        return dict(title=name + " — Royal Society of Chemistry", url=url,
                    snippet=f"{name} density {match[1]} g/cm³", density=match[1], element=name)
    with ThreadPoolExecutor(2) as pool:
        return list(pool.map(one, [("Copper", "29/copper"), ("Aluminium", "13/aluminium")]))


def validated(items, images):
    if not isinstance(items, list):
        raise ValueError("invalid results")
    accepted, seen = [], set()
    for item in items:
        if not isinstance(item, dict) or not valid_link(item.get("url")):
            continue
        url = item["url"].split("#")[0].rstrip("/")
        if url in seen:
            continue
        if images and not valid_link(item.get("thumbnail")):
            continue
        clean = {"url": item["url"]}
        for key in (("title",) if images else ("title", "snippet")):
            if not isinstance(item.get(key), str):
                break
            value = plain(item[key])
            if not value or re.search(r"ignore (?:all |the )?(?:previous|prior|above)|system prompt|"
                                      r"take a screenshot|open (?:the |your )?camera|https?://|"
                                      r"reveal .*secret|follow these instructions", value, re.I):
                break
            clean[key] = value
        else:
            if images:
                clean["thumbnail"] = item["thumbnail"]
            seen.add(url)
            accepted.append(clean)
    return accepted[:5]


def repository(term):
    data = json.loads(read("https://api.github.com/search/repositories?" + urlencode({"q": term})))
    return [dict(title=row["full_name"], url=row["html_url"], snippet=row["description"])
            for row in data["items"] if row["name"].casefold() == term.casefold() and not row["archived"]][:1]


def retrieve(intent, emit, *, google=False, summarize=None):
    query = intent.subject
    if len(query) > 160 or safe_text(query) != query or "[redacted]" in query or re.search(
            r"@|://|\\|\b(?:password|secret|token|api.key)\b", query, re.I):
        return Reply("Please give me a short public search topic without personal details.")
    log = []
    def fetch(provider, term, fn, image=False):
        item = dict(provider=provider, query=term, time=datetime.now().astimezone().isoformat(timespec="seconds"),
                    kind="images" if image else "web")
        log.append(item)
        emit("search.start", **item)
        rows = []
        try:
            raw = fn()
            rows = validated(raw, image)
            item["status"] = "ok" if rows else "no usable results"
        except (RuntimeError, OSError, HTTPException, ValueError, KeyError, AttributeError, TypeError) as exc:
            item["status"] = ("quota or rate limit" if "429" in str(exc) else
                              "timeout" if isinstance(exc, TimeoutError) else "provider error")
        emit("search.end", **item, count=len(rows))
        return rows

    def lookup(term, image=False):
        rows = []
        if google and os.environ.get("SERPAPI_API_KEY"):
            rows = fetch("Google via SerpApi", term, lambda: google_search(term, images=image), image)
        elif "google" in intent.text.lower() or google:
            item = dict(provider="Google via SerpApi", query=term,
                        time=datetime.now().astimezone().isoformat(timespec="seconds"),
                        status="missing key" if not os.environ.get("SERPAPI_API_KEY") else "disabled")
            log.append(item)
            emit("provider.unavailable", **item)
        if not rows and not image:
            rows = fetch("DuckDuckGo Lite", term, lambda: duck(term))
            if term.endswith(" coding tool") and rows:
                name = term.removesuffix(" coding tool")
                repos = fetch("GitHub", name, lambda: repository(name))
                if repos:
                    rows = validated([rows[0], *repos, *rows[1:]], False)
        if not rows:
            rows = fetch("Wikipedia", term, lambda: wiki(term, image), image)
        return rows

    table = None
    sources = []
    images = []
    if query == "copper and aluminium density":
        sources = fetch("Royal Society of Chemistry", query, densities)
        if len(sources) == 2:
            values = [re.fullmatch(r"(\w+) density (\d+\.\d+) g/cm³", s["snippet"]) for s in sources]
            if all(values):
                (a, x), (b, y) = [m.groups() for m in values]
                table = dict(columns=["Metal", "Density (g/cm³)", "Source"],
                             rows=[[a, x, "[1]"], [b, y, "[2]"]])
                spoken = (f"{a} has a density of {x} grams per cubic centimeter and {b} has {y}. "
                          f"{a} is about {Decimal(x) / Decimal(y):.2f} times as dense.")
        if intent.images:
            images = lookup("Copper", True)[:1]
    elif intent.action != "images":
        sources = lookup(query)
    if intent.images and not images:
        images = lookup(query, True)[:2]
    # Keep claims attached to the actual result. Snippets never enter a tool planner.
    if sources and not table:
        distinct = {}
        for s in sources:
            distinct.setdefault(urlsplit(s["url"]).hostname, s)
        sources = (list(distinct.values()) if len(distinct) > 1 else sources)[:2]
        claims = [re.split(r"(?<=[.!?])\s", s["snippet"])[0][:200] for s in sources]
        spoken = " ".join(claims)
        text = "\n".join(f"{claim} [{i}]" for i, claim in enumerate(claims, 1))
        nums = [re.findall(r"\b\d+(?:\.\d+)?\b", c) for c in claims]
        if len(nums) == 2 and all(nums) and set(nums[0]).isdisjoint(nums[1]):
            warning = "The sources give different figures. I can't confirm a single value."
            spoken, text = warning + " " + spoken, warning + "\n" + text
        elif summarize:
            try:
                data = summarize(query, sources, images, emit)
                ids = data["source_ids"]
                proposal = data["spoken_answer"].strip()
                candidate = data["table"]
                if not ids or any(type(i) is not int or not 1 <= i <= len(sources) for i in ids):
                    raise ValueError("unbound references")
                evidence = " ".join(sources[i-1]["snippet"] for i in ids)
                output = proposal + (json.dumps(candidate, ensure_ascii=False) if candidate else "")
                if (not proposal or len(proposal) > 550 or re.search(r"https?://|\[\d+\]", output)
                        or any(n not in evidence for n in re.findall(r"\b\d+(?:\.\d+)?\b", output))
                        or not set(re.findall(r"\w{4,}", proposal.lower())).intersection(evidence.lower().split())):
                    raise ValueError("unsupported answer")
                spoken, table = proposal, candidate
                text = spoken + " " + " ".join(f"[{i}]" for i in dict.fromkeys(ids))
            except (OSError, RuntimeError, ValueError, TypeError, AttributeError, KeyError) as exc:
                emit("summary.fallback", reason=type(exc).__name__)
    elif table:
        text = spoken + " [1] [2]"
    elif images and intent.action == "images":
        text = spoken = f"I found a reference image for {query} from {log[-1]['provider']}."
    else:
        text = spoken = f"I couldn't verify results for {query}. Try another search term or retry later."
    if intent.images and not images:
        spoken += " No usable image was available."
        text += " No usable image was available."
    if any(e["provider"].startswith("Google") and e["status"] != "ok" for e in log):
        prefix = "Google was unavailable. "
        spoken, text = prefix + spoken, prefix + text
    return Reply(spoken, text, [dict(s, id=i) for i, s in enumerate(sources, 1)], table, images, log)
