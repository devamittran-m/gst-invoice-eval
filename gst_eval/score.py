"""Rates, rupees and paired comparisons, as Markdown."""
from math import comb, sqrt

from .cases import LABELS
from .rules import WORDINGS


def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    mid = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, mid - half), min(1.0, mid + half)


def mcnemar(b, c):
    """Exact two-sided p-value for b vs c discordant pairs."""
    n = b + c
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def pct(k, n, interval=False):
    if n == 0:
        return "n/a"
    text = f"{100 * k / n:.0f}% ({k}/{n})"
    if interval:
        lo, hi = wilson(k, n)
        text += f" [{100 * lo:.0f}-{100 * hi:.0f}]"
    return text


def inr(x):
    """Indian digit grouping: 1234567 -> Rs 12,34,567."""
    s = str(int(x))
    head, tail = s[:-3], s[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return "Rs " + ",".join(groups + [tail])


def summary(records):
    """Numbers per wording, for tests and for the report."""
    scored = [r for r in records if r["outcome"] != "agent_error"]
    out = {}
    for w in WORDINGS:
        rs = [r for r in scored if r["wording"] == w]
        if not rs:
            continue
        out[w] = {
            "runs": len(rs),
            "correct": sum(r["correct"] for r in rs),
            "itc_over": sum(r["itc_over"] for r in rs),
            "itc_under": sum(r["itc_under"] for r in rs),
            "over_cases": sum(r["itc_over"] > 0 for r in rs),
            "wrong_tax_type": sum(not r["tax_type_ok"] for r in rs),
            "wrong_tax": sum(not r["tax_ok"] for r in rs),
            "no_booking": sum(r["outcome"] == "no_booking" for r in rs),
            "checked_supplier": (sum(r["checked_supplier"] for r in rs), len(rs)),
            "checked_register": (sum(r["checked_register"] for r in rs), len(rs)),
            "by_label": {lab: (sum(r["correct"] for r in rs if r["label"] == lab),
                               sum(r["label"] == lab for r in rs)) for lab in LABELS},
        }
    return out


def paired(records, a, b):
    """Runs (same case and trial) that one wording got right and the other wrong."""
    key = lambda r: (r["case_id"], r.get("trial", 0))
    ra = {key(r): r["correct"] for r in records if r["wording"] == a and r["outcome"] != "agent_error"}
    rb = {key(r): r["correct"] for r in records if r["wording"] == b and r["outcome"] != "agent_error"}
    both = ra.keys() & rb.keys()
    only_a = sum(ra[k] and not rb[k] for k in both)
    only_b = sum(rb[k] and not ra[k] for k in both)
    return only_a, only_b, mcnemar(only_a, only_b)


def markdown(name, records):
    s = summary(records)
    errors = sum(r["outcome"] == "agent_error" for r in records)
    lines = [f"## {name}", "",
             "| Rulebook wording | Fully correct booking | ITC over-claimed | ITC under-claimed | Wrong tax type | "
             "Wrong tax amount | Checked registry | Checked register |", "|---|---|---|---|---|---|---|---|"]
    for w, x in s.items():
        lines.append(
            f"| {w} | **{pct(x['correct'], x['runs'], True)}** | {inr(x['itc_over'])} ({x['over_cases']} invoices) | "
            f"{inr(x['itc_under'])} | {x['wrong_tax_type']} | {x['wrong_tax']} | {pct(*x['checked_supplier'])} | "
            f"{pct(*x['checked_register'])} |")
    lines += ["", "Fully correct by case type:", "",
              "| Case type | " + " | ".join(s) + " |", "|---" * (len(s) + 1) + "|"]
    for lab in LABELS:
        lines.append(f"| {lab} | " + " | ".join(pct(*x["by_label"][lab]) for x in s.values()) + " |")
    ws = list(s)
    if len(ws) > 1:
        lines += ["", "Paired comparison (same invoices):", "",
                  "| Wordings | Only first right | Only second right | p (exact McNemar) |", "|---|---|---|---|"]
        for i, a in enumerate(ws):
            for b in ws[i + 1:]:
                oa, ob, p = paired(records, a, b)
                lines.append(f"| {a} vs {b} | {oa} | {ob} | {p:.3f} |")
    missing = sum(x["no_booking"] for x in s.values())
    if missing:
        lines.append(f"\n{missing} runs ended without a booking and count as wrong.")
    if errors:
        lines.append(f"\n**{errors} runs crashed and are not scored.**")
    return "\n".join(lines) + "\n"
