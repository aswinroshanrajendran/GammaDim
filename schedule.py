"""
Schedule: change the brightness (and warm tint) automatically at set times of day.

A schedule is a list of rules like {"on": True, "time": "22:30", "level": 45, "tint": True}.
Each rule repeats every day. At any moment the *active* rule is the one whose time
came most recently (looking back into yesterday if needed, so a 22:30 rule is
still active at 01:00).

How rules are applied (see GammaDimApp.check_schedule):
  * Each rule fires once per day. We remember which occurrence fired last
    ("2026-12-05 22:30"), so if you change the brightness by hand afterwards,
    GammaDim leaves your choice alone until the next rule's time.
  * If the PC was asleep or off when a rule's time passed, the rule that should
    be active now is applied as soon as GammaDim notices (wake-up or login).
  * A rule that fires on time fades in gently; a late (catch-up) rule applies at once.

This module has no Windows calls, so it can be tested with any made-up clock.
"""
import datetime as dt
import re

MAX_RULES = 6
MIN_LEVEL = 10
FADE_SECONDS = 60          # a rule that fires on time slides to its level over this long
CATCH_UP_AFTER = dt.timedelta(minutes=2)  # fired later than this -> apply at once, no fade

# Suggested rules shown the first time the editor opens (the schedule itself starts off).
DEFAULT_RULES = [
    {"on": True, "time": "21:00", "level": 70, "tint": True},
    {"on": True, "time": "23:00", "level": 45, "tint": True},
    {"on": True, "time": "07:00", "level": 100, "tint": False},
]

_TIME = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


def normalize(rules):
    """Return a clean list of at most MAX_RULES rules; drops anything malformed."""
    clean = []
    if not isinstance(rules, list):
        return clean
    for r in rules[:MAX_RULES]:
        if not isinstance(r, dict):
            continue
        m = _TIME.match(str(r.get("time", "")))
        if not m:
            continue
        try:
            level = max(MIN_LEVEL, min(100, int(r.get("level", 100))))
        except (TypeError, ValueError):
            continue
        clean.append({"on": bool(r.get("on", True)),
                      "time": f"{int(m.group(1)):02d}:{m.group(2)}",
                      "level": level,
                      "tint": bool(r.get("tint", False))})
    return clean


def _clock(rule):
    h, m = rule["time"].split(":")
    return dt.time(int(h), int(m))


def last_occurrence(rule, now):
    """The most recent moment (<= now) at which this daily rule fired."""
    at = dt.datetime.combine(now.date(), _clock(rule))
    return at if at <= now else at - dt.timedelta(days=1)


def active(rules, now):
    """(rule, occurrence) for the rule that should be in effect at `now`, or (None, None)."""
    best = (None, None)
    for r in rules:
        if not r["on"]:
            continue
        at = last_occurrence(r, now)
        if best[1] is None or at > best[1]:
            best = (r, at)
    return best


def next_change(rules, now):
    """(rule, datetime) of the next rule to fire after `now`, or (None, None)."""
    best = (None, None)
    for r in rules:
        if not r["on"]:
            continue
        at = last_occurrence(r, now) + dt.timedelta(days=1)
        if best[1] is None or at < best[1]:
            best = (r, at)
    return best


def occurrence_key(at):
    return at.strftime("%Y-%m-%d %H:%M")


def due(rules, now, last_key):
    """
    The rule to apply now, if one has fired since we last applied one.
    Returns (rule, key, fade) or None. `fade` is False for catch-ups.
    """
    rule, at = active(rules, now)
    if rule is None:
        return None
    key = occurrence_key(at)
    if key == last_key:
        return None
    return rule, key, (now - at) <= CATCH_UP_AFTER
