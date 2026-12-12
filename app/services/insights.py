"""Pure-python helpers that turn raw history rows into things the UI can show."""
import re
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30), name="IST")

_NUM = r"([0-9]+(?:\.[0-9]+)?)"
RE_DOWN = re.compile(r"Download\s+" + _NUM + r"\s*Mbps")
RE_UP = re.compile(r"Upload\s+" + _NUM + r"\s*Mbps")
RE_PING = re.compile(r"(?:Ping|Latency)\s+" + _NUM + r"\s*ms")
RE_JIT = re.compile(r"Jitter\s+" + _NUM + r"\s*ms")
RE_DMB = re.compile(r"Download[^()]*\(" + _NUM + r"\s*MB\)")
RE_UMB = re.compile(r"Upload[^()]*\(" + _NUM + r"\s*MB\)")


def parse_time(value):
    try:
        dt = datetime.fromisoformat(str(value))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=IST)
        return dt.astimezone(IST)
    except Exception:
        return None


def _f(rx, text):
    m = rx.search(text or "")
    return float(m.group(1)) if m else None


def parse_row(row):
    at, kind, success, value, details = row
    ok = bool(success)
    d = details or ""
    down = _f(RE_DOWN, d)
    if down is None and kind == "Speed test" and ok and value is not None:
        down = float(value)
    ping = _f(RE_PING, d)
    if ping is None and kind.startswith("Connectivity") and ok and value is not None:
        ping = float(value)
    return {
        "dt": parse_time(at), "at": at, "kind": kind, "ok": ok, "value": value, "details": d,
        "down": down, "up": _f(RE_UP, d), "ping": ping, "jitter": _f(RE_JIT, d),
        "down_mb": _f(RE_DMB, d) or 0.0, "up_mb": _f(RE_UMB, d) or 0.0,
    }


def parse_rows(rows):
    return [parse_row(r) for r in rows]


def in_period(items, period, now=None):
    now = now or datetime.now(IST)
    if period == "All":
        return list(items)
    if period == "Today":
        return [x for x in items if x["dt"] and x["dt"].date() == now.date()]
    days = {"Week": 7, "Month": 30}.get(period, 7)
    cut = now - timedelta(days=days)
    return [x for x in items if x["dt"] and x["dt"] >= cut]


def totals(items):
    n = len(items)
    ok = sum(1 for x in items if x["ok"])
    return {
        "count": n,
        "ok": ok,
        "rate": (ok * 100.0 / n) if n else None,
        "down_mb": sum(x["down_mb"] for x in items),
        "up_mb": sum(x["up_mb"] for x in items),
    }


def series(items, key, n=12):
    """Values for `key`, oldest -> newest, successful rows only."""
    vals = [x[key] for x in reversed(items) if x["ok"] and x.get(key) is not None]
    return vals[-n:]


def latest(items, key):
    for x in items:
        if x["ok"] and x.get(key) is not None:
            return x[key]
    return None


def fmt_mb(mb):
    if mb >= 1024:
        return "%.2f GB" % (mb / 1024.0)
    return "%.1f MB" % mb


def ago(dt, now=None):
    if not dt:
        return ""
    now = now or datetime.now(IST)
    s = max(0, int((now - dt).total_seconds()))
    if s < 60:
        return "just now"
    if s < 3600:
        return "%d min ago" % (s // 60)
    if s < 86400:
        return "%d h ago" % (s // 3600)
    return "%d d ago" % (s // 86400)


def verdicts(down, up, ping, jitter):
    """Rule-of-thumb suitability estimates -> [(label, icon, rating)]; rating in Good/Fair/Poor."""
    if down is None:
        return []
    up = up or 0.0
    ping = ping if ping is not None else 999.0
    jitter = jitter if jitter is not None else 999.0
    if down >= 3 and up >= 1.5 and ping <= 150 and jitter <= 30:
        calls = "Good"
    elif down >= 1.5 and up >= 0.8 and ping <= 250:
        calls = "Fair"
    else:
        calls = "Poor"
    stream = "Good" if down >= 8 else ("Fair" if down >= 3 else "Poor")
    if ping <= 50 and jitter <= 15:
        game = "Good"
    elif ping <= 100 and jitter <= 30:
        game = "Fair"
    else:
        game = "Poor"
    return [("Video calls", "wifi", calls), ("HD streaming", "download", stream), ("Online gaming", "bolt", game)]
