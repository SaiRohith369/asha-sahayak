"""Generate a synthetic 500-household register (data/register.csv). All names and villages are fake.
Usage: python scripts/make_sample_data.py [--today YYYY-MM-DD] [--seed N]
"""
import argparse, csv, json, os, random
from datetime import date, datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VILLAGES = ["Gollapally", "Ramannapet", "Chintalapally", "Thimmapur", "Kondapur", "Yellareddy", "Narsapur", "Lingapur"]
FEM = ["Lakshmi", "Sunita", "Padma", "Anitha", "Savitri", "Radha", "Kavitha", "Meena", "Sarita", "Bhavani", "Rekha", "Jyothi", "Swathi", "Durga", "Parvati", "Sandhya"]
MAL = ["Ramesh", "Suresh", "Venkat", "Mahesh", "Krishna", "Srinivas", "Naresh", "Ravi", "Prasad", "Raju", "Anil", "Ganesh"]
SUR = ["Reddy", "Goud", "Yadav", "Naik", "Rao", "Sharma", "Verma", "Devi", "Kumar", "Chary"]
MILESTONES = [("birth", 0), ("6w", 42), ("10w", 70), ("14w", 98), ("9m", 274), ("16m", 487)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--today", default=date.today().isoformat())
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    today = datetime.strptime(a.today, "%Y-%m-%d").date()
    rnd = random.Random(a.seed)
    rows, mid = [], 0

    def name(female=True):
        return f"{rnd.choice(FEM if female else MAL)} {rnd.choice(SUR)}"

    for h in range(1, 501):
        hid = f"HH{h:04d}"
        village = rnd.choice(VILLAGES)
        head = name(False)
        members = []
        r = rnd.random()
        if r < 0.14: members.append("pregnant")
        if rnd.random() < 0.05: members.append("newborn")
        if rnd.random() < 0.22: members.append("child")
        if rnd.random() < 0.11: members.append("adult_htn")
        if rnd.random() < 0.07: members.append("adult_dm")
        if not members: members.append("general")
        for cat in members:
            mid += 1
            row = dict(household_id=hid, head_name=head, village=village, member_id=f"M{mid:04d}", member_name="",
                       category=cat, dob="", edd="", last_visit="", high_risk="0", vaccines_done="", notes="")
            if cat == "pregnant":
                row["member_name"] = name()
                weeks = rnd.randint(6, 40)
                edd = today + timedelta(days=(40 - weeks) * 7)
                if rnd.random() < 0.04: edd = today - timedelta(days=rnd.randint(1, 10))
                row["edd"] = edd.isoformat()
                if rnd.random() < 0.9: row["last_visit"] = (today - timedelta(days=rnd.randint(1, 60))).isoformat()
                row["high_risk"] = "1" if rnd.random() < 0.2 else "0"
            elif cat == "newborn":
                row["member_name"] = "Baby of " + name()
                age = rnd.randint(0, 40)
                dob = today - timedelta(days=age)
                row["dob"] = dob.isoformat()
                if rnd.random() < 0.8 and age > 3:
                    row["last_visit"] = (dob + timedelta(days=rnd.choice([d for d in (3, 7, 14, 21, 28) if d <= age] or [3]))).isoformat()
                row["high_risk"] = "1" if rnd.random() < 0.15 else "0"
            elif cat == "child":
                row["member_name"] = name(rnd.random() < 0.5)
                age = rnd.randint(50, 800)
                dob = today - timedelta(days=age)
                row["dob"] = dob.isoformat()
                done = [k for k, d in MILESTONES if age >= d and rnd.random() < 0.85]
                row["vaccines_done"] = ";".join(done)
            else:
                row["member_name"] = name(rnd.random() < 0.5)
                if cat != "general":
                    if rnd.random() < 0.92: row["last_visit"] = (today - timedelta(days=rnd.randint(1, 70))).isoformat()
                    row["high_risk"] = "1" if rnd.random() < 0.15 else "0"
            rows.append(row)
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    with open(os.path.join(ROOT, "data", "register.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    with open(os.path.join(ROOT, "data", "meta.json"), "w") as f:
        json.dump({"sample_data": True, "reference_date": today.isoformat(), "households": 500, "rows": len(rows)}, f)
    print(f"wrote {len(rows)} beneficiaries in 500 households, as of {today}")

main()
