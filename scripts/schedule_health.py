"""Match numeric POSIX schedules in the configured IANA time zone."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import re


def numbers(token, low, high):
    result = set()
    for part in token.split(","):
        if not re.fullmatch(r"(?:\*|\d+(?:-\d+)?)(?:/\d+)?", part):
            raise ValueError("unsupported cron")
        value, _, step = part.partition("/")
        if value == "*":
            a, b = low, high
        else:
            start, _, end = value.partition("-")
            a, b = int(start), int(end or (high if step else start))
        if not low <= a <= b <= high or int(step or 1) < 1:
            raise ValueError("invalid cron")
        result.update(range(a, b + 1, int(step or 1)))
    return result


def slots(entry, now):
    zone = ZoneInfo(entry.get("timezone", "UTC"))
    fields = entry["cron"].split()
    if len(fields) != 5:
        raise ValueError("not five fields")
    minutes, hours, days, months, weekdays = [
        numbers(s, *bounds) for s, bounds in zip(fields, [(0,59),(0,23),(1,31),(1,12),(0,6)])]
    dates = []
    today = now.astimezone(zone).date()
    for distance in range(740):
        for delta in ({distance, -distance} if distance else {0}):
            day = today + timedelta(days=delta)
            dom, dow = day.day in days, (day.weekday()+1) % 7 in weekdays
            ok = dom and dow if "*" in (fields[2], fields[4]) else dom or dow
            if not ok or day.month not in months:
                continue
            for hour in hours:
                for minute in minutes:
                    local = datetime(day.year, day.month, day.day, hour, minute, tzinfo=zone)
                    utc = local.astimezone(timezone.utc)
                    if utc.astimezone(zone) == local:
                        dates.append(utc)
        past = sorted(t for t in dates if t <= now)
        future = sorted(t for t in dates if t > now)
        if len(past) >= 2 and future:
            return past[-2], past[-1], future[0]
    raise ValueError("unresolved calendar")


def evaluate(entries, runs, now, *, registered=None, receipts=None):
    if registered is not None:
        registered = datetime.fromisoformat(registered.replace("Z", "+00:00"))
        if registered.tzinfo is None or registered > now:
            raise ValueError("invalid registration time")
    windows = []
    for entry in entries:
        prior, due, upcoming = slots(entry, now)
        grace = min(timedelta(hours=6), (due-prior)/2, (upcoming-due)/2)
        expected = prior if now < due + grace else due
        windows.append((expected, grace, upcoming, due if expected == prior else upcoming))
    if not windows:
        raise ValueError("missing cron")
    signals, used = [], set()
    for expected, grace, _, next_slot in sorted(windows):
        # No job was owed for a cron instant before GitHub registered the workflow.
        if registered is not None and expected < registered:
            continue
        candidates = sorted((datetime.fromisoformat(r["created_at"].replace("Z", "+00:00")), i)
                            for i, r in enumerate(runs) if r["event"] == "schedule" and i not in used)
        index = next((i for t,i in candidates if expected <= t <= expected + grace), None)
        if receipts is not None:
            matched = runs[index] if index is not None else {}
            receipts.append(dict(due=expected.isoformat(), deadline=(expected + grace).isoformat(),
                                 next_slot=next_slot.isoformat(), run=matched.get("id"),
                                 attempt=matched.get("run_attempt"), outcome=matched.get("conclusion")))
        if index is None:
            signals.append("schedule_overdue")
        else:
            used.add(index)
            if runs[index].get("conclusion") != "success":
                signals.append("scheduled_run_unverified")
    return signals, min(w[2] for w in windows).isoformat()
