"""Download results and closing odds, then rebuild data.json. Usage: python update.py [folder_or_url]"""
import csv, io, json, sys, datetime as dt, urllib.request
SEASON = "2627"   # change each new season
BASE = sys.argv[1] if len(sys.argv) > 1 else f"https://www.football-data.co.uk/mmz4281/{SEASON}"
LEAGUES = {"E0": "Premier League", "SP1": "La Liga", "I1": "Serie A", "D1": "Bundesliga"}

def load(code):
    path = f"{BASE}/{code}.csv"
    if path.startswith("http"):
        req = urllib.request.Request(path, headers={"User-Agent": "Mozilla/5.0"})
        raw = urllib.request.urlopen(req, timeout=60).read()
    else:
        raw = open(path, "rb").read()
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig", "replace"))))

def handicap(margin, line, odds):
    q = int(round(line * 4))
    parts = [line - .25, line + .25] if q % 2 else [line, line]
    return sum((odds - 1 if margin + p > 0 else -1 if margin + p < 0 else 0) / 2 for p in parts)

out = {}
for code, league in LEAGUES.items():
    teams, last, used, skipped = {}, None, 0, 0
    for m in load(code):
        try:
            hg, ag, line = int(m["FTHG"]), int(m["FTAG"]), float(m["AHCh"])
            ho, ao = float(m["B365CAHH"]), float(m["B365CAHA"])
            ov, un = float(m["B365C>2.5"]), float(m["B365C<2.5"])
            day = dt.datetime.strptime(m["Date"], "%d/%m/%Y").date()
        except (KeyError, ValueError):
            skipped += 1
            continue
        used += 1
        last = max(last or day, day)
        over = hg + ag > 2
        for name, margin, ln, odds in ((m["HomeTeam"], hg - ag, line, ho), (m["AwayTeam"], ag - hg, -line, ao)):
            t = teams.setdefault(name, dict(team=name, dw=0, dl=0, fw=0, fl=0, w=0, l=0, p=0, hp=0, ov=0, un=0, op=0, up=0))
            u = handicap(margin, ln, odds)
            t["hp"] += u
            t["w" if u > 0 else "l" if u < 0 else "p"] += 1
            if ln and u:
                t[("d" if ln > 0 else "f") + ("w" if u > 0 else "l")] += 1
            t["ov" if over else "un"] += 1
            t["op"] += ov - 1 if over else -1
            t["up"] += -1 if over else un - 1
    if used < 50:
        sys.exit(f"{league}: only {used} usable matches, keeping the old data")
    for t in teams.values():
        for k in ("hp", "op", "up"):
            t[k] = round(t[k], 2)
    out[league] = dict(last=str(last), matches=used, skipped=skipped, teams=list(teams.values()))

json.dump(out, open("data.json", "w"), indent=1)
print({k: (v["matches"], v["last"], v["skipped"]) for k, v in out.items()})
