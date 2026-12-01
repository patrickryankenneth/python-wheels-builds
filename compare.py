import os, sys, statistics as st
from pymongo import MongoClient
c = MongoClient(os.environ["MONGODB_URI"])["pipeline-telemetry"]["samples"]
runs = sys.argv[1:] or [d for d in c.distinct("run", {"type": "meta"})]
rows = []
for run in runs:
    meta = c.find_one({"run": run, "type": "meta"})
    if not meta: continue
    S = list(c.find({"run": run, "type": "sample"}).sort("ts", 1))
    marks = list(c.find({"run": run, "type": "mark"}).sort("ts", 1))
    starts = {m["phase"]: m["ts"] for m in marks if m["event"] == "start"}
    for m in marks:
        if m["event"] != "end" or m["phase"] not in starts: continue
        t0, t1 = starts[m["phase"]], m["ts"]
        W = [s for s in S if t0 <= s["ts"] <= t1]
        if len(W) < 2: continue
        n = meta["cpus"]
        cs = sum(a["cpu_pct"]/100*n*(b["ts"]-a["ts"]).total_seconds() for a, b in zip(W, W[1:]))
        ph = m["phase"].split("-")[0]
        state = ph if ph in ("cold", "warm") else meta.get("cache_state", "?")
        rows.append((meta.get("executor", "?"), state, (t1-t0).total_seconds(), cs,
                     max(s["mem_used_mb"] for s in W), len(W), run, meta.get("cpu_model", "?")))
groups = {}
for r in rows: groups.setdefault(r[:2], []).append(r)
print(f'{"executor":16}{"state":6}{"runs":>5}{"wall med":>10}{"core-s med":>12}{"mem peak":>10}{"samples":>9}')
for (ex, stt), g in sorted(groups.items()):
    print(f'{ex:16}{stt:6}{len(g):5}{st.median(x[2] for x in g):10.1f}{st.median(x[3] for x in g):12.1f}'
          f'{max(x[4] for x in g):10}{int(st.median(x[5] for x in g)):9}')

print()
print(f'{"run":18}{"executor":15}{"state":6}{"wall":>7}{"core-s":>8}{"mem":>6}  cpu')
for r in sorted(rows, key=lambda r: (r[0], r[1], r[6])):
    print(f'{r[6]:18}{r[0]:15}{r[1]:6}{r[2]:7.1f}{r[3]:8.1f}{r[4]:6}  {r[7][:34]}')
