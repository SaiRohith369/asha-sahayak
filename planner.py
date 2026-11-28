"""Daily visit planner: reads the household register and ranks who to visit today and why.

Schedules below are a SIMPLIFIED SAMPLE (ANC interval by trimester, HBNC days, UIP milestones,
monthly chronic follow-up). Replace with the organisers' / official schedule before real use.
"""
import csv
import os
from datetime import date, datetime, timedelta

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

HBNC_DAYS = [3, 7, 14, 21, 28, 42]
# milestone key -> (age in days when due, label)
VACCINES = [
    ("birth", 0, "BCG + OPV-0 + Hep B birth dose"),
    ("6w", 42, "6-week vaccines (OPV, Penta, Rota, IPV, PCV)"),
    ("10w", 70, "10-week vaccines (OPV, Penta, Rota)"),
    ("14w", 98, "14-week vaccines (OPV, Penta, Rota, IPV, PCV)"),
    ("9m", 274, "9-month vaccines (MR, Vitamin A, JE where applicable)"),
    ("16m", 487, "16-24 month boosters (DPT, OPV, MR-2)"),
]


def _d(s):
    s = (s or "").strip()
    return datetime.strptime(s, "%Y-%m-%d").date() if s else None


def load_register(path=None):
    path = path or os.path.join(DATA_DIR, "register.csv")
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _task(row, task, reason, due, today, base, extra=0):
    overdue = (today - due).days
    score = base + extra + max(0, min(overdue, 30)) * 1.5
    if row.get("high_risk") == "1":
        score += 20
    tier = "URGENT" if score >= 85 else "TODAY" if score >= 50 else "SOON"
    return {"beneficiary_id": row["member_id"], "household_id": row["household_id"], "name": row["member_name"],
            "village": row["village"], "category": row["category"], "task": task, "reason": reason,
            "due_date": due.isoformat(), "overdue_days": overdue, "score": round(score, 1), "tier": tier,
            "high_risk": row.get("high_risk") == "1"}


def tasks_for(row, today):
    cat, out = row["category"], []
    last = _d(row.get("last_visit"))

    if cat == "pregnant":
        edd = _d(row["edd"])
        weeks = 40 - (edd - today).days / 7.0
        if today > edd:
            out.append(_task(row, "Past due date: confirm delivery or refer",
                             f"{(today - edd).days} days past EDD", edd, today, 70, 30))
            return out
        interval = 30 if weeks < 28 else 14 if weeks < 36 else 7
        if row.get("high_risk") == "1":
            interval = min(interval, 14)
        due = (last + timedelta(days=interval)) if last else today - timedelta(days=30)
        if due <= today + timedelta(days=2):
            extra = 15 if weeks >= 36 else 0
            out.append(_task(row, "ANC visit", f"~{weeks:.0f} weeks pregnant, last seen "
                             f"{last.isoformat() if last else 'never'}; due every {interval} days", due, today, 40, extra))
    elif cat == "newborn":
        dob = _d(row["dob"])
        age = (today - dob).days
        for d in HBNC_DAYS:
            visit_date = dob + timedelta(days=d)
            if last is None or last < visit_date:
                if visit_date <= today + timedelta(days=1):
                    extra = 10 if d <= 7 else 0
                    out.append(_task(row, f"Newborn home visit (day {d})", f"baby is {age} days old",
                                     visit_date, today, 60, extra))
                break
    elif cat == "child":
        dob = _d(row["dob"])
        age = (today - dob).days
        done = set(filter(None, row.get("vaccines_done", "").split(";")))
        for key, due_age, label in VACCINES:
            if key not in done and age >= due_age - 3:
                due = dob + timedelta(days=due_age)
                out.append(_task(row, f"Vaccination due: {label}", f"child is {age // 30} months old", due, today, 30))
                break
    elif cat in ("adult_htn", "adult_dm"):
        due = (last + timedelta(days=30)) if last else today - timedelta(days=30)
        if due <= today + timedelta(days=2):
            what = "BP check" if cat == "adult_htn" else "sugar / foot-care follow-up"
            out.append(_task(row, f"Monthly {what}", f"last seen {last.isoformat() if last else 'never'}",
                             due, today, 20))
    return out


def plan(today=None, register=None, limit=None):
    today = today or date.today()
    rows = register if register is not None else load_register()
    items = []
    for r in rows:
        items.extend(tasks_for(r, today))
    items.sort(key=lambda t: (-t["score"], t["village"], t["name"]))
    return items[:limit] if limit else items


def summary(items):
    out = {"URGENT": 0, "TODAY": 0, "SOON": 0}
    for t in items:
        out[t["tier"]] += 1
    out["total"] = len(items)
    return out
