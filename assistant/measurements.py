"""Local decimal conversions and read-only, like-for-like measurement comparisons."""
from decimal import Decimal, localcontext
from functools import lru_cache
import re

from retrieval import plain, read
from understanding import Intent


# Ratios to a common unit within each dimension. Preserve case for the spoken label.
UNITS = {}
for dimension, units in {
    "length": [("m", "1", "meter metre"), ("km", "1000", "kilometer kilometre"),
               ("cm", ".01", "centimeter centimetre"), ("mm", ".001", "millimeter millimetre"),
               ("ft", ".3048", "foot feet"), ("in", ".0254", "inch inches"), ("mi", "1609.344", "mile")],
    "time": [("s", "1", "second sec"), ("min", "60", "minute"), ("h", "3600", "hour hr"),
             ("d", "86400", "day")],
    "mass": [("g", "1", "gram"), ("kg", "1000", "kilogram kilo"), ("mg", ".001", "milligram"),
             ("lb", "453.59237", "pound")],
    "volume": [("ml", "1", "milliliter millilitre"), ("L", "1000", "liter litre")],
}.items():
    for symbol, factor, names in units:
        for name in [symbol.lower(), *names.split()]:
            UNITS[name] = dimension, Decimal(factor), symbol


_CARDINALS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
_NUMBERS = {word: i for i, word in enumerate(_CARDINALS)}
for i, tens in enumerate(_TENS, 2):
    _NUMBERS[tens] = i * 10
    for j, digit in enumerate(_CARDINALS[1:10], 1):
        _NUMBERS[tens + " " + digit] = i * 10 + j


def convert(text):
    match = re.fullmatch(
        r"(?:(?:please|convert|estimate|what is|what's|how much is|calculate)\s+)*"
        r"(-?\d{1,12}(?:\.\d{1,8})?|[a-z]+(?:[ -][a-z]+)?\b)\s*([a-z]+)\s+(?:to|in|into)\s+([a-z]+)",
        text.lower().strip(" ?!."))
    if not match:
        return None
    value = match[1]
    if value[0].isalpha():
        value = _NUMBERS.get(value.replace("-", " "))
        if value is None:
            return None

    def unit(name):
        return UNITS.get(name, UNITS.get(name.removesuffix("s")))

    left, right = unit(match[2]), unit(match[3])
    if not left or not right or left[0] != right[0]:
        return Intent("clarify", text, answer=f"I can't convert {match[2]} to {match[3]}. Which units should I use?")
    with localcontext() as ctx:
        ctx.prec = 18
        n = Decimal(value) * left[1] / right[1]
        value = format(n.normalize(), "f")
    return Intent("calculate", text, f"{match[1]} × {left[1]} / {right[1]}", f"{value} {right[2]}")


RSC = "https://periodic-table.rsc.org/"
PROPERTIES = {"density": ("g/cm³", "grams per cubic centimeter"),
              "melting point": ("°C", "degrees Celsius"), "boiling point": ("°C", "degrees Celsius")}


def comparison(query):
    """Extract a pair and shared property. Names must resolve in the live index."""
    q = query.lower().strip(" .?!,")
    metric = re.search(r"\b(densit(?:y|ies)|denser|melting points?|boiling points?)\b", q)
    if not metric:
        return None
    key = "density" if metric[0].startswith("dens") else metric[0].rstrip("s")
    q = q[:metric.start()] + " " + q[metric.end():]
    q = re.sub(r"\b(?:which|what|is|are|more|has|higher|greater|compare|the|of|for|in|between|by|their|"
               r"please|and show|table|a|give|me|show|with|sources|values?)\b", " ", q)
    q = " ".join(q.strip(" ,:").split())
    pair = re.fullmatch(r"([a-z]{2,25})\s*(?:,?\s+(?:and|vs\.?|versus|or|with|to)\s+|,\s*)([a-z]{2,25})", q)
    return (key, *pair.groups()) if pair else None


@lru_cache(maxsize=1)
def element_index():
    doc = read(RSC, limit=3_000_000)
    paths = dict(re.findall(r"/element/(\d{1,3})/([a-z]+)\b", doc))
    return {name: number for number, name in paths.items()}


def element(name, metric):
    canonical = {"aluminum": "aluminium", "cesium": "caesium", "sulphur": "sulfur"}.get(name, name)
    number = element_index().get(canonical)
    if not number:
        raise ValueError("Unrecognized element")
    url = f"{RSC}element/{number}/{canonical}"
    html = read(url)
    for row in re.findall(r"<tr\b.*?</tr>", html, re.S | re.I):
        cells = [plain(cell) for cell in re.findall(r"<td\b.*?>(.*?)</td>", row, re.S | re.I)]
        for label, value in zip(cells[::2], cells[1::2]):
            if not label.lower().startswith(metric):
                continue
            first = value.split(",")[0].replace("−", "-").strip()
            if metric != "density" and not first.endswith("°C"):
                continue
            if metric == "density" and "g cm" not in label:
                continue
            number_text = first.removesuffix("°C").strip()
            if re.fullmatch(r"-?\d+(?:\.\d+)?", number_text):
                return dict(title=f"{canonical.title()} – Royal Society of Chemistry", url=url,
                            snippet=f"{canonical.title()} {metric} {number_text} {PROPERTIES[metric][0]}",
                            element=canonical.title(), value=number_text)
    raise ValueError("No comparable value")


def measured_reply(metric, sources):
    """Require both values from like-for-like observations, without a model deciding the order."""
    unit, spoken_unit = PROPERTIES[metric]
    rows = [[s["element"], s["value"], f"[{s['id']}]"] for s in sources]
    (a, left, _), (b, right, _) = rows
    x, y = Decimal(left), Decimal(right)
    if x == y:
        conclusion = "The reported values are equal."
    else:
        high, low = (a, b) if x > y else (b, a)
        conclusion = f"{high} has the higher {metric}."
        if metric == "density" and min(x, y) > 0:
            conclusion = f"{high} is about {max(x, y) / min(x, y):.3g} times as dense as {low}."
    spoken = f"For {metric}, {a} measures {left} and {b} {right} {spoken_unit}. {conclusion}"
    table = {"columns": ["Element", f"{metric.title()} ({unit})", "Source"], "rows": rows}
    return spoken, table
