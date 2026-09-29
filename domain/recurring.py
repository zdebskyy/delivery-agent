import calendar
import re
from datetime import datetime, timedelta
from statistics import mean, median

DAY_TOLERANCE = 1
AMOUNT_TOLERANCE = 0.10
MONTHLY_GAP_DAYS = (25, 35)
FREQUENT_GAP_DAYS = 7

LETTERS = re.compile(r"[^\W\d_]+")


def stamp(moment):
    return moment.strftime("%Y-%m-%d %H:%M")


def shift_months(moment, months, day=None):
    year, month = divmod(moment.year * 12 + moment.month - 1 + months, 12)
    month += 1
    last_day = calendar.monthrange(year, month)[1]
    return moment.replace(year=year, month=month, day=min(day or moment.day, last_day))


def _is_month_end(moment):
    return moment.day == calendar.monthrange(moment.year, moment.month)[1]


def _key(description):
    text = (description or "").casefold()
    return " ".join(LETTERS.findall(text)) or " ".join(text.split())


def _similar(a, b):
    wa, wb = set(a.split()), set(b.split())
    return bool(wa and wb) and (wa <= wb or wb <= wa)


def _close_amount(a, b):
    return abs(a - b) <= AMOUNT_TOLERANCE * max(abs(a), abs(b))


def _day_offset(prev, cur):
    prev, cur = prev.date(), cur.date()
    targets = [shift_months(prev, 1)]
    if _is_month_end(prev):
        targets.append(shift_months(prev, 1, day=31))
    return min(((cur - t).days for t in targets), key=abs)


def _gaps(moments):
    return [(b - a).total_seconds() / 86400 for a, b in zip(moments, moments[1:])]


def _monthly(group):
    low, high = MONTHLY_GAP_DAYS
    return len(group) >= 2 and all(low <= (b["moment"].date() - a["moment"].date()).days <= high
                                   for a, b in zip(group, group[1:]))


def _bills(debits):
    groups = {}
    for d in debits:
        groups.setdefault(d["key"], []).append(d)
    bills, rest = [], []
    for group in groups.values():
        if _monthly(group):
            bills.append(group)
        else:
            rest.extend(group)
    return bills, sorted(rest, key=lambda d: d["moment"])


def _continues(prev, cur):
    return (_similar(prev["key"], cur["key"])
            and _close_amount(prev["amount"], cur["amount"])
            and abs(_day_offset(prev["moment"], cur["moment"])) <= DAY_TOLERANCE)


def _frequent(chain, debits):
    keys = {d["key"] for d in chain}
    merchant = [d["moment"] for d in debits if any(_similar(d["key"], k) for k in keys)]
    return median(_gaps(merchant)) < FREQUENT_GAP_DAYS


def _chains(rest, debits):
    chains = []
    for d in rest:
        fitting = [c for c in chains if _continues(c[-1], d)]
        if fitting:
            min(fitting, key=lambda c: abs(_day_offset(c[-1]["moment"], d["moment"]))).append(d)
        else:
            chains.append([d])
    return [c for c in chains if len(c) >= 2 and not _frequent(c, debits)]


def _confidence(count, floating, missed):
    if missed:
        return "low"
    if floating:
        return "medium" if count >= 3 else "low"
    return "high" if count >= 3 else "medium"


def _candidate(series, now):
    moments = [d["moment"] for d in series]
    days = [m.day for m in moments]
    amounts = [d["amount"] for d in series]
    last = moments[-1]
    floating = any(abs(_day_offset(a, b)) > DAY_TOLERANCE for a, b in zip(moments, moments[1:]))
    if floating:
        day = next_expected = None
        deadline = shift_months(last.date(), 1, day=max(days)) + timedelta(days=DAY_TOLERANCE)
        missed = now.date() > deadline
    else:
        day = max(days) if _is_month_end(last) else last.day
        next_expected = shift_months(last, 1, day=day)
        missed = now > next_expected + timedelta(days=DAY_TOLERANCE)
    return {
        "label": " ".join((series[-1]["description"] or "").split()),
        "occurrences": [{"date": stamp(d["moment"]), "amount_minor": d["amount"]} for d in series],
        "day_of_month": day,
        "day_range": [min(days), max(days)],
        "avg_interval_days": round(mean(_gaps(moments)), 1),
        "typical_amount_minor": round(median(amounts)),
        "amount_varies": len(set(amounts)) > 1,
        "next_expected": stamp(next_expected) if next_expected else None,
        "paid_today": last.date() == now.date(),
        "floating": floating,
        "missed": missed,
        "confidence": _confidence(len(series), floating, missed),
    }


def find_candidates(transactions, now):
    debits = sorted(({"moment": datetime.fromtimestamp(t["time"], now.tzinfo),
                      "description": t.get("description"),
                      "amount": t["amount"],
                      "key": _key(t.get("description"))}
                     for t in transactions if t["amount"] < 0),
                    key=lambda d: d["moment"])
    bills, rest = _bills(debits)
    candidates = [_candidate(s, now) for s in bills + _chains(rest, debits)]
    return sorted(candidates, key=lambda c: (c["missed"], c["floating"],
                                             c["next_expected"] or "", c["day_range"][0]))
